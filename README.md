# SHAMLAN AI

Owner-directed research and verified-memory assistant. Python 3.11+, zero required paid APIs, SQLite and standard-library core.

## Install and run
```bash
python -m pip install -e .
shamlan
# or one-shot commands:
shamlan ask "What should I research?"
shamlan research "retrieval augmented generation"
shamlan status
shamlan evaluate
# Arabic dark web UI, bound to localhost by default:
shamlan-web
```
Open http://127.0.0.1:8080. Set SHAMLAN_WEB_HOST only if you deliberately want to expose the service; do not expose it publicly without authentication and TLS.

## Commands
`ask`, `research`, `memory`, `advisors`, `status`, `evaluate`, `improve`, `evolve`, `note`, `pending`, and `review` are available in English; Arabic aliases include اسأل، ابحث، ذاكرة، مستشارون، حالة، قيّم، حسّن، طوّر.

## Advisors
Copy `.env.example` to `.env` and configure optional OpenAI-compatible endpoints. No advisor or API key is required for the local core. A provider may be free, local, quota-limited, or change its terms. Do not place secrets in prompts or commit `.env`.

## Memory and verification
SQLite stores short-session messages, candidate/verified/conflicted/rejected knowledge, owner notes, experiences, errors, source URLs and access timestamps, and audit events. Candidate knowledge is never promoted automatically: explicit owner review is required. Evidence scoring is triage, not a truth oracle. A model response by itself is not independent evidence. Legacy SQLite knowledge rows are migrated additively and preserved.

## Ownership and safety
- Advisor responses are untrusted inputs; advisors cannot call tools or write memory.
- No API keys are printed or logged.
- Core files are not modified by `improve` or `evolve`; these commands only compile-check a candidate Python file in an isolated interpreter. Deployment remains an owner action.
- Research connectors fail independently; partial results are returned if a provider is unavailable.
- The web interface is a minimal local interface, not a production multi-user service.

## Tests
`python -m unittest discover -s tests -v`. GitHub Actions runs the suite on Python 3.11 and 3.12 for pushes and pull requests.
