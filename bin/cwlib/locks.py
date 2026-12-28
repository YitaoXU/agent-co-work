"""Exclusive resource queues and lock ownership."""

import datetime as dt
import fcntl
import sys

from . import coords, core, records, report


def read_lock(path):
    if not path.exists():
        return ['-', '-', '-', '-']
    lines = core.read(path).splitlines()
    fields = lines[0].split('\t') if len(lines) == 1 else []
    if len(fields) != 4 or any(not item for item in fields):
        raise core.CWError(f'Malformed lock: {path}')
    for name in (fields[0], fields[3]):
        if name != '-':
            records.task_reference(name)
    return fields


def resource_lock(root, args):
    if args.action == 'release' and args.force:
        coords.guard_default_coordinator(root)
    if args.action in ('next', 'take') or (args.action == 'release' and args.force):
        coords.guard_coordinator_identity(root)
    records.task_name(args.resource, 'Resource')
    sender, _, values = records.load_task(root, coords.own_task(root))
    caller = records.task_identity(root, sender)
    coordinator = records.is_coordinator_seat(values)
    for value in (getattr(args, 'value', None), getattr(args, 'note', None), getattr(args, 'evidence', None)):
        if value is not None and (not value.strip() or any(c in value for c in '\t\n\r')):
            raise core.CWError('Lock values must be nonempty single-line text without tabs.')
    if args.action == 'next':
        if not coordinator:
            raise core.CWError('Only a coordinator seat may set the queue head.')
        next_task = '-'
        if args.value != '-':
            target = records.resolve_task(root, sender, args.value)
            if not target:
                raise core.CWError(f'Next task does not exist: {args.value}')
            records.load_task(root, target)
            next_task = records.task_identity(root, target)
    directory = core.inside(root, 'cowork/locks')
    directory.mkdir(parents=True, exist_ok=True)
    path = core.inside(root, directory / args.resource)
    # The guard is never replaced: every process flocks the same inode, while
    # individual lock records are atomically replaced inside the critical section.
    mutated = False
    def mark_committed():
        nonlocal mutated
        mutated = True
    try:
        with core.inside(root, directory / '.flock').open('a') as guard:
            fcntl.flock(guard, fcntl.LOCK_EX)
            holder, since, expected, successor = read_lock(path)
            now = dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
            if args.action == 'next':
                successor = next_task
            elif args.action == 'take':
                if holder not in ('-', caller) or successor not in ('-', caller):
                    raise core.CWError(f'Lock {args.resource} unavailable: holder={holder}, next={successor}.')
                if holder == '-':
                    since, expected = now, '-'
                holder, successor = caller, '-'
            elif args.action == 'expect':
                if holder != caller:
                    raise core.CWError('Only the holder may set expected release.')
                expected = args.value
            elif args.action == 'release':
                requested_holder = getattr(args, 'holder', None)
                if bool(args.force) != (requested_holder is not None):
                    raise core.CWError('--force and --holder must be supplied together.')
                if args.force:
                    records.task_reference(requested_holder)
                    if holder != requested_holder:
                        raise core.CWError(f'Expected holder {requested_holder}; actual holder {holder}.')
                if args.force and not coordinator:
                    raise core.CWError('Only a coordinator seat may force release.')
                if holder != caller and not (args.force and coordinator):
                    raise core.CWError('Only the holder may release (or coordinator with --force).')
                holder, since, expected = '-', now, '-'
            core.write(root, path, '\t'.join((holder, since, expected, successor)) + '\n', on_commit=mark_committed)
        print(f'lock {args.resource}: holder={holder} expected={expected} next={successor}')
        if args.action not in ('release', 'expect'):
            return 0
        evidence = getattr(args, 'evidence', None) or str(sender.relative_to(root))
        note = f' Note: {args.note}' if getattr(args, 'note', None) else ''
        conclusion = (f'LOCK {args.resource} released' + (' (forced)' if getattr(args, 'force', False) else '')
                      if args.action == 'release' else f'LOCK {args.resource} expected release {expected}; estimate != release')
        text = f'{conclusion}{note}; {evidence}'
        message = f'[{caller}] {text}'
        address = coords.coordinator_address(root, sender)
        outcomes = []
        def record(destination, outcome, detail=''):
            outcomes.append(f'{destination}: {outcome}' + (f' ({" ".join(detail.split())})' if detail else ''))
        if args.action == 'release' and successor != '-':
            result = report.report_to(root, sender, successor, text, message, address, recorder=record, silent_copy=False)
        else:
            # An estimate wakes only its consumer: the live successor, else the coordinator.
            peer, live = None, None
            if successor != '-':
                path, live, reason = report.target_terminal(root, sender, successor)
                if live:
                    peer = successor, path
                else:
                    message += f' [Next {successor} not notified: {" ".join(reason.split())}; coordinator only.]'
            tid, info = live or (address[0], None)
            destination = f'{successor} ({tid})' if live else 'coordinator'
            try:
                outcome, detail = report.deliver(root, sender, tid, text, message, initial=info,
                                                 destination=destination if live else None, peer=peer)
            except report.PeerUnavailable as exc:
                destination, live = 'coordinator', None
                outcome, detail = report.deliver(root, sender, address[0], text,
                                                 report.fallback_message(message, successor, str(exc)))
            record(destination, outcome, detail)
            result = int(outcome == 'undelivered')
            if result and live:
                print(f'Relay to {destination}: {message}')
        if args.action == 'release':
            line = text + ' [' + '; '.join(outcomes) + ']'
            records.update_task(root, sender, lambda current: records.state_append(current, line))
        for outcome in outcomes:
            print(outcome)
        if result:
            raise core.CWError('Lock notification was not delivered.')
        return 0
    except Exception as exc:
        if not mutated:
            raise
        try:
            print(f'Lock mutated; post-mutation delivery/receipt failed: {exc}. Inspect cw status before retrying.', file=sys.stderr)
        except Exception:
            pass  # Diagnostics must not replace the committed-mutation status.
        return 3
