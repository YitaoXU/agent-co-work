"""Project-grouped records, legacy layout detection and upgrade entry points."""
import argparse
import contextlib
import io
import shutil
import subprocess
import sys
import unittest
from unittest import mock, skipUnless
import shlex
import test_cw
from cwlib import core, init, records


class TaskLayoutTests(unittest.TestCase):
    for name in ('setUp', 'cw', 'configure', 'calls', 'clear_calls', 'install', 'new', 'snapshot'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def record(self, name, *args):
        result = self.cw('new', name, '--kind', 'step', '--seat', 'advisor', *args)
        return self.root / result.stdout.strip()

    def test_identity_collision_and_project_fixed_at_creation(self):
        self.install()
        for project in ('alpha', 'beta'):
            self.cw('project', 'new', project)
        task = self.record('work', '--project', 'alpha')

        task.write_text(records.edit_header(task.read_text(), {'task': 'renamed'}))
        self.assertEqual(records.task_identity(self.root, task), f'{test_cw.DAY}/work')
        self.assertEqual(records.resolve_task(self.root, task, f'{test_cw.DAY}/work'), task)
        self.assertEqual(records.resolve_task(self.root, task, task.relative_to(self.root).as_posix()), task)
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

        sender = self.root / f'cowork/projects/_misc/{test_cw.DAY}/sender.md'
        self.assertEqual(records.resolve_task(self.root, sender, 'parent'), parent)
        self.cw('new', 'conflict', '--kind', 'step', '--seat', 'advisor', '--parent', 'parent', '--project', 'alpha', code=1)
        parent.unlink()
        self.assertEqual(records.resolve_task(self.root, sender, 'parent'), older)
        next_child = self.record('next-child', '--parent', 'parent')
        self.assertEqual(next_child.parent.parent, older.parent.parent)

    def test_legacy_layout_refusal_precedes_commands_and_preserves_files(self):
        self.install()
        current = self.root
        markers = (
            f'cowork/{test_cw.DAY}/coordinator.md',
            'cowork/projects/alpha.md',
            f'cowork/projects/_misc/{test_cw.DAY}-coordinator.md',
            'cowork/coordinator.addr',
            'cowork/projects/MIGRATING.json',
        )
        for index, marker in enumerate(markers):
            self.root = self.work / f'old-layout-{index}'
            shutil.copytree(current, self.root)
            path = self.root / marker
            path.parent.mkdir(exist_ok=True)
            path.write_text('t8f coordinator\n' if marker.endswith('.addr') else 'old record\n')
            before = self.snapshot()
            for args in (('status',), ('lint',), ('init',), ('init', '--upgrade'), ('init', '--upgrade', '--apply'),
                         ('upgrade',), ('upgrade', '--apply')):
                with self.subTest(marker=marker, command=args):
                    result = self.cw(*args, code=1)
                    self.assertEqual(result.stdout, '')
                    self.assertEqual(result.stderr, 'cw: Legacy record layout: upgrade to kit 387c9e8 first and run its cowork/cw migrate-layout.\n')
            self.cw('--help')
            self.cw('status', '--help')
            self.assertEqual(before, self.snapshot())
            self.assertEqual(self.calls(), [])

    def test_missing_caller_reports_original_path(self):
        self.install()
        missing = self.root / f'cowork/{test_cw.DAY}/missing.md'
        before = self.snapshot()
        result = self.cw('report', 'ready; evidence', env={'COWORK_TASK': str(missing)}, code=1)
        self.assertIn('No such file or directory', result.stderr)
        self.assertIn(str(missing), result.stderr)
        self.assertEqual(before, self.snapshot())
        self.assertEqual(self.calls(), [])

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
        (kit / 'bin/cwlib').mkdir(parents=True)
        (kit / 'bin/cwlib/__init__.py').write_text('')
        (kit / 'bin/cw').write_text('fixture')
        (kit / '.git').mkdir()

        args = argparse.Namespace(kit=str(kit), apply=False)
        for succeeds in (True, False):
            calls = []
            def run(command, **kwargs):
                calls.append(command)
                if command[0] == 'git':
                    operation = command[4:]
                    if operation == ['rev-parse', '--show-toplevel']:
                        return subprocess.CompletedProcess(command, 0, str(kit) + '\n', '')
                    if operation == ['rev-parse', '--absolute-git-dir']:
                        return subprocess.CompletedProcess(command, 0, str(kit / '.git') + '\n', '')
                    if operation == ['status', '--porcelain=v1', '--untracked-files=all']:
                        return subprocess.CompletedProcess(command, 0, '', '')
                    if operation == ['pull', '--ff-only']:
                        count = sum(c[-2:] == operation for c in calls)
                        return subprocess.CompletedProcess(command, 0 if succeeds and count == 2 else 1, '', 'offline')
                    return subprocess.CompletedProcess(command, 0, 'a' * 40 + '\n', '')
                return subprocess.CompletedProcess(command, 0)
            with mock.patch.object(subprocess, 'run', side_effect=run), contextlib.redirect_stdout(io.StringIO()):
                if succeeds:
                    self.assertEqual(init.upgrade(self.root, args), 0)
                else:
                    with self.assertRaises(core.CWError) as caught:
                        init.upgrade(self.root, args)
                    expected = shlex.join([sys.executable, str(kit / 'bin/cw'), '--root', str(self.root), 'init', '--upgrade'])
                    self.assertIn(expected + ';', str(caught.exception))
                    self.assertIn(expected + ' --apply', str(caught.exception))
            self.assertEqual(sum(c[-2:] == ['pull', '--ff-only'] for c in calls), 2)


if __name__ == '__main__':
    unittest.main()
