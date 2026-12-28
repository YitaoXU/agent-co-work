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
from cwlib import cli, core, herdr, launch as launcher, monitor, records, watch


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
        if verb == 'get' and tid != 't8':
            return dict(state='live', address=tid)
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

    async def tick(self, rounds=20):
        # Yield to queued handlers, including the simulated settle/retry timers.
        for _ in range(rounds):
            await self.real_sleep(0)

    async def asyncSetUp(self):
        self.real_sleep = asyncio.sleep
        patch = mock.patch.object(watch, 'watch_hc', side_effect=self.call)
        patch.start()
        self.addCleanup(patch.stop)
        self.delays = []
        async def fast_sleep(delay):
            if delay:
                self.delays.append(delay)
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

    async def test_busy_destination_defers_blocked_and_rechecks_after_settle(self):
        self.watcher.notify_only = True
        state = 'working'
        async def transport(verb, tid, *args, **kwargs):
            if verb == 'get' and tid == 't1':
                return dict(state='live', status=dict(state=state))
            return await self.call(verb, tid, *args, **kwargs)
        watch.watch_hc.side_effect = transport
        self.snapshot()
        await self.tick()
        self.assertFalse(self.verbs('send'))
        self.assertEqual(len(self.verbs('read')), 1)
        # The event stream missed this unblock.
        self.live['status'] = dict(state='idle')
        state = 'done'
        await self.tick()
        self.watcher.idle_since['t1'] -= 3
        await self.tick()
        self.assertFalse(self.verbs('send'))
        self.assertFalse(self.watcher.jobs)

    async def test_working_coordinator_defers_idle_error_finished_and_lock(self):
        state = 'working'
        async def transport(verb, tid, *args, **kwargs):
            if verb == 'get' and tid == 't1':
                return dict(state='live', status=dict(state=state))
            return await self.call(verb, tid, *args, **kwargs)
        watch.watch_hc.side_effect = transport
        for reason in ('idle', 'error', 'finished'):
            self.watcher.forget('t8')
            self.live.update(state='finished' if reason == 'finished' else 'live', status=dict(state=reason))
            if reason == 'idle':
                self.turn('idle')
            else:
                self.snapshot()
            await self.tick()
            self.assertFalse(self.verbs('send'))
        folder = self.root / 'cowork/locks'
        folder.mkdir(exist_ok=True)
        (folder / 'gpu').write_text(f'{self.identity}\tstart\t-\t-\n')
        self.watcher.idle_since['t8'] = time.monotonic() - 601
        await self.watcher.check_locks()
        self.assertFalse(self.verbs('send') or self.watcher.lock_alerted)
        state = 'idle'
        await self.tick()
        self.watcher.idle_since['t1'] -= 3
        self.watcher.locks_due = 0
        await self.watcher.check_locks()
        await self.tick()
        self.assertTrue(self.watcher.lock_alerted)
        self.assertTrue(all(call[1:4] == ('--if', 'idle', 't1') for call in self.verbs('send')))
        self.assertIn('exited', str(self.verbs('send')))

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
        self.assertEqual(sum(r[1] == 't8' for r in self.verbs('get')), 3)  # One coalesced reinspection of the blocked snapshot.
        self.event('status', status=dict(state='working'))
        self.event('status', status=self.status)
        await self.tick()
        self.assertEqual(len(self.verbs('send')), 1)
        self.screen += '\nNew prompt'
        self.event('status', status=None)
        self.event('status', status=self.status)
        await self.tick()
        self.assertEqual(len(self.verbs('send')), 2)
        self.assertEqual(self.verbs('read'), [('read', 't8', '--lines', '0')] * 6)
        self.assertFalse(self.verbs('keys'))

    async def test_continuous_blocked_reconciles_handover_status_and_screen(self):
        self.live['status'] = dict(state='blocked', app='codex', kind='permission', msg='A')
        self.screen = 'First prompt'
        self.snapshot()
        await self.tick()
        self.assertTrue(self.watcher.episodes['t8'][1].done())
        self.address.write_text('* t2 successor\n')
        self.snapshot('missed')
        await self.tick()
        self.assertEqual([s[1] for s in self.verbs('send')], ['t1', 't2'])
        self.live['status'] = dict(self.live['status'], msg='B')
        self.event('status', status=self.live['status'])
        await self.tick()
        self.assertEqual(len(self.verbs('send')), 3)
        self.screen = 'Second prompt'
        self.event('status', status=self.live['status'])
        await self.tick()
        self.snapshot('missed')
        await self.tick()
        self.assertEqual([s[1] for s in self.verbs('send')], ['t1', 't2', 't2', 't2'])
        self.assertFalse(self.verbs('keys'))

    async def test_batch_caches_current_prompt_and_coalesces_blocked_events(self):
        self.live['status'] = dict(state='blocked', app='codex', msg='A')
        self.screen = 'A'
        self.snapshot()
        await self.tick(2)
        self.assertIn('t1', self.watcher.blocked_batches)
        job = self.watcher.episodes['t8'][1]
        self.live['status'] = dict(self.live['status'], msg='B')
        self.screen = 'B'
        for _ in range(10):
            self.event('status', status=self.live['status'])
            self.assertIs(self.watcher.episodes['t8'][1], job)
        await self.tick()
        self.assertEqual(self.watcher.blocked_alerted['t8'], ('t1', watch.blocked_fingerprint(self.live['status'], 'B')))
        self.event('status', status=None)
        self.snapshot()
        await self.tick()
        self.assertEqual(len(self.verbs('send')), 1)
        # Even without a status event, a changed screen must be read again at flush.
        self.screen = 'C'
        self.snapshot()
        await self.tick(2)
        self.screen = 'D'
        await self.tick()
        self.assertEqual(self.watcher.blocked_alerted['t8'], ('t1', watch.blocked_fingerprint(self.live['status'], 'D')))
        self.snapshot()
        await self.tick()
        self.assertEqual(len(self.verbs('send')), 2)

    async def test_continuous_blocked_update_during_send_is_not_lost(self):
        self.live['status'] = dict(state='blocked', app='codex', msg='Approve?')
        self.screen = 'A'
        async def change_during_send():
            if len(self.verbs('send')) == 1:
                self.screen = 'B'
                self.event('status', status=self.live['status'])
        self.send = change_during_send
        self.snapshot()
        await self.tick()
        self.assertEqual(len(self.verbs('send')), 2)
        self.assertEqual(self.watcher.blocked_alerted['t8'], ('t1', watch.blocked_fingerprint(self.live['status'], 'B')))

    async def test_duration_arguments_are_evidence_but_elapsed_ui_is_not(self):
        self.live['status'] = dict(state='blocked', app='codex', kind='permission', msg='Approve?')
        for count, duration in enumerate(('1m', '10m', '1h', '1:00', '2:00'), 1):
            command = f'Run command?\ncowork/cw monitor add work.md --every {duration}'
            self.screen = command + '\n⠋ 2m 3s ━━━━━\nWorking (2m 3s · esc to interrupt) · 2:03'
            self.event('status', status=dict(state='working'))
            self.snapshot()
            await self.tick()
            self.assertEqual(len(self.verbs('send')), count)
            self.screen = command + '\n⠧ 4m 4s ───────\nWorking (4m 4s · esc to interrupt) · 4:04'
            self.snapshot('missed')
            await self.tick()
            self.assertEqual(len(self.verbs('send')), count)

    def test_timer_normalization_requires_a_complete_ui_line(self):
        for pattern in ('⠋ ({})', '• Working ({} · esc to interrupt)', '⠧ Thinking… ({})',
                        'Running ({})', '│ {} │'):
            with self.subTest(pattern=pattern):
                self.assertEqual(watch.prompt_line(pattern.format('1m')), watch.prompt_line(pattern.format('10m')))
                quoted = "echo '" + pattern.format('1m') + "'"
                self.assertEqual(watch.prompt_line(quoted), quoted)

    async def test_quoted_path_durations_survive_elapsed_ui_normalization(self):
        self.watcher.notify_only = True
        self.live['status'] = dict(state='blocked', app='codex', kind='permission', msg='Approve?')
        for command, expected in (("cat 'logs/run({}).txt'", 3),
                                  ("cowork/cw report 'completed; output/run({}).md'", 3),
                                  ("cat 'logs/run(1m).txt'", 1)):
            with self.subTest(command=command):
                self.watcher.forget('t8')
                self.requests.clear()
                for n, duration in enumerate(('1m', '10m', '1h'), 1):
                    self.screen = (f'Run command?\n{command.format(duration)}\n'
                                   f'Working ({n}m 2s · esc to interrupt)')
                    self.event('status', status=dict(state='working'))
                    self.snapshot()
                    await self.tick()
                self.assertEqual(len(self.verbs('send')), expected)
                self.assertFalse(self.verbs('keys'))

    async def test_blocked_redraw_dedup_rearms_for_new_status_destination_and_turn(self):
        self.live['status'] = dict(state='blocked', app='codex', kind='permission', msg='Approve?')
        self.screen = 'old\n' + 'context\n' * 23 + '\x1b[31m⠋ 2m 4s 2:04 ─────\x1b[0m\nRun job?'
        self.snapshot()
        await self.tick()
        self.screen = 'other\n' + 'context\n\n' * 23 + '⠙ 3m 3:00 ━━━━━━━\nRun job?'
        for flap in (None, dict(state='working')):
            self.event('status', status=flap)
            self.snapshot()
            await self.tick()
        self.assertEqual(len(self.verbs('send')), 1)
        self.live['status']['msg'] = 'Grant access?'
        self.event('status', status=None)
        self.snapshot()
        await self.tick()
        self.address.write_text('* t2 successor\n')
        self.event('status', status=None)
        self.snapshot()
        await self.tick()
        self.assertEqual([s[1] for s in self.verbs('send')], ['t1', 't1', 't2'])
        for end in ('idle', 'done', 'error', 'finished', 'removed'):
            if end in ('finished', 'removed'):
                self.event(end)
            else:
                self.event('status', status=dict(state=end))
            self.assertNotIn('t8', self.watcher.blocked_alerted)
            self.snapshot()
            await self.tick()
            self.assertIn('t8', self.watcher.blocked_alerted)
        self.assertEqual(len(self.verbs('send')), 8)
        self.assertFalse(self.verbs('keys'))

    async def blocked_pair(self):
        self.watcher.notify_only = True
        other = self.path.with_name('other.md')
        body = records.new_text('other', 'task', '-', 'worker-heavy')
        other.write_text(records.edit_header(body, dict(terminal='other (t9)', status='running')))
        pair = {'t9': dict(self.live, address='t9', name='other'), 't8': self.live}
        async def call(verb, tid, *args, **kwargs):
            result = await self.call(verb, tid, *args, **kwargs)
            return dict(pair[tid]) if verb == 'get' and tid in pair else result
        watch.watch_hc.side_effect = call
        self.watcher.receive(dict(seq=self.seq, terminals=list(pair.values())))
        await self.tick(2)
        self.assertIn('t1', self.watcher.blocked_batches)
        return pair

    async def test_blocked_batch_sorted_and_recorded_only_after_success(self):
        await self.blocked_pair()
        async def fail_once():
            self.assertFalse(self.watcher.blocked_alerted)
            if len(self.verbs('send')) == 1:
                raise asyncio.TimeoutError
        self.send = fail_once
        await self.tick()
        note = (f'[cw watch] 2 seats blocked on prompts: t8 ({self.identity}), t9 ({test_cw.DAY}/other); '
                'hc read each and answer per skill cowork.')
        self.assertEqual(self.verbs('send'), [('send', 't1', note, '--json')] * 2)
        self.assertEqual(set(self.watcher.blocked_alerted), {'t8', 't9'})
        self.assertFalse(self.watcher.blocked_batches)

    async def test_partial_unblock_preserves_single_message(self):
        await self.blocked_pair()
        self.event('status', status=dict(state='working'))
        await self.tick()
        note = (f'[cw watch] t9 ({test_cw.DAY}/other) is blocked on a prompt; '
                'hc read t9 and answer per skill cowork.')
        self.assertEqual(self.verbs('send'), [('send', 't1', note, '--json')])
        self.assertEqual(set(self.watcher.blocked_alerted), {'t9'})

    async def test_batch_rechecks_live_status_and_ownership_without_events(self):
        pair = await self.blocked_pair()
        pair['t9']['status'] = dict(state='working')
        self.change(seat='discussion')
        await self.tick()
        self.assertFalse(self.verbs('send') or self.watcher.blocked_alerted)
        self.assertEqual([r[1] for r in self.verbs('get')].count('t9'), 2)

    async def test_mid_batch_handover_reroutes(self):
        await self.blocked_pair()
        self.address.write_text('* t2 successor\n')
        await self.tick()
        self.assertEqual([s[1] for s in self.verbs('send')], ['t2'])
        self.assertIn('2 seats blocked', self.verbs('send')[0][2])
        self.assertEqual(self.delays.count(3.0), 2)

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

    async def test_permission_rechecks_open_record_before_each_key_batch(self):
        self.live.update(parent='t1', notify=False)
        self.change(seat='advisor')
        original, initial = self.path.read_text(), self.screen
        for close_at, expected in ((None, ['down', 'enter']), (1, []), (2, ['down'])):
            with self.subTest(close_at=close_at):
                self.watcher.forget('t8')
                self.path.write_text(original)
                self.screen = initial
                self.requests.clear()

                async def during_read(verb, *args, **kwargs):
                    result = await self.call(verb, *args, **kwargs)
                    if verb == 'read' and len(self.verbs('read')) == close_at:
                        self.cw('set', self.path, 'status=closed', '--keep-terminal', '--ack', live=True)
                    return result

                with mock.patch.object(watch, 'watch_hc', side_effect=during_read):
                    self.snapshot()
                    await self.tick()
                self.assertEqual([call[2] for call in self.verbs('keys')], expected)
                self.assertEqual(len(self.verbs('send')), int(close_at is None))
                self.assertEqual(records.load_task(self.root, self.path)[2]['status'],
                                 'closed' if close_at else 'running')

    async def test_permission_rechecks_ownership_and_parent_at_final_get(self):
        self.change(seat='advisor')
        original, initial = self.path.read_text(), self.screen
        for change in ('owner', 'seat', 'handover', 'notify'):
            with self.subTest(change=change):
                self.watcher.forget('t8')
                self.path.write_text(original)
                self.screen = initial
                self.address.write_text('* t1 coordinator\n')
                self.requests.clear()
                self.live.update(parent='t2' if change == 'handover' else 't1', notify=change == 'handover')

                async def during_get(verb, *args, **kwargs):
                    result = await self.call(verb, *args, **kwargs)
                    if verb == 'get' and sum(r[1] == 't8' for r in self.verbs('get')) == 2:
                        if change == 'owner':
                            self.change(terminal='other (t9)')
                        elif change == 'seat':
                            self.change(seat='discussion')
                        elif change == 'handover':
                            self.address.write_text('* t2 successor\n')
                        else:
                            self.event('status', notify=True)
                    return result

                with mock.patch.object(watch, 'watch_hc', side_effect=during_get):
                    self.snapshot()
                    await self.tick()
                    self.assertEqual(sum(r[1] == 't8' for r in self.verbs('get')), 2)
                    self.assertFalse(self.verbs('keys') or self.verbs('send'))
                    if change in ('handover', 'notify'):
                        self.address.write_text('* t3 successor\n')
                        await self.tick()
                        self.assertEqual([c[1] for c in self.verbs('send')], ['t3'])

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
                self.assertEqual(len(self.verbs('read')), 3)  # Includes the batch's prompt refresh.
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
        self.assertFalse(self.verbs('read'))

    async def test_parent_suppression_handover_and_excluded_seats(self):
        self.watcher.notify_only = True
        self.live.update(parent='t1', notify=True)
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
        self.assertEqual(sum(r[1] == 't8' for r in self.verbs('get')), 2)

    async def test_no_notify_and_legacy_parent_fallback_for_partial_events(self):
        self.watcher.notify_only = True
        self.change(seat='advisor')
        self.live['parent'] = 't1'
        for event, live, expected in ((False, None, 1), (None, False, 1), (False, True, 1),
                                      (None, True, 0), (None, None, 0), (True, False, 0)):
            with self.subTest(event=event, live=live):
                self.watcher.forget('t8')
                self.requests.clear()
                self.live.pop('notify', None)
                if live is not None:
                    self.live['notify'] = live
                fields = {} if event is None else {'notify': event}
                self.event('created', parent='t1', name='sample', **fields)
                self.event('status', status=self.status)
                await self.tick()
                self.assertEqual(len(self.verbs('send')), expected)
                self.assertEqual(bool(self.verbs('get')), event is not True)
        self.watcher.forget('t8')
        self.live.update(notify=False)
        self.snapshot()
        await self.tick()
        self.assertEqual([call[1] for call in self.verbs('send')], ['t1'])

    async def test_debounce_durations_and_interleaved_report_or_work(self):
        self.watcher.notify_only = True
        self.snapshot()
        await self.tick()
        self.assertEqual(self.delays, [2.5, 3.0])
        self.live['status'] = dict(state='error')
        self.snapshot()
        await self.tick()
        self.live.update(state='finished', reason='exited', status=None)
        self.snapshot()
        await self.tick()
        self.assertEqual(self.delays, [2.5, 3.0, 1.5, 1.5])
        self.requests.clear()
        self.live.update(state='live', status=dict(state='done'))
        for state in ('idle', 'done'):
            self.turn(state)
            await self.tick(1)
            self.assertEqual(self.delays[-1], 12.0)
            if state == 'idle':
                self.event('status', status=dict(state='working'))
            else:
                self.receipt('REPORT (delivered): during debounce; log', 'delivered')
            await self.tick()
            self.assertFalse(self.verbs('send'))
        self.assertEqual(self.delays.count(12.0), 2)

    async def test_idle_probe_rechecks_latest_report_ownership_monitor_and_destination(self):
        self.live['status'] = dict(state='done')
        original = self.path.read_text()
        for change in ('report', 'owner', 'monitor', 'handover', 'fyi'):
            with self.subTest(change=change):
                self.watcher.forget('t8')
                self.path.write_text(original)
                self.address.write_text('* t1 coordinator\n')
                self.requests.clear()
                async def during_probe(verb, *args, **kwargs):
                    result = await self.call(verb, *args, **kwargs)
                    if verb == 'get' and len(self.verbs('get')) == 1:
                        if change == 'report':
                            self.receipt('REPORT (delivered): completed; log', 'delivered')
                            self.receipt('REPORT (read): completed; log', 'read')
                        elif change == 'owner':
                            self.change(terminal='other (t9)')
                        elif change == 'monitor':
                            self.install_monitor()
                        elif change == 'handover':
                            self.address.write_text('* t2 successor\n')
                        else:
                            self.receipt('REPORT (fyi): new; log', 'fyi')
                    return result
                with mock.patch.object(watch, 'watch_hc', side_effect=during_probe):
                    self.turn()
                    await self.tick(12)
                self.assertEqual(self.verbs('get')[0][1], 't8')
                self.assertFalse(self.verbs('read'))
                if change == 'handover':
                    self.assertEqual([call[1] for call in self.verbs('send')], ['t2'])
                elif change == 'fyi':
                    self.assertIn('(+1 FYI: new)', self.verbs('send')[0][2])
                    self.assertFalse(records.pending_fyi(self.path.read_text()))
                else:
                    self.assertFalse(self.verbs('send'))
                if change == 'monitor':
                    monitor.monitor_path(self.root, self.path).unlink()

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
        self.assertFalse(self.watcher.jobs or self.watcher.blocked_alerted)
        self.assertTrue(all('--force' not in c for c in self.requests))

    def turn(self, end='done'):
        self.event('status', status=dict(state='working'))
        self.event('status', status=dict(state=end))

    def receipt(self, line, outcome):
        self.path.write_text(records.receipt_append(self.path.read_text(), line, outcome))

    async def test_idle_carries_fyi_once_then_flags_turns_without_reports(self):
        self.live['status'] = dict(state='done')
        self.snapshot()
        await self.tick()
        self.assertFalse(self.requests)  # Idle at startup: no working -> idle transition seen.
        self.receipt('REPORT (fyi): submitted; a', 'fyi')
        self.receipt('REPORT (fyi): endpoint ok; b', 'fyi')
        self.turn()
        await self.tick(12)
        self.assertEqual(self.verbs('send'), [('send', 't1', f'[cw watch] t8 ({self.identity}) idle '
                                               '(+2 FYI: submitted | endpoint ok)', '--json')])
        self.assertRegex(self.path.read_text(), r'- REPORT \(carried\): watcher idle note to t1 \[fyi<=2\] \[receipt: 3\]')
        self.assertEqual(records.pending_fyi(self.path.read_text()), [])
        self.assertEqual(records.unresolved_reports(self.path.read_text(), unread=True), set())
        self.event('status', status=dict(state='idle'))  # Same episode.
        await self.tick(12)
        self.assertEqual(len(self.verbs('send')), 1)
        self.turn()
        await self.tick(12)
        self.assertEqual(self.verbs('send')[1][2],
                         f'[cw watch] t8 ({self.identity}) idle without a report; hc read t8 and check its State.')
        # A turn that reported (already read), interrupted by a prompt, stays silent.
        self.event('status', status=dict(state='working'))
        self.receipt('REPORT (delivered): gate passed; out/g.md', 'delivered')
        self.receipt('REPORT (read): gate passed; out/g.md', 'read')
        self.event('status', status=dict(state='blocked'))
        self.turn()
        await self.tick(12)
        self.assertEqual(len(self.verbs('send')), 2)

    async def test_peer_handoff_keeps_coordinator_silent_at_idle(self):
        self.live['status'] = dict(state='done')
        self.snapshot()
        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t7)')
        worker = dict(COWORK_TASK=str(self.path), HC_TERMINAL_ID='t8')
        for state in ('idle', 'working'):
            with self.subTest(peer=state):
                self.event('status', status=dict(state='working'))
                self.configure(get={'t7': dict(status=dict(state=state))})
                text = f'handoff {state}; out'
                self.clear_calls()
                with watch.watch_lease(self.root / 'cowork/.watch.lock', 'busy') as guard:
                    json.dump(dict(idle_inbox=True, peer_alerts=True), guard)
                    guard.flush()
                    self.cw('report', '--to', 'peer', text, env=worker)
                sends = [c[-3:-1] for c in self.calls() if c[0] == 'send']
                if state == 'working':
                    self.assertFalse(sends)
                    self.assertIn(('peer', text), records.queued_reports(self.path.read_text()))
                    await self.watcher.flush_inbox()
                    self.assertEqual(self.verbs('send'), [('send', 't7', f'[work] {text}', '--json')])
                    self.requests.clear()
                else:
                    self.assertEqual(sends, [['t7', f'[work] {text}']])
                self.assertIn(f'REPORT to peer (t7) (delivered): {text}', self.path.read_text())
                self.cw('report', '--fyi', 'trailing; file', env=worker)
                # Clear the unread guard so the idle check must use the turn baseline.
                self.cw('ack', self.path)
                self.assertFalse(records.queued_reports(self.path.read_text()))
                self.assertFalse(records.unresolved_reports(self.path.read_text(), unread=True))
                self.event('status', status=dict(state='done'))
                await self.tick(12)
                self.assertFalse(self.verbs('send'))
                self.assertEqual([msg for _, msg in records.pending_fyi(self.path.read_text())],
                                 [f'[to peer] {text}', 'trailing; file'])
                self.clear_calls()
                self.cw('report', 'done; out', env=worker)
                self.assertEqual([c[-3:-1] for c in self.calls() if c[0] == 'send'],
                                 [['t1', f'[work] done; out (+2 FYI: [to peer] handoff {state} | trailing)']])
                self.assertFalse(records.pending_fyi(self.path.read_text()))

    async def test_audit_3_error_and_exit_notify_before_peer_queue_drains(self):
        self.receipt('REPORT to peer (t7) (queued): waiting; out [detail: ""]', 'queued')
        self.live.update(state='live', status=dict(state='error'))
        self.snapshot()
        await self.tick()
        self.live.update(state='finished', status=None, reason='exited')
        self.snapshot()
        await self.tick()
        self.assertEqual([c[1] for c in self.verbs('send')], ['t1', 't1'])
        self.assertIn('error', self.verbs('send')[0][2])
        self.assertIn('exited', self.verbs('send')[1][2])

    async def test_unacknowledged_peer_delivery_allows_later_worker_alerts(self):
        self.live['status'] = dict(state='done')
        self.snapshot()
        self.receipt('REPORT to peer (t7) (delivered): ready; out [detail: ""]', 'delivered')
        self.receipt('REPORT (fyi): [to peer] ready; out', 'fyi')
        self.turn()
        await self.tick(12)
        self.assertIn('idle', self.verbs('send')[0][2])
        self.live.update(state='live', status=dict(state='error'))
        self.snapshot()
        await self.tick()
        self.assertIn('error', self.verbs('send')[1][2])
        self.live.update(state='finished', status=None, reason='exited')
        self.snapshot()
        await self.tick()
        self.assertIn('exited', self.verbs('send')[2][2])
        self.assertEqual(records.unresolved_reports(self.path.read_text(), unread=True), {('peer', 'ready; out')})

    async def test_idle_after_standalone_fyi_still_notifies(self):
        self.live['status'] = dict(state='done')
        self.snapshot()
        worker = dict(COWORK_TASK=str(self.path), HC_TERMINAL_ID='t8')
        for summary in ('submitted', 'REPORT generated', 'LOCK gpu released'):
            with self.subTest(summary=summary):
                self.requests.clear()
                self.event('status', status=dict(state='working'))
                self.cw('report', '--fyi', f'{summary}; file', env=worker)
                self.event('status', status=dict(state='done'))
                await self.tick(12)
                self.assertEqual(self.verbs('send'), [('send', 't1', f'[cw watch] t8 ({self.identity}) idle '
                                                       f'(+1 FYI: {summary})', '--json')])
                self.assertFalse(records.pending_fyi(self.path.read_text()))

    def test_plain_reports_classifies_only_outer_timestamped_notice(self):
        plain = ['- REPORT (delivered): complete; out [receipt: 1]',
                 '- REPORT to peer (t7) (queued): done; out [detail: ""] [receipt: 2]',
                 '- REPORT to peer (skipped): unavailable; out', '- REPORT (undelivered): done; out',
                 '- LOCK gpu-1 released (forced); evidence', '- LOCK gpu expected release soon',
                 '- 15:41 REPORT (delivered): done; out', '- 2026-12-02 15:42: LOCK gpu released',
                 '- 2026-12-02T07:43:01+00:00: LOCK gpu expected release soon']
        other = ['- REPORT coverage pending', '- 12:00 REPORT coverage pending',
                 '- LOCK notes: expected behavior still under review', '- 12:45 LOCK notes: released build needs testing',
                 '- REPORT (pending): done', '- REPORT (queued) missing colon', '- LOCK gpu releasing',
                 '- REPORT to peer (read): REPORT (delivered): done; out',
                 '- 2026-12-02: REPORT (fyi): REPORT generated; file',
                 '- REPORT (read): REPORT generated; file', '- REPORT (carried): LOCK gpu released; file',
                 '- Status: REPORT generated; file', '- Notes: LOCK gpu expected release soon']
        self.assertEqual(records.plain_reports('## State\n' + '\n'.join(plain + other)), set(plain))

    async def test_report_prose_does_not_hide_idle(self):
        self.live['status'] = dict(state='done')
        self.snapshot()
        for note in ('REPORT coverage pending', 'LOCK notes: expected behavior still under review',
                     '12:45 LOCK notes: released build needs testing'):
            with self.subTest(note=note):
                self.requests.clear()
                self.event('status', status=dict(state='working'))
                self.path.write_text(records.state_append(self.path.read_text(), note))
                self.event('status', status=dict(state='done'))
                await self.tick()
                self.assertEqual([call[2] for call in self.verbs('send')],
                                 [f'[cw watch] t8 ({self.identity}) idle without a report; hc read t8 and check its State.'])

    async def test_ack_of_previous_report_during_warm_turn_does_not_hide_idle(self):
        self.live['status'] = dict(state='done')
        self.snapshot()
        self.receipt('REPORT (delivered): first result; evidence', 'delivered')
        self.event('status', status=dict(state='working'))
        self.cw('ack', self.path)
        self.assertIn('REPORT (read): <=1 [receipt: 2]', self.path.read_text())
        self.event('status', status=dict(state='done'))
        await self.tick()
        self.assertEqual([call[2] for call in self.verbs('send')],
                         [f'[cw watch] t8 ({self.identity}) idle without a report; hc read t8 and check its State.'])

    async def test_idle_suppressed_for_unread_reports_chat_seats_and_coordinators(self):
        self.live['status'] = dict(state='done')
        self.receipt('REPORT (fyi): submitted; a', 'fyi')
        self.receipt('REPORT (delivered): ready; out/r.md', 'delivered')
        self.turn()
        await self.tick(12)
        self.assertFalse(self.verbs('send'))
        self.receipt('REPORT (read): ready; out/r.md', 'read')
        for seat in ('research', 'discussion', 'coordinator'):
            self.change(seat=seat)
            self.turn()
            await self.tick(12)
        self.change(seat='worker-heavy')
        self.address.write_text('* t8 owner\n')
        self.turn()
        await self.tick(12)
        self.assertFalse(self.verbs('send'))
        self.assertEqual(len(records.pending_fyi(self.path.read_text())), 1)
        self.address.write_text('* t1 coordinator\n')
        self.turn()
        await self.tick(12)
        self.assertIn('idle (+1 FYI: submitted)', self.verbs('send')[0][2])  # Control: same record now notifies.

    def install_monitor(self, until=None):
        path = monitor.monitor_path(self.root, self.path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(dict(taskfile=str(self.path.relative_to(self.root)), every=7200, until=until,
                                        target=None, next_due=time.time() + 7200, generation='g', alerted=None)))
        return path

    async def test_active_monitor_silences_idle_notes_and_holder_lock_alerts(self):
        self.live['status'] = dict(state='done')
        self.receipt('REPORT (fyi): submitted; a', 'fyi')
        schedule = self.install_monitor()
        self.turn()
        await self.tick(12)
        self.assertFalse(self.verbs('send'))
        self.assertEqual(len(records.pending_fyi(self.path.read_text())), 1)  # Left for the next plain report.
        folder = self.root / 'cowork/locks'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'gpu').write_text(f'{self.identity}\t2026-12-10T00:00:00+00:00\t-\t-\n')
        self.watcher.idle_since['t8'] -= 601
        await self.watcher.check_locks()
        self.assertFalse(self.verbs('send'))
        (folder / 'gpu').write_text(f'-\t2026-12-10T00:00:00+00:00\t-\t{self.identity}\n')
        self.watcher.locks_due = 0
        await self.watcher.check_locks()
        self.watcher.lock_seen = {key: value - 601 for key, value in self.watcher.lock_seen.items()}
        self.watcher.locks_due = 0
        await self.watcher.check_locks()
        self.assertIn('is free with next=', self.verbs('send')[0][2])  # Queue-head stall still alerts.
        schedule.unlink()
        self.install_monitor(until=time.time() - 1)  # Expired schedules no longer silence.
        self.turn()
        await self.tick(12)
        self.assertIn('idle (+1 FYI: submitted)', self.verbs('send')[-1][2])

    async def test_lock_idle_holder_and_stalled_queue_alert_once_per_episode(self):
        folder = self.root / 'cowork/locks'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'gpu').write_text(f'{self.identity}\t2026-12-10T00:00:00+00:00\t-\t-\n')
        self.live['status'] = dict(state='done')
        self.snapshot()

        async def check(shift=0):
            for key in self.watcher.idle_since:
                self.watcher.idle_since[key] -= shift
            self.watcher.lock_seen = {key: value - shift for key, value in self.watcher.lock_seen.items()}
            self.watcher.locks_due = 0
            await self.watcher.check_locks()
            return [call[2] for call in self.verbs('send') if '] lock ' in call[2]]

        self.assertEqual(await check(), [])
        notes = await check(601)
        self.assertEqual(notes, [f'[cw watch] lock gpu held by {self.identity} whose terminal t8 is idle '
                                 'for >=10 min; check it per skill cowork.'])
        self.assertEqual(await check(), notes)
        self.assertEqual(self.verbs('send')[0][1], 't1')
        self.turn()
        self.assertEqual(len(await check(601)), 2)  # New idle episode.
        self.address.write_text('* t8 owner\n')
        self.turn()
        self.assertEqual(len(await check(601)), 2)  # Holder is the coordinator itself.
        self.address.write_text('* t1 coordinator\n')
        (folder / 'gpu').write_text(f'-\t2026-12-10T00:00:00+00:00\t-\t{self.identity}\n')
        self.assertEqual(len(await check()), 2)
        self.assertEqual(len(await check(601)), 3)
        self.assertIn('lock gpu is free with next=', (await check())[-1])
        self.assertEqual(len(await check()), 3)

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
