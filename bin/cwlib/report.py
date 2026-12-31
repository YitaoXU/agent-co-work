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
        yield directory, sorted(n for n in os.listdir(directory) if not n.startswith('compact.'))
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
    return open_terminal(root, target) or '-'


def open_terminal(root, target):
    """Resolve the pinned record, never another task with the same name."""
    try:
        values = records.load_task(root, target)[2]
    except FileNotFoundError:
        return '-'
    return None if values['status'] == 'closed' else records.task_terminal(values)


def receipt(text, outcome, destination=None, detail='', marker=''):
    if destination is None:
        return f'REPORT ({outcome}): {text}{marker}'
    detail = json.dumps(' '.join(detail.split()), ensure_ascii=False)
    return f'REPORT to {destination} ({outcome}): {text}{marker} [detail: {detail}]'


def delivery(before, after, screen, wire):
    """True confirms delivery, None permits another attempt, False is ambiguous."""
    if not after or after.get('state') != 'live':
        return False
    turn, state = after.get('turn'), agent_state(after)
    known = type(turn) is int and type(before) is int
    lines = re.sub(r'[^\S\n]', '', core.strip_ansi(screen))
    echo = r'\n*'.join(map(re.escape, ''.join(wire.split())))
    if re.search(rf'(?m)^[❯›>]?(?:<hcfrom=[^>]+>)?{echo}(?:</hc>)?$', lines):
        return state == 'working' or (known and turn != before)
    return None if known and turn == before and state in ('idle', 'done') else False


def idle_inbox(root, draft=False):
    held, owner = monitor.watch_lock_info(root / 'cowork/.watch.lock')
    return held and owner.get('idle_inbox') is True and (not draft or owner.get('compact') is True)


def enqueue(root, sender, text, message, destination, peer, include_fyi, silent_copy=False, draft=False):
    if not idle_inbox(root, draft):
        return False
    # Close takes these locks in the same order. Never hold them over hc I/O.
    with monitor.task_lock(root, sender), core.directory_lock(root / 'cowork'):
        if not idle_inbox(root, draft):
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
            if silent_copy:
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
    """Confirmed peer death before delivery. The coordinator gets the report instead."""


def fallback_message(message, target, reason):
    return f'{message} [Target {target} skipped: {" ".join(reason.split())}; coordinator woken]'


def is_self_copy(values, terminal, coordinator):
    return coordinator != '-' and terminal == coordinator and values['seat'] in core.COORDINATOR_SEATS


def spawn_denied(error):
    cause = getattr(error, '__cause__', None)
    return ((isinstance(cause, OSError) and cause.errno == errno.EPERM)
            or str(error).startswith('Cannot run hc: [Errno 1]'))


def retry_report(address, message, deadline=None, prior_send=False, *,
                 urgent=False, queue=None, initial=None, current_peer=None, receipts=None, watched=False):
    """Return (True, detail) on delivery, (None, detail) on queueing or (False, reason)."""
    single = deadline is None  # One-shot notices must not retry an ambiguous send.
    if single:
        deadline = time.monotonic() + 240
    if not os.environ.get('HC_TERMINAL_ID') or address == '-':
        return False, 'Herdr unavailable' if not os.environ.get('HC_TERMINAL_ID') else 'no coordinator address'

    def probe():
        return herdr.terminal(herdr.hc('get', address, '--json', deadline=min(busy_until or deadline, time.monotonic() + 60)))

    def unavailable(reason):
        if inspect:
            return False, f'{detail}; delivery unconfirmed; inspect hc read {address} --lines 100.'
        raise PeerUnavailable(reason)

    detail = 'Report deadline expired; delivery unconfirmed.'
    attempts = 1 if single else 3
    busy_until = None
    inspect = timed_out = False
    pre_turn = None
    attempt = 1
    while attempt <= attempts and time.monotonic() < (busy_until or deadline):
        if not single and busy_until is None:
            print(f'waiting for target (draft or busy), attempt {attempt}/3', file=sys.stderr)
        sending = False
        try:
            if inspect:
                for check in range(2):
                    if check:
                        time.sleep(3)
                    screen = herdr.hc('read', address, '--lines', '100', raw=True, deadline=min(deadline, time.monotonic() + 60))
                    info = probe()
                    confirmed = state != 'working' and delivery(pre_turn, info, screen, message)
                    if confirmed is not None or not timed_out or urgent:
                        break
                if confirmed:
                    return True, 'report visible on target screen'
                if timed_out:
                    if confirmed is False or urgent or (not watched and attempt == attempts):
                        return unavailable(detail)
                    attempt += 1
            else:
                info = initial if initial is not None else probe()
                initial = None
            if not timed_out and not urgent and info.get('state') == 'live' and agent_state(info) in ('done', None):
                info = probe()
            if (current_peer or inspect) and info.get('state') in ('finished', 'not_found'):
                return unavailable(f'terminal {address} is not live')
            if inspect and isinstance(pre_turn, int) and isinstance(info.get('turn'), int) and info['turn'] > pre_turn:
                return unavailable(detail)
            if info.get('state') != 'live':
                return False, f'terminal {address} is not live'
            if current_peer and current_peer() != address:
                return unavailable(f'peer closed or moved from {address}')
            if timed_out and watched:
                return queue(draft=True) or unavailable(detail)
            state = agent_state(info)
            if urgent or state not in ('working', 'blocked'):
                pre_turn = info.get('turn')
                sending = True
                herdr.hc(*send_args(address, message, None if urgent else state),
                         deadline=min(deadline, time.monotonic() + (45 if watched else core.SEND_TIMEOUT)))
                return True, ''
        except core.CWError as exc:
            if (current_peer or inspect) and isinstance(exc, core.HCError) and exc.error.get('kind') in ('finished', 'not_found'):
                return unavailable(f'terminal {address} is not live')
            if spawn_denied(exc):
                if single:
                    return False, str(exc)
                if inspect:
                    return False, f'{detail}; {exc}; delivery unconfirmed; inspect hc read {address} --lines 100.'
                if prior_send:
                    return False, f'{exc}; relay only the coordinator copy unsandboxed.'
                raise core.CWError(f'{exc}; rerun cowork/cw report unsandboxed') from exc
            if timed_out and not sending:
                return unavailable(detail)
            if not (sending and busy_error(exc)):
                if sending and receipts and not isinstance(exc.__cause__, OSError):
                    receipts.uncertain.add(address)
                if sending or not inspect:
                    detail = str(exc)
                    timed_out = sending and isinstance(exc, core.HCTimeout)
                    if timed_out:
                        # The transport normally assumes argv[1] is the terminal ID.
                        detail = detail.replace('hc read --if --lines 0', f'hc read {address} --lines 100')
                inspect = inspect or sending
                if sending and timed_out:
                    # Inspect once even for single-send lock notices.
                    if watched:
                        deadline = min(deadline, time.monotonic() + 10)
                    busy_until = None
                    continue
                attempt += 1
                continue
            if urgent:
                return False, str(exc)
        # Busy probe or an explicit rejection before any input was typed.
        if not inspect and queue and (result := queue()) is not None:
            return result
        now = time.monotonic()
        if busy_until is None:
            busy_until = min(deadline, now + 180)
        if now >= busy_until:
            break
        time.sleep(min(2, busy_until - now))
        if time.monotonic() >= busy_until:
            break
    return False, (f'Target {address} remained busy; delivery unconfirmed.' if busy_until else detail)


class ReportReceipts:
    """Keep write failures separate from transport outcomes until all routes have run."""

    def __init__(self, root, sender):
        self.root, self.sender = root, sender
        self.denied = None
        self.confirmed = []
        self.uncertain = set()

    def store(self, line, outcome):
        try:
            records.update_task(self.root, self.sender, lambda current: records.receipt_append(current, line, outcome))
        except PermissionError as exc:
            self.denied = exc

    def check(self):
        if self.denied is None:
            return
        status = []
        if self.confirmed:
            status.append('Report to ' + ' and '.join(self.confirmed) + '. Do not resend')
        for address in sorted(self.uncertain):
            status.append(f'Report to {address} delivery unconfirmed, inspect hc read {address} --lines 100')
        summary = '. '.join(status) or 'Report not sent'
        raise core.CWError(f'{summary}. Receipt write denied: {self.denied}') from self.denied


def deliver(root, sender, address, text, message, *, destination=None, peer=None, include_fyi=False,
            deadline=None, urgent=False, prior_send=False, initial=None, silent_copy=False, receipts=None,
            queue_first=False):
    """Only the watcher may complete a queued receipt. Keep its base message free of FYI snapshots."""
    def queue(draft=False):
        """Return a transport result if a watcher took responsibility or publication failed."""
        try:
            if enqueue(root, sender, text, message, destination, peer, include_fyi, silent_copy, draft):
                return None, ''
        except PermissionError as exc:
            if not receipts:
                raise
            return False, exc

    suffix, marker = '', ''
    if include_fyi:
        fyi = records.pending_fyi(records.load_task(root, sender)[1])
        if fyi:
            suffix, marker = records.fyi_carry(fyi)
    options = dict(queue=queue, initial=initial, urgent=urgent, receipts=receipts, watched=idle_inbox(root, draft=True))
    if peer:
        options['current_peer'] = lambda: open_terminal(root, peer[1])
    if not urgent and queue_first and (result := queue()) is not None:
        ok, detail = result
    else:
        ok, detail = retry_report(address, message + suffix, deadline, prior_send=prior_send, **options)
    if isinstance(detail, PermissionError):
        # A failed publication must not supersede a pending receipt for this key.
        receipts.denied = detail
        key = (peer[0] if peer else 'coordinator', text)
        prior = f'{destination or address} queued'
        if prior not in receipts.confirmed and key in records.queued_reports(records.load_task(root, sender)[1]):
            receipts.confirmed.append(f'{key[0]} still queued from an earlier report')
        return 'unpublished', 'Queue write denied'
    outcome = 'queued' if ok is None else 'delivered' if ok else 'undelivered'
    if receipts:
        if ok is not False:
            receipts.uncertain.discard(address)
            receipts.confirmed.append(f'{destination or address} {outcome}')
        if ok is not None:
            receipts.store(receipt(text, outcome, destination, detail, marker if ok else ''), outcome)
    if ok is False and destination is None and not (receipts and receipts.denied):
        print(f'Relay to coordinator: {message}{suffix}')
    return outcome, detail


def report(root, args):
    deadline = time.monotonic() + 600
    try:
        p, _, values = records.load_task(root, coords.own_task(root, allow_chat=True))
    except PermissionError as exc:
        raise core.CWError(f'Report not sent. Task access denied before delivery: {exc}') from exc
    if args.text.splitlines() != [args.text] or ';' not in args.text:
        raise core.CWError('Report must be one line: <conclusion>; <path>')
    if re.search(r' \[fyi<=\d+\]$', args.text):
        raise core.CWError('Report text must not end in a [fyi<=N] carry marker.')
    if args.fyi:
        if args.urgent:
            raise core.CWError('--fyi cannot be combined with --urgent.')
        if args.to:
            raise core.CWError('--fyi reports go to the coordinator only; drop --to.')
        receipts = ReportReceipts(root, p)
        receipts.store(f'REPORT (fyi): {args.text}', 'fyi')
        receipts.check()
        print('FYI recorded; the next plain report carries it.')
        return 0
    message = f'[{values["task"]}] {args.text}'
    address = coords.coordinator_address(root, p)
    if args.to:
        return report_to(root, p, args.to, args.text, message, address, deadline=deadline,
                         urgent=args.urgent)
    receipts = ReportReceipts(root, p)
    outcome, detail = deliver(root, p, address[0], args.text, message,
                              include_fyi=True, deadline=deadline, urgent=args.urgent, receipts=receipts)
    receipts.check()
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
    tid = open_terminal(root, path)
    if tid is None:
        return path, None, 'peer closed'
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
              urgent=False, silent_copy=True):
    receipts = ReportReceipts(root, sender) if recorder is None else None
    silent_copy = silent_copy and not urgent
    path, live, reason = target_terminal(root, sender, target, deadline)
    outcomes = []
    failed = False

    def record(destination, outcome, detail='', *, save=False):
        nonlocal failed
        if outcome == 'unpublished':
            failed = True
            return
        failed |= outcome == 'undelivered'
        if recorder:
            recorder(destination, outcome, detail)
            return
        line = receipt(text, outcome, destination, detail)
        if save:
            receipts.store(line, outcome)
        outcomes.append(line)

    if live:
        tid, info = live
        destination = f'{target} ({tid})'
        try:
            outcome, detail = deliver(root, sender, tid, text, message, destination=destination,
                                      peer=(target, path), deadline=deadline, urgent=urgent, initial=info,
                                      silent_copy=silent_copy, receipts=receipts)
        except PeerUnavailable as exc:
            live, reason = None, str(exc)
            # Losing a live peer still fails its leg of a two-destination report.
            failed = not silent_copy
        else:
            record(destination, outcome, detail)
    # A handover may have completed during peer I/O. Lock notifications keep their caller's route.
    coordinator = address[0] if recorder is not None else coords.coordinator_address(root, sender)[0]
    skip_copy = recorder is None and is_self_copy(records.load_task(root, sender)[2],
                                                  os.environ.get('HC_TERMINAL_ID'), coordinator)
    # A task alias on the coordinator terminal also resolves its coordinator receipt.
    if live and silent_copy and not failed and (tid != coordinator or target == 'coordinator'):
        if skip_copy:
            notice = 'FYI skipped (sender is current coordinator).'
        elif tid == coordinator:
            notice = 'FYI skipped (target is the coordinator).'
        else:
            receipts.store(f'REPORT (fyi): [to {target}] {text}', 'fyi')
            notice = 'FYI recorded for coordinator.'
        receipts.check()
        print(' | '.join([*outcomes, notice]))
        return 0
    copy = f'coordinator ({coordinator})'
    shared = live and tid == coordinator and (outcome != 'queued' or silent_copy)
    if skip_copy:
        outcome, detail = 'skipped', 'sender is current coordinator'
        failed |= not live
    elif shared:
        if outcome == 'queued':
            outcome, detail = 'skipped', 'same terminal as target; queued once'
        elif outcome == 'delivered':
            detail = 'same terminal as target; sent once' + (f'; {detail}' if detail else '')
    else:
        wire = message
        if not live:
            wire = fallback_message(message, target, reason)
        elif failed:
            wire += f' [Target {target} delivery unconfirmed: {" ".join(detail.split())}]'
        # Keep both logical routes when a waking copy shares a busy terminal.
        # The watcher coalesces them only if still colocated at dispatch.
        outcome, detail = deliver(root, sender, coordinator, text, wire, destination=copy,
                                  deadline=deadline, urgent=urgent, prior_send=bool(live), receipts=receipts,
                                  queue_first=live and tid == coordinator)
        if not live:
            reason += {'delivered': '; coordinator woken', 'queued': '; coordinator delivery queued',
                       'unpublished': '; coordinator queue write denied',
                       'undelivered': '; coordinator delivery failed'}[outcome]
    # Defer the skipped receipt until a local spawn denial can no longer abort the whole report.
    if not live:
        record(target, 'skipped', reason, save=True)
    record(copy, outcome, detail, save=skip_copy or shared)
    if receipts:
        receipts.check()
    if outcome == 'undelivered':
        outcomes.append(f'Relay to coordinator: {message}')
    if outcomes:
        print(' | '.join(outcomes))
    return 1 if failed else 0
