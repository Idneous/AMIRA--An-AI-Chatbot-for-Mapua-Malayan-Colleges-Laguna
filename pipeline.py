"""Drop-in replacement for Phase 1 pipeline.py; app.py/store.py stay unchanged."""
import os
from functools import lru_cache


@lru_cache(maxsize=1)
def contextual_service():
    from rag_service import ConversationRAG, GroundedAnswer, Plan
    from langchain_ollama import ChatOllama
    # Reuse the exact model, embedding function and collections from your bot.
    from bot import admissions_db, marketing_db, classify_intent, llm
    contextual_llm = ChatOllama(
        model=os.getenv('AMIRA_CHAT_MODEL', llm.model),
        base_url=os.getenv('AMIRA_OLLAMA_URL', llm.base_url or 'http://localhost:11434'),
        temperature=0,
        num_ctx=int(os.getenv('AMIRA_NUM_CTX', '8192')),
    )
    raw_distance = os.getenv('AMIRA_MAX_DISTANCE')
    return ConversationRAG(
        planner=contextual_llm.with_structured_output(Plan, method='json_schema'),
        answerer=contextual_llm.with_structured_output(GroundedAnswer, method='json_schema'),
        classifier=classify_intent,
        stores={'admissions': admissions_db, 'marketing': marketing_db},
        k=int(os.getenv('AMIRA_RETRIEVAL_K', '3')),
        max_distance=float(raw_distance) if raw_distance else None,
    )


def run_pipeline(query, history):
    mode = os.getenv('AMIRA_PIPELINE', 'demo')
    if mode == 'contextual':
        return contextual_service().run(query, history)
    if mode == 'legacy':
        from bot import run_amira_pipeline
        answer, metadata = run_amira_pipeline(query)
        metadata = dict(metadata)
        metadata['is_institutional_inquiry'] = query.strip().lower().rstrip('!.') not in {'hi', 'hello', 'hey', 'thanks', 'thank you'}
        return answer, metadata
    if mode != 'demo':
        raise ValueError('AMIRA_PIPELINE must be demo, legacy or contextual')
    return (
        'Demo mode: your message will be saved. Institutional answers require connecting your AMIRA pipeline. '
        'If you want counselor follow-up, you can complete the optional contact form.',
        {'mode': 'demo', 'is_institutional_inquiry': False, 'routing': {'bypass_rag': False}},
    )
