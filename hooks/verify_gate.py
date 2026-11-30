#!/usr/bin/env python3
"""Stop and SubagentStop hook: do not finish a turn after changing what verify tests until verify has passed since.

It runs for the main session (Stop) and for every subagent (SubagentStop), so an overnight
worker in its worktree is held to verify by the harness, not only by its brief.

A turn may end when no watched file changed during this session, or when
`.claude/state/verify.passed` (written by workflow-verify) records a passing run that
started after the newest such change. An untracked file first written while that
run was going is the run's own output (a bytecode cache, a build product) and is
covered by it; a tracked file edited during the run is not. workflow-verify removes the record when a run
starts, so a failed run and a crashed one both read as "not passed since".

A change is a file that differs from where this branch left the main branch, or
from where HEAD stood when this session began - committed, staged, unstaged or
untracked - and was written after this session began, so a peer's edits from
before it started are not charged to it. The second base is what holds a session
on the main branch itself, where the merge base is HEAD and a committed change
would otherwise diff empty. A deleted file has no time of its own, so it is
charged at its nearest surviving directory's, which removing it wrote.
A watched file matches `verify.watch` and not `verify.ignore` in workflow.json.

It refuses a stop once. The stop that follows carries `stop_hook_active` and is
always let through, so a session stopping on purpose - to ask something, or to
hand over unfinished work - only has to say so, and it can never loop.

Exit 2 refuses the stop and shows stderr to Claude. A failure of its own, a
checkout without workflow.json, or an empty verify command lets the stop through.
"""

import fnmatch
import json
import os
import subprocess
import sys
from datetime import datetime


def git(cwd, *args):
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=10)
    return result.stdout.strip() if result.returncode == 0 else None


def head_at(top, since):
    """The commit HEAD pointed at when this session began, read off HEAD's reflog.

    The newest entry made at or before `since`; when every entry is newer - a
    worktree made for this session - the oldest, which is where it started.
    """
    log = git(top, "log", "-g", "--date=unix", "--format=%H %gd", "HEAD")
    entries = []
    for line in (log or "").split("\n"):
        commit, _, selector = line.partition(" ")
        try:
            entries.append((commit, float(selector[selector.index("{") + 1:selector.rindex("}")])))
        except ValueError:
            continue
    if not entries:
        return None
    return next((commit for commit, when in entries if when <= since), entries[-1][0])


def changed_files(top, since, main_branch, remote):
    """Repo-relative paths that differ from where this branch left main or this session began."""
    refs = [ref for ref in (main_branch, f"{remote}/{main_branch}")
            if git(top, "rev-parse", "--verify", "-q", ref)]
    # With several refs, merge-base answers for the newest of them, so a local
    # main that lags the remote does not charge upstream's commits to this branch.
    bases = {(git(top, "merge-base", "HEAD", *refs) if refs else None) or "HEAD"}
    start = head_at(top, since)
    if start:
        bases.add(start)
    tracked = "\n".join(git(top, "diff", "--name-only", "--no-renames", base) or "" for base in bases)
    untracked = git(top, "ls-files", "--others", "--exclude-standard") or ""
    split = lambda text: {path for path in text.split("\n") if path}
    return split(tracked) | split(untracked), split(untracked)


def session_start(transcript_path, recorded=None):
    """When this session (or this subagent) began, or 0 if unknown.

    The first timestamp in the transcript; else the time session_start.py recorded
    when the session began (`recorded`, a file holding it), which does not depend on
    the transcript's undocumented shape; else the transcript's creation time where
    the platform records one (macOS, BSD, Windows). Never its change time: that
    moves with every message, so a gate reading it would charge nothing and never
    refuse (Linux has no other).
    """
    try:
        with open(transcript_path, encoding="utf-8", errors="replace") as f:
            for _, line in zip(range(50), f):
                try:
                    stamp = json.loads(line).get("timestamp")
                except (ValueError, AttributeError):
                    continue
                if isinstance(stamp, str):
                    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
    except (OSError, TypeError, ValueError):
        pass
    try:
        with open(recorded) as f:
            return float(f.read().strip())
    except (OSError, TypeError, ValueError):
        pass
    try:
        return float(os.stat(transcript_path).st_birthtime)
    except (OSError, TypeError, AttributeError):
        return 0.0


def started_file(cwd, session_id):
    """Where session_start.py records when a session began: in the main checkout's state folder,
    which every worktree of the repository shares the path to."""
    common = git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if not common or not session_id:
        return None
    name = "".join(c for c in str(session_id) if c.isalnum() or c in "-_")
    return os.path.join(os.path.dirname(common), ".claude", "state", "sessions", name)


def mtime(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return None


def written(top, path):
    """When a changed path was last written: its own time, or for a deleted file
    the time of its nearest surviving directory, which removing it updated."""
    full = os.path.join(top, path)
    while True:
        when = mtime(full)
        if when is not None or full == top:
            return when
        full = os.path.dirname(full)


def refusal(data):
    """Why this stop should not happen yet, or None to let it."""
    cwd = data.get("cwd") or os.getcwd()
    top = git(cwd, "rev-parse", "--show-toplevel")
    if not top:
        return None
    try:
        with open(os.path.join(top, ".claude", "workflow.json")) as f:
            cfg = json.load(f)
    except (OSError, ValueError):
        return None
    verify = cfg.get("verify", {})
    if not verify.get("command", "").strip():
        return None
    watch = verify.get("watch") or ["*"]
    ignore = verify.get("ignore") or []

    def watched(path):
        return (any(fnmatch.fnmatchcase(path, p) for p in watch)
                and not any(fnmatch.fnmatchcase(path, p) for p in ignore))

    # A subagent's own transcript says when it began; the session's would charge it the session's edits.
    if data.get("agent_transcript_path"):
        since = session_start(data["agent_transcript_path"])
    else:
        since = session_start(data.get("transcript_path"), started_file(cwd, data.get("session_id")))
    record = os.path.join(top, ".claude", "state", "verify.passed")
    try:
        with open(record) as f:
            run = json.load(f)
        started = float(run["started"])
        finished = float(run.get("finished", started))
    except (OSError, ValueError, KeyError, TypeError):
        started = finished = None

    changed, untracked = changed_files(top, since, cfg.get("main_branch", "main"), cfg.get("remote", "origin"))
    edits = []
    for path in changed:
        if not watched(path):
            continue
        when = written(top, path)
        if when is None or when <= since:
            continue
        if path in untracked and started is not None and started <= when <= finished + 1:
            continue  # written by the passing run itself
        edits.append((when, path))
    if not edits:
        return None
    newest, newest_path = max(edits)
    if started is not None and started >= newest:
        return None

    why = ("verify has not passed in this checkout since" if started is None
           else f"the last passing verify started before {newest_path} last changed")
    paths = sorted(path for _, path in edits)
    shown = ", ".join(paths[:5]) + (f" and {len(paths) - 5} more" if len(paths) > 5 else "")
    return (
        f"This session changed what verify tests ({shown}), and {why}.\n"
        f"Run it from {top} before finishing:\n"
        "  workflow-verify\n"
        "If it fails, fix it or report the failure. If you are stopping on purpose before the "
        "work is done - to ask something, or to hand over - or these edits are not yours, say "
        "so and stop: this gate never refuses twice in a row."
    )


def main():
    try:
        data = json.load(sys.stdin)
        if data.get("stop_hook_active"):
            return 0
        reason = refusal(data)
    except Exception:
        return 0
    if reason:
        print(reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
