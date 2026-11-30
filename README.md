# agent-workflow

A Claude Code plugin: agents fill one backlog, other agents work it, and nothing reaches you before it passes verify.

```mermaid
%%{init: {"flowchart": {"curve": "basis", "nodeSpacing": 22, "rankSpacing": 48, "padding": 12}}}%%
flowchart LR
    subgraph ADD["Add work"]
        direction TB
        BH["Bug hunt"]
        LIT["Literature"]
        ME["You"]
    end

    BL[("<b>Backlog</b><br/>one ranked list")]

    subgraph NIGHT["Overnight"]
        direction TB
        W1["Agent 1<br/>own branch"]
        W2["Agent 2<br/>own branch"]
    end

    V{"verify<br/>passes?"}

    subgraph MORNING["Morning"]
        direction TB
        REP["Report"]
        YOU["You pick,<br/>agent merges"]
        REP --> YOU
    end

    BH --> BL
    LIT --> BL
    ME --> BL
    BL -- "top tasks" --> W1
    BL --> W2
    W1 --> V
    W2 --> V
    V -- "no: fix" --> NIGHT
    V -- yes --> REP

    classDef add fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e,stroke-width:1.5px
    classDef hub fill:#fee2e2,stroke:#dc2626,color:#7f1d1d,stroke-width:2.5px
    classDef work fill:#ede9fe,stroke:#7c3aed,color:#3b0764,stroke-width:1.5px
    classDef gate fill:#fef3c7,stroke:#d97706,color:#78350f,stroke-width:1.5px
    classDef you fill:#dcfce7,stroke:#16a34a,color:#14532d,stroke-width:1.5px
    class BH,LIT,ME add
    class BL hub
    class W1,W2 work
    class V gate
    class REP,YOU you
    style ADD fill:none,stroke:#94a3b8,stroke-dasharray:4 4
    style NIGHT fill:none,stroke:#94a3b8,stroke-dasharray:4 4
    style MORNING fill:none,stroke:#94a3b8,stroke-dasharray:4 4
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
