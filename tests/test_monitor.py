"""Monitor scheduling, delivery, lifecycle guards and CLI integration."""
import asyncio
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
import signal
import subprocess
import sys
import threading
import time
import unittest
from unittest import mock

import test_cw
from cwlib import cli, core, handover, herdr, monitor, records, watch


class MonitorTests(unittest.IsolatedAsyncioTestCase):
    for helper in ('cw', 'configure', 'calls', 'clear_calls', 'install', 'new'):
        locals()[helper] = getattr(test_cw.CWTests, helper)

    def setUp(self):
        scratch = test_cw.SCRATCH / 'monitor-cmd'
        scratch.mkdir(parents=True, exist_ok=True)
        with mock.patch.object(test_cw, 'SCRATCH', scratch):
            test_cw.CWTests.setUp(self)
        self.install()
        self.path = self.new()
        self.change(terminal='sample (t8)', status='running')
        (self.root / 'cowork/coordinator.addr').write_text('* t1 coordinator\n')
        self.requests = []
        self.live = dict(state='live', status=dict(state='idle'))
        self.add()
        self.schedule = monitor.monitor_path(self.root, self.path)
        self.monitor_log = self.root / f'output/_misc/{test_cw.DAY}/work/monitor.log'

    def change(self, **values):
        self.path.write_text(records.edit_header(self.path.read_text(), values, self.path))

    def add(self, *options, every='1m'):
        cadence = ['--every', every] if every is not None else []
        args = cli.parser().parse_args(['monitor', 'add', str(self.path), *cadence, *options])
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as errors:
            monitor.add(self.root, args)
        return errors.getvalue()

    async def hc(self, verb, target, *args):
        if verb == 'send' and target == '--if':
            self.assertEqual(args[0], 'idle')
            target, args = args[1], args[2:]
        self.requests.append((verb, target, *args))
        if verb == 'get':
            if target in ('t1', 't2'):
                return dict(state='live', address=target, status=dict(state='idle'))
            if isinstance(self.live, Exception):
                raise self.live
            return {'address': target, **self.live}
        return {}

    async def due(self, extra=0):
        data = monitor.read(self.root, self.schedule)
        await monitor.tick(self.root, self.schedule, self.hc, now=data['next_due'] + extra)

    async def assert_inactive(self, label, *options):
        original, schedule = self.path.read_bytes(), self.schedule.read_bytes()
        with self.assertRaises(core.CWError):
            self.add(*options)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertFalse(monitor.active(self.root, self.path))
        self.assertIn('; ' + label + ';', monitor.lines(self.root)[0])
        await self.due()
        self.assertEqual(self.schedule.read_bytes(), schedule)
        self.assertFalse(self.requests)
        self.assertFalse(self.monitor_log.exists())
        with self.assertRaisesRegex(core.CWError, 'monitor rm'):
            monitor.refuse_close(self.root, self.path)

    async def test_worker_only_guard_for_tasks_and_legacy_schedules(self):
        for seat in (*core.COORDINATOR_SEATS, *core.CHAT_SEATS):
            self.change(seat=seat)
            await self.assert_inactive('inactive (disallowed seat)')
        self.change(seat='worker-heavy')
        for status in ('wrap-up', 'closed', 'blocked'):
            self.change(status=status)
            label = 'paused' if status == 'blocked' else 'stopped'
            await self.assert_inactive(f'{label} ({status})')
        self.change(status='running')
        self.assertTrue(monitor.active(self.root, self.path))
        await self.due()
        self.assertEqual(self.requests[-1][:2], ('send', 't8'))
        for status in ('draft', 'approved'):
            self.change(status=status, terminal='-')
            self.add()
            self.assertTrue(monitor.active(self.root, self.path))

    async def test_state_block_pauses_and_unblock_resumes_existing_schedule(self):
        self.path.write_text(records.state_append(self.path.read_text(), 'BLOCKED: waiting for approval'))
        await self.assert_inactive('paused (blocked)')
        self.path.write_text(records.state_append(self.path.read_text(), 'UNBLOCKED: approved'))
        self.assertTrue(monitor.active(self.root, self.path))
        self.assertIn('; active;', monitor.lines(self.root)[0])
        await self.due()
        self.assertEqual([r[:2] for r in self.requests], [('get', 't8'), ('send', 't8')])

    async def test_state_block_during_inspection_cancels_before_send(self):
        async def block(verb, target, *args):
            result = await self.hc(verb, target, *args)
            self.path.write_text(records.state_append(self.path.read_text(), 'BLOCKED: stop'))
            return result
        await monitor.tick(self.root, self.schedule, block, now=monitor.read(self.root, self.schedule)['next_due'])
        self.assertEqual(self.requests, [('get', 't8', '--json')])
        self.assertFalse(monitor.active(self.root, self.path))

    async def test_reject_coordinator_and_open_chat_header_or_override(self):
        self.change(terminal='coord (t1)')
        await self.assert_inactive('inactive (coordinator target)')
        self.change(terminal='worker (t8)')
        self.add('--target', 't9')
        address = self.root / 'cowork/coordinator.addr'
        address.write_text('* t1 coordinator\nother t9 other\n')
        await self.assert_inactive('inactive (coordinator target)', '--target', 't9')
        address.write_text('* t1 coordinator\n')
        chat = self.path.with_name('chat.md')
        for seat in core.CHAT_SEATS:
            body = records.new_text('chat', 'step', '-', seat)
            chat.write_text(records.edit_header(body, dict(terminal='chat (t9)', status='running')))
            await self.assert_inactive('inactive (chat target)', '--target', 't9')
        chat.write_text(records.edit_header(chat.read_text(), dict(status='closed')))
        self.add('--target', 't9')
        await self.due()
        self.assertEqual(self.requests[-1][:2], ('send', 't9'))

    async def test_protected_names_and_identifiers_are_silent_before_inspection(self):
        chat = self.path.with_name('chat.md')
        body = records.new_text('chat', 'step', '-', 'discussion')
        chat.write_text(records.edit_header(body, dict(terminal='open-chat (t9)', status='running')))
        for terminal in ('coordinator', 'coordinator (t3)', 't1'):
            self.change(terminal=terminal)
            await self.assert_inactive('inactive (coordinator target)')
        for terminal in ('open-chat', 'open-chat (t3)', 't9'):
            self.change(terminal=terminal)
            await self.assert_inactive('inactive (chat target)')
        chat.write_text(records.edit_header(body, dict(terminal='open discussion', status='running')))
        self.change(terminal='open discussion')
        await self.assert_inactive('inactive (chat target)')
        coord = self.path.with_name('coordinator.md')
        coord.write_text(records.edit_header(coord.read_text(), dict(terminal='old name (t1)', status='running')))
        self.change(terminal='old name')
        await self.assert_inactive('inactive (coordinator target)')

    async def test_live_aliases_rechecked_and_safe_name_pinned_to_address(self):
        chat = self.path.with_name('chat.md')
        body = records.new_text('chat', 'step', '-', 'research')
        chat.write_text(records.edit_header(body, dict(terminal='open-chat (t9)', status='running')))
        for header, address, name in [('alias', 't1', 'alias'), ('alias', 't9', 'alias'),
                                      ('t8', 't8', 'coordinator'), ('t8', 't8', 'open-chat'),
                                      ('alias', None, 'alias'), ('alias', 't8', 'other'), ('t8', 't7', 'other')]:
            with self.subTest(header=header, address=address, name=name):
                self.change(terminal=header)
                self.live.update(address=address, name=name)
                self.add()
                self.requests.clear()
                await self.due()
                self.assertEqual(self.requests, [('get', header, '--json')])
                self.assertTrue(self.monitor_log.read_text().splitlines()[-1].endswith(' cancelled'))
        self.change(terminal='safe worker')
        self.live.update(address='t8', name='safe worker')
        self.requests.clear()
        await self.due()
        self.assertEqual([r[:2] for r in self.requests], [('get', 'safe worker'), ('send', 't8')])

    async def test_ineligible_during_inspection_cancels_before_send(self):
        async def changed(verb, target, *args):
            result = await self.hc(verb, target, *args)
            (self.root / 'cowork/coordinator.addr').write_text('* t8 successor\n')
            return result
        self.live = dict(state='finished')
        await monitor.tick(self.root, self.schedule, changed, now=monitor.read(self.root, self.schedule)['next_due'])
        self.assertEqual([r[0] for r in self.requests], ['get'])
        self.assertIn('cancelled', self.monitor_log.read_text())
        self.assertIsNone(monitor.read(self.root, self.schedule)['alerted'])

    async def test_paused_monitor_does_not_suppress_idle_lock_alert(self):
        self.change(status='blocked')
        watcher = watch.WatchEvents(self.root, True)
        watcher.idle_since['t8'] = time.monotonic() - 601
        folder = self.root / 'cowork/locks'
        folder.mkdir(exist_ok=True)
        (folder / 'gpu').write_text(f'{test_cw.DAY}/work\t2026-12-10T00:00:00+00:00\t-\t-\n')
        with mock.patch.object(watch, 'watch_hc', self.hc):
            await watcher.check_locks()
        self.assertEqual(self.requests[-1][:2], ('send', 't1'))
        self.assertIn('lock gpu held by', self.requests[-1][2])

    async def test_wall_clock_coalesces_and_persists_across_restart(self):
        data = monitor.read(self.root, self.schedule)
        await monitor.tick(self.root, self.schedule, self.hc, now=data['next_due'] - 1)
        self.assertFalse(self.requests)
        await self.due(extra=3600)
        self.assertEqual(len([r for r in self.requests if r[0] == 'send']), 1)
        self.assertEqual(self.requests[-1][2], f'[cw monitor] scheduled check: {test_cw.DAY}/work; '
                         'check job status/log tail only (no full audit/analysis while running; '
                         'no in-session polling); end turn if unchanged')
        after = monitor.read(self.root, self.schedule)
        self.assertEqual(after['next_due'], data['next_due'] + 3660)
        await monitor.tick(self.root, self.schedule, self.hc, now=after['next_due'] - 1)
        self.assertEqual(len(self.monitor_log.read_text().splitlines()), 1)
        self.assertNotIn('--force', str(self.requests))

    async def test_file_trigger_once_with_hourly_fallback(self):
        with self.assertRaisesRegex(core.CWError, '--every or --on-file'):
            self.add(every=None)
        self.assertEqual(self.add('--on-file', './job//done', every=None), '')
        data = monitor.read(self.root, self.schedule)
        self.assertEqual(data['every'], 3600)
        self.assertEqual(data['on_file'], 'job/done')
        self.assertIn('; every 1h; target current terminal header; until -; on-file job/done', self.path.read_text())
        self.assertTrue(monitor.lines(self.root)[0].endswith('; on-file job/done'))
        due = data['next_due']
        (self.root / 'job').mkdir()
        (self.root / 'job/done').touch()
        await monitor.tick(self.root, self.schedule, self.hc, now=due - 1)
        self.assertEqual(self.requests[-1], ('send', 't8',
                         f'[cw monitor] trigger file detected (job/done): {test_cw.DAY}/work; '
                         'inspect job completion/error, remove monitor before closing, and proceed per Brief', '--json'))
        self.assertIn('sent (on-file)', self.monitor_log.read_text())
        after = monitor.read(self.root, self.schedule)
        self.assertTrue(after['on_file_fired'])
        self.assertIsNone(after['on_file_retry_at'])
        self.assertEqual(after['next_due'], due - 1 + 3600)
        self.assertTrue(monitor.lines(self.root)[0].endswith('; on-file job/done (fired)'))
        self.assertTrue(monitor.active(self.root, self.path))
        with self.assertRaisesRegex(core.CWError, 'monitor rm'):
            monitor.refuse_close(self.root, self.path)
        await monitor.tick(self.root, self.schedule, self.hc, now=due)
        self.assertEqual(len(self.requests), 2)
        await self.due()
        self.assertIn('scheduled check:', self.requests[-1][2])

    def test_invalid_trigger_add_preserves_previous_schedule_and_record(self):
        before = self.schedule.read_bytes(), self.path.read_bytes()
        (self.root / 'stale').touch()
        (self.root / 'link').symlink_to(self.root)
        (self.root / 'leaf').symlink_to(self.root / 'stale')
        (self.root / 'broken').symlink_to(self.root / 'missing')
        for rel in ('', '.', '..', '../escape', 'job/../../escape', str(self.work / 'outside'),
                    str(self.root), 'bad\npath', 'link/done', 'leaf', 'broken', 'stale/done', 'cowork'):
            with self.subTest(rel=rel), self.assertRaises(core.CWError):
                self.add('--on-file', rel)
        with self.assertRaises(core.CWError) as error:
            self.add('--on-file', 'stale')
        self.assertEqual(str(error.exception),
                         '--on-file path already exists: stale; inspect the job or remove the stale file first.')
        self.assertEqual((self.schedule.read_bytes(), self.path.read_bytes()), before)

    async def test_trigger_parent_swap_preserves_fallback_and_real_wake(self):
        job = self.root / 'job'
        saved = self.root / 'saved'
        sibling = self.work / 'sibling'
        (job / 'run').mkdir(parents=True)
        (sibling / 'run').mkdir(parents=True)
        (sibling / 'run/flag').touch()
        self.add('--on-file', 'job/run/flag', every=None)
        due = monitor.read(self.root, self.schedule)['next_due']
        before = self.schedule.read_bytes()
        real_open = os.open

        def swap_parent(name, flags, *args, **kwargs):
            fd = real_open(name, flags, *args, **kwargs)
            if name == 'job' and kwargs.get('dir_fd') is not None:
                job.rename(saved)
                job.symlink_to(sibling)
            return fd

        with mock.patch.object(os, 'open', swap_parent):
            await monitor.tick(self.root, self.schedule, self.hc, now=due - 1)
        self.assertTrue(job.is_symlink())
        self.assertFalse((saved / 'run/flag').exists())
        self.assertEqual(self.schedule.read_bytes(), before)
        self.assertFalse(self.requests)
        self.assertFalse(self.monitor_log.exists())
        await monitor.tick(self.root, self.schedule, self.hc, now=due)
        self.assertIn('scheduled check:', self.requests[-1][2])
        job.unlink()
        saved.rename(job)
        (job / 'run/flag').touch()
        await monitor.tick(self.root, self.schedule, self.hc, now=due + 1)
        await monitor.tick(self.root, self.schedule, self.hc, now=due + 32)
        sends = [r[2] for r in self.requests if r[0] == 'send']
        self.assertEqual(len(sends), 2)
        self.assertIn('trigger file detected (job/run/flag)', sends[-1])
        self.assertTrue(monitor.read(self.root, self.schedule)['on_file_fired'])

    def test_unsearchable_parent_and_dangling_leaf_refuse_install_without_mutation(self):
        parent = self.root / 'private'
        parent.mkdir()
        (parent / 'stale').touch()
        (parent / 'dangling').symlink_to(parent / 'absent')
        before = self.schedule.read_bytes(), self.path.read_bytes()
        with self.assertRaisesRegex(core.CWError, 'path already exists: private/dangling'):
            self.add('--on-file', 'private/dangling')
        mode = parent.stat().st_mode & 0o777
        try:
            parent.chmod(0)
            # Privileged processes may still see the stale entry and must reject it too.
            with self.assertRaisesRegex(core.CWError, 'private/stale'):
                self.add('--on-file', 'private/stale')
        finally:
            parent.chmod(mode)
        self.assertTrue((parent / 'stale').is_file())
        self.assertEqual((self.schedule.read_bytes(), self.path.read_bytes()), before)

    async def test_leaf_lookup_failure_refuses_install_and_keeps_fallback(self):
        (self.root / 'job').mkdir()
        self.add('--on-file', 'job/flag', every=None)
        due = monitor.read(self.root, self.schedule)['next_due']
        (self.root / 'job/flag').touch()
        before = self.schedule.read_bytes(), self.path.read_bytes()
        real_lstat = os.lstat

        def denied(name, *args, **kwargs):
            if name == 'flag' and kwargs.get('dir_fd') is not None:
                raise PermissionError('lookup denied')
            return real_lstat(name, *args, **kwargs)

        with mock.patch.object(os, 'lstat', denied):
            with self.assertRaisesRegex(core.CWError, 'lookup denied'):
                self.add('--on-file', 'job/flag')
            with self.assertRaisesRegex(core.CWError, 'lookup denied'):
                monitor.read(self.root, self.schedule)
            await monitor.tick(self.root, self.schedule, self.hc, now=due - 1)
            self.assertEqual((self.schedule.read_bytes(), self.path.read_bytes()), before)
            self.assertFalse(self.requests)
            self.assertFalse(self.monitor_log.exists())
            await monitor.tick(self.root, self.schedule, self.hc, now=due)
        self.assertIn('scheduled check:', self.requests[-1][2])
        self.assertFalse(monitor.read(self.root, self.schedule)['on_file_fired'])

    async def test_trigger_missing_or_unsafe_is_silent_and_does_not_disable_timer(self):
        (self.root / 'real').mkdir()
        (self.root / 'real/done').touch()
        for kind in ('missing', 'link', 'linked_parent', 'file_parent', 'directory', 'fifo'):
            rel = kind + '/done'
            self.add('--on-file', rel)
            due = monitor.read(self.root, self.schedule)['next_due']
            before = self.schedule.read_bytes()
            parent = self.root / kind
            if kind == 'linked_parent':
                parent.symlink_to(self.root / 'real')
            elif kind == 'file_parent':
                parent.touch()
            elif kind != 'missing':
                parent.mkdir()
                if kind == 'link':
                    (parent / 'done').symlink_to(self.root / 'real/done')
                elif kind == 'directory':
                    (parent / 'done').mkdir()
                else:
                    os.mkfifo(parent / 'done')
            if kind in ('link', 'linked_parent', 'file_parent'):
                with self.assertRaises(core.CWError):
                    monitor.read(self.root, self.schedule)
                self.assertTrue(monitor.active(self.root, self.path))
                self.assertIn('; active;', monitor.lines(self.root)[0])
            with self.subTest(kind=kind), mock.patch.object(records, 'load_task', side_effect=AssertionError):
                await monitor.tick(self.root, self.schedule, self.hc, now=due - 1)
            self.assertEqual(self.schedule.read_bytes(), before)
            self.assertFalse(self.requests)
            self.assertFalse(self.monitor_log.exists())
        await monitor.tick(self.root, self.schedule, self.hc, now=due)
        self.assertIn('scheduled check:', self.requests[-1][2])

    async def test_trigger_retries_busy_and_failed_send_after_thirty_seconds(self):
        self.add('--on-file', 'done', every=None)
        (self.root / 'done').touch()
        now = time.time()
        for state in ('working', 'blocked', 'unknown', 'idle'):
            self.live['status']['state'] = state
            async def failed(verb, target, *args):
                claim = monitor.read(self.root, self.schedule)
                self.assertEqual(claim['on_file_retry_at'], now + 30)
                result = await self.hc(verb, target, *args)
                if verb == 'send':
                    raise core.CWError('delivery failed')
                return result
            await monitor.tick(self.root, self.schedule, failed, now=now)
            self.assertFalse(monitor.read(self.root, self.schedule)['on_file_fired'])
            count = len(self.requests)
            await monitor.tick(self.root, self.schedule, self.hc, now=now + 29)
            self.assertEqual(len(self.requests), count)
            now += 30
        self.assertIn('failed: delivery failed', self.monitor_log.read_text())
        self.live['status']['state'] = 'done'
        await monitor.tick(self.root, self.schedule, self.hc, now=now)
        self.assertTrue(monitor.read(self.root, self.schedule)['on_file_fired'])
        self.assertEqual(len(self.monitor_log.read_text().splitlines()), 5)

    async def test_trigger_delivery_survives_log_failure(self):
        self.add('--on-file', 'done', every=None)
        (self.root / 'done').touch()
        self.monitor_log.mkdir(parents=True)
        now = time.time()
        with self.assertRaises(IsADirectoryError):
            await monitor.tick(self.root, self.schedule, self.hc, now=now)
        await monitor.tick(self.root, self.schedule, self.hc, now=now + 30)
        self.assertEqual(len(self.requests), 2)
        self.assertTrue(monitor.read(self.root, self.schedule)['on_file_fired'])

    async def test_trigger_block_and_expiry_leave_claim_untouched(self):
        self.add('--on-file', 'done', '--until', monitor.timestamp(time.time() + 300))
        (self.root / 'done').touch()
        before = self.schedule.read_bytes()
        data = monitor.read(self.root, self.schedule)
        await monitor.tick(self.root, self.schedule, self.hc, now=data['until'])
        self.path.write_text(records.state_append(self.path.read_text(), 'BLOCKED: waiting'))
        await self.due()
        self.assertEqual(self.schedule.read_bytes(), before)
        self.assertFalse(self.requests)
        self.assertFalse(self.monitor_log.exists())
        self.path.write_text(records.state_append(self.path.read_text(), 'UNBLOCKED: ready'))
        await self.due()
        self.assertEqual(len(self.requests), 2)
        self.assertIn('trigger file detected', self.requests[-1][2])
        self.assertEqual(monitor.read(self.root, self.schedule)['next_due'], data['next_due'] + 60)

    async def test_trigger_dead_target_waits_for_fallback_and_alerts_once(self):
        self.add('--on-file', 'done', every=None)
        (self.root / 'done').touch()
        now = time.time()
        for dead in (dict(state='finished'), core.HCError('missing', {'kind': 'not_found'})):
            self.live = dead
            await monitor.tick(self.root, self.schedule, self.hc, now=now)
            data = monitor.read(self.root, self.schedule)
            self.assertFalse(data['on_file_fired'])
            self.assertEqual(data['on_file_retry_at'], data['next_due'])
            count = len(self.requests)
            await monitor.tick(self.root, self.schedule, self.hc, now=now + 30)
            self.assertEqual(len(self.requests), count)
            now = data['next_due']
        self.assertEqual([r[1] for r in self.requests if r[0] == 'send'], ['t1'])
        self.live = dict(state='live', status=dict(state='idle'))
        await self.due()
        self.assertIn('trigger file detected', self.requests[-1][2])
        self.assertIsNone(monitor.read(self.root, self.schedule)['alerted'])

    async def test_trigger_newer_claim_cancels_inspection_and_replacement_survives_send(self):
        self.add('--on-file', 'done', every=None)
        (self.root / 'done').touch()
        now = time.time()
        async def changed(verb, target, *args):
            result = await self.hc(verb, target, *args)
            data = monitor.read(self.root, self.schedule)
            data['on_file_retry_at'] = now + 60
            self.schedule.write_text(json.dumps(data))
            return result
        await monitor.tick(self.root, self.schedule, changed, now=now)
        self.assertEqual(self.requests, [('get', 't8', '--json')])
        self.assertIn('cancelled', self.monitor_log.read_text())
        async def replaced(verb, target, *args):
            result = await self.hc(verb, target, *args)
            if verb == 'send':
                self.add('--on-file', 'other')
            return result
        await monitor.tick(self.root, self.schedule, replaced, now=now + 60)
        data = monitor.read(self.root, self.schedule)
        self.assertEqual(data['on_file'], 'other')
        self.assertFalse(data['on_file_fired'])
        self.assertIsNone(data['on_file_retry_at'])

    async def test_legacy_schedule_and_invalid_trigger_fields(self):
        legacy = json.loads(self.schedule.read_text())
        for key in ('on_file', 'on_file_fired', 'on_file_retry_at'):
            legacy.pop(key, None)
        self.schedule.write_text(json.dumps(legacy))
        data = monitor.read(self.root, self.schedule)
        self.assertIsNone(data['on_file'])
        self.assertFalse(data['on_file_fired'])
        self.assertIsNone(data['on_file_retry_at'])
        await self.due()
        self.assertIn('scheduled check:', self.requests[-1][2])
        for key, value in (('on_file', 1), ('on_file', '../bad'), ('on_file', 'a//b'),
                           ('on_file_fired', 1), ('on_file_retry_at', True), ('on_file_retry_at', float('nan'))):
            self.schedule.write_text(json.dumps({**legacy, key: value}))
            with self.subTest(key=key, value=value), self.assertRaises(core.CWError):
                monitor.read(self.root, self.schedule)

    def test_short_interval_warning_boundaries_and_active_rows_only(self):
        now = int(time.time())
        with mock.patch.object(monitor.time, 'time', return_value=now):
            self.assertEqual(self.add(every='20m'), '')
            self.assertNotIn('short interval', monitor.lines(self.root)[0])
            self.assertEqual(self.add('--until', monitor.timestamp(now + 5400)), '')
            self.assertNotIn('short interval', monitor.lines(self.root)[0])
            for options in ((), ('--until', monitor.timestamp(now + 5401))):
                warning = self.add('--on-file', 'flag', *options, every='1199s')
                self.assertEqual(len(warning.splitlines()), 1)
                self.assertIn('short interval', warning)
                self.assertTrue(monitor.lines(self.root)[0].endswith('; on-file flag ! short interval'))
            for status in ('blocked', 'wrap-up', 'closed'):
                self.change(status=status)
                self.assertNotIn('short interval', monitor.lines(self.root)[0])
            self.change(status='running')
        for later in (now + 1, now + 5401):
            with mock.patch.object(monitor.time, 'time', return_value=later):
                self.assertNotIn('short interval', monitor.lines(self.root)[0])

    async def test_busy_unknown_done_and_current_header_override(self):
        for state in ('working', 'blocked', 'error', 'unknown', 'done'):
            self.live['status']['state'] = state
            await self.due()
        self.assertEqual(len([r for r in self.requests if r[0] == 'send']), 1)
        self.change(terminal='replacement (t9)')
        await self.due()
        self.assertEqual(self.requests[-1][1], 't9')
        self.add('--target', 't3')
        await self.due()
        self.assertEqual(self.requests[-1][1], 't3')
        self.add()
        await self.due()
        self.assertEqual(self.requests[-1][1], 't9')
        self.assertEqual(len(self.monitor_log.read_text().splitlines()), 8)

    async def test_missing_alert_once_persisted_rerouted_on_recovery(self):
        self.live = core.HCError('missing', {'kind': 'not_found'})
        await self.due()
        self.assertEqual(self.requests[-1][1], 't1')
        await self.due()
        self.assertEqual(len([r for r in self.requests if r[0] == 'send']), 1)
        self.live = dict(state='live', status=dict(state='working'))
        await self.due()
        (self.root / 'cowork/coordinator.addr').write_text('* t2 successor\n')
        self.live = dict(state='finished')
        await self.due()
        self.assertEqual(self.requests[-1][1], 't2')
        self.change(terminal='next (t7)')
        await self.due()
        self.assertIn('target t7', self.requests[-1][2])

    async def test_failures_are_logged_and_only_retry_next_interval(self):
        self.live = core.HCError('transport failed', {'kind': 'connection'})
        await self.due()
        self.assertEqual([r[0] for r in self.requests], ['get'])
        self.assertIn('failed: transport failed', self.monitor_log.read_text())
        self.live = dict(state='finished')
        async def failed(verb, target, *args):
            result = await self.hc(verb, target, *args)
            if verb == 'send':
                raise core.CWError('delivery failed')
            return result
        await monitor.tick(self.root, self.schedule, failed, now=monitor.read(self.root, self.schedule)['next_due'])
        self.assertIsNone(monitor.read(self.root, self.schedule)['alerted'])
        await self.due()
        self.assertEqual(monitor.read(self.root, self.schedule)['alerted'], 't8')
        self.assertEqual(len(self.monitor_log.read_text().splitlines()), 3)

    async def test_until_hard_stop_even_after_inspection(self):
        until = monitor.timestamp(time.time() + 120)
        self.add('--until', until)
        data = monitor.read(self.root, self.schedule)
        await monitor.tick(self.root, self.schedule, self.hc, now=data['until'])
        self.assertFalse(self.requests)
        with mock.patch.object(monitor.time, 'time', return_value=data['until']):
            await monitor.tick(self.root, self.schedule, self.hc, now=data['next_due'])
        self.assertEqual([r[0] for r in self.requests], ['get'])
        self.assertIn('cancelled', self.monitor_log.read_text())
        with self.assertRaisesRegex(core.CWError, 'monitor rm'):
            monitor.refuse_close(self.root, self.path)

    async def test_remove_replace_or_relaunch_during_inspection_cancels(self):
        for action in ('remove', 'replace', 'relaunch'):
            self.add()
            self.requests.clear()
            async def changed(verb, target, *args):
                result = await self.hc(verb, target, *args)
                if verb == 'get':
                    if action == 'remove':
                        monitor.remove(self.root, self.path)
                    elif action == 'replace':
                        self.add('--every', '10m')
                    else:
                        self.change(terminal='next (t9)')
                return result
            await monitor.tick(self.root, self.schedule, changed, now=monitor.read(self.root, self.schedule)['next_due'])
            self.assertEqual([r[0] for r in self.requests], ['get'])
            if action == 'remove':
                self.assertFalse(self.schedule.exists())
            if action == 'replace':
                self.assertEqual(monitor.read(self.root, self.schedule)['every'], 600)

    def test_cli_close_guard_before_terminal_actions_with_and_without_keep(self):
        before = self.path.read_text()
        self.clear_calls()
        for flags in ((), ('--keep-terminal',)):
            result = self.cw('set', self.path, 'status=closed', *flags, code=1)
            self.assertIn('cw monitor rm', result.stderr)
            self.assertEqual(self.path.read_text(), before)
            self.assertFalse(self.calls())
        self.cw('monitor', 'rm', self.path)
        self.assertFalse(self.schedule.exists())
        self.assertIn('removal verified', self.path.read_text())
        self.cw('monitor', 'rm', self.path)
        self.cw('set', self.path, 'status=closed', '--keep-terminal')
        self.cw('monitor', 'add', self.path, '--every', '2h', code=1)
        self.assertFalse(self.schedule.exists())

    def test_validation_is_nonmutating(self):
        before = self.schedule.read_bytes()
        for options in (('--every', '0m'), ('--every=-1h',), ('--every', 'nan'),
                        ('--every', '99999999999d'), ('--until', '2026-01-01'),
                        ('--until', '2020-01-01T00:00:00Z'), ('--target', '../x')):
            with self.subTest(options=options), self.assertRaises(core.CWError):
                self.add(*options)
            self.assertEqual(before, self.schedule.read_bytes())
        directory = self.schedule.parent
        moved = directory.with_name('saved-monitors')
        directory.rename(moved)
        directory.symlink_to(moved, target_is_directory=True)
        with self.assertRaisesRegex(core.CWError, 'symlink'):
            self.add()
        directory.unlink()
        moved.rename(directory)

    def test_same_name_on_other_day_has_separate_identity(self):
        other = self.path.parent.parent / '20000101' / self.path.name
        other.parent.mkdir()
        other.write_text(self.path.read_text())
        args = cli.parser().parse_args(['monitor', 'add', str(other), '--every', '2h'])
        monitor.add(self.root, args)
        self.assertEqual(len(monitor.entries(self.root)), 2)
        monitor.remove(self.root, other)
        self.assertTrue(self.schedule.exists())

    def test_status_pack_and_startup_failure_leave_visible_schedule(self):
        result = self.cw('status')
        self.assertIn('Monitors:', result.stdout)
        self.assertIn('! watcher stopped', result.stdout)
        compact = self.cw('status', '--compact').stdout
        self.assertIn('Monitors:', compact)
        self.assertIn('! watcher stopped', compact)
        self.assertNotIn('watcher:', compact)
        self.assertIn('target t8 (header)', self.cw('monitor', 'ls').stdout)
        with redirect_stdout(io.StringIO()) as out, mock.patch.dict(os.environ, HC_TERMINAL_ID=''):
            handover.handover_pack(self.root, records.load_task(self.root, self.path), {})
        self.assertIn('Monitors:', out.getvalue())
        result = self.cw('monitor', 'add', self.path, '--every', '10m', code=1)
        self.assertIn('Monitor installed but watcher startup failed', result.stderr)
        self.assertEqual(monitor.read(self.root, self.schedule)['every'], 600)
        monitor.remove(self.root, self.path)
        self.assertNotIn('Monitors:', self.cw('status').stdout)
        self.assertIn('No monitors installed', self.cw('monitor', 'ls').stdout)

    def test_add_starts_watcher(self):
        args = ['cw', '--root', str(self.root), 'monitor', 'add', str(self.path), '--every', '2h']
        with mock.patch.object(sys, 'argv', args), mock.patch.object(watch, 'manage_watch') as start:
            self.assertEqual(cli.main(), 0)
            start.assert_called_once_with(self.root, 'start')

    async def test_real_transport_preserves_not_found_for_coordinator_alert(self):
        self.configure(errors={'get': [{'kind': 'not_found', 'message': 'gone'}]})
        await monitor.tick(self.root, self.schedule, watch.watch_hc,
                           now=monitor.read(self.root, self.schedule)['next_due'])
        sent = [call for call in self.calls() if call[0] == 'send']
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0][:4], ['send', '--if', 'idle', 't1'])
        self.assertIn('not_found', sent[0][-2])
        self.assertIn('alerted t1: not_found', self.monitor_log.read_text())

    async def test_expiry_during_timer_lock_wait_leaves_due_trigger_and_timer_untouched(self):
        expiry = int(time.time()) + 120
        self.add('--on-file', 'flag', '--until', monitor.timestamp(expiry))
        (self.root / 'flag').touch()
        before = self.schedule.read_bytes()
        with mock.patch.object(monitor.time, 'time', return_value=expiry - 1) as wall:
            with core.directory_lock(self.root / 'cowork'):
                pending = asyncio.create_task(monitor.tick(self.root, self.schedule, self.hc))
                await asyncio.sleep(0)
                self.assertFalse(pending.done())
                wall.return_value = expiry + 4
            await pending
        self.assertEqual(self.schedule.read_bytes(), before)
        self.assertFalse(self.requests)
        self.assertFalse(self.monitor_log.exists())

    async def test_timer_lock_wait_is_cancellable_during_stop(self):
        with core.directory_lock(self.root / 'cowork'):
            pending = asyncio.create_task(self.due())
            await asyncio.sleep(0.02)
            self.assertFalse(pending.done())
            pending.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await pending
        self.assertFalse(self.requests)

    async def test_stop_cancels_inflight_tick_without_waiting_for_held_directory(self):
        entered = asyncio.Event()
        async def pending_hc(*args):
            entered.set()
            await asyncio.Event().wait()
        due = monitor.read(self.root, self.schedule)['next_due']
        pending = asyncio.create_task(monitor.tick(self.root, self.schedule, pending_hc, now=due))
        await entered.wait()
        with core.directory_lock(self.root / 'cowork'):
            pending.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await asyncio.wait_for(pending, timeout=0.2)
        self.assertIn('cancelled during delivery/inspection', self.monitor_log.read_text())

    def delayed_close(self, command='get', *flags):
        monitor.remove(self.root, self.path)
        marker, release = self.work / 'close-entered', self.work / 'close-release'
        fake = self.work / 'fake-bin/hc'
        source = fake.read_text().replace("cmd = args[0]", """
if args[0] == 'events':
    print(json.dumps(dict(seq=1, terminals=[])), flush=True)
    time.sleep(30)
    raise SystemExit(0)
if args[:2] == [os.environ.get('CLOSE_COMMAND', 'get'), 't8'] and os.environ.get('CLOSE_MARKER'):
    pathlib.Path(os.environ['CLOSE_MARKER']).write_text('entered')
    deadline = time.monotonic() + 15
    while not pathlib.Path(os.environ['CLOSE_RELEASE']).exists():
        if time.monotonic() > deadline:
            raise SystemExit('test close release timed out')
        time.sleep(0.02)
cmd = args[0]""")
        fake.write_text(source)
        env = dict(self.env, HC_TERMINAL_ID='t1', CLOSE_MARKER=str(marker), CLOSE_RELEASE=str(release), CLOSE_COMMAND=command)
        proc = subprocess.Popen([sys.executable, str(test_cw.CW), '--root', str(self.root),
                                 'set', str(self.path), 'status=closed', *flags], env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        def cleanup():
            release.touch()
            if proc.poll() is None:
                proc.communicate(timeout=5)
        self.addCleanup(cleanup)
        deadline = time.monotonic() + 4
        while not marker.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(marker.exists())
        self.assertIsNone(proc.poll())
        return proc, release

    def test_delayed_close_allows_short_monitor_add_remove_and_watch_stop(self):
        other = self.new('other')
        other.write_text(records.edit_header(other.read_text(), {'terminal': 'other (t9)'}, other))
        proc, release = self.delayed_close('kill')
        until = monitor.timestamp(time.time() + 4)
        args = cli.parser().parse_args(['monitor', 'add', str(other), '--every', '1s', '--until', until])
        # Bound the test even on the old implementation which holds the lock.
        fallback = threading.Timer(8, release.touch)
        fallback.start()
        self.addCleanup(fallback.cancel)
        started = time.monotonic()
        monitor.add(self.root, args)
        self.assertLess(time.monotonic() - started, 2)
        watcher = subprocess.Popen([sys.executable, str(test_cw.CW), '--root', str(self.root),
                                    'watch', '--notify-only'], env=self.env,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            log = self.root / f'output/_misc/{test_cw.DAY}/other/monitor.log'
            deadline = time.monotonic() + 5
            while (not log.exists() or ' sent' not in log.read_text()) and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertTrue(log.exists())
            self.assertIn('target=t9 sent', log.read_text())
            expiry = monitor.read(self.root, monitor.monitor_path(self.root, other))['until']
            while time.time() < expiry + 0.05:
                time.sleep(0.02)
            self.assertIsNone(proc.poll())
            owner = json.loads((self.root / 'cowork/.watch.lock').read_text())
            self.assertTrue(owner['monitor_timers'])
            self.assertTrue(owner['compact_read_receipts'])
            self.assertTrue(owner['monitor_on_file'])
            self.assertTrue(owner['idle_inbox'])
            self.assertTrue(owner['peer_alerts'])
            started = time.monotonic()
            monitor.remove(self.root, other)
            self.assertLess(time.monotonic() - started, 1)
            # A foreground watcher refuses managed stop immediately after taking
            # the lifecycle lock; it must not wait for the unrelated close.
            result = subprocess.run([sys.executable, str(test_cw.CW), '--root', str(self.root),
                                     'watch', 'stop'], env=self.env, capture_output=True, text=True, timeout=2)
            self.assertEqual(result.returncode, 1)
            self.assertIn('Foreground watcher', result.stderr)
            self.assertIsNone(proc.poll())
        finally:
            watcher.send_signal(signal.SIGTERM)
            out, err = watcher.communicate(timeout=5)
        self.assertEqual(watcher.returncode, 0, err)
        # Exercise the managed stop path too, while close is still delayed.
        lease = watch.watch_lease(self.root / 'cowork/.watch.lock', 'busy')
        guard = lease.__enter__()
        info = dict(tid='t90', name='managed', managed='nonce', created_ms=90, argv=['watch'])
        json.dump(info, guard)
        guard.flush()
        calls = []
        def stop_hc(verb, *args, **kwargs):
            calls.append(verb)
            if verb == 'get':
                return dict(address='t90', name='managed', state='live', cwd=str(self.root),
                            created_ms=90, argv=['watch'], labels={'cowork.watch': 'nonce'})
            if verb == 'kill':
                lease.__exit__(None, None, None)
            return {}
        try:
            started = time.monotonic()
            with mock.patch.object(herdr, 'hc', side_effect=stop_hc):
                watch.manage_watch(self.root, 'stop')
            self.assertLess(time.monotonic() - started, 1)
            self.assertEqual(calls, ['get', 'kill', 'rm'])
            self.assertIsNone(proc.poll())
        finally:
            if not guard.closed:
                lease.__exit__(None, None, None)
        release.touch()
        out, err = proc.communicate(timeout=5)
        self.assertEqual(proc.returncode, 0, out + err)

    def test_concurrent_report_during_close_survives_and_can_be_acknowledged(self):
        proc, release = self.delayed_close('kill')
        result = self.cw('report', 'concurrent result; evidence', live=True,
                         env={'HC_TERMINAL_ID': 't8', 'COWORK_TASK': str(self.path)})
        self.assertIn('Report delivered.', result.stdout)
        self.assertIn('REPORT (delivered): concurrent result; evidence', self.path.read_text())
        release.touch()
        out, err = proc.communicate(timeout=5)
        self.assertEqual(proc.returncode, 0, out + err)
        current = self.path.read_text()
        self.assertIn('status: closed', current)
        self.assertIn('TERMINAL t8: kill and rm succeeded', current)
        self.assertIn('REPORT (delivered): concurrent result; evidence', current)
        self.assertTrue(records.unresolved_reports(current, unread=True))
        self.cw('ack', self.path)
        self.assertFalse(records.unresolved_reports(self.path.read_text(), unread=True))
        self.assertIn('- REPORT (read): <=1 [receipt: 2]', self.path.read_text())

    def repeat_during_close(self, command):
        payload = 'same result; evidence'
        def deliver():
            self.cw('report', payload, env={'HC_TERMINAL_ID': 't8', 'COWORK_TASK': str(self.path)})
        deliver()
        proc, release = self.delayed_close(command, '--ack')
        deliver()
        release.touch()
        out, err = proc.communicate(timeout=5)
        self.assertEqual(proc.returncode, 1, out + err)
        self.assertIn('New report arrived during close; inspect and rerun.', err)
        _, text, header = records.load_task(self.root, self.path)
        self.assertEqual(header['status'], 'running')
        self.assertNotIn('REPORT (read)', text)
        for number in (1, 2):
            self.assertIn(f'REPORT (delivered): {payload} [receipt: {number}]', text)
        self.assertEqual(records.unresolved_reports(text, unread=True), {('coordinator', payload)})
        self.assertEqual('TERMINAL t8: kill and rm succeeded' in text, command == 'kill')
        self.assertEqual([c[0] for c in self.calls() if c[0] in ('kill', 'rm')],
                         ['kill', 'rm'] if command == 'kill' else [])

    def test_ack_rechecks_numbered_payload_before_dispatch(self):
        self.repeat_during_close('get')

    def test_ack_rechecks_numbered_payload_after_dispatch(self):
        self.repeat_during_close('kill')

    def rebind_during_inspection(self, finished):
        self.change(kind='step', seat='discussion')
        if finished:
            self.configure(get={'t8': {'state': 'finished'}})
        proc, release = self.delayed_close()
        self.configure(get={'t8': {'state': 'finished'}})
        self.cw('rebind', self.path, env={'HC_TERMINAL_ID': 't9'})
        release.touch()
        out, err = proc.communicate(timeout=5)
        self.assertEqual(proc.returncode, 1, out + err)
        self.assertIn('Task changed during close', err)
        _, text, header = records.load_task(self.root, self.path)
        self.assertEqual((header['status'], header['terminal']), ('running', 'sample (t9)'))
        self.assertIn('TERMINAL rebind t8 -> t9', text)
        self.assertFalse([call for call in self.calls() if call[0] in ('kill', 'rm')])

    def test_chat_rebind_during_close_inspection_invalidates_prepared_noop(self):
        self.rebind_during_inspection(True)

    def test_chat_rebind_during_close_inspection_invalidates_prepared_kill(self):
        self.rebind_during_inspection(False)

    def test_monitor_added_during_inspection_refuses_close_before_kill(self):
        proc, release = self.delayed_close()
        self.add()
        release.touch()
        out, err = proc.communicate(timeout=5)
        self.assertEqual(proc.returncode, 1, out + err)
        self.assertIn('cw monitor rm', err)
        self.assertEqual(records.load_task(self.root, self.path)[2]['status'], 'running')
        self.assertFalse([call for call in self.calls() if call[0] in ('kill', 'rm')])

    def test_close_first_add_and_remove_wait_then_report_close_in_progress(self):
        proc, release = self.delayed_close('kill')
        for action, extra in (('add', ['--every', '1m']), ('rm', [])):
            started = time.monotonic()
            result = subprocess.run([sys.executable, str(test_cw.CW), '--root', str(self.root),
                                     'monitor', action, str(self.path), *extra], env=self.env,
                                    capture_output=True, text=True, timeout=4)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn('close in progress', result.stderr)
            self.assertGreaterEqual(time.monotonic() - started, 1.8)
            self.assertLess(time.monotonic() - started, 3.5)
            self.assertFalse(self.schedule.exists())
            self.assertIsNone(proc.poll())
        release.touch()
        out, err = proc.communicate(timeout=5)
        self.assertEqual(proc.returncode, 0, out + err)
        self.assertEqual(records.load_task(self.root, self.path)[2]['status'], 'closed')
        with self.assertRaisesRegex(core.CWError, 'closed task'):
            self.add()

    def test_task_lock_is_released_when_holder_dies_without_unlinking(self):
        marker = self.work / 'holder-ready'
        code = ("import sys, time; from pathlib import Path; from cwlib import monitor; "
                "root=Path(sys.argv[1]); "
                "guard=monitor.task_lock(root, sys.argv[2]); guard.__enter__(); "
                "Path(sys.argv[3]).touch(); time.sleep(30)")
        holder = subprocess.Popen([sys.executable, '-c', code, str(self.root), str(self.path), str(marker)],
                                  env=dict(self.env, PYTHONPATH=str(test_cw.CW.parent)),
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 4
            while not marker.exists() and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertTrue(marker.exists())
            lock = self.schedule.with_suffix('.lock')
            inode = lock.stat().st_ino
            with self.assertRaisesRegex(core.CWError, 'close in progress'):
                self.add()
        finally:
            holder.kill()
            holder.communicate(timeout=4)
        self.add()
        self.assertEqual(lock.stat().st_ino, inode)
        self.assertTrue(self.schedule.exists())

    def test_old_watcher_warning_on_add_and_status_without_restart(self):
        lock = self.root / 'cowork/.watch.lock'
        with watch.watch_lease(lock, 'busy') as guard:
            json.dump(dict(name='old-watch', tid='t88'), guard)
            guard.flush()
            self.clear_calls()
            result = self.cw('monitor', 'add', self.path, '--every', '2h')
            warning = '! watcher lacks monitor timers, compact read receipts, on-file monitors, idle-safe inbox and peer report alerts'
            self.assertEqual(result.stdout.count(warning), 1)
            self.assertIn(warning, self.cw('status').stdout)
            self.assertIn(warning, self.cw('status', '--compact').stdout)
            self.assertFalse(self.calls())
            guard.seek(0)
            guard.truncate()
            json.dump(dict(name='new-watch', tid='t88', monitor_timers=True, compact_read_receipts=True,
                           monitor_on_file=True, idle_inbox=True, peer_alerts=True), guard)
            guard.flush()
            result = self.cw('monitor', 'add', self.path, '--every', '2h')
            self.assertNotIn('watcher lacks', result.stdout)
            self.assertNotIn('watcher lacks', self.cw('status').stdout)

    def test_watcher_restart_guidance_tracks_capabilities_and_preserves_mode(self):
        lock = self.root / 'cowork/.watch.lock'
        self.clear_calls()
        with watch.watch_lease(lock, 'busy') as guard:
            for monitored in (True, False):
                if not monitored:
                    self.cw('monitor', 'rm', self.path)
                for notify_only in (True, False):
                    for missing in ('compact_read_receipts', 'monitor_timers', 'monitor_on_file', 'idle_inbox', 'peer_alerts', None):
                        info = dict(name='watch', tid='t88', managed='managed-tag', monitor_timers=True,
                                    compact_read_receipts=True, monitor_on_file=True, idle_inbox=True, peer_alerts=True,
                                    argv=watch.watcher_command(self.root, notify_only))
                        info.pop(missing, None)
                        guard.seek(0)
                        guard.truncate()
                        json.dump(info, guard)
                        guard.flush()
                        for command in (('watch', 'start'), ('status',), ('status', '--compact')):
                            with self.subTest(monitored=monitored, mode=notify_only, missing=missing, command=command):
                                out = self.cw(*command).stdout
                                if not missing:
                                    self.assertNotIn('watcher lacks', out)
                                    continue
                                self.assertEqual(out.count('! watcher lacks'), 1)
                                label = {'monitor_on_file': 'on-file monitors', 'idle_inbox': 'idle-safe inbox',
                                         'peer_alerts': 'peer report alerts'}.get(
                                    missing, missing.replace('_', ' '))
                                self.assertIn('! watcher lacks ' + label, out)
                                mode = ' --notify-only' if notify_only else ''
                                self.assertIn(f"'cowork/cw watch stop' then 'cowork/cw watch start{mode}'", out)
                                if command[0] == 'status':
                                    self.assertIn(' ! watcher lacks', out.split('Details:\n')[1])
        self.assertFalse(self.calls())

    def test_foreground_watcher_warning_requires_manual_interrupt_and_same_mode(self):
        lock = self.root / 'cowork/.watch.lock'
        self.clear_calls()
        with watch.watch_lease(lock, 'busy') as guard:
            for argv in (None, watch.watcher_command(self.root, True)):
                guard.seek(0)
                guard.truncate()
                json.dump(dict(name='watch', tid='t88', monitor_timers=True, managed=None, argv=argv), guard)
                guard.flush()
                for command in (('watch', 'start'), ('status',), ('status', '--compact')):
                    out = self.cw(*command).stdout
                    self.assertIn('interrupt the foreground watcher', out)
                    self.assertIn('restart it manually in its previous mode', out)
                    self.assertEqual('--notify-only' in out, bool(argv))
                    self.assertNotIn('watch stop', out)
        self.assertFalse(self.calls())

    def test_real_watcher_process_ticks_without_event_traffic(self):
        fake = self.work / 'fake-bin/hc'
        fake.write_text('''#!/usr/bin/env python3
import json, sys, time
if sys.argv[1] == 'events':
    print(json.dumps(dict(seq=1, terminals=[])), flush=True)
    time.sleep(30)
elif sys.argv[1] == 'get':
    print(json.dumps(dict(state='live', address=sys.argv[2], status=dict(state='idle'))))
else:
    print('{}')
''')
        self.add('--every', '1s')
        proc = subprocess.Popen([sys.executable, str(test_cw.CW), '--root', str(self.root), 'watch', '--notify-only'],
                                env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 6
            while not self.monitor_log.exists() and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertTrue(self.monitor_log.exists())
            self.assertIn('sent', self.monitor_log.read_text())
            self.add('--on-file', 'done', every=None)
            (self.root / 'done').touch()
            deadline = time.monotonic() + 6
            while 'sent (on-file)' not in self.monitor_log.read_text() and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertIn('sent (on-file)', self.monitor_log.read_text())
            self.assertTrue(monitor.read(self.root, self.schedule)['on_file_fired'])
        finally:
            proc.send_signal(signal.SIGTERM)
            out, err = proc.communicate(timeout=5)
        self.assertEqual(proc.returncode, 0, err)
        self.assertFalse((self.root / 'cowork/.watch.lock').exists())


if __name__ == '__main__':
    unittest.main()
