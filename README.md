# SHAMLAN AI 0.3.0

Owner-directed AI assistant with a Python core, SQLite memory, open research connectors, optional local LLM, and guarded extension deployment. Python 3.11+. No paid API is required by the core.

## Install and run

```bash
python -m pip install -e .
shamlan
shamlan ask "اشرح لي ..."
shamlan research "retrieval augmented generation"
shamlan memory "..."
shamlan status
shamlan evaluate
shamlan-web
```

Open the local UI at http://127.0.0.1:8080. The web server binds to localhost by default. Do not expose it publicly without authentication, authorization, TLS, and request protections.

## Enable question answering with a local model

The built-in core does not contain a foundation model. To get generated answers rather than the explicit offline fallback, run a local OpenAI-compatible inference server (for example Ollama), then set these values in `.env`:

```dotenv
SHAMLAN_LOCAL_BASE_URL=http://127.0.0.1:11434/v1
SHAMLAN_LOCAL_MODEL=your-installed-model
SHAMLAN_MEMORY_PATH=data/shamlan_memory.sqlite3
```

The answer engine retrieves relevant owner-reviewed knowledge, semantic memory, owner preferences, and resolved error notes before asking the local model. Model output is saved as conversation history, not promoted to verified knowledge. If the local model is unavailable, SHAMLAN reports the failure rather than inventing an answer.

Optional OpenAI-compatible advisors can be configured separately with `SHAMLAN_ADVISOR_1..3_BASE_URL/MODEL/API_KEY`. Advisor outputs are untrusted suggestions; agreement is not proof. Keep API keys in the local `.env` file and never commit secrets.

## Memory architecture

SQLite maintains:
- Short-term, session-scoped conversation history.
- Owner-reviewed knowledge with candidate, verified, conflicted, and rejected states.
- Semantic memory for preferences and durable facts.
- Owner instructions and preferences.
- Experience records and resolved/unresolved error memory.
- Source URLs with access timestamps.
- Survival/deployment records and reusable skill records.
- Concise audit events (not hidden model reasoning).

Candidate knowledge is never automatically promoted. A model answer alone is not independent evidence. Use `pending` and `review <id> approve|reject` to manage candidate facts.

## Guarded self-evolution

`improve <candidate.py>` performs isolated syntax validation only.

`evolve <candidate.py> <extensions/module.py>` supports transactional replacement of an extension:
1. Requires a candidate Python file inside the project.
2. Requires a target under `extensions/`; core modules and application configuration are protected.
3. Runs the existing regression suite before deployment.
4. Stages the replacement and atomically swaps it into place.
5. Runs regression tests again and restores the previous file if they fail.

This is a guarded deployment mechanism, not an autonomous code-writing model. SHAMLAN does not execute arbitrary shell commands, bypass security controls, or modify its protected core merely because a prompt requests it. A model/coding agent must first produce a candidate file; the evolution pipeline validates and deploys only within the extension boundary.

## Research

Connectors query Wikipedia, Crossref, OpenAlex, arXiv, and GitHub public repositories. Provider failures are isolated; partial results are returned and source URLs are stored. Search results are leads, not verified facts.

## Commands

`ask`, `research`, `memory`, `advisors`, `status`, `evaluate`, `improve`, `evolve`, `note`, `pending`, and `review` are available in English; Arabic aliases include اسأل، ابحث، ذاكرة، مستشارون، حالة، قيّم، حسّن، طوّر، توجيه، انتظار، راجع.

## Tests

```bash
python -m unittest discover -s tests -v
```

GitHub Actions tests Python 3.11 and 3.12.
