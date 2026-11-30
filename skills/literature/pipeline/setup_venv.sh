#!/usr/bin/env bash
# The PDF converter's environment, once per machine, shared by every project.
# A pinned Python (3.11 to 3.13) and a pinned pymupdf4llm: on a newer system Python, pip once
# resolved "pymupdf4llm" to an empty 2.0 package with no files and no author, which is not Artifex's.
# PYTHON=/path/to/python3.12 picks the interpreter when none of the usual names is on the PATH.
set -euo pipefail
P=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
V=$(python3 -c "import sys; sys.path.insert(0, sys.argv[1]); import config; print(config.VENV)" "$P")
if [ -x "$V/bin/python" ] && "$V/bin/python" -c "import pymupdf4llm" 2>/dev/null; then echo "venv ready: $V"; exit 0; fi
fits() { "$1" -c 'import sys; sys.exit(not (3, 11) <= sys.version_info[:2] <= (3, 13))' 2>/dev/null; }
PY=""
for c in ${PYTHON:-} python3.13 python3.12 python3.11 python3; do
  if command -v "$c" >/dev/null 2>&1 && fits "$(command -v "$c")"; then PY=$(command -v "$c"); break; fi
done
[ -n "$PY" ] || { echo "need Python 3.11 to 3.13 for the PDF converter (install one, or set PYTHON=/path/to/it)" >&2; exit 1; }
mkdir -p "$(dirname "$V")"
"$PY" -m venv "$V"
"$V/bin/pip" install -q "pymupdf4llm==0.0.17"
"$V/bin/pip" show pymupdf4llm pymupdf | grep -E "^(Name|Version|Author):"
