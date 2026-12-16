"""Phase 1 API. Run locally: uvicorn app:app --host 127.0.0.1 --port 8000."""
import os
import re
import secrets
from pathlib import Path
from typing import Literal

from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from store import Store


class Contact(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    email: str | None = Field(default=None, max_length=254)
    phone_number: str | None = Field(default=None, max_length=30)
    program_of_interest: str | None = Field(default=None, max_length=200)
    city: str | None = Field(default=None, max_length=100)
    province: str | None = Field(default=None, max_length=100)
    follow_up_consent: bool
    reviewed_through_message_id: int | None = Field(default=None, ge=0)

    @field_validator('email')
    @classmethod
    def email_format(cls, value):
        if value is not None and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', value):
            raise ValueError('Enter an email address with a valid basic format.')
        return value

    @field_validator('phone_number')
    @classmethod
    def phone_format(cls, value):
        if value is None:
            return value
        if not re.fullmatch(r'\+?[0-9 ()-]+', value):
            raise ValueError('Use digits and optional +, spaces, parentheses or hyphens.')
        normalized = re.sub(r'[ ()-]', '', value)
        if not 7 <= len(normalized.lstrip('+')) <= 15:
            raise ValueError('Phone number must contain 7–15 digits.')
        return normalized


class Chat(BaseModel):
    query: str = Field(min_length=1, max_length=4000)

    @field_validator('query')
    @classmethod
    def nonempty(cls, value):
        if not value.strip():
            raise ValueError('Query cannot be blank.')
        return value.strip()


class ReviewUpdate(BaseModel):
    status: Literal['Pending', 'In Progress', 'Resolved']


def create_app(db_path=None, pipeline=None, admin_key=None):
    store = Store(db_path or os.getenv('AMIRA_DB_PATH', str(Path(__file__).parent / 'runtime' / 'amira.sqlite3')))
    configured_key = admin_key if admin_key is not None else os.getenv('AMIRA_ADMIN_KEY', '')
    security = HTTPBearer(auto_error=False)
    api = FastAPI(title='AMIRA — Persistent Conversation Backend', version='0.1.0')
    api.state.store = store

    #old authorize which causes error in fastapi
    '''def authorize(session_id: str, authorization: str = Header(default='')):
        scheme, _, token = authorization.partition(' ')
        if scheme.lower() != 'bearer' or not store.authorized(session_id, token):
            raise HTTPException(401, 'Invalid session credentials.')
        return session_id'''

    session_security = HTTPBearer(
        auto_error=False,
        scheme_name="SessionToken"
    )

    def authorize(
        session_id: str,
        credentials: Optional[HTTPAuthorizationCredentials] = Depends(session_security)
    ):
        if credentials is None:
            raise HTTPException(401, 'Invalid session credentials.')

        scheme = credentials.scheme
        token = credentials.credentials

        if scheme.lower() != 'bearer' or not store.authorized(session_id, token):
            raise HTTPException(401, 'Invalid session credentials.')

        return session_id

    def staff(x_admin_key: str = Header(default='')):
        if not configured_key:
            raise HTTPException(503, 'Staff access is disabled until AMIRA_ADMIN_KEY is configured.')
        if not secrets.compare_digest(configured_key, x_admin_key):
            raise HTTPException(401, 'Invalid staff credentials.')

    @api.get('/health')
    def health():
        return {'status': 'ok', 'pipeline_mode': 'injected' if pipeline else os.getenv('AMIRA_PIPELINE', 'demo')}

    @api.post('/sessions', status_code=201)
    def new_session():
        return store.create_session()

    @api.get('/sessions/{session_id}')
    def session(session_id: str = Depends(authorize)):
        state = store.snapshot(session_id)
        state['contact_suggestions'] = store.contact_suggestions(session_id)
        return state

    @api.get('/sessions/{session_id}/contact-suggestions')
    def contact_suggestions(session_id: str = Depends(authorize)):
        return store.contact_suggestions(session_id)

    @api.post('/sessions/{session_id}/chat')
    def chat(body: Chat, session_id: str = Depends(authorize)):
        history = store.snapshot(session_id)['messages']
        try:
            if pipeline:
                answer, metadata = pipeline(body.query, history)
            else:
                from pipeline import run_pipeline
                answer, metadata = run_pipeline(body.query, history)
        #except Exception:
            # Do not return model errors, prompts or personal data in responses.
            #raise HTTPException(503, 'Response service unavailable. Please try again.') from None
        except Exception:
            import logging
            logging.getLogger("uvicorn.error").exception(
                "AMIRA pipeline failed"
            )
            raise HTTPException(
                status_code=503,
                detail="Response service unavailable. Please try again."
            ) from None
        store.save_turn(session_id, body.query, answer, metadata)
        state = store.snapshot(session_id)
        return {'session_id': session_id, 'response': answer, 'intent_metadata': metadata,
                'lead': state['lead'], 'staff_review_recorded': bool(state['reviews']),
                'contact_suggestions': store.contact_suggestions(session_id)}

    @api.put('/sessions/{session_id}/contact')
    def contact(body: Contact, session_id: str = Depends(authorize)):
        store.save_contact(session_id, body.model_dump())
        return store.snapshot(session_id)['lead']

    @api.post('/sessions/{session_id}/finish')
    def finish(session_id: str = Depends(authorize)):
        store.finish(session_id)
        state = store.snapshot(session_id)
        return {'status': state['status'], 'summary': state['summary'], 'summary_method': 'extractive_recent_user_messages',
                'lead': state['lead'], 'contact_prompt': 'Would you like a counselor to follow up? You may share your name, email and phone number and agree to be contacted.' if not state['lead'] or not state['lead']['follow_up_eligible'] else None}

    @api.get('/admin/dashboard', dependencies=[Depends(staff)])
    def dashboard():
        return store.dashboard()

    @api.get('/admin/sessions/{session_id}', dependencies=[Depends(staff)])
    def staff_session(session_id: str):
        try:
            return store.snapshot(session_id)
        except KeyError:
            raise HTTPException(404, 'Session not found.') from None

    @api.patch('/admin/reviews/{review_id}', dependencies=[Depends(staff)])
    def update_review(review_id: str, body: ReviewUpdate):
        try:
            updated = store.update_review(review_id, body.status)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None
        if not updated:
            raise HTTPException(404, 'Review not found.')
        return {'status': body.status}

    @api.post('/admin/notifications/{notification_id}/read', dependencies=[Depends(staff)])
    def read_notification(notification_id: str):
        if not store.read_notification(notification_id):
            raise HTTPException(404, 'Notification not found.')
        return {'is_read': True}

    return api


app = create_app()
