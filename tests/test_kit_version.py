"""Install provenance from local release clones; no network or live Herdr."""
import contextlib
import io
import json
import os
from pathlib import Path
import select
import shlex
import shutil
import subprocess
import sys
import unittest
from unittest import mock, skipUnless
import test_cw
from cwlib import cli, coords, core, herdr, watch


@skipUnless(shutil.which('git'), 'git is required for local clone fixtures')
class KitVersionTests(unittest.TestCase):
    for name in ('cw', 'snapshot', 'calls'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def setUp(self):
        test_cw.CWTests.setUp(self)
        self.git_bin = shutil.which('git')
        self.env = {key: value for key, value in self.env.items() if not key.startswith('GIT_')}
        self.env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_AUTHOR_NAME='Kit Test', GIT_COMMITTER_NAME='Kit Test',
                        GIT_AUTHOR_EMAIL='kit-test' + '@' + 'example.invalid',
                        GIT_COMMITTER_EMAIL='kit-test' + '@' + 'example.invalid',
                        GIT_TERMINAL_PROMPT='0', GIT_CEILING_DIRECTORIES=str(self.work))
        self.source = self.work / 'release-source'
        self.copy_assets(self.source)
        (self.source / 'tests').mkdir()
        (self.source / 'tests/fixture.txt').write_text('Release test fixture.\n')
        self.git('init', '--quiet', '-b', 'main', cwd=self.source)
        self.git('add', '.', cwd=self.source)
        self.git('-c', 'commit.gpgsign=false', 'commit', '--quiet', '-m', 'Kit fixture', cwd=self.source)
        self.kit = self.work / 'kit clone'
        self.git('clone', '--quiet', '--no-hardlinks', str(self.source), str(self.kit), cwd=self.work)
        self.sha = self.git('rev-parse', 'HEAD')
        self.stamp = f'{self.sha} {self.source}\n'

    def copy_assets(self, destination):
        destination.mkdir()
        for name in ('bin', 'skills', 'templates'):
            shutil.copytree(test_cw.REPO / name, destination / name)
        for name in ('README.md', 'README.zh.md', '.gitignore'):
            shutil.copyfile(test_cw.REPO / name, destination / name)

    def git(self, *args, cwd=None):
        result = subprocess.run([self.git_bin, '-C', str(cwd or self.kit), *args],
                                env=self.env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout.strip()

    def kit_cw(self, *args, **kwargs):
        return self.cw(*args, script=self.kit / 'bin/cw', **kwargs)

    def advance_release(self):
        (self.source / 'bin/cwlib/next_release.py').write_text('# Next release module.\n')
        self.git('add', 'bin/cwlib/next_release.py', cwd=self.source)
        self.git('-c', 'commit.gpgsign=false', 'commit', '--quiet', '-m', 'Next release', cwd=self.source)
        return self.git('rev-parse', 'HEAD', cwd=self.source)

    def start_upgrade(self, root, *flags):
        process = subprocess.Popen([sys.executable, str(root / 'cowork/cw'), 'upgrade', '--kit', str(self.kit), *flags],
                                   cwd=root, env=self.env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        def cleanup():
            if process.poll() is None:
                process.kill()
            process.wait(timeout=10)
            process.stdout.close()
            process.stderr.close()
        self.addCleanup(cleanup)
        return process

    def assert_upgrade_waiting(self, process):
        ready, _, _ = select.select([process.stdout], [], [], 10)
        self.assertTrue(ready, 'Upgrade did not report lock contention within 10 seconds')
        self.assertEqual(process.stdout.readline(), f'Waiting for another upgrade of {self.kit}.\n')
        with self.assertRaises(subprocess.TimeoutExpired):
            process.wait(timeout=0.1)

    def finish_waiting_upgrade(self, process, sha):
        stdout, stderr = process.communicate(timeout=20)
        self.assertEqual(process.returncode, 0, stdout + stderr)
        self.assertIn('Upgrade kit: ' + sha, stdout)
        self.assertNotIn('Waiting for another upgrade', stdout + stderr)
        return stdout

    def test_clone_install_plan_stamp_lint_and_idempotency(self):
        before = self.snapshot()
        plan = self.kit_cw('init')
        self.assertIn(f'kit: to {self.sha}\n', plan.stdout)
        self.assertIn('cowork/kit-version: create', plan.stdout)
        self.assertEqual(plan.stderr, '')
        self.assertEqual(before, self.snapshot())
        self.kit_cw('init', '--apply')
        self.assertEqual((self.root / 'cowork/kit-version').read_text(), self.stamp)
        lint = self.cw('lint', script=self.root / 'cowork/cw')
        self.assertIn('kit: ' + self.stamp, lint.stdout)
        self.assertIn('Caps OK.', lint.stdout)
        before = self.snapshot()
        for flags in ((), ('--upgrade',)):
            result = self.kit_cw('init', *flags, '--apply')
            self.assertIn('nothing to do', result.stdout)
            self.assertFalse(any(line.startswith('kit:') for line in result.stdout.splitlines()))
            self.assertEqual(before, self.snapshot())
        self.assertEqual(self.calls(), [])

    def test_runtime_gitignore_plan_apply_and_tracked_cowork(self):
        expected = b'/.watch.lock\n/.watch-start-*\n/.coordinator.flock\n/.monitors/\n/.inbox/\n'
        ignore = self.root / 'cowork/.gitignore'
        installed = self.root / 'cowork/cw'
        self.assertIn('cowork/.gitignore: create', self.kit_cw('init').stdout.splitlines())
        self.assertFalse(ignore.exists())
        self.assertIn('cowork/.gitignore: create', self.kit_cw('init', '--apply').stdout.splitlines())
        self.assertEqual(ignore.read_bytes(), expected)

        # A vendored CLI must use its own bundled template, not the target's.
        other = self.work / 'vendored target'
        (other / 'templates').mkdir(parents=True)
        (other / 'templates/cowork-gitignore').write_text('Project template; not the kit.\n')
        self.cw('init', '--apply', script=installed, cwd=other)
        self.assertEqual((other / 'cowork/.gitignore').read_bytes(), expected)

        # Simulate an older installation in a project that tracks cowork/.
        root_ignore = self.root / '.gitignore'
        root_rules = b'# Project tracks cowork/\r\n/output/\r\n'
        root_ignore.write_bytes(root_rules)
        ignore.unlink()
        self.git('init', '--quiet', '-b', 'trunk', cwd=self.root)
        self.git('add', '.gitignore', 'cowork', cwd=self.root)
        self.git('-c', 'commit.gpgsign=false', 'commit', '--quiet', '-m', 'Track cowork', cwd=self.root)
        for script, command in ((self.kit / 'bin/cw', ('init', '--upgrade')),
                                (installed, ('upgrade', '--kit', self.kit))):
            for old, action in ((None, 'create'), (b'/old-pattern\r\n', 'replace'), (expected, 'unchanged')):
                with self.subTest(command=command, action=action):
                    if old is None:
                        if ignore.exists():
                            ignore.unlink()
                    else:
                        ignore.write_bytes(old)
                    line = 'cowork/.gitignore: ' + action
                    self.assertIn(line, self.cw(*command, script=script).stdout.splitlines())
                    self.assertEqual(ignore.read_bytes() if ignore.exists() else None, old)
                    self.assertEqual(root_ignore.read_bytes(), root_rules)
                    self.assertIn(line, self.cw(*command, '--apply', script=script).stdout.splitlines())
                    self.assertEqual(ignore.read_bytes(), expected)
                    self.assertEqual(root_ignore.read_bytes(), root_rules)

        def assert_only_ignore():
            self.assertEqual(self.git('status', '--short', '--', 'cowork/', cwd=self.root), '?? cowork/.gitignore')

        # Exercise the watch commands with a simulated Herdr transport, but
        # use the real filesystem leases and coordinator lock in the Git repo.
        lock_path = self.root / 'cowork/.watch.lock'
        marker = watch.startup_marker(self.root, 'fixture-start')
        flock_path = self.root / 'cowork/.coordinator.flock'
        owner = {}
        with contextlib.ExitStack() as lease:
            def hc(verb, *args, **kwargs):
                if verb == 'ls':
                    return []
                if verb == 'run':
                    owner.update(tid='t2', name=args[args.index('--name') + 1], created_ms=1,
                                 argv=list(args[args.index('--') + 1:]), managed=args[args.index('--label') + 1].split('=', 1)[1])
                    handle = lease.enter_context(watch.watch_lease(lock_path, 'busy'))
                    json.dump(owner, handle)
                    handle.flush()
                    return {'address': 't2'}
                if verb == 'get':
                    if args[0] == 't1':
                        return {'address': 't1'}
                    return dict(address=owner['tid'], name=owner['name'], created_ms=owner['created_ms'],
                                argv=owner['argv'], cwd=str(self.root), state='live', labels={'cowork.watch': owner['managed']})
                if verb == 'kill':
                    lease.close()
                elif verb != 'rm':
                    self.fail(f'Unexpected hc command: {verb}')
                return {}

            def cw_watch(action):
                with mock.patch.object(sys, 'argv', ['cw', '--root', str(self.root), 'watch', action]):
                    self.assertEqual(cli.main(), 0)

            with mock.patch.dict(os.environ, {**self.env, 'HC_TERMINAL_ID': 't1'}, clear=True), \
                    mock.patch.object(herdr, 'hc', side_effect=hc), contextlib.redirect_stdout(io.StringIO()):
                cw_watch('start')
                with coords.coordinator_table_lock(self.root), watch.watch_lease(marker, 'busy'):
                    self.assertTrue(all(path.exists() for path in (lock_path, marker, flock_path)))
                    assert_only_ignore()
                    cw_watch('stop')
                    self.assertFalse(lock_path.exists())
                    assert_only_ignore()
        self.assertFalse(marker.exists())
        self.assertTrue(flock_path.exists())
        assert_only_ignore()

    def test_runtime_gitignore_replaces_legacy_encoding_on_both_upgrade_entry_points(self):
        self.kit_cw('init', '--apply')
        ignore = self.root / 'cowork/.gitignore'
        root_ignore = self.root / '.gitignore'
        root_rules = b'# Project tracks cowork/\r\n/output/\r\n'
        root_ignore.write_bytes(root_rules)
        self.git('init', '--quiet', '-b', 'trunk', cwd=self.root)
        self.git('add', '.gitignore', 'cowork', cwd=self.root)
        self.git('-c', 'commit.gpgsign=false', 'commit', '--quiet', '-m', 'Track cowork', cwd=self.root)
        legacy = b'# Legacy caf\xe9\r\n/legacy-rule\r\n'
        expected = b'/.watch.lock\n/.watch-start-*\n/.coordinator.flock\n/.monitors/\n/.inbox/\n'
        runtime = ('cowork/.watch.lock', 'cowork/.watch-start-fixture', 'cowork/.coordinator.flock', 'cowork/.monitors/check.json',
                   'cowork/.inbox/check.json')
        for name in runtime:
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).touch()
        for script, command in ((self.kit / 'bin/cw', ('init', '--upgrade')),
                                (self.root / 'cowork/cw', ('upgrade', '--kit', self.kit))):
            with self.subTest(command=command):
                ignore.write_bytes(legacy)
                before = self.snapshot()
                line = 'cowork/.gitignore: replace'
                self.assertIn(line, self.cw(*command, script=script).stdout.splitlines())
                self.assertEqual(before, self.snapshot())
                self.assertIn(line, self.cw(*command, '--apply', script=script).stdout.splitlines())
                self.assertEqual(ignore.read_bytes(), expected)
                self.assertEqual(root_ignore.read_bytes(), root_rules)
                matched = self.git('check-ignore', '-v', '--no-index', '--', *runtime, cwd=self.root)
                self.assertEqual(matched.splitlines(), [
                    f'cowork/.gitignore:{i}:{pattern}\t{name}'
                    for i, (pattern, name) in enumerate(zip(expected.decode('ascii').splitlines(), runtime), 1)
                ])

    def test_runtime_gitignore_refuses_in_project_symlink_before_writes(self):
        self.kit_cw('init', '--apply')
        ignore = self.root / 'cowork/.gitignore'
        target = ignore.with_name('regular-ignore.txt')
        target.write_bytes(ignore.read_bytes())
        ignore.unlink()
        ignore.symlink_to(target.name)
        # Ensure an upgrade would otherwise have a write to perform.
        (self.root / 'cowork/kit-version').write_text('previous-kit -\n')
        before = self.snapshot()
        link_stat = ignore.lstat()
        for script, command in ((self.kit / 'bin/cw', ('init', '--upgrade')),
                                (self.root / 'cowork/cw', ('upgrade', '--kit', self.kit))):
            for flags in ((), ('--apply',)):
                with self.subTest(command=command, flags=flags):
                    result = self.cw(*command, *flags, script=script, code=1)
                    self.assertIn('cowork/.gitignore is a symlink; replace it with a regular file', result.stderr)
                    self.assertEqual(before, self.snapshot())
                    self.assertTrue(ignore.is_symlink())
                    self.assertEqual(os.readlink(ignore), target.name)
                    after = ignore.lstat()
                    self.assertEqual((after.st_ino, after.st_mode, after.st_mtime_ns),
                                     (link_stat.st_ino, link_stat.st_mode, link_stat.st_mtime_ns))

    def test_new_head_changes_version_only_on_upgrade(self):
        self.kit_cw('init', '--apply')
        self.git('-c', 'commit.gpgsign=false', 'commit', '--quiet', '--allow-empty', '-m', 'Next release')
        next_sha = self.git('rev-parse', 'HEAD')
        before = self.snapshot()
        plain = self.kit_cw('init', '--apply')
        self.assertIn('nothing to do', plain.stdout)
        self.assertNotIn('kit:', plain.stdout)
        self.assertEqual(before, self.snapshot())
        plan = self.kit_cw('init', '--upgrade')
        self.assertIn(f'kit: from {self.sha} to {next_sha}\n', plan.stdout)
        self.assertIn('cowork/kit-version: replace', plan.stdout)
        self.assertEqual(before, self.snapshot())
        self.kit_cw('init', '--upgrade', '--apply')
        self.assertEqual((self.root / 'cowork/kit-version').read_text(), f'{next_sha} {self.source}\n')

    def test_fresh_install_replaces_an_orphan_version_stamp(self):
        (self.root / 'cowork').mkdir()
        version = self.root / 'cowork/kit-version'
        version.write_text('old-kit -\n')
        plan = self.kit_cw('init')
        self.assertIn(f'kit: to {self.sha}\n', plan.stdout)
        self.assertIn('cowork/kit-version: replace', plan.stdout)
        self.kit_cw('init', '--apply')
        self.assertEqual(version.read_text(), self.stamp)

    def test_older_project_is_not_stamped_by_plain_init(self):
        self.kit_cw('init', '--apply')
        version = self.root / 'cowork/kit-version'
        version.unlink()
        (self.root / 'cowork/cw').write_text('Old installed CLI.\n')
        shutil.rmtree(self.root / 'cowork/cwlib')
        (self.root / '.agents/skills/cowork/SKILL.md').write_text('Old installed skill.\n')
        before = self.snapshot()
        for flags in ((), ('--apply',)):
            plain = self.kit_cw('init', *flags)
            self.assertNotIn('kit:', plain.stdout)
            self.assertNotIn('cowork/kit-version:', plain.stdout)
            self.assertEqual(before, self.snapshot())
        plan = self.kit_cw('init', '--upgrade')
        self.assertIn(f'kit: from unknown to {self.sha}\n', plan.stdout)
        self.assertEqual(before, self.snapshot())
        self.kit_cw('init', '--upgrade', '--apply')
        self.assertEqual(version.read_text(), self.stamp)
        self.assertIn('cowork/cwlib/__init__.py: create', plan.stdout)
        self.cw('lint', script=self.root / 'cowork/cw')
        self.cw('status', script=self.root / 'cowork/cw')
        self.assertIn('Portable, standard-library-only', (self.root / 'cowork/cw').read_text())
        self.assertEqual((self.root / '.agents/skills/cowork/SKILL.md').read_bytes(),
                         (self.kit / 'skills/cowork/SKILL.md').read_bytes())

    def test_dirty_kit_paths_warn_without_changing_head_stamp(self):
        for name in ('README.md', 'README.zh.md', '.gitignore', 'bin/cw',
                     'skills/cowork-init/SKILL.md', 'templates/task.md', 'tests/fixture.txt'):
            with self.subTest(path=name):
                path = self.kit / name
                original = path.read_bytes()
                path.write_bytes(original + b'\n# Local edit.\n')
                try:
                    result = self.kit_cw('init')
                    self.assertIn('uncommitted changes in kit paths', result.stderr)
                    self.assertIn(f'kit: to {self.sha}\n', result.stdout)
                finally:
                    path.write_bytes(original)
        readme = self.kit / 'README.md'
        original = readme.read_bytes()
        readme.write_text('Staged kit change.\n')
        self.git('add', 'README.md')
        self.assertIn('uncommitted changes in kit paths', self.kit_cw('init').stderr)
        readme.write_bytes(original)
        self.git('add', 'README.md')
        (self.kit / 'tests/untracked.txt').write_text('Untracked kit change.\n')
        self.assertIn('uncommitted changes in kit paths', self.kit_cw('init').stderr)
        self.kit_cw('init', '--apply')
        self.assertEqual((self.root / 'cowork/kit-version').read_text(), self.stamp)

    def test_non_kit_edits_and_development_checkout_warnings(self):
        (self.kit / 'docs').mkdir()
        (self.kit / 'docs/note.md').write_text('A local development note.\n')
        self.assertEqual(self.kit_cw('init').stderr, '')
        (self.kit / 'cowork').mkdir()
        (self.kit / 'cowork/record.md').write_text('Local collaboration record.\n')
        warning = self.kit_cw('init').stderr
        self.assertIn('development checkout is not for deployment', warning)
        self.assertNotIn('uncommitted changes', warning)
        (self.kit / 'tools').mkdir()
        (self.kit / 'tools/publish-kit').write_text('Development-only tool.\n')
        (self.kit / 'cowork/record.md').unlink()
        (self.kit / 'cowork').rmdir()
        warning = self.kit_cw('init').stderr
        self.assertIn('development checkout is not for deployment', warning)
        self.assertNotIn('uncommitted changes', warning)

    def test_missing_origin_and_http_credentials(self):
        self.git('remote', 'remove', 'origin')
        self.kit_cw('init', '--apply')
        self.assertEqual((self.root / 'cowork/kit-version').read_text(), f'{self.sha} -\n')
        self.git('remote', 'add', 'origin', 'https://example.invalid/org/kit.git')
        for scheme in ('http', 'https'):
            with self.subTest(scheme=scheme):
                credential_url = scheme + '://user:secret' + '@' + 'example.invalid/org/kit.git'
                self.git('remote', 'set-url', 'origin', credential_url)
                result = self.kit_cw('init', '--upgrade', '--apply')
                version = (self.root / 'cowork/kit-version').read_text()
                self.assertEqual(version, f'{self.sha} {scheme}://example.invalid/org/kit.git\n')
                self.assertNotIn('secret', result.stdout + result.stderr + version)

    def test_vendored_script_does_not_borrow_target_repo_version(self):
        self.kit_cw('init', '--apply')
        self.git('init', '--quiet', cwd=self.root)
        (self.root / 'project.txt').write_text('Target project.\n')
        self.git('add', 'project.txt', cwd=self.root)
        self.git('-c', 'commit.gpgsign=false', 'commit', '--quiet', '-m', 'Target fixture', cwd=self.root)
        nested = self.root / 'nested project'
        nested.mkdir()
        self.cw('init', '--apply', script=self.root / 'cowork/cw', cwd=nested)
        self.assertEqual((nested / 'cowork/kit-version').read_text(), 'unknown -\n')

    def test_non_git_copy_inside_another_repo_and_missing_git(self):
        enclosing = self.work / 'enclosing project'
        enclosing.mkdir()
        self.git('init', '--quiet', cwd=enclosing)
        loose = enclosing / 'loose kit'
        self.copy_assets(loose)
        self.cw('init', '--apply', script=loose / 'bin/cw')
        self.assertEqual((self.root / 'cowork/kit-version').read_text(), 'unknown -\n')
        no_git = self.work / 'no-git-bin'
        no_git.mkdir()
        fresh = self.work / 'no-git-project'
        fresh.mkdir()
        self.kit_cw('init', '--apply', cwd=fresh, env={'PATH': str(no_git)})
        self.assertEqual((fresh / 'cowork/kit-version').read_text(), 'unknown -\n')

    def test_lint_without_version_file_and_version_path_escape(self):
        self.kit_cw('init', '--apply')
        version = self.root / 'cowork/kit-version'
        version.unlink()
        self.assertIn('kit: unknown\n', self.cw('lint', script=self.root / 'cowork/cw').stdout)
        outside = self.work / 'outside-version'
        outside.write_text('Keep outside content.\n')
        version.symlink_to(outside)
        before = self.snapshot()
        for args in (('init', '--upgrade', '--apply'), ('lint',)):
            result = self.kit_cw(*args, code=1)
            self.assertIn('Path escapes project root', result.stderr)
            self.assertEqual(before, self.snapshot())
            self.assertEqual(outside.read_text(), 'Keep outside content.\n')

    def test_upgrade_vendored_plan_apply_uses_new_lint_and_preserves_records(self):
        self.kit_cw('init', '--apply')
        installed = self.root / 'cowork/cw'
        # Only the new lint knows this marker; exercising the installed subprocess
        # distinguishes it from an in-process call to the old implementation.
        source = self.source / 'bin/cwlib/index.py'
        source.write_text(source.read_text().replace("print('kit: ' +", "print('new lint'); print('kit: ' +"))
        (source.parent / 'added.py').write_text('# New release module.\n')
        self.git('add', 'bin/cwlib', cwd=self.source)
        self.git('-c', 'commit.gpgsign=false', 'commit', '--quiet', '-m', 'New lint', cwd=self.source)
        planned = self.git('rev-parse', 'HEAD', cwd=self.source)
        package = installed.parent / 'cwlib'
        (package / 'retired.py').write_text('# Retired module.\n')
        cache = package / '__pycache__'
        cache.mkdir()
        (cache / 'retired.pyc').write_bytes(b'old cache')
        before = self.snapshot()
        plan = self.cw('upgrade', '--kit', self.kit, script=installed, env={'PYTHONDONTWRITEBYTECODE': ''})
        for action in ('added.py: create', 'index.py: replace', 'retired.py: remove', '__pycache__: remove'):
            self.assertIn('cowork/cwlib/' + action, plan.stdout)
        self.assertFalse((self.kit / 'bin/cwlib/__pycache__').exists())
        self.assertIn('Upgrade kit: ' + planned, plan.stdout)
        self.assertIn('Confirm the upgrade plan', plan.stdout)
        self.assertNotIn('Confirm the seats,', plan.stdout)
        self.assertEqual(before, self.snapshot())
        # An upstream advance after review must not be pulled by --apply.
        self.git('-c', 'commit.gpgsign=false', 'commit', '--quiet', '--allow-empty', '-m', 'Later', cwd=self.source)
        applied = self.cw('upgrade', '--kit', self.kit, '--apply', script=installed)
        self.assertIn('new lint', applied.stdout)
        self.assertIn('kit: ' + planned, applied.stdout)
        self.assertEqual(planned, self.git('rev-parse', 'HEAD'))
        after = self.snapshot()
        self.assertFalse(cache.exists())
        self.assertFalse((package / 'retired.py').exists())
        self.assertEqual((package / 'added.py').read_bytes(), (source.parent / 'added.py').read_bytes())
        self.assertEqual(installed.stat().st_mode & 0o777, 0o755)
        for module in package.glob('*.py'):
            self.assertEqual(module.stat().st_mode & 0o777, 0o644)
        for path in before.keys() - {'cowork/cwlib/index.py', 'cowork/kit-version',
                                     'cowork/cwlib/retired.py', 'cowork/cwlib/__pycache__/retired.pyc'}:
            self.assertEqual(before[path], after[path], path)
        self.assertEqual(self.calls(), [])

    def test_upgrade_handles_preexisting_duplicate_fetch_head(self):
        self.kit_cw('init', '--apply')
        next_sha = self.advance_release()
        self.git('fetch', 'origin')
        fetch_head = Path(self.git('rev-parse', '--absolute-git-dir')) / 'FETCH_HEAD'
        line = fetch_head.read_text()
        self.assertEqual(len(line.splitlines()), 1)
        self.assertIn(f"{next_sha}\t\tbranch 'main' of ", line)
        fetch_head.write_text(line * 3)
        before = self.snapshot()
        result = self.cw('upgrade', '--kit', self.kit, script=self.root / 'cowork/cw')
        self.assertIn('Upgrade kit: ' + next_sha, result.stdout)
        self.assertIn('cowork/cwlib/next_release.py: create', result.stdout)
        self.assertNotIn('Waiting for another upgrade', result.stdout + result.stderr)
        self.assertEqual(self.git('rev-parse', 'HEAD'), next_sha)
        self.assertEqual(fetch_head.read_text(), line)
        self.assertEqual(self.git('status', '--porcelain=v1', '--untracked-files=all'), '')
        self.assertEqual(before, self.snapshot())

    def test_preview_and_apply_wait_before_reading_release_clone(self):
        self.kit_cw('init', '--apply')
        next_sha = self.advance_release()
        git_dir = Path(self.git('rev-parse', '--absolute-git-dir'))
        for flags in ((), ('--apply',)):
            with self.subTest(flags=flags):
                before = self.snapshot()
                head = self.git('rev-parse', 'HEAD')
                # Simulate a file temporarily missing during another checkout.
                # Even the release-file and dirty checks must wait for the lock.
                marker = self.kit / 'bin/cwlib/__init__.py'
                saved = self.work / 'marker'
                with core.directory_lock(git_dir):
                    marker.rename(saved)
                    try:
                        process = self.start_upgrade(self.root, *flags)
                        self.assert_upgrade_waiting(process)
                        self.assertEqual(head, self.git('rev-parse', 'HEAD'))
                        self.assertEqual(before, self.snapshot())
                    finally:
                        saved.rename(marker)
                self.finish_waiting_upgrade(process, next_sha)
                self.assertEqual(self.git('status', '--porcelain=v1', '--untracked-files=all'), '')
                if not flags:
                    self.assertEqual(before, self.snapshot())
                else:
                    self.assertEqual((self.root / 'cowork/kit-version').read_text(), f'{next_sha} {self.source}\n')
        before = self.snapshot()
        result = self.cw('upgrade', '--kit', self.kit, script=self.root / 'cowork/cw')
        self.assertIn('nothing to do', result.stdout)
        self.assertNotIn('Waiting for another upgrade', result.stdout + result.stderr)
        self.assertEqual(self.git('rev-parse', 'HEAD'), next_sha)
        self.assertEqual(before, self.snapshot())

    def test_two_previews_share_one_release_clone(self):
        other = self.work / 'second project'
        other.mkdir()
        projects = (self.root, other)
        for root in projects:
            self.kit_cw('init', '--apply', cwd=root)
        next_sha = self.advance_release()
        before = self.snapshot()
        # Start both clients together at the guard, then let them contend for it.
        with core.directory_lock(Path(self.git('rev-parse', '--absolute-git-dir'))):
            processes = [self.start_upgrade(root) for root in projects]
            for process in processes:
                self.assert_upgrade_waiting(process)
            self.assertEqual(self.git('rev-parse', 'HEAD'), self.sha)
        for process in processes:
            stdout = self.finish_waiting_upgrade(process, next_sha)
            self.assertIn('cowork/cwlib/next_release.py: create', stdout)
        self.assertEqual(self.git('rev-parse', 'HEAD'), next_sha)
        self.assertEqual(self.git('status', '--porcelain=v1', '--untracked-files=all'), '')
        self.assertEqual(before, self.snapshot())
        for root in projects:
            self.assertEqual((root / 'cowork/kit-version').read_text(), self.stamp)
            self.assertFalse((root / 'cowork/cwlib/next_release.py').exists())

    def test_upgrade_refuses_when_tracked_branch_disappears_from_remote(self):
        self.kit_cw('init', '--apply')
        self.git('branch', '-m', 'stable', cwd=self.source)
        self.advance_release()
        before = self.snapshot()
        # The cached origin/main still exists, but the remote has renamed main.
        result = self.cw('upgrade', '--kit', self.kit, script=self.root / 'cowork/cw', code=1)
        self.assertIn('Upgrade pull --ff-only failed after one retry:', result.stderr)
        self.assertIn('Manual fallback (review the existing clone first):', result.stderr)
        self.assertNotIn('Upgrade kit:', result.stdout)
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.sha)
        self.assertEqual(self.git('rev-parse', 'origin/main'), self.sha)
        self.assertEqual(self.git('status', '--porcelain=v1', '--untracked-files=all'), '')
        self.assertEqual(self.snapshot(), before)

    def test_upgrade_pulls_from_configured_upstream_remote(self):
        self.kit_cw('init', '--apply')
        releases = self.work / 'releases remote'
        self.git('clone', '--quiet', '--no-hardlinks', str(self.source), str(releases), cwd=self.work)
        self.git('remote', 'add', 'releases', str(releases))
        self.git('fetch', 'releases')
        self.git('branch', '--set-upstream-to=releases/main')
        (releases / 'bin/cwlib/next_release.py').write_text('# Next release module.\n')
        self.git('add', 'bin/cwlib/next_release.py', cwd=releases)
        self.git('-c', 'commit.gpgsign=false', 'commit', '--quiet', '-m', 'Next release', cwd=releases)
        next_sha = self.git('rev-parse', 'HEAD', cwd=releases)
        before = self.snapshot()
        result = self.cw('upgrade', '--kit', self.kit, script=self.root / 'cowork/cw')
        self.assertIn('Upgrade kit: ' + next_sha, result.stdout)
        self.assertIn('cowork/cwlib/next_release.py: create', result.stdout)
        self.assertEqual(self.git('rev-parse', 'HEAD'), next_sha)
        self.assertEqual(self.git('rev-parse', 'origin/main'), self.sha)
        self.assertEqual(self.git('status', '--porcelain=v1', '--untracked-files=all'), '')
        self.assertEqual(self.snapshot(), before)

    def test_upgrade_refuses_invalid_clones_before_pull_or_apply(self):
        self.kit_cw('init', '--apply')
        before = self.snapshot()
        invalid = self.work / 'invalid'
        self.copy_assets(invalid)
        nested = self.kit / 'nested'
        self.copy_assets(nested)
        missing = self.work / 'missing'
        for kit, expected in ((missing, f'Release clone is missing {missing / "bin/cw"}.'),
                              (invalid, 'repository root'), (nested, 'repository root')):
            for flags in ((), ('--apply',)):
                result = self.cw('upgrade', '--kit', kit, *flags, code=1)
                self.assertIn(expected, result.stderr)
                self.assertEqual(before, self.snapshot())
        shutil.rmtree(nested)
        entry = self.kit / 'bin/cw'
        original = entry.read_bytes()
        entry.unlink()
        for flags in ((), ('--apply',)):
            result = self.cw('upgrade', '--kit', self.kit, *flags, code=1)
            self.assertIn(f'Release clone is missing {entry}.', result.stderr)
        entry.write_bytes(original)
        entry.chmod(0o755)
        for name in ('cowork', 'tools/publish-kit'):
            path = self.kit / name
            path.mkdir(parents=True)
            for flags in ((), ('--apply',)):
                self.assertIn('development checkout', self.cw('upgrade', '--kit', self.kit, *flags, code=1).stderr)
            path.rmdir()
        # Dirty files outside KIT_PATHS must also refuse, before a failed pull.
        self.git('remote', 'remove', 'origin')
        for name in ('LICENSE', 'README.md'):
            path = self.kit / name
            original = path.read_bytes() if path.exists() else None
            path.write_text('Local changes.\n')
            for flags in ((), ('--apply',)):
                result = self.cw('upgrade', '--kit', self.kit, *flags, code=1)
                self.assertIn('clean release clone', result.stderr)
                self.assertEqual(before, self.snapshot())
            if original is None:
                path.unlink()
            else:
                path.write_bytes(original)
        result = self.cw('upgrade', '--kit', self.kit, code=1)
        self.assertIn('pull --ff-only failed', result.stderr)
        self.assertEqual(before, self.snapshot())

    def test_upgrade_pull_failure_explains_shared_clone_and_sandbox_before_manual_fallback(self):
        self.kit_cw('init', '--apply')
        self.git('remote', 'remove', 'origin')
        before = self.snapshot()
        result = self.cw('upgrade', '--kit', self.kit, script=self.root / 'cowork/cw', code=1)
        self.assertIn('Upgrade pull --ff-only failed after one retry:', result.stderr)
        fallback = shlex.join([sys.executable, str(self.kit / 'bin/cw'), '--root', str(self.root), 'init', '--upgrade'])
        self.assertEqual(result.stderr.splitlines()[-2:], [
            f'Another project may be upgrading from the same clone (wait and retry), or a sandbox may block network access and writes under {self.kit}/.git (rerun outside it).',
            f'Manual fallback (review the existing clone first): {fallback}; after confirming its plan: {fallback} --apply',
        ])
        self.assertEqual(before, self.snapshot())

    def test_upgrade_identifies_missing_package_marker_on_either_side(self):
        self.kit_cw('init', '--apply')
        installed = self.root / 'cowork/cw'
        for marker, side, entry in ((self.kit / 'bin/cwlib/__init__.py', 'Release clone', installed),
                                    (installed.parent / 'cwlib/__init__.py', 'Installed project', self.kit / 'bin/cw')):
            with self.subTest(side=side):
                saved = self.work / '__init__.py'
                marker.rename(saved)
                try:
                    before = self.snapshot()
                    for flags in ((), ('--apply',)):
                        result = self.cw('upgrade', '--kit', self.kit, *flags, script=entry, code=1)
                        self.assertEqual((result.stdout, result.stderr), ('', f'cw: {side} is missing {marker}.\n'))
                        self.assertEqual(before, self.snapshot())
                finally:
                    saved.rename(marker)

    def test_upgrade_requires_project_files_and_skips_lint_after_init_failure(self):
        for flags in ((), ('--apply',)):
            result = self.cw('--root', self.root, 'upgrade', '--kit', self.kit, *flags, code=1)
            self.assertIn(f'Installed project is missing {self.root / "cowork/cw"}.', result.stderr)
        self.kit_cw('init', '--apply')
        for name in ('cowork/cw', 'cowork/seats.tsv'):
            path = self.root / name
            original = path.read_bytes()
            path.unlink()
            for flags in ((), ('--apply',)):
                result = self.cw('--root', self.root, 'upgrade', '--kit', self.kit, *flags, code=1)
                self.assertIn(f'Installed project is missing {path}.', result.stderr)
            path.write_bytes(original)
        agents = self.root / 'AGENTS.md'
        agents.write_text('<!-- agent-co-work:begin v1 -->\nMalformed block\n')
        before = self.snapshot()
        result = self.cw('upgrade', '--kit', self.kit, '--apply', code=1)
        self.assertIn('Malformed', result.stderr)
        self.assertNotIn('Caps OK.', result.stdout)
        self.assertNotIn('Validation OK;', result.stdout)
        self.assertEqual(before, self.snapshot())


if __name__ == '__main__':
    unittest.main()
