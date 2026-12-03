# Agent workflow for this project

This file is the project-specific half of the workflow skills (`backlog`, `ideas`, `literature`, `overnight`, `get-it-done`, `bughunt`).
The skills are generic; everything they need to know about this project is here or in `workflow.json` beside this file.
`/agent-workflow:workflow-setup` fills both in; after that, keep this file short and true.
Every section below is read by unattended agents that cannot ask a question, so write each one as an instruction.

## The project

TODO: one paragraph. What the project is, who uses it, and what "correct" means here.

## Ranking rule

How the backlog is ordered, top first.
The default below is a sensible start; replace it with the project's own order of work.

1. A broken `verify` on the main branch.
2. A defect a user can meet, by how many users meet it and how badly.
3. A defect only a developer or a test can meet.
4. Features, in the order the project's plan gives.
5. Cleanups and speed-ups, only with a stated budget the code is currently missing.

## Verify

The command is `verify.command` in `workflow.json`.
Always run it through the wrapper, from the repo or worktree root: `workflow-verify`.
The wrapper writes the full log to `.claude/state/verify.log`, prints only its tail, and records a pass for the Stop hook.
TODO: how long a run takes, and anything a reader of a failure should know.

## Worktree setup

How an agent builds and tests in a fresh git worktree, ideally without network.
TODO: for example `python3 -m venv .venv && .venv/bin/pip install -e .`, or `npm ci --prefer-offline`, or "nothing to do".

## Human checks

What an agent here cannot judge alone, so a branch that changes it ends as `needs-check` and not `ready`.
TODO: for example "anything visible in the UI", "anything audible", "anything on real hardware", or "none".
A handover for such a change says what to look at, where, what it should look like, what was measured, and what could not be verified.

## Exclusive resources

Resources only one agent may use at a time (a device, a port, a database, a GPU).
An agent takes one with `mkdir <run-dir>/<name>.lock`, which succeeds for one agent only, retries every few minutes, and removes it with `rmdir` when done.
TODO: list them, or write "none".

## Bug hunt beats

One hunter takes one beat.
The paths are where it starts reading, not a fence; the rule file is the one it reads first (`.claude/rules/<file>`, or "none").

| Beat | What it covers | Rule file |
|---|---|---|
| `core` | TODO | none |
| `io` | everything read from a file, a network or a user: truncated, forged and hostile input | none |
| `tests` | the tests and tools themselves: a check that cannot fail, a tool that passes when it should fail | none |

## Never

Project-specific things no unattended agent may do, in addition to the skills' own lists.

- Change a file marked as generated, or a `CHANGELOG.md`.
- TODO: add the project's own (a directory another tool owns, a deploy, a data file that must not move).
