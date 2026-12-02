"""Status, project index and overview presentation through the CLI."""
import datetime as dt
from unittest import TestCase, mock

import test_cw


class StatusBoardTests(TestCase):
    for name in ('cw', 'configure', 'calls', 'clear_calls', 'install', 'module'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def setUp(self):
        scratch = test_cw.SCRATCH / 'status-board'
        scratch.mkdir(parents=True, exist_ok=True)
        with mock.patch.object(test_cw, 'SCRATCH', scratch):
            test_cw.CWTests.setUp(self)
        self.install()
        self.cli = self.module()
        self.folder = self.root / 'cowork/projects/_misc'

    def record(self, name, kind='task', status='draft', parent='-', day=test_cw.DAY,
               state=(), terminal='-'):
        path = self.folder / day / (name + '.md')
        path.parent.mkdir(parents=True, exist_ok=True)
        text = self.cli.new_text(name, kind, parent, 'advisor')
        text = self.cli.edit_header(text, {'status': status, 'terminal': terminal})
        for line in state:
            text = self.cli.state_append(text, line)
        path.write_text(text)
        return path

    def test_offline_board_order_latest_state_and_details(self):
        day = test_cw.DAY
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
        report.write_text(self.cli.receipt_append(report.read_text(), 'REPORT (delivered): ready', 'delivered'))

        expected = [
            'Needs you:',
            f'- {day}/blocked | running | BLOCKED: choose input',
            f'- {day}/decision | wrap-up | -',
            f'- {day}/draft | draft | {latest}',
            f'- {day}/stopped | blocked | awaiting input',
            'Needs coordinator:',
            f'- {day}/report | approved | unread report',
            'Running:',
            f'- {day}/blocked <- decision | running | BLOCKED: choose input',
            f'- {day}/resumed <- draft | running | UNBLOCKED: resumed',
            'Details:',
            f'cowork/projects/_misc/{day}/blocked.md: - Herdr unavailable ! BLOCKED: in State',
            f'cowork/projects/_misc/{day}/report.md: - Herdr unavailable ! unread report',
            f'cowork/projects/_misc/{day}/stopped.md: - Herdr unavailable ! BLOCKED: in State',
            'coordinator *: - -',
        ]
        self.assertEqual(self.cw('status').stdout.splitlines(), expected)
        self.assertEqual(self.calls(), [])

    def test_empty_board_omits_all_three_sections(self):
        self.assertEqual(self.cw('status').stdout.splitlines(), ['Details:', 'coordinator *: - -'])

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
        active = self.cli.section(index, 'Active')
        dated = index.split('### ' + day + '\n')[1].split('### 20000101')[0]
        work = f'- [work]({day}/work.md) | task | advisor | draft | -'
        child = f'  - [child]({day}/child.md) | step | advisor | draft | - | parent: work'
        for body in (active, dated):
            self.assertIn(work + '\n' + child, body)
            self.assertIn(f'\n- [other-day]({day}/other-day.md)', body)
            self.assertIn(f'\n- [standalone]({day}/standalone.md)', body)
            self.assertLess(body.index(work), body.index('\n- [other-day]'))
        self.assertIn(f'\n- [open-child]({day}/open-child.md)', active)
        self.assertIn(f'- [closed]({day}/closed.md) | task | advisor | closed | -\n  - [open-child]', dated)
        self.assertLess(index.index('### ' + day), index.index('### 20000101'))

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
        self.assertIn('[active]', self.cli.section(text, 'Active tasks'))
        recent = self.cli.section(text, 'Other tasks of the last 7 days')
        rows = [line for line in recent.splitlines() if line.startswith('- ')]
        self.assertEqual([line.split(']')[0][3:] for line in rows[:-1]],
                         ['first', 'second'] + [f'older-{i}' for i in range(8)])
        self.assertEqual(rows[-1], '- ... 2 more in the project INDEX pages')
        index = (self.folder / 'INDEX.md').read_text()
        for name in ('closed-step', 'outside', 'older-8', 'older-9'):
            self.assertIn(f'[{name}]', index)
