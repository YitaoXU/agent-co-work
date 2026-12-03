"""Herdr command transport, terminal identities, and agent tab names."""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import urllib.request

from . import core


def hc(*args, raw=False, deadline=None):
    fields = {'keys': [key for key in args[2:] if key != '--json']} if args[0] == 'keys' else {}
    core.trace('hc.call', args=args, raw=raw, deadline=deadline, **fields)
    try:
        result = hc_result(*args, raw=raw, deadline=deadline)
    except core.CWError as exc:
        core.trace('hc.error', args=args, error_type=type(exc).__name__, message=str(exc),
              error=getattr(exc, 'error', None))
        raise
    if raw and args[0] == 'read':
        fields = {'screen': result, 'screen_sha1': hashlib.sha1(result.encode('utf-8')).hexdigest()}
    else:
        fields = {'result': result}
    core.trace('hc.result', args=args, **fields)
    return result


def hc_result(*args, raw=False, deadline=None):
    timeout = 60 if deadline is None else deadline - time.monotonic()
    if args[0] == 'wait' and '--timeout' in args:
        timeout = min(timeout, float(args[args.index('--timeout') + 1]) + core.WAIT_GRACE)
    inspection = ('inspect hc ls --all before retrying; launch may have occurred.' if args[0] == 'run'
                  else f'inspect hc read {args[1]} --lines 0 before retrying; delivery may have occurred.'
                  if args[0] in ('send', 'keys') else 'inspect terminal state before retrying.')
    if timeout <= 0:
        raise core.HCTimeout(f'hc {args[0]} deadline expired; inspection required: {inspection}')
    try:
        result = subprocess.run(['hc', *args], text=True, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise core.HCTimeout(f'hc {args[0]} timed out; inspection required: {inspection}') from exc
    except OSError as exc:
        raise core.CWError(f'Cannot run hc: {exc}') from exc
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        try:
            error = json.loads(detail).get('error', {})
        except (ValueError, AttributeError):
            error = {}
        raise core.HCError(f'hc {args[0]} failed ({result.returncode}): {detail}', error)
    if raw:
        return result.stdout
    try:
        data = json.loads(result.stdout)
    except ValueError as exc:
        raise core.CWError(f'hc {args[0]} returned invalid JSON: {result.stdout.strip()}') from exc
    if isinstance(data, dict) and data.get('error'):
        raise core.HCError(f'hc {args[0]}: {data["error"]}', data['error'])
    return data


def startup_remaining(name, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise core.CWError(f'{name} startup timed out after {core.STARTUP_TIMEOUT} seconds; inspect hc read {name} --lines 0 before retrying.')
    return remaining


def print_screen_tail(screen):
    print('\n'.join(screen.splitlines()[-12:]), file=sys.stderr)


def send_ready(name, message, deadline=None):
    startup_deadline = deadline
    deadline, delay = min(time.monotonic() + 60, deadline if deadline is not None else float('inf')), 1
    while True:
        if startup_deadline is not None:
            startup_remaining(name, startup_deadline)
        try:
            return hc('send', name, message, '--json', deadline=deadline)
        except core.HCTimeout:
            # Delivery is ambiguous and the budget may be exhausted. Leave
            # inspection to the caller; never resend a timed-out operation.
            raise
        except core.CWError as exc:
            # Even a failed transport may have delivered input. Inspect before
            # any decision; only the explicit pre-delivery startup rejection
            # is safe to retry automatically.
            screen = hc('read', name, '--lines', '0', raw=True, deadline=deadline)
            error = exc.error if isinstance(exc, core.HCError) else {}
            startup = (error.get('kind') == 'unavailable' and
                       'still starting' in error.get('message', '').lower())
            remaining = deadline - time.monotonic()
            if not startup or remaining <= 0:
                print_screen_tail(screen)
                if startup_deadline is not None:
                    startup_remaining(name, startup_deadline)
                raise
            time.sleep(min(delay, remaining))
            if time.monotonic() >= deadline:
                if startup_deadline is not None:
                    startup_remaining(name, startup_deadline)
                raise
            delay = min(delay * 2, 5)


def terminal(data):
    if isinstance(data, dict):
        for key in ('terminal', 'result'):
            if isinstance(data.get(key), dict):
                return {**{k: v for k, v in data.items() if k != key}, **terminal(data[key])}
        return data
    raise core.CWError('Expected a terminal object from hc.')


def terminals(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ('terminals', 'items', 'result'):
            if key in data:
                return terminals(data[key])
    raise core.CWError('Expected a terminal list from hc ls.')


def rename_herdr_tab(tid, name, expected_space=None, expected_tab=None):
    """Synchronize the visible tab, without making naming a launch gate."""
    if (not os.environ.get('HC_TERMINAL_ID') or not re.fullmatch(core.TID_RE, tid or '')
            or not name or name == '-'):
        return
    binary = shutil.which('herdr-app')
    if not binary:
        return
    try:
        attempts = 3 if expected_space and not expected_tab else 1
        for attempt in range(attempts):
            command = [binary, 'ls']
            core.trace('herdr-app.call', args=command)
            result = subprocess.run(command, capture_output=True, text=True, timeout=5)
            core.trace('herdr-app.result', returncode=result.returncode)
            if result.returncode:
                return
            for space in json.loads(result.stdout).get('spaces', []):
                if expected_space and space.get('id') != expected_space:
                    continue
                for tab in space.get('tabs', []):
                    if expected_tab and tab.get('id') != expected_tab:
                        continue
                    if not any(item.get('terminal') == tid for item in tab.get('terminals', [])):
                        continue
                    if tab.get('name') != name and tab.get('id'):
                        command = [binary, 'do', 'tab.rename', '--id', tab['id'], '--name', name]
                        core.trace('herdr-app.call', args=command)
                        result = subprocess.run(command, capture_output=True, text=True, timeout=5)
                        core.trace('herdr-app.result', returncode=result.returncode)
                    return
            if attempt + 1 < attempts:
                time.sleep(0.1)
    except (OSError, ValueError, TypeError, AttributeError, subprocess.TimeoutExpired) as exc:
        core.trace('herdr-app.error', error_type=type(exc).__name__)


class NoConversationRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward the CSRF header to a redirect destination.
        return None


def rename_agy_conversation(name):
    address, token, conversation = (os.environ.get(key) for key in (
        'ANTIGRAVITY_LS_ADDRESS', 'ANTIGRAVITY_CSRF_TOKEN', 'ANTIGRAVITY_CONVERSATION_ID'))
    if not all((address, token, conversation, name)) or name == '-':
        return
    match = re.fullmatch(r'(localhost|127\.0\.0\.1|::1|\[::1\]):([0-9]{1,5})', address)
    if not match or not 1 <= int(match[2]) <= 65535:
        return
    host = '[::1]' if match[1] == '::1' else match[1]
    try:
        request = urllib.request.Request(
            f'http://{host}:{match[2]}/product.v1.ConversationService/UpdateConversation',
            data=json.dumps({'conversationId': conversation, 'annotations': {'title': name}}).encode(),
            headers=dict(zip(('Content-Type', 'Connect-Protocol-Version', 'x-antigravity-csrf-token'),
                             ('application/json', '1', token))), method='POST')
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoConversationRedirect())
        with opener.open(request, timeout=2) as response:
            core.trace('agy.rename', status=response.status)
    except (OSError, ValueError) as exc:
        core.trace('agy.rename.error', error_type=type(exc).__name__)


def caller_is_agy(info):
    return ((info.get('status') or {}).get('app') == 'antigravity'
            or Path((info.get('foreground') or {}).get('name') or '').name == 'agy')
