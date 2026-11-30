# agent-workflow

A Claude Code plugin for your own project: agents fill one backlog, other agents work it, and a branch is called ready only after verify has passed on it.
Everything it writes stays in your project; nothing goes back to this repository.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/workflow-dark.svg">
  <img alt="Workflow: bug hunts, literature and you add work to one ranked backlog; overnight agents take the top tasks, one task and branch each; verify must pass, else back to work; a morning report goes to you, you pick, and the agent merges." src="docs/workflow-light.svg" width="100%">
</picture>

## Requirements

- Claude Code on macOS or Linux (not Windows), with `git` and `python3` (3.9 or newer) on the PATH.
- A project that is a git repository with a remote you can push to, and one command that tests it.
- Unattended runs: auto mode or an allowlist (setup writes one if you ask), and a machine that stays awake.
- Only for `literature`: Zotero with its local API on, `uv tool install zotero-mcp-server`, `pdftotext` (poppler), Python 3.11 to 3.13 for the PDF converter, and Chrome with the Claude extension for publisher PDFs.

## Install

```
/plugin marketplace add tomstrobl/agent-workflow-templates
/plugin install agent-workflow@agent-workflow-templates
/agent-workflow:workflow-setup        # once per project, from its root
```

Setup reads the repository, asks what it cannot tell (ranking rule, human checks, literature), writes `.claude/workflow.*`, proves the verify command and the hooks work, and commits all of it on a `workflow-setup` branch for you to review.
Merge that branch into your main branch and push it before the first unattended run: every worker starts from the remote's main branch.
While this repository is private, installing it needs read access and `gh auth login && gh auth setup-git` once.
If your `.gitignore` hides `.claude/`, setup stops and says which rule to change, since the workflow's files must be tracked.

Update by hand after a new version (third-party plugins do not update themselves by default):

```
claude plugin update agent-workflow@agent-workflow-templates
```

## Use

| Command | What it does |
|---|---|
| `/agent-workflow:backlog` | Show or work the to-do list |
| `/loop /agent-workflow:bughunt 4h` | Find bugs, add them as one backlog item |
| `/loop /agent-workflow:overnight 8h` | Work the backlog while you sleep |
| `/agent-workflow:overnight report` | Morning report, then merge what you pick |
| `/agent-workflow:literature <topic>` | Papers → Zotero → linked notes → ranked ideas |

Hooks run for you.
When a session or a subagent changed code and `workflow-verify` has not passed since, its stop is refused once; it then runs verify, or says why it stops without (a question, a blocked task), so a failing branch reaches you marked `blocked`, never `ready`.
`git merge <the branch you are on>` is refused.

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
