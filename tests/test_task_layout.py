"""Project-grouped records and the one-time, offline layout migration."""
import argparse
import contextlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest import mock, skipUnless
import test_cw


class TaskLayoutTests(unittest.TestCase):
    for name in ('setUp', 'cw', 'configure', 'calls', 'clear_calls', 'install', 'new', 'snapshot', 'module'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def record(self, name, *args):
        result = self.cw('new', name, '--kind', 'step', '--seat', 'advisor', *args)
        return self.root / result.stdout.strip()

    def legacy(self):
        self.install()
        seat = self.root / f'cowork/projects/_misc/{test_cw.DAY}/coordinator.md'
        old = self.root / f'cowork/{test_cw.DAY}/coordinator.md'
        old.parent.mkdir()
        seat.rename(old)
        return old

    def old_record(self, name, day=None, **values):
        path = self.root / f'cowork/{day or test_cw.DAY}/{name}.md'
        path.parent.mkdir(parents=True, exist_ok=True)
        module = self.module()
        text = module.new_text(name, 'task', '-', 'advisor')
        path.write_text(module.edit_header(text, values))
        return path

    def old_project(self, name='campaign'):
        path = self.root / f'cowork/projects/{name}.md'
        path.write_text(self.module().render('project.md', project=name))
        return path

    def test_identity_collision_and_project_fixed_at_creation(self):
        self.install()
        for project in ('alpha', 'beta'):
            self.cw('project', 'new', project)
        task = self.record('work', '--project', 'alpha')
        module = self.module()
        task.write_text(module.edit_header(task.read_text(), {'task': 'renamed'}))
        self.assertEqual(module.task_identity(self.root, task), f'{test_cw.DAY}/work')
        self.assertEqual(module.resolve_task(self.root, task, f'{test_cw.DAY}/work'), task)
        self.assertEqual(module.resolve_task(self.root, task, task.relative_to(self.root).as_posix()), task)
        before = self.snapshot()
        self.cw('new', 'work', '--kind', 'task', '--seat', 'advisor', '--project', 'beta', code=1)
        for project in ('alpha', 'beta', '-'):
            self.assertIn('fixed at creation', self.cw('set', task, 'project=' + project, code=1).stderr)
        self.assertEqual(before, self.snapshot())

    def test_step_placement_cross_folder_same_day_then_latest_parent(self):
        self.install()
        for project in ('alpha', 'beta'):
            self.cw('project', 'new', project)
        parent = self.record('parent', '--project', 'beta')
        older = self.root / 'cowork/projects/alpha/20000101/parent.md'
        older.parent.mkdir(parents=True, exist_ok=True)
        older.write_bytes(parent.read_bytes())
        child = self.record('child', '--parent', 'parent')
        self.assertEqual(child.parent, parent.parent)
        module = self.module()
        sender = self.root / f'cowork/projects/_misc/{test_cw.DAY}/sender.md'
        self.assertEqual(module.resolve_task(self.root, sender, 'parent'), parent)
        self.cw('new', 'conflict', '--kind', 'step', '--seat', 'advisor', '--parent', 'parent', '--project', 'alpha', code=1)
        parent.unlink()
        self.assertEqual(module.resolve_task(self.root, sender, 'parent'), older)
        next_child = self.record('next-child', '--parent', 'parent')
        self.assertEqual(next_child.parent.parent, older.parent.parent)

    def test_legacy_gate_is_one_line_and_help_remains_available(self):
        self.legacy()
        before = self.snapshot()
        for args in (('status',), ('lint',), ('index',), ('lessons',), ('seats',), ('init',),
                     ('new', 'work', '--kind', 'task', '--seat', 'advisor')):
            result = self.cw(*args, code=1)
            self.assertEqual(result.stdout, '')
            self.assertEqual(result.stderr, 'cw: Legacy record layout; run cowork/cw migrate-layout.\n')
        self.cw('--help')
        self.cw('status', '--help')
        self.assertEqual(before, self.snapshot())

    def test_legacy_project_alone_triggers_gate(self):
        self.install()
        self.old_project()
        self.cw('seats', code=1)
        self.cw('migrate-layout', '--apply')
        self.cw('lint')

    def test_non_git_plan_apply_manifest_links_and_idempotence(self):
        seat = self.legacy()
        project = self.old_project()
        parent = self.old_record('parent', project='campaign')
        child = self.old_record('child', kind='step', parent='parent')
        closed = self.old_record('closed', status='closed')
        archive = self.root / 'cowork/projects/archive/campaign-history.md'
        archive.parent.mkdir()
        archive.write_text('Historical citation: cowork/' + test_cw.DAY + '/parent.md\n')
        link = f'cowork/{test_cw.DAY}/parent.md'
        for record in (project, parent, child, closed):
            record.write_text(record.read_text() + f'\nReference: `{link}`\n')
        project.write_text(project.read_text() + f'[parent](../{test_cw.DAY}/parent.md#state)\n[doc](../../guides/reference.md)\n')
        parent.write_text(parent.read_text() + '[child](child.md#goal)\n')
        agents = self.root / 'AGENTS.md'
        agents.write_text(agents.read_text().replace('<!-- agent-co-work:end -->', link + '\n<!-- agent-co-work:end -->') + '\nOutside: ' + link + '\n')
        for path in ('cowork/lessons/retained.md', 'output/retained.md', 'docs/retained.md'):
            target = self.root / path
            target.parent.mkdir(exist_ok=True)
            target.write_text(link)
        before = self.snapshot()
        plan = self.cw('migrate-layout').stdout
        self.assertIn('(project source: header)', plan)
        self.assertIn('(project source: parent)', plan)
        self.assertIn('(project source: _misc)', plan)
        self.assertEqual(before, self.snapshot())
        # No Git or Herdr executable is needed for either plan or apply.
        self.cw('migrate-layout', '--apply', env={'PATH': ''})
        self.assertFalse((self.root / '.git').exists())
        self.assertFalse((self.root / f'cowork/{test_cw.DAY}').exists())
        destination = self.root / f'cowork/projects/campaign/{test_cw.DAY}/parent.md'
        readme = self.root / 'cowork/projects/campaign/README.md'
        self.assertIn(destination.relative_to(self.root).as_posix(), readme.read_text())
        self.assertIn(f'[parent]({test_cw.DAY}/parent.md#state)', readme.read_text())
        self.assertIn('[doc](../../../guides/reference.md)', readme.read_text())
        self.assertIn('[child](child.md#goal)', destination.read_text())
        self.assertIn('1 step', (self.root / 'cowork/README.md').read_text())
        manifest = self.root / 'cowork/projects/MOVED.tsv'
        rows = manifest.read_text().splitlines()
        self.assertEqual(rows[0], 'old\tnew')
        self.assertEqual(len(rows), 7)
        for row in rows[1:]:
            old, new = row.split('\t')
            self.assertFalse((self.root / old).exists())
            self.assertTrue((self.root / new).is_file())
        for old, new in ((closed, self.root / f'cowork/projects/_misc/{test_cw.DAY}/closed.md'),
                         (archive, self.root / 'cowork/projects/campaign/history.md')):
            self.assertEqual(before[old.relative_to(self.root).as_posix()][0], new.read_bytes())
        for path in ('cowork/lessons/retained.md', 'output/retained.md', 'docs/retained.md'):
            self.assertEqual(before[path], self.snapshot()[path])
        self.assertTrue(agents.read_text().endswith('Outside: ' + link + '\n'))
        after = self.snapshot()
        self.assertEqual(self.cw('migrate-layout', '--apply').stdout, 'nothing to do\n')
        self.assertEqual(after, self.snapshot())
        self.cw('lint')

    def test_migration_refuses_running_or_blocked_assigned_tasks_but_allows_seats(self):
        seat = self.legacy()
        module = self.module()
        seat.write_text(module.edit_header(seat.read_text(), {'terminal': 'coordinator (t1)', 'status': 'running'}))
        record = self.old_record('active', terminal='work (t2)')
        for kind in ('task', 'step'):
            for status in ('running', 'blocked'):
                record.write_text(module.edit_header(record.read_text(), {'kind': kind, 'status': status}))
                before = self.snapshot()
                for flags in ((), ('--apply',)):
                    self.assertIn('active task/step terminal', self.cw('migrate-layout', *flags, code=1).stderr)
                    self.assertEqual(before, self.snapshot())
        record.write_text(module.edit_header(record.read_text(), {'terminal': '-'}))
        self.cw('migrate-layout', '--apply')

    def test_projectless_handover_parent_cycle_stays_in_misc(self):
        seat = self.legacy()
        other = self.old_record('successor', kind='seat', parent='coordinator')
        seat.write_text(self.module().edit_header(seat.read_text(), {'parent': 'successor'}))
        self.cw('migrate-layout', '--apply')
        for name in ('coordinator', 'successor'):
            self.assertTrue((self.root / f'cowork/projects/_misc/{test_cw.DAY}/{name}.md').is_file())

    def test_migrated_running_seats_keep_stale_caller_environment_working(self):
        old = self.legacy()
        module = self.module()
        old_text = module.edit_header(old.read_text(), {'terminal': 'caller (t1)'})
        old.write_text(module.replace_section(module.replace_section(old_text, 'Handover', ''), 'State', ''))
        self.old_record('second-seat', kind='seat', status='running', terminal='second (t8)')
        self.old_record('closed-seat', kind='seat', status='closed', terminal='old (t9)')
        (self.root / 'cowork/coordinator.addr').write_text('t1 caller\n')
        env = {'COWORK_TASK': str(old)}
        script = self.root / 'cowork/cw'
        plan = self.cw('migrate-layout', env=env, script=script)
        self.assertNotIn('COWORK_TASK for ', plan.stdout)
        result = self.cw('migrate-layout', '--apply', env=env, script=script)
        mapped = self.root / f'cowork/projects/_misc/{test_cw.DAY}/coordinator.md'
        notices = [line for line in result.stdout.splitlines() if line.startswith('COWORK_TASK for ')]
        self.assertEqual(notices, [f'COWORK_TASK for coordinator: {mapped}',
                                  f'COWORK_TASK for second-seat: {mapped.with_name("second-seat.md")}'])
        self.assertEqual(self.calls(), [])
        manifest = self.root / 'cowork/projects/MOVED.tsv'
        manifest_bytes = manifest.read_bytes()
        for caller in (str(old), old.relative_to(self.root).as_posix()):
            env = {'COWORK_TASK': caller}
            results = [self.cw('report', 'migration ready; evidence', live=True, env=env, script=script),
                       self.cw('ack', mapped, live=True, env=env, script=script),
                       self.cw('lock', 'take', 'gpu', live=True, env=env, script=script)]
            self.assertEqual(results[0].stdout, 'Report delivered.\n')
            self.assertIn('REPORT (read): migration ready; evidence', results[1].stdout)
            self.assertTrue((self.root / 'cowork/locks/gpu').read_text().startswith(test_cw.DAY + '/coordinator\t'))
            before = self.snapshot()
            results.append(self.cw('handover', 'context', live=True, env=env, script=script, code=1))
            self.assertIn('session summary', results[-1].stderr)
            self.assertNotIn('No such file', results[-1].stderr)
            self.assertEqual(before, self.snapshot())
            for result in results:
                self.assertEqual(result.stderr.count('Note: COWORK_TASK mapped via '), 1)
                self.assertIn(str(mapped), result.stderr)
            self.assertFalse(old.exists())
            self.assertFalse(old.parent.exists())
            self.assertEqual(manifest_bytes, manifest.read_bytes())

    def test_missing_caller_errors_and_manifest_validation_preserve_files(self):
        self.install()
        missing = self.root / f'cowork/{test_cw.DAY}/missing.md'
        env = {'COWORK_TASK': str(missing)}
        before = self.snapshot()
        result = self.cw('report', 'ready; evidence', env=env, code=1)
        self.assertIn('No such file or directory', result.stderr)
        self.assertNotIn('MOVED.tsv', result.stderr)
        self.assertEqual(before, self.snapshot())
        manifest = self.root / 'cowork/projects/MOVED.tsv'
        mapped = f'cowork/projects/_misc/{test_cw.DAY}/coordinator.md'
        old = missing.relative_to(self.root).as_posix()
        cases = (
            ('old\tnew\n', 'No such file or directory'),
            ('invalid header\n', 'Invalid migration map'),
            (f'old\tnew\n{old}\t{mapped}\n{old}\t{mapped}\n', 'Invalid migration mapping'),
            (f'old\tnew\n{old}\t../outside.md\n', 'Path escapes project root'),
            (f'old\tnew\n{old}\tcowork/seats.tsv\n', 'Task record must be'),
            (f'old\tnew\n{old}\tcowork/projects/_misc/{test_cw.DAY}/absent.md\n', 'No such file or directory'),
        )
        for content, error in cases:
            with self.subTest(content=content):
                manifest.write_text(content)
                before = self.snapshot()
                result = self.cw('report', 'ready; evidence', env=env, code=1)
                self.assertIn(error, result.stderr)
                if content == 'old\tnew\n':
                    self.assertIn(str(manifest), result.stderr)
                self.assertEqual(before, self.snapshot())
                self.assertNotIn('Note: COWORK_TASK mapped', result.stderr)
        self.assertEqual(self.calls(), [])

    def test_existing_caller_does_not_consult_migration_manifest(self):
        self.install()
        current = self.root / f'cowork/projects/_misc/{test_cw.DAY}/coordinator.md'
        (self.root / 'cowork/projects/MOVED.tsv').write_text('malformed map\n')
        module = self.module()
        with mock.patch.dict(os.environ, COWORK_TASK=str(current)), mock.patch.object(module, 'read') as read:
            self.assertEqual(module.own_task(self.root), current)
            read.assert_not_called()

    def test_migration_collision_refuses_without_mutation(self):
        self.legacy()
        old = self.old_record('work')
        target = self.root / f'cowork/projects/_misc/{test_cw.DAY}/work.md'
        target.write_bytes(old.read_bytes())
        before = self.snapshot()
        self.assertIn('collision', self.cw('migrate-layout', '--apply', code=1).stderr)
        self.assertEqual(before, self.snapshot())

    def test_migration_removes_ds_store_only_with_emptied_day_folder(self):
        seat = self.legacy()
        metadata = seat.parent / '.DS_Store'
        metadata.write_bytes(b'Finder metadata\x00')
        before = self.snapshot()
        self.cw('migrate-layout')
        self.assertEqual(before, self.snapshot())
        unknown = seat.parent / 'notes.txt'
        unknown.write_text('Keep this unknown file.\n')
        before = self.snapshot()
        for flags in ((), ('--apply',)):
            self.assertIn('unrecognized entries', self.cw('migrate-layout', *flags, code=1).stderr)
            self.assertEqual(before, self.snapshot())
        unknown.unlink()
        self.cw('migrate-layout', '--apply')
        self.assertFalse(seat.parent.exists())
        manifest = (self.root / 'cowork/projects/MOVED.tsv').read_text()
        self.assertNotIn('.DS_Store', manifest)
        self.assertIn('nothing to do', self.cw('migrate-layout', '--apply').stdout)

    def test_migration_rejects_ds_store_directory_or_symlink_without_mutation(self):
        seat = self.legacy()
        metadata = seat.parent / '.DS_Store'
        metadata.mkdir()
        before = self.snapshot()
        self.assertIn('unrecognized entries', self.cw('migrate-layout', '--apply', code=1).stderr)
        self.assertEqual(before, self.snapshot())
        self.assertTrue(metadata.is_dir())
        metadata.rmdir()
        target = self.root / 'finder-data'
        target.write_bytes(b'Preserved metadata target.')
        metadata.symlink_to(target)
        before = self.snapshot()
        self.assertIn('unrecognized entries', self.cw('migrate-layout', '--apply', code=1).stderr)
        self.assertEqual(before, self.snapshot())
        self.assertTrue(metadata.is_symlink())

    def test_legacy_upgrade_guard_precedes_all_subprocesses(self):
        self.legacy()
        self.old_record('active', status='running', terminal='worker (t2)')
        module = self.module()
        with mock.patch.object(module.subprocess, 'run') as run:
            for apply in (False, True):
                args = argparse.Namespace(kit=str(self.work / 'unused-kit'), apply=apply)
                with self.assertRaisesRegex(module.CWError, 'finish or close'):
                    module.upgrade(self.root, args)
            run.assert_not_called()

    def test_migration_project_destination_refuses_without_mutation(self):
        self.legacy()
        old = self.old_project()
        target = self.root / 'cowork/projects/campaign/README.md'
        target.parent.mkdir()
        target.write_bytes(old.read_bytes())
        before = self.snapshot()
        self.assertIn('destination exists', self.cw('migrate-layout', '--apply', code=1).stderr)
        self.assertEqual(before, self.snapshot())

    def test_migration_symlink_escape_refuses_before_renames(self):
        self.legacy()
        self.old_record('work', project='campaign')
        outside = self.work / 'outside'
        outside.mkdir()
        (self.root / 'cowork/projects/campaign').symlink_to(outside, target_is_directory=True)
        before = self.snapshot()
        self.assertIn('escapes project root', self.cw('migrate-layout', '--apply', code=1).stderr)
        self.assertEqual(before, self.snapshot())
        self.assertEqual(list(outside.iterdir()), [])

    def test_upgrade_legacy_preserves_records_and_prints_migration_next(self):
        record = self.legacy()
        before = record.read_bytes()
        result = self.cw('init', '--upgrade', '--apply')
        self.assertTrue(result.stdout.endswith('Next: cowork/cw migrate-layout\n'))
        self.assertEqual(record.read_bytes(), before)
        self.assertFalse((self.root / f'cowork/projects/_misc/{test_cw.DAY}/coordinator.md').exists())
        self.assertIn('migrate-layout', self.cw('lint', script=self.root / 'cowork/cw', code=1).stderr)

    def test_foreign_cowork_root_guard_explicit_override_and_unset(self):
        self.install()
        other = self.work / 'other'
        other.mkdir()
        self.cw('--root', other, 'init', '--apply')
        script = other / 'cowork/cw'
        env = {'COWORK_ROOT': str(self.root)}
        before = self.snapshot()
        result = self.cw('seats', script=script, cwd=other, env=env, code=1)
        self.assertEqual(result.stderr, 'cw: COWORK_ROOT belongs to a different project; pass --root or unset COWORK_ROOT.\n')
        self.cw('--root', other, 'seats', script=script, cwd=other, env=env)
        self.cw('seats', script=script, cwd=other)
        script.unlink()
        script.symlink_to(self.root / 'cowork/cw')
        self.cw('seats', script=script, cwd=other, env=env, code=1)
        self.assertEqual(before, self.snapshot())

    @skipUnless(shutil.which('git'), 'Git required for worktree fixture')
    def test_guard_allows_registered_worktree_but_not_nested_project(self):
        self.install()
        def git(*args):
            result = subprocess.run(['git', '-C', str(self.root), *args], env=self.env,
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
        git('init', '--quiet')
        git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@localhost', '-c', 'commit.gpgsign=false',
            'commit', '--quiet', '--allow-empty', '-m', 'Fixture')
        worktree = self.work / 'checkout'
        git('worktree', 'add', '--quiet', '--detach', str(worktree))
        self.cw('--root', worktree, 'init', '--apply')
        self.cw('seats', script=worktree / 'cowork/cw', cwd=worktree, env={'COWORK_ROOT': str(self.root)})
        nested = self.root / 'nested'
        nested.mkdir()
        self.cw('--root', nested, 'init', '--apply')
        self.cw('seats', script=nested / 'cowork/cw', cwd=nested, env={'COWORK_ROOT': str(self.root)}, code=1)

    def test_upgrade_pull_retries_once_and_prints_exact_read_only_fallback(self):
        self.install()
        kit = self.work / 'release clone'
        (kit / 'bin').mkdir(parents=True)
        (kit / 'bin/cw').write_text('fixture')
        module = self.module()
        args = argparse.Namespace(kit=str(kit), apply=False)
        for succeeds in (True, False):
            calls = []
            def run(command, **kwargs):
                calls.append(command)
                if command[0] == 'git':
                    operation = command[4:]
                    if operation == ['rev-parse', '--show-toplevel']:
                        return subprocess.CompletedProcess(command, 0, str(kit) + '\n', '')
                    if operation == ['status', '--porcelain=v1', '--untracked-files=all']:
                        return subprocess.CompletedProcess(command, 0, '', '')
                    if operation == ['pull', '--ff-only']:
                        count = sum(c[-2:] == operation for c in calls)
                        return subprocess.CompletedProcess(command, 0 if succeeds and count == 2 else 1, '', 'offline')
                    return subprocess.CompletedProcess(command, 0, 'a' * 40 + '\n', '')
                return subprocess.CompletedProcess(command, 0)
            with mock.patch.object(module.subprocess, 'run', side_effect=run), contextlib.redirect_stdout(io.StringIO()):
                if succeeds:
                    self.assertEqual(module.upgrade(self.root, args), 0)
                else:
                    with self.assertRaises(module.CWError) as caught:
                        module.upgrade(self.root, args)
                    expected = module.shlex.join([sys.executable, str(kit / 'bin/cw'), '--root', str(self.root), 'init', '--upgrade'])
                    self.assertIn(expected + ';', str(caught.exception))
                    self.assertIn(expected + ' --apply', str(caught.exception))
            self.assertEqual(sum(c[-2:] == ['pull', '--ff-only'] for c in calls), 2)


if __name__ == '__main__':
    unittest.main()
