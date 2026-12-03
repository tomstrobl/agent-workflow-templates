# The morning

A good report lets the author decide fast and correctly.
This is a fresh session's work, so reading everything is the point now.

## Read

If this session has the Agent tool, hand the reading and writing below to one fresh `general-purpose` agent and keep only its one-line answer; otherwise do it here.
The reader reads every run in `<repo>/.claude/overnight/` (`<repo>` is the main checkout) that has no `report.html` yet, oldest first - an `interrupted` run's branches are as ready for review as a finished run's - and any older run whose branches are still unmerged (`git branch --no-merged <main>`): `run.md`, then every task file, then for each branch `git log --oneline <base>..<branch>` and `git diff --stat <base>..<branch>`.
One report covers them all, written in the newest run's directory, with a section per run when there are several.

## The report

1. One line for the runs: how long they ran, how many tasks, and how many of each outcome.
2. **Check these myself**: the tasks whose outcome is `needs-decision` or `needs-check`, decisions first, because each one is holding a branch and possibly a task behind it.
3. Each decision's question and options, in full, since the author answers these and they must stand alone; the worker's recommendation beside them.
4. Each check's handover, in full: what to look at, where, what it should look like, and what was and was not verified.
5. **Clear fixes, merge on the numbers**: the `ready` tasks, each with its branch, its first line and its verify line.
6. `blocked` tasks, each with what was measured.
7. **Risk check**: which branches overlap in files (`git diff --name-only <base>..<branch>` across pairs), since merging one may mean rebasing another; and any `ready` branch whose diff touches more than its task said, which moves it to "check these myself".
8. Anything a worker noticed outside its task.

Write it in the language and style the author's `CLAUDE.md` asks for.
Keep branch names, paths, commands, code and quoted output exactly as they are.

Present it as one self-contained HTML file, `<run-dir>/report.html`.
As soon as the file is written, open it in the default browser yourself (`open` on macOS, `xdg-open` on Linux), without asking first.
Make it easy to read:

- Inline CSS only, no external scripts, so it works offline and on a phone.
- The title first, then the summary line ("8 h, 5 tasks: 2 need you, 3 can merge"), then a heading per section in the order above, and a coloured badge per outcome: `decision`, `check`, `ready`, `blocked`.
- Branches, paths and commands in monospace, and decision options as a list the author can scan fast.
- Light and dark mode through `prefers-color-scheme`, a viewport meta tag, a readable width on a phone, and `overflow-wrap: anywhere` on `code`, `pre` and links, so a long branch name or path never makes the page scroll sideways at 360 px.

In the chat, give only the one-line summary and the file path.
Then the author says what happens to each branch, and this session does it.
For many decisions, offer "take every worker's recommendation" as one answer: that answer is the `get-it-done` skill (`/agent-workflow:get-it-done`), so load it and follow it.

## Merging

Fast-forward only, one branch at a time, in the order the author gives.

- Read `git rev-parse --abbrev-ref HEAD` and `git status --short` fresh in the main checkout before each. Other sessions may share it, and `self_merge_guard.py` catches only one shape of mistake.
- If the main checkout is on another session's branch, do not switch it: with the main branch checked out nowhere, `git fetch . <branch>:<main>` fast-forwards the ref without touching anyone's working tree.
- A branch that no longer fast-forwards is rebased onto the new main branch in its own worktree, verified again, and only then merged. A conflict is shown to the author, not resolved by guesswork.
- After each merge, push, compare the local and remote main SHAs, then delete the branch locally and on the remote.

## A decision

Answered in the morning, it is a resumed task: a worker in a worktree of that same branch, pointed at `worker.md`, its task file and the author's answer, which it appends to the task file before starting.
Run it now if the author is waiting, or put it at the top of the next run's queue.

## Dropped branches

Deleted locally and on the remote only once the author has said so for that branch.
