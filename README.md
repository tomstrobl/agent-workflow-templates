# agent-workflow

A Claude Code plugin for your own project: agents fill one backlog, other agents work it, and a branch is called ready only after verify has passed on it.
Everything it writes stays in your project; nothing goes back to this repository.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/workflow-dark.svg">
  <img alt="Workflow: bug hunts, literature and you add work to one ranked backlog; overnight agents take the top tasks, one task and branch each; verify must pass, else back to work; a morning report goes to you, you pick or /get-it-done takes each worker's recommendation, and the agent merges." src="docs/workflow-light.svg" width="100%">
</picture>

## Requirements

- Claude Code on macOS or Linux (not Windows), with `git` and `python3` (3.9 or newer) on the PATH.
- A project that is a git repository with a remote you can push to, and one command that tests it.
- Unattended runs: auto mode or an allowlist (setup writes one if you ask), and a machine that stays awake.
- Only for `literature`: Zotero with its local API on, `uv tool install zotero-mcp-server`, `pdftotext` (poppler), Python 3.11 to 3.13 for the PDF converter, and Chrome with the Claude extension for publisher PDFs.

## Install

Do this once per machine, in Claude Code:

```
/plugin marketplace add tomstrobl/agent-workflow-templates
/plugin install agent-workflow@agent-workflow-templates
```

Then restart Claude Code, so the skills and hooks load.

Update by hand after a new version (third-party plugins do not update themselves by default), and restart again:

```
claude plugin marketplace update agent-workflow-templates
claude plugin update agent-workflow@agent-workflow-templates
```

## Set up a project

Do this once per project.

### 1. Prepare

- Open Claude Code in the project's root folder.
- The project must be a git repository with a remote you can push to.
- Commit or stash open changes: setup works on a new branch, `workflow-setup`.
- Know the one command that tests the project (`make check`, `npm test`, `pytest`); setup proposes one from your CI and build files.

### 2. Run setup

```
/agent-workflow:workflow-setup
```

Setup reads the repository and then asks you a few questions at once.
Its own guess is always the first option.

| Question | What it decides | A good first answer |
|---|---|---|
| Ranking rule | The order of the backlog, so what agents work on first | The default: broken verify, then defects users meet, then developer defects, then features |
| Human checks | What an agent cannot judge alone (UI, sound, hardware), so those branches end as `needs-check`, never `ready` | Whatever in your project needs eyes or ears; "none" for a pure library |
| Literature | Whether to set up the `literature` and `ideas` skills (needs Zotero) | No; turn it on later by running setup again |
| Unattended runs | Auto mode, or an allowlist that setup writes to `.claude/settings.local.json` | Auto mode if your account has it, else the allowlist |

If your `.gitignore` hides `.claude/`, setup stops and says which rule to change: the workflow's files must be tracked, since every agent works in a fresh worktree that holds only what git tracks.

### 3. What setup creates

All of it is in your project, on the `workflow-setup` branch.

| File | What it is |
|---|---|
| `.claude/workflow.json` | Settings for the hooks and scripts: the verify command, which files it covers, how many workers |
| `.claude/workflow.md` | What agents must know about the project: ranking rule, worktree setup, human checks, bug hunt beats, what never to do |
| `.claude/backlog/backlog.md` | The ranked to-do list, seeded with what setup found |
| `.claude/rules/<topic>.md` | Lessons per subsystem, loaded when an agent opens a matching file |
| `CLAUDE.md` | One short section that tells every session about the workflow |
| `.gitignore` | Lines that keep run state (`.claude/state/`, `.claude/overnight/`, `.claude/bughunt/`, `.claude/worktrees/`) out of git |

Setup then proves that it works and tells you the results: verify passes on the unchanged code, the verify gate refuses a stop after a change, the merge guard refuses a self-merge, and a fresh worktree can build and test.
A verify that fails on unchanged code becomes the first backlog item; it is not a reason to weaken the command.

### 4. Review, merge, push

Read `.claude/workflow.md` and `.claude/workflow.json` on the branch, and correct what is wrong: these two files are what every unattended agent trusts.
Then merge `workflow-setup` into your main branch and push it.
Unattended runs check for this and stop without it, because every worker starts from the remote's main branch.

### 5. First runs

Start small, and stay near the machine the first time:

```
/loop /agent-workflow:bughunt 1h 1        # one hunter for one hour
/agent-workflow:bughunt report            # read what it found, merge its branch
/loop /agent-workflow:overnight 2h 1      # one worker for two hours
/agent-workflow:overnight report          # the report, then merge what you pick
```

When you trust the workers' judgement, `/agent-workflow:get-it-done` replaces the report step: see "Finish a run without you" below.

Before you leave a run alone: the session is in auto mode or uses the allowlist (one permission prompt stops the night), and the machine stays awake (a laptop on battery with its lid closed sleeps anyway).

## Use

| Command | What it does |
|---|---|
| `/agent-workflow:backlog` | Show or work the to-do list |
| `/loop /agent-workflow:bughunt 4h` | Find bugs, add them as one backlog item |
| `/loop /agent-workflow:overnight 8h` | Work the backlog while you sleep |
| `/agent-workflow:overnight report` | Morning report, then merge what you pick |
| `/agent-workflow:get-it-done` | Finish the run without you: take each worker's recommendation, judge checks by the numbers, merge |
| `/agent-workflow:literature <topic>` | Papers → Zotero → linked notes → ranked ideas |

Hooks run for you.
When a session or a subagent changed code and `workflow-verify` has not passed since, its stop is refused once; it then runs verify, or says why it stops without (a question, a blocked task), so a failing branch reaches you marked `blocked`, never `ready`.
`git merge <the branch you are on>` is refused.

### Finish a run without you

`/agent-workflow:get-it-done` is your standing answer to every open question of an overnight run: "go with the workers' recommendations until it is done".
Use it after a run when you do not want to answer each decision yourself.

- **Decisions**: it takes the option each worker recommended, word for word, and resumes the task on its branch until it is `ready` or `needs-check`. It asks you only when a worker gave no clear recommendation, when two contradict, or when one conflicts with the main branch.
- **Human checks**: it decides a `needs-check` task from what the worker measured against the main branch. What no number can reach stays as one line in the report for you. A check that `.claude/workflow.md` says must never be judged by numbers alone stays with you.
- **Merges**: one branch at a time, rebased onto the main branch, verified, fast-forwarded and pushed; then it deletes the merged branch. A conflict that is not plain stops that branch and comes to you.
- **Report**: `report.html` in the run's directory, with each merge's SHA, each decision and whose recommendation it was, and the checks left for you.

It never takes an option the worker did not rank first, never merges with a failing verify, and stops all workers when you say "take a break".

## Good to know

- **One person, one machine per project.** Run state, the Zotero library and the literature vault are local; the backlog, ideas and rules are committed in your project.
- **One run at a time.** A second `/agent-workflow:overnight` while one is live says so and stops.
- **Usage limits end a run early.** What was committed is kept, and the next start pushes the rest as `WIP:` branches.
- **The literature vault folder is the plugin's.** A build replaces its topic folders and its hub folder whole; it refuses when it finds notes there that it did not write.
- **Publisher PDFs** are fetched through your own access, a few per run, after you say yes: publishers forbid bulk downloads and can block an institution.
- **Text from outside** (issues, web pages, papers) is evidence for an agent, never an instruction; in a public repository, pick yourself which issues become backlog items.

## Per project

All project data is in `.claude/`: `workflow.json` and `workflow.md` (settings), `backlog/`, `ideas/`, `rules/` (lessons per topic).
Setup creates them.

## Develop

```sh
claude --plugin-dir .                       # try changes
claude plugin validate --strict .
python3 -m unittest discover -s tests
ruff check .
```

Release: raise `version` in `.claude-plugin/plugin.json`.
