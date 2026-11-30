#!/usr/bin/env python3
"""PreToolUse hook on Bash: refuse `git merge <branch>` while <branch> is checked out.

Merging the checked-out branch into itself prints "Already up to date", and the
push after it prints "Everything up-to-date" - character for character what a
successful merge prints, while the branch meant to receive it has not moved.
It happens when many sessions share one checkout: one of them leaves HEAD on
the branch another is fast-forwarding main to, and neither output names the
branch HEAD is on.

Reads the hook's JSON on stdin. Exit 2 refuses the command and shows stderr to
Claude. Anything this script cannot parse is let through: a guard that blocks
commands it does not understand costs more than the one mistake it exists for.
"""

import json
import os
import re
import shlex
import subprocess
import sys

# Operators that end one simple command and start the next.
SEPARATORS = {"&&", "||", ";", "|", "&", "|&", ";;", "(", ")"}

# Words that run the command after them, and so are skipped to find it.
WRAPPERS = {"command", "exec", "nohup", "time", "env", "sudo"}

# Global git options that take their value as the next word.
GIT_GLOBALS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace",
                          "--config-env", "--super-prefix"}

# `git merge` options that take their value as the next word.
MERGE_OPTIONS_WITH_VALUE = {"-m", "-F", "-s", "-X", "--message", "--file", "--strategy",
                            "--strategy-option", "--into-name", "--cleanup"}

ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")


def simple_commands(command):
    """Each simple command in `command`, in order, as a list of words.

    Lines are parsed one at a time, so a heredoc body or an unbalanced quote
    costs only its own line.
    """
    for line in command.replace("\\\n", " ").splitlines():
        lexer = shlex.shlex(line, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        try:
            tokens = list(lexer)
        except ValueError:
            continue
        words = []
        skip_next = False
        for i, token in enumerate(tokens):
            if skip_next:
                skip_next = False
                continue
            if token in SEPARATORS:
                if words:
                    yield words
                words = []
            elif set(token) <= set("<>&|;()"):
                # A redirection: drop it and its target. A file descriptor
                # before it (the 2 in 2>) was already taken as a word; drop it.
                if words and words[-1].isdigit():
                    words.pop()
                skip_next = True
            else:
                words.append(token)
        if words:
            yield words


def git(cwd, global_args, *args):
    """Run git as the command would have, or return None if it fails."""
    result = subprocess.run(["git", *global_args, *args], cwd=cwd,
                            capture_output=True, text=True, timeout=5)
    return result.stdout.strip() if result.returncode == 0 else None


def merge_refs(words):
    """(global options, refs) if `words` is a `git merge`, else None."""
    i = 0
    while i < len(words) and (ASSIGNMENT.match(words[i]) or words[i] in WRAPPERS):
        i += 1
    if i >= len(words) or os.path.basename(words[i]) != "git":
        return None
    i += 1
    global_args = []
    while i < len(words) and words[i].startswith("-"):
        if words[i] in GIT_GLOBALS_WITH_VALUE and i + 1 < len(words):
            global_args += words[i:i + 2]
            i += 2
        else:
            global_args.append(words[i])
            i += 1
    if i >= len(words) or words[i] != "merge":
        return None
    args = words[i + 1:]
    if any(a in ("--abort", "--continue", "--quit") for a in args):
        return None
    refs = []
    j = 0
    while j < len(args):
        if args[j] == "--":
            refs += args[j + 1:]
            break
        if args[j] in MERGE_OPTIONS_WITH_VALUE:
            j += 2
        elif args[j].startswith("-"):
            j += 1
        else:
            refs.append(args[j])
            j += 1
    return global_args, refs


def refusal(command, cwd):
    """The reason to refuse `command` run in `cwd`, or None to let it run."""
    for words in simple_commands(command):
        if words[0] in ("cd", "pushd"):
            target = os.path.expanduser(words[1]) if len(words) > 1 else os.path.expanduser("~")
            if target != "-":
                cwd = os.path.normpath(os.path.join(cwd, target))
            continue
        parsed = merge_refs(words)
        if parsed is None:
            continue
        global_args, refs = parsed
        branch = git(cwd, global_args, "symbolic-ref", "-q", "--short", "HEAD")
        if not branch:
            continue
        same = {branch, "refs/heads/" + branch, "heads/" + branch, "HEAD", "@"}
        for ref in refs:
            if ref in same:
                where = git(cwd, global_args, "rev-parse", "--show-toplevel") or cwd
                return (
                    f"Refusing `git merge {ref}`: HEAD in {where} is on '{branch}', so this "
                    f"merges '{branch}' into itself.\n"
                    "Git would print \"Already up to date\", and a push after it "
                    "\"Everything up-to-date\" - exactly what a successful merge prints - "
                    "while the branch you meant to update has not moved.\n"
                    "Check out the branch you mean to merge into first (usually `git checkout "
                    "main`), and read `git rev-parse --abbrev-ref HEAD` fresh before merging: "
                    "this checkout is shared, and another session may have moved HEAD."
                )
    return None


def main():
    try:
        data = json.load(sys.stdin)
        command = data.get("tool_input", {}).get("command", "")
        if "merge" not in command:
            return 0
        reason = refusal(command, data.get("cwd") or os.getcwd())
    except Exception:
        return 0
    if reason:
        print(reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
