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
from typing import Callable, NamedTuple

from . import approve, coords, core, herdr, locks, monitor, seats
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


def restart_warning(info):
    missing = [label for key, label in (('monitor_timers', 'monitor timers'),
                                       ('compact_read_receipts', 'compact read receipts'),
                                       ('monitor_on_file', 'on-file monitors'))
               if not info.get(key)]
    if not missing:
        return ''
    mode = ' --notify-only' if '--notify-only' in (info.get('argv') or []) else ''
    labels = ' and '.join(missing) if len(missing) < 3 else ', '.join(missing[:-1]) + ' and ' + missing[-1]
    warning = f'! watcher lacks {labels}'
    if not info.get('managed'):
        return f'{warning}; interrupt the foreground watcher and restart it manually in its previous mode{mode}'
    return f"{warning}; run 'cowork/cw watch stop' then 'cowork/cw watch start{mode}'"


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
            if warning := restart_warning(info):
                print(warning)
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


LIMIT = re.compile(r'(?i)\b(?:usage limit|(?:hit|reached) your [\w -]{0,20}limit|limit reached|limit will reset)')
RELATIVE = re.compile(r'(?i)\b(?:resets?|try again|available again)\s+in\s+'
                      r'((?:\d+\s*(?:days?|hours?|hrs?|minutes?|mins?|[dhm])\b[,\s]*(?:and\s+)?)+)')
ABSOLUTE = re.compile(r'(?i)\b(?:resets?(?:\s+at)?|try again at|available again at)\s+'
                      r'(?:(?P<mon>jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(?P<day>\d{1,2})'
                      r'(?:st|nd|rd|th)?,?\s*(?:(?P<year>\d{4}),?\s*)?(?:at\s+)?)?'
                      r'(?P<hour>\d{1,2})(?::(?P<minute>\d{2}))?\s*(?P<ampm>[ap]\.?m\b\.?)?'
                      r'(?:\s*\((?P<tz>UTC|[A-Za-z_]+(?:/[A-Za-z0-9_+-]+)+)\))?')
MONTHS = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()
RESUME_NOTE = '[cw watch] usage limit reset; continue your Brief per skill cowork-worker.'


def quota_reset(screen, now):
    """Reset time of a usage-limit notice near the end of a screen, else None (unknown formats)."""
    tail = [line.strip() for line in core.strip_ansi(screen).splitlines() if line.strip()][-15:]
    for i in reversed([i for i, line in enumerate(tail) if LIMIT.search(line)]):
        reset = notice_reset(' '.join(tail[i:i + 3]), now)
        if reset is not None:
            return reset
    return None


def notice_reset(text, now):
    match = RELATIVE.search(text)
    if match:
        units = dict(d=86400, h=3600, m=60)
        seconds = sum(int(n) * units[u[0].lower()] for n, u in re.findall(r'(\d+)\s*([a-zA-Z]+)', match[1]))
        return now + dt.timedelta(seconds=seconds) if seconds else None
    match = ABSOLUTE.search(text)
    if not match or not (match['ampm'] or match['minute']):
        return None
    hour, minute = int(match['hour']), int(match['minute'] or 0)
    if match['ampm']:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if match['ampm'][0].lower() == 'p' else 0)
    if hour > 23 or minute > 59:
        return None
    zone = now.tzinfo
    if match['tz']:
        try:
            from zoneinfo import ZoneInfo
            zone = ZoneInfo('UTC' if match['tz'].upper() == 'UTC' else match['tz'])
        except (ImportError, ValueError, KeyError, OSError):
            return None
    local = now.astimezone(zone)
    try:
        if match['mon']:
            year = int(match['year'] or local.year)
            reset = local.replace(year=year, month=MONTHS.index(match['mon'].lower()) + 1, day=int(match['day']),
                                  hour=hour, minute=minute, second=0, microsecond=0)
            if not match['year'] and reset < local - dt.timedelta(days=1):
                reset = reset.replace(year=year + 1)
            return reset
        reset = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
    except ValueError:
        return None
    # A time-only reset is within a day; one passed less than 6 h ago has already happened.
    return reset + dt.timedelta(days=1) if reset <= local - dt.timedelta(hours=6) else reset


BLOCKED_BATCH_WINDOW = 3.0
SPINNER = r'[⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏]'
TIME_PART = r'(?:\d+[smh]|\d+:\d{2})\b'
ELAPSED = rf'{TIME_PART}(?:\s+{TIME_PART})*'
UI_TIMER = rf'\({ELAPSED}(?:\s+[·•]\s+esc to interrupt)?\)'
UI_ACTIVITY = re.compile(
    rf'(?:{SPINNER}|[·•])?\s*(Working|Thinking|Running)(?:…|\.\.\.)?\s+'
    rf'{UI_TIMER}(?:\s+[·•│]\s+{ELAPSED})?', re.I)
UI_DECORATION = re.compile(
    rf'(?:{SPINNER}\s*(?:{UI_TIMER}|{ELAPSED})?\s*|[·•│]\s*{ELAPSED}\s*[·•│]?)?'
    r'(?:[─━═-]{4,})?')


def prompt_line(line):
    # Only normalize complete UI lines. Even "(1m)" can be part of a quoted filename.
    activity = UI_ACTIVITY.fullmatch(line)
    if activity:
        return activity[1]
    return '' if UI_DECORATION.fullmatch(line) else line


def blocked_fingerprint(status, screen):
    lines = [line.strip() for line in core.strip_ansi(screen).splitlines() if line.strip()]
    tail = [prompt_line(line) for line in lines[-25:]]
    prompt = [status.get('app'), status.get('kind'), status.get('msg'), tail]
    return hashlib.sha256(json.dumps(prompt, ensure_ascii=False).encode('utf-8')).hexdigest()


class BlockedNotice(NamedTuple):
    tid: str
    identity: str
    check: Callable
    future: asyncio.Future


class BlockedEpisode:
    """Coalesce updates while inspecting, without repeating an attempted permission action."""
    def __init__(self):
        self.pending = False
        self.attempted = set()


class WatchEvents:
    def __init__(self, root, notify_only):
        self.root = root
        self.notify_only = notify_only
        self.facts = {}
        self.episodes = {}
        self.blocked_alerted = {}
        self.blocked_batches = {}
        self.jobs = set()
        self.record_paths = {}
        self.refresh_after = 0
        self.seq = -1
        self.heartbeat = False
        self.reported = {}  # tid -> plain report lines when it went working after its last idle episode
        self.idle_since = {}
        self.lock_seen = {}
        self.lock_alerted = set()
        self.locks_due = 0
        self.resumed = set()

    def forget(self, tid):
        self.blocked_alerted.pop(tid, None)
        self.facts.pop(tid, None)
        self.reported.pop(tid, None)
        self.idle_since.pop(tid, None)
        episode = self.episodes.pop(tid, None)
        if episode:
            episode[1].cancel()

    def update(self, tid, facts):
        self.facts[tid] = facts
        reason = (facts.get('status') or {}).get('state')
        if reason in ('idle', 'done', 'finished', 'error') or facts.get('state') == 'finished':
            self.blocked_alerted.pop(tid, None)
        if facts.get('state') == 'finished':
            reason = 'finished' if facts.get('reason') not in ('killed', 'server_stop') else None
        if reason in ('idle', 'done'):
            reason = 'idle'
            self.idle_since.setdefault(tid, time.monotonic())
        else:
            self.idle_since.pop(tid, None)
        if reason == 'working' and tid not in self.reported:
            self.reported[tid] = self.report_lines(tid, facts.get('name', ''))
        previous = self.episodes.get(tid)
        if previous and previous[0] != reason:
            previous[1].cancel()
            del self.episodes[tid]
        blocked = None
        if reason == 'blocked':
            if tid in self.episodes:
                _, job, blocked = self.episodes[tid]
                if not job.done():
                    blocked.pending = True
                    return
                del self.episodes[tid]
            else:
                blocked = BlockedEpisode()
        if reason == 'idle' and (tid in self.episodes or tid not in self.reported):
            return  # Only a working -> idle transition seen by this watcher starts an idle episode.
        if reason in ('blocked', 'finished', 'error', 'idle') and tid not in self.episodes:
            baseline = self.reported.pop(tid) if reason == 'idle' else None
            job = asyncio.create_task(self.handle(tid, reason, baseline, blocked))
            self.episodes[tid] = reason, job, blocked
            self.jobs.add(job)
            job.add_done_callback(self.jobs.discard)

    def report_lines(self, tid, name):
        try:
            path = self.record_path(tid, name)
            return task_records.plain_reports(task_records.load_task(self.root, path)[1]) if path else set()
        except (core.CWError, OSError, ValueError) as exc:
            print(f'Watcher skipped report baseline for {tid}: {exc}', flush=True)
            return set()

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

    def notice_context(self, path, tid, name, reason, baseline):
        """Read ownership, routing and pending work together, including after screen I/O."""
        _, text, values = task_records.load_task(self.root, path)
        if (task_records.task_terminal(values) not in (tid, name) or values['status'] == 'closed'
                or values['seat'] in (*core.COORDINATOR_SEATS, *core.CHAT_SEATS)):
            return None
        if reason != 'blocked' and (values['status'] != 'running' or task_records.unresolved_reports(text, unread=True)):
            return None
        rows = coords.coordinator_rows(self.root)
        if tid in {row[0] for row in rows.values()}:
            return None
        dest = rows.get(task_records.resolved_project(self.root, path, values), rows['*'])[0]
        fyi = []
        if reason == 'idle':
            # A monitored seat waits by design. Its FYIs ride the next plain report.
            if monitor.active(self.root, path):
                return None
            fyi = task_records.pending_fyi(text)
            if not fyi and task_records.plain_reports(text) - baseline:
                return None
        return values, dest, fyi

    async def handle(self, tid, reason, baseline=None, blocked=None):
        while True:
            if blocked:
                blocked.pending = False
            await self.inspect_notice(tid, reason, baseline, blocked)
            if not blocked or not blocked.pending:
                return

    async def inspect_notice(self, tid, reason, baseline, blocked):
        await asyncio.sleep(2.5 if reason == 'blocked' else (12.0 if reason == 'idle' else 1.5))
        path = None
        attempted = blocked.attempted if blocked else set()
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
                def context():
                    return self.notice_context(path, tid, name, reason, baseline)

                def owns_terminal(record, terminal):
                    live_name = terminal.get('name')
                    return (terminal.get('address') == tid
                            and record.get('terminal') in (tid, live_name, f'{live_name} ({tid})'))

                def parent_notified(terminal):
                    facts = self.facts[tid]
                    return (life == 'short' and facts.get('parent', terminal.get('parent')) == dest
                            and facts.get('notify', terminal.get('notify', True)))

                initial = context()
                if not initial:
                    return
                values, dest, _ = initial
                life = seats.effective_seat(self.root, values['seat'], values.get('agent', '-'))['life']
                if dest == '-' or (life == 'short' and info.get('parent') == dest and info.get('notify') is True):
                    await asyncio.sleep(5)
                    continue
                live = herdr.terminal(await watch_hc('get', tid, '--json'))
                if parent_notified(live):
                    await asyncio.sleep(5)
                    continue
                if not owns_terminal(values, live):
                    return
                status = live.get('status') or {}
                if reason == 'finished':
                    if live.get('state') != 'finished' or live.get('reason') in ('killed', 'server_stop'):
                        return
                elif live.get('state') != 'live' or status.get('state') not in (('idle', 'done') if reason == 'idle' else (reason,)):
                    return
                if reason == 'blocked':
                    screen = await watch_hc('read', tid, '--lines', '0', raw=True)
                if (reason == 'blocked' and not self.notify_only and status.get('app') == 'antigravity'
                        and status.get('kind') == 'permission'):
                    keys = runtime_cw_keys(self.root, screen, status)
                    expected_cwd = task_records.task_cwd(self.root, values)
                    if keys and screen not in attempted:
                        navigation = keys[:-1]
                        for batch in filter(None, (navigation, ['enter'])):
                            if navigation and batch == ['enter']:
                                screen = await watch_hc('read', tid, '--lines', '0', raw=True)
                                keys = runtime_cw_keys(self.root, screen, status)
                            current = herdr.terminal(await watch_hc('get', tid, '--json'))
                            fresh = context()
                            if fresh is None or not owns_terminal(fresh[0], current):
                                return
                            reconsider = fresh[:2] != (values, dest) or parent_notified(current)
                            if reconsider:
                                break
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
                        if reconsider:
                            continue
                if reason in ('idle', 'error') and await self.quota_resume(tid, context):
                    return
                latest = context()
                if not latest:
                    return
                if latest[:2] != (values, dest):
                    continue  # A handover during inspection must also re-evaluate parent suppression.
                if reason == 'idle':
                    await self.idle_note(tid, path, dest, latest[2])
                    return
                if reason == 'blocked':
                    fp = blocked_fingerprint(status, screen)
                    if self.blocked_alerted.get(tid) == (dest, fp):
                        return

                    def check(current=None):
                        fresh = context()
                        if fresh is None:
                            return 'drop'
                        if fresh[:2] != (values, dest):
                            return 'retry'
                        if current is not None and (not owns_terminal(values, current) or parent_notified(current)
                                or current.get('state') != 'live' or (current.get('status') or {}).get('state') != 'blocked'):
                            return 'drop'
                        return 'send'

                    entry = BlockedNotice(tid, task_records.task_identity(self.root, path), check,
                                          asyncio.get_running_loop().create_future())
                    if await self.enqueue_blocked(dest, entry) == 'retry':
                        continue
                    return
                desc = {'error': 'reported an error', 'finished': 'exited'}[reason]
                note = f'[cw watch] {tid} ({task_records.task_identity(self.root, path)}) {desc}; hc read {tid} and answer per skill cowork.'
                await watch_hc('send', dest, note, '--json')
                print(f'Notified {dest}: {note}', flush=True)
                return
            except (core.CWError, OSError, ValueError, asyncio.TimeoutError) as exc:
                print(f'Watcher retry for {tid}: {exc}', flush=True)
                await asyncio.sleep(3)

    async def enqueue_blocked(self, dest, entry):
        if dest not in self.blocked_batches:
            entries = {}
            job = asyncio.create_task(self.flush_blocked(dest, entries))
            self.jobs.add(job)
            job.add_done_callback(self.jobs.discard)
            self.blocked_batches[dest] = entries, job
        batch = self.blocked_batches[dest]
        entries, job = batch
        entries[entry.tid] = entry
        try:
            return await entry.future
        finally:
            # A flap can already have registered a replacement for this terminal.
            if entries.get(entry.tid) is entry:
                del entries[entry.tid]
            if not entries:
                if self.blocked_batches.get(dest) is batch:
                    del self.blocked_batches[dest]
                job.cancel()

    async def flush_blocked(self, dest, entries):
        async def inspect(entry):
            if entry.future.done():
                return None
            action = entry.check()
            if action != 'send':
                entry.future.set_result(action)
                return None
            # The prompt may have changed during the window without an unblock event.
            screen = await watch_hc('read', entry.tid, '--lines', '0', raw=True)
            if entry.future.done():
                return None
            live = herdr.terminal(await watch_hc('get', entry.tid, '--json'))
            return live, blocked_fingerprint(live.get('status') or {}, screen)

        try:
            await asyncio.sleep(BLOCKED_BATCH_WINDOW)
            # Claim before I/O. New arrivals get a separate window, even during send.
            del self.blocked_batches[dest]
            batch = sorted(entries.values(), key=lambda entry: entry.tid)
            results = await asyncio.gather(*(inspect(e) for e in batch), return_exceptions=True)
            survivors = []
            for entry, result in zip(batch, results):
                if entry.future.done():
                    continue
                if isinstance(result, Exception):
                    entry.future.set_exception(result)
                    continue
                live, fingerprint = result
                try:
                    action = entry.check(live)
                except (core.CWError, OSError, ValueError) as exc:
                    entry.future.set_exception(exc)
                    continue
                if action != 'send' or self.blocked_alerted.get(entry.tid) == (dest, fingerprint):
                    entry.future.set_result(action)
                else:
                    survivors.append((entry, fingerprint))
            if not survivors:
                return
            if len(survivors) == 1:
                entry, _ = survivors[0]
                note = (f'[cw watch] {entry.tid} ({entry.identity}) is blocked on a prompt; '
                        f'hc read {entry.tid} and answer per skill cowork.')
            else:
                names = ', '.join(f'{e.tid} ({e.identity})' for e, _ in survivors)
                note = (f'[cw watch] {len(survivors)} seats blocked on prompts: {names}; '
                        'hc read each and answer per skill cowork.')
            await watch_hc('send', dest, note, '--json')
            for entry, fingerprint in survivors:
                if not entry.future.done():
                    self.blocked_alerted[entry.tid] = dest, fingerprint
                    entry.future.set_result('sent')
            print(f'Notified {dest}: {note}', flush=True)
        except (core.CWError, OSError, ValueError, asyncio.TimeoutError) as exc:
            for entry in entries.values():
                if not entry.future.done():
                    entry.future.set_exception(exc)

    async def idle_note(self, tid, path, dest, fyi):
        """Carry pending FYIs or flag a turn that ended without a plain report, once per idle episode."""
        identity = task_records.task_identity(self.root, path)
        if fyi:
            suffix, marker = task_records.fyi_carry(fyi)
            note = f'[cw watch] {tid} ({identity}) idle{suffix}'
        else:
            note = f'[cw watch] {tid} ({identity}) idle without a report; hc read {tid} and check its State.'
        await watch_hc('send', dest, note, '--json')
        if fyi:
            receipt = f'REPORT (carried): watcher idle note to {dest}{marker}'
            task_records.update_task(self.root, path, lambda current: task_records.receipt_append(current, receipt, 'carried'))
        print(f'Notified {dest}: {note}', flush=True)

    async def quota_resume(self, tid, context):
        """Nudge a seat stopped by a usage limit shortly after its reset, once per reset.

        False (the caller sends its usual note) when no new reset shows: unknown format or already nudged."""
        screen = await watch_hc('read', tid, '--lines', '0', raw=True)
        reset = quota_reset(screen, dt.datetime.now().astimezone())
        key = (tid, reset.isoformat() if reset else None)
        if reset is None or key in self.resumed:
            return False
        print(f'Watcher: {tid} hit a usage limit; resume nudge after {reset.isoformat()}.', flush=True)
        await asyncio.sleep(max(0, reset.timestamp() - time.time()) + 120)
        live = herdr.terminal(await watch_hc('get', tid, '--json'))
        if (live.get('state') == 'live' and (live.get('status') or {}).get('state') in ('error', 'idle', 'done')
                and context()):
            self.resumed.add(key)
            await watch_hc('send', tid, RESUME_NOTE, '--json')
            print(f'Nudged {tid}: {RESUME_NOTE}', flush=True)
        return True

    async def check_locks(self):
        """Alert a project coordinator once per episode about an idle holder or a stalled queue head."""
        now = time.monotonic()
        if now < self.locks_due:
            return
        self.locks_due = now + 30
        paths, seen = None, set()
        rows = coords.coordinator_rows(self.root)
        for path in sorted((self.root / 'cowork/locks').glob('*')):
            if path.name.startswith('.') or not path.is_file():
                continue
            try:
                holder, since, _, successor = locks.read_lock(core.inside(self.root, path))
                owner = holder if holder != '-' else successor
                if owner == '-':
                    continue
                paths = task_records.task_paths(self.root) if paths is None else paths
                record = task_records.resolve_task(self.root, None, owner, paths)
                dest = coords.coordinator_address(self.root, record)[0] if record else rows['*'][0]
                if holder != '-':
                    if record and monitor.active(self.root, record):
                        continue  # A monitored holder waits on its job by design.
                    tid = task_records.task_terminal(task_records.load_task(self.root, record)[2]) if record else '-'
                    tid = next((key for key, facts in self.facts.items() if tid in (key, facts.get('name'))), tid)
                    key = (path.name, holder, tid, self.idle_since.get(tid))
                    start, note = key[3], f'lock {path.name} held by {holder} whose terminal {tid} is idle'
                    if tid == dest:
                        continue
                else:
                    key = (path.name, '-', successor, since)
                    start, note = self.lock_seen.setdefault(key, now), f'lock {path.name} is free with next={successor}'
                seen.add(key)
                if start is None or now - start < 600 or key in self.lock_alerted or dest == '-':
                    continue
                note = f'[cw watch] {note} for >=10 min; check it per skill cowork.'
                await watch_hc('send', dest, note, '--json')
                self.lock_alerted.add(key)
                print(f'Notified {dest}: {note}', flush=True)
            except (core.CWError, OSError, ValueError, KeyError, asyncio.TimeoutError) as exc:
                print(f'Watcher lock check {path.name}: {exc}', flush=True)
        self.lock_seen = {key: value for key, value in self.lock_seen.items() if key in seen}
        self.lock_alerted &= seen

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
        info = dict(tid=tid, pid=os.getpid(), monitor_timers=True, compact_read_receipts=True, monitor_on_file=True,
                    name=current.get('name') or 'foreground',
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
        timer = asyncio.create_task(monitor.run(root, watch_hc, watcher.check_locks))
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
