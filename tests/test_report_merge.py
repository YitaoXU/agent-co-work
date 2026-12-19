"""Plan 53: record-backed FYI reports and successor-only lock estimates."""
import re
import unittest

import test_cw
from cwlib import records


class ReportMergeTests(unittest.TestCase):
    for name in ('setUp', 'cw', 'configure', 'calls', 'clear_calls', 'install', 'new'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def sends(self):
        return [call for call in self.calls() if call[0] == 'send']

    def report(self, p, *args, **kwargs):
        return self.cw('report', *args, env={'COWORK_TASK': str(p)}, **kwargs)

    def fyi_lines(self, p):
        return [line for line in records.section(p.read_text(), 'Receipts').splitlines() if 'REPORT (fyi)' in line]

    def test_fyi_sends_nothing_records_once_and_refuses_to(self):
        self.install(live=True)
        p = self.new()
        for live in (True, False):
            with self.subTest(live=live):
                self.clear_calls()
                before = len(self.fyi_lines(p))
                result = self.report(p, '--fyi', 'submitted; out/job.log', live=live)
                self.assertEqual(self.sends(), [])
                self.assertEqual(len(self.fyi_lines(p)), before + 1)
                self.assertIn('FYI recorded', result.stdout)
        self.assertRegex(self.fyi_lines(p)[-1], r'^- REPORT \(fyi\): submitted; out/job\.log \[receipt: \d+\]$')
        before = p.read_bytes()
        result = self.report(p, '--fyi', '--to', 'peer', 'x; y', live=True, code=1)
        self.assertIn('drop --to', result.stderr)
        self.assertEqual(p.read_bytes(), before)
        self.assertEqual(self.sends(), [])

    def test_literal_carry_marker_is_refused(self):
        self.install(live=True)
        p = self.new()
        before = p.read_bytes()
        for args in (('literal; x [fyi<=99]',), ('--fyi', 'literal; x [fyi<=99]')):
            result = self.report(p, *args, live=True, code=1)
            self.assertIn('carry marker', result.stderr)
        self.assertEqual(p.read_bytes(), before)
        self.assertEqual(self.sends(), [])

    def test_plain_report_carries_pending_fyi_once_in_order(self):
        self.install(live=True)
        p = self.new()
        self.report(p, '--fyi', 'training submitted; out/a.log', live=True)
        self.report(p, '--fyi', 'endpoint ok; out/b.log', live=True)
        self.report(p, 'readers accepted; out/r.md', live=True)
        self.assertEqual([c[-3:-1] for c in self.sends()],
                         [['t1', '[work] readers accepted; out/r.md (+2 FYI: training submitted | endpoint ok)']])
        self.assertIn('REPORT (delivered): readers accepted; out/r.md [fyi<=2]', p.read_text())
        self.clear_calls()
        self.report(p, 'done; out/impl.md', live=True)
        self.assertEqual([c[-2] for c in self.sends()], ['[work] done; out/impl.md'])
        # The cut marker is not part of the report key: ack clears both deliveries.
        self.assertEqual(len(records.unresolved_reports(p.read_text(), unread=True)), 2)
        self.cw('ack', p)
        self.assertEqual(records.unresolved_reports(p.read_text(), unread=True), set())

    def test_watcher_carried_fyi_is_not_repeated_by_next_report(self):
        self.install(live=True)
        p = self.new()
        self.report(p, '--fyi', 'first; a', live=True)
        p.write_text(records.receipt_append(p.read_text(), 'REPORT (carried): watcher idle note to t1 [fyi<=1]', 'carried'))
        self.assertEqual(records.unresolved_reports(p.read_text(), unread=True), set())
        self.report(p, '--fyi', 'second; b', live=True)
        self.report(p, 'done; out/impl.md', live=True)
        self.assertEqual([c[-2] for c in self.sends()], ['[work] done; out/impl.md (+1 FYI: second)'])

    def test_failed_delivery_keeps_fyi_for_next_report(self):
        self.install(live=True)
        p = self.new()
        self.report(p, '--fyi', 'first; a', live=True)
        self.report(p, '--fyi', 'second; b', live=True)
        self.configure(fail=['send'])
        result = self.report(p, 'gate passed; g.md', live=True, code=1)
        self.assertIn('(+2 FYI: first | second)', result.stdout)
        self.assertEqual(records.pending_fyi(p.read_text())[-1][0], 2)
        self.report(p, '--fyi', 'third; c', live=True)
        self.configure()
        self.clear_calls()
        self.report(p, 'gate passed; g.md', live=True)
        self.assertEqual([c[-2] for c in self.sends()], ['[work] gate passed; g.md (+3 FYI: first | second | third)'])
        numbers = [int(re.search(r'\[receipt: (\d+)\]', line)[1]) for line in self.fyi_lines(p)]
        self.assertIn(f'gate passed; g.md [fyi<={max(numbers)}]', p.read_text())
        self.assertEqual(records.pending_fyi(p.read_text()), [])
        # The retried delivery clears the earlier undelivered receipt of the same report.
        self.assertEqual(records.unresolved_reports(p.read_text()), set())

    def test_pending_fyi_is_not_unread_for_status_close_or_watch(self):
        self.install(live=True)
        p = self.new(kind='step')
        self.cw('set', p, 'terminal=worker (t7)', 'status=running', live=True)
        self.report(p, '--fyi', 'submitted; out/job.log', live=True)
        text = p.read_text()
        self.assertEqual(records.unresolved_reports(text), set())
        self.assertEqual(records.unresolved_reports(text, unread=True), set())  # watcher exit alert still fires
        status = self.cw('status', live=True).stdout
        self.assertNotIn('undelivered', status)
        self.assertNotIn('unread', status)
        self.clear_calls()
        self.cw('set', p, 'status=closed', live=True)
        self.assertIn(['kill', 't7', '--json'], self.calls())

    def test_flush_routes_to_coordinator_at_send_time(self):
        self.install(live=True)
        p = self.new()
        self.report(p, '--fyi', 'submitted; out/job.log', live=True)
        address = self.root / 'cowork/coordinator.addr'
        address.write_text(address.read_text().replace(' t1 ', ' t2 '))
        self.clear_calls()
        self.report(p, 'done; out/r.md', live=True)
        self.assertEqual([c[-3:-1] for c in self.sends()], [['t2', '[work] done; out/r.md (+1 FYI: submitted)']])

    def test_long_fyi_sets_are_capped_on_one_line(self):
        self.install(live=True)
        p = self.new()
        for n in range(1, 6):
            self.report(p, '--fyi', f'step {n}; out/{n}.log', live=True)
        self.report(p, 'done; out/r.md', live=True)
        message = self.sends()[-1][-2]
        self.assertEqual(message, '[work] done; out/r.md (+5 FYI: step 1 | step 2 | step 3 ...; rest in Receipts)')
        self.assertNotIn('\n', message)


class ExpectRoutingTests(unittest.TestCase):
    for name in ('setUp', 'cw', 'configure', 'calls', 'clear_calls', 'install', 'new'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def lock(self, action, *args, task, **kwargs):
        return self.cw('lock', action, 'gpu', *args, env={'COWORK_TASK': str(task)}, live=True, **kwargs)

    def sends(self):
        return [call for call in self.calls() if call[0] == 'send']

    def fields(self):
        return (self.root / 'cowork/locks/gpu').read_text().strip().split('\t')

    def test_expect_goes_to_live_successor_else_coordinator(self):
        self.install(live=True)
        a, b = self.new('holder'), self.new('nexttask')
        self.cw('set', b, 'terminal=next (t9)')
        self.lock('take', task=a)
        cases = (('no successor', None, {}, 't1'),
                 ('live successor', 'nexttask', {}, 't9'),
                 ('finished successor', 'nexttask', {'get': {'t9': {'state': 'finished'}}}, 't1'))
        for label, successor, config, target in cases:
            with self.subTest(label):
                self.cw('lock', 'next', 'gpu', successor or '-', live=True)
                self.configure(**config)
                self.clear_calls()
                before = a.read_bytes()
                self.lock('expect', label, task=a)
                self.assertEqual([c[-3] for c in self.sends()], [target])
                self.assertEqual(self.fields()[2], label)
                self.assertEqual(a.read_bytes(), before)
                if label == 'finished successor':
                    self.assertIn('not notified: terminal t9 is not live; coordinator only', self.sends()[0][-2])
        self.configure()
        self.clear_calls()
        self.lock('release', task=a)  # release is unchanged: successor and coordinator
        self.assertEqual([c[-3] for c in self.sends()], ['t9', 't1'])

    def test_expect_failed_notice_still_records_estimate_and_exits_three(self):
        self.install(live=True)
        a = self.new('holder')
        self.lock('take', task=a)
        self.configure(fail=['send'])
        result = self.lock('expect', 'soon', task=a, code=3)
        self.assertIn('Relay to coordinator:', result.stdout)
        self.assertEqual(self.fields()[2], 'soon')


if __name__ == '__main__':
    unittest.main()
