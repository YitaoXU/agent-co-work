"""Project coordinator routing without live services."""
from concurrent.futures import ThreadPoolExecutor
import os
import unittest
from unittest import mock

import test_cw


class ProjectCoordinatorTests(unittest.TestCase):
    for name in ('setUp', 'cw', 'configure', 'calls', 'clear_calls', 'install', 'new', 'snapshot', 'module'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def address(self, text):
        (self.root / 'cowork/coordinator.addr').write_text(text)

    def record(self, name, project='-', seat='advisor', kind='step', parent='-'):
        module = self.module()
        path = self.root / f'cowork/projects/{project if project != "-" else "_misc"}/{test_cw.DAY}/{name}.md'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(module.new_text(name, kind, parent, seat, project))
        return path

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
        self.assertEqual(self.module().header(successor.read_text())[0]['project'], 'alpha')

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
            self.assertEqual([c[1] for c in self.calls() if c[0] == 'send'], [expected])

    def test_identity_and_own_task_use_any_row(self):
        self.install(live=True)
        self.cw('project', 'new', 'alpha')
        coordinator = self.record('alpha-coord', 'alpha', 'coordinator', 'seat')
        self.cw('set', coordinator, 'terminal=alpha (t2)', 'status=running')
        self.address('* t1 default\nalpha t2 alpha\nbeta t2 alpha\n')
        module = self.module()
        with mock.patch.dict(os.environ, {'HC_TERMINAL_ID': 't2'}, clear=True):
            module.guard_coordinator_identity(self.root)
            self.assertEqual(module.own_task(self.root), coordinator)
        with mock.patch.dict(os.environ, {'HC_TERMINAL_ID': 't99'}, clear=True):
            with self.assertRaises(module.CWError):
                module.guard_coordinator_identity(self.root)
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
        self.assertEqual([c[1] for c in self.calls() if c[0] == 'send'], ['t7'])
        self.assertIn('sender is current coordinator', result.stdout)

    def test_lock_notifications_route_to_sender_project(self):
        self.install(live=True)
        self.cw('project', 'new', 'alpha')
        sender = self.record('holder', 'alpha')
        self.address('* t1 default\nalpha t2 alpha\n')
        env = {'COWORK_TASK': str(sender)}
        self.cw('lock', 'take', 'gpu', live=True, env=env)
        self.cw('lock', 'release', 'gpu', live=True, env=env)
        self.assertEqual([c[1] for c in self.calls() if c[0] == 'send'], ['t2'])

    def test_accept_transfers_parent_rows_or_one_project(self):
        self.install(live=True)
        self.cw('project', 'new', 'alpha')
        self.cw('project', 'new', 'beta')
        successor = self.record('successor', 'alpha', 'coordinator', 'seat', 'coordinator')
        module = self.module()
        for reason, expected in (
                ('context', '* t2 caller\nalpha t2 caller\nbeta t8 other\n'),
                ('project alpha', '* t1 original\nalpha t2 caller\nbeta t8 other\n')):
            self.address('* t1 original\nalpha t1 original\nbeta t8 other\n')
            successor.write_text(module.replace_section(successor.read_text(), 'Handover', f'- Reason: {reason}\n'))
            self.clear_calls()
            self.cw('handover', '--accept', live=True,
                    env={'COWORK_TASK': str(successor), 'HC_TERMINAL_ID': 't2'})
            self.assertEqual((self.root / 'cowork/coordinator.addr').read_text(), expected)
            self.assertEqual([c[1] for c in self.calls() if c[0] == 'send'], ['t1'])
            self.clear_calls()
            self.cw('handover', '--accept', live=True,
                    env={'COWORK_TASK': str(successor), 'HC_TERMINAL_ID': 't2'})
            self.assertFalse(any(c[0] == 'send' for c in self.calls()))

    def test_handover_project_mode_and_multiple_project_placement(self):
        self.install(live=True)
        self.cw('project', 'new', 'alpha')
        self.cw('project', 'new', 'beta')
        self.configure(accept=True)
        self.cw('handover', 'project', 'alpha', live=True)
        successor = self.root / f'cowork/projects/alpha/{test_cw.DAY}/coordinator-2.md'
        self.assertIn('- Reason: project alpha', successor.read_text())
        self.assertEqual(self.module().coordinator_rows(self.root)['*'][0], 't1')
        self.assertEqual(self.module().coordinator_rows(self.root)['beta'][0], 't1')
        self.assertEqual(self.module().coordinator_rows(self.root)['alpha'][0], 't42')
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
        module = self.module()
        first.write_text(module.replace_section(first.read_text(), 'Handover', '- Reason: project alpha\n'))
        self.address('* t1 default\nalpha t1 default\nbeta t2 beta\n')
        def accept(item):
            record, tid = item
            return self.cw('handover', '--accept', live=True,
                           env={'COWORK_TASK': str(record), 'HC_TERMINAL_ID': tid,
                                'FAKE_LOG': str(self.work / (tid + '.log'))})
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(accept, ((first, 't3'), (second, 't4'))))
        rows = module.coordinator_rows(self.root)
        self.assertEqual({key: value[0] for key, value in rows.items()},
                         {'*': 't1', 'alpha': 't3', 'beta': 't4'})


if __name__ == '__main__':
    unittest.main()
