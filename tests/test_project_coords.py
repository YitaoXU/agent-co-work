"""Project coordinator routing and transitional migration, without live services."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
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

    def test_old_address_gates_but_unresolved_and_kept_paths_do_not(self):
        self.install()
        self.address('- -\n')
        result = self.cw('seats', code=1)
        self.assertEqual(result.stderr, 'cw: Legacy record layout; run cowork/cw migrate-layout.\n')
        plans = self.root / 'docs/plans'
        (plans / '001-unresolved.md').write_text('Unreferenced plan.\n')
        outputs = self.root / f'output/{test_cw.DAY}/missing'
        outputs.mkdir(parents=True)
        result = self.cw('migrate-layout', '--apply')
        self.assertIn('unresolved', result.stdout.lower())
        self.cw('seats')
        result = self.cw('migrate-layout')
        self.assertIn('nothing to do', result.stdout)

    def test_default_coordinator_owns_repo_wide_commands(self):
        self.install(live=True)
        self.cw('project', 'new', 'alpha')
        coordinator = self.record('alpha-coord', 'alpha', 'coordinator', 'seat')
        self.cw('set', coordinator, 'terminal=alpha (t2)', 'status=running')
        self.address('* t1 default\nalpha t2 alpha\n')
        env = {'HC_TERMINAL_ID': 't2', 'COWORK_TASK': str(coordinator)}
        for command in (('index',), ('lessons',), ('seat', 'set', 'advisor', 'codex', 'model', 'high'),
                        ('upgrade',), ('init', '--upgrade'), ('migrate-layout',),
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

    def migration_fixture(self):
        self.install()
        self.cw('project', 'new', 'alpha')
        task = self.record('work', 'alpha')
        plan = self.root / 'docs/plans/007-work.md'
        plan.write_text('Plan cites output/' + test_cw.DAY + '/work/result.txt\n')
        task.write_text(task.read_text() + '\nPlan: docs/plans/007-work.md\n'
                        + f'Result: output/{test_cw.DAY}/work/result.txt\n')
        (self.root / 'docs/plans/README.md').write_text(
            '# Plans\n\n| # | Plan | Brief | State |\n|---|---|---|---|\n'
            '| 007 | [Work](007-work.md) | - | Running. Detailed history remains in the log. |\n')
        output = self.root / f'output/{test_cw.DAY}/work'
        output.mkdir(parents=True)
        (output / 'result.txt').write_text('Executed result: immutable.\n')
        closed = self.record('old-coord', seat='coordinator', kind='seat', parent='work')
        module = self.module()
        closed.write_text(module.edit_header(closed.read_text(), {'status': 'closed'})
                          + '\nHistorical docs/plans/007-work.md\n')
        self.address('- -\n')
        return task, plan, output, closed

    def test_migration_plan_apply_prefix_links_and_closed_header_only(self):
        task, plan, output, closed = self.migration_fixture()
        old_closed = closed.read_text()
        before = self.snapshot()
        planned = self.cw('migrate-layout').stdout
        self.assertIn('Retained citation: docs/plans/007-work.md', planned)
        self.assertIn(f'Retained citation: {closed.relative_to(self.root)}', planned)
        self.assertEqual(before, self.snapshot())
        result = self.cw('migrate-layout', '--apply', env={'PATH': ''})
        self.assertIn('lsof unavailable', result.stdout)
        self.assertFalse((self.root / '.git').exists())
        self.assertFalse(plan.exists())
        self.assertFalse(output.exists())
        self.assertIn('docs/plans/alpha/007-work.md', task.read_text())
        self.assertIn(f'output/alpha/{test_cw.DAY}/work/result.txt', task.read_text())
        moved_closed = closed.parent.parent.parent / 'alpha' / closed.parent.name / closed.name
        expected = self.module().edit_header(old_closed, {'project': 'alpha'})
        self.assertEqual(moved_closed.read_text(), expected)
        moved_plan = plan.parent / 'alpha' / plan.name
        self.assertEqual(moved_plan.read_bytes(), before[plan.relative_to(self.root).as_posix()][0])
        index = (moved_plan.parent / 'README.md').read_text()
        self.assertIn('[Work](007-work.md)', index)
        self.assertIn('Next free number: 008', index)
        self.assertNotIn('Detailed history', index)
        manifest = (self.root / 'cowork/projects/MOVED.tsv').read_text()
        self.assertIn(f'output/{test_cw.DAY}/work\toutput/alpha/{test_cw.DAY}/work\n', manifest)
        after = self.snapshot()
        self.assertEqual(self.cw('migrate-layout', '--apply').stdout, 'nothing to do\n')
        self.assertEqual(after, self.snapshot())
        self.cw('seats')

    def test_keep_is_invocation_local_and_manifest_can_extend(self):
        task, plan, output, closed = self.migration_fixture()
        self.cw('migrate-layout', '--apply', '--keep', 'outputs', '--keep', 'plans')
        self.assertTrue(plan.exists())
        self.assertTrue(output.exists())
        self.cw('seats')
        result = self.cw('migrate-layout')
        self.assertIn(f'output/{test_cw.DAY}/work -> output/alpha/', result.stdout)
        self.assertIn('docs/plans/007-work.md -> docs/plans/alpha/', result.stdout)
        self.cw('migrate-layout', '--apply')
        self.assertFalse(output.exists())
        self.assertFalse(plan.exists())

    def test_output_migration_uses_latest_record_on_or_before_output_date(self):
        self.install()
        for day, project in (('20260102', 'alpha'), ('20260104', 'beta'), ('20260106', 'gamma')):
            self.cw('project', 'new', project)
            record = self.record('work', project)
            destination = record.parent.parent / day / 'work.md'
            destination.parent.mkdir(exist_ok=True)
            record.rename(destination)
        parent = self.record('parent', 'alpha')
        parent.rename(parent.parent.parent / '20260102/parent.md')
        for name, inherited in (('child', 'parent'), ('misc', '-')):
            record = self.record(name, parent=inherited)
            destination = record.parent.parent / '20260102' / (name + '.md')
            destination.parent.mkdir(exist_ok=True)
            record.rename(destination)
        expected = {'20260102/work': 'alpha', '20260103/work': 'alpha',
                    '20260104/work': 'beta', '20260105/work': 'beta',
                    '20260103/child': 'alpha', '20260103/misc': '_misc'}
        unresolved = ('20260101/work', '20260105/missing')
        for relative in (*expected, *unresolved):
            output = self.root / 'output' / relative
            output.mkdir(parents=True)
            (output / 'result.txt').write_text('Unchanged evidence.\n')
        before = self.snapshot()
        result = self.cw('migrate-layout').stdout
        self.assertEqual(before, self.snapshot())
        for relative, project in expected.items():
            self.assertIn(f'output/{relative} -> output/{project}/{relative}', result)
        for relative in unresolved:
            self.assertIn(f'Unresolved output: output/{relative}', result)
        self.cw('migrate-layout', '--apply')
        manifest = (self.root / 'cowork/projects/MOVED.tsv').read_text()
        for relative, project in expected.items():
            self.assertIn(f'output/{relative}\toutput/{project}/{relative}\n', manifest)
            self.assertEqual((self.root / 'output' / project / relative / 'result.txt').read_text(),
                             'Unchanged evidence.\n')
        for relative in unresolved:
            self.assertTrue((self.root / 'output' / relative).is_dir())
        self.assertIn('nothing to do', self.cw('migrate-layout').stdout)

    def test_retained_citations_count_files_per_output_directory_and_record(self):
        task, plan, output, closed = self.migration_fixture()
        citation = 'docs/plans/007-work.md\n' * 2
        groups = {output: 3, self.root / f'output/alpha/{test_cw.DAY}/history': 2,
                  self.root / 'output/old-history': 2}
        for folder, count in groups.items():
            for number in range(count):
                path = folder / 'nested' / f'{number}.txt'
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(citation)
        before = self.snapshot()
        result = self.cw('migrate-layout').stdout
        self.assertEqual(before, self.snapshot())
        for folder, count in groups.items():
            self.assertIn(f'Retained citation: {folder.relative_to(self.root)} ({count} citing file(s))', result)
        self.assertIn(f'Retained citation: {closed.relative_to(self.root)} (1 citing file(s))', result)
        self.assertNotIn('/nested/', result)

    def test_partial_apply_retains_gate_and_resumes(self):
        self.migration_fixture()
        module = self.module()
        original = module.write
        failed = []
        def fail_once(root, path, text, **kwargs):
            if str(path).endswith('docs/plans/README.md') and not failed:
                failed.append(True)
                raise OSError('simulated interrupted migration')
            return original(root, path, text, **kwargs)
        with mock.patch.object(module, 'write', side_effect=fail_once), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(OSError, 'interrupted migration'):
                module.migrate_layout(self.root, apply=True)
        self.assertEqual((self.root / 'cowork/coordinator.addr').read_text(), '- -\n')
        self.assertIn('Legacy record layout', self.cw('seats', code=1).stderr)
        self.cw('migrate-layout', '--apply')
        self.assertFalse((self.root / 'cowork/projects/MIGRATING.json').exists())
        self.cw('seats')
        self.assertIn('docs/plans/alpha/007-work.md',
                      (self.root / f'cowork/projects/alpha/{test_cw.DAY}/work.md').read_text())

    def test_migration_refuses_open_output_and_collision_before_mutation(self):
        task, plan, output, closed = self.migration_fixture()
        module = self.module()
        before = self.snapshot()
        for code in (0, 1, 2):
            with self.subTest(code=code), mock.patch.object(module.subprocess, 'run', return_value=argparse.Namespace(
                    returncode=code, stdout='p123\nf3\n', stderr='')) as run:
                with self.assertRaisesRegex(module.CWError, 'open output'):
                    module.migrate_layout(self.root, apply=True)
                self.assertEqual(run.call_args.args[0], ['lsof', '-Fpf', '+D', str(output)])
            self.assertEqual(before, self.snapshot())
        destination = self.root / f'output/alpha/{test_cw.DAY}/work'
        destination.mkdir(parents=True)
        before = self.snapshot()
        self.assertIn('destination exists', self.cw('migrate-layout', '--apply', code=1).stderr)
        self.assertEqual(before, self.snapshot())

    def test_lsof_without_process_records_allows_absence_and_notes_errors(self):
        module = self.module()
        for code, stdout, stderr, note in ((1, '', '', False), (0, '', '', False),
                                          (1, '', 'cannot inspect', True),
                                          (2, '', '', True), (1, 'COMMAND PID NAME\n', '', True)):
            with self.subTest(code=code, stdout=stdout, stderr=stderr):
                stream = io.StringIO()
                with mock.patch.object(module.subprocess, 'run', return_value=argparse.Namespace(
                        returncode=code, stdout=stdout, stderr=stderr)), contextlib.redirect_stdout(stream):
                    module.migration_open_output(self.root)
                self.assertEqual('best effort' in stream.getvalue(), note)

    def test_interrupted_output_second_pass_gates_table_install_and_preserves_records(self):
        task, plan, output, closed = self.migration_fixture()
        self.cw('migrate-layout', '--apply', '--keep', 'outputs')
        self.cw('set', task, 'status=approved')
        module = self.module()
        self.assertFalse(module.legacy_layout(self.root))
        original = module.write
        def fail_record_write(root, path, text, **kwargs):
            if Path(path) == task:
                raise OSError('simulated second pass interruption')
            return original(root, path, text, **kwargs)
        with mock.patch.object(module, 'write', side_effect=fail_record_write), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(OSError, 'second pass interruption'):
                module.migrate_layout(self.root, apply=True)
        journal = self.root / 'cowork/projects/MIGRATING.json'
        self.assertTrue(journal.exists())
        self.assertFalse(module.legacy_layout(self.root))
        before = self.snapshot()
        for command in (('seats',), ('set', task, 'status=draft'), ('upgrade', '--apply'),
                        ('init', '--upgrade', '--apply')):
            result = self.cw(*command, code=1)
            self.assertIn('Incomplete migration; run cowork/cw migrate-layout --apply.', result.stderr)
            self.assertEqual(before, self.snapshot())
        self.cw('migrate-layout')
        self.assertEqual(before, self.snapshot())
        self.cw('migrate-layout', '--apply')
        self.assertFalse(journal.exists())
        self.assertEqual(module.header(task.read_text())[0]['status'], 'approved')
        self.assertIn(f'output/alpha/{test_cw.DAY}/work/result.txt', task.read_text())
        self.assertEqual((self.root / f'output/alpha/{test_cw.DAY}/work/result.txt').read_text(),
                         'Executed result: immutable.\n')
        self.cw('seats')
        after = self.snapshot()
        self.assertEqual(self.cw('migrate-layout', '--apply').stdout, 'nothing to do\n')
        self.assertEqual(after, self.snapshot())

    def test_failed_final_address_write_keeps_journal_until_successful_resume(self):
        self.migration_fixture()
        self.cw('migrate-layout', '--apply', '--keep', 'outputs')
        module = self.module()
        original = module.write
        def fail_address_write(root, path, text, **kwargs):
            if str(path).endswith('cowork/coordinator.addr'):
                raise OSError('simulated address write failure')
            return original(root, path, text, **kwargs)
        with mock.patch.object(module, 'write', side_effect=fail_address_write), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(OSError, 'address write failure'):
                module.migrate_layout(self.root, apply=True)
        journal = self.root / 'cowork/projects/MIGRATING.json'
        self.assertTrue(journal.exists())
        before = self.snapshot()
        self.assertIn('Incomplete migration', self.cw('seats', code=1).stderr)
        self.assertEqual(before, self.snapshot())
        self.cw('migrate-layout', '--apply')
        self.assertFalse(journal.exists())
        self.assertEqual((self.root / 'cowork/coordinator.addr').read_text(), '* - -\nalpha - -\n')
        self.cw('seats')

    def test_multi_project_plan_stays_unresolved(self):
        self.install()
        for project in ('alpha', 'beta'):
            self.cw('project', 'new', project)
            task = self.record(project + '-work', project)
            task.write_text(task.read_text() + '\nPlan: docs/plans/001-shared.md\n')
        plan = self.root / 'docs/plans/001-shared.md'
        plan.write_text('Shared plan.\n')
        self.address('- -\n')
        result = self.cw('migrate-layout', '--apply')
        self.assertIn('projects: alpha, beta', result.stdout)
        self.assertTrue(plan.exists())
        self.cw('seats')

    def test_history_with_unclosed_markdown_is_bounded(self):
        self.migration_fixture()
        history = self.root / 'output/history.log'
        history.write_text('[truncated](' + 'x' * 100000 + '\n')
        result = subprocess.run([sys.executable, str(test_cw.CW), 'migrate-layout'],
                                cwd=self.root, env=self.env, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(history.read_text().startswith('[truncated]('))

    def test_plan_index_preserves_reserved_numbers_and_columns(self):
        self.migration_fixture()
        index = self.root / 'docs/plans/alpha/README.md'
        index.write_text(index.read_text().replace('Next free number: 001', 'Next free number: 020'))
        self.cw('migrate-layout', '--apply')
        self.assertIn('Next free number: 020', index.read_text())
        self.assertIn('| # | Plan | Brief | State |', index.read_text())


if __name__ == '__main__':
    unittest.main()
