"""Status, project index and overview presentation through the CLI."""
import datetime as dt
import os
from unittest import TestCase, mock

import test_cw
from cwlib import records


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
            'Other open:',
            f'- {day}/coordinator | running | project=_misc',
            f'- {day}/queued | draft | project=_misc',
            'Details:',
            'Observed: roots=4 standalone=1 seats=0 unknown_terminals=0 worktrees=0 locks=0/0 native_helpers=unmeasured',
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
        self.assertEqual(len(output.split('Running:\n')[1].split('Other open:\n')[0].splitlines()), 5)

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
        self.record('coordinator', kind='seat', status='closed')
        self.assertEqual(self.cw('status').stdout.splitlines(), ['Details:', 'coordinator *: - -'])
        self.assertEqual(self.cw('status', '--compact').stdout, 'Status: OK\n')

    def test_observed_capacity_in_both_views_without_extra_probes_or_directories(self):
        task = self.record('root', status='running', terminal='t1', day='20000101')
        child = self.record('child', 'step', status='running', parent='root', terminal='t1')
        closed = self.record('past', status='closed', terminal='t2')
        for path in (task, child, closed):
            tree = 'old' if path == closed else 'shared'
            path.write_text(records.edit_header(path.read_text(), {'worktree': '.worktrees/' + tree}))
        self.record('orphan', 'step', parent='past', terminal='t3')
        self.record('missing', 'step', parent='absent', terminal='t4')
        self.record('solo', 'step')
        self.configure(get={'t3': {'state': 'finished'}, 't4': {'state': 'unknown'}})
        before = set(self.root.rglob('*'))
        for options in ((), ('--compact',)):
            self.clear_calls()
            offline = self.cw('status', *options).stdout
            self.assertIn('Observed: roots=1 standalone=3 seats=0 unknown_terminals=4 worktrees=1 locks=0/0', offline)
            self.assertEqual(self.calls(), [])
            live = self.cw('status', *options, live=True).stdout
            self.assertIn('Observed: roots=1 standalone=3 seats=1 unknown_terminals=1 worktrees=1 locks=0/0', live)
            self.assertCountEqual(self.calls(), [['get', f't{i}', '--json'] for i in range(1, 5)])
        self.assertEqual(set(self.root.rglob('*')), before)

    def test_observed_counts_next_even_on_free_lock_and_unavailable_terminal(self):
        self.record('holder', status='running', terminal='t8')
        self.record('next', 'step', parent='holder')
        directory = self.root / 'cowork/locks'
        directory.mkdir(exist_ok=True)
        for name, holder in [('cpu', test_cw.DAY + '/holder'), ('gpu', '-')]:
            (directory / name).write_text(f'{holder}\t-\t-\t{test_cw.DAY}/next\n')
        self.configure(fail=['get'])
        output = self.cw('status', '--compact', live=True).stdout
        self.assertIn('Observed: roots=1 standalone=0 seats=0 unknown_terminals=1 worktrees=0 locks=1/2', output)
        self.assertEqual(self.calls(), [['get', 't8', '--json']])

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

    def test_compact_age_uses_calendar_days_and_effective_life_only(self):
        for name, days, life, state in (('today', 0, 'long', 'running'), ('yesterday', 1, 'long', 'running'),
                                        ('old', 2, 'long', 'running'), ('short', 2, 'short', 'running'),
                                        ('blocked', 2, 'long', 'blocked')):
            day = (dt.date.today() - dt.timedelta(days=days)).strftime('%Y%m%d')
            path = self.record(name, status=state, terminal='t1', day=day)
            path.write_text(records.edit_header(path.read_text(), {'agent': 'codex:model:high:' + life}))
        self.configure(get={'t1': {'created_ms': 1}})
        output = self.cw('status', '--compact', live=True).stdout
        self.assertNotIn('>12h', output)
        hints = [line for line in output.splitlines() if 'hand over at next natural break' in line]
        self.assertEqual(len(hints), 1)
        self.assertIn('/old.md: t1 live/idle ! running >1d', hints[0])
        self.assertEqual(self.calls(), [['get', 't1', '--json']])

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
        self.assertIn(f'Other open:\n- {day}/coordinator | running | project=_misc', board)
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

    def test_index_links_steps_on_resolved_parent_and_lists_orphans(self):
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
        active = records.section(index, 'Open tasks')
        self.assertIn(f'[work]({day}/work.md) · 1 step: [child]({day}/child.md)', active)
        self.assertIn(f'[earlier](20000101/earlier.md) · 1 step: [other-day]({day}/other-day.md)', active)
        self.assertIn(f'[closed]({day}/closed.md) · 1 step: [open-child]({day}/open-child.md)', index)
        self.assertIn(f'Open steps without a parent: [standalone]({day}/standalone.md)', index)
        self.assertNotIn('parent: work', index)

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
        age = f' | started {started.isoformat()} ({today.day}d), updated {today.isoformat()}'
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
        for body in (records.section((self.root / 'cowork/README.md').read_text(), 'Active tasks'),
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
        self.assertNotIn('[closed-step]', index)
        self.assertIn('[closed-step]', (self.folder / f'index/{test_cw.DAY[:6]}.md').read_text())
        for name in ('outside', 'older-8', 'older-9'):
            self.assertIn(f'[{name}]', index)

    def test_title_result_and_close_reminder(self):
        args = ('--seat', 'advisor', '--kind', 'task', '--title')
        for bad in ('cut #short', 'two\nlines'):
            self.cw('new', 'sample', *args, bad, code=1)
        self.cw('new', 'sample', *args, 'Issue#3')
        task = self.folder / test_cw.DAY / 'sample.md'
        self.assertEqual(records.header(task.read_text())[0]['title'], 'Issue#3')
        before = task.read_bytes()
        for bad in ('result=skip\t#tail', 'title=two\rlines'):
            self.cw('set', task, 'status=closed', bad, code=1)
            self.assertEqual(task.read_bytes(), before)
        result = self.cw('set', task, 'status=closed')
        self.assertEqual(result.stderr.splitlines(), [
            f'Add a result: cowork/cw set {task.relative_to(self.root)} result="One sentence about the outcome"'])
        self.cw('set', task, 'title=Compare A | B', 'result=A | B tied')
        self.assertNotIn('Add a result', self.cw('set', self.record('check', 'step'), 'status=closed').stderr)
        old = self.record('long-job', day='20000101')
        self.assertNotIn('Add a result', self.cw('set', old, 'status=closed', 'result=Done').stderr)
        summary = f'output/_misc/{test_cw.DAY}/sample/summary.md'
        (self.root / summary).parent.mkdir(parents=True)
        (self.root / summary).touch()
        self.cw('index')
        index = (self.folder / 'INDEX.md').read_text()
        self.assertIn(r'| Compare A \| B | A \| B tied | [sample]', index)
        self.assertIn(f'`{summary}`', index)
        self.assertIn(f'| {dt.date.today()} | — | Done | [long-job](20000101/long-job.md)', index)

    def test_legacy_index_sentences_and_thirty_most_recent_closures(self):
        for i in range(28):
            self.record(f'new-{i}', status='closed')
        long_job = self.record('new-close', day='20000101')
        self.cw('set', long_job, 'status=closed', 'result=Done')
        for days, result in ((40, '- **Result:** [Good](note.md) | `OK`'), (41, '- 结果：' + '好' * 101)):
            day = (dt.date.today() - dt.timedelta(days=days)).strftime('%Y%m%d')
            task = self.record('example', day=day, status='closed')
            text = task.read_text().replace('title:\nresult:\n', '')
            text = records.replace_section(text, 'Goal', '- **Try** `a_b` | test。Next sentence.\n')
            text = records.replace_section(text, 'Wrap-up', '- Other\n' + result + '\n- Result: ignored\n')
            task.write_text(text)
        before = {p: p.read_bytes() for p in records.task_paths(self.root)}
        self.cw('index')
        index = (self.folder / 'INDEX.md').read_text()
        self.assertIn(r'| Try a_b \| test。 | Good \| OK |', index)
        self.assertIn('## Recently closed', index)
        self.assertIn('[new-close]', index)
        self.assertEqual(sum(line.startswith('| 20') for line in index.splitlines()), 30)
        self.assertNotIn('Next sentence', index)
        self.assertNotIn('ignored', index)
        self.assertNotIn('好', index)
        self.assertIn(f'(index/{day[:6]}.md)', index)
        self.assertIn('好' * 99 + '… |', (self.folder / f'index/{day[:6]}.md').read_text())
        self.assertEqual(before, {p: p.read_bytes() for p in before})

    def test_long_section_warnings_and_plan_data_rows(self):
        self.cw('project', 'new', 'demo')
        hub = self.root / 'cowork/projects/demo/README.md'
        rows = ''.join(f'| {i} | short |\n' for i in range(20))
        for path in (self.record('open'), self.record('done', status='closed'), hub):
            text = path.read_text()
            for title in (('Decisions',) if path == hub else ('Goal', 'State', 'Handover', 'Receipts')):
                body = '\n'.join(title[0] * size for size in (300, 301, 333)) + '\n'
                text = records.replace_section(text, title, body)
            path.write_text(text)
        hub.write_text(hub.read_text().replace('## Resources', rows + '## Resources'))
        self.assertNotIn('Plan has', self.cw('lint').stdout)
        hub.write_text(hub.read_text().replace('## Resources', '| ' + 'x' * 301 + ' |\n## Resources'))
        warnings = [line for line in self.cw('lint').stdout.splitlines() if 'over 300 characters' in line]
        self.assertEqual(len(warnings), 5, warnings)
        for title in ('Goal', 'State', 'Handover', 'Decisions'):
            self.assertEqual(sum(f'{title} 2 over 300 characters (longest 333)' in line for line in warnings), 1)
        self.assertTrue(any('Plan has 21 rows (guideline 20), 1 over 300 characters (longest 305)' in line
                            for line in warnings))
