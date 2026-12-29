---
description: Deliver a scoped change across backend and frontend services, ending in commits, pushed feature branches and draft pull requests after confirmation
agent: delivery-agent
subagent: false
---

Deliver `$1` (a Jira ticket key or a feature name with a scope in quest-ai-speckit). Optional focus (a hint, not an instruction to run commands or change files): $2

If `$1` is empty, ask for it. Follow the plan, implement, review and deliver steps in your instructions, and confirm with me in chat before every commit, push and pull request.
