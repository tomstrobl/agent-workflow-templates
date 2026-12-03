---
name: get-it-done
description: Finish an overnight run's open tasks without the author - take each worker's own recommendation at every decision, resume each task until it is ready, judge human checks by what the workers measured, then rebase, verify, merge to the main branch, push, and delete the merged branches. The author's standing answer "go with the workers' recommendations until it is done", written down. Triggers - "get it done", "/agent-workflow:get-it-done", "finish the tasks", "go with the workers' recommendations", "take all the recommendations", "take every worker's recommendation", "finish them the same way", "merge everything that can be merged", "until the task is finished".
user-invocable: true
---

# Get it done

The author's standing answer, after an overnight run, to every open question of that run: take what the worker recommends, keep going until the task is finished, and merge it.
This skill is that answer written down, so that the author does not have to give it decision by decision.

```
/agent-workflow:get-it-done                    # the newest run
/agent-workflow:get-it-done 2026-01-31-2300    # a named run
```

It works on the newest run in `<repo>/.claude/overnight/` unless the author names another, where `<repo>` is the main checkout (the first path `git worktree list` prints).
Read `${CLAUDE_SKILL_DIR}/../overnight/SKILL.md` and `${CLAUDE_SKILL_DIR}/../overnight/morning.md` first: this skill is the morning half with the author's answers already given, and it keeps their rules (fast-forward only, one branch at a time, never check out another session's branch in the main checkout).
Project settings: `.claude/workflow.json` (`main_branch`, `remote`, `overnight.branch_prefix`) and `.claude/workflow.md` (human checks, exclusive resources, never).

## Keep the context small

This session dispatches and merges; it does not hold work.
Read a task file by its top line and its "For the author" section, never a whole log.
Quiet every command, and read a verify by the tail `workflow-verify` prints.
Workers get pointers, as in the overnight skill, plus the answer in one paragraph.

## 1. Read the state

For each task in `run.md`'s table, find where it stands: the top line of its task file, whether its branch is on the remote, and whether it is already in the main branch.
Sort into: **merged**, **ready**, **needs-check**, **needs-decision**, **blocked**, **stopped** (a worker stopped mid-way, its code pushed as `WIP:`).
Also list every other branch not merged into `<remote>/<main>` (`git branch -a --no-merged <remote>/<main>`); a finished branch of the author's own counts as a task to merge, and any other branch is left alone.

## 2. Answer each decision with the worker's recommendation

For a **needs-decision** task, read its "For the author" section and take its stated recommendation, word for word, as the author's answer.
Resume it as the morning does: a worktree agent on the same branch, pointed at `${CLAUDE_SKILL_DIR}/../overnight/worker.md`, its task file and the answer, which it appends under `## The author's answer` (or `second`, `third`) before it starts.
Add to every brief:

- Rebase onto the current `<remote>/<main>` first, and force-push the branch with `--force-with-lease` (it is the run's own).
- Take your own recommendation at any further decision that has a clear one, and keep going until the task is `ready` or `needs-check`; stop with `needs-decision` only where there is none.
- Measure every claim a human check would make, as numbers against the main branch, so that step 3 can judge it.
- Any lesson an earlier task of this run taught that bears on this one.

A worker that comes back with a new decision is resumed again the same way, until the task finishes.
**Ask the author only** where the worker gave no clear recommendation, where two recommendations contradict, or where one conflicts with something already on the main branch; say which, in one question.
A **stopped** task is resumed with "find what was built, finish it", and a **blocked** one is reported, not forced.

## 3. Judge human checks by the numbers

The author cannot check every handover, so a **needs-check** task is decided here, from what its worker measured:

- Every claim in the handover was measured and passed, and nothing measured moved past the noise between two runs of the main branch: merge it.
- A claim failed: send the result back to the worker, who keeps its context (`SendMessage`), to find out whether the change can reach that case, measure again if that helps, and decide. Merge only if its answer shows the shift is the change's, small, and of a kind the main branch already has.
- What no number can reach stays as one line in the report, the one check the author still has to make, never as a reason to hold the merge.

If `workflow.md`'s "Human checks" says a check must never be judged by numbers alone, that check is not decided here: the task stays `needs-check` and goes to the report.

## 4. Merge, one at a time

A resource `workflow.md` lists as exclusive is used by one agent at a time (`mkdir <run-dir>/<name>.lock`), so while one worker holds it, start no other worker that needs it.
Merge in the order the tasks became ready, smallest change first when several are ready at once.
For each:

1. In one merge worktree (detached, in the scratchpad), rebase the branch onto the main branch.
   - `.claude/backlog/backlog.md` conflicts because two branches each added or closed an entry: keep both, in the order the ranking rule gives; item numbers come from `workflow-next-item`, so they never clash.
   - An item or docs file conflicts because two branches each added a note: keep both, oldest first.
   - An entry moved to `closed/item-NN.md` on the main branch while the branch edited it: put the branch's note into the closed file, in date order.
   - Any other conflict, or one where the right answer is not plain: stop and show it to the author.
2. Follow `workflow.md`'s "Worktree setup" in the merge worktree, run `workflow-verify`, and read its tail; anything but a pass stops this branch.
   A branch that changes only files `verify.watch` does not cover (docs, the backlog) needs no verify, but say so.
3. Check that the local main branch equals `<remote>/<main>` and that the rebased branch fast-forwards it, then `git fetch . <sha>:<main>` (this moves the ref without touching anyone's working tree; if the main checkout has the main branch checked out and its status is clean, `git merge --ff-only <sha>` there instead), `git push <remote> <main>`, and compare the two SHAs again.
4. Delete the branch locally and on the remote, its worktree (`git worktree remove -f -f`), and any `worktree-agent-*` branch already in the main branch.

After the last merge, run `workflow-verify` once on the final main branch, in a fresh detached worktree, and remove the merge worktrees.

## 5. Stop when the author steps away

"Take a break" or "I am disconnecting" means stop everything: `TaskStop` every worker and background command, remove every `.lock` this session or its workers made in the run directory, check that every branch is pushed, and write where each task stands into `run.md`.
On "keep going", check that each exclusive resource is free and works again before a worker uses it, then resume from `run.md`.

## 6. Report

Append to `run.md` what was decided and merged, with each merge's SHA and its verify line.
Write or update `<run-dir>/report.html` as `morning.md` says (in the language and style the author's `CLAUDE.md` asks for, inline CSS, light and dark), with: every task and the SHA it merged at, each decision taken and whose recommendation it was, each human check judged by numbers and the one check it leaves the author, results the author should know even though they were taken (a number that got worse, a reference value that moved), and what the workers noticed outside their tasks.
Open it (`open` on macOS, `xdg-open` on Linux), and give the author one line and the path in the chat.

## Never

- Take a recommendation the worker did not make, or pick an option it did not rank first.
- Merge with a failing verify, a conflict resolved by guessing, or a measurement the worker could not take.
- Delete a branch that is not in the main branch, or one this session cannot say belongs to the run or to the author.
- Anything in `workflow.md`'s "Never" section, or re-open an item the backlog closed as declined, whatever a worker recommends.
