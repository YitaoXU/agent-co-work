"""Direction document references appear in every rendered handover pack."""
import unittest
from unittest import mock

import test_cw
from cwlib import records


class HandoverDirectionTests(unittest.TestCase):
    for name in ('cw', 'configure', 'clear_calls', 'install', 'new'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def setUp(self):
        scratch = test_cw.SCRATCH / 'pack-direction'
        scratch.mkdir(parents=True, exist_ok=True)
        with mock.patch.object(test_cw, 'SCRATCH', scratch):
            test_cw.CWTests.setUp(self)
        self.install(live=True)
        self.cw('project', 'new', 'alpha')
        self.readme = self.root / 'cowork/projects/alpha/README.md'
        self.old = self.root / f'cowork/projects/_misc/{test_cw.DAY}/coordinator.md'
        (self.root / 'notes').mkdir(exist_ok=True)

    def direction(self, text):
        self.readme.write_text(records.replace_section(self.readme.read_text(), 'Direction', text + '\n'))

    def test_links_and_backticked_paths_are_deduplicated_in_source_order(self):
        for name in ('spec.md', 'guide.md', 'core guide.md'):
            (self.root / 'notes' / name).touch()
        self.direction('Start with [Spec](../../../notes/spec.md#overview), then '
                       '`../../../notes/guide.md`. Repeat [Spec](../../../notes/./spec.md) '
                       'and `../../../notes/spec.md`. See '
                       '[Core](<../../../notes/core%20guide.md#start> "Core guide") '
                       'and [Guide](../../../notes/guide.md?view=1).')
        # References outside Direction do not become must-read items.
        body = records.replace_section(self.readme.read_text(), 'Decisions',
                                       '- Later: [Other](../../../notes/not-direction.md)\n')
        self.readme.write_text(body)
        before = self.readme.read_bytes()
        pack = self.cw('handover', 'pack').stdout
        expected = 'Must read: notes/spec.md, notes/guide.md, notes/core guide.md\n'
        self.assertIn(expected + 'Decisions:\n', pack)
        self.assertEqual(pack.count('Must read:'), 1)
        self.assertLess(pack.index('Direction:\n'), pack.index(expected))
        self.assertEqual(self.readme.read_bytes(), before)

    def test_no_document_references_omits_the_line(self):
        for direction in ('', 'Deliver the kit with `worker-light` and `cw handover pack`.',
                          '[Overview](#overview) and `../../../notes/`.'):
            with self.subTest(direction=direction):
                self.direction(direction)
                self.assertNotIn('Must read:', self.cw('handover', 'pack').stdout)

    def test_backticked_paths_prefer_repo_root_while_links_stay_readme_relative(self):
        for directory in (self.root, self.readme.parent):
            (directory / 'Docs').mkdir(exist_ok=True)
            (directory / 'Docs/STATUS.md').touch()
            (directory / 'notes').mkdir(exist_ok=True)
            (directory / 'notes/local.md').touch()
        self.direction('Read `Docs/STATUS.md`, then [Local](notes/local.md).')
        pack = self.cw('handover', 'pack').stdout
        self.assertIn('Must read: Docs/STATUS.md, '
                      'cowork/projects/alpha/notes/local.md\n', pack)

    def test_missing_files_are_retained_and_marked(self):
        self.direction('[Spec](../../../notes/missing.md), `missing.txt`, '
                       '[Duplicate](../../../notes/missing.md#details).')
        pack = self.cw('handover', 'pack').stdout
        self.assertIn('Must read: notes/missing.md (missing), '
                      'cowork/projects/alpha/missing.txt (missing)\n', pack)

    def test_urls_are_ignored(self):
        self.direction('[Remote](https://example.org/spec.md), `https://example.org/guide.md`, '
                       '[Network](//example.org/spec.md), `tel:+1-555-0100`, '
                       '[FTP](ftp://example.org/spec.txt).')
        self.assertNotIn('Must read:', self.cw('handover', 'pack').stdout)

    def test_wildcard_only_and_single_project_include_routed_readmes_and_shared_limits(self):
        self.cw('project', 'new', 'beta')
        self.direction('Default work')
        beta = self.root / 'cowork/projects/beta/README.md'
        beta.write_text(records.replace_section(beta.read_text(), 'Direction', 'Separate work\n'))
        addr = self.root / 'cowork/coordinator.addr'
        addr.write_text('* t1 caller\nbeta t8 other\n')
        summary = ('- Now: inspect user request\n- Active: waiting\n'
                   '- Open decisions: answered A, reply pending B\n- Next & guardrails: keep shared CPU free\n')
        self.old.write_text(records.replace_section(self.old.read_text(), 'Handover', summary))
        before = test_cw.CWTests.snapshot(self)
        pack = self.cw('handover', 'pack').stdout
        self.assertIn('Default work', pack)
        self.assertNotIn('Separate work', pack)
        self.assertIn(summary, pack)
        self.assertEqual(before, test_cw.CWTests.snapshot(self))
        addr.write_text('* t8 other\nbeta t1 caller\n')
        before = test_cw.CWTests.snapshot(self)
        pack = self.cw('handover', 'pack').stdout
        self.assertNotIn('Default work', pack)
        self.assertIn('Separate work', pack)
        self.assertIn(summary, pack)
        self.assertEqual(before, test_cw.CWTests.snapshot(self))

    def test_clipped_plan_and_decision_counts_link_to_source(self):
        table = ('| Task | Status |\n|---|---|\n| retired | Closed |\n'
                 + ''.join(f'| job {i} | Active |\n' for i in range(10)))
        body = records.replace_section(self.readme.read_text(), 'Plan', table)
        choices = ''.join(f'- Decision {i}\n' for i in range(6))
        self.readme.write_text(records.replace_section(body, 'Decisions', choices))
        before = test_cw.CWTests.snapshot(self)
        pack = self.cw('handover', 'pack').stdout
        self.assertIn('2 active plan rows omitted. See cowork/projects/alpha/README.md#plan', pack)
        self.assertIn('3 decision lines omitted. See cowork/projects/alpha/README.md#decisions', pack)
        self.assertEqual(pack.count('| job '), 8)
        self.assertEqual(pack.count('- Decision '), 3)
        self.assertIn('- Decision 5', pack)
        self.assertEqual(before, test_cw.CWTests.snapshot(self))

    def test_pack_accept_and_adopt_render_the_same_project_references(self):
        (self.root / 'notes/spec.md').touch()
        self.direction('[Spec](../../../notes/spec.md) and [Missing](missing.md).')
        self.cw('project', 'new', 'beta')
        beta = self.root / 'cowork/projects/beta/README.md'
        beta.write_text(records.replace_section(beta.read_text(), 'Direction', '`local.md`\n'))
        successor = test_cw.pending_successor(self.root)
        pack = self.cw('handover', 'pack', live=True)
        accept = self.cw('handover', '--accept', env={'HC_TERMINAL_ID': 't2', 'COWORK_TASK': str(successor)})
        adopt = self.cw('handover', 'adopt', env={'HC_TERMINAL_ID': 't3'})
        projects = [result.stdout.split('\nProjects:\n')[1].split('\nGit:\n')[0]
                    for result in (pack, accept, adopt)]
        self.assertEqual(projects[0], projects[1])
        self.assertEqual(projects[0], projects[2])
        self.assertIn('Must read: notes/spec.md, cowork/projects/alpha/missing.md (missing)\n', projects[0])
        self.assertIn('Must read: cowork/projects/beta/local.md (missing)\n', projects[0])
