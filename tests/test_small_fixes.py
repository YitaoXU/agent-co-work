"""Board receipts and Codex startup update-menu regressions using fake hc."""
import datetime as dt
from unittest import TestCase, mock

import test_cw
from cwlib import records


UPDATE = ('  Update available · 0.172.0 → 0.173.0\n\n'
          '› 1. Update now\n  2. Skip\n  3. Skip until next version\n')
SKIP_SELECTED = UPDATE.replace('› 1.', '  1.').replace('  2. Skip', '› 2. Skip')
SKIP_NOTE = '- startup: skipped codex update prompt'


class SmallFixTests(TestCase):
    for name in ('cw', 'configure', 'calls', 'clear_calls', 'install', 'new'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def setUp(self):
        scratch = test_cw.SCRATCH / 'small-fixes'
        scratch.mkdir(parents=True, exist_ok=True)
        with mock.patch.object(test_cw, 'SCRATCH', scratch):
            test_cw.CWTests.setUp(self)
        self.install()


    def test_board_uses_latest_non_receipt_in_both_sections(self):
        day = test_cw.DAY
        age = f' | started {dt.date.today().isoformat()} (0d), updated 2026-12-02'
        receipts = [
            'REPORT (undelivered): done; x.md [receipt: 1]',
            'REPORT (delivered): legacy; old.md',
            '15:41 REPORT (undelivered): legacy',
            '2026-12-02: HANDOVER acceptance to t1',
            '2026-12-02 15:42: LOCK gpu released',
            '2026-12-02T07:43:01+00:00: TERMINAL t2: kill and rm succeeded',
            'other receipt [receipt: 2]',
        ]
        for name, status, work in (('decision', 'wrap-up', ['15:40 edited README']),
                                   ('running', 'running', ['older work', '15:40 checked LOCK details']),
                                   ('only-receipts', 'running', [])):
            p = self.new(name, approve=False)
            text = records.edit_header(p.read_text(), {'status': status})
            for line in work + receipts:
                text = records.state_append(text, line)
            p.write_text(text)
        output = self.cw('status').stdout
        self.assertEqual(output.split('Needs coordinator:\n')[0].splitlines(), [
            'Needs you:', f'- {day}/decision | wrap-up | 15:40 edited README' + age,
        ])
        self.assertEqual(output.split('Running:\n')[1].split('Other open:')[0].splitlines(), [
            f'- {day}/only-receipts | running | -' + age,
            f'- {day}/running | running | 15:40 checked LOCK details' + age,
        ])
        self.assertIn(f'- {day}/decision | wrap-up | undelivered report', output)
        self.assertEqual(self.calls(), [])

    def test_codex_start_skips_update_once_then_delivers_task(self):
        p = self.new(seat='worker-light')
        self.configure(waits=[{'reason': 'timeout', 'status': None},
                              {'reason': 'timeout', 'status': None}, {'status': 'idle'}],
                       screens=[UPDATE, SKIP_SELECTED, SKIP_SELECTED])
        self.cw('start', p, live=True)
        calls = self.calls()
        name = f'{test_cw.DAY}-work'
        self.assertEqual([c for c in calls if c[0] == 'keys'], [
            ['keys', 't42', 'down', '--json'],
            ['keys', 't42', 'enter', '--json'],
            ['keys', 't42', *list('/rename'), 'space', *list(name), 'enter', '--json'],
        ])
        self.assertEqual([c[0] for c in calls].count('send'), 1)
        self.assertEqual(calls[-1][:2], ['send', 't42'])
        self.assertIn('You are seat worker-light on task work', calls[-1][2])
        self.assertEqual(records.section(p.read_text(), 'State').splitlines().count(SKIP_NOTE), 1)
        self.assertIn('status: running', p.read_text())

    def test_codex_start_does_not_answer_unrecognized_update_prompts(self):
        p = self.new(seat='worker-light')
        before = p.read_bytes()
        for screen in (
                'Update available · 0.172.0 → 0.173.0\n› 1. Update now',
                'Update available\n› 1. Update now\n  2. Skip until next version',
                UPDATE.replace('Update available', 'Another menu'),
                UPDATE.replace('Skip until next version', 'Skip'),
                UPDATE.replace('› 1.', '  1.'),
                'Update available · 0.172.0 → 0.173.0\n› 1. Skip',
                'Update available · 0.172.0 → 0.173.0\n  1. View release notes\n› 2. Skip',
        ):
            with self.subTest(screen=screen):
                self.clear_calls()
                self.configure(waits=[{'status': 'blocked'}], screen=screen)
                result = self.cw('start', p, live=True, code=2)
                self.assertIn('requires user input', result.stderr)
                self.assertFalse(any(c[0] in ('keys', 'send') for c in self.calls()))
                self.assertEqual(p.read_bytes(), before)

    def test_codex_update_never_confirms_if_skip_is_not_selected(self):
        p = self.new(seat='worker-light')
        before = p.read_bytes()
        self.configure(waits=[{'status': 'blocked'}], screen=UPDATE)
        self.cw('start', p, live=True, code=2)
        self.assertEqual([c for c in self.calls() if c[0] in ('keys', 'send')],
                         [['keys', 't42', 'down', '--json']])
        self.assertEqual(p.read_bytes(), before)
