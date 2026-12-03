<!-- agent-workflow:start -->
## Agent workflow

This repository uses the `agent-workflow` plugin: one central backlog, agents that add to it, agents that work it, a verify gate before any agent talks to a person, and a person who reviews and merges.
The project's own settings are `.claude/workflow.md` (read it before planning work) and `.claude/workflow.json`.

- **Verify**: run `workflow-verify` from the repo or worktree root before you touch anything, and after each stage. A hook refuses to end a turn once (a session's and a subagent's alike), after a watched file changed, until verify has passed since; if you stop on purpose, or the edits are not yours, say so and stop again.
- **Backlog**: `.claude/backlog/backlog.md` is the to-do list, and the `agent-workflow:backlog` skill says how it works. Load the skill before proposing what to work on next. A defect found outside your task is added there (its number from `workflow-next-item`), not fixed on the side.
- **Rules**: `.claude/rules/<topic>.md` holds the lessons per subsystem and loads itself when you open a matching file. When a mistake is corrected, add one short bullet to the matching file.
- **Branches**: one task per branch off the main branch; a person reviews and says when to merge. Never commit to the main branch directly, and never merge the branch you are on into itself (a hook refuses that).
- **Unattended runs**: `/loop /agent-workflow:bughunt 4h` fills the backlog, `/loop /agent-workflow:overnight 8h` works it, `/agent-workflow:overnight report` is the morning review, and `/agent-workflow:get-it-done` finishes a run on the workers' own recommendations. `/agent-workflow:literature <topic>` turns papers into ranked ideas (`.claude/ideas/`).
<!-- agent-workflow:end -->
