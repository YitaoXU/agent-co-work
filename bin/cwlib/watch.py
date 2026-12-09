"""Watcher lifecycle and terminal event handling."""

import asyncio
from contextlib import contextmanager
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import signal
import stat
import subprocess
import sys
import time

from . import approve, coords, core, herdr, monitor, seats
from . import records as task_records


def open_watch_lock(path, create=False):
    flags = os.O_RDWR | os.O_CREAT if create else os.O_RDONLY
    fd = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        os.close(fd)
        raise core.CWError(f'Expected a private regular watcher lock: {path}')
    return os.fdopen(fd, 'r+' if create else 'r')


def current_watch_inode(path, guard):
    try:
        return os.path.samestat(path.lstat(), os.fstat(guard.fileno()))
    except FileNotFoundError:
        return False


@contextmanager
def watch_lease(path, message):
    # A waiter can have opened an inode just before its previous owner unlinked it.
    while True:
        guard = open_watch_lock(path, create=True)
        try:
            fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            guard.close()
            raise core.CWError(message)
        if current_watch_inode(path, guard):
            break
        guard.close()
    try:
        yield guard
    finally:
        if current_watch_inode(path, guard):
            path.unlink()
        guard.close()


def watch_lock_info(path):
    try:
        guard = open_watch_lock(path)
    except FileNotFoundError:
        return False, {}
    with guard:
        try:
            fcntl.flock(guard, fcntl.LOCK_SH | fcntl.LOCK_NB)
            held = False
        except BlockingIOError:
            held = True
        try:
            data = json.load(guard)
        except ValueError:
            data = {}
        return held, data if isinstance(data, dict) else {}


MONITOR_RESTART_WARNING = ("! watcher lacks monitor timers; run 'cowork/cw watch stop' "
                           "then 'cowork/cw watch start'")


def startup_marker(root, name):
    return core.inside(root, 'cowork') / f'.watch-start-{hashlib.sha256(name.encode()).hexdigest()[:20]}'


def watcher_command(root, notify_only):
    return [sys.executable, str(core.cli_script()), '--root', str(root), 'watch',
            *(['--notify-only'] if notify_only else [])]


def manage_watch(root, action, notify_only=False, caller_info=None):
    path = core.inside(root, 'cowork') / '.watch.lock'
    # Serialize independent start/stop requests without leaving another lock file.
    with core.directory_lock(path.parent):
        held, info = watch_lock_info(path)
        if action == 'stop':
            if not path.exists():
                print('No watcher recorded.')
                return
            if not info.get('managed'):
                if held:
                    raise core.CWError('Foreground watcher: interrupt its process to stop it.')
            else:
                tid = info['tid']
                try:
                    actual = herdr.terminal(herdr.hc('get', tid, '--json'))
                except core.HCError as exc:
                    if exc.error.get('kind') != 'not_found' or held:
                        raise
                else:
                    if (actual.get('address') != tid or actual.get('name') != info['name']
                            or actual.get('created_ms') != info['created_ms']
                            or actual.get('cwd') != str(root)
                            or (actual.get('labels') or {}).get('cowork.watch') != info['managed']
                            or actual.get('argv') != info['argv']):
                        raise core.CWError('Recorded watcher identity changed; inspect before stopping.')
                    if actual.get('state') == 'live':
                        herdr.hc('kill', tid, '--json')
                    herdr.hc('rm', tid, '--json')
            if path.exists():
                with watch_lease(path, 'Watcher is still shutting down.'):
                    pass
            print('Watcher stopped.')
            return
        if held:
            print(f'Watcher already running: {info.get("name", "starting")} ({info.get("tid", "-")})')
            if not info.get("monitor_timers"):
                print(MONITOR_RESTART_WARNING)
            return
        caller = os.environ.get('HC_TERMINAL_ID')
        if not caller:
            raise core.CWError('A Herdr terminal is required for cw watch start.')
        caller_info = herdr.terminal(herdr.hc('get', caller, '--json')) if caller_info is None else caller_info
        space = (caller_info.get('labels') or {}).get('herdr.space')
        tag = os.urandom(16).hex()
        for attempt in range(9):
            name = coords.choose_name(root, 'cowork-watch', herdr.terminals(herdr.hc('ls', '--json')))
            try:
                result = herdr.terminal(herdr.hc('run', '--bg', '--no-parent', '--name', name, '--cwd', str(root),
                                     '--label', f'cowork.watch={tag}', *(['--label', f'herdr.space={space}'] if space else []),
                                     '--json', '--', *watcher_command(root, notify_only)))
                break
            except core.HCError as exc:
                if exc.error.get('kind') != 'name_taken' or attempt == 8:
                    raise
        tid = result['address']
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            held, owner = watch_lock_info(path)
            if held and owner.get('tid'):
                print(f'Watcher: {owner["name"]} ({owner["tid"]})')
                return
            time.sleep(0.05)
        raise core.CWError(f'Watcher {name} ({tid}) did not register; inspect hc read {tid}.')


async def watch_hc(*args, raw=False):
    child = await asyncio.create_subprocess_exec('hc', *args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        out, err = await asyncio.wait_for(child.communicate(), 70 if args[0] == 'send' else 5)
    finally:
        if child.returncode is None:
            try:
                child.kill()
            except ProcessLookupError:
                pass
            await child.wait()
    if child.returncode:
        detail = (err or out).decode().strip()
        try:
            error = json.loads(detail).get('error', {})
        except (ValueError, AttributeError):
            error = {}
        raise core.HCError(f'hc {args[0]} failed ({child.returncode}): {detail}', error)
    return out.decode() if raw else json.loads(out)


def runtime_cw_keys(root, screen, status):
    # Require the active permission menu in full. Earlier terminal output can contain
    # copied dialogs, arbitrary command text, or a different selection.
    lines, _ = approve.approval_menu(screen, 'agy')
    if lines.count('Requesting permission for:') != 1 or lines.count('Run this command?') != 1:
        return None
    active = [line for line in lines[lines.index('Requesting permission for:'):] if line]
    if len(active) < 7 or active[2] != 'Run this command?':
        return None
    command = active[1]
    # Permit plain words and quoted literal arguments, never shell expansion.
    word = r"""(?:[a-zA-Z0-9_./@%+:,=~-]+|'[^'\x00-\x1f]*'|"[^"\x00-\x1f`$!\\]*")"""
    if not re.fullmatch(r'cowork/cw(?: +' + word + r')+', command):
        return None
    if status.get('msg') != f'Approve Bash: {command}':
        return None
    choices = ["Yes, run command", "Yes, and always allow in this conversation for commands that start with 'cowork/cw'",
               "Yes, and always allow for commands that start with 'cowork/cw' (Persist to settings.json)", "No, cancel"]
    _, options = approve.approval_menu('\n'.join(active), 'agy')
    if [label for _, label in options] != choices:
        return None
    # Anchor the four numbered options immediately below the question.
    if any(not re.fullmatch(r'[>❯›●◉→*]?\s*' + str(i) + r'\.\s+' + re.escape(label), active[2+i])
           for i, label in enumerate(choices, 1)):
        return None
    return approve.approval_keys(root, '\n'.join(active), 'agy', require_selected=True)


class WatchEvents:
    def __init__(self, root, notify_only):
        self.root = root
        self.notify_only = notify_only
        self.facts = {}
        self.episodes = {}
        self.jobs = set()
        self.record_paths = {}
        self.refresh_after = 0
        self.seq = -1
        self.heartbeat = False

    def forget(self, tid):
        self.facts.pop(tid, None)
        episode = self.episodes.pop(tid, None)
        if episode:
            episode[1].cancel()

    def update(self, tid, facts):
        self.facts[tid] = facts
        reason = (facts.get('status') or {}).get('state')
        if facts.get('state') == 'finished':
            reason = 'finished' if facts.get('reason') not in ('killed', 'server_stop') else None
        previous = self.episodes.get(tid)
        if previous and previous[0] != reason:
            previous[1].cancel()
            del self.episodes[tid]
        if reason in ('blocked', 'finished', 'error') and tid not in self.episodes:
            job = asyncio.create_task(self.handle(tid, reason))
            self.episodes[tid] = reason, job
            self.jobs.add(job)
            job.add_done_callback(self.jobs.discard)

    def receive(self, obj):
        method = obj.get('method')
        p = obj.get('params', {})
        if method == 'heartbeat':
            if not self.heartbeat:
                print('Watcher received heartbeat.', flush=True)
                self.heartbeat = True
            return
        if method == 'missed' or (method is None and 'terminals' in obj):
            snapshot = p if method else obj
            fresh = {t['address']: t for t in snapshot['terminals']}
            self.seq = snapshot['seq']
            for tid in self.facts.keys() - fresh.keys():
                self.forget(tid)
            for tid, facts in fresh.items():
                self.update(tid, facts)
            print(f'Watcher received {method or "initial"} snapshot ({len(fresh)} terminals).', flush=True)
            return
        kind = p.get('type')
        if method != 'event' or kind not in ('created', 'restarted', 'status', 'finished', 'lost', 'removed'):
            return
        if p['seq'] <= self.seq:
            return
        self.seq = p['seq']
        tid, data = p['terminal'], p.get('data') or {}
        if kind == 'removed':
            self.forget(tid)
            return
        facts = {**self.facts.get(tid, {}), **data}
        if kind in ('finished', 'lost'):
            facts['state'] = 'finished'
        elif kind in ('created', 'restarted'):
            facts['state'] = data.get('state', 'live')
        self.update(tid, facts)

    def record_path(self, tid, name):
        if time.monotonic() >= self.refresh_after:
            records = {}
            for path in task_records.task_paths(self.root):
                try:
                    _, _, values = task_records.load_task(self.root, path)
                except (core.CWError, OSError, ValueError) as exc:
                    print(f'Watcher skipped record {path}: {exc}', flush=True)
                    continue
                assigned = task_records.task_terminal(values)
                if assigned != '-' and values['status'] != 'closed':
                    # Ambiguous ownership cannot select a coordinator for this terminal.
                    records[assigned] = path if assigned not in records else None
            self.record_paths = records
            self.refresh_after = time.monotonic() + 1
        matches = {self.record_paths[key] for key in (tid, name) if key in self.record_paths}
        return matches.pop() if len(matches) == 1 else None

    async def handle(self, tid, reason):
        await asyncio.sleep(2.5 if reason == 'blocked' else 1.5)
        path = None
        attempted = set()
        while True:
            try:
                info = self.facts[tid]
                name = info.get('name', '')
                if name and watch_lock_info(startup_marker(self.root, name))[0]:
                    await asyncio.sleep(1)
                    continue
                if path is None:
                    path = self.record_path(tid, name)
                if path is None:
                    return
                _, text, values = task_records.load_task(self.root, path)
                seat = values['seat']
                if (task_records.task_terminal(values) not in (tid, name) or values['status'] == 'closed'
                        or seat in (*core.COORDINATOR_SEATS, *core.CHAT_SEATS)):
                    return
                if reason != 'blocked' and (values['status'] != 'running' or task_records.unresolved_reports(text, unread=True)):
                    return
                rows = coords.coordinator_rows(self.root)
                dest = rows.get(task_records.resolved_project(self.root, path, values), rows['*'])[0]
                if tid in {row[0] for row in rows.values()}:
                    return
                life = seats.effective_seat(self.root, seat, values.get('agent', '-'))['life']
                if dest == '-' or (life == 'short' and info.get('parent') == dest and info.get('notify', True)):
                    await asyncio.sleep(5)
                    continue
                live = herdr.terminal(await watch_hc('get', tid, '--json'))
                live_name = live.get('name')
                if live.get('address') != tid or values.get('terminal') not in (tid, live_name, f'{live_name} ({tid})'):
                    return
                status = live.get('status') or {}
                if reason == 'finished':
                    if live.get('state') != 'finished' or live.get('reason') in ('killed', 'server_stop'):
                        return
                elif live.get('state') != 'live' or status.get('state') != reason:
                    return
                if (reason == 'blocked' and not self.notify_only and status.get('app') == 'antigravity'
                        and status.get('kind') == 'permission'):
                    screen = await watch_hc('read', tid, '--lines', '0', raw=True)
                    keys = runtime_cw_keys(self.root, screen, status)
                    expected_cwd = task_records.task_cwd(self.root, values)
                    if keys and screen not in attempted:
                        navigation = keys[:-1]
                        for batch in filter(None, (navigation, ['enter'])):
                            if navigation and batch == ['enter']:
                                screen = await watch_hc('read', tid, '--lines', '0', raw=True)
                                keys = runtime_cw_keys(self.root, screen, status)
                            current = herdr.terminal(await watch_hc('get', tid, '--json'))
                            if current.get('state') != 'live' or (current.get('status') or {}).get('state') != 'blocked':
                                return
                            cwd = (current.get('foreground') or {}).get('cwd', current.get('cwd'))
                            if current.get('status') != status or cwd != str(expected_cwd):
                                break
                            if batch == ['enter'] and (keys != ['enter'] or screen in attempted):
                                break
                            attempted.add(screen)
                            await watch_hc('keys', tid, *batch, '--json')
                        else:
                            print(f'Answered {tid} cowork/cw permission dialog.', flush=True)
                            await asyncio.sleep(2.5)
                            continue  # A still-blocked command after Enter needs a coordinator.
                if coords.coordinator_address(self.root, path)[0] != dest:
                    continue  # A handover during inspection must also re-evaluate parent suppression.
                desc = {'blocked': 'is blocked on a prompt', 'error': 'reported an error', 'finished': 'exited'}[reason]
                note = f'[cw watch] {tid} ({task_records.task_identity(self.root, path)}) {desc}; hc read {tid} and answer per skill cowork.'
                await watch_hc('send', dest, note, '--json')
                print(f'Notified {dest}: {note}', flush=True)
                return
            except (core.CWError, OSError, ValueError, asyncio.TimeoutError) as exc:
                print(f'Watcher retry for {tid}: {exc}', flush=True)
                await asyncio.sleep(3)

    async def follow(self):
        delay = 1
        while True:
            child = None
            try:
                child = await asyncio.create_subprocess_exec('hc', 'events', '--json', stdout=subprocess.PIPE,
                                                             limit=16 * 1024 * 1024)
                while raw := await child.stdout.readline():
                    obj = json.loads(raw)
                    self.receive(obj)
                    if obj.get('method') == 'heartbeat':
                        delay = 1
            except (OSError, ValueError, KeyError) as exc:
                print(f'Watcher event stream: {exc}', flush=True)
            finally:
                if child and child.returncode is None:
                    try:
                        child.terminate()
                    except ProcessLookupError:
                        pass
                    await child.communicate()
            print(f'Watcher reconnecting in {delay}s.', flush=True)
            await asyncio.sleep(delay)
            delay = min(10, delay * 2)


async def watch_foreground(root, notify_only):
    path = core.inside(root, 'cowork') / '.watch.lock'
    with watch_lease(path, 'A watcher already holds this project lock.') as lock:
        tid = os.environ.get('HC_TERMINAL_ID')
        current = herdr.terminal(herdr.hc('get', tid, '--json')) if tid else {}
        labels = current.get('labels') or {}
        argv = current.get('argv')
        info = dict(tid=tid, pid=os.getpid(), monitor_timers=True, name=current.get('name') or 'foreground',
                    space=labels.get('herdr.space'), started=dt.datetime.now(dt.timezone.utc).isoformat(),
                    created_ms=current.get('created_ms'), argv=argv if argv == watcher_command(root, notify_only) else None,
                    managed=labels.get('cowork.watch') if argv == watcher_command(root, notify_only) else None)
        lock.seek(0)
        lock.truncate()
        json.dump(info, lock)
        lock.flush()
        watcher = WatchEvents(root, notify_only)
        loop, task = asyncio.get_running_loop(), asyncio.current_task()
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            loop.add_signal_handler(sig, task.cancel)
        timer = asyncio.create_task(monitor.run(root, watch_hc))
        try:
            await watcher.follow()
        except asyncio.CancelledError:
            pass
        finally:
            pending = [timer, *watcher.jobs]
            for job in pending:
                job.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
            for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
                loop.remove_signal_handler(sig)
