"""Session capture, Herdr safety gates and recovery of an exited seat."""
import json
import os
from pathlib import Path
import unittest
from unittest import mock
import uuid

import test_cw
from cwlib import coords, core, herdr, records, watch


SID = '12345678-90ab-4cde-8f01-23456789abcd'
FOOTERS = {
    'claude': f'Resume this session with:\nclaude --model haiku --effort low --resume {SID}',
    'codex': f'To continue this session, run:\n  codex resume {SID}\nOr run codex resume --all and select old.',
    'agy': f'Resume with -c (or command below):\nagy --conversation={SID}',
}


class ResumeTests(unittest.TestCase):
    for name in ('cw', 'configure', 'calls', 'clear_calls', 'install', 'snapshot'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def setUp(self):
        test_cw.CWTests.setUp(self)
        self.install(live=True)
        self.path = self.root / f'cowork/projects/_misc/{test_cw.DAY}/chat.md'
        self.record()
        self.configure(get={'t8': {'state': 'finished'}})

    def record(self, path=None, agent='codex', seat='discussion', terminal='old (t8)', status='blocked', sid=SID):
        path = path or self.path
        text = records.new_text(path.stem, 'step', '-', seat)
        path.write_text(records.edit_header(text, dict(agent=f'{agent}:small:low', terminal=terminal,
                                                       status=status, session=f'{agent}:{sid}' if sid else '-')))

    def start(self, *options, code=0):
        return self.cw('start', '--resume', self.path, *options, live=True, code=code)

    def refused(self, message):
        self.clear_calls()
        before = self.path.read_bytes()
        self.assertIn(message, self.start(code=1).stderr)
        self.assertEqual(before, self.path.read_bytes())
        self.assertFalse({'run', 'send', 'rm'} & {c[0] for c in self.calls()})

    def test_optional_session_and_strict_validation(self):
        text = self.path.read_text().replace('session: codex:' + SID + '\n', '')
        self.assertNotIn('session', records.header(text)[0])
        for invalid in ('', 'none', 'agy:', 'x:id', 'codex:-bad', 'claude:two words', 'codex:x:y',
                        'agy:x\tz', 'claude:a\nstatus: closed', 'agy:id # comment'):
            with self.subTest(invalid=invalid), self.assertRaises(core.CWError):
                records.edit_header(text, dict(session=invalid))
        with self.assertRaisesRegex(core.CWError, 'Duplicate session'):
            records.header(self.path.read_text().replace('session:', 'session: -\nsession:'))
        self.path.write_text(text)
        self.cw('set', self.path, 'session=agy:' + SID)
        self.assertEqual(records.header(self.path.read_text())[0]['session'], 'agy:' + SID)

    def test_exact_footer_pair_only_in_last_ten_nonempty_lines(self):
        for agent, footer in FOOTERS.items():
            self.assertEqual(herdr.exit_session(agent, '\n\n'.join(footer.splitlines())), SID)
            for other in FOOTERS.keys() - {agent}:
                self.assertIsNone(herdr.exit_session(other, footer))
            for bad in (footer.splitlines()[1], 'quoted ' + footer, footer.replace(SID, SID + ' extra'),
                        footer + '\nnoise' * 9, 'Session ID: ' + SID, footer.replace(SID, '-flag')):
                self.assertIsNone(herdr.exit_session(agent, bad))

    def test_argv_name_receipt_and_footer_only_legacy_record(self):
        for agent, prefix in (
                ('claude', ['claude', '-n', 'old', '--model', 'small', '--effort', 'low', '--resume', SID]),
                ('codex', ['codex', '--no-daemon', 'resume', SID, '-m', 'small', '-c', 'model_reasoning_effort=low']),
                ('agy', ['agy', '--model', 'small', '--effort', 'low', '--conversation', SID])):
            with self.subTest(agent=agent):
                self.record(agent=agent, sid=None)
                self.path.write_text(self.path.read_text().replace('session: -\n', ''))
                self.configure(get={'t8': {'state': 'finished'}}, screen=FOOTERS[agent], edit_on_run=str(self.path))
                self.clear_calls()
                self.start()
                calls = self.calls()
                run = next(c for c in calls if c[0] == 'run')
                self.assertLess(next(i for i, c in enumerate(calls) if c[:2] == ['read', 't8']), calls.index(run))
                self.assertNotIn('rm', [c[0] for c in calls])
                self.assertEqual(run[run.index('--name') + 1], 'old')
                self.assertIn(f'COWORK_TASK={self.path}', run)
                self.assertIn('COWORK_SEAT=discussion', run)
                argv = run[run.index(agent):]
                sent = [c[2] for c in calls if c[0] == 'send']
                if agent == 'claude':
                    sent.append(argv.pop())
                self.assertEqual(argv, prefix)
                self.assertEqual(sent, [f'Your terminal was replaced; same task {self.path}. Check State and undelivered reports, then wait.'])
                _, text, values = records.load_task(self.root, self.path)
                self.assertEqual((values['terminal'], values['status'], values['session']), ('old (t42)', 'running', agent + ':' + SID))
                self.assertIn('agent wrote progress', text)
                self.assertEqual(records.section(text, 'State').count('TERMINAL resume t8 -> t42'), 1)

    def test_footer_overrides_stale_header_read_only_preview_and_busy_name(self):
        self.record(sid='older')
        self.configure(get={'t8': {'state': 'finished'}}, screen=FOOTERS['codex'], live=[{'name': 'old'}])
        before = self.snapshot()
        result = self.start('--print')
        self.assertEqual(before, self.snapshot())
        self.assertIn(f'--name {test_cw.DAY}-chat', result.stdout)
        self.assertIn('resume ' + SID, result.stdout)
        self.assertTrue(any('older' in line and SID in line for line in result.stderr.splitlines()))
        self.assertFalse(any(c[0] == 'run' for c in self.calls()))

    def test_header_when_footer_unusable_or_terminal_removed(self):
        self.configure(get={'t8': {'state': 'finished'}}, screen='No resume instructions.')
        self.assertIn('resume ' + SID, self.start('--print').stdout)
        self.configure(get={'t8': {'state': 'finished'}}, screen=f'Session ID: {SID}')
        self.assertIn('resume ' + SID, self.start('--print').stdout)
        stale = FOOTERS['codex'].replace(SID, str(uuid.uuid4()))
        self.configure(get={'t8': {'state': 'finished'}},
                       screen=stale + f'\nTo continue this session, run:\ncodex --no-daemon resume {SID}')
        self.assertIn('resume ' + SID, self.start('--print').stdout)
        self.clear_calls()
        self.configure(errors={'get': [{'kind': 'not_found'}]})
        self.assertIn('resume ' + SID, self.start('--print').stdout)

    def test_record_refusals(self):
        for options, message in ((dict(status='closed'), 'closed'), (dict(status='draft'), 'draft'),
                                 (dict(seat='coordinator'), 'cw rebind'), (dict(seat='coordinator-alt'), 'cw rebind'),
                                 (dict(terminal='-'), 'terminal ID'), (dict(sid=None), 'No codex session ID')):
            with self.subTest(options=options):
                self.record(**options)
                self.refused(message)
        self.record(agent='claude')
        self.path.write_text(records.edit_header(self.path.read_text(), dict(session='agy:' + SID)))
        self.refused('does not match')

    def test_audit_5_conflicting_reset_or_newer_unknown_heading(self):
        other = str(uuid.uuid4())
        for agent, screen in (
                ('codex', f'Session ID: {other}'),
                ('claude', f'Resume this session with:\nclaude --resume {other}'),
                ('codex', FOOTERS['codex'] + f'\nSession ID: {other}'),
                ('agy', FOOTERS['agy'] + '\nResume with -c (or command below):\nunknown')):
            with self.subTest(screen=screen):
                self.record(agent=agent)
                self.configure(get={'t8': {'state': 'finished'}}, screen=screen)
                before = self.path.read_bytes()
                self.clear_calls()
                error = self.start(code=1).stderr
                self.assertIn(SID, error)
                self.assertIn(other if other in screen else 'unknown', error)
                self.assertEqual(self.path.read_bytes(), before)
                self.assertFalse(any(c[0] == 'run' for c in self.calls()))

    def test_audit_7_wrap_up_steps_and_tasks_stay_finished(self):
        for kind in ('step', 'task'):
            with self.subTest(kind=kind):
                self.record(status='wrap-up')
                self.path.write_text(records.edit_header(self.path.read_text(), dict(kind=kind, approved='user, 2026-12-28')))
                self.refused('wrap-up')

    def test_audit_9_skip_note_commits_only_on_success(self):
        menu = 'Update available\n1. Update now\n> 2. Skip\n3. Skip until next version'
        before = self.path.read_bytes()
        for fail in (True, False):
            with self.subTest(fail=fail):
                self.log.with_suffix('.wait').write_text('0')
                self.clear_calls()
                self.configure(get={'t8': {'state': 'finished'}}, screens=['', menu, 'exit'],
                               waits=[{'status': 'blocked'}, {'reason': 'exit'} if fail else {}])
                self.start(code=int(fail))
                self.assertEqual([c[0] for c in self.calls()].count('run'), 1)
                if fail:
                    self.assertEqual(before, self.path.read_bytes())
                else:
                    self.assertEqual(self.path.read_text().count('startup: skipped codex update prompt'), 1)

    def test_live_unknown_wrong_address_and_inspection_failure(self):
        for old in ({'state': 'live'}, {'state': 'lost'}, {'state': 'finished', 'address': 't99'}):
            self.configure(get={'t8': old})
            self.refused('terminal')
        self.configure(fail=['get'])
        self.refused('hc get failed')
        self.configure(get={'t8': {'state': 'finished'}}, fail=['read'])
        self.refused('hc read failed')
        self.configure(get={'t8': {'state': 'finished'}}, live=[{'address': 't8'}])
        self.refused('live terminal list')

    def test_extra_args_cannot_redirect_the_resume(self):
        for agent, option in (('claude', '--fork-session'), ('agy', '--conversation=other'), ('codex', '--last')):
            self.record(agent=agent)
            self.path.write_text(records.edit_header(self.path.read_text(), {'args': option}))
            self.refused('conflict with --resume')

    def test_same_session_in_live_argv_foreground_or_other_record(self):
        for entry in ({'argv': ['env', 'codex', 'resume', SID]},
                      {'foreground': {'argv': ['claude', '--session-id', SID]}},
                      {'argv': ['agy', '--conversation=' + SID]}):
            self.configure(live=[{}], get={'t8': {'state': 'finished'}, 't2': entry})
            self.refused('already in use')
        other = self.path.with_name('other.md')
        self.record(other, terminal='t9')
        for state in ('live', 'unknown'):
            self.configure(get={'t8': {'state': 'finished'}, 't9': {'state': state}})
            self.refused('open record' if state == 'live' else 'Cannot verify')
        self.configure(get={'t8': {'state': 'finished'}, 't9': {'state': 'finished'}})
        self.start('--print')
        self.record(other, status='closed', terminal='t9')
        self.start('--print')
        with watch.watch_lease(watch.startup_marker(self.root, 'codex:' + SID), 'busy'):
            self.refused('already in progress')

    def test_failure_never_rebinds_or_relaunches(self):
        for agent in FOOTERS:
            self.record(agent=agent)
            before = self.path.read_bytes()
            self.configure(get={'t8': {'state': 'finished'}}, waits=[{'reason': 'exit'}])
            self.clear_calls()
            self.start(code=1)
            actions = [c[0] for c in self.calls()]
            self.assertEqual(actions.count('run'), 1)
            self.assertNotIn('send', actions)
            self.assertNotIn('rm', actions)
            self.assertEqual(before, self.path.read_bytes())

    def test_plain_start_hints_only_for_dead_known_session_and_resets_id(self):
        for agent in FOOTERS:
            self.record(agent=agent, seat='worker-light')
            self.clear_calls()
            result = self.cw('start', self.path, live=True)
            self.assertEqual(result.stderr.count('--resume'), 1)
            run = next(c for c in self.calls() if c[0] == 'run')
            self.assertNotIn(SID, run)
            saved = records.header(self.path.read_text())[0]['session']
            if agent == 'claude':
                fresh = run[run.index('--session-id') + 1]
                self.assertEqual(uuid.UUID(fresh).version, 4)
                self.assertEqual(saved, 'claude:' + fresh)
            else:
                self.assertEqual(saved, '-')
        self.configure(live=[{'address': 't8'}])
        self.record()
        self.assertNotIn('--resume', self.cw('start', self.path, '--print', live=True).stderr)

    def test_capture_only_owned_open_matching_seat_and_agy_root(self):
        env = dict(COWORK_TASK=str(self.path), HC_TERMINAL_ID='t8')
        claude = dict(CLAUDE_CODE_SESSION_ID='changed')
        agy = dict(ANTIGRAVITY_CONVERSATION_ID='changed')
        for options, extra in (({}, claude), (dict(agent='claude'), {}), (dict(agent='claude'), claude | agy),
                               (dict(agent='agy'), agy), (dict(agent='agy'), agy | dict(ANTIGRAVITY_ROOT_CONVERSATION_ID='root')),
                               (dict(agent='claude', status='closed'), claude), (dict(agent='claude', terminal='t9'), claude)):
            self.record(**options)
            before = self.path.read_bytes()
            with mock.patch.dict(os.environ, env | extra):
                coords.own_task(self.root)
            self.assertEqual(self.path.read_bytes(), before)
        self.record(agent='agy')
        self.cw('report', '--fyi', 'checked; here', env=env | agy | dict(ANTIGRAVITY_ROOT_CONVERSATION_ID='changed'))
        self.assertIn('session: agy:changed', self.path.read_text())

    def test_codex_only_verified_main_rollout(self):
        directory = self.work / 'sessions/2026/12/28'
        directory.mkdir(parents=True)
        path = directory / 'rollout-date-changed.jsonl'
        env = dict(HC_TERMINAL_ID='t8', COWORK_TASK=str(self.path), CODEX_THREAD_ID='changed', CODEX_HOME=str(self.work))
        with mock.patch.dict(os.environ, env):
            for source in (None, {'subagent': {'thread_spawn': {}}}, {}, 'cli'):
                if source is not None:
                    path.write_text(json.dumps(dict(type='session_meta', payload=dict(id='changed', source=source))) + '\n')
                if source == 'cli':
                    with mock.patch.object(Path, 'open', side_effect=PermissionError):
                        self.assertFalse(coords.main_codex_thread('changed'))
                coords.own_task(self.root)
                expected = 'changed' if source == 'cli' else SID
                self.assertEqual(records.header(self.path.read_text())[0]['session'], 'codex:' + expected)

    def test_rebind_chat_lookup_and_handover_accept_capture(self):
        self.record(agent='claude')
        env = dict(HC_TERMINAL_ID='t2', CLAUDE_CODE_SESSION_ID='rebound')
        self.cw('rebind', self.path, env=env)
        self.assertIn('session: claude:rebound', self.path.read_text())
        self.cw('report', '--fyi', 'checked; path', env=env | dict(CLAUDE_CODE_SESSION_ID='new'))
        self.assertIn('session: claude:new', self.path.read_text())
        successor = test_cw.pending_successor(self.root)
        self.cw('handover', '--accept', env=dict(HC_TERMINAL_ID='t3', COWORK_TASK=str(successor),
                                                 CLAUDE_CODE_SESSION_ID='accepted'))
        self.assertIn('session: claude:accepted', successor.read_text())
