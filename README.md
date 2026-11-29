# SHAMLAN AI

A private, owner-directed research and learning assistant. External language models are **advisors**, never the authority. SHAMLAN owns its memory, evaluates evidence, and decides what is worth retaining.

## Principles
- Owner instructions have priority within the system's safety and security boundaries.
- Advisors return suggestions only; they cannot write to memory or execute tools.
- Knowledge is stored only after a verification review.
- Every memory item records sources, confidence, usefulness, and review status.
- No paid API is required for the initial core.

## Current milestone
A Python standard-library foundation with:
- SQLite long-term memory
- evidence-based knowledge review
- advisor response comparison interface
- owner command handling
- local CLI

## Run in GitHub Codespaces
```bash
python --version
python -m shamlan_ai
``

No API keys are required for the initial milestone. Advisor integrations will be optional adapters and must be configured separately. Free services have quotas and can change their terms.

## Safety
The system does not claim that multiple agreeing models prove a statement true. It tracks independent sources, contradictions, and uncertainty. Tool execution and code changes require explicit owner approval.
