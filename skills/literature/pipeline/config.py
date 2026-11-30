"""The literature pipeline's settings, read from the project's .claude/workflow.json.

Every script imports this; they are run as `python3 <pipeline>/<script>.py`, which puts
this folder first on the import path. The scripts live in the plugin and most run from
the vault's state folder (`<vault>/.generator`), so the project is found, in order, from:
the WORKFLOW_REPO environment variable (rebuild.sh sets it), the `repo_path` file
init_vault.py writes into the state folder, or the git repository of the working directory.
"""
import json
import os
import subprocess
from pathlib import Path

PIPELINE = Path(__file__).resolve().parent


def _repo():
    if os.environ.get('WORKFLOW_REPO'):
        return Path(os.environ['WORKFLOW_REPO'])
    if os.path.exists('repo_path'):
        return Path(open('repo_path').read().strip())
    r = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
    if r.returncode == 0:
        return Path(r.stdout.strip())
    raise SystemExit('cannot find the project: run from it, or set WORKFLOW_REPO to its root')


REPO = _repo()

try:
    _cfg = json.load(open(REPO / '.claude' / 'workflow.json'))
except (OSError, ValueError) as e:
    raise SystemExit(f'cannot read {REPO}/.claude/workflow.json: {e}') from None

PROJECT = _cfg.get('project') or REPO.name
_lit = _cfg.get('literature', {})
COLLECTION = _lit.get('zotero_collection') or PROJECT
ZOTERO_DIR = Path(os.path.expanduser(_lit.get('zotero_dir') or '~/Zotero'))
VAULT = Path(os.path.expanduser(_lit.get('vault') or f'~/Documents/Literature/{PROJECT}'))
DOCS_DIR = _lit.get('docs_dir') or 'docs/literature'
TOPICS = _lit.get('topics') or ['General']
VENV = Path(os.path.expanduser('~/.cache/claude-workflow/literature-venv'))

# The Zotero note that says which repo document cites an item; build_vault reads it back.
NOTE = f'Cited in {PROJECT}'
