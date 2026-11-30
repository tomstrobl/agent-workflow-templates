# agent-workflow

A Claude Code plugin: agents fill one backlog, other agents work it, and nothing reaches you before it passes verify.

```mermaid
flowchart LR
    BH["🐞 Bug hunt<br/>/bughunt"] -- add --> BL
    LIT["📚 Literature<br/>/literature"] -- ideas --> BL
    YOU1["🧑 You"] -- add --> BL
    BL[("📋 Backlog<br/>ranked")] -- "top tasks" --> ON["🌙 Overnight<br/>one task per agent,<br/>own branch"]
    ON --> V{"✅ verify<br/>passes?"}
    V -- no --> ON
    V -- yes --> R["📄 Morning report"]
    R --> YOU2["🧑 You pick,<br/>agent merges"]
```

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
