"""Offline regressions for task arguments, receipt history and lock/trust safety."""
import contextlib
import errno
import io
import os
import shlex
import subprocess
import json
import unittest
from unittest import mock
from pathlib import Path
import fcntl
import sys
import tempfile
import time
import test_cw
from cwlib import approve, cli, core, herdr, locks, records, report
import test_cw_v3


class RuleTests(unittest.TestCase):
    for name in ('setUp', 'cw', 'configure', 'calls', 'clear_calls', 'install', 'new', 'snapshot', 'claude_screens'):
        locals()[name] = getattr(test_cw.CWTests, name)
    for name in ('record', 'lock', 'identity', 'copy_to_day'):
        locals()[name] = getattr(test_cw_v3.V3Tests, name)

    def test_task_args_new_set_quotes_legacy_and_all_adapters(self):
        self.install()
        for agent in ('claude', 'codex', 'agy'):
            with self.subTest(agent=agent):
                self.cw('seat', 'set', 'worker-light', agent, 'model', 'high', '--args=--label seat')
                p = self.record(agent, 'step', 'worker-light', '--args=--label "task # value" -a never')
                run = test_cw.first_command(self.cw('start', p, '--print').stdout)
                self.assertEqual(run[-6:], ['--label', 'seat', '--label', 'task # value', '-a', 'never'])
                p.write_text(p.read_text().replace(' -a never\n', ' -a never  # keep comment\n'))
                self.cw('set', p, 'args=--label "new # value"')
                self.assertIn('args: --label "new # value"  # keep comment', p.read_text())
                self.assertEqual(test_cw.first_command(self.cw('start', p, '--print').stdout)[-4:],
                                 ['--label', 'seat', '--label', 'new # value'])
                before = p.read_bytes()
                self.cw('set', p, 'args="unterminated', code=1)
                self.assertEqual(p.read_bytes(), before)
                p.write_text('\n'.join(line for line in p.read_text().splitlines() if not line.startswith('args:')) + '\n')
                self.assertEqual(test_cw.first_command(self.cw('start', p, '--print').stdout)[-2:], ['--label', 'seat'])
        self.cw('new', 'invalid', '--kind', 'step', '--seat', 'advisor', '--args="bad', code=1)
        self.assertFalse((self.root / f'cowork/projects/_misc/{test_cw.DAY}/invalid.md').exists())

        text = records.new_text('quotes', 'step', None, 'advisor')
        text = text.replace('args: -', 'args: --label "# same" # same')
        self.assertEqual(records.header(text)[0]['args'], '--label "# same"')
        self.assertEqual(self.calls(), [])

    def test_fresh_ignore_plan_partial_crlf_and_idempotence(self):
        cases = ((b'# retained\r\ncowork/ \t\r\n/.tmp/\t \r\ncustom', '/output/, /.scratch/, /.worktrees/',
                  b'\r\n/output/\r\n/.scratch/\r\n/.worktrees/\r\n'),
                 (b'local-files\r\ncache', '/cowork/, /output/, /.scratch/, /.tmp/, /.worktrees/',
                  b'\r\n/cowork/\r\n/output/\r\n/.scratch/\r\n/.tmp/\r\n/.worktrees/\r\n'),
                 (b'/cowork/ \t\noutput/\t\n/.scratch/ \n.tmp/\t \n/.worktrees/\t\n', '', b''),
                 (b'cowork/\noutput/\n.scratch/\n.tmp/\n.worktrees/\n', '', b''),
                 (b' cowork/\n/output/ # comment\nnested/.scratch/\n.tmp/*\n# /.worktrees/',
                  '/cowork/, /output/, /.scratch/, /.tmp/, /.worktrees/',
                  b'\n/cowork/\n/output/\n/.scratch/\n/.tmp/\n/.worktrees/\n'))
        for i, (original, additions, suffix) in enumerate(cases):
            with self.subTest(original=original), mock.patch.object(self, 'root', self.work / f'fresh-{i}'):
                self.root.mkdir()
                ignore = self.root / '.gitignore'
                ignore.write_bytes(original)
                plan = self.cw('init').stdout
                if additions:
                    self.assertIn('.gitignore: add ' + additions, plan)
                else:
                    self.assertNotIn('.gitignore: add ', plan)
                self.assertEqual(ignore.read_bytes(), original)
                self.install()
                expected = original + suffix
                self.assertEqual(ignore.read_bytes(), expected)
                before = self.snapshot()
                self.cw('init', '--apply')
                self.assertEqual(ignore.read_bytes(), expected)
                self.assertEqual(before, self.snapshot())

    def test_existing_init_and_upgrade_preserve_missing_ignore_defaults(self):
        self.install()
        ignore = self.root / '.gitignore'
        for content in (b'output/\r\ncustom', None):
            if content is None:
                ignore.unlink()
            else:
                ignore.write_bytes(content)
            missing = '/cowork/, /.scratch/, /.tmp/, /.worktrees/' if content else '/cowork/, /output/, /.scratch/, /.tmp/, /.worktrees/'
            note = 'Note: existing installation or --upgrade; .gitignore unchanged; missing defaults: ' + missing
            for flags in ((), ('--apply',), ('--upgrade',), ('--upgrade', '--apply')):
                result = self.cw('init', *flags)
                self.assertEqual(result.stdout.count(note + '\n'), 1)
                self.assertEqual(ignore.read_bytes() if ignore.exists() else None, content)

    def test_report_retry_preserves_failure_matches_payload_and_reflags(self):
        self.install(live=True)
        p = self.record('sender')
        env = {'COWORK_TASK': str(p)}
        self.cw('report', 'first try; evidence', live=True, env=env)
        self.assertIn('REPORT (delivered): first try; evidence', records.section(p.read_text(), 'Receipts'))
        payload = 'retry [literal]; evidence [v1]'
        self.configure(fail=['send'])
        self.cw('report', payload, live=True, env=env, code=1)
        failure = next(l for l in p.read_text().splitlines() if '(undelivered)' in l)
        self.assertIn('! undelivered report', self.cw('status').stdout)
        self.configure()
        self.cw('report', 'different; evidence', live=True, env=env)
        self.assertIn('! undelivered report', self.cw('status').stdout)
        self.cw('report', payload, live=True, env=env)
        self.assertIn(failure, p.read_text())
        self.assertIn('- REPORT (delivered): ' + payload, p.read_text())
        self.assertNotIn('undelivered report', self.cw('status').stdout)
        self.configure(fail=['send'])
        self.cw('report', payload, live=True, env=env, code=1)
        self.cw('set', p, 'status=closed', '--keep-terminal')
        self.assertIn('! undelivered report', self.cw('status').stdout)

    def test_direct_report_destinations_and_details_are_isolated(self):
        self.install(live=True)
        sender, peer = self.record('sender'), self.record('peer')
        self.cw('set', peer, 'terminal=peer (t7)')
        payload = 'same; evidence [v1]'
        env = {'COWORK_TASK': str(sender)}
        self.configure(fail=['send'])
        self.cw('report', '--to', 'peer', payload, live=True, env=env, code=1)

        self.assertEqual(records.unresolved_reports(sender.read_text()), {('peer', payload), ('coordinator', payload)})
        self.configure()
        self.cw('report', payload, live=True, env=env)
        self.assertEqual(records.unresolved_reports(sender.read_text()), {('peer', payload)})
        self.cw('report', '--to', 'peer', 'other; evidence', live=True, env=env)
        self.assertEqual(records.unresolved_reports(sender.read_text()), {('peer', payload)})
        self.cw('report', '--to', 'peer', payload, live=True, env=env)
        self.assertEqual(records.unresolved_reports(sender.read_text()), set())
        self.cw('set', peer, 'terminal=peer (t1)')
        self.configure(fail=['send'])
        self.cw('report', '--to', 'peer', payload, live=True, env=env, code=1)
        self.configure()
        self.cw('report', '--to', 'peer', payload, live=True, env=env)
        self.assertEqual(records.unresolved_reports(sender.read_text()), set())
        self.assertEqual(sender.read_text().count('REPORT to peer (t7) (undelivered)'), 1)

    def test_report_detail_delimiters_preserve_arbitrary_payloads(self):
        self.install(live=True)
        sender, peer = self.record('sender'), self.record('peer')
        self.cw('set', peer, 'terminal=peer (t1)')

        payload = 'result [same terminal as target; sent once]; evidence [detail: "literal"]'
        args = cli.parser().parse_args(['report', '--to', 'peer', payload])
        for delivered, detail in ((False, 'error [nested [details]] "quote" [unbalanced'), (True, '')):
            with mock.patch.dict(os.environ, {**self.env, 'COWORK_TASK': str(sender), 'HC_TERMINAL_ID': 't2'}, clear=True), \
                 mock.patch.object(report, 'retry_report', return_value=(delivered, detail)), \
                 mock.patch.object(herdr, 'hc', side_effect=lambda *a, **kw: '' if a[0] == 'read' else {'state': 'live'}), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(report.report(self.root, args), 0 if delivered else 1)
            self.assertEqual(records.unresolved_reports(sender.read_text()), set() if delivered else {('peer', payload), ('coordinator', payload)})

    def test_force_holder_preconditions_preserve_lock_and_receipts(self):
        self.install(live=True)
        a = self.record('holder')
        self.lock('take', task=a)
        path = self.root / 'cowork/locks/gpu'
        before = path.read_bytes()
        for flags in (('--force',), ('--holder', ''), ('--force', '--holder', ''), ('--holder', self.identity(a)), ('--force', '--holder', '-'),
                      ('--force', '--holder', 'holder'), ('--force', '--holder', '20000101/other')):
            with self.subTest(flags=flags):
                self.lock('release', 'gpu', *flags, code=1)
                self.assertEqual(path.read_bytes(), before)
        self.lock('release', 'gpu', '--force', '--holder', self.identity(a), live=True)
        before = path.read_bytes()
        self.lock('release', 'gpu', '--force', '--holder', self.identity(a), code=1)
        self.assertEqual(path.read_bytes(), before)

    def test_holder_is_read_and_compared_under_guard(self):
        self.install()
        a, b = self.record('owner'), self.record('successor')
        self.lock('take', task=a)

        path = self.root / 'cowork/locks/gpu'
        args = cli.parser().parse_args(['lock', 'release', 'gpu', '--force', '--holder', self.identity(a)])
        original_flock = fcntl.flock
        changed = f'{self.identity(b)}\tnew\t-\t-\n'
        def flock(fd, operation):
            original_flock(fd, operation)
            path.write_text(changed)
        with mock.patch.dict(os.environ, self.env, clear=True), mock.patch.object(fcntl, 'flock', side_effect=flock):
            with self.assertRaisesRegex(core.CWError, 'actual holder'):
                locks.resource_lock(self.root, args)
        self.assertEqual(path.read_text(), changed)

    def test_lock_post_mutation_failures_exit_three(self):
        self.install(live=True)
        a = self.record('holder')

        path = self.root / 'cowork/locks/gpu'
        for action, fault in (('expect', 'notice'), ('release', 'notice'), ('release', 'receipt'), ('take', 'stdout')):
            with self.subTest(action=action, fault=fault):
                self.lock('take', task=a)
                args = cli.parser().parse_args(['lock', action, 'gpu'] + (['soon'] if action == 'expect' else []))
                write = core.write
                def failing_write(root, target, text, **kwargs):
                    if target == a:
                        raise OSError('receipt denied')
                    return write(root, target, text, **kwargs)
                with mock.patch.dict(os.environ, {**self.env, 'COWORK_TASK': str(a)}, clear=True), \
                     mock.patch.object(report, 'retry_report', return_value=(fault != 'notice', 'notice failed')), \
                     mock.patch.object(core, 'write', side_effect=failing_write if fault == 'receipt' else write), \
                     contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
                    if fault == 'stdout':
                        with mock.patch('builtins.print', side_effect=[OSError('stdout denied'), None]):
                            self.assertEqual(locks.resource_lock(self.root, args), 3)
                    else:
                        self.assertEqual(locks.resource_lock(self.root, args), 3)
                fields = path.read_text().strip().split('\t')
                self.assertEqual(fields[0], '-' if action == 'release' else self.identity(a))
                if action == 'expect':
                    self.assertEqual(fields[2], 'soon')

    def test_decisions_cap_counts_nonempty_lines_excludes_archive(self):
        self.install()
        self.cw('project', 'new', 'plan')
        p = self.root / 'cowork/projects/plan/README.md'
        text = p.read_text()
        p.write_text(text + '\n'.join(f'- decision {n}\n' for n in range(20)))
        archive = p.parent
        (archive / 'history.md').write_text('## Decisions\n' + 'old\n' * 30)
        self.cw('lint')
        p.write_text(p.read_text() + '- decision 21\n')
        self.assertIn('Decisions has 21 lines (guideline 20)', self.cw('lint').stdout)

    def test_index_folds_steps_and_resolves_same_day_parents(self):
        self.install()
        parent = self.record('parent', 'task')
        older = self.copy_to_day(parent, '20000101')
        self.record('standalone')

        for n in range(65):
            p = parent.parent / f'{test_cw.DAY}-step-{n}.md'
            p.write_text(records.new_text(f'step-{n}', 'step', 'parent', 'worker-heavy'))
        old_step = older.parent / '20000101-old-step.md'
        old_step.write_text(records.new_text('old-step', 'step', 'parent', 'advisor'))
        self.cw('index')
        text = (self.root / 'cowork/README.md').read_text()
        self.assertIn('65 steps', text)
        self.assertIn(' | 1 step | started 2000-01-01 (', text)
        self.assertIn('[coordinator]', text)
        self.assertNotIn('step-0.md', text)
        self.assertNotIn('standalone.md', text)
        self.assertLessEqual(len(text.splitlines()), 60)

    def test_start_trust_exact_assigned_worktree_all_adapters(self):
        self.install()
        folder = self.root / '.worktrees/assigned'
        folder.mkdir(parents=True)
        for agent in ('codex', 'agy', 'claude'):
            p = self.record(agent, 'step', 'worker-light', '--agent', f'{agent}:model:high')
            self.cw('set', p, 'worktree=.worktrees/assigned')
            for displayed, allowed in ((folder, True), (self.root, True),
                                       (self.root / '.worktrees/sibling', False), (folder / 'nested', False)):
                with self.subTest(agent=agent, displayed=displayed, allowed=allowed):
                    if agent == 'claude':
                        screen = f'Do you trust this folder?\n{displayed}\n❯ No, exit\n  Yes, I trust this folder'
                        screens = self.claude_screens(screen)
                    else:
                        screen = (test_cw.SCREENS / f'{agent}-trust.txt').read_text()
                        screen = screen.replace('/workspace/demo2' if agent == 'codex' else '/workspace/demo3', str(displayed))
                        screens = [screen]
                    self.configure(screens=screens, waits=[{'status': 'blocked'}, {'status': 'idle'}] if allowed else [{'status': 'blocked'}],
                                   get={'t42': {'argv': [agent], 'status': {'app': agent, 'state': 'blocked'}, 'foreground': {'cwd': str(displayed)}}})
                    self.clear_calls()
                    self.log.with_suffix('.wait').write_text('0')
                    self.cw('start', p, live=True, code=0 if allowed else 2)
                    keys = [call for call in self.calls() if call[0] == 'keys']
                    if allowed:
                        expected = [['keys', 't42', 'down', '--json'], ['keys', 't42', 'enter', '--json']] if agent == 'claude' else [['keys', 't42', 'enter', '--json']]
                        self.assertEqual(keys[:len(expected)], expected)
                    else:
                        self.assertEqual(keys, [])
                    if allowed:
                        self.clear_calls()
                        self.cw('approve', 't42', live=True, code=0 if displayed == self.root else 2)
                        if displayed == folder:
                            self.assertNotIn('keys', [c[0] for c in self.calls()])

    def test_claude_current_folder_cannot_drift_to_sibling(self):
        self.install()

        assigned = self.root / '.worktrees/assigned'
        assigned.mkdir(parents=True)
        screen = f'Do you trust this folder?\n{assigned}\n❯ Yes, I trust this folder\n  No, exit'
        def hc(*args, **kwargs):
            if args[0] == 'read':
                return screen
            return {'state': 'live', 'status': {'state': 'blocked'}, 'foreground': {'cwd': str(self.root / 'sibling')}}
        with mock.patch.object(herdr, 'hc', side_effect=hc) as call, mock.patch.object(time, 'sleep'), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(core.Blocked):
                approve.approve(self.root, 't42', 'claude', screen=screen, allowed_folder=assigned)
        self.assertNotIn('keys', [c.args[0] for c in call.call_args_list])

    def test_upgrade_without_marker_preserves_existing_or_absent_ignore(self):
        for name, content in (('existing', b'custom\r\n'), ('absent', None)):
            with self.subTest(name=name):
                root = self.root / name
                root.mkdir()
                ignore = root / '.gitignore'
                if content is not None:
                    ignore.write_bytes(content)
                for flags in ((), ('--apply',)):
                    result = self.cw('--root', root, 'init', '--upgrade', *flags)
                    self.assertIn('.gitignore unchanged; missing defaults:', result.stdout)
                    self.assertEqual(ignore.read_bytes() if ignore.exists() else None, content)
                self.assertTrue((root / 'cowork/cw').is_file())

    def test_lock_commit_point_precedes_temporary_directory_cleanup(self):
        self.install()
        owner = self.record('holder')
        self.lock('take', task=owner)
        path = self.root / 'cowork/locks/gpu'

        original_exit = tempfile.TemporaryDirectory.__exit__
        def fail_after_cleanup(directory, *args):
            original_exit(directory, *args)
            raise OSError('cleanup failed after atomic replacement')
        argv = ['cw', '--root', str(self.root), 'lock', 'release', 'gpu']
        with mock.patch.dict(os.environ, {**self.env, 'COWORK_TASK': str(owner)}, clear=True), \
             mock.patch.object(sys, 'argv', argv), \
             mock.patch.object(tempfile.TemporaryDirectory, '__exit__', fail_after_cleanup), \
             contextlib.redirect_stderr(io.StringIO()) as error:
            self.assertEqual(cli.main(), 3)
        self.assertTrue(path.read_text().startswith('-\t'))
        self.assertIn('cleanup failed after atomic replacement', error.getvalue())

    def test_lock_pre_replacement_failure_is_still_one_and_unchanged(self):
        self.install()
        owner = self.record('holder')
        self.lock('take', task=owner)
        path = self.root / 'cowork/locks/gpu'
        before = path.read_bytes()

        argv = ['cw', '--root', str(self.root), 'lock', 'release', 'gpu']
        with mock.patch.dict(os.environ, {**self.env, 'COWORK_TASK': str(owner)}, clear=True), \
             mock.patch.object(sys, 'argv', argv), \
             mock.patch.object(Path, 'replace', side_effect=OSError('replacement denied')), \
             contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(), 1)
        self.assertEqual(path.read_bytes(), before)

    def test_lock_failed_stdout_and_stderr_preserve_exit_three(self):
        self.install()
        owner = self.record('holder')
        self.lock('take', task=owner)

        argv = ['cw', '--root', str(self.root), 'lock', 'release', 'gpu']
        with mock.patch.dict(os.environ, {**self.env, 'COWORK_TASK': str(owner)}, clear=True), \
             mock.patch.object(sys, 'argv', argv), \
             mock.patch('builtins.print', side_effect=OSError('output unavailable')) as printing:
            self.assertEqual(cli.main(), 3)
        self.assertEqual(printing.call_count, 2)
        self.assertTrue((self.root / 'cowork/locks/gpu').read_text().startswith('-\t'))

    def test_report_retry_timeout_success_visible_and_three_failures(self):
        self.install(live=True)
        sender, peer = self.record('sender'), self.record('peer')
        self.cw('set', peer, 'terminal=peer (t7)')

        original = sender.read_text()
        payload = 'retry result; output/result.md'
        message = '[sender] ' + payload
        for direct in (False, True):
            for scenario in ('timeout-success', 'visible', 'three-failures'):
                with self.subTest(direct=direct, scenario=scenario):
                    # Start with an earlier failure to verify append-only resolution.
                    sender.write_text(records.state_append(original, 'REPORT (undelivered): ' + payload))
                    elapsed, calls, sends = [0.0], [], {}
                    def transport(argv, **kwargs):
                        action, destination = argv[1:3]
                        calls.append((action, destination, kwargs['timeout']))
                        if action == 'get':
                            turn = 8 if scenario == 'visible' and sends else 7
                            return subprocess.CompletedProcess(argv, 0, json.dumps({'state': 'live', 'turn': turn, 'status': {'state': 'done'}}), '')
                        if action == 'read':
                            screen = '\x1b[32m' + message.replace('; ', ';\n') + '\x1b[0m' if scenario == 'visible' else 'unfinished draft'
                            return subprocess.CompletedProcess(argv, 0, screen, '')
                        self.assertEqual(action, 'send')
                        sends[destination] = sends.get(destination, 0) + 1
                        self.assertAlmostEqual(kwargs['timeout'], 210)
                        if scenario == 'three-failures':
                            return subprocess.CompletedProcess(argv, 1, '', 'transport failed')
                        if sends[destination] == 1:
                            elapsed[0] += kwargs['timeout']
                            raise subprocess.TimeoutExpired(argv, kwargs['timeout'])
                        return subprocess.CompletedProcess(argv, 0, '{}', '')
                    args = cli.parser().parse_args(['report', *(['--to', 'peer'] if direct else []), payload])
                    with mock.patch.dict(os.environ, {**self.env, 'HC_TERMINAL_ID': 't2', 'COWORK_TASK': str(sender)}, clear=True), \
                         mock.patch.object(time, 'monotonic', side_effect=lambda: elapsed[0]), \
                         mock.patch.object(subprocess, 'run', side_effect=transport), \
                         contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as error:
                        self.assertEqual(report.report(self.root, args), 1 if scenario == 'three-failures' else 0)
                    destinations = (('t7', 't1') if scenario == 'three-failures' else ('t7',)) if direct else ('t1',)
                    attempts = {'timeout-success': 2, 'visible': 1, 'three-failures': 3}[scenario]
                    self.assertEqual(sends, {dest: attempts for dest in destinations})
                    for dest in destinations:
                        actions = [action for action, address, _ in calls if address == dest and action != 'get']
                        self.assertEqual(actions, {'timeout-success': ['send', 'read', 'read', 'send'],
                                                  'visible': ['send', 'read'],
                                                  'three-failures': ['send', 'read', 'send', 'read', 'send']}[scenario])
                    state = records.section(sender.read_text(), 'State')
                    self.assertIn('- REPORT (undelivered): ' + payload, state)
                    if scenario == 'three-failures':
                        # Prior receipt plus one final failure per destination.
                        self.assertEqual(state.count('(undelivered)'), 3 if direct else 2)
                        self.assertNotIn('(delivered)', state)
                        self.assertIn('attempt 3/3', error.getvalue())
                    else:
                        self.assertEqual(state.count('(undelivered)'), 1)
                        self.assertIn('(delivered)', records.section(sender.read_text(), 'Receipts'))
                        # A silent peer delivery cannot resolve an older coordinator failure.
                        self.assertEqual(records.unresolved_reports(sender.read_text()),
                                         {('coordinator', payload)} if direct else set())
                    self.assertIn('waiting for target (draft or busy), attempt 1/3', error.getvalue())

    def test_f1_indented_screen_wraps_inside_words_and_chinese(self):
        for body, column in [('x' * 98, 80), ('这条消息在汉字之间换行', 14)]:
            payload = body + '; result.md'
            wire = '[sender] ' + payload + ' (+1 FYI: review)'
            screen = wire[:column] + '\n    ' + wire[column:]
            with self.subTest(body=body), mock.patch.dict(os.environ, {'HC_TERMINAL_ID': 't2'}), \
                    mock.patch.object(herdr, 'hc', side_effect=[
                        {'state': 'live', 'status': {'state': 'idle'}, 'turn': 7},
                        core.HCTimeout('lost reply'), screen, {'state': 'live', 'turn': 8}]) as hc:
                ok, _ = report.retry_report('t1', wire, time.monotonic() + 600)
                self.assertTrue(ok)
                self.assertEqual([call.args[0] for call in hc.call_args_list], ['get', 'send', 'read', 'get'])
                self.assertFalse(report.delivery(7, {'state': 'live', 'turn': 8}, screen.split(' (')[0], wire))
                self.assertFalse(report.delivery(7, {'state': 'live', 'turn': 7}, screen, wire))

    def test_direct_report_shares_ten_minute_budget_across_destinations(self):
        self.install(live=True)
        sender, peer = self.record('sender'), self.record('peer')
        self.cw('set', peer, 'terminal=peer (t7)')

        elapsed, calls = [0.0], []
        def transport(argv, **kwargs):
            action, dest = argv[1:3]
            calls.append((action, dest, kwargs['timeout']))
            if action == 'get':
                # A turn change after two full waits makes a third peer send unsafe.
                turn = 8 if dest == 't7' and elapsed[0] >= 420 else 7
                return subprocess.CompletedProcess(argv, 0, json.dumps({'state': 'live', 'turn': turn, 'status': {'state': 'done'}}), '')
            if action == 'read':
                return subprocess.CompletedProcess(argv, 0, 'unfinished draft', '')
            elapsed[0] += kwargs['timeout']
            raise subprocess.TimeoutExpired(argv, kwargs['timeout'])
        args = cli.parser().parse_args(['report', '--to', 'peer', 'bounded; result.md'])
        with mock.patch.dict(os.environ, {**self.env, 'HC_TERMINAL_ID': 't2', 'COWORK_TASK': str(sender)}, clear=True), \
             mock.patch.object(time, 'monotonic', side_effect=lambda: elapsed[0]), \
             mock.patch.object(time, 'sleep', side_effect=lambda n: elapsed.__setitem__(0, elapsed[0]+n)), \
             mock.patch.object(subprocess, 'run', side_effect=transport), \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(report.report(self.root, args), 1)
        self.assertEqual(elapsed[0], 600)
        self.assertEqual([(dest, timeout) for action, dest, timeout in calls if action == 'send'],
                         [('t7', 210), ('t7', 210), ('t1', 177)])
        self.assertEqual(sender.read_text().count('(undelivered)'), 2)

    def test_non_report_notifications_keep_single_send(self):
        self.install()

        with mock.patch.dict(os.environ, {**self.env, 'HC_TERMINAL_ID': 't2'}, clear=True), \
             mock.patch.object(herdr, 'hc', side_effect=[
                 {'state': 'live', 'status': {'state': 'idle'}}, core.HCTimeout('timeout'), '', {'state': 'live'}]) as hc:
            self.assertFalse(report.retry_report('t1', 'lock notice')[0])
        self.assertEqual([c.args for c in hc.call_args_list],
                         [('get', 't1', '--json'), ('send', '--if', 'idle', 't1', 'lock notice', '--json'),
                          ('read', 't1', '--lines', '100'), ('get', 't1', '--json')])

    def denied_report(self, sender, *args, fail_at, ambiguous=False):
        calls = []
        def transport(argv, **kwargs):
            pair = tuple(argv[1:3])
            calls.append(pair)
            if pair == fail_at:
                raise PermissionError(errno.EPERM, 'Operation not permitted', 'hc')
            if ambiguous and pair[0] == 'send':
                raise subprocess.TimeoutExpired(argv, kwargs['timeout'])
            return subprocess.CompletedProcess(argv, 0, '{"state":"live"}', '')
        command = ['cw', '--root', str(self.root), 'report', *args, 'tested; evidence']
        with mock.patch.dict(os.environ, HC_TERMINAL_ID='t2', COWORK_TASK=str(sender)), \
                mock.patch.object(sys, 'argv', command), mock.patch.object(subprocess, 'run', side_effect=transport), \
                contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(cli.main(), 1)
        return calls, out.getvalue(), err.getvalue()

    def test_first_local_spawn_denial_never_retries_or_records_failure_or_skip(self):
        self.install(live=True)
        sender, peer = self.record('sender'), self.record('peer')
        self.cw('set', peer, 'terminal=peer (t7)')
        self.cw('report', '--fyi', 'progress; evidence', env={'COWORK_TASK': str(sender)})
        before = sender.read_bytes()
        for flags, expected in (([], [('get', 't1')]),
                                ([], [('get', 't1'), ('get', 't1'), ('send', 't1')]), (['--to', 'peer'], [('get', 't7')]),
                                (['--to', 'peer'], [('get', 't7'), ('get', 't7'), ('send', 't7')]),
                                (['--to', 'missing'], [('get', 't1')])):
            with self.subTest(flags=flags, expected=expected):
                calls, out, err = self.denied_report(sender, *flags, fail_at=expected[-1])
                self.assertEqual(calls, expected)
                self.assertEqual(out, '')
                self.assertIn('Cannot run hc: [Errno 1]', err)
                self.assertIn('rerun cowork/cw report unsandboxed', err)
                self.assertEqual(sender.read_bytes(), before)
                self.assertEqual(records.pending_fyi(sender.read_text()), [(1, 'progress; evidence')])

    def test_local_denial_on_copy_preserves_peer_without_fanout_retry(self):
        self.install(live=True)
        sender, peer = self.record('sender'), self.record('peer')
        self.cw('set', peer, 'terminal=peer (t7)')
        calls, out, err = self.denied_report(sender, '--to', 'peer', '--urgent', fail_at=('send', 't1'))
        self.assertEqual(calls, [('get', 't7'), ('send', 't7'), ('get', 't1'), ('send', 't1')])
        self.assertIn('REPORT to peer (t7) (delivered)', sender.read_text())
        self.assertIn('REPORT to coordinator (t1) (undelivered)', sender.read_text())
        self.assertEqual(records.unresolved_reports(sender.read_text()), {('coordinator', 'tested; evidence')})
        self.assertIn('relay only the coordinator copy unsandboxed', out)
        self.assertIn('Relay to coordinator: [sender] tested; evidence', out)
        self.assertNotIn('rerun cowork/cw report', out + err)

    def test_local_denial_after_ambiguous_send_retains_inspection_and_failure(self):
        self.install(live=True)
        sender = self.record('sender')
        calls, out, err = self.denied_report(sender, fail_at=('read', 't1'), ambiguous=True)
        self.assertEqual(calls, [('get', 't1'), ('get', 't1'), ('send', 't1'), ('read', 't1')])
        self.assertIn('inspect hc read t1', err)
        self.assertIn('timed out', err)
        self.assertNotIn('rerun cowork/cw report', out + err)
        self.assertIn('REPORT (undelivered): tested; evidence', sender.read_text())

    def test_remote_errno_and_other_local_denials_keep_retries_and_one_shot_contract(self):
        self.install(live=True)
        sender = self.record('sender')
        args = cli.parser().parse_args(['report', 'tested; evidence'])
        for failure in (PermissionError(errno.EACCES, 'Permission denied'),
                        subprocess.CompletedProcess([], 1, '', 'Cannot run hc: [Errno 1] remote error')):
            with self.subTest(failure=failure):
                def transport(argv, **kwargs):
                    if argv[1] == 'read':
                        return subprocess.CompletedProcess(argv, 0, '', '')
                    if isinstance(failure, Exception):
                        raise failure
                    return failure
                with mock.patch.dict(os.environ, HC_TERMINAL_ID='t2', COWORK_TASK=str(sender)), \
                        mock.patch.object(subprocess, 'run', side_effect=transport) as run, \
                        contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
                    self.assertEqual(report.report(self.root, args), 1)
                self.assertEqual([c.args[0][1] for c in run.call_args_list], ['get'] * 3)
                self.assertNotIn('rerun cowork/cw report', err.getvalue())
        self.assertEqual(sender.read_text().count('REPORT (undelivered)'), 2)
        with mock.patch.dict(os.environ, HC_TERMINAL_ID='t2'), mock.patch.object(
                subprocess, 'run', side_effect=PermissionError(errno.EPERM, 'Operation not permitted')) as run:
            self.assertFalse(report.retry_report('t1', 'committed lock notice')[0])
            self.assertEqual(run.call_count, 1)
