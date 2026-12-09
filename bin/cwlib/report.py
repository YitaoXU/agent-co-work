"""Report delivery, receipts, and acknowledgement."""

import json
import os
import re
import sys
import time

from . import coords, core, herdr, records


def ack(root, args):
    coords.guard_coordinator_identity(root)
    if os.environ.get('COWORK_TASK'):
        values = records.load_task(root, coords.own_task(root))[2]
        if values.get('seat') not in core.COORDINATOR_SEATS:
            raise core.CWError('Only a coordinator seat may acknowledge reports.')
    receipts = []

    def acknowledge(text):
        for destination, payload in sorted(records.unresolved_reports(text, unread=True)):
            line = (f'REPORT (read): {payload}' if destination == 'coordinator'
                    else f'REPORT to {destination} (read): {payload} [detail: ""]')
            text = records.receipt_append(text, line, 'read')
            receipts.append(line)
        return text

    records.update_task(root, args.taskfile, acknowledge)
    print('\n'.join(receipts) if receipts else 'nothing pending')


def send_report(address, message, deadline=None):
    if not os.environ.get('HC_TERMINAL_ID') or address == '-':
        return False, 'Herdr unavailable' if not os.environ.get('HC_TERMINAL_ID') else 'no coordinator address'
    try:
        herdr.hc('send', address, message, '--json', deadline=deadline)
        return True, ''
    except core.CWError as exc:
        return False, str(exc)


def retry_report(address, message, payload, deadline):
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
                detail = str(exc)
                continue  # Do not resend without inspecting the target first.
            screen = core.strip_ansi(screen)
            if ' '.join(payload.split()) in ' '.join(screen.split()):
                return True, 'report visible on target screen'
        delivered, detail = send_report(address, message, deadline=min(deadline, time.monotonic() + 180))
        if delivered:
            return True, detail
    return False, detail


def report(root, args):
    deadline = time.monotonic() + 600
    p, text, values = records.load_task(root, coords.own_task(root))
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
        shown = [payload.rsplit(';', 1)[0].strip() for _, payload in fyi[:3]]
        rest = ' ...; rest in Receipts' if len(fyi) > 3 else ''
        message += f' (+{len(fyi)} FYI: {" | ".join(shown)}{rest})'
        marker = f' [fyi<={fyi[-1][0]}]'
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
        return tid, False, f'terminal {tid} unavailable: {exc}'


def report_to(root, sender, target, text, message, address, recorder=None, deadline=None):
    def send(destination):
        return (send_report(destination, message) if deadline is None
                else retry_report(destination, message, text, deadline))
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
        record(target, 'skipped', reason + '; coordinator only')
        message += f' [Target {target} skipped: {" ".join(reason.split())}; coordinator only.]'
    if (recorder is None and os.environ.get('HC_TERMINAL_ID') == coordinator
            and records.load_task(root, sender)[2]['seat'] in core.COORDINATOR_SEATS):
        record(f'coordinator ({coordinator})', 'skipped', 'sender is current coordinator')
        if not target_live:
            results.append(False)
        print(' | '.join(outcomes))
        return 0 if all(results) else 1
    if target_live and tid == coordinator:
        coordinator_ok = target_ok
        detail = 'same terminal as target; sent once' + (f'; {detail}' if detail else '')
    else:
        coordinator_ok, detail = send(coordinator)
    record(f'coordinator ({coordinator})', 'delivered' if coordinator_ok else 'undelivered', detail)
    results.append(coordinator_ok)
    if not coordinator_ok:
        outcomes.append(f'Relay to coordinator: {message}')
    if outcomes:
        print(' | '.join(outcomes))
    return 0 if all(results) else 1
