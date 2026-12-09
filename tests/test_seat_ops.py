"""Seat changes, project ownership and machine configuration at the CLI boundary."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import shlex
import tempfile
import unittest
from unittest import mock

import test_cw
from cwlib import cli as cli_module, seats


class SeatOpsTests(unittest.TestCase):
    for name in ('cw', 'install', 'calls', 'clear_calls', 'configure', 'snapshot'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def setUp(self):
        # Registry tests need ordinary project roots outside the ignored .tmp tree.
        with mock.patch.object(test_cw, 'SCRATCH', Path(tempfile.gettempdir()).resolve()):
            test_cw.CWTests.setUp(self)

    def test_set_validates_whole_list_and_reports_inherited_running_records(self):
        self.install()
        table = self.root / 'cowork/seats.tsv'
        table.write_text('a codex old low short "--alpha" # keep a\nb agy old high long "--beta"\n')
        for name, seat, kind, status in [('task1', 'a', 'task', 'running'), ('step1', 'b', 'step', 'blocked'),
                                         ('seat1', 'a', 'seat', 'running'), ('overridden', 'b', 'task', 'running'),
                                         ('closed1', 'b', 'task', 'closed')]:
            result = self.cw('new', name, '--seat', seat, '--kind', 'step')
            self.cw('set', result.stdout.strip(), f'kind={kind}', f'status={status}',
                    'agent=codex:other:max' if name == 'overridden' else 'agent=-')
        before = self.snapshot()
        for names in ('a,missing', 'a,a', 'a,,b', ',a', 'b,'):
            self.cw('seat', 'set', names, 'codex', 'new', 'max', code=1)
            self.assertEqual(before, self.snapshot())
        out = self.cw('seat', 'set', 'a,b', 'codex', 'new', 'max').stdout
        for name in ('task1', 'step1', 'seat1'):
            self.assertIn('/' + name + ' (', out)
        self.assertNotIn('/overridden (', out)
        self.assertNotIn('/closed1 (', out)
        self.assertIn('dropped args: --beta', out)
        self.assertIn('# keep a', table.read_text())
        rows = seats.seats(self.root)
        self.assertEqual([(row['life'], row['args']) for row in rows.values()], [('short', '--alpha'), ('long', '-')])
        caller = self.root / f'cowork/projects/_misc/{test_cw.DAY}/coordinator.md'
        self.assertEqual(caller.read_text().count('- seat a:'), 1)
        self.assertIn('b: codex new max long', caller.read_text())

    def test_swap_explicit_matches_preview_args_replacement_and_retry(self):
        self.install()
        table = self.root / 'cowork/seats.tsv'
        table.write_text('a codex old low short "--alpha" # keep\nb agy custom high long\n')
        before = self.snapshot()
        args = ('seat', 'swap', 'old', 'new', '--agent=agy', '--args=--label "two words"')
        preview = self.cw(*args)
        self.assertIn('codex old low short', preview.stdout)
        self.assertIn('agy new low short', preview.stdout)
        self.assertEqual(before, self.snapshot())
        self.cw(*args, '--apply')
        rows = seats.seats(self.root)
        self.assertEqual(set(rows), {'a', 'b'})
        self.assertEqual(rows['a']['args'], '--label "two words"')
        self.assertEqual(rows['b']['model'], 'custom')
        after = self.snapshot()
        self.assertEqual(self.cw(*args, '--apply').stdout, 'No seats match model old; nothing to do.\n')
        self.assertEqual(after, self.snapshot())
        self.cw('seat', 'swap', 'new', 'newer', '--apply')
        self.assertEqual(seats.seats(self.root)['a']['args'], '--label "two words"')

    def test_machine_seed_registration_and_upgrade_drift(self):
        config = Path(self.env['COWORK_CONFIG_DIR'])
        config.mkdir()
        machine = config / 'seats.tsv'
        machine.write_text('worker-light codex preferred high long\n')
        self.cw('init')
        self.assertFalse((config / 'projects').exists())
        self.cw('init', '--apply', env={'COWORK_NO_REGISTER': '1'})
        table = self.root / 'cowork/seats.tsv'
        self.assertEqual(table.read_bytes(), machine.read_bytes())
        self.assertFalse((config / 'projects').exists())
        self.assertNotIn('differs from', self.cw('init', '--upgrade', '--apply').stdout)
        machine.write_text('worker-light codex newer-model high long\n')
        self.assertIn('differs from machine defaults', self.cw('init', '--upgrade').stdout)
        self.assertIn('preferred', table.read_text())
        self.cw('init', '--apply')
        self.assertEqual((config / 'projects').read_text().splitlines(), [str(self.root)])
        machine.unlink()
        self.assertIn('differs from kit template', self.cw('init', '--upgrade').stdout)
        machine.write_text('worker-light codex new high long "--extra"\n')
        self.assertIn('five columns', self.cw('init', '--upgrade', code=1).stderr)

    def test_parallel_installs_register_distinct_resolved_roots(self):
        roots = [self.work / name for name in ('first project', 'second project')]
        for root in roots:
            root.mkdir()
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda root: self.cw('init', '--apply', cwd=root), roots))
        registry = Path(self.env['COWORK_CONFIG_DIR']) / 'projects'
        self.assertCountEqual(registry.read_text().splitlines(), list(map(str, roots)))

    def test_scratch_component_skips_registration_without_touching_private_registry(self):
        ordinary = self.work / 'project.tmp'
        scratch = self.work / '.tmp' / 'scratch project'
        for root in (ordinary, scratch):
            root.mkdir(parents=True)
        self.cw('init', '--apply', cwd=ordinary)
        registry = Path(self.env['COWORK_CONFIG_DIR']) / 'projects'
        before = registry.read_bytes()
        self.assertEqual(registry.read_text().splitlines(), [str(ordinary)])
        self.cw('init', '--apply', cwd=scratch)
        self.assertTrue((scratch / 'cowork/cw').is_file())
        self.assertEqual(registry.read_bytes(), before)

    def test_swap_all_read_only_preview_and_coordinator_owned_apply(self):
        self.install()
        config = Path(self.env['COWORK_CONFIG_DIR'])
        machine = config / 'seats.tsv'
        machine.write_text('a codex old high long\n')
        table = self.root / 'cowork/seats.tsv'
        table.write_text('a codex old high long "--local"\n')
        peer = self.work / 'peer with spaces'
        peer.mkdir()
        self.cw('init', '--apply', cwd=peer, live=True, env={'HC_TERMINAL_ID': 't2'})
        peer_table = peer / 'cowork/seats.tsv'
        peer_table.write_text('a codex old high long "--peer"\n')
        offline = self.work / 'offline'
        offline.mkdir()
        self.cw('init', '--apply', cwd=offline)
        missing = self.work / 'missing'
        registry = config / 'projects'
        with registry.open('a') as stream:
            stream.write(f'{missing}\n{peer}\n')
        self.configure(get={'t2': {'argv': ['env', f'COWORK_ROOT={peer}', 'codex']}})
        self.clear_calls()
        args = ('seat', 'swap', 'old', 'next', '--agent=agy', '--effort=high', '--all')
        def snapshot():
            return {p: (p.read_bytes(), p.stat().st_mtime_ns) for directory in (self.root, peer, offline, config)
                    for p in directory.rglob('*') if p.is_file()}
        before = snapshot()
        out = self.cw(*args).stdout
        for value in (str(peer), '* coordinator t2', '(live)', '--peer', '--local', str(missing) + ': missing (skipped)'):
            self.assertIn(value, out)
        self.assertFalse(any(call[0] == 'send' for call in self.calls()))
        self.assertEqual(snapshot(), before)
        extra = '--label "two words"'
        out = self.cw(*args, '--args=' + extra, '--apply').stdout
        self.assertEqual(shlex.split(machine.read_text()), ['a', 'agy', 'next', 'high', 'long'])
        self.assertEqual(seats.seats(self.root)['a']['args'], extra)
        sends = [call for call in self.calls() if call[0] == 'send']
        self.assertEqual(len(sends), 1)
        self.assertEqual(sends[0][1], 't2')
        command = sends[0][2].split(f'in {peer}: ', 1)[1]
        self.assertEqual(shlex.split(command), ['cowork/cw', *args[:-1], '--args=' + extra, '--apply'])
        self.assertIn(f'{offline}: {command}', out)
        changed = {p for p, value in snapshot().items() if before.get(p) != value}
        self.assertEqual(changed, {machine, table, self.root / f'cowork/projects/_misc/{test_cw.DAY}/coordinator.md'})

    def test_swap_all_checks_peer_identity_and_rechecks_assignment_before_send(self):
        self.install()
        peer = self.work / 'peer'
        peer.mkdir()
        self.cw('init', '--apply', cwd=peer)
        (peer / 'cowork/seats.tsv').write_text('a codex old high long\n')
        address = peer / 'cowork/coordinator.addr'
        address.write_text('* t81 review-coordinator\n')
        args = ('seat', 'swap', 'old', 'next', '--all')
        valid = dict(name='review-coordinator', cwd=str(peer), argv=['env', f'COWORK_ROOT={peer}', 'codex'])
        command = f'{peer}: cowork/cw seat swap old next --apply'
        for changes in (dict(name='unrelated-session'), dict(address='t82'), dict(state='finished'),
                        dict(argv=['env', f'COWORK_ROOT={self.root}', 'codex']), dict(argv=['codex']),
                        dict(env={'COWORK_ROOT': str(peer)}, argv=['env', '-i', 'codex']),
                        dict(argv=['codex', f'COWORK_ROOT={peer}'])):
            with self.subTest(changes=changes):
                self.configure(get={'t81': {**valid, **changes}})
                self.clear_calls()
                preview = self.cw(*args).stdout
                self.assertIn(f'{peer}: * coordinator t81 review-coordinator (offline or unverified)', preview)
                self.assertIn(command, self.cw(*args, '--apply').stdout)
                self.assertFalse(any(call[0] == 'send' for call in self.calls()))

        apply_args = cli_module.parser().parse_args([*args, '--apply'])
        self.configure(get={'t81': {**valid, 'argv': ['codex'], 'env': {'COWORK_ROOT': str(peer)}}})
        self.clear_calls()
        inspect = seats.project_seat_change

        def handover(project, *args, **kwargs):
            if project == self.root:
                address.write_text('* t81 successor\n')
            return inspect(project, *args, **kwargs)

        with mock.patch.object(seats, 'project_seat_change', side_effect=handover), redirect_stdout(StringIO()) as out:
            self.assertEqual(seats.swap_all(self.root, apply_args), 0)
        self.assertIn(f'{peer}: * coordinator t81 review-coordinator (live)', out.getvalue())
        self.assertIn(command, out.getvalue())
        self.assertFalse(any(call[0] == 'send' for call in self.calls()))

    def test_local_commands_ignore_machine_files_and_new_displays_effective_seat(self):
        self.install()
        config = Path(self.env['COWORK_CONFIG_DIR'])
        (config / 'seats.tsv').write_text('malformed machine config\n')
        (config / 'projects').write_text('relative registry path\n')
        cli = self.root / 'cowork/cw'
        self.cw('project', 'new', 'alpha', script=cli)
        project = self.root / 'cowork/projects/alpha/README.md'
        project.write_text(project.read_text().replace('advisor: ask', 'advisor: auto'))
        self.cw('seats', script=cli)
        result = self.cw('new', 'writing', '--seat', 'worker-text', '--kind', 'task', '--project', 'alpha',
                         '--agent', 'codex:local:max', script=cli)
        self.assertEqual(result.stdout.strip(), f'cowork/projects/alpha/{test_cw.DAY}/writing.md')
        self.assertIn('seat worker-text: writing, translation and other text work -> codex local max long (task override)', result.stderr)
        self.assertIn('advisor: auto', result.stderr)
        self.cw('set', result.stdout.strip(), 'seat=worker-light', 'kind=step', script=cli)
        self.cw('start', result.stdout.strip(), '--print', script=cli)
        self.cw('lint', script=cli)
        table = self.root / 'cowork/seats.tsv'
        with table.open('a') as stream:
            stream.write('custom codex local high short\n')
        self.assertEqual(self.cw('new', 'legacy', '--seat', 'custom', '--kind', 'step', script=cli).stderr,
                         'seat custom -> codex local high short\n')
        project.write_text('\n'.join(l for l in project.read_text().split('\n') if not l.startswith('advisor:')))
        self.assertIn('advisor: ask', self.cw('new', 'legacyproj', '--seat', 'advisor', '--kind', 'task',
                                              '--project', 'alpha', script=cli).stderr)
        project.write_text(project.read_text().replace('project: alpha', 'project: alpha\nadvisor: sometimes'))
        self.assertIn('Invalid advisor mode', self.cw('lint', script=cli, code=1).stdout)
