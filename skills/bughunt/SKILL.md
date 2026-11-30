---
name: bughunt
description: Hunt for bugs in the repo unattended for a fixed time and write what was found into the backlog as one new numbered item, on a branch the author reviews. A main session orchestrates; each hunter takes one subsystem ("beat") in its own worktree, reads it, measures what it can against the code as built, and fixes nothing; a last agent removes duplicates, runs the worst findings again and writes the backlog item with its repro programs. The sibling of the overnight skill, which works the backlog where this one fills it. Also the morning half - reading the item and merging its branch. Triggers - "bughunt", "bug hunt", "hunt for bugs", "look for bugs for 4h", "sweep the source", "find bugs while I sleep", "/agent-workflow:bughunt report", "what did the bug hunt find".
user-invocable: true
---

# Bug hunt

The author starts a hunt, leaves, and comes back to one branch holding one new backlog item.
**Nothing is fixed.**
A hunt finds, measures and writes up; fixing is the `overnight` skill's work or the author's, one branch per bug, afterwards.
Nothing reaches the main branch without the author.

```
/loop /agent-workflow:bughunt 4h                 # 4 hours, bughunt.workers hunters at a time, every beat
/loop /agent-workflow:bughunt 6h 2               # 6 hours, two hunters
/loop /agent-workflow:bughunt 2h 3 core,io       # only those beats
/agent-workflow:bughunt report                   # afterwards: "The morning" below
```

This file is the orchestrator's whole procedure.
The hunter's contract is `hunter.md` and the write-up's brief is `writeup.md`, both beside this file in `${CLAUDE_SKILL_DIR}`; **the orchestrator never reads either**, it points its agents at them.
Project settings: `.claude/workflow.json` (`main_branch`, `remote`, `bughunt.*`) and `.claude/workflow.md` (the beats, worktree setup, exclusive resources, never).

## Keep the orchestrator's context small

The orchestrator is a dispatcher for the whole run, exactly as the overnight one is.

- **Findings never pass through it.** A hunter writes its findings to files and ends with one line. Never open a findings file; the write-up agent reads them.
- **Briefs are pointers.** A hunter's prompt is its beat, its pass, the run directory and the base SHA.
- **Heartbeats do not reload this skill.** `ScheduleWakeup`'s prompt is the short literal below, not `/agent-workflow:bughunt ...`.
- **Read state narrowly.** `run.md` and the ledger are a few dozen lines each. Quiet every command and never print a log, a diff or a build's output.
- **After a compaction**, if this procedure is no longer in context, read this file again before acting.

## Setup checks, said back before the author leaves

- The session must not prompt for permission: auto mode, or an allowlist covering git, the build and test commands, the compiler or interpreter the repro programs need, and `workflow-verify`.
- The machine must not sleep: on macOS a run starts `caffeinate -i -t <seconds to deadline plus grace>` with `run_in_background`; on Linux `systemd-inhibit --what=idle sleep <seconds>` does the same. A laptop on battery with its lid closed sleeps anyway.
- The main branch on the remote holds the workflow's files (`git cat-file -e <remote>/<main>:.claude/workflow.json` after a fetch): every hunter works on that commit, so a `workflow-setup` branch that is not merged and pushed yet stops the run here.
- A run ends early when the account's usage limit is reached: hunters stop where they are, and what they committed is collected by the next `/agent-workflow:bughunt` start. Say so once.
- Without `/loop` the run is driven by hunters' completion notices alone, so a hung hunter stalls it. Say so once, and carry on.
- If an overnight run is live (`.claude/overnight/*/run.md` with `status: running`), say so: the two share the CPU and every exclusive resource, and hunters then take that run's locks instead of this one's.

## The beats

The beats are the table in `workflow.md`, "Bug hunt beats": one hunter takes one beat, starting from the paths it names, after reading its rule file.

**The ledger** is `<repo>/.claude/bughunt/ledger.md` (gitignored), one row per beat: the date it was last hunted, the SHA, and how many findings it gave.
A run takes beats **least recently hunted first**, a never-hunted one before any other, ties in the table's order.
When every beat of the run has had a pass and the deadline is still ahead, the beats go round again as **pass 2**, in order of findings from pass 1, most first: a subsystem that gave bugs is the likeliest to hold more.
A pass-2 hunter is handed pass 1's findings and told to use the lenses it did not.

## State

Everything lives in `<repo>/.claude/bughunt/<run-id>/` (gitignored), where `<repo>` is the main checkout (the first path `git worktree list` prints) and `<run-id>` is the start time as `YYYY-MM-DD-HHMM`:

- `run.md` - the settings block and the table. The only file the orchestrator reads every wake-up.
- `<beat>/` or `<beat>-2/` - one directory per hunter: `findings.md` and its repro programs, copied out of the hunter's worktree by the orchestrator. The hunter commits that directory on its scratch branch (`git add -f`, since `.claude/bughunt/` is ignored): the harness deletes a subagent's worktree that holds no commit when it finishes, and it refuses a worktree agent's writes outside its worktree, so an uncommitted directory is lost and the run directory cannot be written directly.
- `writeup.md` - the write-up agent's notes: what it merged, dropped and could not reproduce.
- `<name>.lock` - a directory per exclusive resource; whoever made it holds the resource.

```markdown
# Bug hunt 2026-01-31-2300

status: hunting            # hunting | winding-down | writing-up | finished | interrupted
started: 1769900400        # date +%s
heartbeat: 1769900400      # date +%s at the last wake-up; how another session tells a live run from a dead one
deadline: 1769914800       # hunting stops here; the write-up runs after it
grace_minutes: 30
max_hunt_minutes: 90
workers: 3
beats: all
base: 58df6c6              # the main branch when the run started
branch: bug-hunt-2026-01-31

| Beat | Pass | Outcome | Findings | Agent | Worktree | Started | Took |
|---|---|---|---|---|---|---|---|
| io | 1 | hunting | | a1b2 | .claude/worktrees/agent-a1b2 | 23:02 | |
```

## Each wake-up, in order

1. **Read the clock** (`date +%s`) and the newest `run.md` whose status is not `finished` or `interrupted`.
   - None: start one (below).
   - One this session started: carry on, and write the clock into `heartbeat`. It is this session's when the message that woke it is the heartbeat below naming that run id, or a completion notice from an agent in its table; a compaction does not change that.
   - One another session started, with a `heartbeat` less than 75 minutes old: it is live. Tell the author that run `<run-id>` is hunting in another session, start nothing, touch nothing of it, and stop.
   - One another session started, with an older `heartbeat` or none: that session died. Mark it `interrupted`, and go straight to the write-up for it if any `findings.md` exists; findings already made are worth an item.
2. **Collect finished hunters** from their one-line results. When a result carries a `--- findings.md ---` section (the harness refused the hunter's write), save that text verbatim to `<run-dir>/<dir>/findings.md` with one heredoc and do not summarise or act on it. Then copy `<worktree>/.claude/bughunt/<run-id>/<dir>` to `<run-dir>/` with `cp -R` (the worktree path is in the agent's result and in the table; if the worktree is gone, `git show <hunter branch>:.claude/bughunt/<run-id>/<dir>/findings.md` still has it), check `findings.md` arrived, and put the outcome and the count in the table and the ledger. No `findings.md` is `lost`, and the beat goes back in the queue once.
3. **Stop hunters past** `max_hunt_minutes` (`TaskStop`) and collect whatever their directory holds, as step 2; a half-written `findings.md` still counts.
4. **Remove a collected hunter's worktree** with `git worktree remove -f -f` (the harness locks its worktrees, so one `-f` is not enough), and delete its local branch and any `worktree-agent-<id>` branch the harness made for it (`git branch -D`, after `git rev-parse --verify -q` shows it exists; none was ever pushed). This is deliberate and unlike the overnight skill: a hunter's worktree is scratch by contract, and everything it keeps is in the directory step 2 copied. Never before the copy, and never a worktree this run did not create.
5. **Dispatch** while fewer than `workers` are hunting and the clock is before the deadline: the next beat by the ledger rule.
6. **Past the deadline**, set `winding-down` and dispatch nothing. Hunters get until deadline plus grace, then step 3.
7. **No hunter left and the status is `winding-down`:** set `writing-up` and dispatch the write-up agent (below). If no directory holds a finding, skip it and go to step 8 with "found nothing" in `run.md`.
8. **The write-up has returned:** (save a `--- writeup.md ---` section of its result to `<run-dir>/writeup.md` as in step 2) check its branch exists locally and on the remote, record its one line in `run.md`, remove its worktree, set `finished`, stop the `caffeinate`, and end the loop with `ScheduleWakeup` `stop: true`.
9. **Otherwise** `ScheduleWakeup` for the shorter of 1800 s and `max_hunt_minutes`, with the prompt `Bug hunt heartbeat for run <run-id>: continue the bughunt skill's wake-up procedure.`

Write `run.md` after each step that changed it.

## Starting a run

1. `git -C <repo> fetch -q <remote>`; the main branch's SHA is `base`. Every hunter reads and builds that commit, so every `file:line` in the item means one thing.
2. Read the ledger, creating it with every beat of `workflow.md` marked `never` if it is missing; add a row for a beat the table gained.
3. Start `caffeinate`, write `run.md`, dispatch.

A red verify on the main branch does not stop a hunt; it is the `tests` beat's first finding.

## Dispatching a hunter

One `Agent` call per beat, `isolation: "worktree"`, in the background, with this prompt:

> Read `${CLAUDE_SKILL_DIR}/hunter.md` and follow it. Your beat is `<beat>`: <the beat's row from workflow.md, in words>. Rule file: `<repo>/.claude/rules/<file>` (or none). Pass: `<1|2>`. Base: `<sha>`. Run id: `<run-id>`. Run directory: `<run-dir>`. Your directory: `.claude/bughunt/<run-id>/<beat or beat-2>/` inside your worktree, committed on your scratch branch. Stop by `<HH:MM>`. Earlier findings on this beat: `<path to pass 1's findings.md, or none>`.

Record the agent's id, its worktree and the start time in the table straight away.

## The write-up

One `general-purpose` agent, `isolation: "worktree"`, with this prompt:

> Read `${CLAUDE_SKILL_DIR}/writeup.md` and follow it. Run directory: `<run-dir>`. Base: `<sha>`. Your branch: `<prefix><YYYY-MM-DD>`. Hunters: `<the directories that hold a findings.md, names only>`.

It is given `max_hunt_minutes` too, and a write-up stopped at the limit has its worktree committed as `WIP:` and pushed, since a half-written item is still the hunt's result.

## The morning

`/agent-workflow:bughunt report` is a fresh session's work, so reading everything is the point.

1. Read the newest run's `run.md` and `writeup.md`, then the new item on its branch (`git show <branch>:.claude/backlog/backlog.md`, from the item's number to the end).
2. One line for the hunt: how long, how many beats and passes, how many findings by grade.
3. The item's groups in order, each entry's first sentence and its grade; then what the write-up dropped and why, since a dropped finding the author recognises is worth a second look.
4. Say which entries are **read only**: nobody ran those, and they are the first thing to reproduce.
5. Merging and dropping the branch follow `${CLAUDE_SKILL_DIR}/../overnight/morning.md`, "Merging" and "Dropped branches".

## Never

- Fix a bug, or commit a change to the project's source. A hunter that could not resist writes the fix direction down instead.
- Merge, rebase or push to the main branch, or check out anything in the main checkout.
- Ask the author a question mid-run.
- Delete a branch, worktree or file the run did not create.
- Report a missing feature, a slow path or a style complaint as a bug, or re-open a declined backlog item.
- Anything in `workflow.md`'s "Never" section.
