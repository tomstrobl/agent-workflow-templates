# Agent workflow templates

Claude Code skills, hooks and rules for one workflow that fits any repository:

```
 agents add  ──►  backlog  ──►  agents work it  ──►  agents test it  ──►  a person reviews
 bug hunters      one central    one task each,       code must pass       and merges what
 literature       to-do list,    in a fresh           verify before        they pick
 readers          ranked         context              they talk to you
```

The project-specific half is two files the setup fills in, `.claude/workflow.json` and `.claude/workflow.md`; everything else is generic and can be updated from this repository later.

## What is in it

| Piece | What it does | How you start it |
|---|---|---|
| `backlog` skill | The central to-do list. Ranked by the project's own rule; every item carries its evidence; numbers are never reused; declined items stay as guards. | `/backlog`, or "what should I work on next?" |
| `bughunt` skill | Unattended bug hunt. One main agent dispatches hunters, one subsystem ("beat") each, in their own worktrees. They measure and fix nothing; a last agent removes duplicates, re-runs the worst findings, and writes one backlog item with repro programs on a branch. | `/loop /bughunt 4h`, then `/bughunt report` |
| `overnight` skill | Works the backlog while you sleep. A planner queues the most important tasks; the main agent only orchestrates (collect finished workers, stop tasks after X h, start the next task, stop at the deadline); each worker gets one task, a fresh context, its own worktree and branch. Never pushes to main, never asks mid-run, never touches files the run did not create. | `/loop /overnight 8h`, then `/overnight report` |
| Morning report | A fresh agent reads every task file and writes one HTML report (works on a phone) that sorts branches into "check these myself" (decisions, human checks) and "clear fixes, merge on the numbers", with a risk check for overlapping files. You decide per branch; the agent merges. | `/overnight report` |
| `literature` skill | Agents find papers online, verify each one, add them to your Zotero collection with PDFs, write what they offer into `docs/literature/<topic>.md`, rebuild a linked Markdown vault (ZenNotes or Obsidian) whose graph links papers by citation, and turn what is worth building into ideas. | `/literature <topic>` |
| `ideas` skill | The ideas from the literature, ranked by how often the vault's papers cite the papers behind them. The overnight planner takes them when you ask (`/loop /overnight 8h ideas`). | `/ideas` |
| `.claude/rules/` | One file of lessons per topic. A file loads itself when an agent opens a matching file, so a mistake found once is not repeated. | automatic |
| `verify_gate.py` hook | No finished turn without verify: if the session changed a watched file, the first attempt to stop is refused until `python3 .claude/hooks/verify.py` has passed since. The second attempt always goes through, so an agent can still stop to ask you. | automatic |
| `self_merge_guard.py` hook | Refuses `git merge <branch>` while `<branch>` is checked out, which prints "Already up to date" and moves nothing. | automatic |
| `workflow-setup` skill | Reads the repository, fills in the two configuration files, writes a rules file per subsystem, proves the verify command and the hooks work, and seeds the backlog. | `/workflow-setup` |

## Install into a project

```sh
git clone https://github.com/<you>/agent-workflow-templates.git ~/Documents/GitHub/agent-workflow-templates
~/Documents/GitHub/agent-workflow-templates/install.sh /path/to/project
cd /path/to/project && claude     # then type: /workflow-setup
```

`install.sh` copies `template/.claude/` into the project without overwriting anything, merges the two hooks into `.claude/settings.json`, adds the run-state folders to `.gitignore`, and appends a short "Agent workflow" section to `CLAUDE.md` between markers.
`/workflow-setup` then does the project-specific part on a branch and asks you only what the repository cannot tell it: the ranking rule, what needs a human check, and whether to set up the literature skills.

To take a newer version of the generic files later, run `install.sh /path/to/project --update`.
It replaces skills and hooks that changed, and never touches what the project owns: `workflow.json`, `workflow.md`, the backlog's list, the rules files and the ideas ranking.

## Requirements

- Claude Code with skills, hooks, subagents in worktrees and `/loop` (for unattended runs).
- `git` and `python3` (3.9 or newer, standard library only).
- A remote the agents can push branches to (for `overnight` and `bughunt`).
- Unattended runs need a session that does not prompt for permission: auto mode, or an allowlist for git, your build and test commands, and `python3 .claude/hooks/verify.py`.
- For `literature` only: Zotero 7 or newer with its local API, `zotero-cli` (`uv tool install zotero-mcp-server`, then `zotero-mcp authorize-local` once), `pdftotext` (poppler), and Python 3.11 to 3.13 for the PDF converter, which `setup_venv.sh` installs into `~/.cache/claude-workflow/literature-venv`.

## Configuration

`.claude/workflow.json` (read by the hooks and scripts):

| Key | Meaning |
|---|---|
| `project` | The name used in notes and the vault's hub folder. |
| `main_branch`, `remote` | Where branches start and are pushed. |
| `verify.command` | One command, from the repo root, that exits 0 only when everything a reviewer cares about passes. |
| `verify.watch`, `verify.ignore` | `fnmatch` patterns (`*` also matches `/`) for files whose change must be verified before a turn ends. |
| `overnight.*`, `bughunt.*` | Branch prefixes, workers at a time, minutes per task, grace after the deadline. |
| `literature.*` | Whether it is on, the Zotero collection and folder, the vault folder, the documents folder, and up to seven topics. |

`.claude/workflow.md` (read by the agents): what the project is, the ranking rule, how to verify, how to set up a fresh worktree, what needs a human check, which resources only one agent may use at a time, the bug hunt beats, and what no unattended agent may do.

## Known limits

- The verify gate charges a watched file to a session when the file changed after that session began. Two interactive sessions in one checkout therefore charge each other's edits. When that happens, the agent says the edits are not its own and stops again, and the gate lets the second stop through. Unattended agents do not have this problem, because each one works in its own worktree.
- The harness refuses writes from a worktree subagent outside its worktree, and it deletes a subagent's worktree that holds no commit. So hunters commit their findings on a scratch branch, workers always leave a commit, and the orchestrators copy the reports out.

## Run state

Runs keep their state in `.claude/overnight/<run-id>/`, `.claude/bughunt/<run-id>/` and `.claude/state/`, all ignored by git.
A run's `run.md` is its whole state, so a session that died can be picked up by the next one.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

The suite installs the template into throwaway git projects and checks the installer (idempotent, keeps your edits), the verify gate (refuses after an edit, passes after verify, charges committed and deleted files, ignores files the test run itself writes, works per worktree), the merge guard, and the literature pipeline on fixture data (vault build, link check, idea ranking, refusal to overwrite an edited note).
No network and no Zotero needed.
