"""SQLite persistence. Each operation owns its connection and transaction."""
import hashlib
import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


FOLLOW_UP_REASON = "Consented lead follow-up"


class Store:
    def __init__(self, path):
        self.path = str(Path(path).resolve())
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY, token_hash TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                    summary TEXT NOT NULL DEFAULT '');
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL REFERENCES sessions(id),
                    role TEXT NOT NULL, content TEXT NOT NULL,
                    metadata TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS leads (
                    session_id TEXT PRIMARY KEY REFERENCES sessions(id),
                    full_name TEXT, email TEXT, phone_number TEXT,
                    program_of_interest TEXT, city TEXT, province TEXT,
                    follow_up_consent INTEGER NOT NULL DEFAULT 0,
                    consent_at TEXT, category TEXT NOT NULL DEFAULT 'General',
                    reason TEXT NOT NULL DEFAULT 'Contact collection pending');
                CREATE TABLE IF NOT EXISTS reviews (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL REFERENCES sessions(id),
                    department TEXT NOT NULL, reason TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'Pending', created_at TEXT NOT NULL,
                    UNIQUE(session_id, department, reason));
                CREATE TABLE IF NOT EXISTS notifications (
                    id TEXT PRIMARY KEY,
                    review_id TEXT NOT NULL UNIQUE REFERENCES reviews(id),
                    is_read INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS messages_session ON messages(session_id, id);
                CREATE TABLE IF NOT EXISTS contact_suggestion_state (
                    session_id TEXT PRIMARY KEY REFERENCES sessions(id),
                    reviewed_through_message_id INTEGER NOT NULL DEFAULT 0
                );
            ''')
            db.execute("""INSERT OR IGNORE INTO contact_suggestion_state(session_id,reviewed_through_message_id)
                SELECT s.id,COALESCE(MAX(m.id),0) FROM sessions s LEFT JOIN messages m
                ON m.session_id=s.id AND m.role='user' GROUP BY s.id""")
            for row in db.execute('SELECT l.session_id,s.status FROM leads l JOIN sessions s ON s.id=l.session_id').fetchall():
                self.classify(db, row['session_id'], final=row['status'] == 'finished')

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db:
                yield db
        finally:
            db.close()

    def create_session(self):
        sid, token, timestamp = str(uuid4()), secrets.token_urlsafe(32), now()
        with self.connection() as db:
            db.execute('INSERT INTO sessions(id,token_hash,created_at,updated_at) VALUES(?,?,?,?)',
                       (sid, digest(token), timestamp, timestamp))
            db.execute('INSERT INTO contact_suggestion_state(session_id) VALUES(?)', (sid,))
        return {'session_id': sid, 'session_token': token}

    def authorized(self, sid, token):
        with self.connection() as db:
            row = db.execute('SELECT token_hash FROM sessions WHERE id=?', (sid,)).fetchone()
        return bool(row and secrets.compare_digest(row['token_hash'], digest(token)))

    def snapshot(self, sid):
        with self.connection() as db:
            row = db.execute('SELECT id,status,created_at,updated_at,summary FROM sessions WHERE id=?', (sid,)).fetchone()
            if not row:
                raise KeyError(sid)
            result = dict(row)
            result['messages'] = [dict(r) for r in db.execute(
                'SELECT role,content,metadata,created_at FROM messages WHERE session_id=? ORDER BY id', (sid,))]
            for msg in result['messages']:
                msg['metadata'] = json.loads(msg['metadata'])
            lead = db.execute('SELECT * FROM leads WHERE session_id=?', (sid,)).fetchone()
            result['lead'] = self.lead_dict(lead)
            result['reviews'] = [dict(r) for r in db.execute('SELECT * FROM reviews WHERE session_id=?', (sid,))]
        return result

    @staticmethod
    def refresh_summary(db, sid):
        # Extractive interim summary, not an LLM-generated interpretation.
        rows = db.execute("SELECT content FROM messages WHERE session_id=? AND role='user' ORDER BY id DESC LIMIT 5", (sid,)).fetchall()
        summary = '\n'.join('- ' + r['content'][:500] for r in reversed(rows))
        db.execute('UPDATE sessions SET summary=?,updated_at=? WHERE id=?', (summary, now(), sid))

    def save_turn(self, sid, query, answer, metadata):
        with self.connection() as db:
            db.execute("UPDATE sessions SET status='active' WHERE id=?", (sid,))
            for role, content, meta in [('user', query, {}), ('assistant', answer, metadata)]:
                db.execute('INSERT INTO messages(session_id,role,content,metadata,created_at) VALUES(?,?,?,?,?)',
                           (sid, role, content, json.dumps(meta), now()))
            # Relevant inquiry establishes baseline interest; greetings do not.
            if metadata.get('is_institutional_inquiry'):
                db.execute('INSERT OR IGNORE INTO leads(session_id) VALUES(?)', (sid,))
            self.classify(db, sid, final=False)
            routing = metadata.get('routing', {})
            if routing.get('bypass_rag') and routing.get('escalate_to'):
                self.add_review(db, sid, routing['escalate_to'], metadata.get('predicted_intent', 'Staff assistance'))
            self.refresh_summary(db, sid)

    @staticmethod
    def add_review(db, sid, department, reason):
        rid, timestamp = str(uuid4()), now()
        cur = db.execute('INSERT OR IGNORE INTO reviews(id,session_id,department,reason,created_at) VALUES(?,?,?,?,?)',
                         (rid, sid, department, reason, timestamp))
        if cur.rowcount:
            db.execute('INSERT INTO notifications(id,review_id,created_at) VALUES(?,?,?)', (str(uuid4()), rid, timestamp))

    def contact_suggestions(self, sid):
        from contact_extraction import extract_contact_suggestions, MAX_MESSAGES

        with self.connection() as db:
            if not db.execute('SELECT id FROM sessions WHERE id=?', (sid,)).fetchone():
                raise KeyError(sid)
            reviewed = db.execute('SELECT reviewed_through_message_id FROM contact_suggestion_state WHERE session_id=?', (sid,)).fetchone()
            watermark = reviewed['reviewed_through_message_id'] if reviewed else 0
            rows = db.execute("SELECT id,role,content FROM messages WHERE session_id=? AND role='user' AND id>? ORDER BY id DESC LIMIT ?", (sid, watermark, MAX_MESSAGES)).fetchall()
            # For databases predating this update, never propose old messages
            # against an already-saved contact until a new message is sent.
            if reviewed is None:
                return dict(extract_contact_suggestions([]), reviewed_through_message_id=0, latest_user_message_id=0)
            latest = db.execute("SELECT COALESCE(MAX(id),0) FROM messages WHERE session_id=? AND role='user'", (sid,)).fetchone()[0]
        result = extract_contact_suggestions([dict(row) for row in reversed(rows)])
        result.update(reviewed_through_message_id=watermark, latest_user_message_id=latest)
        return result

    def save_contact(self, sid, values):
        with self.connection() as db:
            db.execute('INSERT OR IGNORE INTO leads(session_id) VALUES(?)', (sid,))
            # Full replacement form: explicit consent is never inferred from chat.
            fields = ['full_name', 'email', 'phone_number', 'program_of_interest', 'city', 'province', 'follow_up_consent']
            db.execute('UPDATE leads SET ' + ','.join(f'{k}=?' for k in fields) + ',consent_at=? WHERE session_id=?',
                       tuple(values.get(k) for k in fields) + (self.consent_timestamp(db, sid, values['follow_up_consent']), sid))
            latest = db.execute("SELECT COALESCE(MAX(id),0) FROM messages WHERE session_id=? AND role='user'", (sid,)).fetchone()[0]
            through = values.get('reviewed_through_message_id')
            through = latest if through is None else min(through, latest)
            db.execute('INSERT INTO contact_suggestion_state(session_id,reviewed_through_message_id) VALUES(?,?) ON CONFLICT(session_id) DO UPDATE SET reviewed_through_message_id=MAX(reviewed_through_message_id,excluded.reviewed_through_message_id)', (sid, through))
            status = db.execute('SELECT status FROM sessions WHERE id=?', (sid,)).fetchone()['status']
            self.classify(db, sid, final=status == 'finished')
            lead = db.execute('SELECT * FROM leads WHERE session_id=?', (sid,)).fetchone()
            if self.follow_up_eligible(lead):
                self.add_review(db, sid, 'Admissions', FOLLOW_UP_REASON)
            db.execute('UPDATE sessions SET updated_at=? WHERE id=?', (now(), sid))

    @staticmethod
    def consent_timestamp(db, sid, consent):
        row = db.execute('SELECT follow_up_consent,consent_at FROM leads WHERE session_id=?', (sid,)).fetchone()
        if not consent:
            return None
        return row['consent_at'] if row['follow_up_consent'] and row['consent_at'] else now()

    @staticmethod
    def follow_up_eligible(row):
        return bool(row and all(row[k] and row[k].strip() for k in ('full_name', 'email', 'phone_number')) and row['follow_up_consent'])

    @staticmethod
    def classify(db, sid, final):
        row = db.execute('SELECT * FROM leads WHERE session_id=?', (sid,)).fetchone()
        if not row:
            return
        if all(row[k] and row[k].strip() for k in ('full_name', 'email', 'phone_number')):
            category, reason = 'Valid', 'Complete name, email and phone number'
        elif final:
            category, reason = 'Invalid', 'Required contact details incomplete at completion'
        else:
            category, reason = 'General', 'Contact collection pending'
        db.execute('UPDATE leads SET category=?,reason=? WHERE session_id=?', (category, reason, sid))

    def finish(self, sid):
        with self.connection() as db:
            self.classify(db, sid, final=True)
            self.refresh_summary(db, sid)
            db.execute("UPDATE sessions SET status='finished' WHERE id=?", (sid,))

    @classmethod
    def lead_dict(cls, row):
        if row is None:
            return None
        result = dict(row)
        result['follow_up_eligible'] = cls.follow_up_eligible(row)
        return result

    def dashboard(self):
        with self.connection() as db:
            counts = {r['category']: r['total'] for r in db.execute('SELECT category,COUNT(*) total FROM leads GROUP BY category')}
            notifications = [dict(r) for r in db.execute('''SELECT n.*,r.session_id,r.department,r.reason,r.status
                FROM notifications n JOIN reviews r ON r.id=n.review_id ORDER BY n.created_at DESC''')]
            for notification in notifications:
                lead = db.execute('SELECT * FROM leads WHERE session_id=?', (notification['session_id'],)).fetchone()
                notification['follow_up_eligible'] = self.follow_up_eligible(lead)
                notification['notification_type'] = 'lead_follow_up' if notification['reason'] == FOLLOW_UP_REASON else 'escalation'
                notification['actionable'] = notification['status'] != 'Resolved' and (notification['notification_type'] != 'lead_follow_up' or notification['follow_up_eligible'])
            leads = [self.lead_dict(r) for r in db.execute('SELECT * FROM leads ORDER BY rowid DESC LIMIT 100')]
            origins = [dict(r) for r in db.execute('SELECT city,province,COUNT(*) total FROM leads GROUP BY city,province')]
        return {'lead_counts': counts, 'geographic_distribution': origins, 'leads': leads, 'notifications': notifications}

    def update_review(self, rid, status):
        with self.connection() as db:
            review = db.execute('SELECT * FROM reviews WHERE id=?', (rid,)).fetchone()
            if review and review['reason'] == FOLLOW_UP_REASON and status != 'Resolved':
                lead = db.execute('SELECT * FROM leads WHERE session_id=?', (review['session_id'],)).fetchone()
                if not self.follow_up_eligible(lead):
                    raise ValueError('Follow-up is unavailable: complete contact details and current consent are required.')
            return db.execute('UPDATE reviews SET status=? WHERE id=?', (status, rid)).rowcount

    def read_notification(self, nid):
        with self.connection() as db:
            return db.execute('UPDATE notifications SET is_read=1 WHERE id=?', (nid,)).rowcount
