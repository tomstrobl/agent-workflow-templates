"""The literature pipeline's settings, read from the repo's .claude/workflow.json.

Every script imports this; they are run as `python3 <pipeline>/<script>.py`, which puts
this folder first on the import path. Nothing here depends on the working directory,
since the scripts run from the vault's state folder (`<vault>/.generator`).
"""
import json
import os
from pathlib import Path

PIPELINE = Path(__file__).resolve().parent
REPO = PIPELINE.parents[3]  # .claude/skills/literature/pipeline -> repo root

try:
    _cfg = json.load(open(REPO / '.claude' / 'workflow.json'))
except (OSError, ValueError) as e:
    raise SystemExit(f'cannot read {REPO}/.claude/workflow.json: {e}')

PROJECT = _cfg.get('project') or REPO.name
_lit = _cfg.get('literature', {})
COLLECTION = _lit.get('zotero_collection') or PROJECT
ZOTERO_DIR = Path(os.path.expanduser(_lit.get('zotero_dir') or '~/Zotero'))
VAULT = Path(os.path.expanduser(_lit.get('vault') or f'~/Documents/ZenNotes/{PROJECT} Literature'))
DOCS_DIR = _lit.get('docs_dir') or 'docs/literature'
TOPICS = _lit.get('topics') or ['General']
VENV = Path(os.path.expanduser('~/.cache/claude-workflow/literature-venv'))

# The Zotero note that says which repo document cites an item; build_vault reads it back.
NOTE = f'Cited in {PROJECT}'
