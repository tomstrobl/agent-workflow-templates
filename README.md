# agent-workflow

A Claude Code plugin for one workflow that fits any repository:

```
 agents add  ──►  backlog  ──►  agents work it  ──►  agents test it  ──►  a person reviews
 bug hunters      one central    one task each,       code must pass       and merges what
 literature       to-do list,    in a fresh           verify before        they pick
 readers          ranked         context              they talk to you
```

The plugin holds the skills, hooks and scripts.
A project holds only its own state: its settings, its backlog, its ideas and its lessons, all in `.claude/`, created by `/agent-workflow:workflow-setup`.

## Install

You need read access to this repository, and git must be able to clone it without a prompt (once per machine: `gh auth login`, then `gh auth setup-git`).

In Claude Code (2.1.275 or later):

```
/plugin install agent-workflow --marketplace tomstrobl/agent-workflow-templates
```

Or in two steps, which works in any version:

```
/plugin marketplace add tomstrobl/agent-workflow-templates
/plugin install agent-workflow@agent-workflow-templates
```

From a shell: `claude plugin marketplace add tomstrobl/agent-workflow-templates`, then `claude plugin install agent-workflow@agent-workflow-templates --scope user` (every project) or `--scope project` (written to the project's `.claude/settings.json`, so everyone in the repository is offered it).

Then, in each project:

```
/agent-workflow:workflow-setup
```

It works on a branch, reads the repository, asks you only what it cannot tell (the ranking rule, what needs a human check, whether to set up literature), proves the verify gate works, and seeds the backlog.

### Updates

Third-party marketplaces do not update by themselves.
Turn on auto-update under `/plugin` > Marketplaces, or run `claude plugin marketplace update agent-workflow-templates` and `claude plugin update agent-workflow@agent-workflow-templates`, then restart Claude Code.
A new release is a new `version` in `.claude-plugin/plugin.json`.

## What is in it

| Skill | What it does | How you start it |
|---|---|---|
| `backlog` | The rules of the central to-do list, `.claude/backlog/backlog.md`. Ranked by the project's own rule; every item carries its evidence; numbers are never reused; declined items stay as guards. | `/agent-workflow:backlog`, or "what should I work on next?" |
| `bughunt` | Unattended bug hunt. One main agent dispatches hunters, one subsystem ("beat") each, in their own worktrees. They measure and fix nothing; a last agent removes duplicates, re-runs the worst findings, and writes one backlog item with repro programs on a branch. | `/loop /agent-workflow:bughunt 4h`, then `/agent-workflow:bughunt report` |
| `overnight` | Works the backlog while you sleep. A planner queues the most important tasks; the main agent only orchestrates (collect finished workers, stop tasks after X h, start the next task, stop at the deadline); each worker gets one task, a fresh context, its own worktree and branch. Never pushes to main, never asks mid-run, never touches files the run did not create. A run whose session died is picked up by the next one. | `/loop /agent-workflow:overnight 8h` |
| Morning report | A fresh agent reads every task file and writes one HTML report (works on a phone) that sorts branches into "check these myself" (decisions, human checks) and "clear fixes, merge on the numbers", with a risk check for overlapping files. You decide per branch; the agent merges. | `/agent-workflow:overnight report` |
| `literature` | Agents find papers online, verify each one, add them to your Zotero collection with PDFs, write what they offer into `docs/literature/<topic>.md`, rebuild a linked Markdown vault (ZenNotes or Obsidian) whose graph links papers by citation, and turn what is worth building into ideas. | `/agent-workflow:literature <topic>` |
| `ideas` | The ideas from the literature (`.claude/ideas/`), ranked by how often the vault's papers cite the papers behind them. The overnight planner takes them when you ask. | `/loop /agent-workflow:overnight 8h ideas` |
| `workflow-setup` | Creates and fills the project's files, writes a rules file per subsystem, proves the hooks work, and seeds the backlog. | `/agent-workflow:workflow-setup` |

| Hook or command | What it does |
|---|---|
| Verify gate (Stop hook) | No finished turn without verify: if the session changed a watched file, the first attempt to stop is refused until `workflow-verify` has passed since. The second attempt always goes through, so an agent can still stop to ask you. Does nothing in a project without `.claude/workflow.json`. |
| Self-merge guard (PreToolUse hook) | Refuses `git merge <branch>` while `<branch>` is checked out, which prints "Already up to date" and moves nothing. |
| `workflow-verify` | Runs the project's verify command, keeps the full log in `.claude/state/verify.log`, prints only its tail, and records a pass for the gate. On the agents' PATH while the plugin is enabled. |
| `workflow-init` | Creates the project's files without overwriting anything; `--update` replaces the plugin's section in `CLAUDE.md`. |

Lessons per topic live in the project's `.claude/rules/<topic>.md`: a file loads itself when an agent opens a file its `paths` match, so a mistake found once is not repeated.

## What a project holds

| File | Meaning |
|---|---|
| `.claude/workflow.json` | Read by the hooks and scripts: `project`, `main_branch`, `remote`, `verify.command` (one command that exits 0 only when everything a reviewer cares about passes), `verify.watch` and `verify.ignore` (`fnmatch` patterns, `*` also matches `/`), the `overnight` and `bughunt` limits, and the `literature` settings. |
| `.claude/workflow.md` | Read by the agents: what the project is, the ranking rule, how to set up a fresh worktree, what needs a human check, resources only one agent may use at a time, the bug hunt beats, and what no unattended agent may do. |
| `.claude/backlog/` | `backlog.md` (the list), `closed/` (long closed items), `repro/` (repro programs per item). |
| `.claude/ideas/` | `items/<slug>.md`, one per idea, and the generated `ranking.md`. |
| `.claude/rules/` | One lessons file per subsystem. |
| `.claude/state/`, `.claude/overnight/`, `.claude/bughunt/` | Run state, ignored by git. A run's `run.md` is its whole state. |

## Requirements

- Claude Code with plugins, subagents in worktrees and `/loop` (for unattended runs).
- `git` and `python3` (3.9 or newer, standard library only).
- A remote the agents can push branches to (for `overnight` and `bughunt`).
- Unattended runs need a session that does not prompt for permission: auto mode, or an allowlist for git, your build and test commands, and `workflow-verify`.
- For `literature` only: Zotero 7 or newer with its local API, `zotero-cli` (`uv tool install zotero-mcp-server`, then `zotero-mcp authorize-local` once), `pdftotext` (poppler), and Python 3.11 to 3.13 for the PDF converter, which `setup_venv.sh` installs into `~/.cache/claude-workflow/literature-venv`.

## Known limits

- The verify gate charges a watched file to a session when the file changed after that session began. Two interactive sessions in one checkout therefore charge each other's edits. When that happens, the agent says the edits are not its own and stops again, and the gate lets the second stop through. Unattended agents do not have this problem, because each one works in its own worktree.
- The harness refuses writes from a worktree subagent outside its worktree, and it deletes a subagent's worktree that holds no commit. So hunters commit their findings on a scratch branch, workers always leave a commit, and the orchestrators copy the reports out.

## Moving from the old template install

A project set up with the earlier `install.sh` has copies of the skills in `.claude/skills/` and the hooks in `.claude/hooks/` and `.claude/settings.json`; with the plugin enabled they would run twice.
`workflow-init` says so when it finds them.
Move the old list from `.claude/skills/backlog/SKILL.md` into `.claude/backlog/backlog.md` and the ideas into `.claude/ideas/items/`, then delete the copies and the two hook entries.

## Develop

```sh
claude --plugin-dir .                        # try a change in a session, then /reload-plugins after edits
claude plugin validate --strict .            # manifests, skills, hooks
python3 -m unittest discover -s tests -v     # offline tests
```

The tests build throwaway git projects and check `workflow-init`, the verify gate (refuses after an edit, passes after verify, charges committed and deleted files, ignores files the test run itself writes, works per worktree), the merge guard, the manifests, and the literature pipeline on fixture data.
No network and no Zotero needed.
