"""Offline tests for the plugin: its manifests, workflow-init, the hooks, and the literature pipeline.

    python3 -m unittest discover -s tests -v      (from the repo root)

Each test builds a throwaway git project in a temporary folder and runs the plugin's
scripts against it from this checkout, as an installed plugin would, so nothing
outside that folder is touched. No network, no Zotero.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INIT = os.path.join(ROOT, 'bin', 'workflow-init')
VERIFY = os.path.join(ROOT, 'bin', 'workflow-verify')
HOOKS = os.path.join(ROOT, 'hooks')


def read(path):
    with open(path) as f:
        return f.read()


def load(path):
    with open(path) as f:
        return json.load(f)


def dump(obj, path):
    with open(path, 'w') as f:
        json.dump(obj, f)


def run(cmd, cwd, stdin=None, env=None, check=True):
    r = subprocess.run(cmd, cwd=cwd, input=stdin, capture_output=True, text=True, shell=isinstance(cmd, str),
                       env=env)
    if check and r.returncode != 0:
        raise AssertionError(f'{cmd} -> {r.returncode}\n{r.stdout}\n{r.stderr}')
    return r


class Project:
    """A temporary git project, set up by workflow-init, with a trivial test suite."""

    def __init__(self, verify='python3 -m unittest discover -s tests -q'):
        self.tmp = tempfile.mkdtemp(prefix='awt-')
        self.dir = os.path.join(self.tmp, 'demo')
        os.makedirs(os.path.join(self.dir, 'src'))
        os.makedirs(os.path.join(self.dir, 'tests'))
        self.write('src/calc.py', 'def add(a, b):\n    return a + b\n')
        self.write('tests/test_calc.py', 'import sys, unittest\nsys.path.insert(0, "src")\nimport calc\n\n'
                   'class T(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(calc.add(2, 3), 5)\n')
        self.write('README.md', '# demo\n')
        self.git('init', '-q', '-b', 'main')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'user.name', 'Test')
        # A throwaway repo: keep any global commit hooks (author checks) out of it.
        self.git('config', 'core.hooksPath', os.path.join(self.tmp, 'no-hooks'))
        self.git('add', '-A')
        self.git('commit', '-q', '-m', 'init')
        self.init_out = run([sys.executable, INIT, self.dir], self.dir).stdout
        cfg = self.config()
        cfg['project'] = 'demo'
        cfg['verify']['command'] = verify
        self.write('.claude/workflow.json', json.dumps(cfg, indent=2))
        self.git('add', '-A')
        self.git('commit', '-q', '-m', 'install workflow')

    def path(self, rel):
        return os.path.join(self.dir, rel)

    def write(self, rel, text):
        os.makedirs(os.path.dirname(self.path(rel)), exist_ok=True)
        with open(self.path(rel), 'w') as f:
            f.write(text)

    def config(self):
        with open(self.path('.claude/workflow.json')) as f:
            return json.load(f)

    def git(self, *args):
        return run(['git', *args], self.dir).stdout.strip()

    def hook(self, name, payload):
        r = run([sys.executable, os.path.join(HOOKS, name)], self.dir, stdin=json.dumps(payload), check=False)
        return r.returncode, r.stderr

    def transcript(self):
        """A file standing in for the session transcript, shaped like Claude Code's: a first line
        with no time, then the first stamped entry, which is when the session began."""
        time.sleep(0.05)  # the stamp has millisecond resolution; keep it clear of a write just before
        now = time.time()
        p = os.path.join(self.tmp, f'transcript-{now}.jsonl')
        stamp = time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime(now)) + '.%03dZ' % int(now % 1 * 1000)
        with open(p, 'w') as f:
            f.write(json.dumps({'type': 'session-owner'}) + '\n')
            f.write(json.dumps({'type': 'user', 'timestamp': stamp}) + '\n')
        time.sleep(1.1)  # file times have a resolution that must separate start from edits
        return p

    def close(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class InitTest(unittest.TestCase):
    def setUp(self):
        self.p = Project()

    def tearDown(self):
        self.p.close()

    def test_creates_the_project_files(self):
        for rel in ('.claude/workflow.json', '.claude/workflow.md', '.claude/backlog/backlog.md',
                    '.claude/backlog/closed', '.claude/backlog/repro', '.claude/ideas/items',
                    '.claude/rules/example-topic.md', 'CLAUDE.md'):
            self.assertTrue(os.path.exists(self.p.path(rel)), rel)
        self.assertFalse(os.path.exists(self.p.path('.claude/skills')), 'skills belong to the plugin')
        self.assertFalse(os.path.exists(self.p.path('.claude/settings.json')), 'hooks belong to the plugin')
        gi = read(self.p.path('.gitignore')).split('\n')
        for line in ('.claude/state/', '.claude/overnight/', '.claude/bughunt/', '.claude/worktrees/',
                     '.claude/settings.local.json'):
            self.assertIn(line, gi)
        self.assertIn('agent-workflow:start', read(self.p.path('CLAUDE.md')))

    def test_second_run_changes_nothing_and_keeps_edits(self):
        self.p.write('.claude/workflow.md', '# mine\n')
        self.p.write('.claude/backlog/backlog.md', '# list\n\n1. **x**\n')
        out = run([sys.executable, INIT, '--update'], self.p.dir).stdout
        self.assertNotIn('created', out)
        self.assertEqual(read(self.p.path('.claude/workflow.md')), '# mine\n')
        self.assertIn('1. **x**', read(self.p.path('.claude/backlog/backlog.md')))
        self.assertEqual(read(self.p.path('CLAUDE.md')).count('agent-workflow:start'), 1)
        self.assertEqual(read(self.p.path('.gitignore')).count('.claude/state/'), 1)

    def test_update_replaces_only_the_section(self):
        cm = read(self.p.path('CLAUDE.md'))
        self.p.write('CLAUDE.md', '# Mine\n\nkeep this\n\n' + cm.replace('one central backlog', 'OLD TEXT'))
        out = run([sys.executable, INIT, '--update'], self.p.dir).stdout
        self.assertIn('section replaced', out)
        new = read(self.p.path('CLAUDE.md'))
        self.assertIn('keep this', new)
        self.assertNotIn('OLD TEXT', new)

    def test_example_rule_not_brought_back(self):
        os.remove(self.p.path('.claude/rules/example-topic.md'))
        self.p.write('.claude/rules/core.md', '---\npaths:\n  - "src/*"\n---\n')
        run([sys.executable, INIT, '--update'], self.p.dir)
        self.assertFalse(os.path.exists(self.p.path('.claude/rules/example-topic.md')))

    def test_refuses_when_git_ignores_the_project_files(self):
        # A fresh worktree holds only what git tracks, so ignored settings would be missing in it.
        d = tempfile.mkdtemp()
        try:
            run(['git', 'init', '-q', '-b', 'main'], d)
            with open(os.path.join(d, '.gitignore'), 'w') as f:
                f.write('.claude/\n')
            r = run([sys.executable, INIT], d, check=False)
            self.assertEqual(r.returncode, 1)
            self.assertIn('.claude/workflow.json', r.stderr)
            self.assertFalse(os.path.exists(os.path.join(d, '.claude')))
            self.assertFalse(os.path.exists(os.path.join(d, 'CLAUDE.md')))
            # The rule the message proposes is accepted.
            with open(os.path.join(d, '.gitignore'), 'w') as f:
                f.write('.claude/*\n!.claude/workflow.json\n!.claude/workflow.md\n!.claude/backlog/\n'
                        '!.claude/ideas/\n!.claude/rules/\n')
            run([sys.executable, INIT], d)
            run(['git', 'add', '-A'], d)
            self.assertIn('.claude/backlog/backlog.md', run(['git', 'ls-files'], d).stdout)
            self.assertNotIn('.claude/state', run(['git', 'ls-files'], d).stdout)
        finally:
            shutil.rmtree(d)

    def test_refuses_outside_git(self):
        d = tempfile.mkdtemp()
        try:
            self.assertEqual(run([sys.executable, INIT, d], d, check=False).returncode, 1)
        finally:
            shutil.rmtree(d)


class NextItemTest(unittest.TestCase):
    def setUp(self):
        self.p = Project()

    def tearDown(self):
        self.p.close()

    def next(self):
        return run([sys.executable, os.path.join(ROOT, 'bin', 'workflow-next-item')], self.p.dir).stdout.strip()

    def test_counts_every_branch_and_the_closed_folder(self):
        self.assertEqual(self.next(), '1')
        backlog = read(self.p.path('.claude/backlog/backlog.md'))
        # An item added on another branch, which this checkout's list does not show.
        self.p.git('checkout', '-q', '-b', 'bug-hunt-x')
        self.p.write('.claude/backlog/backlog.md', backlog + '\n1. **a**\n   1. not an item\n\n2. **b**\n')
        self.p.git('commit', '-qam', 'item')
        self.p.git('checkout', '-q', 'main')
        self.assertEqual(self.next(), '3')
        # An uncommitted item here, and a closed one whose text moved out of the list.
        self.p.write('.claude/backlog/backlog.md', backlog + '\n4. **c**\n')
        self.assertEqual(self.next(), '5')
        self.p.write('.claude/backlog/closed/item-09.md', 'x\n')
        self.assertEqual(self.next(), '10')


class PluginTest(unittest.TestCase):
    def test_manifests(self):
        plugin = load(os.path.join(ROOT, '.claude-plugin', 'plugin.json'))
        market = load(os.path.join(ROOT, '.claude-plugin', 'marketplace.json'))
        self.assertEqual(market['plugins'][0]['name'], plugin['name'])
        self.assertEqual(market['plugins'][0]['source'], './')
        for name in ('backlog', 'bughunt', 'overnight', 'get-it-done', 'literature', 'ideas', 'workflow-setup'):
            self.assertTrue(read(os.path.join(ROOT, 'skills', name, 'SKILL.md')).startswith('---\nname: ' + name + '\n'), name)

    def test_hook_commands_point_at_files(self):
        for entries in load(os.path.join(HOOKS, 'hooks.json'))['hooks'].values():
            for e in entries:
                for h in e['hooks']:
                    path = h['command'].split('"')[1].replace('${CLAUDE_PLUGIN_ROOT}', ROOT)
                    self.assertTrue(os.path.exists(path), path)

    def test_scripts_are_executable(self):
        pipeline = os.path.join(ROOT, 'skills', 'literature', 'pipeline')
        scripts = [os.path.join(ROOT, 'bin', f) for f in os.listdir(os.path.join(ROOT, 'bin'))]
        scripts += [os.path.join(pipeline, f) for f in os.listdir(pipeline) if f.endswith('.sh')]
        for path in scripts:
            self.assertTrue(os.access(path, os.X_OK), path)

    def test_shell_scripts_are_bash(self):
        # zsh is not on every machine (most Linux images lack it); bash is.
        pipeline = os.path.join(ROOT, 'skills', 'literature', 'pipeline')
        for f in (f for f in os.listdir(pipeline) if f.endswith('.sh')):
            path = os.path.join(pipeline, f)
            self.assertEqual(read(path).split('\n', 1)[0], '#!/usr/bin/env bash', f)
            run(['bash', '-n', path], ROOT)

    def test_no_old_layout_paths(self):
        r = run(['grep', '-rnE', r'\.claude/(skills|hooks)/|install\.sh', 'skills', 'hooks', 'templates'], ROOT, check=False)
        self.assertEqual(r.stdout.strip(), '', r.stdout)

    def test_nothing_machine_specific(self):
        # The plugin serves any project on any machine: no home directory, no one machine's install paths.
        r = run(['grep', '-rInE', r'/Users/|/home/|/opt/(anaconda|homebrew)|~/Documents/GitHub',
                 'skills', 'hooks', 'bin', 'templates', 'README.md', '.claude-plugin'], ROOT, check=False)
        self.assertEqual(r.stdout.strip(), '', 'machine-specific paths left in: ' + r.stdout)

    @unittest.skipUnless(shutil.which('claude'), 'needs the claude CLI')
    def test_claude_validates_it(self):
        r = run(['claude', 'plugin', 'validate', '--strict', '.'], ROOT, check=False)
        self.assertIn('Validation passed', r.stdout + r.stderr, r.stdout + r.stderr)


class VerifyGateTest(unittest.TestCase):
    def setUp(self):
        self.p = Project()

    def tearDown(self):
        self.p.close()

    def payload(self, transcript, active=False):
        return {'cwd': self.p.dir, 'transcript_path': transcript, 'stop_hook_active': active}

    def test_no_change_lets_stop_through(self):
        code, _ = self.p.hook('verify_gate.py', self.payload(self.p.transcript()))
        self.assertEqual(code, 0)

    def test_change_then_verify(self):
        t = self.p.transcript()
        self.p.write('src/calc.py', 'def add(a, b):\n    return a + b  # touched\n')
        code, err = self.p.hook('verify_gate.py', self.payload(t))
        self.assertEqual(code, 2, err)
        self.assertIn('src/calc.py', err)
        # The second stop in a row is always let through.
        self.assertEqual(self.p.hook('verify_gate.py', self.payload(t, active=True))[0], 0)
        r = run([sys.executable, VERIFY], self.p.dir)
        self.assertIn('verify: PASS', r.stdout)
        self.assertEqual(self.p.hook('verify_gate.py', self.payload(t))[0], 0)
        # An edit after the passing run is charged again.
        time.sleep(1.1)
        self.p.write('src/calc.py', 'def add(a, b):\n    return b + a\n')
        self.assertEqual(self.p.hook('verify_gate.py', self.payload(t))[0], 2)

    def test_transcript_written_after_the_edit_still_charges_it(self):
        # Every message appends to the transcript, so its change time is always newer than the
        # edits; the session start must come from inside it (Linux has no file birth time).
        t = self.p.transcript()
        self.p.write('src/calc.py', 'def add(a, b):\n    return a + b  # touched\n')
        time.sleep(1.1)
        with open(t, 'a') as f:
            f.write(json.dumps({'type': 'assistant', 'timestamp': '2099-01-01T00:00:00.000Z'}) + '\n')
        self.assertEqual(self.p.hook('verify_gate.py', self.payload(t))[0], 2)

    def test_subagent_is_charged_from_its_own_start(self):
        # SubagentStop carries the session's transcript and the subagent's own; the subagent began later,
        # and the session's edits before that are not its own.
        session = self.p.transcript()
        self.p.write('src/calc.py', 'def add(a, b):\n    return a + b  # the session edit\n')
        agent = self.p.transcript()
        payload = dict(self.payload(session), agent_transcript_path=agent)
        self.assertEqual(self.p.hook('verify_gate.py', payload)[0], 0)
        self.p.write('src/new.py', 'X = 1\n')
        self.assertEqual(self.p.hook('verify_gate.py', payload)[0], 2)
        self.assertEqual(self.p.hook('verify_gate.py', dict(payload, stop_hook_active=True))[0], 0)

    def test_recorded_start_stands_in_for_a_transcript_without_times(self):
        t = os.path.join(self.p.tmp, 'plain.jsonl')
        with open(t, 'w') as f:
            f.write(json.dumps({'type': 'user'}) + '\n')
        time.sleep(1.1)
        self.p.write('src/calc.py', 'def add(a, b):\n    return a + b  # before the session\n')
        time.sleep(1.1)
        start = {'cwd': self.p.dir, 'session_id': 'abc-123', 'source': 'startup'}
        self.assertEqual(self.p.hook('session_start.py', start)[0], 0)
        record = self.p.path('.claude/state/sessions/abc-123')
        began = read(record)
        payload = dict(self.payload(t), session_id='abc-123')
        self.assertEqual(self.p.hook('verify_gate.py', payload)[0], 0)
        time.sleep(1.1)
        self.p.write('src/new.py', 'X = 1\n')
        self.assertEqual(self.p.hook('verify_gate.py', payload)[0], 2)
        # A resume or a compaction runs the hook again and must not move the time.
        self.p.hook('session_start.py', dict(start, source='compact'))
        self.assertEqual(read(record), began)
        self.assertEqual(self.p.git('status', '--short', '--', '.claude'), '')

    def test_session_start_leaves_other_projects_alone(self):
        d = tempfile.mkdtemp()
        try:
            run(['git', 'init', '-q'], d)
            r = run([sys.executable, os.path.join(HOOKS, 'session_start.py')], d,
                    stdin=json.dumps({'cwd': d, 'session_id': 's'}))
            self.assertEqual(os.listdir(d), ['.git'])
            self.assertEqual(r.stdout + r.stderr, '')
        finally:
            shutil.rmtree(d)

    def test_failing_verify_removes_the_record(self):
        t = self.p.transcript()
        run([sys.executable, VERIFY], self.p.dir)
        time.sleep(1.1)
        self.p.write('src/calc.py', 'def add(a, b):\n    return a - b\n')
        r = run([sys.executable, VERIFY], self.p.dir, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('verify: FAIL', r.stdout)
        self.assertFalse(os.path.exists(self.p.path('.claude/state/verify.passed')))
        self.assertEqual(self.p.hook('verify_gate.py', self.payload(t))[0], 2)

    def test_ignored_and_preexisting_changes_are_not_charged(self):
        self.p.write('src/calc.py', 'def add(a, b):\n    return a + b  # a peer edit before the session\n')
        t = self.p.transcript()
        self.p.write('docs/notes.md', 'only docs\n')
        self.p.write('.claude/backlog/backlog.md', read(self.p.path('.claude/backlog/backlog.md')) + '\n1. x\n')
        self.assertEqual(self.p.hook('verify_gate.py', self.payload(t))[0], 0)

    def test_committed_change_on_main_is_charged(self):
        t = self.p.transcript()
        self.p.write('src/new.py', 'X = 1\n')
        self.p.git('add', '-A')
        self.p.git('commit', '-q', '-m', 'add new')
        self.assertEqual(self.p.hook('verify_gate.py', self.payload(t))[0], 2)

    def test_deleted_file_is_charged(self):
        t = self.p.transcript()
        os.remove(self.p.path('src/calc.py'))
        self.assertEqual(self.p.hook('verify_gate.py', self.payload(t))[0], 2)

    def test_empty_command_disables_gate(self):
        cfg = self.p.config()
        cfg['verify']['command'] = ''
        self.p.write('.claude/workflow.json', json.dumps(cfg))
        t = self.p.transcript()
        self.p.write('src/calc.py', 'pass\n')
        self.assertEqual(self.p.hook('verify_gate.py', self.payload(t))[0], 0)
        r = run([sys.executable, VERIFY], self.p.dir, check=False)
        self.assertEqual(r.returncode, 2)

    def test_worktree_verifies_itself(self):
        wt = os.path.join(self.p.tmp, 'wt')
        self.p.git('worktree', 'add', '-q', '-b', 'night/x', wt)
        t = self.p.transcript()
        with open(os.path.join(wt, 'src/calc.py'), 'a') as f:
            f.write('# worker edit\n')
        payload = {'cwd': wt, 'transcript_path': t}
        r = run([sys.executable, os.path.join(HOOKS, 'verify_gate.py')], wt, stdin=json.dumps(payload), check=False)
        self.assertEqual(r.returncode, 2)
        run([sys.executable, VERIFY], wt)
        self.assertTrue(os.path.exists(os.path.join(wt, '.claude/state/verify.passed')))
        self.assertFalse(os.path.exists(self.p.path('.claude/state/verify.passed')))
        r = run([sys.executable, os.path.join(HOOKS, 'verify_gate.py')], wt, stdin=json.dumps(payload), check=False)
        self.assertEqual(r.returncode, 0)


class MergeGuardTest(unittest.TestCase):
    def setUp(self):
        self.p = Project()

    def tearDown(self):
        self.p.close()

    def guard(self, command):
        return self.p.hook('self_merge_guard.py', {'cwd': self.p.dir, 'tool_input': {'command': command}})[0]

    def test_self_merge_refused(self):
        self.assertEqual(self.guard('git merge main'), 2)
        self.assertEqual(self.guard('git status && git merge --ff-only main'), 2)
        self.assertEqual(self.guard(f'cd {self.p.dir} && git -C . merge HEAD'), 2)

    def test_other_merges_allowed(self):
        self.assertEqual(self.guard('git merge night/fix'), 0)
        self.assertEqual(self.guard('git merge --abort'), 0)
        self.assertEqual(self.guard('echo merge main'), 0)


class LiteratureTest(unittest.TestCase):
    """The vault builder, its check and the idea ranking on fixture data, with no network and no Zotero."""

    def setUp(self):
        self.p = Project()
        self.vault = os.path.join(self.p.tmp, 'vault')
        cfg = self.p.config()
        cfg['literature'].update(enabled=True, zotero_collection='demo', vault=self.vault,
                                 topics=['Methods', 'Data'])
        self.p.write('.claude/workflow.json', json.dumps(cfg))
        self.p.write('docs/literature/methods.md', '# Methods\n')
        self.pipe = os.path.join(ROOT, 'skills', 'literature', 'pipeline')

    def tearDown(self):
        self.p.close()

    def py(self, script, *args, check=True):
        return run([sys.executable, os.path.join(self.pipe, script), *args], os.path.join(self.vault, '.generator'),
                   check=check)

    def fixtures(self):
        g = os.path.join(self.vault, '.generator')
        oa = lambda i, title, year, refs: {'id': f'https://openalex.org/W{i}', 'title': title, 'publication_year': year,
                                           'cited_by_count': 10 * i, 'referenced_works': refs, 'authorships': [],
                                           'doi': None, 'abstract_inverted_index': {'An': [0], 'abstract': [1]}}
        z = [{'id': 1, 'key': 'AAAA1111', 'type': 'journalArticle',
              'fields': {'title': 'A method for #things', 'date': '2020', 'DOI': '10.1/a'},
              'creators': [['Smith', 'Ann', 'author']], 'notes': ['<p>Cited in demo: docs/literature/methods.md</p>'],
              'tags': [], 'pdfs': []},
             {'id': 2, 'key': 'BBBB2222', 'type': 'journalArticle',
              'fields': {'title': 'Data that [[breaks]] links', 'date': '2022'},
              'creators': [['Jones', 'Bo', 'author']], 'notes': [], 'tags': [], 'pdfs': []}]
        dump(z, os.path.join(g, 'zotero.json'))
        dump({'AAAA1111': oa(1, 'A method for things', 2020, ['https://openalex.org/W9']),
                   'BBBB2222': oa(2, 'Data that breaks links', 2022, ['https://openalex.org/W1', 'https://openalex.org/W9'])},
             os.path.join(g, 'oa_zot.json'))
        dump([{'authors': ['Lee, Cy'], 'year': 2019, 'title': 'A cited report', 'venue': None, 'doi': None,
                    'type': 'report', 'cited_in': ['docs/literature/methods.md'], 'what_for': 'background',
                    'confidence': 'explicit', 'topic': 'Data'}], os.path.join(g, 'repo_cited.json'))
        dump({'0': oa(3, 'A cited report', 2019, ['https://openalex.org/W1'])}, os.path.join(g, 'oa_repo.json'))
        dump({'https://openalex.org/W9': oa(9, 'The classic everyone cites', 1990, [])},
             os.path.join(g, 'oa_stubs.json'))
        dump({'https://openalex.org/W9': 2}, os.path.join(g, 'ext2.json'))
        os.makedirs(os.path.join(g, 'fulltext'), exist_ok=True)

    def test_vault_builds_checks_and_ranks(self):
        r = run([sys.executable, os.path.join(self.pipe, 'init_vault.py')], self.p.dir)
        self.assertIn('wrote', r.stdout)
        self.fixtures()
        self.py('pdf_citations.py')
        out = self.py('build_vault.py', self.vault).stdout
        self.assertIn("'zotero': 2", out)
        self.assertIn("'stub': 1", out)
        self.py('check_vault.py', self.vault)
        hub = load(os.path.join(self.vault, '.generator', 'topics.json'))['hub_folder']
        self.assertEqual(hub, 'demo')
        self.assertTrue(os.path.exists(os.path.join(self.vault, hub, 'repo - literature-methods.md')))
        note = read(os.path.join(self.vault, 'Methods', 'Smith (2020) A method for things.md'))
        self.assertIn('cited_by_in_vault: 2', note)  # Jones and the repo report cite it
        self.assertIn('[[repo - literature-methods]]', note)
        self.assertIn('## Used in demo', note)
        # An idea resting on the most cited paper ranks first.
        ideas = self.p.path('.claude/ideas/items')
        for slug, key in (('weak', 'BBBB2222'), ('strong', 'AAAA1111')):
            with open(os.path.join(ideas, slug + '.md'), 'w') as f:
                f.write(f'---\ntitle: Idea {slug}\npapers: [{key}]\nsource: docs/literature/methods.md\n'
                        f'added: 2026-01-01\nstatus: open\n---\n')
        r = run([sys.executable, os.path.join(ROOT, 'skills', 'ideas', 'rank.py')], self.p.dir)
        self.assertIn('2 open ideas ranked', r.stdout)
        ranking = read(self.p.path('.claude/ideas/ranking.md'))
        self.assertLess(ranking.index('Idea strong'), ranking.index('Idea weak'))
        run([sys.executable, os.path.join(ROOT, 'skills', 'ideas', 'rank.py'), '--check'], self.p.dir)
        # The builder refuses to overwrite an edited note.
        time.sleep(2.5)
        with open(os.path.join(self.vault, 'Data', os.listdir(os.path.join(self.vault, 'Data'))[0]), 'a') as f:
            f.write('my own note\n')
        r = self.py('build_vault.py', self.vault, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('refusing to rebuild', r.stderr)

    def test_first_build_keeps_notes_it_did_not_write(self):
        # A vault setting that points at somebody's own notes: the first build has no stamp to compare with.
        run([sys.executable, os.path.join(self.pipe, 'init_vault.py')], self.p.dir)
        self.fixtures()
        own = os.path.join(self.vault, 'Methods', 'my own note.md')
        os.makedirs(os.path.dirname(own))
        with open(own, 'w') as f:
            f.write('mine\n')
        self.py('pdf_citations.py')
        r = self.py('build_vault.py', self.vault, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('my own note.md', r.stderr)
        self.assertEqual(read(own), 'mine\n')
        self.py('build_vault.py', self.vault, '--force')
        self.assertFalse(os.path.exists(own))

    def test_failed_lookup_is_not_cached_as_a_miss(self):
        d = tempfile.mkdtemp()
        code = ('import sys, json; sys.path.insert(0, sys.argv[1]); import oa; oa.time.sleep = lambda s: None\n'
                'print(oa.get("http://127.0.0.1:9/nothing-listens-here")); oa.save(); print(json.dumps(oa.cache))')
        try:
            r = run([sys.executable, '-c', code, self.pipe], d)
            self.assertEqual(r.stdout.split('\n')[0], 'None')
            self.assertIn('1 lookups got no answer', r.stdout)
            self.assertEqual(load(os.path.join(d, 'oa_cache.json')), {})
        finally:
            shutil.rmtree(d)

    def test_standards_and_venues(self):
        run([sys.executable, os.path.join(self.pipe, 'init_vault.py')], self.p.dir)
        self.fixtures()
        g = os.path.join(self.vault, '.generator')
        cited = load(os.path.join(g, 'repo_cited.json'))
        cited.append({'authors': [], 'year': 2022, 'title': 'RFC 9110: HTTP Semantics', 'venue': None, 'doi': None,
                      'type': 'standard', 'cited_in': ['docs/literature/methods.md'], 'what_for': 'protocol',
                      'confidence': 'explicit', 'topic': 'Methods'})
        dump(cited, os.path.join(g, 'repo_cited.json'))
        # OpenAlex sometimes lists a journal as a work that papers cite; it is a venue, not a paper.
        stubs = load(os.path.join(g, 'oa_stubs.json'))
        stubs['https://openalex.org/W8'] = {'id': 'https://openalex.org/W8', 'title': 'Journal of Examples',
                                            'publication_year': 2000, 'authorships': [], 'referenced_works': [],
                                            'primary_location': {'source': {'display_name': 'Journal of Examples'}}}
        dump(stubs, os.path.join(g, 'oa_stubs.json'))
        dump({'https://openalex.org/W9': 2, 'https://openalex.org/W8': 2}, os.path.join(g, 'ext2.json'))
        self.py('pdf_citations.py')
        out = self.py('build_vault.py', self.vault).stdout
        self.assertIn("'stub': 1", out)
        self.assertTrue(os.path.exists(os.path.join(self.vault, 'Methods', 'RFC 9110 (2022) HTTP Semantics.md')),
                        os.listdir(os.path.join(self.vault, 'Methods')))
        self.py('check_vault.py', self.vault)

    def test_rank_refuses_unknown_paper(self):
        run([sys.executable, os.path.join(self.pipe, 'init_vault.py')], self.p.dir)
        self.fixtures()
        self.py('pdf_citations.py')
        self.py('build_vault.py', self.vault)
        with open(self.p.path('.claude/ideas/items/x.md'), 'w') as f:
            f.write('---\ntitle: X\npapers: [NOPE0000]\nsource: s\nadded: 2026-01-01\nstatus: open\n---\n')
        r = run([sys.executable, os.path.join(ROOT, 'skills', 'ideas', 'rank.py')], self.p.dir, check=False)
        self.assertEqual(r.returncode, 1)
        self.assertIn('not in the vault: NOPE0000', r.stdout)


if __name__ == '__main__':
    unittest.main()
