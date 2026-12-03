"""Date directory identity and complete project indexes."""
from unittest import TestCase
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
