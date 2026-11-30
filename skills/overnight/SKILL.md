---
name: overnight
description: Work the backlog unattended for a fixed time - a night, a weekend afternoon - one branch per task, and leave every branch for the author to review in the morning. A main session orchestrates and never works a task; a planner queues the most important tasks; each task runs in its own worktree subagent with a fresh context until it is done, needs the author's decision, needs a human check, or is blocked, and then the next task starts on a fresh branch. Also the morning half - a fresh agent reads every task file and writes an HTML report, the author picks, and the session merges. Triggers - "overnight", "while I sleep", "work the backlog for 8h", "run unattended", "night run", "/agent-workflow:overnight report", "what did you do last night", "merge the night branches", "resume that branch with option", "overnight on ideas".
user-invocable: true
---

# Overnight

The author starts a run, goes to sleep, and in the morning reviews branches.
Nothing reaches the main branch without the author: the run only ever creates, commits and pushes its own branches.

```
/loop /agent-workflow:overnight 8h            # 8 hours, overnight.workers at a time (workflow.json)
/loop /agent-workflow:overnight 6h 1          # 6 hours, one worker
/loop /agent-workflow:overnight 8h ideas      # 8 hours on the ideas list instead of the backlog
/loop /agent-workflow:overnight 8h both       # both lists, ranked together
/agent-workflow:overnight report              # the morning: read ${CLAUDE_SKILL_DIR}/morning.md and follow it
```

This file is the orchestrator's whole procedure.
The planner's brief is `planner.md`, the worker's contract is `worker.md`, and the morning is `morning.md`, all beside this file in `${CLAUDE_SKILL_DIR}`; **the orchestrator never reads the first two**, it points its agents at them.
Project settings: `.claude/workflow.json` (`main_branch`, `remote`, `overnight.*`) and `.claude/workflow.md` (ranking, worktree setup, human checks, exclusive resources, never).

## Keep the orchestrator's context small

The orchestrator runs for the whole night in one conversation, so it is a dispatcher that moves pointers, and it never holds work.

- **Reports never pass through it.** A worker writes its full report to its task file and ends with one line. The planner writes the queue to a file and ends with one line. Never open a task file during the run; the morning reads them.
- **Briefs are pointers.** A worker's prompt is its task number, the run directory and the base SHA, and it reads `worker.md` and its queue entry itself.
- **Heartbeats do not reload this skill.** `ScheduleWakeup`'s prompt is the short literal below, not `/agent-workflow:overnight ...`, since a slash command expands this whole file into context on every wake-up.
- **Read state narrowly.** `run.md` is a few dozen lines; read the queue by its headings alone (`grep '^### ' queue.md`). Quiet every command (`-q`, `--short`, `| tail -3`) and never print a log, a diff or a build's output.
- **After a compaction**, if this procedure is no longer in context, read this file again before acting.

## Setup checks, said back before the author leaves

- The session must not prompt for permission: one prompt at 01:00 stops the night until morning. Auto mode, or an allowlist covering git, the build and test commands, and `workflow-verify`.
- The machine must not sleep: on macOS a run starts `caffeinate -i -t <seconds to deadline plus grace>` with `run_in_background`; on Linux `systemd-inhibit --what=idle sleep <seconds>` does the same. A laptop on battery with its lid closed sleeps anyway.
- `verify.command` in `workflow.json` is set, and the remote accepts pushes (`git push --dry-run <remote> HEAD:refs/heads/<prefix>probe` succeeds).
- The main branch on the remote holds the workflow's files (`git cat-file -e <remote>/<main>:.claude/workflow.json` and the same for `.claude/workflow.md`, after a fetch): every worker starts from that commit in a fresh worktree, so a `workflow-setup` branch that is not merged and pushed yet stops the run here, with that said.
- A run ends early when the account's usage limit is reached: workers stop where they are, and the next `/agent-workflow:overnight` start finds the run dead and pushes what its worktrees hold as `WIP:`. Say so once; fewer workers make the limit last longer.
- Without `/loop` the run is driven by workers' completion notices alone, so a hung worker stalls it. Say so once, and carry on.

## State

Everything lives in `<repo>/.claude/overnight/<run-id>/` (gitignored), where `<repo>` is the main checkout (the first path `git worktree list` prints) and `<run-id>` is the start time as `YYYY-MM-DD-HHMM`:

- `run.md` - the settings block and the table. The only file the orchestrator reads every wake-up.
- `queue.md` - the planner's tasks, one `### <n>. <slug> - <source> - <one line>` heading each.
- `<nn>-<slug>.md` - one per task, written by its worker.
- `<name>.lock` - a directory per exclusive resource (`workflow.md`); whoever made it holds the resource.

```markdown
# Overnight run 2026-01-31-2300

status: running            # running | winding-down | finished | interrupted
started: 1769900400        # date +%s
heartbeat: 1769900400      # date +%s at the last wake-up; how another session tells a live run from a dead one
deadline: 1769929200
grace_minutes: 45
max_task_minutes: 180
workers: 2
source: backlog            # backlog | ideas | both; ideas or both only when the author asked for it
base: 41f1984              # the main branch when the run started

| # | Branch | Outcome | Agent | Worktree | Started | Took |
|---|---|---|---|---|---|---|
| 3 | night/fix-dropout | running | a1b2 | .claude/worktrees/agent-a1b2 | 23:02 | |
```

The table holds what the orchestrator needs and nothing it does not: the one-line results go in the task files, written by the workers.

## Each wake-up, in order

1. **Read the clock** (`date +%s`) and the newest `run.md` with `status: running` or `winding-down`.
   - None: start one (below).
   - One this session started: carry on, and write the clock into `heartbeat`. It is this session's when the message that woke it is the heartbeat below naming that run id, or a completion notice from a worker in its table; a compaction does not change that.
   - One another session started, with a `heartbeat` less than 75 minutes old: it is live, and its worktrees hold work in progress. Tell the author that run `<run-id>` is running in another session, start nothing, touch nothing of it, and stop.
   - One another session started, with an older `heartbeat` or none (its workers are not this session's, so it can neither stop nor hear from them): that session died. Commit and push whatever its worktrees hold as `WIP:`, mark it `interrupted`, and start a new run only if the deadline the author asked for is still ahead.
2. **Collect finished workers** from their one-line results (a result ending `report=inline` carries the task file after a `--- the task file ---` line: save that text verbatim to the task file with one heredoc, unread): outcome into the table, and check the branch exists locally and on the remote (`git rev-parse --verify -q`, `git ls-remote <remote> <branch>`) and the task file exists (copied first from the worker's worktree, at the same relative path; the harness refuses a worktree agent's writes to the run directory, so it is always there). Any of the three missing is `blocked`, with what is missing written into the task file's top line.
3. **Stop workers past** `max_task_minutes` (`TaskStop`), commit whatever their worktree holds as `WIP: stopped at the time limit`, push, and append `blocked (timeout)` to their task file.
4. **Remove finished worktrees** once their branch is committed and pushed: `git worktree remove -f -f <worktree>` (the harness locks its worktrees, so one `-f` is not enough). A worktree with uncommitted changes is never removed; commit it first, as in step 3. Then delete the local `worktree-agent-<id>` branch the harness made for it, if it exists (`git rev-parse --verify -q worktree-agent-<id>` first; often there is none), with `git branch -D`, after checking that its tip is the base or is contained in the task's branch (`git merge-base --is-ancestor <it> <task branch>`); the run made it, so it is the run's to remove.
5. **Dispatch** while fewer than `workers` are running and the clock is before the deadline: the lowest-numbered queued task, after planning a new queue if none is left.
6. **Past the deadline**, set `winding-down` and dispatch nothing. Running workers get until deadline plus grace, then step 3.
7. **Nothing running and nothing allowed to start:** set `finished`, stop the `caffeinate`, and end the loop with `ScheduleWakeup` `stop: true`. The summary is the morning's job, not this session's.
8. **Otherwise** `ScheduleWakeup` for the shorter of 1800 s and `max_task_minutes` (so a worker past its limit is stopped in time), with the prompt `Overnight heartbeat for run <run-id>: continue the overnight skill's wake-up procedure.` A worker's completion notice wakes this session sooner anyway.

Write `run.md` after each step that changed it.

## Starting a run

1. `git -C <repo> fetch -q <remote>`; the main branch's SHA on the remote (or locally, with no remote) is `base`, and every branch of the run starts from it.
2. Check `base` is green: `git -C <repo> worktree add -q --detach <scratchpad>/base-check <base>`, follow `workflow.md`'s "Worktree setup" there, run `workflow-verify` with its output to a file, read only the last line, and remove the worktree. A red base makes its failure the run's only task.
3. Start `caffeinate`, write `run.md` (`source` from the author's command, `backlog` by default), plan.

## Planning

One `general-purpose` agent, no isolation, with this prompt:

> Read `${CLAUDE_SKILL_DIR}/planner.md` and follow it. Run directory: `<run-dir>`. Next task number: `<n>`. Branch prefix: `<prefix>`. Unmerged branches: `<git branch -a --no-merged <main>, names only>`. Decisions pending from earlier runs: `<task files whose outcome is needs-decision and not yet answered, by path>`. Source: `<backlog, ideas or both>`.

Then read the headings of `queue.md` and strike any that the excludes rule out (the "Exclude" list in `planner.md`, the one part of it the orchestrator reads: `sed -n '/^\*\*Exclude/,/^\*\*Write/p'`), since a planner tends to return what it was handed: mark it `### ~~...~~ (skipped: why)`.

## Dispatching

One `Agent` call per task, `isolation: "worktree"`, in the background, with this prompt:

> Read `${CLAUDE_SKILL_DIR}/worker.md` and follow it. Your task is `### <n>.` in `<run-dir>/queue.md`. Run directory: `<run-dir>`. Base: `<sha>`. Your branch: `<prefix><slug>`. Your task file: `<run-dir>/<nn>-<slug>.md`. Stop by: `<HH:MM>`.

Record the agent's id, its worktree and the start time in the table straight away.

## Never

- Merge, rebase or push to the main branch during a run, or check out anything in the main checkout.
- Ask the author a question mid-run. A worker that needs the author stops; the orchestrator never waits.
- Delete a branch, worktree or file that the run did not create.
- Anything in `workflow.md`'s "Never" section, whatever the planner returned.
