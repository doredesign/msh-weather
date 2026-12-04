---
id: R-0002
title: The refresh stops when the Worker's GitHub token expires or is revoked
status: open
likelihood: medium
impact: medium
topics: [pipeline, hosting, security]
mitigation: A token with no expiry or a calendar reminder before it ends; every failed dispatch throws, so Workers Logs record GitHub's answer
---

Since ADR-0016 the Worker's Cron Trigger starts every refresh with the fine-grained token `GITHUB_DISPATCH_TOKEN`. If it expires, is revoked, or loses Actions: write, GitHub answers 401 or 403, no run starts, and nothing else does. It would show as Workers Logs errors on the `scheduled` handler and, a day later, as the page's note that its data is more than a day old. The fix is a new token and `npx wrangler secret put GITHUB_DISPATCH_TOKEN` (docs/One-time-setup.md); a run by hand (`gh workflow run refresh`) fills the gap meanwhile. Plan 06 left alerts out on purpose.
