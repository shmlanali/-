# SHAMLAN AI 0.3.0

Owner-directed AI assistant with a local Python/SQLite core, layered conversational and factual memory, optional OpenAI-compatible or local model advisors, open research connectors, and guarded extension deployment. Python 3.11+. No paid API is required to start; natural-language generation requires a configured local or remote model.

## Install and run
```bash
python -m pip install -e .
cp .env.example .env
# configure at least one model endpoint if you want generated answers
shamlan
shamlan-web
```
Open http://127.0.0.1:8080. The web server binds to localhost by default. Do not expose it publicly without authentication, authorization, CSRF protection and TLS.

## Model configuration
For a local model, set `SHAMLAN_LOCAL_BASE_URL=http://127.0.0.1:11434/v1` and `SHAMLAN_LOCAL_MODEL=<installed-model-name>`. SHAMLAN calls the OpenAI-compatible `/chat/completions` endpoint. Separately, set `SHAMLAN_ADVISOR_1_BASE_URL`, `SHAMLAN_ADVISOR_1_MODEL`, and optionally `SHAMLAN_ADVISOR_1_API_KEY` for up to three additional advisors. Never commit `.env` or paste secrets into prompts. Recent dialogue and owner notes are not sent to remote advisors unless `SHAMLAN_SEND_CONTEXT_TO_ADVISORS=true`; the current question itself is sent to any configured advisor.

## Commands
- `ask <question>`: answer pipeline using verified memory, recent session context and configured advisors.
- `research <query>`: query Wikipedia, Crossref, OpenAlex, arXiv and GitHub.
- `memory [query]`, `pending`, `review <id> approve|reject`: inspect and explicitly promote/reject candidate knowledge.
- `advisors [question]`: consult and compare configured advisors.
- `errors [query]`, `survival [query]`: inspect durable error and outcome memory.
- `learn-skill name | description | procedure`: store a reusable procedure as a candidate; `skill-review <id> approve|reject` controls whether the answer engine may retrieve it. `skills [query]` lists saved skills.
- `status`, `evaluate`, `improve <file.py>`.
- `evolve <candidate.py> <extensions/target.py>`: guarded extension deployment. It checks baseline tests, candidate syntax, then the full regression suite; if post-deployment tests fail, it restores the prior extension file.

Arabic aliases are available for the main commands.

## Memory layers
SQLite stores short session history, owner notes, candidate/verified/conflicted/rejected knowledge, evidence and source references, experiences, errors, audit events, plus owner-reviewed reusable skills and a separate durable learning database for recurring error fingerprints and survival/outcome records. Candidate knowledge is never automatically promoted to verified facts. External model agreement is not proof.

## Self-development and safety boundaries
SHAMLAN can preserve outcomes, reuse verified memory, identify recurring failures, and deploy tested Python extensions with rollback. It does not currently rewrite or replace its own protected core autonomously, execute arbitrary shell commands, or learn new capabilities merely from a verbal request. Candidate extension files must be authored/provided and deployment is restricted to `extensions/`; the core remains protected. This is intentional until code generation, sandboxing, security review, behavioral evaluation and owner approval are implemented.
The web interface is a local prototype, not a production multi-user service. Advisor outputs are untrusted suggestions and cannot directly write memory or execute tools.

## Tests
`python -m unittest discover -s tests -v`. GitHub Actions runs the suite on Python 3.11 and 3.12.
