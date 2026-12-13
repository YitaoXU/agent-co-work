"""Status, project index and overview presentation through the CLI."""
import datetime as dt
import os
from unittest import TestCase, mock

import test_cw
from cwlib import herdr, records, status


class StatusBoardTests(TestCase):
    for name in ('cw', 'configure', 'calls', 'clear_calls', 'install'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def setUp(self):
        scratch = test_cw.SCRATCH / 'status-board'
        scratch.mkdir(parents=True, exist_ok=True)
        with mock.patch.object(test_cw, 'SCRATCH', scratch):
            test_cw.CWTests.setUp(self)
        self.install()

        self.folder = self.root / 'cowork/projects/_misc'

    def record(self, name, kind='task', status='draft', parent='-', day=test_cw.DAY,
               state=(), terminal='-'):
        path = self.folder / day / (name + '.md')
        path.parent.mkdir(parents=True, exist_ok=True)
        text = records.new_text(name, kind, parent, 'advisor')
        text = records.edit_header(text, {'status': status, 'terminal': terminal})
        for line in state:
            text = records.state_append(text, line)
        path.write_text(text)
        return path

    def test_offline_board_order_latest_state_and_details(self):
        day = test_cw.DAY
        today = dt.date.today().isoformat()
        age = f' | started {today} (0d), updated {today}'
        latest = '日' * 100
        self.record('draft', state=['old note', latest + ' after the cutoff'])
        self.record('decision', status='wrap-up')
        self.record('blocked', kind='step', status='running', parent='decision',
                    state=['BLOCKED: choose input'])
        self.record('resumed', kind='step', status='running', parent='draft',
                    state=['BLOCKED: old', 'UNBLOCKED: resumed'])
        self.record('queued', kind='step')
        self.record('stopped', status='blocked', state=['awaiting input'])
        self.record('past', status='closed', state=['BLOCKED: old'])
        report = self.record('report', status='approved')
        report.write_text(records.receipt_append(report.read_text(), 'REPORT (delivered): ready', 'delivered'))

        expected = [
            'Needs you:',
            f'- {day}/blocked | running | BLOCKED: choose input' + age,
            f'- {day}/decision | wrap-up | -' + age,
            f'- {day}/draft | draft | {latest}' + age,
            f'- {day}/stopped | blocked | awaiting input' + age,
            '! 4 items wait for the user; queue further Briefs/Wrap-ups',
            'Needs coordinator:',
            f'- {day}/report | approved | unread report' + age,
            'Running:',
            f'- {day}/blocked <- decision | running | BLOCKED: choose input' + age,
            f'- {day}/resumed <- draft | running | UNBLOCKED: resumed' + age,
            'Details:',
            f'cowork/projects/_misc/{day}/blocked.md: - Herdr unavailable ! BLOCKED: in State' + age,
            f'cowork/projects/_misc/{day}/report.md: - Herdr unavailable ! unread report' + age,
            f'cowork/projects/_misc/{day}/stopped.md: - Herdr unavailable ! BLOCKED: in State' + age,
            'coordinator *: - -',
        ]
        self.assertEqual(self.cw('status').stdout.splitlines(), expected)
        self.assertEqual(self.calls(), [])

    def test_user_load_warning_counts_only_needs_you_above_three(self):
        self.record('draft')
        self.record('decision', status='wrap-up')
        self.record('blocked', status='blocked')
        for i in range(5):
            self.record(f'active-{i}', status='running')
        output = self.cw('status').stdout
        self.assertNotIn('items wait for the user', output)
        self.assertEqual(len(output.split('Running:\n')[1].split('Details:\n')[0].splitlines()), 5)

        for count in (4, 5):
            with self.subTest(needs_user=count):
                self.record(f'draft-{count}')
                output = self.cw('status').stdout
                warning = f'! {count} items wait for the user; queue further Briefs/Wrap-ups'
                self.assertEqual(output.count('items wait for the user'), 1)
                self.assertIn(warning + '\nRunning:\n', output)
        self.assertEqual(self.calls(), [])

    def test_pending_fyi_row_and_long_running_handover_hint(self):
        p = self.record('fyi', status='running')
        text = p.read_text()
        for payload in ('first; a', 'second ' + 'x' * 100 + '; b'):
            text = records.receipt_append(text, f'REPORT (fyi): {payload}', 'fyi')
        p.write_text(text)
        old_day = (dt.date.today() - dt.timedelta(days=2)).strftime('%Y%m%d')
        yesterday = (dt.date.today() - dt.timedelta(days=1)).strftime('%Y%m%d')
        for name, day, seat in (('long', old_day, 'worker-heavy'), ('fresh', yesterday, 'worker-heavy'),
                                ('short', old_day, 'advisor')):
            path = self.record(name, status='running', day=day)
            path.write_text(records.edit_header(path.read_text(), {'seat': seat}))
        output = self.cw('status').stdout
        self.assertIn(f'FYI pending:\n- {test_cw.DAY}/fyi | 2 FYI | latest: second {"x" * 70}...\nDetails:', output)
        hint = 'running >1d; hand over at next natural break'
        flagged = [line for line in output.splitlines() if hint in line]
        self.assertEqual(len(flagged), 1)
        self.assertIn(f'{old_day}/long.md', flagged[0])
        p.write_text(records.receipt_append(p.read_text(), 'REPORT (carried): watcher idle note to t1 [fyi<=2]', 'carried'))
        self.assertNotIn('FYI pending', self.cw('status').stdout)
        self.assertEqual(self.calls(), [])

    def test_empty_board_omits_all_three_sections(self):
        self.assertEqual(self.cw('status').stdout.splitlines(), ['Details:', 'coordinator *: - -'])
        self.assertEqual(self.cw('status', '--compact').stdout, 'Status: OK\n')

    def test_compact_keeps_queues_warnings_flags_and_even_healthy_locks(self):
        for i in range(4):
            self.record(f'draft-{i}')
        self.record('holder', status='running', terminal='worker (t8)')
        self.record('blocked', kind='step', status='blocked')
        report = self.record('report', status='approved')
        text = records.receipt_append(report.read_text(), 'REPORT (delivered): ready; log', 'delivered')
        report.write_text(records.receipt_append(text, 'REPORT (fyi): later; log', 'fyi'))
        locks = self.root / 'cowork/locks'
        locks.mkdir(exist_ok=True)
        (locks / 'cpu').write_text(f'{test_cw.DAY}/holder\t-\t-\t-\n')
        (self.root / 'cowork/.watch.lock').write_text('{}')
        output = self.cw('status', '--compact', live=True).stdout
        for label in ('Needs you:', '! 5 items wait for the user', 'Needs coordinator:', 'Running:',
                      'FYI pending:', '1 FYI | latest: later', ' ! BLOCKED: in State', ' ! unread report',
                      f'lock cpu: holder={test_cw.DAY}/holder'):
            self.assertIn(label, output)
        for hidden in ('watcher:', 'coordinator *:', 'holder.md', 'Status: OK'):
            self.assertNotIn(hidden, output)
        self.assertEqual(self.calls(), [['get', 't8', '--json']])

    def test_compact_age_threshold_uses_one_live_sample_and_effective_long_life(self):
        now = 1_800_000_000
        threshold = (now - 12 * 3600) * 1000
        old_day = (dt.date.today() - dt.timedelta(days=2)).strftime('%Y%m%d')
        def worker(name, tid, life='long', day=test_cw.DAY, state='running'):
            path = self.record(name, status=state, terminal=tid, day=day)
            path.write_text(records.edit_header(path.read_text(), {'agent': 'codex:model:high:' + life}))
        worker('boundary', 't1')
        worker('short', 't1', 'short')
        worker('old', 't1', day=old_day)
        worker('blocked', 't1', state='blocked')
        info = {'t1': dict(state='live', created_ms=threshold),
                't2': dict(state='live', created_ms=threshold - 0.5),
                't3': dict(state='live'), 't4': dict(state='finished', created_ms=threshold)}
        for i, created in enumerate((threshold + 1, True, None, -1, 0, '1', now * 1000 + 1), 5):
            info[f't{i}'] = dict(state='live', created_ms=created)
        for tid in list(info)[1:]:
            worker('worker-' + tid, tid)
        with mock.patch.dict(os.environ, HC_TERMINAL_ID='t99'), mock.patch.object(
                herdr, 'hc', side_effect=lambda _, tid, flag: info[tid]) as hc:
            with mock.patch.object(status, 'time') as clock:
                clock.time.return_value = now
                details = status.collect_status(self.root, compact=True)['Details']
                clock.time.assert_called_once_with()
            self.assertEqual(hc.call_count, len(info))
            hint = 'running >12h; hand over at next natural break'
            self.assertCountEqual([line.split('.md:')[0].split('/')[-1] for line in details if hint in line],
                                  ['boundary', 'worker-t2'])
            self.assertEqual(len([line for line in details if 'running >1d' in line]), 1)
            for options in ({}, {'compact': True, 'for_handover': True}):
                self.assertNotIn('>12h', str(status.collect_status(self.root, **options)))
        self.assertNotIn('>12h', self.cw('status', '--compact').stdout)

    def test_coordinator_flags_and_shared_terminal_observation(self):
        day = test_cw.DAY
        self.record('closed', status='closed', terminal='old (t7)',
                    state=['REPORT (undelivered): retry'])
        self.record('holder', status='running', terminal='worker (t8)')
        self.record('same-terminal', status='running', terminal='worker (t8)')
        locks = self.root / 'cowork/locks'
        locks.mkdir(exist_ok=True)
        for name in ('cpu', 'gpu'):
            (locks / name).write_text(f'{day}/holder\t-\t-\t-\n')
        (locks / 'disk').write_text(f'{day}/absent\t-\t-\t-\n')
        self.configure(get={'t8': {'state': 'finished', 'status': None}})
        output = self.cw('status', live=True).stdout
        board, details = output.split('Details:\n')
        self.assertEqual(board.split('Running:\n')[0].splitlines(), [
            'Needs coordinator:',
            f'- {day}/closed | closed | closed, live terminal, undelivered report',
            f'- lock cpu | stale holder | {day}/holder',
            f'- lock disk | stale holder | {day}/absent',
            f'- lock gpu | stale holder | {day}/holder',
        ])
        self.assertIn('t8 finished/unknown ! exited', details)
        self.assertEqual(details.count(' ! stale holder'), 3)
        self.assertCountEqual(self.calls(), [['get', 't7', '--json'], ['get', 't8', '--json']])

    def test_index_nests_only_steps_with_a_visible_same_day_parent(self):
        day = test_cw.DAY
        self.record('earlier', day='20000101')
        self.record('work')
        self.record('child', 'step', parent='work')
        self.record('closed', status='closed')
        self.record('open-child', 'step', parent='closed')
        self.record('other-day', 'step', parent='earlier')
        self.record('standalone', 'step')
        self.cw('index')
        index = (self.folder / 'INDEX.md').read_text()
        active = records.section(index, 'Active')
        dated = index.split('### ' + day + '\n')[1].split('### 20000101')[0]
        work = f'- [work]({day}/work.md) | task | advisor | draft | -'
        child = f'  - [child]({day}/child.md) | step | advisor | draft | - | parent: work'
        today = dt.date.today().isoformat()
        for body, age in ((active, f' | started {today} (0d), updated {today}'), (dated, '')):
            self.assertIn(work + age + '\n' + child + age, body)
            self.assertIn(f'\n- [other-day]({day}/other-day.md)', body)
            self.assertIn(f'\n- [standalone]({day}/standalone.md)', body)
            self.assertLess(body.index(work), body.index('\n- [other-day]'))
        self.assertIn(f'\n- [open-child]({day}/open-child.md)', active)
        self.assertIn(f'- [closed]({day}/closed.md) | task | advisor | closed | -\n  - [open-child]', dated)
        self.assertLess(index.index('### ' + day), index.index('### 20000101'))

    def test_open_task_and_step_age_across_month_and_latest_section_dates(self):
        today = dt.date.today()
        started = today.replace(day=1) - dt.timedelta(days=1)
        day = started.strftime('%Y%m%d')
        older = started - dt.timedelta(days=1)
        task = self.record('lasting', status='running', day=day, state=[
            f'{today.isoformat()}: reviewed reference 2099-01-01',
            f'{older.isoformat()} 09:00: earlier update listed last',
        ])
        task.write_text(records.receipt_append(task.read_text(),
                                              f'{older.isoformat()}: REPORT (read): older receipt', 'read'))
        step = self.record('child', 'step', status='running', parent='lasting', day=day,
                           state=[f'{older.isoformat()}: started'])
        text = records.receipt_append(step.read_text(),
                                      f'{today.isoformat()}T09:00:00Z: REPORT (read): latest receipt', 'read')
        step.write_text(records.receipt_append(text, f'{older.strftime("%Y%m%d")}: older receipt listed last', 'read'))
        stamp = dt.datetime.combine(older, dt.time(12)).timestamp()
        for path in (task, step):
            os.utime(path, (stamp, stamp))
        self.cw('index')
        index = (self.folder / 'INDEX.md').read_text()
        active = records.section(index, 'Active')
        age = f' | started {started.isoformat()} ({today.day}d), updated {today.isoformat()}'
        task_row = f'- [lasting]({day}/lasting.md) | task | advisor | running | -'
        step_row = f'  - [child]({day}/child.md) | step | advisor | running | - | parent: lasting'
        self.assertIn(task_row + age + '\n' + step_row + age, active)
        self.assertIn(task_row + '\n' + step_row + '\n', records.section(index, 'By date'))
        overview = records.section((self.root / 'cowork/README.md').read_text(), 'Active tasks')
        self.assertIn(f'- [lasting](projects/_misc/{day}/lasting.md) | advisor | running | - | 1 step' + age, overview)
        self.assertNotIn('[child]', overview)
        output = self.cw('status').stdout
        for name in ('lasting', 'child <- lasting'):
            row = next(line for line in output.splitlines() if line.startswith(f'- {day}/{name} | running |'))
            self.assertTrue(row.endswith(age), row)
        self.assertEqual(self.calls(), [])

    def test_updated_falls_back_to_local_mtime_without_valid_section_date(self):
        today = dt.date.today()
        updated = today - dt.timedelta(days=2)
        path = self.record('fallback', status='running', state=[
            '2099-02-30: invalid date', 'reference date 2099-01-01 is not an update',
        ])
        text = records.receipt_append(path.read_text(), 'REPORT (read): reference 2099-01-01', 'read')
        path.write_text(records.replace_section(text, 'Brief', '- 2099-01-01: unrelated Brief date\n\n'))
        stamp = dt.datetime.combine(updated, dt.time(0, 30)).timestamp()
        os.utime(path, (stamp, stamp))
        age = f' | started {today.isoformat()} (0d), updated {updated.isoformat()}'
        self.cw('index')
        for body in (records.section((self.folder / 'INDEX.md').read_text(), 'Active'),
                     records.section((self.root / 'cowork/README.md').read_text(), 'Active tasks'),
                     self.cw('status').stdout):
            row = next(line for line in body.splitlines() if 'fallback' in line)
            self.assertTrue(row.endswith(age), row)
        self.assertEqual(self.calls(), [])

    def test_overview_shows_newest_ten_recent_closed_rows_and_exact_remainder(self):
        today = dt.date.today()
        yesterday = (today - dt.timedelta(days=1)).strftime('%Y%m%d')
        last_week = (today - dt.timedelta(days=7)).strftime('%Y%m%d')
        self.record('outside', status='closed', day=last_week)
        self.record('closed-step', 'step', status='closed')
        self.record('active', status='running')
        for i in range(10):
            self.record(f'older-{i}', status='closed', day=yesterday)
        self.cw('index')
        overview = self.root / 'cowork/README.md'
        self.assertNotIn('more in the project INDEX pages', overview.read_text())

        self.record('first', status='closed')
        self.record('second', status='closed')
        self.cw('index')
        text = overview.read_text()
        self.assertIn('[active]', records.section(text, 'Active tasks'))
        recent = records.section(text, 'Other tasks of the last 7 days')
        rows = [line for line in recent.splitlines() if line.startswith('- ')]
        self.assertEqual([line.split(']')[0][3:] for line in rows[:-1]],
                         ['first', 'second'] + [f'older-{i}' for i in range(8)])
        self.assertEqual(rows[-1], '- ... 2 more in the project INDEX pages')
        self.assertNotIn(' | started ', recent)
        index = (self.folder / 'INDEX.md').read_text()
        for name in ('closed-step', 'outside', 'older-8', 'older-9'):
            self.assertIn(f'[{name}]', index)
