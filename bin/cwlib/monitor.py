"""Persisted task schedules driven by the root's watcher wall-clock timer."""

import asyncio
from contextlib import asynccontextmanager, contextmanager
import datetime as dt
import fcntl
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
import time
import uuid

from . import coords, core, herdr, records


def open_watch_lock(path, create=False):
    flags = os.O_RDWR | os.O_CREAT if create else os.O_RDONLY
    fd = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        os.close(fd)
        raise core.CWError(f'Expected a private regular watcher lock: {path}')
    return os.fdopen(fd, 'r+' if create else 'r')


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


def agent_state(info):
    return (info.get('status') or {}).get('state')


def send_args(address, message, state):
    flags = ('--if', 'idle') if state == 'idle' else ()
    return 'send', *flags, address, message, '--json'


def busy_error(exc):
    return isinstance(exc, core.HCError) and exc.error.get('kind') in ('status_mismatch', 'blocked')


async def notify_once(hc, dest, note, check):
    """A standalone tick has no watcher batch. Defer busy destinations to the next tick."""
    info = herdr.terminal(await hc('get', dest, '--json'))
    if info.get('state') == 'live' and agent_state(info) in ('done', None):
        info = herdr.terminal(await hc('get', dest, '--json'))
    if info.get('state') != 'live' or agent_state(info) in ('working', 'blocked') or not check():
        return False
    try:
        await hc(*send_args(dest, note, agent_state(info)))
    except core.HCError as exc:
        if busy_error(exc):
            return False
        raise
    return True


def directory(root):
    path = root / 'cowork/.monitors'
    if path.is_symlink():
        raise core.CWError(f'Monitor directory must not be a symlink: {path}')
    return core.inside(root, path)


def monitor_path(root, task):
    identity = records.task_identity(root, task)
    return directory(root) / (identity.replace('/', '-') + '.json')


@contextmanager
def task_lock(root, task):
    path = monitor_path(root, task).with_suffix('.lock')
    path.parent.mkdir(parents=True, exist_ok=True)
    # Keep the inode: unlinking a flock file would split existing waiters.
    with os.fdopen(os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600), 'r+') as guard:
        deadline = time.monotonic() + 2
        while True:
            try:
                fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise core.CWError(f'Task close in progress: {records.task_identity(root, task)}; retry shortly.')
                time.sleep(0.05)
        yield


def on_file_relative(root, value):
    if not isinstance(value, str) or not value.isprintable():
        raise core.CWError('Invalid --on-file path.')
    target = root / value
    if target == root or '..' in target.parts or not target.is_relative_to(root):
        raise core.CWError(f'--on-file must name a file inside the project: {value}')
    return target.relative_to(root).as_posix()


def on_file_mode(root, rel, *, installing=False):
    """Pin each directory so a concurrent rename cannot redirect the next lookup."""
    *parents, leaf = Path(rel).parts
    flags = os.O_RDONLY | os.O_DIRECTORY
    try:
        dfd = os.open(root, flags)
        try:
            for part in parents:
                previous = dfd
                dfd = os.open(part, flags | os.O_NOFOLLOW, dir_fd=previous)
                os.close(previous)
            mode = os.lstat(leaf, dir_fd=dfd).st_mode
        except FileNotFoundError:
            return None
        finally:
            os.close(dfd)
    except OSError as exc:
        raise core.CWError(f'Cannot inspect --on-file path {rel}: {exc}') from exc
    if installing:
        raise core.CWError(f'--on-file path already exists: {rel}; inspect the job or remove the stale file first.')
    if stat.S_ISLNK(mode):
        raise core.CWError(f'--on-file must not use a symlink: {rel}')
    return mode


def is_regular_on_file(root, rel):
    try:
        mode = on_file_mode(root, rel)
        return mode is not None and stat.S_ISREG(mode)
    except (core.CWError, OSError):
        return False


def read(root, path, *, check_trigger=True):
    if path.is_symlink():
        raise core.CWError(f'Monitor must not be a symlink: {path}')
    data = json.loads(core.read(core.inside(root, path)))
    if not isinstance(data, dict):
        raise core.CWError(f'Invalid monitor: {path}')
    task = core.inside(root, data['taskfile'])
    if monitor_path(root, task) != path:
        raise core.CWError(f'Monitor identity mismatch: {path}')
    for key in ('every', 'next_due'):
        if type(data[key]) not in (int, float) or not math.isfinite(data[key]) or data[key] <= 0:
            raise core.CWError(f'Invalid monitor {key}: {path}')
    for key in ('until', 'on_file_retry_at'):
        if data.get(key) is not None and (type(data[key]) not in (int, float) or not math.isfinite(data[key])):
            raise core.CWError(f'Invalid monitor {key}: {path}')
    data.setdefault('on_file', None)
    data.setdefault('on_file_retry_at', None)
    if data.get('on_file_fired') is None:
        data['on_file_fired'] = False
    elif not isinstance(data['on_file_fired'], bool):
        raise core.CWError(f'Invalid monitor on_file_fired: {path}')
    rel = data['on_file']
    if rel is not None:
        if on_file_relative(root, rel) != rel:
            raise core.CWError(f'Invalid monitor on_file: {path}')
        if check_trigger:
            on_file_mode(root, rel)
            core.inside(root, rel)
    if data.get('target') is not None and not re.fullmatch(core.TID_RE, data['target']):
        raise core.CWError(f'Invalid monitor target: {path}')
    if not isinstance(data.get('generation'), str):
        raise core.CWError(f'Invalid monitor generation: {path}')
    return data


def entries(root):
    # A changed trigger cannot hide an installed fallback schedule from status.
    return [(path, read(root, path, check_trigger=False)) for path in sorted(directory(root).glob('*.json'))]


def timestamp(value):
    return dt.datetime.fromtimestamp(value, dt.timezone.utc).isoformat(timespec='seconds')


def duration(value):
    match = re.fullmatch(r'([1-9][0-9]*)([smhd])', value)
    if not match:
        raise core.CWError('--every needs a positive integer with s, m, h or d (for example 2h).')
    seconds = int(match[1]) * {'s': 1, 'm': 60, 'h': 3600, 'd': 86400}[match[2]]
    if seconds > 315360000:
        raise core.CWError('--every must be at most 3650d.')
    return seconds


def terminal_binding(values):
    """Return the lookup key and name without splitting a name-only header on spaces."""
    header = values.get('terminal') or '-'
    named = re.fullmatch(rf'(.+) \(({core.TID_RE})\)', header)
    return (named[2], named[1]) if named else (header, header)


def ineligible_reason(root, task, text, values, data_target=None, live=None):
    """Check both the owning seat and the current destination, including pinned overrides."""
    if values.get('seat') in (*core.COORDINATOR_SEATS, *core.CHAT_SEATS):
        return 'disallowed seat'
    if values['status'] in ('wrap-up', 'closed', 'blocked'):
        return f'status={values["status"]}'
    if records.state_blocked(text):
        return 'status=blocked'
    key, name = terminal_binding(values)
    target = data_target or key
    if target == '-':
        return None
    aliases = {target, name} if target == key else {target}
    if live:
        address = live.get('address')
        if live.get('state') == 'live':
            if not isinstance(address, str) or not re.fullmatch(core.TID_RE, address):
                return 'unverified target'
            if target != address and (data_target or key != name or target != live.get('name')):
                return 'unverified target'
        aliases.update((address, live.get('name')))
    aliases.difference_update((None, '', '-'))
    if any(aliases.intersection(row) for row in coords.coordinator_rows(root).values()):
        return 'coordinator target'
    for path in records.task_paths(root):
        if path == task:
            continue
        _, _, other = records.load_task(root, path)
        if other['status'] == 'closed' or not aliases.intersection(terminal_binding(other)):
            continue
        if other.get('seat') in core.COORDINATOR_SEATS:
            return 'coordinator target'
        if other.get('seat') in core.CHAT_SEATS:
            return 'chat target'
    return None


def short_interval(data, now):
    return data['every'] < 1200 and (data.get('until') is None or data['until'] - now > 5400)


def add(root, args):
    if args.every is None and args.on_file is None:
        raise core.CWError('Specify at least one of --every or --on-file.')
    interval = '1h' if args.every is None else args.every
    every = duration(interval)
    now = time.time()
    until = None
    if args.until:
        try:
            parsed = dt.datetime.fromisoformat(args.until.replace('Z', '+00:00'))
            if parsed.utcoffset() is None:
                raise ValueError()
            until = parsed.timestamp()
        except ValueError as exc:
            raise core.CWError('--until needs an ISO 8601 date/time with timezone, e.g. 2026-12-05T18:00:00+08:00.') from exc
        if until <= now:
            raise core.CWError('--until must be in the future.')
    if args.target and not re.fullmatch(core.TID_RE, args.target):
        raise core.CWError('--target needs a terminal ID, for example t8.')
    with task_lock(root, args.taskfile), core.directory_lock(root / 'cowork'):
        task, text, values = records.load_task(root, args.taskfile)
        reason = ineligible_reason(root, task, text, values, args.target)
        if reason:
            if reason == 'status=closed':
                raise core.CWError('Cannot add a monitor to a closed task.')
            raise core.CWError(f'Cannot add monitor ({reason}). Choose a draft, approved or running worker and worker target.')
        path = monitor_path(root, task)
        if path.is_symlink():
            raise core.CWError(f'Monitor must not be a symlink: {path}')
        records.default_outputs(root, task, values)  # Validate before installing.
        data = dict(taskfile=str(task.relative_to(root)), every=every, until=until,
                    target=args.target, next_due=now + every, generation=uuid.uuid4().hex, alerted=None)
        if args.on_file is not None:
            rel = on_file_relative(root, args.on_file)
            on_file_mode(root, rel, installing=True)
            core.inside(root, rel)
            data.update(on_file=rel, on_file_fired=False, on_file_retry_at=None)
        core.write(root, path, json.dumps(data, indent=2) + '\n')
        target = args.target or 'current terminal header'
        line = f'{timestamp(now)}: MONITOR {path.relative_to(root)}; every {interval}; target {target}; until {args.until or "-"}'
        if data.get('on_file'):
            line += f'; on-file {data["on_file"]}'
        core.write(root, task, records.state_append(text, line))
    if short_interval(data, now):
        print('Warning: short interval over a long window. Consider --on-file, --every 30m to 2h, or a nearer --until.',
              file=sys.stderr)
    print(line)


def remove(root, taskfile):
    with task_lock(root, taskfile), core.directory_lock(root / 'cowork'):
        task, text, _ = records.load_task(root, taskfile)
        path = monitor_path(root, task)
        if path.is_symlink():
            raise core.CWError(f'Monitor must not be a symlink: {path}')
        if not path.exists():
            print('No monitor installed.')
            return
        path.unlink()
        line = f'{timestamp(time.time())}: MONITOR removed {path.relative_to(root)}; removal verified'
        core.write(root, task, records.state_append(text, line))
    print(line)


def active(root, task):
    """Only a schedule that can still fire suppresses idle notifications."""
    try:
        path = monitor_path(root, task)
        if not path.exists():
            return False
        data = read(root, path, check_trigger=False)
        if data.get('until') is not None and time.time() >= data['until']:
            return False
        task, text, values = records.load_task(root, task)
        return ineligible_reason(root, task, text, values, data.get('target')) is None
    except (core.CWError, OSError, ValueError, KeyError):
        return False


def refuse_close(root, task):
    path = monitor_path(root, task)
    if path.exists() or path.is_symlink():
        raise core.CWError(f'Cannot close: monitor installed; run cw monitor rm {task.relative_to(root)} first.')


def lines(root):
    result = []
    now = time.time()
    for path, data in entries(root):
        try:
            task, text, values = records.load_task(root, data['taskfile'])
            target = data.get('target') or terminal_binding(values)[0]
            reason = ineligible_reason(root, task, text, values, data.get('target'))
        except (core.CWError, OSError, ValueError):
            target = data.get('target') or 'missing record'
            reason = 'unreadable record or routing'
        if data['until'] is not None and now >= data['until']:
            state = 'expired'
        elif reason == 'status=blocked':
            state = 'paused (blocked)'
        elif reason in ('status=wrap-up', 'status=closed'):
            state = f'stopped ({values["status"]})'
        else:
            state = f'inactive ({reason})' if reason else 'active'
        line = (f'{records.task_identity(root, data["taskfile"])}: every {data["every"]}s; target {target}'
                f' ({"override" if data.get("target") else "header"}); {state}; next {timestamp(data["next_due"])};'
                f' until {timestamp(data["until"]) if data["until"] is not None else "-"}; {path.relative_to(root)}')
        if data.get('on_file'):
            line += f'; on-file {data["on_file"]}' + (' (fired)' if data['on_file_fired'] else '')
        if state == 'active' and short_interval(data, now):
            line += ' ! short interval'
        result.append(line)
    return result


def current(root, path, claimed):
    if not path.exists():
        return False
    latest = read(root, path, check_trigger=False)
    return all(latest.get(key) == claimed.get(key)
               for key in ('generation', 'next_due', 'on_file_retry_at', 'on_file_fired'))


@asynccontextmanager
async def timer_lock(root):
    # Lifecycle commands can hold this lock while waiting for the watcher to exit.
    # Never block its event loop or signal handlers on a synchronous flock.
    fd = os.open(root / 'cowork', os.O_RDONLY)
    try:
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                await asyncio.sleep(0.05)
        yield
    finally:
        os.close(fd)


async def tick(root, path, hc, now=None, notify=None):
    """Claim one due check before I/O; missed intervals coalesce, including restarts."""
    async with timer_lock(root):
        now = time.time() if now is None else now
        if not path.exists():
            return
        # A changed filesystem entry disables only the trigger, never the fallback timer.
        data = read(root, path, check_trigger=False)
        if data['until'] is not None and now >= data['until']:
            return
        scheduled_due = now >= data['next_due']
        file_due = (bool(data['on_file']) and not data['on_file_fired']
                    and (data['on_file_retry_at'] is None or now >= data['on_file_retry_at'])
                    and is_regular_on_file(root, data['on_file']))
        if not (scheduled_due or file_due):
            return
        task, text, values = records.load_task(root, data['taskfile'])
        if ineligible_reason(root, task, text, values, data.get('target')):
            return
        if file_due:
            data['on_file_retry_at'] = now + 30
        if scheduled_due:
            data['next_due'] = now + data['every']
        core.write(root, path, json.dumps(data, indent=2) + '\n')
        claimed = dict(data)
    log = core.inside(root, records.default_outputs(root, task, values)) / 'monitor.log'
    target = data.get('target') or terminal_binding(values)[0]
    outcome = 'skipped'
    cancelled = False
    try:
        try:
            info = herdr.terminal(await hc('get', target, '--json')) if target != '-' else {'state': 'not_found'}
            if info.get('state') == 'live' and agent_state(info) == 'done':
                info = herdr.terminal(await hc('get', target, '--json'))
        except core.HCError as exc:
            if exc.error.get('kind') != 'not_found':
                raise
            info = {'state': 'not_found'}
        # Removal/replacement, expiry, closure and a header change during inspection
        # cancel this check. Never write back an old generation after rm/add.
        _, text, fresh = records.load_task(root, task)
        if (not current(root, path, claimed) or ineligible_reason(root, task, text, fresh, data.get('target'), info)
                or (not data.get('target') and terminal_binding(fresh)[0] != target)
                or (data['until'] is not None and time.time() >= data['until'])):
            outcome = 'cancelled'
        elif info.get('state') in ('finished', 'not_found'):
            if file_due:
                data['on_file_retry_at'] = data['next_due']
            if data.get('alerted') == target:
                outcome = 'unavailable (already alerted)'
            else:
                dest, _ = coords.coordinator_address(root, task)
                if dest == '-':
                    raise core.CWError('No current coordinator to alert.')
                note = (f'[cw monitor] {records.task_identity(root, task)} target {target} '
                        f'is {info["state"]}; inspect the task and its monitor.')

                def valid():
                    return (current(root, path, claimed) and coords.coordinator_address(root, task)[0] == dest
                            and (data['until'] is None or time.time() < data['until']))

                alert = notify(dest, note, valid) if notify else notify_once(hc, dest, note, valid)
                if await alert:
                    data['alerted'] = target
                    outcome = f'alerted {dest}: {info["state"]}'
                else:
                    data['next_due'] = min(data['next_due'], now + 2)
                    outcome = 'coordinator alert deferred'
        elif info.get('state') == 'live':
            data['alerted'] = None
            state = (info.get('status') or {}).get('state', 'unknown')
            if state in ('idle', 'done'):
                identity = records.task_identity(root, task)
                if file_due:
                    message = (f'[cw monitor] trigger file detected ({data["on_file"]}): {identity}; '
                               'inspect job completion/error, remove monitor before closing, and proceed per Brief')
                else:
                    message = (f'[cw monitor] scheduled check: {identity}; check job status/log tail only '
                               '(no full audit/analysis while running; no in-session polling); end turn if unchanged')
                # Pin delivery to the inspected ID even when the header was a name.
                await hc(*send_args(info['address'], message, state))
                if file_due:
                    data.update(on_file_fired=True, on_file_retry_at=None,
                                next_due=max(data['next_due'], now + data['every']))
                outcome = 'sent (on-file)' if file_due else 'sent'
            else:
                outcome = f'skipped {state}'
        else:
            outcome = 'skipped unknown terminal state'
    except asyncio.CancelledError:
        cancelled = True
        outcome = 'cancelled during delivery/inspection; inspect before retrying'
        raise
    except (core.CWError, OSError, ValueError, asyncio.TimeoutError) as exc:
        outcome = 'failed: ' + ' '.join(str(exc).split())
    finally:
        # A log failure must not replay a successfully delivered trigger.
        if not cancelled and outcome != 'cancelled' and data != claimed:
            async with timer_lock(root):
                if current(root, path, claimed):
                    core.write(root, path, json.dumps(data, indent=2) + '\n')
        log = core.inside(root, log)
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open('a', encoding='utf-8') as stream:
            stream.write(f'{timestamp(now)} target={target} {outcome}\n')


async def run(root, hc, extra=None, notify=None):
    while True:
        for path in sorted(directory(root).glob('*.json')):
            try:
                await tick(root, path, hc, notify=notify)
            except (core.CWError, OSError, ValueError, KeyError) as exc:
                print(f'Monitor {path.name}: {exc}', flush=True)
        if extra:
            await extra()
        await asyncio.sleep(1)
