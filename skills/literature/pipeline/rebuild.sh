#!/usr/bin/env bash
# Rebuild the literature vault from Zotero, the repo and OpenAlex, then rank the new ideas from it.
# Run from the project (any folder inside its git repository):
#   <pipeline>/rebuild.sh                 (vault and collection from .claude/workflow.json)
#   FORCE=1 <pipeline>/rebuild.sh         (overwrite notes edited since the last build)
#   SKIP_CONVERT=1 <pipeline>/rebuild.sh  (no PDF conversion, for a machine without the venv)
set -euo pipefail
P=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
export WORKFLOW_REPO=${WORKFLOW_REPO:-$(git rev-parse --show-toplevel)}
setting() { python3 -c "import sys; sys.path.insert(0, sys.argv[1]); import config; print(getattr(config, sys.argv[2]))" "$P" "$1"; }
VAULT=$(setting VAULT)
VENV=$(setting VENV)
[ -f "$VAULT/.generator/topics.json" ] || python3 "$P/init_vault.py"
cd "$VAULT/.generator"
python3 "$P/snapshot_zotero.py"
python3 "$P/resolve.py"
if [ -z "${SKIP_CONVERT:-}" ]; then
  "$P/setup_venv.sh" >/dev/null
  "$VENV/bin/python" "$P/convert_pdfs.py" 2>&1 | { grep -v pymupdf_layout || true; }
else
  mkdir -p fulltext
fi
python3 "$P/pdf_citations.py"
python3 "$P/stubs.py"
python3 "$P/build_vault.py" "$VAULT" ${FORCE:+--force}
python3 "$P/check_vault.py" "$VAULT"
python3 "$P/../../ideas/rank.py" "$VAULT"
