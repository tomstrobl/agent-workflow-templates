#!/bin/zsh
# The PDF converter's environment, once per machine, shared by every project.
# A pinned Python (3.11 to 3.13) and a pinned pymupdf4llm: on a newer system Python, pip once
# resolved "pymupdf4llm" to an empty 2.0 package with no files and no author, which is not Artifex's.
set -e
P=${0:A:h}
V=$(python3 -c "import sys; sys.path.insert(0, '$P'); import config; print(config.VENV)")
[ -x $V/bin/python ] && $V/bin/python -c "import pymupdf4llm" 2>/dev/null && { echo "venv ready: $V"; exit 0; }
PY=""
for c in python3.13 python3.12 python3.11 /opt/anaconda3/bin/python3.13 /opt/homebrew/bin/python3.13; do
  if command -v $c >/dev/null 2>&1; then PY=$(command -v $c); break; fi
done
[ -n "$PY" ] || { echo "need Python 3.11 to 3.13 for the PDF converter (e.g. brew install python@3.13)" >&2; exit 1; }
mkdir -p ${V:h}
$PY -m venv $V
$V/bin/pip install -q "pymupdf4llm==0.0.17"
$V/bin/pip show pymupdf4llm pymupdf | grep -E "^(Name|Version|Author):"
