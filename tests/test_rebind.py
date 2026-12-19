"""Resumed terminals, cross-file commit points and ownership races."""
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

import test_cw
from cwlib import cli, coords, core, handover, herdr, monitor, records


class RebindTests(unittest.TestCase):
    for name in ('cw', 'configure', 'calls', 'clear_calls', 'install'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def setUp(self):
        test_cw.CWTests.setUp(self)
        self.install(live=True)
        self.source = self.root / f'cowork/projects/_misc/{test_cw.DAY}/coordinator.md'
        self.addr = self.root / 'cowork/coordinator.addr'
        self.fresh = {'HC_TERMINAL_ID': 't2'}
        self.configure(get={'t1': {'state': 'finished'}, 't8': {'state': 'finished'}})

    def record(self, name, seat='research', kind='step', tid='t8', status='running'):
        path = self.source.with_name(name + '.md')
        body = records.new_text(name, kind, '-', seat)
        path.write_text(records.edit_header(body, dict(terminal=tid, status=status)))
        return path

    def test_implicit_coordinator_keeps_prefix_status_receipts_and_monitor_override(self):
        self.addr.write_text('* t1 old\nalpha t9 other\nbeta t1 old\n')
        text = records.edit_header(self.source.read_text(), dict(terminal='old name (t1)', status='blocked'))
        self.source.write_text(records.receipt_append(text, 'REPORT (fyi): earlier; path', 'fyi'))
        # Schedules from before the worker-only guard must still warn on rebind.
        schedule = monitor.monitor_path(self.root, self.source)
        schedule.parent.mkdir(exist_ok=True)
        schedule.write_text(json.dumps(dict(taskfile=str(self.source.relative_to(self.root)), every=60,
                                            target='t1', next_due=60, generation='legacy', until=None)))
        before = monitor.entries(self.root)
        result = self.cw('rebind', env=self.fresh, script=self.root / 'cowork/cw')
        self.assertEqual(len(result.stdout.splitlines()), 1)
        self.assertIn('still targets t1', result.stderr)
        self.assertEqual(monitor.entries(self.root), before)
        self.assertEqual(self.addr.read_text(), '* t2 old name\nalpha t9 other\nbeta t2 old name\n')
        _, text, values = records.load_task(self.root, self.source)
        self.assertEqual((values['terminal'], values['status']), ('old name (t2)', 'blocked'))
        self.assertRegex(records.section(text, 'State'), r'T\d\d:\d\d:\d\d\+00:00: TERMINAL rebind t1 -> t2')
        self.assertEqual(records.pending_fyi(text), [(1, 'earlier; path')])
        self.assertEqual(self.calls(), [['get', 't2', '--json'], ['get', 't1', '--json']])

    def test_explicit_partial_rows_ambiguous_default_and_missing_source(self):
        other = self.record('other', 'coordinator-alt', 'seat')
        self.addr.write_text('* t1 original\nalpha t8 other\n')
        error = self.cw('rebind', code=1, env=self.fresh).stderr
        for expected in ('cowork/cw rebind <taskfile>', 'coordinator.md', 'other.md'):
            self.assertIn(expected, error)
        self.assertNotIn('--from', error)
        self.configure(errors={'get': [None, {'kind': 'not_found'}]}, get={'t2': {'name': ''}})
        self.cw('rebind', other, env=self.fresh)
        self.assertEqual(self.addr.read_text(), f'* t1 original\nalpha t2 {test_cw.DAY}-other\n')

    def test_chat_rebind_and_report_are_scoped_to_a_unique_open_step(self):
        # Only the old chat terminal exited. The coordinator receiving the report is live.
        self.configure(get={'t8': {'state': 'finished'}})
        for seat in core.CHAT_SEATS:
            with self.subTest(seat=seat):
                env = {'HC_TERMINAL_ID': 't' + seat, 'COWORK_SEAT': seat}
                path = self.record(seat, seat, tid='t8')
                table = self.addr.read_bytes()
                self.cw('rebind', path, env=env)
                self.assertEqual(self.addr.read_bytes(), table)
                self.assertIn(f'terminal: caller (t{seat})', path.read_text())
                self.cw('report', 'resumed; path', env=env)
                self.assertIn('REPORT (delivered): resumed; path', path.read_text())
                self.assertEqual(self.calls()[-1][:4], ['send', '--if', 'idle', 't1'])
                with mock.patch.dict(os.environ, env):
                    with self.assertRaises(core.CWError):
                        coords.own_task(self.root)
                    self.assertEqual(coords.own_task(self.root, allow_chat=True), path)

    def test_rebound_chat_cannot_ack_or_close_with_unassigned_table(self):
        self.addr.write_text('* - -\n')
        worker = self.record('worker', 'worker-heavy', tid='t7')
        worker.write_text(records.receipt_append(worker.read_text(), 'REPORT (delivered): done; path', 'delivered'))
        before = worker.read_bytes()
        for seat in core.CHAT_SEATS:
            env = {'HC_TERMINAL_ID': 't' + seat}
            chat = self.record(seat, seat)
            self.cw('rebind', chat, env=env)
            self.assertEqual(self.addr.read_text(), '* - -\n')
            self.assertEqual(records.task_terminal(records.load_task(self.root, chat)[2]), env['HC_TERMINAL_ID'])
            for command in (('ack', worker), ('set', worker, 'status=closed', '--ack')):
                with self.subTest(seat=seat, command=command):
                    worker.write_bytes(before)
                    self.clear_calls()
                    result = self.cw(*command, env=env, code=1)
                    self.assertIn('Only a coordinator seat may acknowledge reports.', result.stderr)
                    self.assertEqual(self.calls(), [])
                    self.assertEqual(worker.read_bytes(), before)

        worker.write_bytes(before)
        self.clear_calls()
        self.assertIn('REPORT (read): done; path', self.cw('ack', worker).stdout)
        worker.write_text(records.receipt_append(worker.read_text(), 'REPORT (delivered): next; path', 'delivered'))
        self.cw('set', worker, 'status=closed', '--ack', '--keep-terminal')
        _, text, values = records.load_task(self.root, worker)
        self.assertEqual(values['status'], 'closed')
        self.assertFalse(records.unresolved_reports(text, unread=True))
        self.assertEqual(self.calls(), [])

    def test_chat_fallback_respects_env_and_rows_and_refuses_zero_or_many(self):
        self.record('worker', seat='worker-heavy', tid='t2')
        self.record('task', kind='task', tid='t2')
        self.record('superseded', status='closed', tid='t2')
        with mock.patch.dict(os.environ, self.fresh):
            with self.assertRaises(core.CWError):
                coords.own_task(self.root, allow_chat=True)
            one = self.record('one', tid='t2')
            self.assertEqual(coords.own_task(self.root, allow_chat=True), one)
            self.record('two', 'discussion', tid='t2')
            with self.assertRaises(core.CWError):
                coords.own_task(self.root, allow_chat=True)
            with mock.patch.dict(os.environ, {'COWORK_TASK': str(one)}):
                self.assertEqual(coords.own_task(self.root, allow_chat=True), one)
        self.record('shadow', tid='t1')
        for caller in ('', 't1'):
            with mock.patch.dict(os.environ, {'HC_TERMINAL_ID': caller}):
                self.assertEqual(coords.own_task(self.root, allow_chat=True), self.source)

    def test_invalid_source_or_environment_cannot_rebind(self):
        copy = self.root / 'copy.md'
        copy.write_bytes(self.source.read_bytes())
        for path in (copy, self.record('task', 'coordinator', 'task', 't1'),
                     self.record('worker', 'worker-light'), self.record('closed', status='closed'),
                     self.record('superseded', 'coordinator', 'seat', 't9'), self.record('chat', tid='t1'),
                     self.record('invalid', tid='t8 ?'), self.record('missing', tid='-'),
                     self.record('ambiguous', tid='old (t3) (t8)'), self.record('self', tid='t2')):
            with self.subTest(path=path):
                before = path.read_bytes()
                self.cw('rebind', path, env=self.fresh, code=1)
                self.assertEqual(path.read_bytes(), before)
        for env in ({}, {'HC_TERMINAL_ID': 't2!'}, {'HC_TERMINAL_ID': 't1'},
                    dict(self.fresh, COWORK_TASK=str(self.source)), dict(self.fresh, COWORK_SEAT='research')):
            self.cw('rebind', env=env, code=1)
        self.assertFalse(self.calls())
        self.assertIn('assigned to', self.cw('rebind', env=self.fresh, code=1).stderr)
        self.assertEqual(self.addr.read_text(), '* t1 caller\n')

    def test_refuse_live_even_idle_unknown_and_failed_probes(self):
        before = self.source.read_bytes()
        for config in ({}, {'get': {'t2': {'address': 't3'}}}, {'get': {'t2': {'state': 'finished'}}},
                       {'get': {'t1': {'state': 'unknown'}}},
                       {'get': {'t1': {'state': 'finished', 'address': 't3'}}},
                       {'errors': {'get': [None, {'kind': 'unavailable'}]}}):
            with self.subTest(config=config):
                self.clear_calls()
                self.configure(**config)
                result = self.cw('rebind', env=self.fresh, code=1)
                if not config:
                    self.assertIn('cowork/cw handover adopt', result.stderr)
                self.assertEqual(self.source.read_bytes(), before)
        args = cli.parser().parse_args(['rebind'])
        with mock.patch.dict(os.environ, self.fresh), mock.patch.object(
                herdr, 'hc', side_effect=[{'state': 'live'}, core.HCTimeout('timeout')]):
            with self.assertRaises(core.HCTimeout):
                handover.rebind(self.root, args)
        self.assertEqual(self.source.read_bytes(), before)
        self.assertEqual(self.addr.read_text(), '* t1 caller\n')

    def test_each_replace_failure_and_post_commit_cleanup(self):
        original = core.write
        source = self.source.read_bytes().replace(b'\n', b'\r\n')
        chat = self.record('chat')
        chat_text = chat.read_bytes()
        for path, stage in ((self.source, 'record'), (self.source, 'address'), (chat, 'record')):
            for after in (False, True):
                with self.subTest(path=path, stage=stage, after=after):
                    self.source.write_bytes(source)
                    chat.write_bytes(chat_text)
                    self.addr.write_text('* t1 caller\n')
                    writes = []
                    def fail(root, destination, text, **kwargs):
                        step = 'address' if destination == 'cowork/coordinator.addr' else 'record'
                        inject = step == stage and step not in writes
                        writes.append(step)
                        if not inject or after:
                            original(root, destination, text, **kwargs)
                        if inject:
                            raise OSError('injected failure')
                    args = cli.parser().parse_args(['rebind', str(path)])
                    committed = after and (stage == 'address' or path == chat)
                    with mock.patch.dict(os.environ, self.fresh), mock.patch.object(core, 'write', side_effect=fail):
                        with self.assertRaisesRegex(core.CWError if committed else OSError, 'injected failure'):
                            handover.rebind(self.root, args)
                    self.assertEqual(self.addr.read_text(), '* t2 caller\n' if committed and path == self.source
                                     else '* t1 caller\n')
                    if committed:
                        self.assertEqual(records.task_terminal(records.load_task(self.root, path)[2]), 't2')
                    else:
                        self.assertEqual(path.read_bytes(), source if path == self.source else chat_text)
                    rollback = path == self.source and ((stage == 'record') == after)
                    self.assertEqual(writes.count('record'), 2 if rollback else 1)

    def test_implicit_selection_rechecked_and_only_remaining_rows_transferred(self):
        args = cli.parser().parse_args(['rebind'])
        self.addr.write_text('* t1 caller\nalpha t1 caller\n')
        self.record('other', 'coordinator-alt', 'seat')
        def change_rows(action, tid, *args, **kwargs):
            if tid == 't1':
                self.addr.write_text('* t1 caller\nalpha t8 other\n')
            return {'address': tid, 'state': 'live' if tid == 't2' else 'finished'}
        with mock.patch.dict(os.environ, self.fresh), mock.patch.object(herdr, 'hc', side_effect=change_rows):
            with self.assertRaisesRegex(core.CWError, 'Ambiguous'):
                handover.rebind(self.root, args)
            self.addr.write_text('* t1 caller\nalpha t1 caller\n')
            args.taskfile = str(self.source)
            with mock.patch.object(herdr, 'rename_herdr_tab'), mock.patch('builtins.print'):
                handover.rebind(self.root, args)
        self.assertEqual(self.addr.read_text(), '* t2 caller\nalpha t8 other\n')

    def race(self, *commands):
        processes = [subprocess.Popen([sys.executable, str(test_cw.CW), *args], cwd=self.root,
                                      env=dict(self.env, HC_TERMINAL_ID=tid, FAKE_LOG=str(self.work / f'{i}.log')),
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                     for i, (tid, *args) in enumerate(commands)]
        results = [proc.communicate(timeout=15) for proc in processes]
        self.assertEqual(sorted(proc.returncode for proc in processes), [0, 1], results)
        return processes[0].returncode == 0

    def test_competing_rebinds_transfer_once(self):
        first = self.race(('t2', 'rebind'), ('t3', 'rebind'))
        winner = 't2' if first else 't3'
        self.assertEqual(self.addr.read_text(), f'* {winner} caller\n')
        self.assertEqual(records.task_terminal(records.load_task(self.root, self.source)[2]), winner)
        self.assertEqual(self.source.read_text().count('TERMINAL rebind'), 1)

    def test_chat_and_adopt_cannot_claim_same_caller(self):
        chat = self.record('chat')
        rebound = self.race(('t2', 'rebind', str(chat)), ('t2', 'handover', 'adopt'))
        owners = [p for p in records.task_paths(self.root)
                  if records.task_terminal(records.load_task(self.root, p)[2]) == 't2']
        self.assertEqual(len(owners), 1)
        self.assertEqual(owners[0] == chat, rebound)
        self.assertEqual(coords.coordinator_rows(self.root)['*'][0], 't1' if rebound else 't2')
