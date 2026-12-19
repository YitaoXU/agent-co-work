"""Exercise cold handover and the read-only pack in disposable projects."""
import os
import subprocess
import sys
import unittest
from unittest import mock

import test_cw
from cwlib import cli, core, handover as handovers, records


class HandoverAdoptTests(unittest.TestCase):
    for name in ('cw', 'configure', 'calls', 'clear_calls', 'install', 'new', 'snapshot'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def setUp(self):
        scratch = test_cw.SCRATCH / 'handover-adopt'
        scratch.mkdir(parents=True, exist_ok=True)
        with mock.patch.object(test_cw, 'SCRATCH', scratch):
            test_cw.CWTests.setUp(self)
        self.install(live=True)

        self.old = self.root / f'cowork/projects/_misc/{test_cw.DAY}/coordinator.md'
        self.addr = self.root / 'cowork/coordinator.addr'
        self.fresh = {'HC_TERMINAL_ID': 't2'}
        self.cw('project', 'new', 'alpha')

    def test_read_only_pack_caps_verbatim_and_bundled_template(self):
        state = '\n- Exact spacing   here\n    indented evidence\n\n'
        handover = '- Next action\n  with context\n'
        body = records.replace_section(self.old.read_text(), 'State', state)
        self.old.write_text(records.replace_section(body, 'Handover', handover))
        repo = self.root / 'cowork/projects/alpha/README.md'
        body = records.replace_section(repo.read_text(), 'Direction', 'Deliver the release.\n')
        repo.write_text(records.replace_section(body, 'Decisions', ''.join(f'- Choice {n}\n' for n in range(7))))
        running = self.new('build', approve=False)
        body = records.edit_header(running.read_text(), {'status': 'running'})
        running.write_text(records.replace_section(body, 'State', ''.join(f'- Build {n}\n' for n in range(4))))
        self.configure(screen=''.join(f'screen {n}\n' for n in range(45)))
        subprocess.run(['git', 'init', '-q'], cwd=self.root, env=self.env, check=True)
        subprocess.run(['git', 'add', '.'], cwd=self.root, env=self.env, check=True)
        for n in range(13):
            (self.root / f'file{n:02}').write_text('new\n')
        before = self.snapshot()
        result = self.cw('handover', 'pack', '--from', f'{test_cw.DAY}/coordinator', env=self.fresh,
                         script=self.root / 'cowork/cw')
        self.assertEqual(self.snapshot(), before)
        for section in ('Rows:', 'Outgoing:', 'Board:', 'Needs you:', 'Needs coordinator:', 'Running:',
                        'Projects:', 'Git:', 'Screen:'):
            self.assertIn(section, result.stdout)
        for content in ('* t1 caller\nalpha t1 caller', '## State\n' + state, '## Handover\n' + handover,
                        'Deliver the release.', 'A  AGENTS.md', '... 3 more', 'screen 5\n', 'screen 44\n'):
            self.assertIn(content, result.stdout)
        self.assertEqual(result.stdout.count('- Choice '), 3)
        self.assertIn('Decisions:\n- Choice 4\n- Choice 5\n- Choice 6\n', result.stdout)
        git_section = result.stdout.split('\nGit:\n')[1].split('\nScreen:')[0]
        self.assertNotIn('A  cowork/', git_section)
        self.assertIn('A  .agents/skills/cowork/SKILL.md', git_section)
        self.assertEqual(result.stdout.count('Build '), 3)
        self.assertEqual(result.stdout.count('?? file'), 10)
        self.assertNotIn('screen 4\n', result.stdout)
        self.assertIn(['read', '--lines', '40', 't1'], self.calls())
        self.assertTrue(all(call[0] in ('get', 'read') for call in self.calls()))
        self.assertIn('templates/adopt-prompt.txt', (self.root / 'cowork/cwlib/_assets.py').read_text())

    def test_pack_keeps_unstarted_lost_and_shared_work_visible(self):
        day = test_cw.DAY
        pending = self.root / f'cowork/projects/alpha/{day}/review.md'
        pending.parent.mkdir(exist_ok=True)
        text = records.new_text('review', 'step', '-', 'worker-light', 'alpha')
        pending.write_text(records.edit_header(text, {'status': 'approved', 'approved': 'user, 2020-01-01'}))
        lost = self.new('lost', kind='step')
        text = records.edit_header(lost.read_text(), {'status': 'running', 'terminal': 'lost (t7)'})
        lost.write_text(records.receipt_append(text, 'REPORT (queued): ready', 'queued'))
        self.configure(get={'t7': {'error': {'kind': 'not_found', 'message': 'gone'}}})
        locks = self.root / 'cowork/locks'
        locks.mkdir(exist_ok=True)
        (locks / 'cpu').write_text(f'{day}/lost\t-\t-\t{day}/review\n')
        self.old.write_text(records.replace_section(self.old.read_text(), 'Handover', '- Now: inspect logs\n'))
        before = self.snapshot()
        for live in (False, True):
            output = self.cw('handover', 'pack', live=live).stdout
            for part in ('Handover summary unverified (single item)', f'{day}/review | approved | project=alpha',
                         f'{day}/lost | running | queued report #1 to coordinator', 'orphan queued receipt #1',
                         f'lock cpu: holder={day}/lost', f'next={day}/review', 'not_found' if live else 'Herdr unavailable'):
                self.assertIn(part, output)
        self.assertIn(f'{day}/review | approved | project=alpha', self.cw('status', '--compact').stdout)
        self.assertEqual(before, self.snapshot())
        self.assertFalse((self.root / 'cowork/.inbox').exists())

    def test_wrapped_handover_counts_as_one_item(self):
        summary = '- Now: check review\n  before continuing\n- Active: -\n'
        for extra in ('', '- Open decisions: approval pending\n'):
            self.old.write_text(records.replace_section(self.old.read_text(), 'Handover', summary + extra))
            before = self.snapshot()
            output = self.cw('handover', 'pack').stdout
            self.assertIn(summary + extra, output)
            self.assertEqual('Handover summary unverified' in output, not extra)
            self.assertEqual(before, self.snapshot())

    def test_state_only_checkpoint_and_receipt_only_refusal(self):
        body = records.replace_section(self.old.read_text(), 'Handover', '- Reason: adopt\n')
        body = records.replace_section(body, 'State', '')
        body = records.state_append(body, 'REPORT to review (delivered): archived')
        body = records.receipt_append(body, 'REPORT (undelivered): not yet delivered', 'undelivered')
        self.old.write_text(body)
        self.assertIn('session summary', self.cw('handover', 'context', live=True, code=1).stderr)
        self.old.write_text(records.state_append(body, 'Review checkout before release.'))
        self.configure(accept=True)
        self.cw('handover', 'context', live=True)
        self.assertIn('t42', self.addr.read_text())

    def test_adopt_default_all_rows_and_no_contact(self):
        self.cw('set', self.old, 'seat=coordinator-alt')
        old = self.old.read_bytes()
        self.configure(get={'t1': {'status': {'state': 'done'}},
                            't2': {'name': '', 'title': '', 'labels': {'herdr.tab': 'tab-new'}}},
                       herdr_app={'polls': [{'spaces': [{'tabs': [{'id': 'tab-new', 'terminals': [
                           {'terminal': 't2'}]}]}]}]})
        result = self.cw('handover', 'adopt', env=self.fresh)
        path = self.root / f'cowork/projects/alpha/{test_cw.DAY}/coordinator-2.md'
        _, body, values = records.load_task(self.root, path)
        name = test_cw.DAY + '-coordinator-2'
        self.assertEqual(self.addr.read_text(), f'* t2 {name}\nalpha t2 {name}\n')
        self.assertEqual([values[k] for k in ('kind', 'seat', 'status', 'parent', 'terminal', 'project')],
                         ['seat', 'coordinator-alt', 'running', 'coordinator', f'{name} (t2)', 'alpha'])
        self.assertIn(f'- Read outgoing coordinator record: {self.old.relative_to(self.root)}\n- Reason: adopt\n', body)
        self.assertEqual(values['handover'], 'all')
        self.assertIn('[no-notify]', records.section(body, 'Receipts'))
        self.assertIn('tab.rename', self.log.read_text())
        self.assertIn('Rows:', result.stdout)
        self.assertIn('Git status unavailable.', result.stdout)
        self.assertIn("user's consent", result.stdout)
        self.assertEqual(self.old.read_bytes(), old)
        self.assertTrue(all(call[0] in ('get', 'ls', 'read') for call in self.calls()))
        self.assertIn('already hold', self.cw('handover', 'adopt', env=self.fresh, code=1).stderr)

    def test_missing_source_and_single_project_survive_repeated_accept(self):
        self.cw('project', 'new', 'beta')
        self.configure(errors={'get': [{'kind': 'not_found', 'message': 'removed'}]}, get={'t1': {'state': 'finished'}})
        self.cw('handover', 'adopt', '--from', self.old, '--project', 'beta', '--seat', 'coordinator-alt', env=self.fresh)
        successor = self.root / f'cowork/projects/beta/{test_cw.DAY}/coordinator-2.md'
        self.assertEqual(records.header(successor.read_text())[0]['seat'], 'coordinator-alt')
        self.assertEqual(records.header(successor.read_text())[0]['handover'], 'project beta')
        address = '* t1 caller\nalpha t1 caller\nbeta t2 caller\n'
        self.assertEqual(self.addr.read_text(), address)
        self.assertNotIn('read', [call[0] for call in self.calls()])
        self.clear_calls()
        text = records.replace_section(successor.read_text(), 'Handover', '- Now: beta only\n')
        successor.write_bytes(text.replace('\n', '\r\n').encode())
        before = self.snapshot()
        repeat = self.cw('handover', '--accept', '--notify', env=self.fresh)
        self.assertEqual(before, self.snapshot())
        self.assertEqual(successor.read_text().count('HANDOVER acceptance '), 1)
        self.assertIn('beta t2 caller', repeat.stdout)
        self.assertEqual(self.addr.read_text(), address)
        self.assertNotIn('send', [call[0] for call in self.calls()])

    def test_receiptless_legacy_scoped_adopt_rejects_competing_caller(self):
        self.cw('project', 'new', 'beta')
        self.cw('handover', 'adopt', '--project', 'beta', env=self.fresh)
        path = self.root / f'cowork/projects/beta/{test_cw.DAY}/coordinator-2.md'
        legacy = path.read_text().replace('handover: project beta\n', '')
        path.write_text(records.replace_section(legacy, 'Receipts', ''))
        self.assertIn('- Reason: adopt', path.read_text())
        self.assertEqual(self.addr.read_text(), '* t1 caller\nalpha t1 caller\nbeta t2 caller\n')
        self.clear_calls()
        before = self.snapshot()
        for caller, code in (('t2', 0), ('t9', 1)):
            result = self.cw('handover', '--accept', '--notify', code=code,
                             env={'HC_TERMINAL_ID': caller, 'COWORK_TASK': str(path)})
            if code:
                self.assertIn('bound to another terminal', result.stderr)
            self.assertEqual(before, self.snapshot())
            self.assertNotIn('send', [call[0] for call in self.calls()])
        self.addr.write_text('* t1 caller\nalpha t1 caller\nbeta t3 next\n')
        before = self.snapshot()
        result = self.cw('handover', '--accept', '--notify', env=self.fresh | {'COWORK_TASK': str(path)}, code=1)
        self.assertIn('Inspect', result.stderr)
        self.assertEqual(before, self.snapshot())
        self.assertNotIn('send', [call[0] for call in self.calls()])

    def test_working_or_already_holding_rows_refuses_before_mutation(self):
        self.configure(get={'t1': {'state': 'live', 'status': {'state': 'working'}}})
        before = self.snapshot()
        self.assertIn('ask the user to stop it first', self.cw('handover', 'adopt', env=self.fresh, code=1).stderr)
        self.assertIn('already hold', self.cw('handover', 'adopt', live=True, code=1).stderr)
        self.assertEqual(before, self.snapshot())
        self.assertEqual(self.calls(), [['get', 't1', '--json']])

    def test_assigned_caller_is_not_a_fresh_terminal(self):
        worker = self.new('busy', kind='step')
        self.cw('set', worker, 'terminal=worker (t2)', 'status=running')
        before = self.snapshot()
        self.assertIn('assigned to', self.cw('handover', 'adopt', env=self.fresh, code=1).stderr)
        self.assertEqual(before, self.snapshot())
        self.assertFalse(self.calls())

    def test_address_write_failure_rolls_back_new_seat_before_retry(self):
        original = core.write
        def fail_address(root, path, text, **kwargs):
            if path == 'cowork/coordinator.addr':
                raise OSError('address write failed')
            original(root, path, text, **kwargs)
        before = self.snapshot()
        with mock.patch.dict(os.environ, self.fresh), mock.patch.object(core, 'write', side_effect=fail_address):
            with self.assertRaisesRegex(OSError, 'address write failed'):
                handovers.handover(self.root, cli.parser().parse_args(['handover', 'adopt']))
        self.assertEqual(before, self.snapshot())
        self.cw('handover', 'adopt', env=self.fresh)
        self.assertEqual(self.addr.read_text(), '* t2 caller\nalpha t2 caller\n')

    def test_ambiguous_lists_candidates_and_current_coordinator_defaults_to_own_rows(self):
        other = self.old.with_name('other.md')
        body = records.new_text('other', 'seat', '-', 'coordinator-alt')
        other.write_text(records.edit_header(body, {'terminal': 'other (t3)', 'status': 'running'}))
        self.addr.write_text('* t1 caller\nalpha t3 other\n')
        before = self.snapshot()
        for action in ('pack', 'adopt'):
            result = self.cw('handover', action, env=self.fresh, code=1)
            for path in (self.old, other):
                self.assertIn(str(path.relative_to(self.root)), result.stderr)
        result = self.cw('handover', 'pack', env={'HC_TERMINAL_ID': 't3'})
        self.assertIn('Rows:\nalpha t3 other\n', result.stdout)
        self.assertNotIn('* t1 caller', result.stdout)
        self.assertEqual(before, self.snapshot())

    def test_competing_adopt_and_accept_have_one_owner_and_one_receipt(self):
        successor = test_cw.pending_successor(self.root, name="pending", seat='coordinator-alt')
        commands = [(['adopt', '--from', str(self.old)], self.fresh),
                    (['--accept'], {'HC_TERMINAL_ID': 't3', 'COWORK_TASK': str(successor)})]
        procs = [subprocess.Popen([sys.executable, str(test_cw.CW), 'handover', *args], cwd=self.root,
                                  env={**self.env, **env, 'FAKE_LOG': str(self.work / (env['HC_TERMINAL_ID'] + '.log'))},
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for args, env in commands]
        results = [proc.communicate(timeout=20) for proc in procs]
        self.assertEqual(sorted(proc.returncode for proc in procs), [0, 1], results)
        adopted = procs[0].returncode == 0
        tid = 't2' if adopted else 't3'
        self.assertEqual(self.addr.read_text(), f'* {tid} caller\nalpha {tid} caller\n')
        created = self.root / f'cowork/projects/alpha/{test_cw.DAY}/coordinator-2.md'
        self.assertEqual(created.is_file(), adopted)
        self.assertEqual('[no-notify]' in successor.read_text(), not adopted)
