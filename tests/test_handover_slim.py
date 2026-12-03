"""Exercise the rendered handover pack through the CLI in disposable projects."""
import subprocess
import unittest
from unittest import mock

import test_cw


class HandoverSlimTests(unittest.TestCase):
    for name in ('cw', 'configure', 'calls', 'clear_calls', 'install', 'new', 'module'):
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
        handover = self.module().section(before.decode(), 'Handover').splitlines()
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
        cli = self.module()
        text = cli.replace_section(self.old.read_text(), 'State', '- Reason: context\n')
        self.old.write_text(cli.replace_section(text, 'Handover', generated + kept))
        before = self.old.read_bytes()
        pack = self.cw('handover', 'pack').stdout
        self.assertIn('## State\n- Reason: context\n', pack)
        self.assertEqual(pack.split('## Handover\n')[1].split('\nBoard:')[0], kept)
        self.assertEqual(self.old.read_bytes(), before)

    def test_accept_adopt_and_read_only_screen_limits(self):
        screen = [f'predecessor screen line {n:02}' for n in range(1, 41)]
        self.configure(screen='\n'.join(screen))
        successor = self.new('successor', seat='coordinator', size='small')
        self.cw('set', successor, 'kind=seat', 'parent=coordinator')
        pack = self.cw('handover', 'pack', live=True)
        accept = self.cw('handover', '--accept', env={'HC_TERMINAL_ID': 't2', 'COWORK_TASK': str(successor)})
        adopt = self.cw('handover', 'adopt', env={'HC_TERMINAL_ID': 't3'})
        for result, tid, limit in ((pack, 't1', 40), (accept, 't1', 10), (adopt, 't2', 40)):
            self.assertEqual(result.stdout.split(f'\nScreen: {tid}\n')[1].splitlines(), screen[-limit:])
            self.assertIn(['read', '--lines', str(limit), tid], self.calls())

    def test_git_paths_renames_groups_and_root_file_overflow(self):
        def git(*args):
            subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@localhost',
                            '-c', 'commit.gpgSign=false', *args], cwd=self.root, env=self.env,
                           capture_output=True, check=True)

        git('init', '-q')
        for folder in ('many entries', 'one entry'):
            (self.root / folder).mkdir()
            (self.root / folder / 'tracked').write_text('tracked\n')
        (self.root / 'old name').write_text('unique rename contents\n')
        git('add', '.')
        git('commit', '-qm', 'Fixture baseline')
        git('mv', 'old name', 'renamed file')
        (self.root / 'many entries/tracked').write_text('changed\n')
        (self.root / 'newdir').mkdir()
        for name in ('newdir/one', 'one entry/新 file', 'many entries/first', 'many entries/second'):
            (self.root / name).write_text('new\n')
        for n in range(11):
            (self.root / f'file{n:02}').touch()
        (self.root / 'a\rb').touch()
        git_section = self.cw('handover', 'pack').stdout.split('\nGit:\n')[1].split('\nScreen:')[0]
        self.assertEqual(git_section.splitlines(),
                         [' M many entries/tracked', 'R  old name -> renamed file', '?? "a\\rb"']
                         + [f'?? file{n:02}' for n in range(9)]
                         + ['?? many entries/ (2 entries)', '?? newdir/', '?? one entry/新 file', '... 2 more'])
