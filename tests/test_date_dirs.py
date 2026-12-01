"""Date directory identity, complete indexes and chained offline migration."""
import os
from unittest import TestCase, mock
import test_cw


class DateDirectoryTests(TestCase):
    for name in ('setUp', 'cw', 'configure', 'calls', 'clear_calls', 'install', 'new', 'snapshot', 'module'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def test_identity_requires_calendar_date_and_exact_depth(self):
        self.install()
        module = self.module()
        for relative in ('alpha/20240229/work.md', '_misc/20000101/work.md'):
            path = self.root / 'cowork/projects' / relative
            self.assertEqual(module.task_identity(self.root, path), '/'.join(relative.split('/')[1:])[:-3])
        for relative in ('alpha/20230229/work.md', 'alpha/20261301/work.md', 'alpha/00000101/work.md',
                         'alpha/2026121/work.md', 'alpha/20261201-work.md', 'alpha/20261201/sub/work.md',
                         'bad_project/20261201/work.md', 'alpha/20261201/-work.md', 'alpha/20261201/work.txt'):
            with self.subTest(relative=relative), self.assertRaises(module.CWError):
                module.task_identity(self.root, self.root / 'cowork/projects' / relative)

    def test_project_index_includes_all_kinds_dates_and_preserves_readme(self):
        self.install()
        script = self.root / 'cowork/cw'
        self.assertTrue((self.root / 'cowork/projects/_misc/INDEX.md').is_file())
        self.cw('project', 'new', 'alpha', script=script)
        folder = self.root / 'cowork/projects/alpha'
        self.assertIn('[Task index](INDEX.md)', (folder / 'README.md').read_text())
        readme = (folder / 'README.md').read_bytes()
        module = self.module()
        for day, name, kind, parent, status in (
                ('20000101', 'past', 'task', '-', 'closed'),
                ('20200101', 'work', 'task', '-', 'running'),
                ('20200101', 'review', 'step', 'work', 'draft'),
                ('20200101', 'seat', 'seat', '-', 'running')):
            path = folder / day / (name + '.md')
            path.parent.mkdir(parents=True, exist_ok=True)
            text = module.new_text(name, kind, parent, 'advisor', 'alpha')
            path.write_text(module.edit_header(text, {'status': status}))
        self.cw('index', script=script)
        text = (folder / 'INDEX.md').read_text()
        active = module.section(text, 'Active')
        self.assertNotIn('past', active)
        self.assertIn('[review](20200101/review.md) | step | advisor | draft | - | parent: work', active)
        self.assertIn('[seat](20200101/seat.md)', active)
        self.assertIn('[past](20000101/past.md)', text)
        self.assertLess(text.index('### 20200101'), text.index('### 20000101'))
        self.assertEqual((folder / 'README.md').read_bytes(), readme)
        overview = (self.root / 'cowork/README.md').read_text()
        self.assertIn('([index](projects/alpha/INDEX.md))', overview)
        self.assertIn('Standalone ([index](projects/_misc/INDEX.md))', overview)
        # Generated prose is not interpreted as task headers or duplicate warnings.
        (folder / 'INDEX.md').write_text(('A generated line that is deliberately repeated in the index.\n') * 100)
        result = self.cw('lint', script=script)
        self.assertNotIn('INDEX.md:', result.stdout)
        self.assertEqual(self.calls(), [])

    def flat_fixture(self):
        self.install()
        self.cw('project', 'new', 'alpha')
        module = self.module()
        day = test_cw.DAY
        current = self.root / f'cowork/projects/_misc/{day}/coordinator.md'
        flat_seat = current.parent.parent / (day + '-coordinator.md')
        current.rename(flat_seat)
        folder = self.root / 'cowork/projects/alpha'
        flat = folder / (day + '-work.md')
        # The assigned folder wins over an old '-' header on a table-format install.
        flat.write_text(module.new_text('work', 'step', '-', 'advisor')
                        + '\n[readme](README.md) [seat](../_misc/' + flat_seat.name + ')\n')
        closed = folder / (day + '-closed.md')
        closed.write_text(module.edit_header(module.new_text('closed', 'task', '-', 'advisor'), {'status': 'closed'})
                          + '\n[work](' + flat.name + ')\n')
        old = self.root / f'cowork/{day}/coordinator.md'
        manifest = self.root / 'cowork/projects/MOVED.tsv'
        manifest.write_text('old\tnew\n' + str(old.relative_to(self.root)) + '\t' + str(flat_seat.relative_to(self.root)) + '\n')
        output = self.root / 'output/alpha' / day / 'work/result.txt'
        output.parent.mkdir(parents=True)
        output.write_text('Immutable citation: ' + str(flat.relative_to(self.root)))
        return flat_seat, flat, closed, old, output

    def test_flat_migration_chains_map_rebases_links_and_preserves_closed_outputs(self):
        seat, flat, closed, old, output = self.flat_fixture()
        before = self.snapshot()
        self.cw('status', code=1)
        self.cw('migrate-layout', env={'PATH': ''})
        self.assertEqual(before, self.snapshot())
        result = self.cw('migrate-layout', '--apply', env={'PATH': ''})
        module = self.module()
        day = test_cw.DAY
        moved_seat = seat.parent / day / 'coordinator.md'
        moved_work = flat.parent / day / 'work.md'
        moved_closed = closed.parent / day / 'closed.md'
        self.assertTrue(moved_seat.exists())
        self.assertIn('[readme](../README.md)', moved_work.read_text())
        self.assertIn(f'[seat](../../_misc/{day}/coordinator.md)', moved_work.read_text())
        self.assertEqual(before[closed.relative_to(self.root).as_posix()][0], moved_closed.read_bytes())
        self.assertEqual(before[output.relative_to(self.root).as_posix()][0], output.read_bytes())
        self.assertEqual(module.moved_path(old, module.migration_manifest(self.root)), moved_seat)
        with mock.patch.dict(os.environ, {'COWORK_TASK': str(old)}, clear=True):
            self.assertEqual(module.own_task(self.root, sync=False), moved_seat)
        for project in ('alpha', '_misc'):
            self.assertTrue((self.root / 'cowork/projects' / project / 'INDEX.md').exists())
        self.cw('lint')
        after = self.snapshot()
        self.assertEqual(self.cw('migrate-layout', '--apply').stdout, 'nothing to do\n')
        self.assertEqual(after, self.snapshot())
        self.assertEqual(self.calls(), [])

    def test_flat_migration_and_upgrade_refuse_assigned_tasks_before_changes(self):
        seat, flat, closed, old, output = self.flat_fixture()
        module = self.module()
        flat.write_text(module.edit_header(flat.read_text(), {'status': 'running', 'terminal': 'work (t9)'}))
        before = self.snapshot()
        for command in (('migrate-layout',), ('migrate-layout', '--apply'),
                        ('init', '--upgrade'), ('init', '--upgrade', '--apply')):
            self.cw(*command, code=1)
            self.assertEqual(before, self.snapshot())
        self.assertEqual(self.calls(), [])
