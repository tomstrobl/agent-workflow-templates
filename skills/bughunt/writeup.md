# Bug hunt write-up

You turn the hunters' findings of one bug hunt into one new backlog item, on one branch.
You fix nothing, and you edit no project source: only `.claude/backlog/backlog.md` and `.claude/backlog/repro/`.
Nobody will answer a question, so do not ask one.
`<repo>` below is the main checkout (the first path `git worktree list` prints).

## Branch

You are in a fresh worktree.
`git reset --hard <base>` if HEAD is not `<base>`, then `git branch -m <your branch>`; if that name is taken, locally or on the remote (`git ls-remote --heads <remote> <your branch>`), add `-2`.
Never check out, commit to, rebase or merge the main branch, and never touch the main checkout.

## Read

1. Read `.claude/workflow.md`, and load the `backlog` skill: its "An item's shape" is the form the new item takes. If an earlier bug hunt item exists, read it too: it is the voice and level of detail.
2. Read every `findings.md` in the run directory.
3. `git log --oneline <base>..<remote>/<main>` and the unmerged branches' names: a finding fixed since the hunt began, or being fixed on a branch, is said to be so.

## Sift

Keep notes of every decision in `<run-dir>/writeup.md`, or at the same relative path in your worktree if that write is refused.

- **Merge duplicates.** Two hunters meeting one defect from two sides is one entry that names both sites, and it is stronger for it.
- **Drop what the backlog already has**, struck through or not, and what a rule file documents as known. A struck entry whose bug a hunter reproduced at `<base>` stays, and says which fix did not hold.
- **Drop what is not a bug**: a missing feature, a slow path, style. Note each in `writeup.md` with its reason, so the author can disagree.
- **Run the worst again.** Follow `workflow.md`'s "Worktree setup" in your worktree and re-run the repro of every finding a user can meet, and as many of the rest as time allows. One that reproduces is graded *reproduced; re-run*. One that does not is moved to `writeup.md` under "Did not reproduce" with what you ran, and stays out of the item.
- **Check every `file:line`** against `<base>`. A wrong line number costs the fixer the trust the numbers earned.
- Never promote a grade you did not earn: *read only* stays *read only* until somebody runs it.

If nothing survives, make no branch, write that in `writeup.md`, and end with `wrote nothing: <why>`.

## Write the item

Append it to `.claude/backlog/backlog.md` under "The list", with the number `workflow-next-item` prints (the next free one on any branch); numbers are never reused.

- A bold headline: what this is, the date, the branch and base SHA, how many entries in how many groups, and "a fixed one is struck through".
- A short preamble: how many hunters on which beats with which lenses, that nothing was fixed, **what each grade means**, where the repro programs are and how they run.
- Groups ordered by reach, each ordered by how likely a user is to meet it: **A** a user can meet through the product's normal use; **B** needs the API, an unusual input or a rare platform; **C** the tools and the tests, where the harm is a wrong verdict. Use fewer groups if one would be empty.
- One bullet per bug, numbered within its group (A1, A2, B1): a bold sentence saying what goes wrong as its victim meets it, the grade in brackets, then where, the numbers, the conditions it needs, the fix direction and `Repro:`.
- A closing line: one fix per branch, strike an entry through here when it closes, and a fix takes its test into the project's suite.

Copy the repro programs each surviving entry names into `.claude/backlog/repro/item-<N>/`, one file per beat where they merge cleanly, and fix the `Repro:` lines to match.
Leave out any generated binary or data file a script in that directory can write.
Markdown here is one sentence per line.
Never touch `CHANGELOG.md` or a generated file.

## Commit and push

One commit for the item and its repro programs, in the project's message style, saying how many bugs in which groups and that nothing was fixed.
No co-author or agent trailer of any kind, and never set an author email.
`git push -u <remote> <your branch>`.

**Your final message is one line:** `wrote item <N> <branch> entries=<k> reproduced=<r> read-only=<o> dropped=<d> pushed=<yes|no>`.

**If the harness refuses the write of `writeup.md`** (it may say that subagents should return findings as text), do not try another name or another tool to get round it: put the file's full content in your final message instead, after the one-line result and a line `--- `writeup.md` ---`, and the orchestrator saves it unread.
Keep it as short as the facts allow, since it then passes through the orchestrator's context.
