"""Report delivery, receipts, and acknowledgement."""

from contextlib import contextmanager
import errno
import json
import os
import re
import stat
import sys
import time
import uuid

from . import coords, core, herdr, monitor, records
from .monitor import agent_state, busy_error, send_args


def guard_ack(root):
    coords.guard_coordinator_identity(root)
    caller = os.environ.get('HC_TERMINAL_ID')
    seat = os.environ.get('COWORK_SEAT')
    task = os.environ.get('COWORK_TASK')
    refusal = 'Only a coordinator seat may acknowledge reports.'
    if caller and caller not in ({row[0] for row in coords.coordinator_rows(root).values()} - {'-'}):
        raise core.CWError(refusal)
    if seat and seat not in core.COORDINATOR_SEATS:
        raise core.CWError(refusal)
    if task or (caller and seat):
        path = coords.own_task(root, sync=False)
        records.task_identity(root, path)
        values = records.load_task(root, path)[2]
        if (not records.is_coordinator_seat(values) or (seat and seat != values['seat'])
                or (caller and records.task_terminal(values) != caller)):
            raise core.CWError(refusal)


def report_lines(text):
    """Keep receipt numbers and repetitions, including legacy State deliveries."""
    return tuple(line for title in ('State', 'Receipts') for line in records.section(text, title).splitlines()
                 if line.startswith('- REPORT '))


def acknowledge(text):
    pending = records._unresolved_map(text, unread=True) | records.queued_reports(text)
    if not pending:
        return text, []
    text = records.receipt_append(text, f'REPORT (read): <={max(pending.values())}', 'read')
    receipts = []
    for destination, payload in sorted(pending):
        line = (f'REPORT (read): {payload}' if destination == 'coordinator'
                else f'REPORT to {destination} (read): {payload} [detail: ""]')
        receipts.append(line)
    return text, receipts


def ack(root, args):
    guard_ack(root)
    receipts = []

    def update(text):
        nonlocal receipts
        text, receipts = acknowledge(text)
        return text

    records.update_task(root, args.taskfile, update)
    print('\n'.join(receipts) if receipts else 'nothing pending')


def inbox_directory(root):
    path = root / 'cowork/.inbox'
    if path.is_symlink():
        raise core.CWError(f'Inbox directory must not be a symlink: {path}')
    return core.inside(root, path)


@contextmanager
def inbox_files(root):
    try:
        directory = os.open(inbox_directory(root), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except FileNotFoundError:
        yield None, ()
        return
    try:
        yield directory, sorted(os.listdir(directory))
    finally:
        os.close(directory)


def inbox_item(root, directory, name):
    """Read a regular queue entry without following a replaced directory or file."""
    if not name.endswith('.json') or not stat.S_ISREG(os.stat(name, dir_fd=directory, follow_symlinks=False).st_mode):
        raise ValueError('expected a regular JSON file')
    fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=directory)
    with os.fdopen(fd, 'r', encoding='utf-8') as stream:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('expected a regular file')
        item = json.load(stream)
    if (not isinstance(item, dict) or type(item['queued_receipt']) is not int or item['queued_receipt'] < 1
            or not all(isinstance(item[k], str) for k in ('sender_task', 'text', 'message'))
            or not all(isinstance(item[k], bool) for k in ('directed', 'include_fyi'))
            or records.task_identity(root, item['sender_task']) != item['sender_identity']):
        raise ValueError('invalid queue fields')
    if item['dest_kind'] == 'task':
        records.task_identity(root, item['dest_task'])
        if not isinstance(item['dest_label'], str) or not item['directed']:
            raise ValueError('invalid peer')
    elif item['dest_kind'] == 'coordinator' and 'dest_label' not in item:
        records.project_name(item['dest_project'])
    else:
        raise ValueError('invalid destination')
    item['_directory'], item['_file'] = os.fstat(directory), info
    return item


def unlink_inbox_item(path, item):
    """Under the caller's lock, remove only the directory entry scanned before transport."""
    try:
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            if (os.path.samestat(item['_directory'], os.fstat(directory))
                    and os.path.samestat(item['_file'], os.stat(path.name, dir_fd=directory, follow_symlinks=False))):
                os.unlink(path.name, dir_fd=directory)
        finally:
            os.close(directory)
    except OSError as exc:
        if exc.errno not in (errno.ENOENT, errno.ENOTDIR, errno.ELOOP):
            print(f'Inbox cleanup {path}: {exc}', flush=True)


def resolve_destination(root, item):
    if item['dest_kind'] == 'coordinator':
        rows = coords.coordinator_rows(root)
        return rows.get(item['dest_project'], rows['*'])[0]
    target = core.inside(root, item['dest_task'])
    records.task_identity(root, target)
    # Validate the published target, even if a newer record now has the same name.
    if records.resolve_task(root, item['sender_task'], item['dest_label'], [target]) != target:
        raise ValueError('peer destination mismatch')
    try:
        values = records.load_task(root, target)[2]
    except FileNotFoundError:
        return '-'
    return '-' if values['status'] == 'closed' else records.task_terminal(values)


def receipt(text, outcome, destination=None, detail='', marker=''):
    if destination is None:
        return f'REPORT ({outcome}): {text}{marker}'
    detail = json.dumps(' '.join(detail.split()), ensure_ascii=False)
    return f'REPORT to {destination} ({outcome}): {text}{marker} [detail: {detail}]'


def enqueue(root, sender, text, message, destination, peer, include_fyi, fyi_cc=False):
    def capable():
        held, owner = monitor.watch_lock_info(root / 'cowork/.watch.lock')
        return held and owner.get('idle_inbox') is True

    if not capable():
        return False
    # Close takes these locks in the same order. Never hold them over hc I/O.
    with monitor.task_lock(root, sender), core.directory_lock(root / 'cowork'):
        if not capable():
            return False
        path, original, values = records.load_task(root, sender)
        if values['status'] == 'closed':
            raise core.CWError('Cannot queue a report from a closed task.')
        item = dict(sender_task=str(path.relative_to(root)), sender_identity=records.task_identity(root, path),
                    text=text, message=message, enqueued_at=time.time(), include_fyi=include_fyi,
                    directed=destination is not None)
        if peer:
            label, target = peer
            item.update(dest_kind='task', dest_task=str(target.relative_to(root)), dest_label=label)
            if fyi_cc:
                item['fallback_project'] = records.resolved_project(root, path, values)
        else:
            item.update(dest_kind='coordinator', dest_project=records.resolved_project(root, path, values))
        publish(root, path, original, item, destination)
        return True


def publish(root, sender, original, item, destination, *, prior=None):
    """Publish a new queue receipt and item under the caller's directory lock."""
    entry = inbox_directory(root) / f'{time.time_ns()}-{uuid.uuid4().hex}.json'
    base = original if prior is None else prior
    item['queued_receipt'] = records.next_receipt(base)
    updated = records.receipt_append(base, receipt(item['text'], 'queued', destination), 'queued')
    core.write(root, sender, updated)
    try:
        core.write(root, entry, json.dumps(item, ensure_ascii=False) + '\n')
    except OSError:
        if not entry.exists():
            core.write(root, sender, original)
            raise


class PeerUnavailable(Exception):
    """Confirmed peer death before delivery. Ordinary transport errors stay quiet."""


def fallback_message(message, target, reason):
    return f'{message} [Target {target} skipped: {" ".join(reason.split())}; coordinator woken]'


def is_self_copy(values, terminal, coordinator):
    return coordinator != '-' and terminal == coordinator and values['seat'] in core.COORDINATOR_SEATS


def spawn_denied(error):
    cause = getattr(error, '__cause__', None)
    return ((isinstance(cause, OSError) and cause.errno == errno.EPERM)
            or str(error).startswith('Cannot run hc: [Errno 1]'))


def send_report(address, message, deadline=None, **options):
    """One-shot notices must not retry an ambiguous send."""
    if deadline is None:
        deadline = time.monotonic() + 240
    return retry_report(address, message, message, deadline, single=True, **options)


def retry_report(address, message, payload, deadline, prior_send=False, *,
                 urgent=False, queue=None, initial=None, single=False, fyi_cc=False):
    """Return (True, detail) on delivery, (None, detail) on queueing or (False, reason)."""
    if not os.environ.get('HC_TERMINAL_ID') or address == '-':
        return False, 'Herdr unavailable' if not os.environ.get('HC_TERMINAL_ID') else 'no coordinator address'

    def probe():
        return herdr.terminal(herdr.hc('get', address, '--json', deadline=min(busy_until or deadline, time.monotonic() + 60)))

    detail = 'Report deadline expired; delivery unconfirmed.'
    attempts = 1 if single else 3
    busy_until = None
    inspect = False
    pre_turn = None
    attempt = 1
    while attempt <= attempts and time.monotonic() < (busy_until or deadline):
        if not single and busy_until is None:
            print(f'waiting for target (draft or busy), attempt {attempt}/3', file=sys.stderr)
        sending = False
        try:
            if inspect:
                screen = herdr.hc('read', address, '--lines', '100', raw=True,
                                  deadline=min(deadline, time.monotonic() + 60))
                info = probe()
                if ' '.join(payload.split()) in ' '.join(core.strip_ansi(screen).split()):
                    return True, 'report visible on target screen'
            else:
                info = initial if initial is not None else probe()
                initial = None
            # Check the first post-timeout turn even when done requires another probe.
            for check in range(2):
                post_turn = info.get('turn')
                if inspect and isinstance(pre_turn, int) and isinstance(post_turn, int) and post_turn > pre_turn:
                    return False, f'{detail}; delivery unconfirmed; inspect hc read {address} --lines 100.'
                if check or urgent or info.get('state') != 'live' or agent_state(info) not in ('done', None):
                    break
                info = probe()
            if info.get('state') != 'live':
                if fyi_cc and info.get('state') in ('finished', 'not_found'):
                    raise PeerUnavailable(f'terminal {address} is not live')
                return False, f'terminal {address} is not live'
            state = agent_state(info)
            if urgent or state not in ('working', 'blocked'):
                pre_turn = info.get('turn')
                sending = True
                herdr.hc(*send_args(address, message, None if urgent else state),
                         deadline=min(deadline, time.monotonic() + (60 if single else 180)))
                return True, ''
        except core.CWError as exc:
            if fyi_cc and isinstance(exc, core.HCError) and exc.error.get('kind') in ('finished', 'not_found'):
                raise PeerUnavailable(f'terminal {address} is not live') from exc
            if spawn_denied(exc):
                if single:
                    return False, str(exc)
                if inspect:
                    return False, f'{detail}; {exc}; delivery unconfirmed; inspect hc read {address} --lines 100.'
                if prior_send:
                    return False, f'{exc}; relay only the coordinator copy unsandboxed.'
                raise core.CWError(f'{exc}; rerun cowork/cw report unsandboxed') from exc
            if not (sending and busy_error(exc)):
                if sending or not inspect:
                    detail = str(exc)
                    if sending and isinstance(exc, core.HCTimeout):
                        # The transport normally assumes argv[1] is the terminal ID.
                        detail = detail.replace('hc read --if --lines 0', f'hc read {address} --lines 100')
                inspect = inspect or sending
                attempt += 1
                continue
            if urgent:
                return False, str(exc)
        # Busy probe or an explicit rejection before any input was typed.
        if not inspect and queue and queue():
            return None, ''
        now = time.monotonic()
        if busy_until is None:
            busy_until = min(deadline, now + 180)
        if now >= busy_until:
            break
        time.sleep(min(2, busy_until - now))
        if time.monotonic() >= busy_until:
            break
    return False, (f'Target {address} remained busy; delivery unconfirmed.' if busy_until else detail)


def deliver(root, sender, address, text, message, *, destination=None, peer=None, include_fyi=False,
            deadline=None, urgent=False, prior_send=False, initial=None, fyi_cc=False):
    """Only the watcher may complete a queued receipt. Keep its base message free of FYI snapshots."""
    def queue():
        return enqueue(root, sender, text, message, destination, peer, include_fyi, fyi_cc)

    suffix, marker = '', ''
    if include_fyi:
        fyi = records.pending_fyi(records.load_task(root, sender)[1])
        if fyi:
            suffix, marker = records.fyi_carry(fyi)
    options = dict(queue=queue, initial=initial, urgent=urgent, fyi_cc=fyi_cc)
    if deadline is None:
        ok, detail = send_report(address, message + suffix, **options)
    else:
        ok, detail = retry_report(address, message + suffix, text, deadline, prior_send, **options)
    outcome = 'queued' if ok is None else 'delivered' if ok else 'undelivered'
    if deadline is not None and outcome != 'queued':
        line = receipt(text, outcome, destination, detail, marker if ok else '')
        records.update_task(root, sender, lambda current: records.receipt_append(current, line, outcome))
    if ok is False and destination is None:
        print(f'Relay to coordinator: {message}{suffix}')
    return outcome, detail


def record_fyi(root, sender, text):
    records.update_task(root, sender, lambda current: records.receipt_append(current, f'REPORT (fyi): {text}', 'fyi'))


def report(root, args):
    deadline = time.monotonic() + 600
    p, _, values = records.load_task(root, coords.own_task(root, allow_chat=True))
    if args.text.splitlines() != [args.text] or ';' not in args.text:
        raise core.CWError('Report must be one line: <conclusion>; <path>')
    if re.search(r' \[fyi<=\d+\]$', args.text):
        raise core.CWError('Report text must not end in a [fyi<=N] carry marker.')
    if args.fyi and (args.urgent or args.fyi_cc):
        raise core.CWError('--fyi cannot be combined with --urgent or --fyi-cc.')
    if args.fyi_cc and not args.to:
        raise core.CWError('--fyi-cc requires --to <task>.')
    if args.fyi:
        if args.to:
            raise core.CWError('--fyi reports go to the coordinator only; drop --to.')
        record_fyi(root, p, args.text)
        print('FYI recorded; the next plain report carries it.')
        return 0
    message = f'[{values["task"]}] {args.text}'
    address = coords.coordinator_address(root, p)
    if args.to:
        return report_to(root, p, args.to, args.text, message, address, deadline=deadline,
                         urgent=args.urgent, fyi_cc=args.fyi_cc)
    outcome, detail = deliver(root, p, address[0], args.text, message,
                              include_fyi=True, deadline=deadline, urgent=args.urgent)
    if outcome == 'undelivered':
        print(detail, file=sys.stderr)
        return 1
    print(f'Report {outcome}.')
    return 0


def target_terminal(root, sender, target, deadline=None):
    """Resolve once, preserving both the logical peer and its live probe."""
    path = records.resolve_task(root, sender, target)
    if not path:
        return None, None, 'task record not found'
    tid = records.task_terminal(records.load_task(root, path)[2])
    if tid == '-':
        return path, None, 'no terminal assigned'
    if not os.environ.get('HC_TERMINAL_ID'):
        return path, None, 'Herdr unavailable'
    try:
        info = herdr.terminal(herdr.hc('get', tid, '--json',
                              deadline=min(deadline, time.monotonic() + 60) if deadline is not None else None))
        if info.get('state') == 'live':
            return path, (tid, info), ''
        return path, None, f'terminal {tid} is not live'
    except core.CWError as exc:
        if deadline is not None and spawn_denied(exc):
            raise core.CWError(f'{exc}; rerun cowork/cw report unsandboxed') from exc
        return path, None, f'terminal {tid} unavailable: {exc}'


def report_to(root, sender, target, text, message, address, recorder=None, deadline=None,
              urgent=False, fyi_cc=False):
    path, live, reason = target_terminal(root, sender, target, deadline)
    outcomes = []
    failed = False

    def record(destination, outcome, detail='', *, append=False):
        nonlocal failed
        failed |= outcome == 'undelivered'
        if recorder:
            recorder(destination, outcome, detail)
            return
        line = receipt(text, outcome, destination, detail)
        if append:
            records.update_task(root, sender, lambda current: records.receipt_append(current, line, outcome))
        outcomes.append(line)

    if live:
        tid, info = live
        destination = f'{target} ({tid})'
        try:
            outcome, detail = deliver(root, sender, tid, text, message, destination=destination,
                                      peer=(target, path), deadline=deadline, urgent=urgent, initial=info,
                                      fyi_cc=fyi_cc)
        except PeerUnavailable as exc:
            live, reason = None, str(exc)
        else:
            record(destination, outcome, detail)
    # A handover may have completed during peer I/O. Lock notifications keep their caller's route.
    coordinator = address[0] if recorder is not None else coords.coordinator_address(root, sender)[0]
    skip_copy = recorder is None and is_self_copy(records.load_task(root, sender)[2],
                                                  os.environ.get('HC_TERMINAL_ID'), coordinator)
    if live and fyi_cc:
        if skip_copy:
            notice = 'FYI skipped (sender is current coordinator).'
        elif tid == coordinator:
            notice = 'FYI skipped (target is the coordinator).'
        else:
            record_fyi(root, sender, f'[to {target}] {text}')
            notice = 'FYI recorded for coordinator.'
        print(' | '.join([*outcomes, notice]))
        return int(failed)
    if not live and not fyi_cc:
        reason = ' '.join(reason.split()) + '; coordinator only.'
        message += f' [Target {target} skipped: {reason}]'
    copy = f'coordinator ({coordinator})'
    if skip_copy:
        outcome, detail = 'skipped', 'sender is current coordinator'
        failed |= not live
    elif live and tid == coordinator:
        if outcome == 'queued':
            outcome, detail = 'skipped', 'same terminal as target; queued once'
        else:
            detail = 'same terminal as target; sent once' + (f'; {detail}' if detail else '')
    else:
        wire = fallback_message(message, target, reason) if fyi_cc else message
        outcome, detail = deliver(root, sender, coordinator, text, wire, destination=copy,
                                  deadline=deadline, urgent=urgent, prior_send=bool(live))
        if fyi_cc:
            reason += {'delivered': '; coordinator woken', 'queued': '; coordinator delivery queued',
                       'undelivered': '; coordinator delivery failed'}[outcome]
    # Defer the skipped receipt until a local spawn denial can no longer abort the whole report.
    if not live:
        record(target, 'skipped', reason, append=True)
    record(copy, outcome, detail, append=skip_copy or bool(live and tid == coordinator))
    if outcome == 'undelivered':
        outcomes.append(f'Relay to coordinator: {message}')
    if outcomes:
        print(' | '.join(outcomes))
    return 1 if failed else 0
