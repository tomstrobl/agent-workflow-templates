# agent-workflow

A Claude Code plugin: agents fill one backlog, other agents work it, and nothing reaches you before it passes verify.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/workflow-dark.svg">
  <img alt="Workflow: bug hunts, literature and you add work to one ranked backlog; overnight agents take the top tasks, one task and branch each; verify must pass, else back to work; a morning report goes to you, you pick, and the agent merges." src="docs/workflow-light.svg" width="100%">
</picture>

## Install

```
/plugin install agent-workflow --marketplace tomstrobl/agent-workflow-templates
/agent-workflow:workflow-setup        # once per project
```

The repo is private: you need read access, and `gh auth login && gh auth setup-git` once.

## Use

| Command | What it does |
|---|---|
| `/agent-workflow:backlog` | Show or work the to-do list |
| `/loop /agent-workflow:bughunt 4h` | Find bugs, add them as one backlog item |
| `/loop /agent-workflow:overnight 8h` | Work the backlog while you sleep |
| `/agent-workflow:overnight report` | Morning report, then merge what you pick |
| `/agent-workflow:literature <topic>` | Papers → Zotero → linked notes → ranked ideas |

Two hooks run for you: an agent cannot end its turn until `workflow-verify` has passed, and `git merge <the branch you are on>` is refused.

## Per project

All project data is in `.claude/`: `workflow.json` and `workflow.md` (settings), `backlog/`, `ideas/`, `rules/` (lessons per topic).
Setup creates them.

## Develop

```sh
claude --plugin-dir .                       # try changes
claude plugin validate --strict .
python3 -m unittest discover -s tests
```

Release: raise `version` in `.claude-plugin/plugin.json`.
