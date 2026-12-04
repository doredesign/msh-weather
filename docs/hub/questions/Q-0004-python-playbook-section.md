---
id: Q-0004
title: May the draft Python section (3.6) go into the guardrails playbook and set up pipeline/?
status: answered
ask: [peter]
raised: 2026-12-03
topics: [pipeline, testing, process]
answered: 2026-12-03
answer: "pipeline/ is set up per the draft, on Peter's 'do the stuff that's left' (ADR-0009). The draft is not yet copied into the global playbook."
---

The playbook has no Python part, and the pipeline is Python. The draft is `plans/drafts/playbook-python-section.md`; the config it was tested with is `plans/drafts/pipeline-pyproject.tested.toml`. In short: `pipeline/` gets its own `pyproject.toml` and `uv.lock` (hashes recorded), basedpyright in its strictest mode, Ruff with every rule set and Part 2's complexity ceilings, pytest in strict mode with branch coverage at 90%, and `npm run verify` chaining the Python checks. Everything runs through the uv already on this Mac; nothing new is installed. The pipeline's checks don't start until this is answered.
