"""Seat launch, readiness checks, and terminal closure."""

import datetime as dt
import json
import os
import shlex
import sys
import time

from . import approve, coords, core, herdr, monitor, records, seats, watch


def launch_plan(root, path, values, seat, name, prompt, caller_info, handover=False):
    cwd = records.task_cwd(root, values)
    if not cwd.is_dir():
        raise core.CWError(f'Working directory does not exist: {cwd}')
    args = ['hc', 'run', '--bg', '--name', name, '--cwd', str(cwd)]
    if handover or seat['life'] == 'long':
        args += ['--no-parent']
    elif os.environ.get('HC_TERMINAL_ID'):
        args += ['--parent', os.environ['HC_TERMINAL_ID']]
        if os.environ.get('COWORK_NO_WATCH') != '1':
            try:
                if watch.watch_lock_info(core.inside(root, 'cowork') / '.watch.lock')[0]:
                    args += ['--no-notify']
            except (OSError, core.CWError):
                pass  # Keep parent notes if the watcher cannot be verified.
    label = (caller_info.get('labels') or {}).get('herdr.space')
    if label:
        args += ['--label', f'herdr.space={label}']
    else:
        print('Warning: caller has no herdr.space label; terminal will be hidden.', file=sys.stderr)
    # --json is documented for run and gives a reliable terminal ID.
    args += ['--json', '--', 'env', f'COWORK_ROOT={root}', f'COWORK_TASK={path}', f'COWORK_SEAT={values["seat"]}']
    fmt = dict(seat, name=name, prompt=prompt)
    args += [part.format(**fmt) for part in core.ADAPTERS[seat['agent']]]
    if seat['agent'] == seats.get_seat(root, values['seat'])['agent']:
        args += records.extra_argv(seat.get('args', '-'))
    args += records.extra_argv(values.get('args', '-'))
    commands = [args]
    if seat['agent'] in ('codex', 'agy'):
        wait = ['hc', 'wait', name, '--timeout', str(core.WAIT_TIMEOUT), '--json']
        commands.append(wait)
        if seat['agent'] == 'codex':
            rename = ['hc', 'keys', name, *['space' if c == ' ' else c for c in f'/rename {name}'], 'enter', '--json']
            commands += [rename, wait]
        commands.append(['hc', 'send', name, prompt, '--json'])
    else:
        # Claude takes its task in argv, but still needs a wait so startup
        # trust dialogs use the same approval path as the other adapters.
        commands.append(['hc', 'wait', name, '--timeout', str(core.WAIT_TIMEOUT), '--json'])
    return commands


def wait_ready(name, root, agent, deadline=None, approved=None, accept_path=None, task_delivered=False, allowed_folder=None, on_update_skipped=None):
    deadline = time.monotonic() + core.STARTUP_TIMEOUT if deadline is None else deadline
    approved = set() if approved is None else approved
    unmatched, repeats = None, 0
    while True:
        if accept_path is not None:
            address_path, scope = accept_path
            after = core.read(address_path).strip()
            if time.monotonic() >= deadline:
                raise core.CWError(f'Successor {name} has not accepted; coordinator.addr is still {after!r}. Inspect before retrying.')
            rows = coords.coordinator_rows(root, after)
            if all(rows.get(key, ('-', '-'))[0] == name for key in scope):
                return
        remaining = herdr.startup_remaining(name, deadline)
        if accept_path is None:
            # Reserve transport time after hc's integer-second wait expires.
            # When no full wait fits, consume only the remaining startup budget.
            if remaining < 1 + core.WAIT_GRACE:
                time.sleep(remaining)
                continue
            wait_seconds = min(core.WAIT_TIMEOUT, int(remaining - core.WAIT_GRACE))
            data = herdr.terminal(herdr.hc('wait', name, '--timeout', str(wait_seconds), '--json', deadline=deadline))
        else:
            # Handover completion is the address change, even while the new
            # coordinator is working. Poll status only to handle startup input.
            info = herdr.terminal(herdr.hc('get', name, '--json', deadline=deadline))
            data = {'state': info.get('state'), 'status': (info.get('status') or {}).get('state')}
        status = data.get('status')
        if data.get('state') == 'finished' or data.get('reason') in ('exit', 'exited'):
            raise core.TerminalExited(f'{name} stopped: {json.dumps(data)}')
        if status == 'error':
            raise core.CWError(f'{name} stopped: {json.dumps(data)}')
        if accept_path is None and agent == 'claude' and task_delivered and status in ('working', 'idle', 'done'):
            return data
        if status in ('blocked', None) or data.get('reason') == 'timeout':
            screen = herdr.hc('read', name, '--lines', '0', raw=True, deadline=deadline)
            herdr.startup_remaining(name, deadline)
            # A blocked screen may still be drawing its options. Give each
            # changed screen another chance, but stop once it stays unmatched.
            if status == 'blocked':
                repeats = repeats + 1 if screen == unmatched else 1
                unmatched = screen
            else:
                unmatched, repeats = None, 0
            answered = (agent == 'codex' and not task_delivered and accept_path is None and
                        approve.skip_codex_update(name, screen, approved, deadline))
            if answered:
                if on_update_skipped is not None:
                    on_update_skipped()
            else:
                answered = approve.approve(root, name, agent, approved, screen=screen,
                                   required=status == 'blocked' and repeats >= 3, deadline=deadline,
                                   repeats=repeats, allowed_folder=allowed_folder)
            if answered:
                unmatched, repeats = None, 0
            if accept_path is not None or (status == 'blocked' and not answered):
                time.sleep(min(1, max(0, deadline - time.monotonic())))
            continue
        herdr.startup_remaining(name, deadline)
        if accept_path is not None:
            time.sleep(min(1, max(0, deadline - time.monotonic())))
            continue
        if data.get('reason') in ('message', 'timeout') or status == 'working':
            continue
        return data


def execute_launch(commands, root, agent, deadline=None, approved=None, accept_path=None, retry_early_exit=False, prompt=None, on_delivered=None, allowed_folder=None, on_update_skipped=None):
    deadline = time.monotonic() + core.STARTUP_TIMEOUT if deadline is None else deadline
    approved = set() if approved is None else approved
    # Only start extends exact-root trust to the exact assigned checkout.
    allowed_folder = core.inside(root, allowed_folder) if allowed_folder is not None else None
    for attempt in range(2 if retry_early_exit else 1):
        result = herdr.terminal(herdr.hc(*commands[0][1:], deadline=deadline))
        tid = result.get('address')
        if not tid:
            raise core.CWError('hc run did not return a terminal address; inspect hc ls before retrying.')
        sent = (result.get('first_message') or {}).get('sent')
        # Claude receives its task in argv unless hc explicitly says otherwise.
        # A missing receipt cannot establish that its task was undelivered.
        delivered = sent is not False if agent == 'claude' else sent is True
        task_attempted = delivered
        try:
            if result.get('state') == 'finished':
                raise core.TerminalExited(f'{tid} stopped: {json.dumps(result)}')
            if delivered and result.get('state') == 'live' and on_delivered is not None:
                on_delivered(tid)
            if sent is False:
                # Resolve a known-undelivered Claude task before sending it.
                herdr.hc('read', tid, '--lines', '0', raw=True, deadline=deadline)
                if agent != 'claude':
                    raise core.CWError(f'Launch task was not delivered to {tid}; inspect hc read before retrying.')
                wait_ready(tid, root, agent, deadline, approved, allowed_folder=allowed_folder)
                task_attempted = True
                herdr.send_ready(tid, prompt if prompt is not None else commands[0][-1], deadline)
                delivered = True
                if on_delivered is not None:
                    on_delivered(tid)
            for cmd in commands[1:]:
                herdr.startup_remaining(tid, deadline)
                if cmd[1] == 'wait':
                    wait_ready(tid, root, agent, deadline, approved,
                               accept_path=accept_path if agent == 'claude' else None,
                               task_delivered=delivered, allowed_folder=allowed_folder,
                               on_update_skipped=on_update_skipped)
                elif cmd[1] == 'keys':
                    herdr.hc('keys', tid, *cmd[3:], deadline=deadline)
                else:
                    # Use the returned terminal ID for task delivery.
                    task_attempted = True
                    herdr.send_ready(tid, cmd[3], deadline)
                    delivered = True
            return tid
        except (core.TerminalExited, core.HCError) as exc:
            # A finished rejection before any task send is also a confirmed
            # early exit. Failed task sends retain their ambiguity protection.
            if isinstance(exc, core.HCError) and (exc.error.get('kind') != 'finished' or task_attempted):
                raise
            screen = herdr.hc('read', tid, '--lines', '0', raw=True, deadline=deadline)
            herdr.print_screen_tail(screen)
            if not retry_early_exit or delivered or attempt:
                raise
            herdr.startup_remaining(tid, deadline)
            herdr.hc('rm', tid, '--json', deadline=deadline)
            approved.clear()
            print(f'{tid} exited before task delivery; relaunching once with the same name.', file=sys.stderr)


def launch_task(commands, root, path, name, agent, deadline, **kwargs):
    recorded = None
    def record_delivery(tid):
        nonlocal recorded
        core.write(root, path, records.edit_header(core.read(path), {'terminal': f'{name} ({tid})', 'status': 'running'}, path))
        recorded = tid
        space = next((arg.split('=', 1)[1] for arg in commands[0]
                      if arg.startswith('herdr.space=')), None)
        herdr.rename_herdr_tab(tid, name, expected_space=space)
    def record_update_skip():
        core.write(root, path, records.state_append(core.read(path), 'startup: skipped codex update prompt'))
    try:
        tid = execute_launch(commands, root, agent, deadline, on_delivered=record_delivery,
                             on_update_skipped=record_update_skip, **kwargs)
    except core.Blocked:
        if recorded is not None:
            core.write(root, path, records.edit_header(core.read(path), {'terminal': f'{name} ({recorded})', 'status': 'blocked'}, path))
        raise
    if recorded != tid:
        record_delivery(tid)
    return tid


def start(root, args):
    coords.guard_coordinator_identity(root)
    deadline = time.monotonic() + core.STARTUP_TIMEOUT
    p, text, values = records.load_task(root, args.taskfile)
    records.task_name(values['task'])
    records.start_gate(root, p, values)
    seat = seats.effective_seat(root, values['seat'], values.get('agent', '-'))
    caller = os.environ.get('HC_TERMINAL_ID')
    live = herdr.terminals(herdr.hc('ls', '--json', deadline=deadline)) if caller else []
    info = herdr.terminal(herdr.hc('get', caller, '--json', deadline=deadline)) if caller else {}
    name = coords.choose_name(root, values['task'], live)
    cwd = records.task_cwd(root, values)
    template = 'start-prompt.txt'
    if values['seat'] in core.CHAT_SEATS:
        template = 'discuss-prompt.txt' if values['seat'] == 'discussion' else 'research-prompt.txt'
    prompt = core.render(template, seat=values['seat'], task=values['task'], name=name, taskfile=p,
                    worktree=cwd,
                    outputs=records.default_outputs(root, p, values)).strip()
    commands = launch_plan(root, p, values, seat, name, prompt, info)
    if args.print or not caller:
        for cmd in commands:
            print(shlex.join(cmd))
        return
    with watch.watch_lease(watch.startup_marker(root, name), 'Task launch already in progress.'):
        tid = launch_task(commands, root, p, name, seat['agent'], deadline, retry_early_exit=True, prompt=prompt,
                          allowed_folder=cwd)
    print(f'{name} ({tid})')
    if os.environ.get('COWORK_NO_WATCH') != '1':
        try:
            watch.manage_watch(root, 'start', caller_info=info)
        except (core.CWError, OSError) as exc:
            print(f'Task launched; watcher startup failed: {exc}', file=sys.stderr)


def prepare_close(root, path, original, values, args, allow_unread=False):
    """Inspect the terminal before taking the task lock for shutdown."""
    with core.directory_lock(root / 'cowork'):
        monitor.refuse_close(root, path)
    held = [project for project, (tid, _) in coords.coordinator_rows(root).items()
            if tid != '-' and tid == records.task_terminal(values)]
    if records.is_coordinator_seat(values) and held:
        raise core.CWError('Cannot close coordinator seat while it holds rows: ' + ', '.join(held))
    if records.queued_reports(original):
        raise core.CWError('Cannot close: queued reports; wait for delivery or inspect and run cw ack.')
    if allow_unread and records.unresolved_reports(original):
        raise core.CWError('Cannot close with --ack: undelivered reports; inspect them first.')
    if args.keep_terminal:
        return
    coordinator = values['seat'] in core.COORDINATOR_SEATS
    if coordinator and not args.user_approved:
        if allow_unread:
            raise core.CWError('Ending a coordinator terminal needs --user-approved; use --keep-terminal to keep it.')
        print("Coordinator terminal kept; ending it needs the user's consent (--user-approved).")
        return
    if not allow_unread and records.unresolved_reports(original, unread=True):
        raise core.CWError('Cannot close: undelivered or unread reports; read them and run cw ack first, or use --keep-terminal.')
    tid = records.task_terminal(values)
    if tid == '-':
        return
    if not os.environ.get('HC_TERMINAL_ID'):
        raise core.CWError('Cannot inspect terminal without Herdr; use --keep-terminal to close the record only.')
    try:
        info = herdr.terminal(herdr.hc('get', tid, '--json'))
    except core.HCError as exc:
        if exc.error.get('kind') == 'not_found':
            return
        raise
    if info.get('state') != 'live':
        return
    if (info.get('status') or {}).get('state') == 'working':
        raise core.CWError('Cannot close: terminal is working; use --keep-terminal to close the record only.')
    return tid, '; user approval: --user-approved' if coordinator else ''


def close_terminal(root, path, prepared):
    """Dispatch under the caller's task lock; preserve current record content."""
    if prepared is None:
        return
    tid, approval = prepared
    stamp = dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
    completed = []
    try:
        for action in ('kill', 'rm'):
            herdr.hc(action, tid, '--json')
            completed.append(action)
    except core.CWError as exc:
        line = f'{stamp}: TERMINAL {tid}: {", ".join(completed) or "no confirmed action"}; failed: {" ".join(str(exc).split())}{approval}'
        records.update_task(root, path, lambda current: records.state_append(current, line))
        raise core.CWError(f'Terminal close failed; header unchanged; inspect terminal before retrying: {exc}') from exc
    line = f'{stamp}: TERMINAL {tid}: kill and rm succeeded{approval}'
    records.update_task(root, path, lambda current: records.state_append(current, line))
