"""Report delivery, receipts, and acknowledgement."""

import errno
import json
import os
import re
import sys
import time

from . import coords, core, herdr, records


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
    pending = records._unresolved_map(text, unread=True)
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


def send_report(address, message, deadline=None):
    if not os.environ.get('HC_TERMINAL_ID') or address == '-':
        return False, 'Herdr unavailable' if not os.environ.get('HC_TERMINAL_ID') else 'no coordinator address'
    try:
        herdr.hc('send', address, message, '--json', deadline=deadline)
        return True, ''
    except core.CWError as exc:
        return False, str(exc)


def spawn_denied(error):
    cause = getattr(error, '__cause__', None)
    return ((isinstance(cause, OSError) and cause.errno == errno.EPERM)
            or str(error).startswith('Cannot run hc: [Errno 1]'))


def retry_report(address, message, payload, deadline, prior_send=False):
    if not os.environ.get('HC_TERMINAL_ID') or address == '-':
        return send_report(address, message)
    detail = 'Report deadline expired; delivery unconfirmed.'
    for attempt in range(1, 4):
        if time.monotonic() >= deadline:
            return False, 'Report deadline expired; delivery unconfirmed.'
        print(f'waiting for target (draft or busy), attempt {attempt}/3', file=sys.stderr)
        if attempt > 1:
            try:
                screen = herdr.hc('read', address, '--lines', '0', raw=True,
                            deadline=min(deadline, time.monotonic() + 60))
            except core.CWError as exc:
                if spawn_denied(exc):
                    return False, f'{detail}; {exc}; inspect hc read {address} --lines 0 before retrying.'
                detail = str(exc)
                continue  # Do not resend without inspecting the target first.
            screen = core.strip_ansi(screen)
            if ' '.join(payload.split()) in ' '.join(screen.split()):
                return True, 'report visible on target screen'
        delivered, detail = send_report(address, message, deadline=min(deadline, time.monotonic() + 180))
        if delivered:
            return True, detail
        if spawn_denied(detail):
            if attempt > 1:
                return False, f'{detail}; delivery unconfirmed; inspect hc read {address} --lines 0 before retrying.'
            if prior_send:
                return False, f'{detail}; relay only the coordinator copy unsandboxed.'
            raise core.CWError(f'{detail}; rerun cowork/cw report unsandboxed')
    return False, detail


def report(root, args):
    deadline = time.monotonic() + 600
    p, text, values = records.load_task(root, coords.own_task(root, allow_chat=True))
    if '\n' in args.text or '\r' in args.text or ';' not in args.text:
        raise core.CWError('Report must be one line: <conclusion>; <path>')
    if re.search(r' \[fyi<=\d+\]$', args.text):
        raise core.CWError('Report text must not end in a [fyi<=N] carry marker.')
    if getattr(args, 'fyi', False):
        if args.to:
            raise core.CWError('--fyi reports go to the coordinator only; drop --to.')
        records.update_task(root, p, lambda current: records.receipt_append(current, f'REPORT (fyi): {args.text}', 'fyi'))
        print('FYI recorded; the next plain report carries it.')
        return 0
    message = f'[{values["task"]}] {args.text}'
    address = coords.coordinator_address(root, p)
    if args.to:
        return report_to(root, p, args.to, args.text, message, address, deadline=deadline)
    fyi = records.pending_fyi(text)
    marker = ''
    if fyi:
        suffix, marker = records.fyi_carry(fyi)
        message += suffix
    delivered, detail = retry_report(address[0] if address else '-', message, args.text, deadline)
    if delivered:
        records.update_task(root, p, lambda current: records.receipt_append(current, f'REPORT (delivered): {args.text}{marker}', 'delivered'))
        print('Report delivered.')
        return 0
    print(detail, file=sys.stderr)
    records.update_task(root, p, lambda current: records.receipt_append(current, f'REPORT (undelivered): {args.text}', 'undelivered'))
    print(f'Relay to coordinator: {message}')
    return 1


def target_terminal(root, sender, target, deadline=None):
    """Return (terminal, live, reason-if-not-live) for a task named from the sender."""
    path = records.resolve_task(root, sender, target)
    tid, reason = '-', 'task record not found'
    if path:
        tid = records.task_terminal(records.load_task(root, path)[2])
        reason = 'no terminal assigned'
    if tid == '-':
        return tid, False, reason
    if not os.environ.get('HC_TERMINAL_ID'):
        return tid, False, 'Herdr unavailable'
    try:
        info = herdr.terminal(herdr.hc('get', tid, '--json',
                           deadline=min(deadline, time.monotonic() + 60) if deadline is not None else None))
        return tid, info.get('state') == 'live', f'terminal {tid} is not live'
    except core.CWError as exc:
        if deadline is not None and spawn_denied(exc):
            raise core.CWError(f'{exc}; rerun cowork/cw report unsandboxed') from exc
        return tid, False, f'terminal {tid} unavailable: {exc}'


def report_to(root, sender, target, text, message, address, recorder=None, deadline=None):
    def send(destination):
        return (send_report(destination, message) if deadline is None
                else retry_report(destination, message, text, deadline, prior_send=bool(results)))
    tid, target_live, reason = target_terminal(root, sender, target, deadline)
    coordinator = address[0] if address else '-'
    results = []
    outcomes = []

    def record(destination, outcome, detail=''):
        if recorder is not None:
            recorder(destination, outcome, detail)
            return
        # Tool errors can span multiple lines; each delivery occupies one State line.
        detail = ' '.join(detail.split())
        line = f'REPORT to {destination} ({outcome}): {text} [detail: {json.dumps(detail, ensure_ascii=False)}]'
        records.update_task(root, sender, lambda current: records.receipt_append(current, line, outcome))
        outcomes.append(line)

    if target_live:
        target_ok, detail = send(tid)
        record(f'{target} ({tid})', 'delivered' if target_ok else 'undelivered', detail)
        results.append(target_ok)
    else:
        message += f' [Target {target} skipped: {" ".join(reason.split())}; coordinator only.]'
    skip_copy = (recorder is None and os.environ.get('HC_TERMINAL_ID') == coordinator
                 and records.load_task(root, sender)[2]['seat'] in core.COORDINATOR_SEATS)
    if not skip_copy:
        if target_live and tid == coordinator:
            coordinator_ok = target_ok
            detail = 'same terminal as target; sent once' + (f'; {detail}' if detail else '')
        else:
            coordinator_ok, detail = send(coordinator)
    # A missing peer can make the coordinator the first send. Defer the skipped
    # receipt until we know a local spawn denial did not abort the whole report.
    if not target_live:
        record(target, 'skipped', reason + '; coordinator only')
    if skip_copy:
        record(f'coordinator ({coordinator})', 'skipped', 'sender is current coordinator')
        if not target_live:
            results.append(False)
        print(' | '.join(outcomes))
        return 0 if all(results) else 1
    record(f'coordinator ({coordinator})', 'delivered' if coordinator_ok else 'undelivered', detail)
    results.append(coordinator_ok)
    if not coordinator_ok:
        outcomes.append(f'Relay to coordinator: {message}')
    if outcomes:
        print(' | '.join(outcomes))
    return 0 if all(results) else 1
