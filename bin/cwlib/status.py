"""Task status board and terminal checks."""

import datetime as dt
from functools import cache
import json
import os
import shlex
import time

from . import coords, core, git, herdr, index, locks, monitor, records, seats, watch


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


def collect_status(root, for_handover=False, compact=False):
    needs_user, needs_coordinator, running, fyi_rows, details = [], [], [], [], []
    observed_coordinators = set()
    now_ms = time.time() * 1000 if compact and not for_handover else None

    @cache
    def observe(tid):
        try:
            return herdr.terminal(herdr.hc('get', tid, '--json')), None
        except core.CWError as exc:
            return {}, exc

    paths = records.task_paths(root)
    stale_records = set()
    for p in paths:
        _, text, values = records.load_task(root, p)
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
        if closed or terminal_state == 'finished':
            stale_records.add(p)
        if not closed and live and records.is_coordinator_seat(values):
            observed_coordinators.add(tid)
        action_flags = []
        if closed and live:
            action_flags.append('closed, live terminal')
        if pending:
            action_flags.append('undelivered report')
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
        duration = None
        if status == 'running':
            if (dt.date.today() - dt.datetime.strptime(p.parent.name, '%Y%m%d').date()).days >= 2:
                duration = '>1d'
            elif live and now_ms is not None:
                created = info.get('created_ms')
                if type(created) in (int, float) and 0 < created <= now_ms and now_ms - created >= 12 * 3600 * 1000:
                    duration = '>12h'
        if duration:
            try:
                long_life = seats.effective_seat(root, values['seat'], values.get('agent', '-'))['life'] == 'long'
            except core.CWError:
                long_life = False
            if long_life:
                flags.append(f'running {duration}; hand over at next natural break')
        flags.extend(action_flags)
        if for_handover and not live:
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
        stale = False
        if holder != '-':
            record = records.resolve_task(root, root / f'cowork/projects/_misc/{core.today()}/status.md', holder, paths)
            stale = record is None or record in stale_records
        if stale:
            needs_coordinator.append(f'- lock {path.name} | stale holder | {holder}')
        details.append(f'lock {path.name}: holder={holder} since={since} expected={expected} next={successor}'
                       + (' ! stale holder' if stale else ''))
    board = {'Needs you': needs_user, 'Needs coordinator': needs_coordinator, 'Running': running,
             **({'FYI pending': fyi_rows} if fyi_rows else {})}
    if for_handover:
        if details:
            board['Live terminals and locks'] = details
        return board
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
    board = collect_status(root, compact=compact)
    path = core.inside(root, 'cowork') / '.watch.lock'
    if path.exists():
        held, owner = watch.watch_lock_info(path)
        board['Details'].append(f'watcher: {"running" if held else "stopped"} {owner.get("name", "-")} ({owner.get("tid") or "-"})')
    monitored = monitor.lines(root)
    if monitored:
        held, owner = watch.watch_lock_info(path)
        warning = []
        if not held:
            warning.append('! watcher stopped')
        elif not owner.get('monitor_timers'):
            warning.append(watch.MONITOR_RESTART_WARNING)
        board['Monitors'] = monitored + warning
    if compact:
        board['Details'] = [line for line in board['Details'] if ' ! ' in line or line.startswith('lock ')]
        if not any(board.values()):
            print('Status: OK')
            return
    for title, rows in board.items():
        if rows or (title == 'Details' and not compact):
            print(f'{title}:', *rows, sep='\n')
            if title == 'Needs you' and len(rows) > 3:
                print(f'! {len(rows)} items wait for the user; queue further Briefs/Wrap-ups')
