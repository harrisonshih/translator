# translator: shared agent entry point

Purpose: Personal language-learning workflow.

Personal project; Google profile: **gwsp**. Model/provider changes do not
change account, data, or authorization boundaries.

## Canonical sources

- `CLAUDE.md`
- `NOTES.md`
- `README.md`

Use the personal account. Audio stays local; NOTES.md retains current pipeline state and setup blockers.

## Continuity

Run `agentctl context translator` to read this entry point, bounded existing state,
Git status, and recent provider-neutral handoffs. Read full project instructions
when the context is truncated. Source documents retain their original authority;
this file is a map, not an alternate data store.

This entry point was introduced on 2026-09-19. No domain backlog was reset or
declared complete. Determine the active outcome from the user's current request,
the current source documents, and the newest relevant verified handoff.

Record outcome, verification, decisions, and next action with
`agentctl handoff translator --provider PROVIDER --stdin`. Handoffs are local and
ignored by Git; keep sensitive payloads in their canonical stores. Shared
operating contract: `~/projects/workstation/WORKFLOW.md`.
