"""Idle-safe report routing, watcher batches and receipt recovery."""
import asyncio
import contextlib
from contextlib import contextmanager
import datetime as dt
import io
import json
import os
import subprocess
import sys
import time
import unittest
from unittest import mock

import test_cw
from cwlib import cli, core, herdr, launch, monitor, records, report, status, watch


def live(state='idle', turn=1):
    return dict(state='live', status={'state': state} if state else None, turn=turn)


class InboxTests(unittest.TestCase):
    for name in ('cw', 'configure', 'calls', 'clear_calls', 'install', 'new'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def setUp(self):
        test_cw.CWTests.setUp(self)
        self.install(live=True)
        self.sender = self.new(kind='step')
        self.sender.write_text(records.edit_header(self.sender.read_text(), dict(terminal='work (t8)', status='running')))
        self.address = self.root / 'cowork/coordinator.addr'
        self.inbox = self.root / 'cowork/.inbox'
        self.lock = self.root / 'cowork/.watch.lock'
        self.worker = dict(COWORK_TASK=str(self.sender), HC_TERMINAL_ID='t8')
        self.events = watch.WatchEvents(self.root, True, self.transport)
        self.sent = []
        self.target = live()

    async def transport(self, *args):
        if args[0] == 'get':
            if isinstance(self.target, Exception):
                raise self.target
            return self.target
        self.assertEqual(args[0], 'send')
        self.assertNotIn('\n', args[-2])
        self.sent.append(args)
        return {}

    @contextmanager
    def lease(self, capable=True, legacy=False):
        with watch.watch_lease(self.lock, 'busy') as guard:
            json.dump(dict(idle_inbox=capable, monitor_timers=True, monitor_on_file=True,
                           compact_read_receipts=True, **({} if legacy else {'peer_alerts': True})), guard)
            guard.flush()
            yield

    def send(self, *args, **kwargs):
        return self.cw('report', *args, env=self.worker, **kwargs)

    def queue(self, text='done; out', state='working'):
        self.configure(get={'t1': live(state)})
        with self.lease():
            self.send(text)

    def flush(self):
        asyncio.run(self.events.flush_inbox())

    def test_audit_1_closed_or_rebound_peer_uses_coordinator(self):
        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t7)', 'status=closed', '--keep-terminal')
        self.cw('set', self.new('other', kind='step'), 'terminal=other (t7)')
        self.clear_calls()
        self.send('--to', 'peer', 'closed; out')
        with self.subTest(closed=True):
            self.assertEqual([c[-3] for c in self.calls() if c[0] == 'send'], ['t1'])
        self.cw('set', peer, 'status=running')
        sends = []
        def hc(*args, **kwargs):
            if args[0] == 'send':
                sends.append(args[-3])
            return live('working' if args[1] == 't7' and '(t7)' in peer.read_text() else 'idle')
        def rebind(delay):
            peer.write_text(records.edit_header(peer.read_text(), {'terminal': 'peer (t9)'}))
        with mock.patch.dict(os.environ, self.worker), mock.patch.object(herdr, 'hc', side_effect=hc), \
                mock.patch.object(time, 'sleep', rebind):
            self.assertEqual(report.report(self.root, cli.parser().parse_args(['report', '--to', 'peer', 'busy; out'])), 0)
        self.assertEqual(sends, ['t1'])

    def test_audit_2_queued_release_preserves_both_routes(self):
        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t1)', 'status=running')
        self.configure(get={'t1': live('working')})
        for dest in ('t1', 't5'):
            with self.subTest(dest=dest):
                self.sent.clear()
                self.cw('lock', 'take', dest, env=self.worker)
                self.cw('lock', 'next', dest, 'peer', live=True)
                with self.lease():
                    self.cw('lock', 'release', dest, env=self.worker)
                if dest == 't5':
                    self.address.write_text('* t5 next\n')
                    self.cw('set', peer, 'status=closed', '--keep-terminal')
                self.flush()
                for path in self.events.missing_since:
                    self.events.missing_since[path] -= 16
                self.flush()
                self.assertEqual([c[-3] for c in self.sent], [dest])
                self.assertFalse(records.queued_reports(self.sender.read_text()))

    def test_audit_3_peer_queue_never_hides_exit_error_or_next_idle(self):
        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t7)')
        self.configure(get={'t7': live('working')})
        before = records.plain_reports(self.sender.read_text())
        with self.lease():
            self.send('--to', 'peer', 'handoff; out')
        def context(reason, baseline=None):
            return self.events.notice_context(self.sender, 't8', 'work', reason, baseline)
        for reason in ('finished', 'error'):
            with self.subTest(reason=reason):
                self.assertIsNotNone(context(reason))
        self.assertIsNone(context('idle', before))
        later = records.plain_reports(self.sender.read_text())
        self.cw('set', peer, 'terminal=peer (t9)')
        self.flush()
        self.assertEqual([c[-3] for c in self.sent], ['t9'])
        self.assertIsNone(context('idle', before))
        self.assertIsNotNone(context('idle', later))
        self.queue('coordinator; out')
        self.assertIsNone(context('finished'))

    def test_audit_4_old_watcher_keeps_waking_copy(self):
        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t7)')
        for legacy, busy in ((True, False), (True, True), (False, False)):
            with self.subTest(legacy=legacy, busy=busy):
                self.configure(get={'t7': live('working' if busy else 'idle')})
                self.clear_calls()
                with self.lease(legacy=legacy):
                    self.send('--to', 'peer', f'done {legacy} {busy}; out')
                if busy:
                    async def reject(*args):
                        if args[0] == 'send' and args[-3] == 't7':
                            raise core.CWError('rejected')
                        return await self.transport(*args)
                    self.events.transport = reject
                    self.flush()
                    self.assertFalse(list(self.inbox.glob('*.json')) or self.sent)
                self.assertEqual([c[-3] for c in self.calls() if c[0] == 'send'],
                                 ([] if busy else ['t7']) + (['t1'] if legacy else []))

    def test_audit_6_blocked_launch_serializes_receipt_and_checks_binding(self):
        self.configure(get={'t1': live('working')})
        write = core.write
        def contend():
            raise BlockingIOError
        for action in ('enqueue', 'drain', 'rebind'):
            with self.subTest(action=action):
                self.sent.clear()
                pending = [action]
                def queue():
                    with self.lease():
                        self.send(f'{action}; out')
                if action == 'drain':
                    queue()
                def interleave(root, path, text, *args, **kwargs):
                    if pending and path == self.sender and 'status: blocked' in text and action != 'rebind':
                        # If replacement owns the write lock, the competing operation must wait.
                        try:
                            with core.directory_lock(root / 'cowork', on_wait=contend):
                                pass
                        except BlockingIOError:
                            pass
                        else:
                            pending.clear()
                            (queue if action == 'enqueue' else self.flush)()
                    return write(root, path, text, *args, **kwargs)
                def block(*args, **kwargs):
                    kwargs['on_delivered']('t42')
                    if action == 'rebind':
                        self.cw('set', self.sender, 'terminal=new (t9)')
                    raise core.Blocked('startup dialog')
                with mock.patch.object(core, 'write', side_effect=interleave), \
                        mock.patch.object(launch, 'execute_launch', side_effect=block), self.assertRaises(core.Blocked):
                    launch.launch_task([['hc', 'run']], self.root, self.sender, 'work', 'claude', time.monotonic() + 10)
                if action == 'rebind':
                    values = records.header(self.sender.read_text())[0]
                    self.assertEqual((values['terminal'], values['status']), ('new (t9)', 'running'))
                    continue
                if pending and action == 'enqueue':
                    queue()
                self.flush()
                self.assertEqual(len(self.sent), 1)
                self.assertFalse(records.queued_reports(self.sender.read_text()) or list(self.inbox.glob('*.json')))
                self.assertIn(f'REPORT (delivered): {action}; out', self.sender.read_text())

    def test_audit_8_denied_capture_vs_receipt(self):
        self.sender.write_text(records.edit_header(self.sender.read_text(), dict(agent='claude:small:low', session='claude:old')))
        for sid, count in (('new', 0), ('old', 1)):
            with self.subTest(sid=sid), mock.patch.dict(os.environ, self.worker | dict(CLAUDE_CODE_SESSION_ID=sid)), \
                    mock.patch.object(core, 'write', side_effect=PermissionError('denied')), \
                    mock.patch.object(sys, 'argv', ['cw', 'report', '--root', str(self.root), 'check; out']), \
                    contextlib.redirect_stderr(io.StringIO()) as error:
                self.clear_calls()
                self.assertEqual(cli.main(), 1)
                self.assertEqual(len([c for c in self.calls() if c[0] == 'send']), count)
                for part in (('t1', 'delivered', 'do not resend') if count else ('not sent',)):
                    self.assertIn(part, error.getvalue().lower())

        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t7)')
        self.clear_calls()
        write = core.write
        def deny_fyi(root, path, text):
            if 'REPORT (fyi)' in text:
                raise PermissionError('denied')
            return write(root, path, text)
        with mock.patch.dict(os.environ, self.worker), mock.patch.object(core, 'write', side_effect=deny_fyi), \
                self.assertRaisesRegex(core.CWError, r'peer \(t7\) delivered.*Do not resend'):
            report.report(self.root, cli.parser().parse_args(['report', '--to', 'peer', 'first; out']))
        self.assertEqual([c[-3] for c in self.calls() if c[0] == 'send'], ['t7'])

    def test_recheck_legacy_peer_exit_before_denied_receipt(self):
        self.cw('set', self.new('peer', kind='step'), 'terminal=peer (t7)', 'status=running')
        self.sender.write_text(records.edit_header(self.sender.read_text(), dict(session='claude:old')))
        env = dict(self.worker, CLAUDE_CODE_SESSION_ID='old')
        args = cli.parser().parse_args(['report', '--to', 'peer', 'failure; output'])
        for gone in (dict(state='finished'), core.HCError('gone', dict(kind='not_found'))):
            with self.subTest(gone=gone), self.lease(legacy=True), mock.patch.dict(os.environ, env), \
                    mock.patch.object(core, 'write', side_effect=PermissionError('denied')), \
                    mock.patch.object(herdr, 'hc', side_effect=[live('done'), gone, live(), {}]) as hc, \
                    self.assertRaises(core.CWError) as error:
                report.report(self.root, args)
            calls = [call.args for call in hc.call_args_list]
            self.assertEqual([c[1] for c in calls if c[0] == 'get'], ['t7', 't7', 't1'])
            self.assertEqual([c[-3] for c in calls if c[0] == 'send'], ['t1'])
            self.assertIn('Target peer skipped', calls[-1][-2])
            self.assertRegex(str(error.exception), r'coordinator \(t1\) delivered.*Do not resend.*Receipt write denied')

    def test_recheck_denied_busy_receipt_still_tries_coordinator(self):
        self.cw('set', self.new('peer', kind='step'), 'terminal=peer (t7)')
        args = cli.parser().parse_args(['report', '--to', 'peer', 'timeout; out'])
        for coordinator in ('working', 'idle'):
            now = [0]
            def transport(verb, address, *args, **kwargs):
                if verb == 'get':
                    return live('working' if address == 't7' else coordinator)
                return {}

            with self.subTest(coordinator=coordinator), mock.patch.dict(os.environ, self.worker), \
                    mock.patch.object(time, 'monotonic', lambda: now[0]), \
                    mock.patch.object(time, 'sleep', lambda delay: now.__setitem__(0, now[0] + delay)), \
                    mock.patch.object(core, 'write', side_effect=PermissionError('denied')), \
                    mock.patch.object(herdr, 'hc', side_effect=transport) as hc, self.assertRaises(core.CWError) as error:
                report.report(self.root, args)
            sends = [c.args[-3] for c in hc.call_args_list if c.args[0] == 'send']
            self.assertIn('Receipt write denied', str(error.exception))
            if coordinator == 'working':
                self.assertEqual(sends, [])
                self.assertEqual(now[0], 360)
                self.assertIn('Report not sent', str(error.exception))
                self.assertNotIn('Do not resend', str(error.exception))
            else:
                self.assertEqual(sends, ['t1'])
                self.assertRegex(str(error.exception), r'coordinator \(t1\) delivered.*Do not resend')

    def test_recheck_only_confirmed_queue_prevents_resend(self):
        self.cw('set', self.new('peer', kind='step'), 'terminal=peer (t7)')
        args = cli.parser().parse_args(['report', '--to', 'peer', 'queue; out'])
        write = core.write

        def deny_peer(root, path, text):
            if path == self.sender and 'REPORT to peer' in text:
                raise PermissionError('denied')
            return write(root, path, text)

        with self.lease(), mock.patch.dict(os.environ, self.worker), mock.patch.object(core, 'write', side_effect=deny_peer), \
                mock.patch.object(herdr, 'hc', return_value=live('working')) as hc, \
                self.assertRaisesRegex(core.CWError, r'coordinator \(t1\) queued.*Do not resend.*Receipt write denied'):
            report.report(self.root, args)
        self.assertEqual([c.args[:2] for c in hc.call_args_list], [('get', 't7'), ('get', 't1')])
        entry, = self.inbox.glob('*.json')
        self.assertEqual(json.loads(entry.read_text())['dest_kind'], 'coordinator')
        self.assertEqual(len(records.queued_reports(self.sender.read_text())), 1)

    def test_recheck_denied_receipt_after_uncertain_input(self):
        args = cli.parser().parse_args(['report', 'timeout; out'])
        with mock.patch.dict(os.environ, self.worker), mock.patch.object(core, 'write', side_effect=PermissionError('denied')), \
                mock.patch.object(herdr, 'hc', side_effect=[live(), core.HCTimeout('timeout'), '', live(turn=2)]), \
                self.assertRaises(core.CWError) as error:
            report.report(self.root, args)
        self.assertIn('delivery unconfirmed', str(error.exception))
        self.assertIn('inspect hc read t1', str(error.exception))
        self.assertNotIn('not sent', str(error.exception))
        self.assertNotIn('Do not resend', str(error.exception))

    def deny_queue_write(self, target, ordinal, *, inbox=False, legacy=True):
        write = core.write
        def deny(root, path, text, **kwargs):
            nonlocal ordinal
            matches = path.parent == self.inbox if inbox else path == self.sender
            if matches:
                ordinal -= 1
                if ordinal == 0:
                    raise PermissionError('injected denial')
            return write(root, path, text, **kwargs)

        argv = ['cw', 'report', '--root', str(self.root), *(['--to', target] if target else []), 'failure; output']
        with self.lease(legacy=legacy), mock.patch.dict(os.environ, self.worker), mock.patch.object(sys, 'argv', argv), \
                mock.patch.object(core, 'write', deny), mock.patch.object(herdr, 'hc', return_value=live('working')) as hc, \
                contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(cli.main(), 1)
        self.assertFalse(any(c.args[0] == 'send' for c in hc.call_args_list))
        self.assertIn('injected denial', err.getvalue())
        return err.getvalue()

    def assert_one_queued_copy(self, error):
        self.assertEqual(set(records.queued_reports(self.sender.read_text())), {('coordinator', 'failure; output')})
        self.assertEqual(len(list(self.inbox.glob('*.json'))), 1)
        self.assertIn('queued', error)
        self.assertNotIn('Report not sent', error)
        self.flush()
        self.assertEqual([call[-3] for call in self.sent], ['t1'])
        self.assertFalse(list(self.inbox.glob('*.json')) or records.queued_reports(self.sender.read_text()))

    def test_stage5_denied_second_shared_queue_preserves_first(self):
        for inbox in (False, True):
            with self.subTest(inbox=inbox):
                self.sent.clear()
                self.events = watch.WatchEvents(self.root, True, self.transport)
                self.assert_one_queued_copy(self.deny_queue_write('coordinator', 2, inbox=inbox))

    def test_stage5_denied_plain_repeat_preserves_first(self):
        for legacy in (False, True):
            with self.subTest(legacy=legacy):
                self.sent.clear()
                self.events = watch.WatchEvents(self.root, True, self.transport)
                self.configure(get={'t1': live('working')})
                with self.lease(legacy=legacy):
                    self.send('failure; output')
                pending = records.queued_reports(self.sender.read_text())
                error = self.deny_queue_write(None, 1, inbox=True, legacy=legacy)
                self.assertEqual(records.queued_reports(self.sender.read_text()), pending)
                self.assertIn('still queued', error)
                self.assert_one_queued_copy(error)

    def test_stage5_timeout_then_exit_keeps_uncertain_peer(self):
        self.cw('set', self.new('peer', kind='step'), 'terminal=peer (t7)')
        args = cli.parser().parse_args(['report', '--to', 'peer', 'failure; output'])
        for gone in (dict(state='finished', turn=2), core.HCError('gone', dict(kind='not_found'))):
            with self.subTest(gone=gone), mock.patch.dict(os.environ, self.worker), \
                    mock.patch.object(herdr, 'hc', side_effect=[live(), core.HCTimeout('ack timed out'), '',
                                                               gone, live(), {}]) as hc:
                self.assertEqual(report.report(self.root, args), 1)
                self.assertEqual([c.args[-3] for c in hc.call_args_list if c.args[0] == 'send'], ['t7', 't1'])
                self.assertFalse(list(self.inbox.glob('*.json')))
                self.assertIn('delivery unconfirmed', records.section(self.sender.read_text(), 'State'))
                self.assertNotIn('REPORT to peer (skipped)', self.sender.read_text())
                self.assertIn('REPORT to coordinator (t1) (delivered)', self.sender.read_text())

    def test_stage5_shared_queue_denial_never_claims_a_send(self):
        error = self.deny_queue_write('coordinator', 1)
        self.assertFalse(list(self.inbox.glob('*.json')))
        self.assertIn('Report not sent', error)
        for claim in ('sent once', 'queued', 'Do not resend'):
            self.assertNotIn(claim, error + self.sender.read_text())

        args = cli.parser().parse_args(['report', '--to', 'coordinator', '--urgent', 'rejected; output'])
        with mock.patch.dict(os.environ, self.worker), mock.patch.object(
                herdr, 'hc', side_effect=[live(), core.HCError('blocked', dict(kind='blocked'))]):
            self.assertEqual(report.report(self.root, args), 1)
        self.assertIn('(undelivered): rejected; output', self.sender.read_text())
        self.assertNotIn('sent once', self.sender.read_text())

    def test_hybrid_and_urgent_wire(self):
        for state in ('idle', 'done', None, 'working', 'blocked'):
            with self.subTest(state=state):
                self.clear_calls()
                self.configure(get={'t1': live(state)})
                urgent = state in ('working', 'blocked')
                with self.lease():
                    self.send(*(['--urgent'] if urgent else []), 'stop; file')
                flags = ['--if', 'idle'] if state == 'idle' else []
                self.assertEqual(self.calls(), [['get', 't1', '--json']] * (2 if state in ('done', None) else 1)
                                 + [['send', *flags, 't1', '[work] stop; file', '--json']])
                self.assertFalse(self.inbox.exists())
        for args in (('--fyi', '--urgent'), ('--fyi-cc',), ('--fyi', '--to', 'peer', '--fyi-cc')):
            self.send(*args, 'bad; flags', code=1)

    def test_rejections_queue_without_ambiguous_retry_and_recheck_before_plain_send(self):
        for kind in ('status_mismatch', 'blocked'):
            self.clear_calls()
            self.configure(errors={'send': [{'kind': kind}]})
            with self.lease():
                self.send(f'{kind}; out')
            self.assertEqual([c[0] for c in self.calls()], ['get', 'send'])
        with mock.patch.dict(os.environ, self.worker), self.lease(), \
                mock.patch.object(herdr, 'hc', side_effect=[live('done'), live('working')]) as hc:
            self.assertEqual(report.report(self.root, cli.parser().parse_args(['report', 'changed; out'])), 0)
            self.assertEqual([c.args[0] for c in hc.call_args_list], ['get', 'get'])
        self.assertEqual(len(records.queued_reports(self.sender.read_text())), 3)

    def test_bounded_wait_and_timeout_turn_guard(self):
        with mock.patch.dict(os.environ, self.worker), self.lease(False), \
                mock.patch.object(time, 'sleep') as sleep, \
                mock.patch.object(herdr, 'hc', side_effect=[live('blocked'), live(), {}]) as hc:
            self.assertTrue(report.retry_report('t1', 'msg', 'msg', time.monotonic() + 30)[0])
            sleep.assert_called_once_with(2)
            self.assertEqual(hc.call_args.args[:4], ('send', '--if', 'idle', 't1'))
        now = [0]
        with mock.patch.dict(os.environ, self.worker), mock.patch.object(time, 'monotonic', lambda: now[0]), \
                mock.patch.object(time, 'sleep', lambda delay: now.__setitem__(0, now[0] + delay)), \
                mock.patch.object(herdr, 'hc', return_value=live('working')) as hc:
            self.assertEqual(report.report(self.root, cli.parser().parse_args(['report', 'budget; out'])), 1)
            self.assertEqual(now[0], 180)
            self.assertEqual({c.args[0] for c in hc.call_args_list}, {'get'})
            self.assertTrue(records.unresolved_reports(self.sender.read_text()))
        with mock.patch.dict(os.environ, self.worker), mock.patch.object(
                herdr, 'hc', side_effect=[live(), core.HCTimeout('timeout'), 'other', live(turn=2)]) as hc:
            ok, detail = report.retry_report('t1', 'msg', 'msg', time.monotonic() + 600)
            self.assertFalse(ok)
            self.assertIn('delivery unconfirmed', detail)
            self.assertEqual(hc.call_args_list[2].args, ('read', 't1', '--lines', '100'))
            self.assertEqual([c.args[0] for c in hc.call_args_list], ['get', 'send', 'read', 'get'])

    def test_ack_close_status_and_stale_replay(self):
        self.queue(state='blocked')
        path, = self.inbox.glob('*.json')
        item = json.loads(path.read_text())
        self.assertEqual((item['queued_receipt'], item['dest_kind'], item['dest_project']), (1, 'coordinator', '_misc'))
        self.assertTrue(item['include_fyi'])
        text = self.sender.read_text()
        self.assertIn('- REPORT (queued): done; out [receipt: 1]', records.section(text, 'Receipts'))
        self.assertNotIn('REPORT', records.section(text, 'State'))
        self.assertFalse(records.unresolved_reports(text, unread=True))
        for args in ([], ['--ack'], ['--keep-terminal'], ['--ack', '--keep-terminal']):
            self.assertIn('queued reports', self.cw('set', self.sender, 'status=closed', *args, code=1).stderr)
        status = self.cw('status', '--compact').stdout
        self.assertIn('queued report', status)
        self.assertIn('! watcher stopped', status)
        self.assertNotIn('undelivered report', status)
        with self.lease():
            self.assertNotIn('! watcher stopped', self.cw('status').stdout)
        with self.lease(False):
            self.assertIn('! watcher stopped', self.cw('status').stdout)
        self.cw('ack', self.sender)
        self.assertIn('REPORT (read): <=1', self.sender.read_text())
        self.assertFalse(records.queued_reports(self.sender.read_text()))
        self.flush()
        self.assertFalse(path.exists() or self.sent)

    def test_completion_preserves_replacements_without_replay(self):
        for stale in (False, True):
            for swap in ('symlink', 'directory', 'file'):
                with self.subTest(stale=stale, swap=swap):
                    self.check_replaced_entry(stale, swap)

    def check_replaced_entry(self, stale, swap):
        self.sent.clear()
        self.queue()
        path, = self.inbox.glob('*.json')
        original = path.read_bytes()
        saved = self.work / path.stem
        replacement = self.work / (path.stem + '-new')
        before = self.sender.read_text().count('REPORT (delivered)')

        async def transport(*args):
            result = await self.transport(*args)
            if args[0] == 'send':
                if stale:
                    records.update_task(self.root, self.sender, lambda text: report.acknowledge(text)[0])
                if swap == 'file':
                    path.rename(saved)
                    path.write_bytes(original)
                else:
                    self.inbox.rename(saved)
                    replacement.mkdir()
                    os.link(saved / path.name, replacement / path.name)
                    if swap == 'symlink':
                        self.inbox.symlink_to(replacement, target_is_directory=True)
                    else:
                        replacement.rename(self.inbox)
            return result

        self.events = watch.WatchEvents(self.root, True, transport)
        self.flush()
        preserved = path.exists()
        if swap == 'file':
            saved.replace(path)
        else:
            self.inbox.rename(self.work / (path.stem + '-swapped'))
            saved.rename(self.inbox)
        text = self.sender.read_text()
        self.assertFalse(records.queued_reports(text))
        self.assertEqual(text.count('REPORT (delivered)'), before + int(not stale))
        self.events = watch.WatchEvents(self.root, True, self.transport)
        self.flush()
        self.assertFalse(path.exists())
        self.assertEqual(len(self.sent), 1)
        self.assertTrue(preserved)

    def test_interrupted_publish_and_no_inbox_creation(self):
        self.cw('status')
        self.assertFalse(self.inbox.exists())
        original = self.sender.read_text()
        write = core.write

        def interrupt(root, path, text):
            if path.parent == self.inbox:
                raise RuntimeError('interrupted')
            write(root, path, text)

        with mock.patch.object(core, 'write', interrupt):
            with self.assertRaises(RuntimeError):
                report.publish(self.root, self.sender, original, {'text': 'result'}, None)
        before = self.sender.read_bytes()
        output = self.cw('status', '--compact').stdout
        self.assertIn(' ! orphan queued receipt #1 to coordinator', output)
        self.assertFalse(self.inbox.exists())
        self.assertEqual(self.sender.read_bytes(), before)

    def test_invalid_entries_never_follow_symlinks_or_hide_orphans(self):
        self.queue()
        path, = self.inbox.glob('*.json')
        external = self.work / 'copy.json'
        path.rename(external)
        path.symlink_to(external)
        (self.inbox / 'bad.json').write_bytes(b'\xff')
        (self.inbox / 'partial.json').write_text('{}')
        (self.inbox / 'fifo.json').mkdir()
        output = self.cw('status', '--compact').stdout
        self.assertEqual(output.count(' ! invalid or unreadable inbox entry'), 4)
        self.assertIn(' ! orphan queued receipt #1', output)
        with contextlib.redirect_stdout(io.StringIO()):
            self.flush()
        self.assertFalse(self.sent)
        self.assertTrue(path.is_symlink())
        self.inbox.rename(self.work / 'elsewhere')
        self.inbox.symlink_to(self.work / 'elsewhere')
        self.assertIn(' ! unavailable inbox', self.cw('status', '--compact').stdout)
        self.cw('ack', self.sender)
        self.assertNotIn('.inbox', self.cw('status').stdout)

    def test_boolean_receipt_cannot_claim_first_queue_entry(self):
        self.queue()
        path, = self.inbox.glob('*.json')
        item = json.loads(path.read_text())
        self.assertEqual(item['queued_receipt'], 1)
        item['queued_receipt'] = True
        path.write_text(json.dumps(item))
        before = self.sender.read_bytes(), path.read_bytes()
        self.assertIn('orphan queued receipt #1', self.cw('status', '--compact').stdout)
        with contextlib.redirect_stdout(io.StringIO()):
            self.flush()
        self.assertFalse(self.sent)
        self.assertEqual((self.sender.read_bytes(), path.read_bytes()), before)

    def test_status_after_send_before_durable_completion(self):
        self.queue()
        path, = self.inbox.glob('*.json')
        before = self.sender.read_bytes(), path.read_bytes()
        with mock.patch.object(self.events, 'finish', side_effect=OSError('interrupted')), \
                contextlib.redirect_stdout(io.StringIO()):
            self.flush()
        self.assertEqual(len(self.sent), 1)
        self.clear_calls()
        output = self.cw('status', '--compact', live=True).stdout
        self.assertIn('queued report #1 to coordinator', output)
        self.assertNotIn('orphan', output)
        self.assertEqual((self.sender.read_bytes(), path.read_bytes()), before)
        self.assertFalse(any(call[0] == 'send' for call in self.calls()))

    def test_ack_and_cleanup_between_scan_and_inbox_read(self):
        self.send('prior delivery; evidence')
        self.sender.write_text(records.receipt_append(self.sender.read_text(),
                                                       'REPORT (undelivered): previous failure', 'undelivered'))
        self.queue()
        self.sent.clear()
        snapshot = status.queue_snapshot

        def after_ack(*args):
            self.cw('ack', self.sender)
            self.flush()
            return snapshot(*args)

        with mock.patch.object(status, 'queue_snapshot', after_ack):
            board = status.collect_status(self.root)
        self.assertFalse(list(self.inbox.iterdir()) or self.sent)
        self.assertNotIn('Queued', board)
        self.assertNotIn('orphan', str(board))
        self.assertFalse(board['Needs coordinator'])
        self.assertNotIn('undelivered report', str(board))
        self.assertNotIn('unread report', str(board))

    def test_delivery_or_expiry_between_scan_and_inbox_read(self):
        snapshot = status.queue_snapshot

        def after_flush(*args):
            self.flush()
            return snapshot(*args)

        for outcome, expected in (('delivered', 'unread report'), ('expired', 'undelivered report')):
            with self.subTest(outcome=outcome):
                self.queue(f'{outcome}; evidence')
                if outcome == 'expired':
                    self.target = core.HCError('missing', {'kind': 'not_found'})
                    self.flush()
                    entry, = self.inbox.glob('*.json')
                    self.events.missing_since[entry] -= 16
                with mock.patch.object(status, 'queue_snapshot', after_flush):
                    board = status.collect_status(self.root, for_handover=True)
                self.assertNotIn('Queued', board)
                self.assertIn(expected, board['Needs coordinator'][0])
                self.assertIn(expected, str(board['Live terminals and locks']))
                self.assertEqual(board, status.collect_status(self.root, for_handover=True))
                self.cw('ack', self.sender)

    def test_peer_identity_checked_for_name_dated_and_path_targets_after_rebind(self):
        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t7)')
        self.configure(get={'t7': live('working')})
        targets = ('peer', f'{test_cw.DAY}/peer', str(peer), str(peer.relative_to(self.root)),
                   str(peer.relative_to(self.root / 'cowork').with_suffix('')))
        with self.lease():
            for target in targets:
                self.send('--to', target, 'review; evidence')
        self.cw('set', peer, 'terminal=peer (t9)')
        self.configure(get={'t7': {'state': 'finished'}})
        output = self.cw('status', '--compact', live=True).stdout
        self.assertEqual(output.count('queued report #'), len(targets))
        for warning in ('invalid', 'unavailable destination', 'orphan'):
            self.assertNotIn(warning, output)
        for path in self.inbox.glob('*.json'):
            item = json.loads(path.read_text())
            item['dest_task'] = str(self.sender.relative_to(self.root))
            path.write_text(json.dumps(item))
        before = test_cw.CWTests.snapshot(self)
        output = self.cw('status', '--compact', live=True).stdout
        self.assertEqual(output.count('invalid or unreadable inbox entry: peer destination mismatch'), len(targets))
        self.assertEqual(output.count('orphan queued receipt'), len(targets))
        self.assertEqual(before, test_cw.CWTests.snapshot(self))
        with contextlib.redirect_stdout(io.StringIO()):
            self.flush()
        self.assertFalse(self.sent)
        self.assertEqual(before, test_cw.CWTests.snapshot(self))

    def queue_before_peer_rollover(self, explicit=False):
        prior = (dt.date.today() - dt.timedelta(days=1)).strftime('%Y%m%d')
        old = self.sender.parent.parent / prior / 'peer.md'
        old.parent.mkdir(exist_ok=True)
        text = records.new_text('peer', 'step', '-', 'worker-light')
        old.write_text(records.edit_header(text, {'terminal': 'peer (t7)', 'status': 'running'}))
        self.configure(get={'t7': live('working')})
        targets = ['peer']
        if explicit:
            targets.extend([f'{prior}/peer', str(old.relative_to(self.root))])
        with self.lease():
            for target in targets:
                self.send('--to', target, 'review; evidence')
        self.assertNotIn('ambiguous', self.cw('status', '--compact', live=True).stdout)
        new = self.new('peer', kind='step')
        self.cw('set', new, 'terminal=peer (t9)')
        return old, new

    def test_peer_rollover_warns_without_orphaning_intact_queue(self):
        old, _ = self.queue_before_peer_rollover()
        entry, = self.inbox.glob('*.json')
        stored = str(old.relative_to(self.root))
        self.assertEqual(json.loads(entry.read_text())['dest_task'], stored)
        before = test_cw.CWTests.snapshot(self)
        output = self.cw('status', '--compact', live=True).stdout
        self.assertIn(f' ! ambiguous bare peer name peer. Inspect stored dest_task: {stored}', output)
        self.assertNotIn('orphan', output)
        self.assertNotIn('invalid', output)
        self.assertEqual(before, test_cw.CWTests.snapshot(self))
        self.flush()
        self.assertEqual([send[-3] for send in self.sent], ['t7'])

    def test_peer_redirect_warns_on_bare_name_and_rejects_explicit_targets(self):
        old, new = self.queue_before_peer_rollover(explicit=True)
        output = self.cw('status', '--compact', live=True).stdout
        self.assertEqual(output.count('ambiguous bare peer name'), 1)
        self.assertNotIn('invalid', output)
        stored = str(new.relative_to(self.root))
        for entry in self.inbox.glob('*.json'):
            item = json.loads(entry.read_text())
            self.assertEqual(item['dest_task'], str(old.relative_to(self.root)))
            item['dest_task'] = stored
            entry.write_text(json.dumps(item))
        before = test_cw.CWTests.snapshot(self)
        self.clear_calls()
        output = self.cw('status', '--compact', live=True).stdout
        self.assertIn(f'queued #1 ! ambiguous bare peer name peer. Inspect stored dest_task: {stored}', output)
        self.assertNotIn('orphan queued receipt #1', output)
        self.assertEqual(output.count('invalid or unreadable inbox entry: peer destination mismatch'), 2)
        self.assertEqual(before, test_cw.CWTests.snapshot(self))
        self.assertTrue(all(call[0] == 'get' for call in self.calls()))

    def test_coalescing_fyi_cut_dedup_replay_and_expiry(self):
        self.queue()
        self.queue('done;  out')
        self.queue('next; log')
        self.send('--fyi', 'late; f')
        path = sorted(self.inbox.glob('*.json'))[0]
        original = path.read_bytes()
        self.flush()
        self.assertEqual(self.sent, [('send', '--if', 'idle', 't1',
                          '[cw inbox] 2 updates: [work] done; out (+1 FYI: late) || [work] next; log', '--json')])
        self.assertFalse(records.queued_reports(self.sender.read_text()))
        self.assertFalse(records.pending_fyi(self.sender.read_text()))
        self.assertEqual(self.sender.read_text().count('[fyi<=4]'), 1)
        path.write_bytes(original)  # Crash after the delivered receipt and before unlink.
        asyncio.run(watch.WatchEvents(self.root, True, self.transport).flush_inbox())
        self.assertFalse(path.exists())
        self.queue()
        self.flush()
        self.assertEqual(len(self.sent), 1)
        self.assertFalse(records.queued_reports(self.sender.read_text()))
        self.events.recent = {k: t - 21 for k, t in self.events.recent.items()}
        self.queue()
        self.flush()
        self.assertEqual(len(self.sent), 2)
        self.assertEqual(self.sent[-1][-2], '[work] done; out')

    def test_peer_reroute_fyi_copy_and_dead_peer_fallback(self):
        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t7)')
        self.configure(get={'t7': live('working')})
        self.clear_calls()
        with self.lease():
            self.send('--to', 'peer', 'fix; out')
        self.assertEqual(self.calls(), [['get', 't7', '--json']])
        path, = self.inbox.glob('*.json')
        data = json.loads(path.read_text())
        self.assertEqual(data['dest_task'], str(peer.relative_to(self.root)))
        self.assertEqual(records.pending_fyi(self.sender.read_text()), [(2, '[to peer] fix; out')])
        self.cw('set', peer, 'terminal=peer (t9)')
        self.flush()
        self.assertEqual(self.sent[0][-3:-1], ('t9', '[work] fix; out'))
        self.assertIn('REPORT to peer (t9) (delivered)', self.sender.read_text())
        self.assertFalse(records.queued_reports(self.sender.read_text()))
        self.configure(get={'t9': {'state': 'finished'}})
        self.clear_calls()
        self.send('--to', 'peer', 'dead; out')
        send, = [c for c in self.calls() if c[0] == 'send']
        self.assertEqual(send[-3], 't1')
        self.assertIn('[Target peer skipped: terminal t9 is not live; coordinator woken]', send[-2])
        self.assertEqual(len(records.pending_fyi(self.sender.read_text())), 1)

    def test_busy_missed_event_settle_rebind_and_grace(self):
        self.queue()
        self.address.write_text('* t9 new\n')
        self.target = live('working')
        self.flush()
        self.target = live('done')
        self.flush()
        self.assertFalse(self.sent)
        self.events.idle_since['t9'] -= 3
        self.flush()
        self.assertEqual(self.sent, [('send', 't9', '[work] done; out', '--json')])
        self.address.write_text('* t1 old\n')
        self.queue('failed; log')
        self.send('--fyi', 'keep; details')
        self.target = core.HCError('missing', {'kind': 'not_found'})
        self.flush()
        path, = self.inbox.glob('*.json')
        self.events.missing_since[path] -= 16
        self.flush()
        self.assertFalse(path.exists())
        self.assertIn('REPORT (undelivered): failed; log', records.section(self.sender.read_text(), 'State'))
        self.assertTrue(records.pending_fyi(self.sender.read_text()))

    def test_unified_alert_batch_busy_rejection_and_suppression(self):
        self.queue()
        self.send('--fyi', 'progress; log')
        for reason in ('idle', 'error', 'finished'):
            self.assertIsNone(self.events.notice_context(self.sender, 't8', 'work', reason, set()))
        self.target = live('blocked')
        self.assertFalse(asyncio.run(self.events.notify('t1', 'busy')))
        self.assertFalse(self.sent)
        self.events.busy.clear()
        self.target = live()
        with mock.patch.object(self.events, 'transport', side_effect=[live(), core.HCError(
                'raced', {'kind': 'status_mismatch'})]):
            self.flush()
        self.assertTrue(records.queued_reports(self.sender.read_text()))
        self.events.busy.clear()
        async def notify():
            return await asyncio.gather(self.events.notify('t1', '[cw watch] exit'),
                                        self.events.notify('t1', '[cw watch] lock'))
        self.assertEqual(asyncio.run(notify()), [True, True])
        self.assertEqual(self.sent[0][-2], '[cw inbox] 3 updates: [work] done; out (+1 FYI: progress)'
                         ' || [cw watch] exit || [cw watch] lock')

    def test_queued_lock_successor_already_has_a_waking_coordinator_copy(self):
        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t7)')
        self.cw('lock', 'take', 'gpu', env=self.worker)
        self.cw('lock', 'next', 'gpu', 'peer', live=True)
        self.configure(get={'t7': live('working')})
        self.clear_calls()
        with self.lease():
            self.cw('lock', 'release', 'gpu', env=self.worker)
        self.assertEqual([c[-3] for c in self.calls() if c[0] == 'send'], ['t1'])
        entry, = self.inbox.glob('*.json')
        self.assertNotIn('fallback_project', json.loads(entry.read_text()))
        self.assertFalse(records.pending_fyi(self.sender.read_text()))

    def test_lock_release_expect_and_monitor_coordinator_wait(self):
        self.configure(get={'t1': live('working')})
        self.clear_calls()
        with self.lease():
            for args in [('take', 'gpu'), ('expect', 'gpu', 'soon'), ('release', 'gpu')]:
                self.cw('lock', *args, env=self.worker)
        self.assertFalse([c for c in self.calls() if c[0] == 'send'])
        self.assertEqual(len(records.queued_reports(self.sender.read_text())), 2)
        self.flush()
        self.assertIn('LOCK gpu released', self.sent[0][-2])
        self.assertIn('LOCK gpu expected', self.sent[0][-2])
        with contextlib.redirect_stdout(io.StringIO()):
            monitor.add(self.root, cli.parser().parse_args(['monitor', 'add', str(self.sender), '--every', '1h']))
        schedule = monitor.monitor_path(self.root, self.sender)
        async def dead(*args):
            return dict(state='finished')
        for state in ('working', 'idle', 'idle'):
            self.target = live(state)
            due = monitor.read(self.root, schedule)['next_due']
            asyncio.run(monitor.tick(self.root, schedule, dead, due, notify=self.events.notify))
            if state == 'idle' and len(self.sent) == 1:
                self.events.idle_since['t1'] -= 3
            elif state == 'working':
                self.assertIsNone(monitor.read(self.root, schedule)['alerted'])
        self.assertIn('[cw monitor]', self.sent[-1][-2])

    def test_symlink_and_publish_failure_do_not_leave_phantom_queue(self):
        before = self.sender.read_bytes()
        self.inbox.symlink_to(self.root)
        self.configure(get={'t1': live('working')})
        with self.lease():
            self.assertIn('symlink', self.send('unsafe; out', code=1).stderr)
        self.inbox.unlink()
        write = core.write
        def fail(root, path, text, **kwargs):
            if path.parent == self.inbox:
                raise OSError('publish failed')
            write(root, path, text, **kwargs)
        with self.lease(), mock.patch.object(core, 'write', side_effect=fail):
            with self.assertRaisesRegex(OSError, 'publish failed'):
                report.enqueue(self.root, self.sender, 'test; out', 'msg', None, None, True)
        self.assertEqual(self.sender.read_bytes(), before)

    def test_real_watcher_timer_drains_without_events(self):
        self.queue()
        self.configure()
        fake = self.work / 'fake-bin/hc'
        fake.write_text(test_cw.FAKE.replace("if cmd == 'ls':", """if cmd == 'events':
    print(json.dumps(dict(seq=1, terminals=[])), flush=True)
    time.sleep(30)
elif cmd == 'ls':"""))
        proc = subprocess.Popen([sys.executable, str(test_cw.CW), '--root', str(self.root), 'watch', '--notify-only'],
                                env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 6
            while time.monotonic() < deadline and list(self.inbox.glob('*.json')) and proc.poll() is None:
                time.sleep(0.05)
            self.assertFalse(list(self.inbox.glob('*.json')))
            self.assertIn('REPORT (delivered): done; out', self.sender.read_text())
            self.assertEqual([c for c in self.calls() if c[0] == 'send'],
                             [['send', '--if', 'idle', 't1', '[work] done; out', '--json']])
        finally:
            proc.terminate()
            out, err = proc.communicate(timeout=5)
        self.assertEqual(proc.returncode, 0, out + err)

    def test_monitor_uses_conditional_idle_and_rechecks_done(self):
        with contextlib.redirect_stdout(io.StringIO()):
            monitor.add(self.root, cli.parser().parse_args(['monitor', 'add', str(self.sender), '--every', '1h']))
        schedule = monitor.monitor_path(self.root, self.sender)
        for states in [('done', 'working'), ('idle',)]:
            replies = [dict(live(state), address='t8') for state in states]
            async def hc(*args):
                if args[0] == 'get':
                    return replies.pop(0)
                return await self.transport(*args)
            asyncio.run(monitor.tick(self.root, schedule, hc, monitor.read(self.root, schedule)['next_due']))
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.sent[0][:4], ('send', '--if', 'idle', 't8'))

    def test_ack_during_done_recheck_prevents_send(self):
        self.queue()
        async def probe(*args):
            self.assertEqual(args[0], 'get')
            if probe.seen:
                records.update_task(self.root, self.sender, lambda text: report.acknowledge(text)[0])
            probe.seen = True
            return live('done')
        probe.seen = False
        self.events.transport = probe
        self.flush()
        self.assertIn('REPORT (read)', self.sender.read_text())
        self.assertFalse(list(self.inbox.glob('*.json')))

    def test_fyi_cc_from_coordinator_skips_self_copy(self):
        coordinator = self.sender.with_name('coordinator.md')
        env = dict(COWORK_TASK=str(coordinator), HC_TERMINAL_ID='t1')
        result = self.cw('report', '--to', 'work', '--fyi-cc', 'start; out', env=env)
        self.assertEqual([c for c in self.calls() if c[0] == 'send'],
                         [['send', '--if', 'idle', 't8', '[coordinator] start; out', '--json']])
        self.assertIn('REPORT to work (t8) (delivered): start; out', coordinator.read_text())
        self.assertIn('FYI skipped (sender is current coordinator).', result.stdout)
        self.assertEqual(records.pending_fyi(coordinator.read_text()), [])

        self.configure(get={'t8': {'state': 'finished'}})
        self.clear_calls()
        result = self.cw('report', '--to', 'work', '--fyi-cc', 'resume; out', env=env, code=1)
        self.assertFalse([c for c in self.calls() if c[0] == 'send'])
        self.assertIn('REPORT to work (skipped): resume; out', coordinator.read_text())
        self.assertIn('REPORT to coordinator (t1) (skipped)', result.stdout)
        self.assertIn('sender is current coordinator', result.stdout)
        self.assertNotIn('coordinator woken', result.stdout + coordinator.read_text())
        self.assertNotIn('REPORT (fyi)', coordinator.read_text())
        self.assertEqual(records.pending_fyi(coordinator.read_text()), [])

    def test_fyi_cc_to_coordinator_delivers_once(self):
        self.cw('set', self.sender.with_name('coordinator.md'), 'terminal=coordinator (t1)')
        result = self.send('--to', 'coordinator', '--fyi-cc', 'review; out')
        self.assertEqual([c for c in self.calls() if c[0] == 'send'],
                         [['send', '--if', 'idle', 't1', '[work] review; out', '--json']])
        self.assertIn('FYI skipped (target is the coordinator).', result.stdout)
        self.assertEqual(self.sender.read_text().count('REPORT to coordinator (t1) (delivered)'), 1)
        self.assertNotIn('REPORT (fyi)', self.sender.read_text())
        self.assertEqual(records.pending_fyi(self.sender.read_text()), [])

    def test_peer_failure_uses_coordinator_after_handover(self):
        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t7)')
        chair = dict(COWORK_TASK=str(self.sender.with_name('coordinator.md')), HC_TERMINAL_ID='t1')
        for env, old, new, flags, expected, code in (
                (chair, 't1', 't9', ['--fyi-cc'], ['t9'], 0),
                (chair, 't1', 't9', ['--fyi-cc', '--urgent'], ['t9'], 1),
                (chair, 't9', 't1', ['--fyi-cc', '--urgent'], [], 1),
                (chair, 't1', 't1', ['--fyi-cc'], [], 1),
                (self.worker, 't1', 't9', ['--fyi-cc', '--urgent'], ['t9'], 1),
                (self.worker, 't1', 't9', ['--urgent'], ['t9'], 1)):
            with self.subTest(sender=env['HC_TERMINAL_ID'], old=old, new=new, flags=flags):
                self.address.write_text(f'* {old} original\n')
                delivered = []

                def transport(verb, *args, **kwargs):
                    if verb == 'get':
                        return live()
                    if verb == 'read':
                        return ''
                    self.assertEqual(verb, 'send')
                    if args[-3] == 't7':
                        self.address.write_text(f'* {new} successor\n')
                        raise core.HCError('gone', {'kind': 'not_found'})
                    delivered.append(args[-3])
                    if '--urgent' in flags:
                        self.assertNotIn('--if', args)
                    return {}

                args = cli.parser().parse_args(['report', '--to', 'peer', *flags, 'stop; evidence'])
                with mock.patch.dict(os.environ, env), mock.patch.object(herdr, 'hc', side_effect=transport):
                    self.assertEqual(report.report(self.root, args), code)
                self.assertEqual(delivered, expected)

    def test_successful_peer_uses_refreshed_copy_identity(self):
        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t7)')
        chair = self.sender.with_name('coordinator.md')
        for sender, old, new, expect_fyi in ((chair, 't9', 't1', False), (chair, 't1', 't9', True),
                                             (self.sender, 't1', 't7', False)):
            with self.subTest(old=old, new=new):
                self.address.write_text(f'* {old} original\n')
                env = dict(COWORK_TASK=str(sender), HC_TERMINAL_ID='t1' if sender == chair else 't8')

                def transport(verb, *args, **kwargs):
                    if verb == 'get':
                        return live()
                    self.assertEqual((verb, args[-3]), ('send', 't7'))
                    self.address.write_text(f'* {new} successor\n')
                    return {}

                text = f'ready {new}; out'
                args = cli.parser().parse_args(['report', '--to', 'peer', '--fyi-cc', text])
                with mock.patch.dict(os.environ, env), mock.patch.object(herdr, 'hc', side_effect=transport):
                    self.assertEqual(report.report(self.root, args), 0)
                self.assertIn(f'REPORT to peer (t7) (delivered): {text}', sender.read_text())
                pending = [msg for _, msg in records.pending_fyi(sender.read_text())]
                self.assertEqual(f'[to peer] {text}' in pending, expect_fyi)

    def test_quiet_offline_peer_reports_actual_fallback_outcome(self):
        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t7)')
        offline = dict(state='finished')
        self.configure(get={'t7': offline, 't1': offline})
        result = self.send('--to', 'peer', '--fyi-cc', 'failed; out', code=1)
        self.assertNotIn('coordinator woken', result.stdout + self.sender.read_text())
        self.assertIn('terminal t7 is not live; coordinator delivery failed', self.sender.read_text())
        self.assertIn(('coordinator', 'failed; out'), records.unresolved_reports(self.sender.read_text()))
        self.configure(get={'t7': offline, 't1': live('working')})
        with self.lease():
            result = self.send('--to', 'peer', '--fyi-cc', 'later; out')
        self.assertNotIn('coordinator woken', result.stdout + self.sender.read_text())
        self.assertIn('terminal t7 is not live; coordinator delivery queued', self.sender.read_text())
        self.assertIn(('coordinator', 'later; out'), records.queued_reports(self.sender.read_text()))
        self.assertFalse([c for c in self.calls() if c[0] == 'send'])

    def test_legacy_flag_is_hidden_and_urgent_overrides_silent_default(self):
        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t7)')
        self.assertNotIn('--fyi-cc', self.cw('report', '--help').stdout)
        for flags in ([], ['--fyi-cc']):
            self.clear_calls()
            result = self.send('--to', 'peer', *flags, 'routine; out')
            self.assertEqual(result.stderr.count('--fyi-cc'), len(flags))
            self.assertEqual([c[-3] for c in self.calls() if c[0] == 'send'], ['t7'])
            self.clear_calls()
            self.send('--urgent', '--to', 'peer', *flags, 'stop; out')
            self.assertEqual([c[1] for c in self.calls() if c[0] == 'send'], ['t7', 't1'])
        self.assertEqual([msg for _, msg in records.pending_fyi(self.sender.read_text())],
                         ['[to peer] routine; out'] * 2)

    def test_busy_peer_timeout_wakes_coordinator(self):
        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t7)')
        now = [0]

        def transport(verb, address, *args, **kwargs):
            if verb == 'get':
                return live('working' if address == 't7' else 'idle')
            return {}

        with mock.patch.dict(os.environ, self.worker), mock.patch.object(time, 'monotonic', lambda: now[0]), \
                mock.patch.object(time, 'sleep', lambda delay: now.__setitem__(0, now[0] + delay)), \
                mock.patch.object(herdr, 'hc', side_effect=transport) as hc:
            args = cli.parser().parse_args(['report', '--to', 'peer', 'timeout; out'])
            self.assertEqual(report.report(self.root, args), 1)
        self.assertEqual(now[0], 180)
        self.assertEqual(hc.call_args.args[:4], ('send', '--if', 'idle', 't1'))
        self.assertIn('remained busy', hc.call_args.args[-2])
        self.assertFalse(records.pending_fyi(self.sender.read_text()))

    def test_live_peer_failure_tries_coordinator(self):
        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t7)')
        self.configure(fail=['send'])
        self.clear_calls()
        self.send('--to', 'peer', 'fix; evidence', code=1)
        self.assertEqual([c[-3] for c in self.calls() if c[0] == 'send'], ['t7'] * 3 + ['t1'] * 3)
        self.assertFalse(records.pending_fyi(self.sender.read_text()))
        self.assertEqual(records.unresolved_reports(self.sender.read_text()),
                         {('peer', 'fix; evidence'), ('coordinator', 'fix; evidence')})

    def test_directory_contention_invalidates_plain_probe_and_rechecks_ownership(self):
        self.queue()
        async def race(before, after, change=None):
            self.events = watch.WatchEvents(self.root, True)
            items = (await self.events.inbox())['t1']
            second = asyncio.Event()
            probes = []
            state = before
            async def transport(verb, *args):
                self.assertEqual(verb, 'get')
                probes.append(state)
                if len(probes) == 2:
                    second.set()
                return live(state)
            self.events.transport = transport
            with core.directory_lock(self.root / 'cowork'):
                job = asyncio.create_task(self.events.flush_dest('t1', items))
                await asyncio.wait_for(second.wait(), 1)
                self.assertFalse(job.done())
                state = after
                if change:
                    change()
            await asyncio.wait_for(job, 2)
            self.assertEqual(probes[:3], [before, before, after])

        for before in ('done', None):
            for after in ('working', 'blocked'):
                with self.subTest(before=before, after=after):
                    asyncio.run(race(before, after))
                    self.assertTrue(records.queued_reports(self.sender.read_text()))
        asyncio.run(race('done', 'idle', lambda: self.address.write_text('* t9 successor\n')))
        self.assertTrue(records.queued_reports(self.sender.read_text()))
        self.address.write_text('* t1 original\n')
        asyncio.run(race(None, 'idle', lambda: self.sender.write_text(report.acknowledge(self.sender.read_text())[0])))
        self.assertFalse(list(self.inbox.glob('*.json')))

    def test_cancel_origin_during_accepted_batch_never_replays(self):
        async def exercise(timeout):
            accepted, reply = asyncio.Event(), asyncio.Event()
            wires = []
            async def transport(*args):
                if args[0] == 'get':
                    return live()
                wires.append(args[-2])
                accepted.set()
                await reply.wait()
                if timeout:
                    raise asyncio.TimeoutError()
                return {}

            events = watch.WatchEvents(self.root, True, transport)
            job = asyncio.create_task(events.notify('t1', '[cw watch] worker idle'))
            events.episodes['t7'] = ('idle', job, None)
            await asyncio.wait_for(accepted.wait(), 1)
            events.reported['t7'] = set()
            events.update('t7', live('working'))
            await asyncio.gather(job, return_exceptions=True)
            self.assertTrue(job.cancelled())
            self.assertTrue(events.flush_tasks)
            # A timer tick or handover during the outstanding reply cannot reclaim the item.
            await asyncio.wait_for(events.flush_inbox(), 1)
            self.address.write_text('* t9 successor\n')
            await asyncio.wait_for(events.flush_inbox(), 1)
            reply.set()
            await asyncio.gather(*events.flush_tasks)
            await events.flush_inbox()
            self.assertEqual(len(wires), 1)
            self.assertIn(' || [cw watch] worker idle', wires[0])
            self.assertFalse(records.queued_reports(self.sender.read_text()))
            self.assertFalse(list(self.inbox.glob('*.json')))

        self.queue('accepted; out')
        asyncio.run(exercise(False))
        self.assertEqual(self.sender.read_text().count('REPORT (delivered): accepted; out'), 1)
        self.address.write_text('* t1 original\n')
        self.queue('ambiguous; out')
        asyncio.run(exercise(True))
        self.assertIn('delivery unconfirmed', records.section(self.sender.read_text(), 'State'))
        self.assertEqual(records.unresolved_reports(self.sender.read_text()), {('coordinator', 'ambiguous; out')})

    def test_quiet_peer_dies_on_second_probe(self):
        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t7)')
        for i, death in enumerate(({'state': 'finished'}, core.HCError('gone', {'kind': 'not_found'}))):
            with self.subTest(death=death), mock.patch.dict(os.environ, self.worker), mock.patch.object(
                    herdr, 'hc', side_effect=[live('done' if not i else None), death, live(), {}]) as hc:
                args = cli.parser().parse_args(['report', '--to', 'peer', f'fix {i}; out'])
                self.assertEqual(report.report(self.root, args), 0)
                self.assertEqual([c.args[:2] for c in hc.call_args_list[:-1]],
                                 [('get', 't7'), ('get', 't7'), ('get', 't1')])
                final = hc.call_args.args
                self.assertEqual(final[:4], ('send', '--if', 'idle', 't1'))
                self.assertIn('[Target peer skipped: terminal t7 is not live; coordinator woken]', final[-2])
        self.assertFalse(records.pending_fyi(self.sender.read_text()))
        self.assertFalse(records.unresolved_reports(self.sender.read_text()))

    def test_quiet_peer_expires_and_fallback_survives_busy_and_handover(self):
        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t7)')
        self.configure(get={'t7': live('working')})
        with self.lease():
            self.send('--to', 'peer', 'fix; out')
        self.assertFalse([c for c in self.calls() if c[0] == 'send'])
        async def transport(*args):
            if args[:2] == ('get', 't7'):
                return {'state': 'finished'}
            if args[:2] == ('get', 't1'):
                return live('working')
            return await self.transport(*args)
        self.events.transport = transport
        self.flush()
        original, = self.inbox.glob('*.json')
        self.assertIn(('peer', 'fix; out'), records.queued_reports(self.sender.read_text()))
        self.configure(get={'t7': {'state': 'finished'}})
        self.assertIn(' ! unavailable destination peer (t7)', self.cw('status', '--compact', live=True).stdout)
        self.events.missing_since[original] -= 16
        self.flush()
        self.assertFalse(original.exists() or self.sent)
        copy, = self.inbox.glob('*.json')
        self.assertEqual(json.loads(copy.read_text())['dest_kind'], 'coordinator')
        self.assertEqual(set(records.queued_reports(self.sender.read_text())), {('coordinator', 'fix; out')})
        self.assertIn('undelivered report to peer', self.cw('status', '--compact').stdout)
        self.address.write_text('* t9 new\n')
        self.events = watch.WatchEvents(self.root, True, transport)
        self.flush()
        self.flush()
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.sent[0][:4], ('send', '--if', 'idle', 't9'))
        self.assertIn('[Target peer skipped: destination unavailable; coordinator woken]', self.sent[0][-2])
        self.assertIn('REPORT to coordinator (t9) (delivered): fix; out', self.sender.read_text())
        self.assertFalse(records.queued_reports(self.sender.read_text()) or copy.exists())

    def test_expired_quiet_peer_skips_only_current_coordinator_sender(self):
        chair = self.sender.with_name('coordinator.md')
        self.cw('set', chair, 'terminal=coordinator (t1)')
        env = dict(COWORK_TASK=str(chair), HC_TERMINAL_ID='t1')
        self.configure(get={'t8': live('working')})

        async def transport(*args):
            if args[:2] == ('get', 't8'):
                return dict(state='finished')
            return await self.transport(*args)

        self.events.transport = transport
        for dest in ('t1', 't9'):
            with self.subTest(dest=dest):
                text = f'dispatch {dest}; out'
                with self.lease():
                    self.cw('report', '--to', 'work', '--fyi-cc', text, env=env)
                self.flush()
                path, = self.inbox.glob('*.json')
                self.events.missing_since[path] -= 16
                self.address.write_text(f'* {dest} current\n')
                self.flush()
                self.assertEqual([c[-3] for c in self.sent], [] if dest == 't1' else ['t9'])
                self.assertIn(('work', text), records.unresolved_reports(chair.read_text()))
                self.assertFalse(records.pending_fyi(chair.read_text()))
                self.assertFalse(records.queued_reports(chair.read_text()))
                self.assertFalse(list(self.inbox.glob('*.json')))

    def test_queued_peer_transport_failure_wakes_coordinator_once(self):
        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t7)')
        self.configure(get={'t7': live('working')})
        with self.lease():
            self.send('--to', 'peer', 'handoff; out')
        self.assertFalse([c for c in self.calls() if c[0] == 'send'])

        async def transport(*args):
            if args[0] == 'send' and args[-3] == 't7':
                raise core.HCTimeout('send timeout')
            return await self.transport(*args)

        self.events.transport = transport
        self.flush()
        self.flush()
        self.assertEqual([c[-3] for c in self.sent], ['t1'])
        self.assertIn('send timeout', self.sent[0][-2])
        self.assertEqual(records.unresolved_reports(self.sender.read_text()), {('peer', 'handoff; out')})
        self.assertFalse(list(self.inbox.glob('*.json')))

    def test_expired_peers_wake_for_default_and_legacy_flag(self):
        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t7)')
        self.configure(get={'t7': live('blocked')})
        with self.lease():
            self.send('--to', 'peer', 'normal; out')
            self.send('--to', 'peer', '--fyi-cc', 'quiet; out')
        self.assertFalse([c for c in self.calls() if c[0] == 'send'])
        async def transport(*args):
            if args[:2] == ('get', 't7'):
                raise core.HCError('missing', {'kind': 'not_found'})
            return await self.transport(*args)
        self.events.transport = transport
        self.flush()
        self.assertFalse(self.sent)
        for path in self.events.missing_since:
            self.events.missing_since[path] -= 16
        self.flush()
        self.assertEqual(len(self.sent), 1)
        self.assertIn('quiet; out', self.sent[0][-2])
        self.assertIn('normal; out', self.sent[0][-2])
        self.assertFalse(list(self.inbox.glob('*.json')))
