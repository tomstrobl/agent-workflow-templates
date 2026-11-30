#!/usr/bin/env python3
"""SessionStart hook: record when this session began, for the verify gate.

verify_gate.py charges a session only with files written after it began. It reads that
time from the transcript's first timestamp, whose shape is not documented; this record,
`.claude/state/sessions/<session id>` in the main checkout, is what it falls back on.
Written once per session: a resume or a compaction starts the hook again and must not
move the time. Does nothing outside a project set up with workflow-init, and never fails.
"""

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify_gate import git, started_file  # noqa: E402


def main():
    try:
        data = json.load(sys.stdin)
        cwd = data.get("cwd") or os.getcwd()
        top = git(cwd, "rev-parse", "--show-toplevel")
        if not top or not os.path.exists(os.path.join(top, ".claude", "workflow.json")):
            return 0
        path = started_file(cwd, data.get("session_id"))
        if path and not os.path.exists(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write(repr(time.time()))
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
