"""Project coordinator routing without live services."""
from concurrent.futures import ThreadPoolExecutor
import os
import subprocess
import sys
import unittest
from unittest import mock

import test_cw
from cwlib import cli, coords, core, handover, records


class ProjectCoordinatorTests(unittest.TestCase):
    for name in ('setUp', 'cw', 'configure', 'calls', 'clear_calls', 'install', 'new', 'snapshot'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def address(self, text):
        (self.root / 'cowork/coordinator.addr').write_text(text)

    def record(self, name, project='-', seat='advisor', kind='step', parent='-'):
        path = self.root / f'cowork/projects/{project if project != "-" else "_misc"}/{test_cw.DAY}/{name}.md'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(records.new_text(name, kind, parent, seat, project))
        return path

    def pending_beta(self):
        self.install(live=True)
        for project in ('alpha', 'beta'):
            self.cw('project', 'new', project)
        path = records.new_task_path(self.root, 'successor', project='beta', kind='seat')
        path.parent.mkdir(parents=True, exist_ok=True)
        text = records.new_text('successor', 'seat', 'coordinator', 'coordinator', 'beta', handover='project beta')
        text = records.edit_header(text, {'terminal': 'caller (t42)', 'status': 'running'})
        path.write_text(records.replace_section(text, 'Handover', '- Reason: project beta\n'))
        return path, self.root / 'cowork/coordinator.addr', {'HC_TERMINAL_ID': 't42', 'COWORK_TASK': str(path)}

    def test_fresh_first_project_not_gated_and_copies_default(self):
        self.install(live=True)
        self.assertEqual((self.root / 'cowork/coordinator.addr').read_text(), '* t1 caller\n')
        self.cw('project', 'new', 'alpha')
        self.assertEqual((self.root / 'cowork/coordinator.addr').read_text(), '* t1 caller\nalpha t1 caller\n')
        self.cw('seats')
        self.configure(accept=True)
        self.cw('handover', 'context', live=True)
        successor = self.root / f'cowork/projects/alpha/{test_cw.DAY}/coordinator-2.md'
        self.assertTrue(successor.is_file())
        self.assertEqual(records.header(successor.read_text())[0]['project'], 'alpha')

    def test_report_routing_project_fallback_misc_and_parent(self):
        self.install(live=True)
        self.cw('project', 'new', 'alpha')
        self.cw('project', 'new', 'beta')
        self.address('* t1 default\nalpha t2 alpha-coord\n')
        parent = self.record('parent', 'alpha')
        for name, project, inherited, expected in (
                ('alpha-work', 'alpha', '-', 't2'), ('fallback', 'beta', '-', 't1'),
                ('misc', '-', '-', 't1'), ('child', '-', 'parent', 't2')):
            sender = self.record(name, project, parent=inherited)
            self.clear_calls()
            self.cw('report', 'ready; evidence', live=True, env={'COWORK_TASK': str(sender)})
            self.assertEqual([c[-3] for c in self.calls() if c[0] == 'send'], [expected])

    def test_identity_and_own_task_use_any_row(self):
        self.install(live=True)
        self.cw('project', 'new', 'alpha')
        coordinator = self.record('alpha-coord', 'alpha', 'coordinator', 'seat')
        self.cw('set', coordinator, 'terminal=alpha (t2)', 'status=running')
        self.address('* t1 default\nalpha t2 alpha\nbeta t2 alpha\n')

        with mock.patch.dict(os.environ, {'HC_TERMINAL_ID': 't2'}, clear=True):
            coords.guard_coordinator_identity(self.root)
            self.assertEqual(coords.own_task(self.root), coordinator)
        with mock.patch.dict(os.environ, {'HC_TERMINAL_ID': 't99'}, clear=True):
            with self.assertRaises(core.CWError):
                coords.guard_coordinator_identity(self.root)
        self.cw('index')
        overview = (self.root / 'cowork/README.md').read_text()
        for row in ('* t1 default', 'alpha t2 alpha', 'beta t2 alpha'):
            self.assertIn(row, overview)

    def test_project_coordinator_direct_report_skips_own_copy(self):
        self.install(live=True)
        self.cw('project', 'new', 'alpha')
        coordinator = self.record('alpha-coord', 'alpha', 'coordinator', 'seat')
        peer = self.record('peer', 'alpha')
        self.cw('set', peer, 'terminal=peer (t7)')
        self.address('* t1 default\nalpha t2 alpha\n')
        result = self.cw('report', '--to', 'peer', 'ready; evidence', live=True,
                         env={'COWORK_TASK': str(coordinator), 'HC_TERMINAL_ID': 't2'})
        self.assertEqual([c[-3] for c in self.calls() if c[0] == 'send'], ['t7'])
        self.assertIn('sender is current coordinator', result.stdout)

    def test_lock_notifications_route_to_sender_project(self):
        self.install(live=True)
        self.cw('project', 'new', 'alpha')
        sender = self.record('holder', 'alpha')
        self.address('* t1 default\nalpha t2 alpha\n')
        env = {'COWORK_TASK': str(sender)}
        self.cw('lock', 'take', 'gpu', live=True, env=env)
        self.cw('lock', 'release', 'gpu', live=True, env=env)
        self.assertEqual([c[-3] for c in self.calls() if c[0] == 'send'], ['t2'])

    def test_accept_transfers_parent_rows_or_one_project(self):
        self.install(live=True)
        self.cw('project', 'new', 'alpha')
        self.cw('project', 'new', 'beta')
        successor = self.record('successor', 'alpha', 'coordinator', 'seat', 'coordinator')
        original = successor.read_text()
        for reason, expected in (
                ('context', '* t2 caller\nalpha t2 caller\nbeta t8 other\n'),
                ('tokens', '* t2 caller\nalpha t2 caller\nbeta t8 other\n'),
                ('adopt', '* t2 caller\nalpha t2 caller\nbeta t8 other\n'),
                ('project alpha', '* t1 original\nalpha t2 caller\nbeta t8 other\n')):
            self.address('* t1 original\nalpha t1 original\nbeta t8 other\n')
            text = records.replace_section(original, 'Handover', f'- Reason: {reason}\n')
            successor.write_bytes(text.replace('\n', '\r\n').encode())
            self.clear_calls()
            self.cw('handover', '--accept', '--notify', live=True,
                    env={'COWORK_TASK': str(successor), 'HC_TERMINAL_ID': 't2'})
            self.assertEqual((self.root / 'cowork/coordinator.addr').read_text(), expected)
            self.assertEqual([c[-3] for c in self.calls() if c[0] == 'send'], ['t1'])
            self.clear_calls()
            self.cw('handover', '--accept', '--notify', live=True,
                    env={'COWORK_TASK': str(successor), 'HC_TERMINAL_ID': 't2'})
            self.assertFalse(any(c[0] == 'send' for c in self.calls()))

    def test_scope_required_and_header_not_editable(self):
        self.install(live=True)
        path = self.record('successor', 'alpha', 'coordinator', 'seat', 'coordinator')
        original = path.read_text()
        env = {'COWORK_TASK': str(path), 'HC_TERMINAL_ID': 't2'}
        self.address('* t1 caller\nalpha t1 caller\nbeta t1 caller\n')
        addr = self.root / 'cowork/coordinator.addr'
        for body in ('', '- Now: first transfer\n', '- Reason: project\n',
                     '- Reason: context\n- Reason: project alpha\n'):
            path.write_text(records.replace_section(original, 'Handover', body))
            before = path.read_bytes(), addr.read_bytes()
            result = self.cw('handover', '--accept', '--notify', env=env, code=1)
            self.assertIn('handover scope', result.stderr)
            self.assertEqual(before, (path.read_bytes(), addr.read_bytes()))
        self.assertFalse(self.calls())
        for scope in ('', 'context', 'project *', 'project a b', 'all\nhandover: project alpha'):
            with self.assertRaisesRegex(core.CWError, 'handover scope'):
                records.header(original.replace('---\n', f'---\nhandover: {scope}\n', 1))
        path.write_text(records.new_text('successor', 'seat', 'coordinator', 'coordinator', handover='project alpha'))
        self.cw('set', path, 'handover=all', code=1)
        self.assertEqual(records.load_task(self.root, path)[2]['handover'], 'project alpha')

    def test_finished_name_reserved_only_for_same_day_records(self):
        path = self.record('coordinator', 'alpha', 'coordinator', 'seat')
        path.write_text(records.edit_header(path.read_text(), {'status': 'closed'}))
        name = test_cw.DAY + '-coordinator'
        live = [dict(name=name, state='finished')]
        self.assertEqual(coords.choose_name(self.root, 'coordinator', live), name)
        self.assertEqual(coords.choose_name(self.root, 'coordinator', live, True), name + '-2')
        with mock.patch.object(core, 'today', return_value='20990101') as today:
            self.assertEqual(coords.choose_name(self.root, 'coordinator', live, True), '20990101-coordinator')
            today.assert_called_once_with()

    def test_scoped_launch_accept_and_compacted_crlf_replay(self):
        self.install(live=True)
        for project in ('alpha', 'beta'):
            self.cw('project', 'new', project)
        addr = self.root / 'cowork/coordinator.addr'
        initial = addr.read_text()
        for n in range(2, 10):
            prior = self.record(f'coordinator-{n}', 'alpha', 'coordinator', 'seat')
            prior.write_text(records.edit_header(prior.read_text(), {'status': 'closed'}))
        self.configure(accept=True, live=[dict(name=test_cw.DAY + '-coordinator-9', state='finished')])
        self.cw('handover', 'project', 'beta', live=True)
        self.configure()
        path = self.root / f'cowork/projects/beta/{test_cw.DAY}/coordinator-10.md'
        _, launched, values = records.load_task(self.root, path)
        self.assertEqual(values['handover'], 'project beta')
        env = {'COWORK_TASK': str(path), 'HC_TERMINAL_ID': 't42'}
        summary = '- Now: review\n- Active: beta\n'
        for flag in ('--notify', '--no-notify'):
            # Undo the fake launcher's simulated transfer and drive the real accept path.
            self.address(initial)
            text = records.replace_section(launched, 'Handover', summary)
            text = records.receipt_append(text, 'REPORT (fyi): preparing; notes', 'fyi')
            path.write_bytes(text.replace('\n', '\r\n').encode())
            self.clear_calls()
            self.cw('handover', '--accept', flag, env=env)
            self.assertEqual(addr.read_text(), '* t1 caller\nalpha t1 caller\nbeta t42 caller\n')
            self.assertEqual([c[-3] for c in self.calls() if c[0] == 'send'], ['t1'] if flag == '--notify' else [])
            self.assertEqual(path.read_text().count('HANDOVER acceptance '), 1)
            self.assertRegex(path.read_text(), r'HANDOVER acceptance .* \[receipt: 2\]')
            text = records.replace_section(path.read_text(), 'Handover', '- Now: running\n')
            path.write_bytes(text.replace('\n', '\r\n').encode())
            self.clear_calls()
            before = self.snapshot()
            self.cw('handover', '--accept', '--notify', env=env)
            self.assertEqual(before, self.snapshot())
            self.assertFalse(any(c[0] == 'send' for c in self.calls()))

    def test_legacy_ambiguous_reasons_refuse_before_transfer_but_header_wins(self):
        path, addr, env = self.pending_beta()
        original = path.read_text()
        legacy = original.replace('handover: project beta\n', '')
        self.clear_calls()
        for candidate in ('## Handover\n- Reason: project beta', '- Reason:\tproject beta',
                          '  - Reason: project beta', '-  Reason: project beta', '- Reason : project beta',
                          '- Reason:  project beta', '- Reason: project beta '):
            with self.subTest(candidate=candidate):
                prefix = '' if candidate.endswith(' ') else '- Reason: context\n'
                text = records.replace_section(legacy, 'Handover', prefix + candidate + '\n')
                path.write_bytes(text.replace('\n', '\r\n').encode())
                before = path.read_bytes(), addr.read_bytes()
                result = self.cw('handover', '--accept', '--notify', env=env, code=1)
                self.assertIn('handover scope', result.stderr)
                self.assertEqual(before, (path.read_bytes(), addr.read_bytes()))
        self.assertFalse(self.calls())
        path.write_text(original + '## Handover\n- Reason: context\n')
        self.cw('handover', '--accept', env=env)
        self.assertEqual(addr.read_text(), '* t1 caller\nalpha t1 caller\nbeta t42 caller\n')

    def test_header_edit_rejects_all_splitlines_separators(self):
        path, addr, env = self.pending_beta()
        path.write_text(path.read_text().replace('handover: project beta\n', ''))
        before = path.read_bytes(), addr.read_bytes()
        for separator in ('\n', '\r', '\r\n', '\v', '\f', '\x1c', '\x1d', '\x1e', '\x85', '\u2028', '\u2029'):
            with self.subTest(separator=repr(separator)):
                result = self.cw('set', path, f'worktree=-{separator}handover: all', code=1)
                self.assertIn('one line', result.stderr)
                with self.assertRaisesRegex(core.CWError, 'one line'):
                    records.edit_header(path.read_text(), {'terminal': 'caller' + separator})
                self.assertEqual(before, (path.read_bytes(), addr.read_bytes()))
        self.cw('handover', '--accept', env=env)
        self.assertEqual(addr.read_text(), '* t1 caller\nalpha t1 caller\nbeta t42 caller\n')

    def test_first_lookup_preserves_concurrent_report_and_fyi_even_on_rollback(self):
        path, addr, env = self.pending_beta()
        initial, table = path.read_bytes(), addr.read_bytes()
        write = core.write

        def fail_address(root, target, *args, **kwargs):
            if target == 'cowork/coordinator.addr':
                raise OSError('address failed')
            write(root, target, *args, **kwargs)

        def lookup(verb, tid, *args, **kwargs):
            self.assertEqual((verb, tid), ('get', 't42'))
            for report in (['ready; proof.md'], ['--fyi', 'during lookup; proof.md']):
                result = subprocess.run([sys.executable, str(test_cw.CW), 'report', *report], cwd=self.root,
                                        env={**self.env, **env}, capture_output=True, text=True, timeout=8)
                self.assertEqual(result.returncode, 0, result.stderr)
            return {'address': tid, 'name': 'caller', 'state': 'live'}

        for flag in ('--notify', '--no-notify'):
            for rollback in (False, True):
                path.write_bytes(initial)
                addr.write_bytes(table)
                args = cli.parser().parse_args(['handover', '--accept', flag])
                with self.subTest(flag=flag, rollback=rollback), mock.patch.dict(os.environ, env), \
                        mock.patch.object(handover.herdr, 'hc', side_effect=lookup), \
                        mock.patch.object(handover, 'handover_pack'), \
                        mock.patch.object(handover.report, 'retry_report', return_value=(True, '')) as send, \
                        mock.patch.object(core, 'write', fail_address if rollback else write):
                    if rollback:
                        with self.assertRaisesRegex(OSError, 'address failed'):
                            handover.handover(self.root, args)
                    else:
                        self.assertEqual(handover.handover(self.root, args), 0)
                    text = path.read_text()
                    self.assertEqual(records.unresolved_reports(text, unread=True), {('coordinator', 'ready; proof.md')})
                    self.assertEqual(records.pending_fyi(text), [(2, 'during lookup; proof.md')])
                    self.assertEqual(text.count('HANDOVER acceptance '), int(not rollback))
                    self.assertEqual(send.call_count, int(flag == '--notify' and not rollback))
                    self.assertEqual(addr.read_bytes(), table if rollback else table.replace(b'beta t1 ', b'beta t42 '))

    def test_successor_binding_revalidated_after_lookup(self):
        path, addr, env = self.pending_beta()
        table = addr.read_bytes()
        changed = records.edit_header(path.read_text(), {'terminal': 'other (t9)'})
        def lookup(*args, **kwargs):
            path.write_text(changed)
            return {'address': 't42', 'name': 'caller'}
        args = cli.parser().parse_args(['handover', '--accept'])
        with mock.patch.dict(os.environ, env), mock.patch.object(handover.herdr, 'hc', side_effect=lookup):
            with self.assertRaisesRegex(core.CWError, 'changed during inspection'):
                handover.handover(self.root, args)
        self.assertEqual(path.read_text(), changed)
        self.assertEqual(addr.read_bytes(), table)
        self.assertIn('bound to another terminal', self.cw('handover', '--accept', env=env, code=1).stderr)

    def test_interrupted_address_commit_requires_inspection_on_replay(self):
        path, addr, env = self.pending_beta()
        initial, table = path.read_bytes(), addr.read_bytes()
        write = core.write
        def interrupt(root, target, *args, **kwargs):
            if target == 'cowork/coordinator.addr':
                raise KeyboardInterrupt()
            write(root, target, *args, **kwargs)
        for flag in ('--notify', '--no-notify'):
            path.write_bytes(initial)
            addr.write_bytes(table)
            args = cli.parser().parse_args(['handover', '--accept', flag])
            with mock.patch.dict(os.environ, env), mock.patch.object(core, 'write', interrupt):
                with self.assertRaises(KeyboardInterrupt):
                    handover.handover(self.root, args)
            self.assertIn('HANDOVER acceptance ', records.section(path.read_text(), 'Receipts'))
            self.assertEqual(addr.read_bytes(), table)
            for ownership in (table, table.replace(b'alpha t1 ', b'alpha t42 ')):
                addr.write_bytes(ownership)
                before = self.snapshot()
                result = self.cw('handover', '--accept', '--notify', env=env, code=1)
                self.assertIn('Inspect', result.stderr)
                self.assertNotIn('Rows:', result.stdout)
                self.assertEqual(before, self.snapshot())
                self.assertFalse(any(c[0] == 'send' for c in self.calls()))

    def test_interrupted_notify_and_legacy_ownership_are_read_only(self):
        self.install(live=True)
        path = test_cw.pending_successor(self.root)
        env = {'COWORK_TASK': str(path), 'HC_TERMINAL_ID': 't2'}
        args = cli.parser().parse_args(['handover', '--accept', '--notify'])
        with mock.patch.dict(os.environ, env), mock.patch.object(handover.report, 'retry_report',
                                                               side_effect=OSError('interrupted')):
            with self.assertRaisesRegex(OSError, 'interrupted'):
                handover.handover(self.root, args)
        text = path.read_text()
        self.assertIn('HANDOVER acceptance to t1 (pending)', records.section(text, 'Receipts'))
        for address, body, code in (('* t1 caller\n', text, 1),
                                    ('* t1 caller\nalpha t2 caller\n', records.replace_section(text, 'Receipts', ''), 0)):
            self.address(address)
            path.write_text(body)
            before = self.snapshot()
            self.cw('handover', '--accept', '--notify', env=env, code=code)
            self.assertEqual(before, self.snapshot())
            self.assertFalse(any(c[0] == 'send' for c in self.calls()))

    def test_handover_project_mode_and_multiple_project_placement(self):
        self.install(live=True)
        self.cw('project', 'new', 'alpha')
        self.cw('project', 'new', 'beta')
        self.configure(accept=True)
        self.cw('handover', 'project', 'alpha', live=True)
        successor = self.root / f'cowork/projects/alpha/{test_cw.DAY}/coordinator-2.md'
        self.assertIn('- Reason: project alpha', successor.read_text())
        self.assertEqual(coords.coordinator_rows(self.root)['*'][0], 't1')
        self.assertEqual(coords.coordinator_rows(self.root)['beta'][0], 't1')
        self.assertEqual(coords.coordinator_rows(self.root)['alpha'][0], 't42')
        self.address('* t1 caller\nalpha t1 caller\nbeta t1 caller\n')
        self.cw('handover', 'tokens', live=True)
        self.assertTrue((self.root / f'cowork/projects/_misc/{test_cw.DAY}/coordinator-3.md').is_file())

    def test_close_refuses_held_rows_even_keep_terminal(self):
        self.install(live=True)
        coordinator = self.root / f'cowork/projects/_misc/{test_cw.DAY}/coordinator.md'
        self.address('* t1 caller\nalpha t1 caller\n')
        for flags in ((), ('--keep-terminal',), ('--user-approved',)):
            before = self.snapshot()
            result = self.cw('set', coordinator, 'status=closed', *flags, live=True, code=1)
            self.assertIn('alpha', result.stderr)
            self.assertIn('*', result.stderr)
            self.assertEqual(before, self.snapshot())
        self.assertEqual(self.calls(), [])

    def test_status_flags_missing_closed_and_exited_coordinators(self):
        self.install(live=True)
        self.address('* t1 caller\nalpha t9 absent\n')
        output = self.cw('status', live=True).stdout
        self.assertIn('coordinator alpha: t9 absent !', output)
        self.assertNotIn('coordinator *: t1 caller !', output)
        self.configure(get={'t1': {'state': 'finished'}})
        self.assertIn('coordinator *: t1 caller !', self.cw('status', live=True).stdout)

    def test_flat_plans_and_dated_outputs_allow_current_commands(self):
        self.install()
        (self.root / 'docs/plans/001-unresolved.md').write_text('Unreferenced plan.\n')
        (self.root / f'output/{test_cw.DAY}/missing').mkdir(parents=True)
        self.cw('seats')

    def test_default_coordinator_owns_repo_wide_commands(self):
        self.install(live=True)
        self.cw('project', 'new', 'alpha')
        coordinator = self.record('alpha-coord', 'alpha', 'coordinator', 'seat')
        self.cw('set', coordinator, 'terminal=alpha (t2)', 'status=running')
        self.address('* t1 default\nalpha t2 alpha\n')
        env = {'HC_TERMINAL_ID': 't2', 'COWORK_TASK': str(coordinator)}
        for command in (('index',), ('lessons',), ('seat', 'set', 'advisor', 'codex', 'model', 'high'),
                        ('upgrade',), ('init', '--upgrade'),
                        ('lock', 'release', 'gpu', '--force', '--holder', test_cw.DAY + '/holder')):
            before = self.snapshot()
            result = self.cw(*command, live=True, env=env, code=1)
            self.assertIn('default (*) coordinator', result.stderr)
            self.assertEqual(before, self.snapshot())
        self.assertEqual(self.calls(), [])

    def test_concurrent_acceptance_preserves_unrelated_rows(self):
        self.install(live=True)
        for project in ('alpha', 'beta'):
            self.cw('project', 'new', project)
        parent = self.record('beta-coord', 'beta', 'coordinator', 'seat')
        self.cw('set', parent, 'terminal=beta (t2)', 'status=running')
        first = self.record('first', 'alpha', 'coordinator', 'seat', 'coordinator')
        second = self.record('second', 'beta', 'coordinator', 'seat', 'beta-coord')

        first.write_text(records.replace_section(first.read_text(), 'Handover', '- Reason: project alpha\n'))
        second.write_text(records.replace_section(second.read_text(), 'Handover', '- Reason: context\n'))
        self.address('* t1 default\nalpha t1 default\nbeta t2 beta\n')
        def accept(item):
            record, tid = item
            return self.cw('handover', '--accept', live=True,
                           env={'COWORK_TASK': str(record), 'HC_TERMINAL_ID': tid,
                                'FAKE_LOG': str(self.work / (tid + '.log'))})
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(accept, ((first, 't3'), (second, 't4'))))
        rows = coords.coordinator_rows(self.root)
        self.assertEqual({key: value[0] for key, value in rows.items()},
                         {'*': 't1', 'alpha': 't3', 'beta': 't4'})


if __name__ == '__main__':
    unittest.main()
