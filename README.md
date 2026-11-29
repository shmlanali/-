# SHAMLAN AI 0.6.0

Owner-directed assistant with a Python orchestration core, SQLite memory, local/remote model support, open research connectors, bounded tools, declarative workflow learning, and guarded extension deployment. Python 3.11+. The core has no paid dependency; natural-language generation requires a configured local or remote model.

## Install and run

```bash
python -m pip install -e .
cp .env.example .env
# Set SHAMLAN_LOCAL_MODEL for local generation, or configure a remote advisor.
shamlan
shamlan-web
```

Open http://127.0.0.1:8080. The web server binds to localhost by default. Non-loopback binding is refused unless `SHAMLAN_WEB_TOKEN` is set; API clients must send `Authorization: Bearer <token>`. The browser page itself is intended for localhost. For public deployment, place it behind a properly configured reverse proxy with TLS, CSRF protection, rate limits and user authentication.

## Model configuration

For a zero-API-cost offline setup, install [Ollama](https://ollama.com), start it with `ollama serve`, then use the SHAMLAN web UI's **مكتبة الذكاء المحلي** panel or CLI commands `shamlan models`, `shamlan install-model qwen3.5:4b`, and `shamlan use-model qwen3.5:4b`. The catalog includes Qwen 3.5, DeepSeek-R1, Gemma 4, OpenAI gpt-oss 20B, and Qwen3-Coder 30B variants; choose based on available RAM and disk. Models are downloaded once into Ollama's local model store, not committed to GitHub. In a Codespace, offline inference works only while that Codespace and its downloaded model files remain available; opening the hosted Codespace itself still requires internet. After download, inference runs locally without an API key or internet connection. Internet is required for the initial model download. Start the Ollama service with `ollama serve` and SHAMLAN uses `http://127.0.0.1:11434/v1`. SHAMLAN calls the OpenAI-compatible `/chat/completions` endpoint. Run `shamlan doctor` to confirm the model is reachable before asking questions. The model download requires sufficient disk space and RAM; smaller models can be selected if the machine is constrained. Up to three additional advisors can be configured with `SHAMLAN_ADVISOR_1..3_BASE_URL/MODEL/API_KEY`. Keep credentials in local `.env`; never commit secrets. Recent dialogue and owner notes are not sent to remote advisors unless `SHAMLAN_SEND_CONTEXT_TO_ADVISORS=true`; the current question is sent to configured advisors.

## Multi-agent orchestration

SHAMLAN can use a cloud primary model configured with `SHAMLAN_PRIMARY_BASE_URL`, `SHAMLAN_PRIMARY_MODEL`, and optional `SHAMLAN_PRIMARY_API_KEY`, plus up to three OpenAI-compatible cloud advisors concurrently. The primary model receives retrieved memory context and independent advisor reports and produces the final synthesis. Each advisor receives only the current question; private memory and owner notes are not forwarded. A local model configured through `SHAMLAN_LOCAL_BASE_URL` and `SHAMLAN_LOCAL_MODEL` is used when no cloud primary is configured. If the primary model is unavailable, SHAMLAN returns the advisor reports separately rather than inventing consensus. Advisor outputs are untrusted suggestions, and agreement is not proof. Configure the cloud primary and advisor endpoints and keys in the local, git-ignored `.env` file or the web settings panel. This orchestration does not bypass provider rate limits, quotas, terms, or authentication.

## Capabilities

- `ask <question>`: retrieve memory, consult configured models, synthesize when a local model is available, and record outcomes. Prefix a bounded action with `نفذ مهمة <description>` to generate, validate, dry-run and execute an allow-listed workflow in one request; the result is returned to the caller.
- `research <query>`: query Wikipedia, Crossref, OpenAlex, arXiv and GitHub; source URLs and access timestamps are retained.
- `/calc 12*(4+3)` or `احسب 12*(4+3)`: bounded arithmetic evaluator.
- `/memory <query>`, `/research <query>`, `/status`, `/note <text>`: explicit tools. No arbitrary shell or Python execution is exposed. `language.generate` is available only inside approved declarative workflows and uses the configured local model. Workspace file operations are restricted to `SHAMLAN_WORKSPACE` (default `workspace/`); they can read/list and create new files, but cannot overwrite or delete.
- `learn-task <request>`: ask the configured local model or first configured advisor to generate a declarative workflow. Generated workflow JSON is validated against an allow-list and dry-run checked. Steps can pass earlier outputs with `{{step1}}`, `{{step2}}`, etc.; references to the current or a future step are rejected. By default, a successful workflow is activated automatically (`SHAMLAN_AUTO_APPROVE_WORKFLOWS=true`); set it to `false` to require owner approval.
- `skill-review <id> approve|reject`: owner approves or rejects a candidate when auto-approval is disabled. `skill-history <name>` and `skill-rollback <name>` inspect/restore previous versions. `run-skill <name> | <input>` runs only an approved workflow. Allowed steps: calculator, memory search, public research, status, and local language generation for translation, summarization and text transformations, plus confined workspace file read/list/create operations (no overwrite or delete).
- `learn-skill name | description | procedure`: store a manually defined reusable skill. `skills [query]` lists saved skills.
- `memory`, `errors`, `survival`: inspect short-term, verified, semantic, owner, error, experience, skill, and survival memory.
- `pending`, `review <id> approve|reject`: owner-controlled factual knowledge review.
- `models`, `install-model <model-id>`, `use-model <model-id>` manage the allow-listed offline Ollama model catalog; `status`, `doctor` (including local model connectivity), `evaluate`, `improve <candidate.py>`; `doctor` checks SQLite, model/advisor configuration, web binding and workflow readiness.
- `evolve <candidate.py> <extensions/target.py>`: transactional Python extension replacement. It requires baseline tests, syntax validation, and post-deployment tests; failed tests restore the prior file. Successful replacements retain backups under `data/evolution_backups/`. Use `rollback-extension <data/evolution_backups/file.bak> <extensions/target.py>` to restore a retained version after another regression-test pass. Protected core files cannot be targeted.

The web UI exposes ask (including `نفذ مهمة ...`), research, status, memory, explicit memory saving, bounded tool execution, workflow proposal/execution, and workflow history/rollback endpoints. It also includes a local model library panel for downloading and activating allow-listed Ollama models, plus a settings panel for up to three OpenAI-compatible advisors and an optional local model. Settings are written to the git-ignored `.env` file in the running workspace, not to the repository; API keys are never returned by the settings endpoint. After pulling an update, restart `shamlan-web` to load the new page. For workflow execution, enter `workflow-name | input` in the main box before pressing the workflow button.

## Memory and learning

SQLite stores session history, owner notes, candidate/verified/conflicted/rejected knowledge, evidence and source references, experiences, errors, semantic preferences, approved skills, survival outcomes and concise audit events. A separate durable learning database deduplicates recurring error fingerprints and stores success/failure evidence. Workflow success/failure counters and automatic runtime rollback feed the survival memory. Model output alone is never promoted to verified fact.

## Self-development boundaries

SHAMLAN now supports model-generated *declarative workflows* that are schema-validated and restricted to an allow-list; they are dry-run tested and auto-activated by default after allow-list validation; previous skill versions are retained for rollback. Set `SHAMLAN_AUTO_APPROVE_WORKFLOWS=false` to require owner approval. It also supports tested extension deployment with rollback. It does not autonomously rewrite its protected Python core or run arbitrary model-generated code. This is deliberate: a passing syntax check is not proof that arbitrary code is safe. Full autonomous core replacement would require a real OS/container sandbox, dedicated integration tests, security review and signed rollback artifacts.

## Tests

```bash
python -m unittest discover -s tests -v
```

GitHub Actions runs the suite on Python 3.11 and 3.12.
