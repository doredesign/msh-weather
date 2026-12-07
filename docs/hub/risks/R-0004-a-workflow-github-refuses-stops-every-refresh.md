---
id: R-0004
title: A refresh workflow GitHub cannot parse stops every refresh, with nothing on the page to say so
status: mitigating
likelihood: medium
impact: high
topics: [pipeline, testing, process]
mitigation: src/lib/workflowFiles.test.ts parses every workflow as GitHub does, duplicate keys refused, in npm run verify and so before every commit. The page's refreshed line shows the data's age.
---

Realized once, 2026-12-05: commit 1c9ebd1 (plan 08, stage B2) pasted the new `ground` upload step into the middle of the `state` upload's `with:` block, so `if-no-files-found` and `retention-days` appeared twice. GitHub refused the file (run 47460543582, "a workflow file issue", 0 s), and would have refused the Worker's 12:52 UTC dispatch too: no refresh at all, while every local check passed, because none read the workflow.

The fix restores the `state` upload's own two lines and gives the `ground` upload its own. The test that now guards it failed on the broken file first.

What it cost: no refresh ran from 2026-12-05 12:52 UTC until the fix (commit 32a82c0) was pushed at 18:37 UTC on 2026-12-07, six cron dispatches in all; `gh run list` shows none, and the live `data.json` stayed at 2026-12-04 23:06 UTC. The page's refreshed line said so ("more than a day old"), but nothing alerted anyone.

Restored: the first run on the fixed workflow (47894165906, started by hand at 18:44 UTC on 2026-12-07) passed, every job.

Left open: a workflow GitHub accepts but that fails at run time is caught only by the run itself. The live page's "refreshed" line grows stale, and R-0002's watch on the cron applies.
