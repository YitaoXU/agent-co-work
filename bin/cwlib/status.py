"""Task status board and terminal checks."""

import datetime as dt
from functools import cache
import json
import os
import re
import shlex
import stat

from . import coords, core, git, herdr, index, locks, monitor, records, report, seats, watch


def print_wrap_up(text, limit=None):
    placeholder = '- Branches and worktrees: -'
    placeholders = (placeholder, placeholder + '  (removed at merge, or each retained one with its reason)')
    lines = [line for line in records.section(text, 'Wrap-up').splitlines()
             if line.strip() and line not in placeholders]
    if lines:
        print('Wrap-up:', *lines[:limit], sep='\n')
        if limit is not None and len(lines) > limit:
            print('... (truncated)')


def check(root, args):
    p, text, values = records.load_task(root, args.taskfile)
    tid = records.task_terminal(values)
    if args.compact:
        return compact_check(root, p, text, values, tid)
    try:
        if tid == '-':
            print('No terminal assigned.')
        elif not os.environ.get('HC_TERMINAL_ID'):
            print(shlex.join(['hc', 'get', tid, '--json']))
        else:
            print(json.dumps(herdr.hc('get', tid, '--json')))
    finally:
        print('\n'.join([line for line in records.section(text, 'State').splitlines() if line.strip()][-3:]))
        print_wrap_up(text, limit=10)


def compact_check(root, path, text, values, tid):
    flags = []
    if values['status'] == 'blocked' or records.state_blocked(text):
        flags.append('BLOCKED')
    observed = 'offline' if tid != '-' else 'offline (unassigned)'
    if tid != '-' and os.environ.get('HC_TERMINAL_ID'):
        try:
            info = herdr.terminal(herdr.hc('get', tid, '--json'))
            state = info.get('state', 'unknown')
            agent = (info.get('status') or {}).get('state') or 'unknown'
            observed = f'{state}/{agent}'
            if agent in ('blocked', 'error'):
                flags.append(agent)
            if state == 'finished':
                flags.append('exited')
        except core.CWError as exc:
            kind = exc.error.get('kind') if isinstance(exc, core.HCError) else None
            observed = f'{kind or "unavailable"}: {exc}'
            flags.append('unavailable')
    identity = records.task_identity(root, path)
    lines = [f'{identity} | recorded={values["status"]}' + (' ! ' + ', '.join(flags) if flags else ''),
             f'observed={tid} {observed}']
    failed = records._unresolved_map(text)
    unread = records._unresolved_map(text, unread=True)
    for label, pending in (('queued', records.queued_reports(text)), ('undelivered', failed),
                           ('unread', {key: n for key, n in unread.items() if key not in failed})):
        if pending:
            items = sorted((n, dest) for (dest, _), n in pending.items())
            lines.append(label + ': ' + ', '.join(f'#{n} to {dest}' for n, dest in items))
    work = records.recent_work_state(text, 1, max_chars=None)
    result = wrap_up_result(text)
    lines.extend(['State: ' + (work[0] if work else '-'), 'Wrap-up: ' + result])
    print(bounded_summary(lines, path.relative_to(root)))


def wrap_up_result(text):
    """Prefer labelled outcomes in record order, retaining legacy free-form results."""
    fallback = None
    for raw in records.section(text, 'Wrap-up').splitlines():
        line = raw.strip()
        content = re.sub(r'^(?:[-*+] |\d+[.)] )\s*', '', line).replace('**', '')
        if not content or re.match(r'(?:branches and worktrees|lesson)\s*:', content, re.I):
            continue
        if re.match(r'(?:result|evidence|where|path)\s*:\s*\S', content, re.I):
            return line
        fallback = fallback or line
    return fallback or '-'


def bounded_summary(lines, source):
    """Keep short fields intact and split remaining bytes among long fields."""
    encoded = [line.encode() for line in lines]
    if sum(map(len, encoded)) + len(lines) <= 1024:
        return '\n'.join(lines)
    marker = f'... (truncated; see {source})'
    budget = 1024 - len(marker.encode()) - 1 - len(lines)
    for remaining, i in zip(range(len(lines), 0, -1), sorted(range(len(lines)), key=lambda i: len(encoded[i]))):
        limit = budget // remaining
        if len(encoded[i]) > limit:
            lines[i] = encoded[i][:limit - 3].decode(errors='ignore') + '...'
        budget -= len(lines[i].encode())
    return '\n'.join([*lines, marker])


def inbox_item(root, directory, name):
    """Read a regular queue entry without following a replaced directory or file."""
    if not name.endswith('.json') or not stat.S_ISREG(os.stat(name, dir_fd=directory, follow_symlinks=False).st_mode):
        raise ValueError('expected a regular JSON file')
    fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=directory)
    with os.fdopen(fd, 'r', encoding='utf-8') as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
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
    return item


def queue_snapshot(root, candidates, tasks, details):
    """Refresh entire candidate records so all delivery flags use the inbox snapshot."""
    rows, destinations, pending = [], [], {}
    with core.directory_lock(root / 'cowork'):
        for path in candidates:
            _, text, values = records.load_task(root, path)
            tasks[path] = text, values
            queued = records.queued_reports(text)
            if not queued or values['status'] == 'closed':
                continue
            identity = records.task_identity(root, path)
            for (label, payload), number in queued.items():
                rows.append(f'- {identity} | {values["status"]} | queued report #{number} to {label}')
                pending[str(path.relative_to(root)), number] = (label, payload)
        if not pending:
            return rows, destinations
        resolver = watch.WatchEvents(root, True)
        try:
            directory = os.open(report.inbox_directory(root), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        except FileNotFoundError:
            pass
        except (core.CWError, OSError) as exc:
            details.append(f'.inbox ! unavailable inbox: {exc}')
            return rows, destinations
        else:
            try:
                for name in sorted(os.listdir(directory)):
                    try:
                        item = inbox_item(root, directory, name)
                        key = item['sender_task'], item['queued_receipt']
                        if key not in pending:  # Acknowledged or superseded, awaiting watcher cleanup.
                            continue
                        label = item.get('dest_label', 'coordinator')
                        if pending[key] != (label, item['text']):
                            raise ValueError('queue receipt mismatch')
                        if item['dest_kind'] == 'task':
                            target = core.inside(root, item['dest_task'])
                            # A new day's record can change name lookup after publication.
                            if '/' in label:
                                if records.resolve_task(root, item['sender_task'], label, [target]) != target:
                                    raise ValueError('peer destination mismatch')
                            elif target.stem != label:
                                raise ValueError('peer destination mismatch')
                            elif any(p.stem == label and p != target for p in tasks):
                                details.append(f'{item["sender_identity"]} queued #{key[1]} ! ambiguous bare peer '
                                               f'name {label}. Inspect stored dest_task: {item["dest_task"]}')
                        tid = resolver.resolve_destination(item)
                        destinations.append((item['sender_identity'], key[1], label, tid))
                        del pending[key]
                    except (core.CWError, OSError, KeyError, TypeError, ValueError, RecursionError) as exc:
                        details.append(f'.inbox/{name} ! invalid or unreadable inbox entry: {exc}')
            except OSError as exc:
                details.append(f'.inbox ! unavailable inbox: {exc}')
                return rows, destinations
            finally:
                os.close(directory)
        for (sender, number), (label, _) in pending.items():
            details.append(f'{sender} ! orphan queued receipt #{number} to {label} (no matching .inbox file)')
    return rows, destinations


def collect_status(root, for_handover=False):
    needs_user, needs_coordinator, running, fyi_rows, details = [], [], [], [], []
    observed_coordinators = set()
    other_open = []
    queued_paths = []

    @cache
    def observe(tid):
        try:
            return herdr.terminal(herdr.hc('get', tid, '--json')), None
        except core.CWError as exc:
            return {}, exc

    paths = records.task_paths(root)
    tasks = {}
    for p in paths:
        _, text, values = records.load_task(root, p)
        tasks[p] = text, values
        if values['status'] != 'closed' and records.queued_reports(text):
            queued_paths.append(p)
    queued_rows, destinations = queue_snapshot(root, queued_paths, tasks, details) if queued_paths else ([], [])
    stale_records = set()
    live_terminals, worktrees = set(), set()
    roots = standalone = unknown = held_locks = reserved = 0
    for p, (text, values) in tasks.items():
        tid = records.task_terminal(values)
        status = values['status']
        kind = values['kind']
        closed = status == 'closed'
        pending = records.unresolved_reports(text)
        unread = set() if closed else records.unresolved_reports(text, unread=True) - pending
        blocked = not closed and (status == 'blocked' or records.state_blocked(text))
        identity = records.task_identity(root, p)
        age = index.task_age(p, text, values)
        needs_decision = blocked or (kind == 'task' and status in ('draft', 'wrap-up'))
        in_progress = status == 'running' and kind in ('task', 'step')
        if needs_decision or in_progress:
            recent = records.recent_work_state(text, 3 if for_handover else 1) or ['-']
            if needs_decision:
                needs_user.append(f'- {identity} | {status} | {recent[-1]}' + age)
            if in_progress:
                parent = values.get('parent', '-')
                label = f'{identity} <- {parent}' if kind == 'step' and parent != '-' else identity
                running.append(f'- {label} | {status} | ' + '\n  '.join(recent) + age)
        flags = []
        terminal_state = None
        observed = 'Herdr unavailable'
        if tid != '-' and os.environ.get('HC_TERMINAL_ID'):
            info, error = observe(tid)
            if error is None:
                terminal_state = info.get('state')
                agent_state = (info.get('status') or {}).get('state') or 'unknown'
                observed = f'{info.get("state", "unknown")}/{agent_state}'
                if agent_state in ('blocked', 'error'):
                    flags.append(agent_state)
                if terminal_state == 'finished':
                    flags.append('exited')
            else:
                observed = ('' if closed and isinstance(error, core.HCError)
                            and error.error.get('kind') == 'not_found' else str(error))
                flags.append('unavailable')
        live = terminal_state == 'live'
        if not closed and not for_handover:
            if kind == 'task':
                roots += 1
            elif kind == 'step':
                parent = values.get('parent', '-')
                owner = records.resolve_task(root, p, parent, paths) if parent != '-' else None
                if owner is None or tasks[owner][1]['kind'] != 'task' or tasks[owner][1]['status'] == 'closed':
                    standalone += 1
            if live:
                live_terminals.add(tid)
            elif tid != '-' and terminal_state != 'finished':
                unknown += 1
            if values.get('worktree', '-') != '-':
                worktrees.add(values['worktree'])
        if closed or terminal_state == 'finished':
            stale_records.add(p)
        if not closed and live and records.is_coordinator_seat(values):
            observed_coordinators.add(tid)
        action_flags = []
        if closed and live:
            action_flags.append('closed, live terminal')
        if pending:
            peers = sorted({dest for dest, _ in pending} - {'coordinator'})
            action_flags.append('undelivered report' + (' to ' + ', '.join(peers) if peers else ''))
        if unread:
            action_flags.append('unread report')
        if action_flags:
            needs_coordinator.append(f'- {identity} | {status} | ' + ', '.join(action_flags) + age)
        fyi = [] if closed else records.pending_fyi(text)
        if fyi:
            latest = fyi[-1][1].rsplit(';', 1)[0].strip()
            fyi_rows.append(f'- {identity} | {len(fyi)} FYI | latest: '
                            + (latest if len(latest) <= 80 else latest[:77] + '...'))
        if closed:
            flags = []
        if blocked:
            flags.append('BLOCKED: in State')
        if status == 'running' and (dt.date.today() - dt.datetime.strptime(p.parent.name, '%Y%m%d').date()).days >= 2:
            try:
                long_life = seats.effective_seat(root, values['seat'], values.get('agent', '-'))['life'] == 'long'
            except core.CWError:
                long_life = False
            if long_life:
                flags.append('running >1d; hand over at next natural break')
        flags.extend(action_flags)
        if not (closed or needs_decision or in_progress or action_flags or (kind == 'seat' and live)):
            project = records.resolved_project(root, p, values)
            other_open.append(f'- {identity} | {status} | project={project}')
        if for_handover and closed and not live:
            continue
        if flags or (not closed and tid != '-'):
            details.append(f'{p.relative_to(root)}: {tid}' + (f' {observed}' if observed else '')
                           + (' ! ' + ', '.join(flags) if flags else '') + age)
    if not for_handover:
        for project, (tid, name) in coords.coordinator_rows(root).items():
            flag = '' if tid == '-' or tid in observed_coordinators else ' ! no live non-closed coordinator seat'
            if not os.environ.get('HC_TERMINAL_ID') and tid != '-':
                flag = ' ! live coordinator unverified (Herdr unavailable)'
            details.append(f'coordinator {project}: {tid} {name}{flag}')
    for path in sorted((root / 'cowork/locks').glob('*')):
        if path.name.startswith('.') or not path.is_file():
            continue
        holder, since, expected, successor = locks.read_lock(core.inside(root, path))
        if holder == successor == '-':
            continue
        held_locks += holder != '-'
        reserved += successor != '-'
        stale = False
        if holder != '-':
            record = records.resolve_task(root, root / f'cowork/projects/_misc/{core.today()}/status.md', holder, paths)
            stale = record is None or record in stale_records
        if stale:
            needs_coordinator.append(f'- lock {path.name} | stale holder | {holder}')
        details.append(f'lock {path.name}: holder={holder} since={since} expected={expected} next={successor}'
                       + (' ! stale holder' if stale else ''))
    board = {'Needs you': needs_user, 'Needs coordinator': needs_coordinator, 'Running': running,
             **({'Other open': other_open} if other_open else {}),
             **({'FYI pending': fyi_rows} if fyi_rows else {})}
    for sender, number, label, tid in destinations:
        if tid == '-':
            reason = 'no active terminal'
        elif not os.environ.get('HC_TERMINAL_ID'):
            reason = 'offline, unverified'
        else:
            info, error = observe(tid)
            if not error and info.get('state') == 'live':
                continue
            reason = error or info.get('state', 'unknown')
        details.append(f'{sender} ! unavailable destination {label} ({tid}) for queued #{number}: {reason}')
    if queued_rows:
        held, owner = watch.watch_lock_info(root / 'cowork/.watch.lock')
        if not held or not owner.get('idle_inbox'):
            queued_rows.append('! watcher stopped or lacks idle-safe inbox')
        board['Queued'] = queued_rows
    if for_handover:
        if details:
            board['Live terminals and locks'] = details
        return board
    if roots or standalone or live_terminals or unknown or worktrees or held_locks or reserved:
        details.insert(0, f'Observed: roots={roots} standalone={standalone} seats={len(live_terminals)} '
                       f'unknown_terminals={unknown} worktrees={len(worktrees)} locks={held_locks}/{reserved} '
                       'native_helpers=unmeasured')
    trunk, items = git.git_hygiene(root)
    if items:
        counts = {}
        for _, _, labels, _ in items:
            for label in labels:
                counts[label] = counts.get(label, 0) + 1
        details.append(f'git (trunk={trunk}): ' + ', '.join(f'{count} {label}' for label, count in counts.items())
                       + ' (cw lint lists them)')
    return {**board, 'Details': details}


def status(root, compact=False):
    board = collect_status(root)
    path = core.inside(root, 'cowork') / '.watch.lock'
    held, owner = watch.watch_lock_info(path)
    if path.exists():
        detail = f'watcher: {"running" if held else "stopped"} {owner.get("name", "-")} ({owner.get("tid") or "-"})'
        if held and (warning := watch.restart_warning(owner)):
            detail += ' ' + warning
        board['Details'].append(detail)
    monitored = monitor.lines(root)
    if monitored:
        board['Monitors'] = monitored if held else monitored + ['! watcher stopped']
    if compact:
        board['Details'] = [line for line in board['Details'] if ' ! ' in line or line.startswith(('lock ', 'Observed:'))]
        if not any(board.values()):
            print('Status: OK')
            return
    for title, rows in board.items():
        if rows or (title == 'Details' and not compact):
            print(f'{title}:', *rows, sep='\n')
            if title == 'Needs you' and len(rows) > 3:
                print(f'! {len(rows)} items wait for the user; queue further Briefs/Wrap-ups')
