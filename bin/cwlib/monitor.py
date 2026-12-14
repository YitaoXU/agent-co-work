"""Persisted task schedules driven by the root's watcher wall-clock timer."""

import asyncio
from contextlib import asynccontextmanager, contextmanager
import datetime as dt
import fcntl
import json
import math
import os
import re
import time
import uuid

from . import coords, core, herdr, records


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


def read(root, path):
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
    if data.get('until') is not None and (type(data['until']) not in (int, float) or not math.isfinite(data['until'])):
        raise core.CWError(f'Invalid monitor until: {path}')
    if data.get('target') is not None and not re.fullmatch(core.TID_RE, data['target']):
        raise core.CWError(f'Invalid monitor target: {path}')
    if not isinstance(data.get('generation'), str):
        raise core.CWError(f'Invalid monitor generation: {path}')
    return data


def entries(root):
    return [(path, read(root, path)) for path in sorted(directory(root).glob('*.json'))]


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


def add(root, args):
    every = duration(args.every)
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
        core.write(root, path, json.dumps(data, indent=2) + '\n')
        target = args.target or 'current terminal header'
        line = f'{timestamp(now)}: MONITOR {path.relative_to(root)}; every {args.every}; target {target}; until {args.until or "-"}'
        core.write(root, task, records.state_append(text, line))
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
        data = read(root, path)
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
    for path, data in entries(root):
        try:
            task, text, values = records.load_task(root, data['taskfile'])
            target = data.get('target') or terminal_binding(values)[0]
            reason = ineligible_reason(root, task, text, values, data.get('target'))
        except (core.CWError, OSError, ValueError):
            target = data.get('target') or 'missing record'
            reason = 'unreadable record or routing'
        if data['until'] is not None and time.time() >= data['until']:
            state = 'expired'
        elif reason == 'status=blocked':
            state = 'paused (blocked)'
        elif reason in ('status=wrap-up', 'status=closed'):
            state = f'stopped ({values["status"]})'
        else:
            state = f'inactive ({reason})' if reason else 'active'
        result.append(f'{records.task_identity(root, data["taskfile"])}: every {data["every"]}s; target {target}'
                      f' ({"override" if data.get("target") else "header"}); {state}; next {timestamp(data["next_due"])};'
                      f' until {timestamp(data["until"]) if data["until"] is not None else "-"}; {path.relative_to(root)}')
    return result


def current(root, path, data):
    if not path.exists():
        return False
    latest = read(root, path)
    return latest['generation'] == data['generation'] and latest['next_due'] == data['next_due']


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


async def tick(root, path, hc, now=None):
    """Claim one due check before I/O; missed intervals coalesce, including restarts."""
    now = time.time() if now is None else now
    async with timer_lock(root):
        if not path.exists():
            return
        data = read(root, path)
        if now < data['next_due'] or (data['until'] is not None and now >= data['until']):
            return
        task, text, values = records.load_task(root, data['taskfile'])
        if ineligible_reason(root, task, text, values, data.get('target')):
            return
        data['next_due'] = now + data['every']
        core.write(root, path, json.dumps(data, indent=2) + '\n')
    log = core.inside(root, records.default_outputs(root, task, values)) / 'monitor.log'
    target = data.get('target') or terminal_binding(values)[0]
    outcome = 'skipped'
    cancelled = False
    alerted = data.get('alerted')
    try:
        try:
            info = herdr.terminal(await hc('get', target, '--json')) if target != '-' else {'state': 'not_found'}
        except core.HCError as exc:
            if exc.error.get('kind') != 'not_found':
                raise
            info = {'state': 'not_found'}
        # Removal/replacement, expiry, closure and a header change during inspection
        # cancel this check. Never write back an old generation after rm/add.
        _, text, fresh = records.load_task(root, task)
        if (not current(root, path, data) or ineligible_reason(root, task, text, fresh, data.get('target'), info)
                or (not data.get('target') and terminal_binding(fresh)[0] != target)
                or (data['until'] is not None and time.time() >= data['until'])):
            outcome = 'cancelled'
        elif info.get('state') in ('finished', 'not_found'):
            if alerted == target:
                outcome = 'unavailable (already alerted)'
            else:
                dest, _ = coords.coordinator_address(root, task)
                if dest == '-':
                    raise core.CWError('No current coordinator to alert.')
                await hc('send', dest, f'[cw monitor] {records.task_identity(root, task)} target {target} '
                         f'is {info["state"]}; inspect the task and its monitor.', '--json')
                alerted = target
                outcome = f'alerted {dest}: {info["state"]}'
        elif info.get('state') == 'live':
            alerted = None
            state = (info.get('status') or {}).get('state', 'unknown')
            if state in ('idle', 'done'):
                # Pin delivery to the inspected ID even when the header was a name.
                await hc('send', info['address'], f"[cw monitor] scheduled check: {records.task_identity(root, task)}; "
                         "read the job's log, do not poll in-session", '--json')
                outcome = 'sent'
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
        log = core.inside(root, log)
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open('a', encoding='utf-8') as stream:
            stream.write(f'{timestamp(now)} target={target} {outcome}\n')
        if not cancelled and outcome != 'cancelled' and alerted != data.get('alerted'):
            async with timer_lock(root):
                if current(root, path, data):
                    data['alerted'] = alerted
                    core.write(root, path, json.dumps(data, indent=2) + '\n')


async def run(root, hc, extra=None):
    while True:
        for path in sorted(directory(root).glob('*.json')):
            try:
                await tick(root, path, hc)
            except (core.CWError, OSError, ValueError, KeyError) as exc:
                print(f'Monitor {path.name}: {exc}', flush=True)
        if extra:
            await extra()
        await asyncio.sleep(1)
