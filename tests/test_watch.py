"""Runtime Herdr wire events, prompt ownership and watcher lifecycle."""
import asyncio
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import unittest
from unittest import mock

import test_cw
from cwlib import cli, core, herdr, launch as launcher, records, watch


class WatchTests(unittest.IsolatedAsyncioTestCase):
    for helper in ('cw', 'configure', 'calls', 'clear_calls', 'install', 'new'):
        locals()[helper] = getattr(test_cw.CWTests, helper)

    def setUp(self):
        scratch = test_cw.SCRATCH / 'approval-watch'
        scratch.mkdir(parents=True, exist_ok=True)
        with mock.patch.object(test_cw, 'SCRATCH', scratch):
            test_cw.CWTests.setUp(self)
        self.install()

        self.path = self.new()
        self.identity = f'{test_cw.DAY}/work'
        self.change(terminal='sample (t8)', status='running')
        self.address = self.root / 'cowork/coordinator.addr'
        self.address.write_text('* t1 coordinator\n')
        self.watcher = watch.WatchEvents(self.root, False)
        self.screen = (test_cw.SCREENS / 'agy-cw-permission.txt').read_text()
        self.after_navigation = self.screen.replace('> 1.', '  1.').replace('  2.', '> 2.')
        self.command = self.screen.split('Requesting permission for:\n')[1].splitlines()[0].strip()
        self.status = dict(app='antigravity', state='blocked', kind='permission', msg='Approve Bash: ' + self.command)
        self.live = dict(state='live', address='t8', name='sample', cwd=str(self.root), parent=None, status=self.status)
        self.requests = []
        self.seq = 100
        self.send = None

    def change(self, **values):
        self.path.write_text(records.edit_header(self.path.read_text(), values, self.path))

    async def call(self, verb, tid, *args, **kwargs):
        self.requests.append((verb, tid, *args))
        if verb == 'read':
            return self.screen
        if verb == 'keys' and 'enter' not in args:
            self.screen = self.after_navigation
        if verb == 'send' and self.send:
            return await self.send()
        return dict(self.live)

    def event(self, kind, **data):
        self.seq += 1
        self.watcher.receive(dict(method='event', params=dict(seq=self.seq, terminal='t8', type=kind, data=data)))

    def snapshot(self, method=None):
        snap = dict(seq=self.seq, terminals=[self.live])
        self.watcher.receive(dict(method=method, params=snap) if method else snap)

    async def tick(self, rounds=8):
        # Yield to queued handlers, including the simulated settle/retry timers.
        for _ in range(rounds):
            await self.real_sleep(0)

    async def asyncSetUp(self):
        self.real_sleep = asyncio.sleep
        patch = mock.patch.object(watch, 'watch_hc', side_effect=self.call)
        patch.start()
        self.addCleanup(patch.stop)
        async def fast_sleep(delay):
            await self.real_sleep(0)
        patch = mock.patch.object(asyncio, 'sleep', side_effect=fast_sleep)
        patch.start()
        self.addCleanup(patch.stop)

    async def asyncTearDown(self):
        jobs = list(self.watcher.jobs)
        for job in jobs:
            job.cancel()
        await asyncio.gather(*jobs, return_exceptions=True)

    def verbs(self, verb):
        return [call for call in self.requests if call[0] == verb]

    async def test_snapshot_noise_missed_reconnect_and_rearm(self):
        self.watcher.notify_only = True
        self.snapshot()
        await self.tick()
        self.assertEqual(len(self.verbs('send')), 1)
        self.assertIn(self.identity, self.verbs('send')[0][2])
        with mock.patch.object(records, 'task_paths', side_effect=AssertionError):
            for _ in range(80):
                self.event('title', title='spinner')
            self.watcher.receive(dict(method='heartbeat', params={}))
            self.snapshot('missed')
            self.watcher.receive(dict(method='event', params=dict(seq=self.seq, type='status', terminal='t8',
                                                                  data=dict(status=dict(state='working')))))
            self.event('status', status=self.status)
            self.snapshot()
            await self.tick()
        self.assertEqual(len(self.verbs('get')), 1)
        self.event('status', status=dict(state='working'))
        self.event('status', status=self.status)
        await self.tick()
        self.assertEqual(len(self.verbs('send')), 2)
        self.assertFalse(self.verbs('keys') or self.verbs('read'))

    async def test_transient_and_startup_window(self):
        self.snapshot()
        self.event('status', status=dict(state='working'))
        await self.tick()
        self.assertFalse(self.requests)
        with watch.watch_lease(watch.startup_marker(self.root, 'sample'), 'busy'):
            self.event('status', status=self.status)
            await self.tick()
            self.assertFalse(self.requests)
            self.event('status', status=None)
        await self.tick()
        self.assertFalse(self.requests)

    async def test_exact_answer_once_rechecks_and_leaves_record_untouched(self):
        before = self.path.read_bytes()
        self.snapshot()
        await self.tick()
        self.snapshot('missed')
        await self.tick()
        self.assertEqual(self.verbs('keys'), [('keys', 't8', 'down', '--json'), ('keys', 't8', 'enter', '--json')])
        self.assertEqual([c[0] for c in self.requests[:7]], ['get', 'read', 'get', 'keys', 'read', 'get', 'keys'])
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(len(self.verbs('send')), 1)  # The fake did not dismiss the dialog.

    async def test_navigation_must_highlight_session_allow_on_the_same_prompt(self):
        initial = self.screen
        for label, changed in [
                ('unchanged', initial),
                ('persist', initial.replace('> 1.', '  1.').replace('  3.', '> 3.')),
                ('different command', self.after_navigation.replace(self.command, 'cowork/cw status')),
                ('different menu', self.after_navigation.replace('No, cancel', 'Confirm'))]:
            with self.subTest(label=label):
                self.watcher.forget('t8')
                self.requests.clear()
                self.screen = initial
                self.after_navigation = changed
                self.snapshot()
                await self.tick()
                self.assertEqual(self.verbs('keys'), [('keys', 't8', 'down', '--json')])
                self.assertEqual(len(self.verbs('read')), 2)
                self.assertEqual([c[1] for c in self.verbs('send')], ['t1'])

    async def test_selected_option_needs_a_current_blocked_permission_before_enter(self):
        async def replace_status(verb, *args, **kwargs):
            result = await self.call(verb, *args, **kwargs)
            if verb == 'read' and len(self.verbs('read')) == 2:
                self.live['status'] = {**self.status, 'msg': 'Approve Bash: date'}
            return result
        with mock.patch.object(watch, 'watch_hc', side_effect=replace_status):
            self.snapshot()
            await self.tick()
        self.assertEqual(self.verbs('keys'), [('keys', 't8', 'down', '--json')])
        self.assertEqual(len(self.verbs('send')), 1)

    async def test_prompt_dismissed_during_navigation_drops_the_note(self):
        self.after_navigation = ''
        async def dismiss(verb, *args, **kwargs):
            result = await self.call(verb, *args, **kwargs)
            if verb == 'keys':
                self.live['status'] = dict(state='working')
            return result

        with mock.patch.object(watch, 'watch_hc', side_effect=dismiss):
            self.snapshot()
            await self.tick()
        self.assertEqual(self.verbs('keys'), [('keys', 't8', 'down', '--json')])
        self.assertFalse(self.verbs('send'))

    async def test_working_on_final_recheck_never_presses_keys(self):
        async def change_at_read(verb, *args, **kwargs):
            result = await self.call(verb, *args, **kwargs)
            if verb == 'read':
                self.live['status'] = dict(state='working', app='antigravity')
            return result
        with mock.patch.object(watch, 'watch_hc', side_effect=change_at_read):
            self.snapshot()
            await self.tick()
        self.assertFalse(self.verbs('keys') or self.verbs('send'))

    async def test_new_permission_at_final_recheck_still_notifies(self):
        async def replace_prompt(verb, *args, **kwargs):
            result = await self.call(verb, *args, **kwargs)
            if verb == 'read':
                self.live['status'] = {**self.status, 'msg': 'Approve Bash: date'}
            return result

        with mock.patch.object(watch, 'watch_hc', side_effect=replace_prompt):
            self.snapshot()
            await self.tick()
        self.assertFalse(self.verbs('keys'))
        self.assertEqual(len(self.verbs('send')), 1)

    async def test_terminal_name_and_identity_must_match_record(self):
        self.watcher.notify_only = True
        self.change(terminal='previous (t8)')
        self.snapshot()
        await self.tick()
        self.assertFalse(self.verbs('send'))
        self.watcher.forget('t8')
        self.watcher.refresh_after = 0
        self.change(terminal='sample')
        self.snapshot()
        await self.tick()
        self.assertEqual(len(self.verbs('send')), 1)

    async def test_timeout_retries_using_current_project_address(self):
        self.watcher.notify_only = True
        async def delivery():
            if len(self.verbs('send')) == 1:
                self.address.write_text('* t9 successor\n')
                raise asyncio.TimeoutError
        self.send = delivery
        self.snapshot()
        await self.tick()
        self.assertEqual([c[1] for c in self.verbs('send')], ['t1', 't9'])

    async def test_other_dialogs_and_foreign_cwd_notify(self):
        for file in ('agy-hc-send-permission.txt', 'codex-trust.txt', 'agy-cw-permission.txt'):
            self.screen = (test_cw.SCREENS / file).read_text()
            self.live['cwd'] = str(self.work)
            self.event('status', status=None)
            self.snapshot()
            await self.tick()
        self.assertFalse(self.verbs('keys'))
        self.assertEqual(len(self.verbs('send')), 3)

    def test_reject_partial_menu_or_shell_expression(self):
        self.assertTrue(watch.runtime_cw_keys(self.root, self.screen, self.status))
        for value in ['cowork/cw status | cat', 'cowork/cw status; pwd', 'cowork/cw status $(pwd)',
                      'cowork/cw status &', 'cowork/cw status\nsecond', 'cowork/cw status # text']:
            with self.subTest(value=value):
                changed = self.screen.replace(self.command, value)
                self.assertIsNone(watch.runtime_cw_keys(self.root, changed, dict(msg='Approve Bash: ' + value)))
        self.assertIsNone(watch.runtime_cw_keys(self.root, self.screen, dict(msg='Approve Bash: date')))
        self.assertIsNone(watch.runtime_cw_keys(self.root, self.screen.replace('No, cancel', 'Confirm'), self.status))

    async def test_exit_race_unread_report_crash_and_error(self):
        self.snapshot()
        self.event('finished', reason='killed')
        await self.tick()
        self.assertFalse(self.requests)
        original = self.path.read_text()
        self.live.update(state='finished', status=None, reason='exited')
        self.path.write_text(records.state_append(original, 'REPORT (delivered): ready; evidence'))
        self.snapshot()
        await self.tick()
        self.assertFalse(self.verbs('send'))
        self.watcher.forget('t8')
        self.path.write_text(original)
        self.snapshot()
        self.change(status='closed')
        await self.tick()
        self.assertFalse(self.verbs('send'))
        self.change(status='running')
        self.watcher.forget('t8')
        self.snapshot()
        await self.tick()
        self.assertIn('exited', self.verbs('send')[0][2])
        self.live.update(state='live', status=dict(state='error'))
        self.snapshot()
        await self.tick()
        self.assertIn('error', self.verbs('send')[1][2])

    async def test_parent_suppression_handover_and_excluded_seats(self):
        self.watcher.notify_only = True
        self.live['parent'] = 't1'
        self.change(seat='advisor')
        self.snapshot()
        await self.tick()
        self.assertFalse(self.requests)
        self.address.write_text('* t2 successor\n')
        await self.tick()
        self.assertEqual([r[1] for r in self.verbs('send')], ['t2'])
        for seat in ('coordinator', 'coordinator-alt', 'discussion', 'research', 'worker-heavy'):
            self.watcher.forget('t8')
            self.change(seat=seat)
            if seat == 'worker-heavy':
                self.address.write_text('* t8 owner\n')
            self.snapshot()
            await self.tick()
        self.assertEqual(len(self.verbs('send')), 1)
        self.watcher.receive(dict(seq=self.seq, terminals=[{**self.live, 'address':'t99'}]))
        await self.tick()
        self.assertEqual(len(self.verbs('get')), 1)

    async def test_research_exit_and_error_do_not_notify(self):
        self.change(seat='research')
        for changes in (dict(state='finished', reason='exited', status=None),
                        dict(state='live', status=dict(state='error'))):
            with self.subTest(changes=changes):
                self.watcher.forget('t8')
                self.live.update(changes)
                self.snapshot()
                await self.tick()
                self.assertFalse(self.requests)

    async def test_retry_reroutes_and_unblock_cancels_pending_send(self):
        self.watcher.notify_only = True
        self.address.write_text('* - -\n')
        self.snapshot()
        await self.tick()
        self.assertFalse(self.requests)
        self.address.write_text('* t1 coordinator\n')
        held = asyncio.Event()
        async def delivery():
            if len(self.verbs('send')) == 1:
                self.address.write_text('* t2 successor\n')
                raise core.CWError('hc send failed (9): blocked')
            await held.wait()
        self.send = delivery
        await self.tick()
        self.assertEqual([r[1] for r in self.verbs('send')], ['t1','t2'])
        pending = self.watcher.episodes['t8'][1]
        self.event('status', status=dict(state='working'))
        await self.tick()
        self.assertTrue(pending.cancelled())
        self.assertTrue(all('--force' not in c for c in self.requests))

    def test_start_stop_identity_and_status(self):
        path = self.root / 'cowork/.watch.lock'
        self.assertFalse(path.exists())
        self.assertNotIn('watcher:', self.cw('status').stdout)
        self.assertFalse(self.calls())
        launch_calls = []
        argv = watch.watcher_command(self.root, False)
        name = test_cw.DAY + '-cowork-watch-2'
        info = dict(tid='t22', managed='nonce', name=name, created_ms=22, argv=argv)
        def hc(verb, *args, **kwargs):
            launch_calls.append((verb, *args))
            if verb == 'ls':
                return [{'name':test_cw.DAY+'-cowork-watch','state':'live'}]
            if verb == 'run':
                handle = guard2.__enter__()
                json.dump(info, handle)
                handle.flush()
                return {'address':'t22'}
            if verb == 'get':
                return dict(address='t22', state='live', cwd=str(self.root), name=name, created_ms=22,
                            argv=argv, labels={'cowork.watch': label[0]})
            if verb == 'kill':
                guard2.__exit__(None,None,None)
            return {}
        label = ['wrong']
        guard2 = watch.watch_lease(path, 'busy')
        with mock.patch.dict(os.environ, HC_TERMINAL_ID='t1'), mock.patch.object(herdr, 'hc', side_effect=hc):
            watch.manage_watch(self.root,'start',caller_info={'labels':{'herdr.space':'space-a'}})
            watch.manage_watch(self.root,'start')
            launched = [c for c in launch_calls if c[0]=='run']
            self.assertEqual(len(launched),1)
            self.assertIn(name, launched[0])
            self.assertIn('--no-parent', launched[0])
            self.assertIn('herdr.space=space-a', launched[0])
            self.assertNotIn('--keep', launched[0])
            self.assertIn('watcher: running', self.cw('status').stdout)
            with self.assertRaisesRegex(core.CWError, 'already holds'):
                asyncio.run(watch.watch_foreground(self.root, True))
            with self.assertRaisesRegex(core.CWError, 'identity changed'):
                watch.manage_watch(self.root,'stop')
            self.assertFalse([c for c in launch_calls if c[0]=='kill'])
            label[0]='nonce'
            watch.manage_watch(self.root,'stop')
        self.assertEqual([c[0] for c in launch_calls[-2:]], ['kill','rm'])
        self.assertFalse(path.exists())
        path.write_text('{}')
        self.assertIn('watcher: stopped', self.cw('status').stdout)
        watch.manage_watch(self.root,'stop')
        self.assertFalse(path.exists())

    def test_foreground_lock_refuses_linked_files(self):
        path = self.root / 'cowork/.watch.lock'
        sentinel = self.work / 'existing'
        sentinel.write_text('preserve')
        for link in (lambda: path.symlink_to(sentinel), lambda: os.link(sentinel, path)):
            link()
            try:
                self.cw('watch', '--notify-only', code=1)
                self.assertEqual(sentinel.read_text(), 'preserve')
            finally:
                path.unlink()

    def test_real_process_stream_reconnect_and_clean_shutdown(self):
        fake = self.work/'fake-bin/hc'
        fake.write_text("""#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path
calls = Path(os.environ['FAKE_LOG'])
with calls.open('a') as out:
    out.write(json.dumps(sys.argv[1:]) + '\\n')
if sys.argv[1:] != ['events','--json']:
    raise SystemExit(2)
print(json.dumps(dict(seq=10,terminals=[])),flush=True)
if len(calls.read_text().splitlines()) > 1:
    print(json.dumps(dict(method='heartbeat',params=dict(seq=10))),flush=True)
    time.sleep(30)
""")
        proc = subprocess.Popen([sys.executable,str(test_cw.CW),'--root',str(self.root),'watch','--notify-only'],
                                env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            deadline=time.monotonic()+6
            while len(self.calls()) < 2 and time.monotonic()<deadline:
                time.sleep(0.05)
            self.assertEqual(self.calls(),[['events','--json']]*2)
        finally:
            proc.send_signal(signal.SIGTERM)
            out, err = proc.communicate(timeout=4)
        self.assertEqual(proc.returncode,0,err)
        self.assertIn('heartbeat',out)
        self.assertIn('reconnecting',out)
        self.assertFalse((self.root/'cowork/.watch.lock').exists())

    def test_auto_start_only_after_successful_live_start(self):
        with mock.patch.dict(os.environ, HC_TERMINAL_ID='t1', COWORK_NO_WATCH='0'), \
                mock.patch.object(watch,'manage_watch') as start_watch, \
                mock.patch.object(launcher,'launch_task',return_value='t8') as launch:
            args = cli.parser().parse_args(['start', str(self.path)])
            launcher.start(self.root,args)
            start_watch.assert_called_once()
            start_watch.reset_mock()
            args.print=True
            launcher.start(self.root,args)
            args.print=False
            launch.side_effect=core.CWError('launch failed')
            with self.assertRaisesRegex(core.CWError,'launch failed'):
                launcher.start(self.root,args)
            with mock.patch.dict(os.environ, HC_TERMINAL_ID=''):
                launcher.start(self.root,args)
            start_watch.assert_not_called()
