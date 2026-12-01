"""Address compatibility through real upgrade subprocesses with fake git/hc."""
import os
from pathlib import Path
import shutil
import unittest
import test_cw


FAKE_GIT = r'''#!/usr/bin/env python3
import json, os, pathlib, sys
args = sys.argv[1:]
with open(os.environ['FAKE_LOG'], 'a') as stream:
    stream.write(json.dumps(['git', *args]) + '\n')
if args[:2] != ['--no-optional-locks', '-C']:
    sys.exit(99)
operation = args[3:]
if operation == ['rev-parse', '--show-toplevel']:
    print(pathlib.Path(args[2]).resolve())
elif operation == ['rev-parse', '--verify', 'HEAD^{commit}']:
    print('a' * 40)
elif operation[:3] == ['status', '--porcelain=v1', '--untracked-files=all']:
    pass
elif operation == ['remote', 'get-url', 'origin']:
    print('https://example.invalid/team/kit.git')
elif operation == ['rev-parse', '--is-inside-work-tree']:
    print('false')
else:
    print('Unexpected fake git command: ' + repr(args), file=sys.stderr)
    sys.exit(99)
'''


class UpgradeInitTests(unittest.TestCase):
    for name in ('cw', 'calls', 'clear_calls', 'snapshot'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def setUp(self):
        test_cw.CWTests.setUp(self)
        self.kit = self.work / 'release kit'
        self.kit.mkdir()
        for name in ('bin', 'skills', 'templates'):
            shutil.copytree(test_cw.REPO / name, self.kit / name)
        fake = Path(self.env['PATH'].split(os.pathsep)[0]) / 'git'
        fake.write_text(FAKE_GIT)
        fake.chmod(0o755)
        self.script = self.kit / 'bin/cw'
        self.installed = self.root / 'cowork/cw'
        self.stamp = 'a' * 40 + ' https://example.invalid/team/kit.git\n'

    def upgrade_commands(self):
        return ((self.script, ('init', '--upgrade', '--apply')),
                (self.installed, ('upgrade', '--kit', self.kit, '--apply')))

    def assert_address_preserved(self, script, command, address, caller):
        path = self.root / 'cowork/coordinator.addr'
        path.write_bytes(address)
        (self.root / 'cowork/kit-version').write_text('previous-kit -\n')
        self.clear_calls()
        before = self.snapshot()
        result = self.cw(*command, script=script,
                         env={'HC_TERMINAL_ID': caller} if caller else None)
        after = self.snapshot()
        self.assertEqual(after['cowork/coordinator.addr'], before['cowork/coordinator.addr'])
        seat = f'cowork/projects/_misc/{test_cw.DAY}/coordinator.md'
        self.assertEqual(after[seat], before[seat])
        self.assertEqual((self.root / 'cowork/kit-version').read_text(), self.stamp)
        self.assertIn('cowork/kit-version: replace', result.stdout)
        self.assertTrue(self.calls())
        self.assertTrue(all(call[0] == 'git' for call in self.calls()), self.calls())
        self.assertFalse(any('pull' in call for call in self.calls()), self.calls())
        return result

    def assert_legacy_upgrade_and_migration(self, address, expected, caller):
        self.cw('init', '--apply', script=self.script)
        for script, command in self.upgrade_commands():
            with self.subTest(command=command, caller=caller):
                result = self.assert_address_preserved(script, command, address, caller)
                self.assertTrue(result.stdout.endswith('Next: cowork/cw migrate-layout\n'))
                env = {'HC_TERMINAL_ID': caller} if caller else None
                ordinary = self.cw('seats', script=self.installed, env=env, code=1)
                self.assertEqual(ordinary.stderr, 'cw: Legacy record layout; run cowork/cw migrate-layout.\n')
                self.cw('migrate-layout', '--apply', script=self.installed, env=env)
                self.assertEqual((self.root / 'cowork/coordinator.addr').read_bytes(), expected)
                self.cw('seats', script=self.installed, env=env)
                self.assertTrue(all(call[0] == 'git' for call in self.calls()), self.calls())

    def test_upgrade_preserves_single_line_address_until_migration(self):
        self.assert_legacy_upgrade_and_migration(b't8f name\r\n', b'* t8f name\n', 't8f')

    def test_upgrade_preserves_offline_address_until_migration(self):
        self.assert_legacy_upgrade_and_migration(b'- -\n', b'* - -\n', None)

    def test_upgrade_preserves_offline_address_with_a_live_caller(self):
        self.assert_legacy_upgrade_and_migration(b'- -\n', b'* - -\n', 't8f')

    def test_upgrade_preserves_project_address_table(self):
        self.cw('init', '--apply', script=self.script)
        address = b'* t8f Default coordinator\r\nalpha t2 Alpha coordinator\r\nbeta - -\r\n\r\n'
        for script, command in self.upgrade_commands():
            with self.subTest(command=command):
                result = self.assert_address_preserved(script, command, address, 't8f')
                self.assertNotIn('Next: cowork/cw migrate-layout', result.stdout)
                self.cw('seats', script=self.installed)

    def test_fresh_init_records_caller_address_and_seat_terminal(self):
        self.cw('init', '--apply', script=self.script, live=True)
        self.assertEqual((self.root / 'cowork/coordinator.addr').read_bytes(), b'* t1 caller\n')
        seat = self.root / f'cowork/projects/_misc/{test_cw.DAY}/coordinator.md'
        self.assertIn('terminal: caller (t1)', seat.read_text())
        self.assertEqual([call for call in self.calls() if call[0] != 'git'],
                         [['get', 't1', '--json']])


if __name__ == '__main__':
    unittest.main()
