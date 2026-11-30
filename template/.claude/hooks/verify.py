#!/usr/bin/env python3
"""Run the project's verify command and record a pass for the Stop hook (verify_gate.py).

    python3 .claude/hooks/verify.py            # from the repo or worktree root
    python3 .claude/hooks/verify.py --tail 60  # print more of the log's end

The command is `verify.command` in `.claude/workflow.json`. It runs from the root of
the checkout this script is called in, so a worktree verifies its own files.
The full output goes to `.claude/state/verify.log`; only its last lines are printed,
so an agent's context stays small.

The pass record `.claude/state/verify.passed` is removed when a run starts and
written only when the command exits 0. It holds the times the run started and
finished: a tracked file written during the run is not covered by it, since the run
may not have seen it, but a new untracked file written during the run is taken as
the run's own output (a cache, a build product) and is.

Exit status is the command's own.
"""

import json
import os
import subprocess
import sys
import time


def top_level():
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else os.getcwd()


def main():
    tail = 25
    if "--tail" in sys.argv:
        tail = int(sys.argv[sys.argv.index("--tail") + 1])
    top = top_level()
    try:
        with open(os.path.join(top, ".claude", "workflow.json")) as f:
            command = json.load(f)["verify"]["command"].strip()
    except (OSError, KeyError, ValueError) as e:
        print(f"verify: cannot read verify.command from .claude/workflow.json ({e})", file=sys.stderr)
        return 2
    if not command:
        print("verify: verify.command in .claude/workflow.json is empty; run /workflow-setup", file=sys.stderr)
        return 2

    state = os.path.join(top, ".claude", "state")
    os.makedirs(state, exist_ok=True)
    record = os.path.join(state, "verify.passed")
    log_path = os.path.join(state, "verify.log")
    if os.path.exists(record):
        os.remove(record)

    started = time.time()
    with open(log_path, "w") as log:
        code = subprocess.run(command, shell=True, cwd=top, stdout=log, stderr=subprocess.STDOUT).returncode
    took = time.time() - started

    with open(log_path, errors="replace") as log:
        lines = log.read().splitlines()
    for line in lines[-tail:]:
        print(line)
    rel = os.path.relpath(log_path, os.getcwd())
    if code == 0:
        head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=top,
                              capture_output=True, text=True).stdout.strip()
        with open(record, "w") as f:
            json.dump({"started": started, "finished": started + took, "seconds": round(took, 1),
                       "head": head, "command": command}, f)
        print(f"verify: PASS in {took:.1f} s (full log: {rel})")
    else:
        print(f"verify: FAIL with exit {code} in {took:.1f} s (full log: {rel})")
    return code


if __name__ == "__main__":
    sys.exit(main())
