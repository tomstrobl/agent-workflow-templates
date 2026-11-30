<!-- agent-workflow:start -->
## Agent workflow

This repository uses the agent workflow from `agent-workflow-templates`: one central backlog, agents that add to it, agents that work it, a verify gate before any agent talks to a person, and a person who reviews and merges.
The project-specific settings are `.claude/workflow.md` (read it before planning work) and `.claude/workflow.json`.

- **Verify**: run `python3 .claude/hooks/verify.py` from the repo or worktree root before you touch anything, and after each stage. A Stop hook (`.claude/hooks/verify_gate.py`) refuses to end a turn once, after a watched file changed, until verify has passed since; say so and stop again if you stop on purpose.
- **Backlog**: the `backlog` skill is the to-do list. Load it before proposing what to work on next. A defect found outside your task is added there, not fixed on the side.
- **Rules**: `.claude/rules/<topic>.md` holds the lessons per subsystem and loads itself when you open a matching file. When a mistake is corrected, add one short bullet to the matching file.
- **Branches**: one task per branch off the main branch; a person reviews and says when to merge. Never commit to the main branch directly, and never merge the branch you are on into itself (`.claude/hooks/self_merge_guard.py` refuses that).
- **Unattended runs**: `/loop /bughunt 4h` fills the backlog, `/loop /overnight 8h` works it, `/overnight report` is the morning review. `/literature <topic>` turns papers into ranked ideas (the `ideas` skill).
<!-- agent-workflow:end -->
