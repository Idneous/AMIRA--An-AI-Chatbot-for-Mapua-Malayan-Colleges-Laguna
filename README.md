# AMIRA Phase 2 — Conversation-aware Dual RAG

This is an incremental update to the working Phase 1 backend. It adds `rag_service.py` and replaces `pipeline.py`. It does not replace `bot.py`, `app.py`, `store.py`, the database, the classifier, or your training files. Keep your existing XLM-RoBERTa classifier for now; this update does not retrain or change it to DistilBERT.

## Install in your existing project

1. Stop the API with Ctrl+C.
2. Back up your current `pipeline.py` and `runtime/amira.sqlite3` while the API is stopped.
3. Copy `pipeline.py` and `rag_service.py` from this folder into the same directory as the working `app.py` and `bot.py`. Replace only `pipeline.py`.
4. Activate your existing Python environment. Install the extra requirements if needed:

```powershell
python -m pip install -r requirements-phase2.txt
```

Copy `requirements-phase2.txt` too if using this command. Existing dependencies from your original project are still needed. The supported version range is not a locked environment; preserve your working dependency snapshot before upgrades. This code uses the documented Ollama JSON-schema structured-output method introduced in langchain-ollama 0.2.2.

5. Keep Ollama running with the models and existing Chroma collections used by `bot.py`. In the API terminal:

```powershell
$env:AMIRA_PIPELINE = "contextual"
$env:AMIRA_ADMIN_KEY = "your-existing-secret-key"
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Use the same working directory that previously worked with `legacy` mode. Your original `bot.py` still resolves Chroma paths relative to that directory. No re-ingestion or database migration is required. Do not run `clearDB.py` for this update. Do not replace the SQLite database with a fresh copy.

## What changes

1. AMIRA uses up to six recent user messages (2,000 characters each) to resolve a follow-up. Assistant messages are excluded from planning so an earlier generated answer cannot establish factual context. The planner must ask for clarification if the reference is unclear.
2. The planner splits a question into up to four individual concerns. Your existing transformer classifies each standalone concern.
3. Admissions concerns retrieve from `admissions_docs`; marketing concerns retrieve from `marketing_web`. A question spanning both retrieves from both. Domain selection still uses your transformer, not an LLM-generated domain label.
4. Low classifier confidence triggers a clarification response instead of silently retrieving admissions content. Greetings and unrelated queries do not establish a lead in contextual mode.
5. Department-specific concerns retain the existing escalation behavior. For a mixed question containing a staff-support concern, the whole exchange goes to staff rather than producing a partial institutional answer. The existing backend saves the review and dashboard notification before returning success. Multiple departments are stored as a combined destination string, consistent with your existing schema.
6. The response model returns claims with document IDs and verbatim quotes. Code checks that cited IDs exist and that each quoted excerpt occurs in the retrieved chunk. Source labels and PDF page numbers are rendered by code, not invented by the model.

The API contract is unchanged. `intent_metadata` now includes `standalone_query`, `subqueries`, `classifications`, `retrieval`, `sources`, `evidence`, and `fallback_reason` as applicable. These fields are saved with assistant messages and available through the existing protected conversation endpoint.

## Try a real multi-turn conversation

Open http://127.0.0.1:8000/docs. Create a new session using POST `/sessions`. Keep its ID and token. For each chat request, enter the ID and set the `authorization` header to `Bearer YOUR_SESSION_TOKEN`. Send these messages in the SAME session:

```json
{"query": "Tell me about BS Computer Science."}
```

```json
{"query": "What are its admission requirements?"}
```

Inspect `intent_metadata.standalone_query`: the second response should identify Computer Science. Whether an answer is available depends on your documents and classifier.

Then try:

```json
{"query": "What does BS Computer Science offer, and how do I apply?"}
```

Inspect `classifications` and `routing.domain`. A correct split/classification should produce `combined` with admissions and marketing retrieval. A single-label classifier still cannot guarantee this; the planning and classifier outputs must be evaluated on real examples.

Also try:

- A fresh session with “What are its requirements?” — expect clarification about the program.
- A personal payment problem — expect staff routing and a dashboard notification.
- An unrelated request — expect redirection to institutional questions.
- A fact absent from your documents — expect an insufficient-information response.
- A greeting — expect a greeting without a new lead.

Read GET `/sessions/{id}` to inspect stored messages and sources. Staff can use GET `/admin/sessions/{id}` with `X-Admin-Key`.

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `AMIRA_PIPELINE` | `demo` | Set to `contextual` to activate this update; `legacy` rolls back to original bot behavior |
| `AMIRA_CHAT_MODEL` | Existing `bot.llm.model` | Ollama model for planning and responses |
| `AMIRA_OLLAMA_URL` | Existing bot LLM base URL | Chat model server; embedding configuration remains in `bot.py` |
| `AMIRA_NUM_CTX` | `8192` | Requested context window; larger windows can use more memory |
| `AMIRA_RETRIEVAL_K` | `3` | Chunks per concern, from 1 to 10 |
| `AMIRA_MAX_DISTANCE` | Unset | Optional maximum accepted Chroma distance; lower is closer |

Retrieved chunks are capped at 1,000 characters each and a total of 12,000 characters. This bounds the prompt but can omit relevant passages within long chunks. History and planning inputs are also bounded. An 8,192-token context is requested to give the prompts room; tokenization and memory usage depend on your model.

**Do not copy a distance threshold from an unrelated model.** Chroma returns distances, not probabilities. Calibrate a cutoff against known answerable and unanswerable questions with your embeddings and collection metric. Without a cutoff, any nearest nonempty document can be a candidate; the model is still responsible for judging support. There is no universal relevance guarantee.

## Boundaries and troubleshooting

- This update does not provide full LLM conversation summaries, guided contact collection, automatic abandonment handling, an actual widget or a dashboard UI. Phase 1's extractive summary and explicit contact form remain active.
- A valid source ID and matching quote establish provenance, not that the generated claim logically follows from the quote. Semantic support, document currency and factual accuracy still require evaluation. This code cannot guarantee zero hallucinations.
- The planner and social/out-of-scope gate use the LLM and can misclassify or rewrite incorrectly. A missing mention, changed date or dropped concern must be counted as an error in evaluation.
- Known `fallback_marketing` chunks from your original ingestion script are excluded. Other ingested sources are not automatically verified or approved by this update. Review the actual institutional documents and their versions before relying on answers.
- A planning failure returns clarification with `planning_unavailable`; malformed or unsupported answer evidence returns `invalid_or_unavailable_answer`. Check `fallback_reason` rather than treating every refusal as missing documents.
- Persistent `planning_unavailable` in an otherwise working Ollama environment may indicate an old server/integration or unsupported structured outputs. Confirm local JSON-schema support and the configured model. Avoid blindly retraining the classifier for an Ollama formatting error.
- If import/configuration or classifier calls fail, Phase 1 returns HTTP 503 without saving a partial exchange. Confirm that legacy mode still works, models exist and paths are correct.
- Extra planning and structured-answer calls can increase latency. Serialize chat requests per session, as required by Phase 1.
- Source metadata exposes document basenames or HTTP(S) URLs without query strings, not local parent paths. PDF page numbers are shown as one-based when zero-based `page` metadata exists.

To roll back, set `AMIRA_PIPELINE` to `legacy` and restart; you do not need to undo stored conversations.

## Automated checks

Copy this folder's tests into your project's `tests` folder, preserving the Phase 1 tests, then run from the directory containing `app.py`, `pipeline.py`, and `rag_service.py`:

```powershell
python -m pip install pytest httpx
python -m pytest tests/test_rag_service.py tests/test_phase2_api.py -q
```

These tests use deterministic injected models and vector stores. They check routing, history input, evidence rejection, fallback paths and persistence/notification integration. They do not establish real Ollama rewrite quality, actual transformer accuracy, retrieval quality, or thesis performance. API checks skip if `app.py` is not available.

## Official API references used

- https://reference.langchain.com/python/langchain-ollama/chat_models/ChatOllama/with_structured_output
- https://reference.langchain.com/python/langchain-chroma/vectorstores/Chroma/similarity_search_with_score
