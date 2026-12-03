"""Package dependencies, installation boundaries, and read-only entry points."""
import ast
import graphlib
import shutil
import unittest

import test_cw


class PackageTests(unittest.TestCase):
    for name in ('setUp', 'cw', 'install', 'clear_calls', 'snapshot'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def test_package_imports_are_acyclic(self):
        modules = {p.stem: p for p in (test_cw.CW.parent / 'cwlib').glob('*.py')}
        graph = graphlib.TopologicalSorter()
        for module, path in modules.items():
            deps = []
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.ImportFrom) and node.level:
                    deps.extend([node.module] if node.module else [item.name for item in node.names])
            self.assertFalse(set(deps) - modules.keys())
            graph.add(module, *deps)
        self.assertEqual(set(graph.static_order()), set(modules))

    def test_read_only_commands_leave_no_bytecode(self):
        self.install(live=True)
        script = self.root / 'cowork/cw'
        before = self.snapshot()
        for args in (('lint',), ('status',), ('seats',), ('handover', 'pack'), ('init',)):
            self.cw(*args, script=script, env={'PYTHONDONTWRITEBYTECODE': ''})
            self.assertEqual(before, self.snapshot())
        self.assertFalse((self.root / 'cowork/cwlib/__pycache__').exists())

    def test_missing_package_hint_even_with_other_package_on_path(self):
        self.install()
        script = self.root / 'cowork/cw'
        shutil.rmtree(script.parent / 'cwlib')
        result = self.cw('--help', script=script, env={'PYTHONPATH': str(test_cw.CW.parent)}, code=1)
        self.assertIn('python3 ~/.agent-co-work/bin/cw init --upgrade --apply', result.stderr)

    def test_partial_package_hint_preserves_unrelated_import_errors(self):
        self.install()
        script = self.root / 'cowork/cw'
        package = script.parent / 'cwlib'
        hint = (f'cw: Missing cwlib package beside {script}; reinstall or upgrade with: '
                'python3 ~/.agent-co-work/bin/cw init --upgrade --apply\n')
        for module in sorted(package.glob('*.py')):
            with self.subTest(missing=module.name):
                saved = self.work / module.name
                module.rename(saved)
                try:
                    result = self.cw('--help', script=script, code=1)
                    self.assertEqual((result.stdout, result.stderr), ('', hint))
                finally:
                    saved.rename(module)

        for statement, error in (('from cwlib.core import absent_symbol', 'ImportError'),
                                 ('import absent_external_dependency', 'ModuleNotFoundError')):
            with self.subTest(statement=statement):
                (package / 'cli.py').write_text(statement + '\n')
                result = self.cw('--help', script=script, code=1)
                self.assertIn('Traceback', result.stderr)
                self.assertIn(error + ':', result.stderr)
                self.assertNotIn(hint, result.stderr)

    def test_module_and_package_symlink_escape_refuse_before_writes(self):
        self.install()
        package = self.root / 'cowork/cwlib'
        external = self.work / 'outside'
        external.mkdir()
        (external / 'keep.py').write_text('# Keep\n')
        cache = package / '__pycache__'
        cache.mkdir()
        for path in (package / 'retired.py', cache / 'linked.pyc', package):
            if path == package:
                package.rename(self.work / 'original-package')
            path.symlink_to(external if path == package else external / 'keep.py')
            before = self.snapshot()
            for flags in ((), ('--apply',)):
                result = self.cw('init', '--upgrade', *flags, code=1)
                self.assertIn('Path escapes project root', result.stderr)
                self.assertEqual(before, self.snapshot())
            self.assertEqual((external / 'keep.py').read_text(), '# Keep\n')
            path.unlink()

    def test_module_link_to_project_record_preserves_both(self):
        self.install()
        module = self.root / 'cowork/cwlib/index.py'
        record = self.root / f'cowork/projects/_misc/{test_cw.DAY}/coordinator.md'
        module.unlink()
        module.symlink_to(record)
        before = self.snapshot()
        result = self.cw('init', '--upgrade', '--apply', code=1)
        self.assertIn('Expected a regular package file', result.stderr)
        self.assertEqual(before, self.snapshot())
        self.assertTrue(module.is_symlink())
