"""Naming integration tests use fake GUI binaries and loopback HTTP only."""
from contextlib import contextmanager
import http.server
import json
import os
from pathlib import Path
import socket
import subprocess
import threading
import unittest
from unittest import mock

import shutil
import urllib.request
import test_cw
from cwlib import coords, herdr, records


class NamingTests(unittest.TestCase):
    for name in ('setUp', 'cw', 'configure', 'calls', 'clear_calls', 'install', 'new', 'snapshot'):
        locals()[name] = getattr(test_cw.CWTests, name)

    def app_calls(self):
        return [call[1:] for line in self.log.read_text().splitlines()
                if (call := json.loads(line))[0] == 'herdr-app'] if self.log.exists() else []

    def tabs(self, tid='t1', name='2', space='space-a', tab='tab-a'):
        return {'spaces': [{'id': space, 'tabs': [
            {'id': tab, 'name': name, 'terminals': [{'terminal': tid}]}]}]}

    def successor(self):
        p = self.new('successor', seat='coordinator-alt', kind='step')
        self.cw('set', p, 'kind=seat', 'parent=coordinator')
        return p

    def test_init_tab_matches_both_labels_and_fallback_name(self):
        tabs = self.tabs(tab='other-tab')
        tabs['spaces'] += self.tabs(space='other-space')['spaces']
        tabs['spaces'] += self.tabs()['spaces']
        self.configure(get={'t1': {'name': '', 'title': '',
                                   'labels': {'herdr.space': 'space-a', 'herdr.tab': 'tab-a'}}},
                       herdr_app={'polls': [tabs]})
        self.cw('init', '--apply', live=True)
        name = test_cw.DAY + '-coordinator'
        self.assertEqual(self.app_calls(), [['ls'], ['do', 'tab.rename', '--id', 'tab-a', '--name', name]])
        self.assertEqual((self.root / 'cowork/coordinator.addr').read_text(), f'* t1 {name}\n')
        self.assertIn(f'terminal: {name} (t1)',
                      (self.root / f'cowork/projects/_misc/{name[:8]}/{name[9:]}.md').read_text())
        self.clear_calls()
        self.cw('init', '--apply', live=True)
        self.assertEqual(self.app_calls(), [])

    def test_start_tab_appears_on_second_poll(self):
        self.install()
        p = self.new()
        self.configure(herdr_app={'polls': [{'spaces': []}, self.tabs(tid='t42')]})
        self.cw('start', p, live=True)
        self.assertEqual(self.app_calls(), [['ls'], ['ls'],
                         ['do', 'tab.rename', '--id', 'tab-a', '--name', test_cw.DAY + '-work']])

    def test_handover_launch_and_accept_rename_their_tabs(self):
        self.install(live=True)
        self.configure(accept=True, herdr_app={'polls': [self.tabs(tid='t42')]})
        self.cw('handover', 'context', live=True)
        name = test_cw.DAY + '-coordinator-2'
        self.assertEqual(self.app_calls()[-1], ['do', 'tab.rename', '--id', 'tab-a', '--name', name])
        (self.root / 'cowork/coordinator.addr').write_text('* t1 caller\n')
        p = self.successor()
        self.clear_calls()
        self.configure(get={'t2': {'name': '', 'title': '',
                                   'labels': {'herdr.space': 'space-a', 'herdr.tab': 'tab-a'}}},
                       herdr_app={'polls': [self.tabs(tid='t2')]})
        self.cw('handover', '--accept', live=True, env={'HC_TERMINAL_ID': 't2', 'COWORK_TASK': str(p)})
        self.assertEqual(self.app_calls(), [['ls'], ['do', 'tab.rename', '--id', 'tab-a', '--name', (p.parent.name + "-" + p.stem)]])
        self.assertIn(f'terminal: {(p.parent.name + "-" + p.stem)} (t2)', p.read_text())
        self.assertIn('status: running', p.read_text())
        self.assertEqual((self.root / 'cowork/coordinator.addr').read_text(), f'* t2 {(p.parent.name + "-" + p.stem)}\n')

    def test_tab_noops_and_bounded_polling(self):
        with mock.patch.dict(os.environ, HC_TERMINAL_ID='t1'):
            for scene, expected in ((self.tabs(name='named'), 1),
                                    (self.tabs(space='wrong'), 3),
                                    (self.tabs(tid='t2'), 3)):
                with self.subTest(scene=scene):
                    self.clear_calls()
                    self.configure(herdr_app={'polls': [scene]})
                    herdr.rename_herdr_tab('t1', 'named', 'space-a')
                    self.assertEqual(self.app_calls(), [['ls']] * expected)
            self.clear_calls()
            self.configure(herdr_app={'polls': [self.tabs(tab='wrong')]})
            herdr.rename_herdr_tab('t1', 'named', 'space-a', 'tab-a')
            self.assertEqual(self.app_calls(), [['ls']])

    def test_tab_invalid_identity_offline_or_missing_binary_is_noop(self):
        with mock.patch.object(subprocess, 'run') as run:
            for caller, tid, name in (('', 't1', 'name'), ('t1', None, 'name'),
                                      ('t1', 'bad/id', 'name'), ('t1', 't1', ''), ('t1', 't1', '-')):
                with mock.patch.dict(os.environ, HC_TERMINAL_ID=caller):
                    herdr.rename_herdr_tab(tid, name)
            with mock.patch.dict(os.environ, HC_TERMINAL_ID='t1'), \
                    mock.patch.object(shutil, 'which', return_value=None):
                herdr.rename_herdr_tab('t1', 'name')
            run.assert_not_called()

    def test_tab_failures_are_nonfatal(self):
        with mock.patch.dict(os.environ, HC_TERMINAL_ID='t1'):
            for config in ({'fail': True}, {'bad_json': True}, {'polls': [None]},
                           {'polls': [{'spaces': [{'tabs': [None]}]}]}):
                with self.subTest(config=config):
                    self.configure(herdr_app=config)
                    herdr.rename_herdr_tab('t1', 'name')
            for error in (OSError('unavailable'), subprocess.TimeoutExpired('herdr-app', 5)):
                with mock.patch.object(subprocess, 'run', side_effect=error):
                    herdr.rename_herdr_tab('t1', 'name')
            self.configure(herdr_app={'polls': [self.tabs()]})
            original = subprocess.run
            def fail_rename(command, **kwargs):
                if command[1] == 'do':
                    return subprocess.CompletedProcess(command, 9, '', 'failed')
                return original(command, **kwargs)
            with mock.patch.object(subprocess, 'run', side_effect=fail_rename):
                herdr.rename_herdr_tab('t1', 'name')
        self.configure(herdr_app={'fail': True})
        self.cw('init', '--apply', live=True)
        p = self.new()
        self.cw('start', p, live=True)
        self.assertIn('status: running', p.read_text())

    @contextmanager
    def conversation_server(self, status=200, redirect=None):
        requests = []
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                data = self.rfile.read(int(self.headers['Content-Length']))
                requests.append((self.path, self.headers, json.loads(data)))
                self.send_response(status)
                if redirect:
                    self.send_header('Location', redirect)
                self.end_headers()
                self.wfile.write(b'{}')
            def do_GET(self):
                requests.append((self.path, self.headers, None))
                self.send_response(200)
                self.end_headers()
            def log_message(self, *args):
                pass
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            env = dict(zip(('ANTIGRAVITY_LS_ADDRESS', 'ANTIGRAVITY_CSRF_TOKEN',
                            'ANTIGRAVITY_CONVERSATION_ID'),
                           (f'127.0.0.1:{server.server_port}', 'fixture-value', 'fixture-conversation')))
            # Proxy bypass must be effective even when inherited proxy settings are present.
            env.update(http_proxy='http://127.0.0.1:1', HTTP_PROXY='http://127.0.0.1:1', NO_PROXY='')
            yield env, requests
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_init_and_accept_update_only_caller_conversation(self):
        with self.conversation_server() as (env, requests):
            self.configure(get={'t1': {'name': '', 'title': '', 'status': {'app': 'antigravity'}}})
            self.cw('init', '--apply', live=True, env=env)
            p = self.successor()
            self.configure(get={'t2': {'name': '', 'title': '', 'foreground': {'name': '/bin/agy'}}})
            self.cw('handover', '--accept', live=True,
                    env={**env, 'HC_TERMINAL_ID': 't2', 'COWORK_TASK': str(p)})
            self.assertEqual([r[2]['annotations']['title'] for r in requests],
                             [test_cw.DAY + '-coordinator', (p.parent.name + "-" + p.stem)])
            for path, headers, body in requests:
                self.assertEqual(path, '/product.v1.ConversationService/UpdateConversation')
                self.assertEqual(headers['Content-Type'], 'application/json')
                self.assertEqual(headers['Connect-Protocol-Version'], '1')
                self.assertEqual(headers['x-antigravity-csrf-token'], 'fixture-value')
                self.assertEqual(body['conversationId'], 'fixture-conversation')

    def test_report_syncs_owned_terminal_once_and_rejects_mismatch(self):
        self.install(live=True)
        p = self.new()
        self.cw('set', p, 'terminal=Named conversation (t2)')
        with self.conversation_server() as (env, requests):
            self.cw('report', 'ready; evidence', live=True,
                    env={**env, 'COWORK_TASK': str(p), 'HC_TERMINAL_ID': 't2'})
            self.assertEqual([r[2]['annotations']['title'] for r in requests], ['Named conversation'])
            self.cw('report', 'ready; evidence', live=True,
                    env={**env, 'COWORK_TASK': str(p), 'HC_TERMINAL_ID': 't3'})
            self.assertEqual(len(requests), 1)
            with mock.patch.object(coords, '_AGY_SELF_SYNCED', False), mock.patch.dict(os.environ, {**env, 'COWORK_TASK': str(p), 'HC_TERMINAL_ID': 't2'}):
                coords.own_task(self.root)
                coords.own_task(self.root)
            self.assertEqual(len(requests), 2)
            self.cw('set', p, 'terminal=t2')
            self.cw('report', 'ready; evidence', live=True,
                    env={**env, 'COWORK_TASK': str(p), 'HC_TERMINAL_ID': 't2'})
            self.assertEqual(requests[-1][2]['annotations']['title'], (p.parent.name + "-" + p.stem))

    def test_launch_commands_do_not_rename_callers_conversation(self):
        self.install(live=True)
        p = self.new(seat='advisor', kind='step')
        outgoing = self.root / f'cowork/projects/_misc/{test_cw.DAY}/coordinator.md'
        with self.conversation_server() as (env, requests):
            env.update(COWORK_TASK=str(outgoing))
            self.cw('start', p, live=True, env=env)
            self.configure(accept=True)
            self.cw('handover', 'tokens', live=True, env=env)
            self.assertEqual(requests, [])

    def test_non_agy_caller_does_not_rename_conversation(self):
        with self.conversation_server() as (env, requests):
            self.cw('init', '--apply', live=True, env=env)
            p = self.successor()
            self.cw('handover', '--accept', live=True,
                    env={**env, 'COWORK_TASK': str(p), 'HC_TERMINAL_ID': 't2'})
            self.assertEqual(requests, [])

    def test_rebind_only_renames_the_resumed_agy_conversation(self):
        self.install(live=True)
        with self.conversation_server() as (env, requests):
            self.configure(get={'t1': {'state': 'finished'}})
            self.cw('rebind', env=dict(env, HC_TERMINAL_ID='t2'))
            self.assertFalse(requests)
            self.configure(get={'t2': {'state': 'finished'}, 't3': {'name': 'other', 'status': {'app': 'antigravity'}}})
            self.cw('rebind', env=dict(env, HC_TERMINAL_ID='t3'))
            self.assertEqual([r[2]['annotations']['title'] for r in requests], ['caller'])

    def test_invalid_addresses_and_incomplete_environment_never_connect(self):
        env = dict(zip(('ANTIGRAVITY_LS_ADDRESS', 'ANTIGRAVITY_CSRF_TOKEN', 'ANTIGRAVITY_CONVERSATION_ID'),
                       ('127.0.0.1:1234', 'fixture-value', 'fixture-conversation')))
        with mock.patch.object(socket.socket, 'connect') as connect, \
                mock.patch.object(urllib.request, 'build_opener') as opener:
            for address in ('example.invalid:80', '192.0.2.1:80', 'http://127.0.0.1:80',
                            'localhost:80/path', 'user@localhost:80', 'localhost:0', 'localhost:65536',
                            'localhost:1\n', 'localhost', '[::1]:abc', '127.1:80', 'localhost:80?x=1'):
                with self.subTest(address=address), mock.patch.dict(os.environ, {**env, 'ANTIGRAVITY_LS_ADDRESS': address}):
                    herdr.rename_agy_conversation('name')
            for missing in env:
                with mock.patch.dict(os.environ, {**env, missing: ''}):
                    herdr.rename_agy_conversation('name')
            with mock.patch.dict(os.environ, env):
                for name in ('', '-', None):
                    herdr.rename_agy_conversation(name)
            opener.assert_not_called()
            connect.assert_not_called()

    def test_all_allowed_loopback_forms_and_timeout(self):
        for address, host in (('localhost:1', 'localhost:1'), ('127.0.0.1:65535', '127.0.0.1:65535'),
                              ('::1:1234', '[::1]:1234'), ('[::1]:1234', '[::1]:1234')):
            env = dict(zip(('ANTIGRAVITY_LS_ADDRESS', 'ANTIGRAVITY_CSRF_TOKEN', 'ANTIGRAVITY_CONVERSATION_ID'),
                           (address, 'fixture-value', 'fixture-conversation')))
            with self.subTest(address=address), mock.patch.dict(os.environ, env), \
                    mock.patch.object(urllib.request, 'build_opener') as build:
                build.return_value.open.return_value.__enter__.return_value.status = 200
                herdr.rename_agy_conversation('name')
                call = build.return_value.open.call_args
                self.assertEqual(call.args[0].full_url, f'http://{host}/product.v1.ConversationService/UpdateConversation')
                self.assertEqual(call.kwargs, {'timeout': 2})
                self.assertEqual(build.call_args.args[0].proxies, {})

    def test_http_errors_connection_refused_and_redirect_are_nonfatal(self):
        self.install(live=True)
        p = self.new()
        self.cw('set', p, 'terminal=name (t2)')
        with self.conversation_server() as (destination, redirected):
            redirect = 'http://' + destination['ANTIGRAVITY_LS_ADDRESS'] + '/redirected'
            for status in (403, 302):
                with self.conversation_server(status, redirect) as (env, requests):
                    self.cw('report', 'ready; evidence', live=True,
                            env={**env, 'HC_TERMINAL_ID': 't2', 'COWORK_TASK': str(p)})
                    self.assertEqual(len(requests), 1)
            self.assertEqual(redirected, [])
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
            port = listener.getsockname()[1]
            # Bound but not listening: the connection must be refused.
            env['ANTIGRAVITY_LS_ADDRESS'] = f'127.0.0.1:{port}'
            self.cw('report', 'ready; evidence', live=True,
                    env={**env, 'HC_TERMINAL_ID': 't2', 'COWORK_TASK': str(p)})

    def test_cold_accept_skips_notification_and_keeps_receipt(self):
        self.install(live=True)
        self.cw('project', 'new', 'alpha')
        p = self.successor()
        self.clear_calls()
        self.cw('handover', '--accept', '--no-notify', live=True,
                env={'COWORK_TASK': str(p), 'HC_TERMINAL_ID': 't2'})
        self.assertEqual((self.root / 'cowork/coordinator.addr').read_text(), '* t2 caller\nalpha t2 caller\n')
        self.assertFalse(any(c[0] == 'send' for c in self.calls()))
        receipts = records.section(p.read_text(), 'Receipts')
        self.assertIn(f'HANDOVER acceptance to t1 (skipped): Coordinator handover accepted; {p} [no-notify]', receipts)
        self.assertNotIn('HANDOVER', records.section(p.read_text(), 'State'))
        self.assertIn('status: running', p.read_text())

    def test_notification_flags_require_accept_and_are_exclusive_before_changes(self):
        self.install(live=True)
        before = self.snapshot()
        for flag in ('--notify', '--no-notify'):
            for action in ((), ('context',), ('project', 'alpha'), ('adopt',), ('pack',)):
                result = self.cw('handover', *action, flag, live=True, code=1)
                self.assertIn(f'{flag} requires --accept', result.stderr)
        result = self.cw('handover', '--accept', '--notify', '--no-notify', live=True, code=2)
        self.assertIn('not allowed with argument', result.stderr)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.calls(), [])

    def test_context_and_project_preserve_alternate_seat(self):
        self.install(live=True)
        self.cw('project', 'new', 'alpha')
        outgoing = self.root / f'cowork/projects/_misc/{test_cw.DAY}/coordinator.md'
        self.cw('set', outgoing, 'seat=coordinator-alt')
        for flags in (('context',), ('project', 'alpha')):
            (self.root / 'cowork/coordinator.addr').write_text('* t1 caller\nalpha t1 caller\n')
            self.configure(accept=True)
            self.clear_calls()
            self.cw('handover', *flags, live=True, env={'COWORK_TASK': str(outgoing)})
            launch = next(call for call in self.calls() if call[0] == 'run')
            name = launch[launch.index('--name') + 1]
            p = self.root / f'cowork/projects/alpha/{name[:8]}/{name[9:]}.md'
            self.assertEqual(records.header(p.read_text())[0]['seat'], 'coordinator-alt')
            self.assertIn('agy', launch)
            self.assertFalse(any(c[0] == 'keys' for c in self.calls()))


if __name__ == '__main__':
    unittest.main()
