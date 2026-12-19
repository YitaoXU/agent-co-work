"""Built-in project selection and field-specific name validation."""
import re
import unittest
from unittest import mock

import test_cw
from cwlib import records


PROJECT_ERROR = 'Project names must match [a-z0-9]([a-z0-9-]{0,18}[a-z0-9])? or be _misc.'
STORED_PROJECT_ERROR = 'Project names must match [a-z0-9]([a-z0-9-]{0,18}[a-z0-9])?.'
RESOURCE_ERROR = 'Resource names must match [a-z0-9]([a-z0-9-]{0,18}[a-z0-9])?.'


class MiscProjectTests(unittest.TestCase):
    for name in ('cw', 'install', 'calls', 'clear_calls', 'snapshot'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def setUp(self):
        scratch = test_cw.SCRATCH / 'misc-project'
        scratch.mkdir(parents=True, exist_ok=True)
        with mock.patch.object(test_cw, 'SCRATCH', scratch):
            test_cw.CWTests.setUp(self)
        self.install()

    def test_explicit_misc_matches_omitted_project(self):
        self.cw('project', 'new', 'alpha')
        self.cw('new', 'misc-parent', '--kind', 'task', '--seat', 'advisor')
        self.cw('new', 'alpha-parent', '--kind', 'task', '--seat', 'advisor', '--project', 'alpha')
        for kind in ('task', 'step'):
            for case, folder, extra in (('none', '_misc', ()),
                                        ('misc', '_misc', ('--parent', 'misc-parent')),
                                        ('alpha', 'alpha', ('--parent', 'alpha-parent'))):
                with self.subTest(kind=kind, parent=case):
                    default_name = f'd-{kind}-{case}'
                    misc_name = f'm-{kind}-{case}'
                    args = ('--kind', kind, '--seat', 'advisor', *extra)
                    default = self.cw('new', default_name, *args)
                    explicit = self.cw('new', misc_name, *args, '--project', '_misc')
                    prefix = f'cowork/projects/{folder}/{test_cw.DAY}/'
                    self.assertEqual(default.stdout.strip(), prefix + default_name + '.md')
                    self.assertEqual(explicit.stdout.strip(), prefix + misc_name + '.md')
                    default_text = (self.root / default.stdout.strip()).read_text()
                    self.assertEqual(records.header(default_text)[0]['project'], '-')
                    self.assertEqual((self.root / explicit.stdout.strip()).read_text(),
                                     default_text.replace(f'task: {default_name}\n', f'task: {misc_name}\n', 1))
                    self.assertEqual(explicit.stderr, default.stderr)

    def test_invalid_projects_name_the_project_field(self):
        before = self.snapshot()
        for name in ('bad_project', 'bad-', 'x' * 21):
            with self.subTest(name=name):
                for args in (('new', 'work', '--kind', 'task', '--seat', 'advisor', '--project', name),
                             ('project', 'new', name)):
                    self.assertEqual(self.cw(*args, code=1).stderr, f'cw: {PROJECT_ERROR}\n')
                self.assertEqual(self.snapshot(), before)

    def test_reserved_metadata_cannot_redirect_reports_or_overview(self):
        self.cw('project', 'new', 'blue')
        self.cw('new', 'parent', '--kind', 'task', '--seat', 'advisor', '--project', 'blue')
        address = self.root / 'cowork/coordinator.addr'
        rows = '* t10 default\nblue t11 blue\n'
        address.write_text(rows)
        records = []
        for name, extra in [('bare', ()), ('explicit', ('--project', '_misc')),
                            ('child', ('--parent', 'parent')),
                            ('child-explicit', ('--parent', 'parent', '--project', '_misc'))]:
            kind = 'step' if '--parent' in extra else 'task'
            record = self.root / self.cw('new', name, '--kind', kind, '--seat', 'advisor', *extra).stdout.strip()
            records.append(record)
            self.cw('report', 'result; evidence', live=True, env={'COWORK_TASK': str(record)})

        def recipients():
            return [call[-3] for call in self.calls() if call[0] == 'send']

        expected = ['t10', 't10', 't11', 't11']
        self.assertEqual(recipients(), expected)
        self.cw('index')
        overview = self.root / 'cowork/README.md'
        valid = overview.read_text()
        self.assertIn('projects/_misc/INDEX.md', valid)
        self.assertNotIn('projects/_misc/README.md', valid)

        for invalid in ('_misc', 'bad_project'):
            with self.subTest(invalid=invalid):
                address.write_text(rows + f'{invalid} t12 wrong\n')
                for record in records:
                    result = self.cw('report', 'result; evidence', live=True, env={'COWORK_TASK': str(record)}, code=1)
                    self.assertIn(STORED_PROJECT_ERROR, result.stderr)
                address.write_text(rows)
                for record in (records[1], records[3]):
                    original = record.read_text()
                    invalid_text = re.sub(r'^project:[^\n]*', f'project: {invalid}', original, count=1, flags=re.M)
                    self.assertNotEqual(invalid_text, original)
                    record.write_text(invalid_text)
                    result = self.cw('report', 'result; evidence', live=True, env={'COWORK_TASK': str(record)}, code=1)
                    self.assertIn(STORED_PROJECT_ERROR, result.stderr)
                    self.assertIn(STORED_PROJECT_ERROR, self.cw('index', code=1).stderr)
                    self.assertEqual(overview.read_text(), valid)
                    record.write_text(original)
                self.assertEqual(recipients(), expected)

    def test_project_new_refuses_reserved_misc(self):
        before = self.snapshot()
        self.assertIn('reserved', self.cw('project', 'new', '_misc', code=1).stderr)
        self.assertEqual(self.snapshot(), before)

    def test_invalid_resources_name_the_resource_field(self):
        before = self.snapshot()
        for name in ('_misc', 'gpu-', 'x' * 21):
            with self.subTest(name=name):
                result = self.cw('lock', 'take', name, code=1)
                self.assertEqual(result.stderr, f'cw: {RESOURCE_ERROR}\n')
                self.assertEqual(self.snapshot(), before)


if __name__ == '__main__':
    unittest.main()
