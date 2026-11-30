"""Create the literature vault and its state folder, once per project.

    python3 <pipeline>/init_vault.py

Makes `<vault>/.generator/` with an empty `repo_cited.json` and a `topics.json`
whose folders are `literature.topics` from .claude/workflow.json. Never overwrites:
a vault that already has state is left alone and said so.
"""
import json
import re

from config import PROJECT, REPO, TOPICS, VAULT

if len(TOPICS) > 7:
    raise SystemExit(f'{len(TOPICS)} topics: at most 7, since the graph has 8 colours and the hub folder takes one')
state = VAULT / '.generator'
state.mkdir(parents=True, exist_ok=True)
hub = re.sub(r'[\\/:*?"<>|#^\[\]{}]', '', PROJECT).strip() or 'repo'

topics = state / 'topics.json'
if topics.exists():
    print(f'kept {topics}')
else:
    json.dump({
        '_doc': 'Vault folders are graph colour regions (8 colours; the hub folder is the 8th). '
                'zotero: item key -> folder. stub_rules: [folder, regex] pairs; the first regex '
                '(case-insensitive, on the title) that matches picks the folder of a stub or of a '
                'Zotero item not listed; default otherwise.',
        'folders': TOPICS, 'hub_folder': hub, 'default': TOPICS[0], 'zotero': {}, 'stub_rules': [],
    }, open(topics, 'w'), indent=1, ensure_ascii=False)
    print(f'wrote {topics}')

(state / 'repo_path').write_text(str(REPO) + '\n')  # so the scripts find the project from here
cited = state / 'repo_cited.json'
if cited.exists():
    print(f'kept {cited}')
else:
    cited.write_text('[]\n')
    print(f'wrote {cited}')
print(f'vault: {VAULT}')
