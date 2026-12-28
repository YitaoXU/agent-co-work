"""Operational regressions; all terminal actions use the isolated fake hc."""
import os
import unittest
from unittest import mock

import test_cw
from cwlib import cli, core, records


class OpsTests(unittest.TestCase):
    for name in ('setUp', 'cw', 'configure', 'calls', 'clear_calls', 'install', 'new', 'snapshot'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def coordinator(self):
        return self.root / f'cowork/projects/_misc/{test_cw.DAY}/coordinator.md'

    def test_handover_requires_summary_without_mutating_files(self):
        self.install(live=True)
        p = self.coordinator()

        p.write_text(records.replace_section(p.read_text(), 'State', ''))
        for body in ('', '- Read outgoing coordinator record: previous.md\n- Reason: context\n',
                     '- Launch prompt: automated instructions\n'):
            p.write_text(records.replace_section(p.read_text(), 'Handover', body))
            for reason in ('context', 'tokens'):
                with self.subTest(body=body, reason=reason):
                    before = self.snapshot()
                    self.clear_calls()
                    result = self.cw('handover', reason, live=True, code=1)
                    self.assertIn('session summary', result.stderr)
                    self.assertEqual(before, self.snapshot())
                    self.assertFalse(any(c[0] in ('run', 'send', 'kill', 'rm') for c in self.calls()))

    def test_handover_prints_and_records_exact_prompt(self):
        self.install(live=True)
        self.configure(accept=True)
        result = self.cw('handover', 'context', live=True)
        launch = next(c for c in self.calls() if c[0] == 'run')
        prompt = launch[-1]
        self.assertEqual(result.stdout.splitlines()[0], prompt)
        self.assertIn('restate', prompt)
        self.assertIn('chat language', prompt)
        self.assertIn('without re-deriving', prompt)
        name = launch[launch.index('--name') + 1]
        successor = self.root / f'cowork/projects/_misc/{name[:8]}/{name[9:]}.md'
        self.assertIn('- Launch prompt: ' + prompt + '\n', records.section(successor.read_text(), 'Handover'))

    def test_close_worker_live_terminal_and_wrap_up(self):
        self.install(live=True)
        p = self.new(kind='step')
        self.cw('set', p, 'terminal=worker (t7)', 'status=wrap-up', live=True)
        self.assertEqual(self.calls(), [])
        result = self.cw('set', p, 'status=closed', live=True)
        self.assertEqual(self.calls(), [['get', 't7', '--json'], ['kill', 't7', '--json'], ['rm', 't7', '--json']])
        text = p.read_text()
        self.assertIn('status: closed', text)
        self.assertIn('terminal: worker (t7)', text)
        self.assertRegex(text, r'- \d{4}-\d\d-\d\dT.*: TERMINAL t7: kill and rm succeeded')
        self.assertEqual(text.count('TERMINAL t7:'), 1)

    def test_close_removed_terminal_without_action_or_receipt(self):
        self.install(live=True)
        p = self.new(kind='step')
        self.cw('set', p, 'terminal=worker (t7)')
        original = p.read_text()
        error = {'kind': 'not_found', 'message': 'terminal does not exist'}
        for config in ({'get': {'t7': {'error': error}}}, {'errors': {'get': [error]}}):
            with self.subTest(config=config):
                p.write_text(original)
                self.configure(**config)
                self.clear_calls()
                result = self.cw('set', p, 'status=closed', live=True)
                self.assertEqual(result.stdout + result.stderr, '')
                self.assertEqual(self.calls(), [['get', 't7', '--json']])
                self.assertEqual(p.read_text(), records.edit_header(original, {'status': 'closed'}, p))

    def test_close_other_terminal_lookup_errors_preserve_record(self):
        self.install(live=True)
        p = self.new(kind='step')
        self.cw('set', p, 'terminal=worker (t7)')
        for kind in ('unavailable', 'permission_denied'):
            self.configure(errors={'get': [{'kind': kind, 'message': 'cannot inspect terminal'}]})
            self.clear_calls()
            before = self.snapshot()
            self.cw('set', p, 'status=closed', live=True, code=1)
            self.assertEqual(before, self.snapshot())
            self.assertEqual(self.calls(), [['get', 't7', '--json']])

    def test_close_refuses_working_or_unread_without_changes(self):
        self.install(live=True)
        p = self.new(kind='step')
        self.cw('set', p, 'terminal=worker (t7)')
        original = p.read_text()

        for outcome in ('working', 'undelivered', 'delivered'):
            with self.subTest(outcome=outcome):
                p.write_text(original)
                self.configure(get={'t7': {'status': {'state': outcome if outcome == 'working' else 'idle'}}})
                if outcome != 'working':
                    p.write_text(records.receipt_append(p.read_text(), f'REPORT ({outcome}): result; evidence', outcome))
                before = self.snapshot()
                self.clear_calls()
                self.cw('set', p, 'status=closed', live=True, code=1)
                self.assertEqual(before, self.snapshot())
                self.assertFalse(any(c[0] in ('kill', 'rm') for c in self.calls()))
        self.cw('ack', p)
        self.cw('set', p, 'status=closed', live=True)

    def test_keep_terminal_skips_close_checks_and_coordinator_needs_consent(self):
        self.install(live=True)
        p = self.new(kind='step')
        self.cw('set', p, 'terminal=worker (t7)')
        self.cw('report', 'pending; evidence', env={'COWORK_TASK': str(p)}, code=1)
        self.clear_calls()
        self.cw('set', p, 'status=closed', '--keep-terminal')
        self.assertEqual(self.calls(), [])
        (self.root / 'cowork/coordinator.addr').write_text('* t8 successor\n')
        for seat in ('coordinator', 'coordinator-alt'):
            with self.subTest(seat=seat):
                coordinator = self.coordinator()
                self.cw('set', coordinator, 'seat=' + seat)
                self.clear_calls()
                result = self.cw('set', coordinator, 'status=closed', live=True)
                self.assertIn("user's consent", result.stdout)
                self.assertEqual(self.calls(), [])
                self.cw('set', coordinator, 'status=closed', '--user-approved', live=True)
                self.assertEqual([c[0] for c in self.calls()], ['get', 'kill', 'rm'])
                self.assertIn('user approval: --user-approved', coordinator.read_text())

    def test_close_failure_records_partial_outcome_and_preserves_header(self):
        self.install(live=True)
        p = self.new(kind='step')
        self.cw('set', p, 'terminal=worker (t7)')
        self.configure(fail=['rm'])
        result = self.cw('set', p, 'status=closed', live=True, code=1)
        self.assertIn('header unchanged', result.stderr)
        self.assertIn('status: draft', p.read_text())
        self.assertIn('TERMINAL t7: kill; failed:', p.read_text())
        self.assertEqual([c[0] for c in self.calls()], ['get', 'kill', 'rm'])

    def reviewed_worker(self):
        self.install(live=True)
        path = self.new(kind='step')
        text = records.edit_header(path.read_text(), dict(terminal='worker (t7)', status='running'))
        text = records.receipt_append(text, 'REPORT (fyi): started; log', 'fyi')
        text = records.receipt_append(text, 'REPORT (delivered): done; path [fyi<=1]', 'delivered')
        text = records.receipt_append(text, 'REPORT to peer (t6) (delivered): sent; [detail: "literal"] '
                                           '[detail: ""]', 'delivered')
        path.write_text(text)
        return path

    def test_ack_close_prints_reads_and_complete_wrap_up_after_commit(self):
        path = self.reviewed_worker()
        wrap = ['- result ' + str(i) for i in range(11)] + ['- Branches and worktrees: feature retained for review']
        path.write_text(records.replace_section(path.read_text(), 'Wrap-up', '\n'.join(wrap) + '\n'))
        result = self.cw('set', path, 'status=closed', '--ack', live=True, env={'COWORK_TASK': str(self.coordinator())})
        self.assertEqual(result.stdout.splitlines(), ['REPORT (read): done; path',
                         'REPORT to peer (read): sent; [detail: "literal"] [detail: ""]', 'Wrap-up:', *wrap])
        _, text, header = records.load_task(self.root, path)
        self.assertEqual(header['status'], 'closed')
        self.assertEqual(records.pending_fyi(text), [])
        self.assertFalse(records.unresolved_reports(text, unread=True))
        self.assertIn('TERMINAL t7: kill and rm succeeded', text)
        self.assertEqual([c[0] for c in self.calls()], ['get', 'kill', 'rm'])
        empty = self.new('nothing', kind='step')
        self.assertEqual(self.cw('set', empty, 'status=closed', '--ack').stdout, '')
        self.assertNotIn('## Receipts', empty.read_text())

    def test_ack_close_guards_before_terminal_actions_and_offline_keep(self):
        path = self.reviewed_worker()
        before = path.read_bytes()
        self.assertIn('--ack requires status=closed.', self.cw('set', path, 'status=blocked', '--ack', code=1).stderr)
        fake = self.new('task', seat='coordinator')
        for env in ({'HC_TERMINAL_ID': 't9'}, {'COWORK_TASK': str(fake)},
                    {'COWORK_TASK': str(path), 'COWORK_SEAT': 'coordinator'},
                    {'COWORK_TASK': str(self.coordinator()), 'HC_TERMINAL_ID': 't9'},
                    {'COWORK_TASK': str(self.coordinator()), 'COWORK_SEAT': 'coordinator-alt'},
                    {'COWORK_SEAT': 'worker-heavy'}):
            with self.subTest(env=env):
                self.cw('set', path, 'status=closed', '--ack', live=True, env=env, code=1)
                self.cw('ack', path, live=True, env=env, code=1)
                self.assertEqual(before, path.read_bytes())
        self.cw('set', path, 'status=closed', '--ack', code=1)
        self.assertEqual(before, path.read_bytes())
        self.cw('set', path, 'status=closed', '--ack', '--keep-terminal')
        self.assertFalse(records.unresolved_reports(path.read_text(), unread=True))
        self.assertIn('status: closed', path.read_text())
        self.assertIn('already closed', self.cw('set', path, 'status=closed', '--ack', live=True, code=1).stderr)
        self.assertFalse(self.calls())

    def test_ack_close_still_requires_delivery_no_monitor_released_rows_and_consent(self):
        path = self.reviewed_worker()
        close = ('status=closed', '--ack')
        text = path.read_text()
        path.write_text(records.receipt_append(text, 'REPORT (undelivered): failed; log', 'undelivered'))
        for extra in ((), ('--keep-terminal',)):
            result = self.cw('set', path, *close, *extra, live=True, code=1)
            self.assertIn('undelivered', result.stderr)
            self.assertNotIn('REPORT (read)', path.read_text())
        path.write_text(text)
        self.cw('monitor', 'add', path, '--every', '1m', code=1)  # Offline watcher startup.
        self.assertIn('monitor installed', self.cw('set', path, *close, live=True, code=1).stderr)
        self.assertNotIn('REPORT (read)', path.read_text())
        coord = self.coordinator()
        self.assertIn('holds rows', self.cw('set', coord, *close, '--user-approved', live=True, code=1).stderr)
        (self.root / 'cowork/coordinator.addr').write_text('* t8 successor\n')
        self.assertIn('--user-approved', self.cw('set', coord, *close, env={'HC_TERMINAL_ID': 't8'}, code=1).stderr)
        self.assertNotIn('status: closed', coord.read_text())
        self.assertFalse(self.calls())

    def test_ack_close_working_or_failed_rm_does_not_acknowledge(self):
        path = self.reviewed_worker()
        before = path.read_text()
        self.configure(get={'t7': {'status': {'state': 'working'}}})
        result = self.cw('set', path, 'status=closed', '--ack', live=True, code=1)
        self.assertIn('working', result.stderr)
        self.assertEqual(path.read_text(), before)
        self.configure(fail=['rm'])
        result = self.cw('set', path, 'status=closed', '--ack', live=True, code=1)
        self.assertIn('header unchanged', result.stderr)
        _, text, header = records.load_task(self.root, path)
        self.assertIn('TERMINAL t7: kill; failed:', text)
        self.assertEqual(header['status'], 'running')
        self.assertEqual(records.section(text, 'Receipts'), records.section(before, 'Receipts'))
        self.assertNotIn('REPORT (read)', result.stdout + text)

    def test_ack_close_final_write_failure_leaves_only_terminal_outcome(self):
        path = self.reviewed_worker()
        write = core.write
        writes = []
        def fail_final(root, target, text, **kwargs):
            writes.append(text)
            if 'status: closed' in text:
                raise OSError('final write failed')
            write(root, target, text, **kwargs)
        args = cli.parser().parse_args(['set', str(path), 'status=closed', '--ack'])
        with mock.patch.dict(os.environ, {'HC_TERMINAL_ID': 't1'}), mock.patch.object(
                core, 'write', side_effect=fail_final), self.assertRaisesRegex(OSError, 'final write failed'):
            cli.cmd_set(self.root, args)
        self.assertEqual(len(writes), 2)
        self.assertEqual(path.read_text(), writes[0])
        self.assertIn('kill and rm succeeded', writes[0])
        self.assertIn('status: running', writes[0])
        self.assertNotIn('REPORT (read)', writes[0])
        self.assertIn('REPORT (read)', writes[1])

    def test_status_closed_live_and_precise_blockers(self):
        self.install(live=True)
        p = self.new(kind='step')
        self.cw('set', p, 'terminal=worker (t7)', 'status=closed', '--keep-terminal')
        self.assertIn('! closed, live terminal', self.cw('status', live=True).stdout)
        self.cw('set', p, 'status=running')

        for state, blocked in (
                ('- quoted worker BLOCKED: old\n', False),
                ('- Note: BLOCKED: quoted\n', False),
                ('- BLOCKED: real\n', True),
                ('- 2026-11-30 12:00:01 UTC: BLOCKED: real\n', True),
                ('- BLOCKED: old\n- UNBLOCKED: resolved\n', False),
                ('- BLOCKED: old\n- 2026-11-30: UNBLOCKED: resolved\n', False),
                ('- UNBLOCKED: resolved\n- BLOCKED: again\n', True)):
            p.write_text(records.replace_section(p.read_text(), 'State', state))
            self.assertEqual('BLOCKED: in State' in self.cw('status', live=True).stdout, blocked, state)
        p.write_text(records.replace_section(p.read_text(), 'State', ''))
        self.cw('set', p, 'status=blocked', 'terminal=-')
        self.assertIn('BLOCKED:', self.cw('status').stdout)

    def test_closed_status_ignores_unread_and_removed_terminals_but_keeps_failures(self):
        self.install(live=True)
        p = self.new(kind='step')
        self.cw('set', p, 'terminal=worker (t7)', 'status=closed', '--keep-terminal')

        original = records.state_append(p.read_text(), 'BLOCKED: historical stop')
        for legacy in (True, False):
            for outcome in ('delivered', 'undelivered'):
                line = f'REPORT ({outcome}): historical result; evidence'
                text = (records.state_append(original, line) if legacy
                        else records.receipt_append(original, line, outcome))
                p.write_text(text)
                for terminal in ('live', 'finished', 'removed'):
                    with self.subTest(legacy=legacy, outcome=outcome, terminal=terminal):
                        info = ({'error': {'kind': 'not_found', 'message': 'terminal does not exist'}}
                                if terminal == 'removed' else
                                {'state': terminal, 'status': {'state': 'blocked'}})
                        self.configure(get={'t7': info})
                        output = self.cw('status', live=True).stdout
                        rows = [line for line in output.splitlines() if p.name in line]
                        expected = terminal == 'live' or outcome == 'undelivered'
                        self.assertEqual(bool(rows), expected)
                        if rows:
                            flags = rows[0].split(' ! ', 1)[1]
                            expected_flags = (['closed, live terminal'] if terminal == 'live' else [])
                            if outcome == 'undelivered':
                                expected_flags.append('undelivered report')
                            self.assertEqual(flags, ', '.join(expected_flags))
                            self.assertNotIn('not_found', rows[0])
                            self.assertNotIn('terminal does not exist', rows[0])
                            if terminal == 'removed':
                                self.assertEqual(rows[0], f'{p.relative_to(self.root)}: t7 ! undelivered report')
                        self.assertEqual(p.read_text(), text)
        # Suppression is presentation-only: close still refuses unread reports,
        # and non-closed records still expose them.
        p.write_text(records.state_append(original, 'REPORT (delivered): historical result; evidence'))
        self.configure()
        before = p.read_bytes()
        self.cw('set', p, 'status=closed', live=True, code=1)
        self.assertEqual(p.read_bytes(), before)
        self.cw('set', p, 'status=running')
        self.assertIn('unread report', self.cw('status', live=True).stdout)

    def test_coordinator_direct_report_omits_copy_and_has_one_stdout_line(self):
        self.install(live=True)
        peer = self.new('peer', kind='step')
        self.cw('set', peer, 'terminal=peer (t7)')
        self.configure(send_errors=[{'kind': 'busy', 'message': 'busy'}, None])
        result = self.cw('report', '--to', 'peer', 'ready; evidence', live=True,
                         env={'COWORK_TASK': str(self.coordinator())})
        self.assertEqual([c[-3] for c in self.calls() if c[0] == 'send'], ['t7', 't7'])
        self.assertEqual(len(result.stdout.splitlines()), 1)
        self.assertIn('attempt 2/3', result.stderr)
        self.assertNotIn('attempt', result.stdout)
        receipts = records.section(self.coordinator().read_text(), 'Receipts')
        self.assertIn('REPORT to peer (t7) (delivered)', receipts)
        self.assertIn('sender is current coordinator', result.stdout)
        self.assertNotIn('REPORT (fyi)', receipts)

    def test_receipts_order_legacy_retries_ack_and_lint(self):
        self.install(live=True)
        p = self.new(kind='step')

        text = records.state_append(p.read_text(), 'REPORT (undelivered): legacy; evidence')
        text = records.state_append(text, 'REPORT (delivered): legacy; evidence')
        p.write_text(text)
        self.assertEqual(records.unresolved_reports(text), set())
        self.assertEqual(records.unresolved_reports(text, unread=True), {('coordinator', 'legacy; evidence')})
        self.cw('ack', p)
        self.assertIn('nothing pending', self.cw('ack', p).stdout)
        env = {'COWORK_TASK': str(p)}
        for i in range(11):
            self.cw('report', f'result {i}; evidence', live=True, env=env)
        self.assertNotIn('State has', self.cw('lint').stdout)
        text = p.read_text()
        self.assertLess(text.index('## State'), text.index('## Receipts'))
        self.assertLess(text.index('## Receipts'), text.index('## Wrap-up'))
        self.cw('report', 'result 0; evidence', env=env, code=1)
        self.assertIn(('coordinator', 'result 0; evidence'), records.unresolved_reports(p.read_text()))
        self.cw('report', 'result 0; evidence', live=True, env=env)
        self.assertEqual(records.unresolved_reports(p.read_text()), set())
        self.cw('ack', p)
        self.assertEqual(records.unresolved_reports(p.read_text(), unread=True), set())

    def test_new_refuses_noncoordinator_before_worktree_or_file_writes(self):
        self.install()
        for seat in ('worker-heavy', 'auditor', 'discussion', 'custom-worker'):
            before = self.snapshot()
            result = self.cw('new', 'audit', '--kind', 'step', '--seat', 'auditor', '--worktree',
                             env={'COWORK_SEAT': seat}, code=1)
            self.assertIn('only the coordinator creates records', result.stderr)
            self.assertEqual(before, self.snapshot())
        for i, seat in enumerate(('', 'coordinator', 'coordinator-alt')):
            self.cw('new', 'allowed-' + str(i), '--kind', 'step', '--seat', 'auditor',
                    env={'COWORK_SEAT': seat})

