"""Exercise the rendered handover pack through the CLI in disposable projects."""
import subprocess
import unittest
from unittest import mock

import test_cw
from cwlib import records


class HandoverSlimTests(unittest.TestCase):
    for name in ('cw', 'configure', 'calls', 'clear_calls', 'install', 'new'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def setUp(self):
        scratch = test_cw.SCRATCH / 'handover-slim'
        scratch.mkdir(parents=True, exist_ok=True)
        with mock.patch.object(test_cw, 'SCRATCH', scratch):
            test_cw.CWTests.setUp(self)
        self.install(live=True)
        self.old = self.root / f'cowork/projects/_misc/{test_cw.DAY}/coordinator.md'

    def test_pack_hides_the_three_generated_lines_but_keeps_the_launched_record(self):
        self.configure(accept=True)
        self.cw('handover', 'context', live=True)
        launched = self.old.with_name('coordinator-2.md')
        before = launched.read_bytes()
        handover = records.section(before.decode(), 'Handover').splitlines()
        self.assertEqual(handover[:2], [f'- Read outgoing coordinator record: {self.old.relative_to(self.root)}',
                                       '- Reason: context'])
        self.assertTrue(handover[2].startswith('- Launch prompt: '))
        pack = self.cw('handover', 'pack', '--from', launched).stdout
        self.assertEqual(pack.split('## Handover\n')[1].split('\nBoard:')[0], '')
        self.assertEqual(launched.read_bytes(), before)

    def test_free_form_reason_and_other_lines_remain_verbatim(self):
        kept = ('- Reason: context; the user asked the successor to explain every command in Chinese.\n'
                '\n  - Launch prompt: retain indentation  \n'
                '\t- Read outgoing coordinator record: example\n- Reason: project alpha pending review\n'
                '- Reason: project -invalid\n- Reason: tokens \n- Next step\n')
        generated = ''.join(f'- Reason: {value}\n' for value in ('tokens', 'adopt', 'context', 'project ab-1'))

        text = records.replace_section(self.old.read_text(), 'State', '- Reason: context\n')
        self.old.write_text(records.replace_section(text, 'Handover', generated + kept))
        before = self.old.read_bytes()
        pack = self.cw('handover', 'pack').stdout
        self.assertIn('## State\n- Reason: context\n', pack)
        self.assertEqual(pack.split('## Handover\n')[1].split('\nBoard:')[0], kept)
        self.assertEqual(self.old.read_bytes(), before)

    def test_launch_needs_content_beyond_empty_bullets_and_generated_fields(self):
        self.configure(accept=True)
        text = records.replace_section(self.old.read_text(), 'State', '')
        for placeholder in ('-', '*', '-   ', '  + ', '- Reason: context\n- Launch prompt: start\n  * ',
                            '- Now: -\n- Active:\n* Open decisions:   -\n  + Next & guardrails:'):
            with self.subTest(placeholder=placeholder):
                self.old.write_text(records.replace_section(text, 'Handover', placeholder + '\n'))
                result = self.cw('handover', 'context', live=True, code=1)
                self.assertIn('session summary', result.stderr)
                self.assertNotIn('run', [call[0] for call in self.calls()])
        reason = '- Reason: release signed. Continue validation with sample B.\n'
        self.old.write_text(records.replace_section(text, 'Handover', reason))
        self.cw('handover', 'context', live=True)
        self.assertEqual([call[0] for call in self.calls()].count('run'), 1)

    def test_accept_empty_bullet_reads_screen_once(self):
        screen = [f'line {n}' for n in range(45)]
        self.configure(screen='\n'.join(screen))
        self.old.write_text(records.replace_section(self.old.read_text(), 'Handover', '- Now: -\n- Active:\n'))
        successor = test_cw.pending_successor(self.root)
        self.clear_calls()
        result = self.cw('handover', '--accept', env={'HC_TERMINAL_ID': 't2', 'COWORK_TASK': str(successor)})
        self.assertEqual([c for c in self.calls() if c[0] == 'read'], [['read', '--lines', '40', 't1']])
        self.assertEqual(result.stdout.split('\nScreen: t1\n')[1].splitlines(), screen[-40:])

    def test_accept_omits_screen_only_when_summary_present(self):
        screen = [f'predecessor screen line {n:02}' for n in range(45)]
        self.configure(screen='\n'.join(screen))
        reason = '- Reason: release signed. Continue validation with sample B.\n'
        self.old.write_text(records.replace_section(self.old.read_text(), 'Handover', reason))
        successor = test_cw.pending_successor(self.root)
        pack = self.cw('handover', 'pack', live=True)
        self.assertEqual(pack.stdout.split('\nScreen: t1\n')[1].splitlines(), screen[-40:])
        self.clear_calls()
        env = {'HC_TERMINAL_ID': 't2', 'COWORK_TASK': str(successor)}
        accept = self.cw('handover', '--accept', env=env)
        self.assertIn('## Handover\n' + reason, accept.stdout)
        self.assertNotIn('Screen:', accept.stdout)
        self.assertNotIn('read', [call[0] for call in self.calls()])
        generated = '- Read outgoing coordinator record: previous.md\n- Reason: context\n- Launch prompt: start\n \n'
        self.old.write_text(records.replace_section(self.old.read_text(), 'Handover', generated))
        repeat = self.cw('handover', '--accept', env=env)
        successor.write_text(records.replace_section(successor.read_text(), 'Handover', '- New summary\n'))
        adopt = self.cw('handover', 'adopt', env={'HC_TERMINAL_ID': 't3'})
        for result, tid in ((repeat, 't1'), (adopt, 't2')):
            self.assertEqual(result.stdout.split(f'\nScreen: {tid}\n')[1].splitlines(), screen[-40:])
            self.assertIn(['read', '--lines', '40', tid], self.calls())

    def test_active_plans_use_status_and_limit_after_filtering(self):
        self.cw('project', 'new', 'alpha')
        readme = self.root / 'cowork/projects/alpha/README.md'
        table = ('Plan notes\n\n| Task | Status | Next |\n|---|:---:|---|\n'
                 '| retired | Closed 12-01 | pending |\n| old | Superseded by 3 | open |\n'
                 '| emphasized | **Closed** | pending |\n| stale | _Superseded_ | open |\n')
        readme.write_text(records.replace_section(readme.read_text(), 'Plan', table))
        pack = self.cw('handover', 'pack').stdout
        self.assertNotIn('Active plans:', pack)
        self.assertNotIn('Status doc (', pack)
        active = [f'| work {n} | Running | Closed previous phase |' for n in range(10)]
        table += '\n'.join(active) + '\n'
        readme.write_text(records.replace_section(readme.read_text(), 'Plan', table))
        pack = self.cw('handover', 'pack').stdout
        self.assertEqual(pack.split('Active plans:\n')[1].split('Decisions:')[0].splitlines(), active[:8])

    def test_plan_status_must_be_in_header_and_dash_is_data(self):
        self.cw('project', 'new', 'alpha')
        readme = self.root / 'cowork/projects/alpha/README.md'
        for table in ('| Task | Summary |\n|---|---|\n| one | Status |\n| two | next |\n',
                      'Task | Status\n--- | pending\none | open\n',
                      'Task | Status\n\n--- | ---\none | open\n'):
            with self.subTest(table=table):
                readme.write_text(records.replace_section(readme.read_text(), 'Plan', table))
                self.assertNotIn('Active plans:', self.cw('handover', 'pack').stdout)
        table = '| Task | Status | Next |\n|:-|:-:|---:|\n| one | - | pending |\n|---|---|---|\n'
        readme.write_text(records.replace_section(readme.read_text(), 'Plan', table))
        self.assertIn('Active plans:\n| one | - | pending |\nDecisions:', self.cw('handover', 'pack').stdout)

    def test_shared_status_doc_printed_once_unless_empty(self):
        self.cw('project', 'new', 'alpha')
        self.cw('project', 'new', 'beta')
        folder = self.root / 'docs'
        for name in ('docs', 'Docs'):
            if folder.name != name:
                folder = folder.rename(self.root / name)
            path = folder / 'STATUS.md'
            for body in ('', '  \t\r\n \n', '\n' * 25 + 'outside excerpt\n', ' ' * 1537):
                with self.subTest(folder=name, body_length=len(body)):
                    path.write_text(body)
                    pack = self.cw('handover', 'pack').stdout
                    self.assertEqual(pack.count('Direction:\n'), 2)
                    self.assertNotIn('Status doc (', pack)
            path.write_text('Shared update.\n')
            pack = self.cw('handover', 'pack').stdout
            self.assertEqual(pack.count(f'Status doc ({name}/STATUS.md):\nShared update.\n'), 1)

    def test_status_doc_line_cap_and_exact_case(self):
        self.cw('project', 'new', 'alpha')
        folder = self.root / 'docs'
        folder.mkdir(exist_ok=True)
        wrong = folder / 'status.md'
        wrong.write_text('wrong case\n')
        self.assertNotIn('Status doc (', self.cw('handover', 'pack').stdout)
        wrong.unlink()
        path = folder / 'STATUS.md'
        lines = ''.join(f'line {n}\n' for n in range(25))
        path.write_text(lines)
        header = 'Status doc (docs/STATUS.md):\n'
        self.assertIn(header + lines + '\nProjects:', self.cw('handover', 'pack').stdout)
        path.write_text(lines + 'line 26\n')
        self.assertIn(header + lines + '... (truncated)\n\nProjects:', self.cw('handover', 'pack').stdout)

    def test_uppercase_docs_byte_cap_preserves_utf8(self):
        self.cw('project', 'new', 'alpha')
        folder = self.root / 'Docs'
        if (self.root / 'docs').exists():
            (self.root / 'docs').rename(folder)
        folder.mkdir(exist_ok=True)
        path = folder / 'STATUS.md'
        header = 'Status doc (Docs/STATUS.md):\n'
        exact = '文' * 512
        path.write_text(exact)
        self.assertIn(header + exact + '\n\nProjects:', self.cw('handover', 'pack').stdout)
        path.write_text('a' + exact)
        self.assertIn(header + 'a' + exact[:-1] + '\n... (truncated)\n\nProjects:', self.cw('handover', 'pack').stdout)

    def git(self, *args):
        subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@localhost',
                        '-c', 'commit.gpgSign=false', *args], cwd=self.root, env=self.env,
                       capture_output=True, check=True)

    def git_section(self):
        return self.cw('handover', 'pack').stdout.split('\nGit:\n')[1].split('\nScreen:')[0].splitlines()

    def test_git_omits_only_root_coordination_directories(self):
        self.git('init', '-q')
        local = ('cowork', 'output', '.scratch', '.tmp')
        for folder in (*local, 'src/output'):
            (self.root / folder).mkdir(parents=True, exist_ok=True)
            (self.root / folder / 'tracked').write_text(folder)
        self.git('add', '-f', '.')
        self.git('commit', '-qm', 'Fixture baseline')
        for folder in local:
            (self.root / folder / 'tracked').write_text('changed')
            (self.root / folder / 'new').touch()
        self.assertEqual(self.git_section(), ['Clean.'])
        (self.root / 'src/output/tracked').write_text('real change')
        (self.root / 'output.py').touch()
        self.assertEqual(self.git_section(), [' M src/output/tracked', '?? output.py'])

    def test_git_paths_renames_groups_and_root_file_overflow(self):
        self.git('init', '-q')
        for folder in ('many entries', 'one entry'):
            (self.root / folder).mkdir()
            (self.root / folder / 'tracked').write_text('tracked\n')
        (self.root / 'old name').write_text('unique rename contents\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'Fixture baseline')
        self.git('mv', 'old name', 'renamed file')
        (self.root / 'many entries/tracked').write_text('changed\n')
        (self.root / 'newdir').mkdir()
        for name in ('newdir/one', 'one entry/新 file', 'many entries/first', 'many entries/second'):
            (self.root / name).write_text('new\n')
        for n in range(11):
            (self.root / f'file{n:02}').touch()
        (self.root / 'a\rb').touch()
        self.assertEqual(self.git_section(),
                         [' M many entries/tracked', 'R  old name -> renamed file', '?? "a\\rb"']
                         + [f'?? file{n:02}' for n in range(9)]
                         + ['?? many entries/ (2 entries)', '?? newdir/', '?? one entry/新 file', '... 2 more'])
