"""Command-line arguments and dispatch."""

import argparse
import asyncio
from contextlib import nullcontext
import os
import subprocess
import sys

from . import approve, coords, core, git, handover, index, init, launch, locks, monitor, records, report, seats, status, watch


def parser():
    p = argparse.ArgumentParser(description='Portable collaboration records and Herdr launches.')
    p.add_argument('--root', help='Project root (otherwise discover from cwd)')
    sub = p.add_subparsers(dest='command', required=True)
    def command(name, help):
        child = sub.add_parser(name, help=help)
        child.add_argument('--root', default=argparse.SUPPRESS, help=argparse.SUPPRESS)
        return child
    q = command('init', 'Plan or apply an installation; --apply confirms the seat table')
    q.add_argument('--seat', action='append', default=[])
    q.add_argument('--upgrade', action='store_true')
    q.add_argument('--apply', action='store_true')
    q = command('upgrade', 'Pull and plan a release upgrade; --apply uses the clone without pulling')
    q.add_argument('--kit', default='~/.agent-co-work', help='Release clone directory')
    q.add_argument('--apply', action='store_true')
    command('seats', 'Print the seat table')
    q = command('seat', 'Update seats by name or model')
    actions = q.add_subparsers(dest='action', required=True)
    r = actions.add_parser('set', help='Update a seat or comma-separated list of seats')
    for field in ('seat', 'agent', 'model', 'effort'):
        r.add_argument(field)
    r.add_argument('life', nargs='?')
    args_help = 'Extra CLI arguments; use - to clear. Omit to keep on the same adapter or drop on a switch.'
    r.add_argument('--args', dest='extra_args', help=args_help)
    r = actions.add_parser('swap', help='Preview or apply changes to explicit rows matching an old model')
    r.add_argument('old_model')
    r.add_argument('model', metavar='new_model')
    r.add_argument('--agent', choices=core.ADAPTERS)
    r.add_argument('--effort')
    r.add_argument('--args', dest='extra_args', help=args_help)
    r.add_argument('--all', action='store_true', help='Include machine defaults and registered projects')
    r.add_argument('--apply', action='store_true')
    q = command('new', 'Create a daily task record')
    q.add_argument('task')
    q.add_argument('--seat', required=True)
    q.add_argument('--kind', choices=('task', 'step'), required=True)
    q.add_argument('--title', default='', help='One sentence describing the work')
    q.add_argument('--project', default='-')
    q.add_argument('--line', choices=('main', 'side', '-'), default='-')
    q.add_argument('--parent')
    q.add_argument('--agent', default='-', help='Task override: agent:model:effort[:life]; omitted life inherits the seat')
    q.add_argument('--args', default='-', help='Extra agent arguments appended after seat args; use --args="..." for leading flags')
    q.add_argument('--worktree', action='store_true')
    q = command('project', 'Create a project record')
    r = q.add_subparsers(dest='action', required=True).add_parser('new')
    r.add_argument('name')
    q = command('lock', 'Manage an exclusive resource lock')
    actions = q.add_subparsers(dest='action', required=True)
    for action in ('next', 'take', 'expect', 'release'):
        r = actions.add_parser(action)
        r.add_argument('resource')
        if action in ('next', 'expect'):
            r.add_argument('value')
        if action == 'release':
            r.add_argument('--evidence')
            r.add_argument('--note')
            r.add_argument('--force', action='store_true')
            r.add_argument('--holder', help='Expected yyyymmdd/task identity; required with --force')
    q = command('set', 'Edit task header fields')
    q.add_argument('taskfile')
    q.add_argument('fields', nargs='+')
    q.add_argument('--keep-terminal', action='store_true', help='Close the record without inspecting or ending its terminal')
    q.add_argument('--user-approved', action='store_true', help='Record explicit user consent to end a coordinator terminal')
    q.add_argument('--ack', action='store_true', help='Acknowledge reviewed reports when closing successfully')
    q = command('start', 'Launch a task, or print the exact launch commands')
    q.add_argument('taskfile')
    q.add_argument('--resume', action='store_true', help='Reopen the conversation of an exited worker or discussion seat')
    q.add_argument('--print', action='store_true')
    q = command('check', 'Show one terminal, its last three State lines and Wrap-up preview')
    q.add_argument('taskfile')
    q.add_argument('--compact', action='store_true', help='Summarize work, terminal and pending reports in 1 KiB')
    q = command('approve', 'Answer a recognized project trust or cowork/cw permission prompt')
    q.add_argument('terminal')
    command('compact', 'Request coordinator compaction after this turn')
    q = command('watch', 'Watch Herdr for blocked seats and unexpected exits')
    q.add_argument('action', choices=('start', 'stop'), nargs='?')
    q.add_argument('--notify-only', action='store_true', help='Send notifications without answering any prompt')
    q = command('monitor', 'Schedule task checks through cw watch')
    actions = q.add_subparsers(dest='action', required=True)
    r = actions.add_parser('add')
    r.add_argument('taskfile')
    r.add_argument('--every', default=None, help='Positive duration: 30s, 10m, 2h, 1d (default 1h with --on-file)')
    r.add_argument('--on-file', help='Trigger wakeup when this in-project regular file appears')
    r.add_argument('--until', help='Hard stop: ISO 8601 date/time with timezone')
    r.add_argument('--target', help='Override the current task terminal with a terminal ID')
    r = actions.add_parser('rm')
    r.add_argument('taskfile')
    actions.add_parser('ls')
    q = command('status', 'Show active task terminals and problems')
    q.add_argument('--compact', action='store_true', help='Show queues, flagged details, locks and monitors')
    q = command('report', 'Send a conclusion; path to the coordinator')
    q.add_argument('text')
    q.add_argument('--to', help='Report to a task and record a coordinator FYI unless urgent or delivery fails')
    q.add_argument('--fyi', action='store_true', help='Send nothing; the next plain report carries it')
    q.add_argument('--urgent', action='store_true', help='Send immediately for stop-now emergencies')
    q = command('ack', 'Acknowledge unresolved reports after reading a task State (coordinator only)')
    q.add_argument('taskfile')
    q = command('handover', 'Inspect coordinator context, launch a successor, accept, or adopt its rows')
    q.add_argument('reason', nargs='?', choices=('context', 'tokens', 'project', 'pack', 'adopt'))
    q.add_argument('project', nargs='?')
    q.add_argument('--from', dest='outgoing', metavar='RECORD', help='Outgoing record path or yyyymmdd/task for pack or adopt')
    q.add_argument('--project', dest='adopt_project', metavar='NAME', help='Adopt only this project')
    q.add_argument('--seat', choices=core.COORDINATOR_SEATS, help='Successor seat for adopt')
    q.add_argument('--accept', action='store_true')
    notification = q.add_mutually_exclusive_group()
    notification.add_argument('--notify', action='store_true', help='Notify the previous coordinator on --accept')
    notification.add_argument('--no-notify', action='store_true', help='Skip notification on --accept (default)')
    q = command('rebind', 'Reconnect a resumed coordinator or chat session after its old terminal exited')
    q.add_argument('taskfile', nargs='?')
    command('index', 'Regenerate the task overview')
    q = command('lessons', 'Collect daily Wrap-up/legacy Debrief lessons; preserve Takeaways')
    q.add_argument('date', nargs='?')
    command('lint', 'Validate records and warn about length guidelines and duplicate lines')
    return p


def cmd_new(root, args):
    coords.guard_coordinator_identity(root)
    if os.environ.get('COWORK_SEAT') not in (None, '', *core.COORDINATOR_SEATS):
        raise core.CWError('only the coordinator creates records')
    records.task_name(args.task)
    if args.parent:
        records.task_name(args.parent)
    launch.check_seat(args.seat)
    seat = seats.effective_seat(root, args.seat, args.agent)
    project = '-' if args.project == '_misc' else args.project
    mode = records.validate_project(root, project) if project != '-' else None
    path = records.new_task_path(root, args.task, project, args.parent, args.kind)
    if args.kind == 'task' and mode is None and path.parent.parent.name != '_misc':
        mode = records.validate_project(root, path.parent.parent.name)
    text = records.new_text(args.task, args.kind, args.parent, args.seat, project, args.line)
    changes = {'agent': args.agent, 'args': args.args}
    if args.title:
        changes['title'] = args.title
    text = records.edit_header(text, changes, path)
    if args.worktree:
        git_check = subprocess.run(['git', 'rev-parse', '--is-inside-work-tree'], cwd=root, text=True, capture_output=True)
        if git_check.returncode or git_check.stdout.strip() != 'true':
            raise core.CWError('--worktree requires a git repository.')
        relative = f'.worktrees/{args.task}'
        destination = core.inside(root, relative)
        if destination.exists():
            raise core.CWError(f'Worktree already exists: {relative}')
        result = subprocess.run(['git', 'worktree', 'add', relative, '-b', args.task], cwd=root, text=True, capture_output=True)
        if result.returncode:
            raise core.CWError(f'git worktree add failed: {result.stderr.strip() or result.stdout.strip()}')
        text = records.edit_header(text, {'worktree': relative}, path)
    core.write(root, path, text)
    print(path.relative_to(root))
    role = ': ' + core.SEAT_ROLES[args.seat] if args.seat in core.SEAT_ROLES else ''
    override = ' (task override)' if args.agent != '-' else ''
    print(f'seat {args.seat}{role} -> {seats.seat_config(seat)}{override}', file=sys.stderr)
    if args.kind == 'task' and mode:
        print(f'advisor: {mode}', file=sys.stderr)


def cmd_set(root, args):
    p, text, values = records.load_task(root, args.taskfile)
    changes = {}
    for field in args.fields:
        if '=' not in field:
            raise core.CWError('Header edits must use key=value.')
        k, v = field.split('=', 1)
        changes[k] = v
    if 'task' in changes:
        records.task_name(changes['task'])
    if 'seat' in changes:
        seats.get_seat(root, changes['seat'])
    if 'project' in changes:
        raise core.CWError('Project is fixed at creation; cw set project is not allowed.')
    closing = changes.get('status') == 'closed'
    if closing and values['status'] != 'closed' and changes.get('kind', values['kind']) == 'task':
        changes['closed_on'] = core.today()
    records.edit_header(text, changes, p)  # Validate before terminal actions.
    if args.ack:
        if not closing:
            raise core.CWError('--ack requires status=closed.')
        report.guard_ack(root)
        if values['status'] == 'closed':
            raise core.CWError('Task already closed; use cowork/cw ack to acknowledge later reports.')
        snapshot = report.report_lines(text)
    if closing:
        prepared = launch.prepare_close(root, p, text, values, args, allow_unread=args.ack)
    receipts = []

    def check_close(current, header):
        # A plain close may revisit an already closed, kept terminal with consent.
        if (header.get('seat') != values.get('seat') or records.task_terminal(header) != records.task_terminal(values)
                or (header['status'] == 'closed') != (values['status'] == 'closed')):
            raise core.CWError('Task changed during close; inspect and rerun.')
        if records.queued_reports(current):
            raise core.CWError('Cannot close: queued reports; wait for delivery or inspect and run cw ack.')
        if args.ack and report.report_lines(current) != snapshot:
            raise core.CWError('New report arrived during close; inspect and rerun.')

    def update(current):
        nonlocal receipts
        if closing:
            check_close(current, records.header(current, p)[0])
        if args.ack:
            current, receipts = report.acknowledge(current)
        return records.edit_header(current, changes, p)

    with monitor.task_lock(root, p) if closing else nullcontext():
        if closing:
            monitor.refuse_close(root, p)
            _, current, header = records.load_task(root, p)
            check_close(current, header)
            launch.close_terminal(root, p, prepared)
        updated = records.update_task(root, p, update)
    if args.ack:
        for line in receipts:
            print(line)
        status.print_wrap_up(updated)
    if closing:
        final = records.header(updated, p)[0]
        git.warn_closed_worktree(root, final)
        if final['kind'] == 'task' and not final.get('result'):
            print(f'Add a result: cowork/cw set {p.relative_to(root)} result="One sentence about the outcome"', file=sys.stderr)


def main(entry=None):
    if entry is not None:
        core.ENTRY_SCRIPT = entry
    args = parser().parse_args()
    try:
        root = core.root_for(args)
        cmd = args.command
        if records.legacy_layout(root):
            raise core.CWError('Legacy record layout: upgrade to kit 387c9e8 first and run its cowork/cw migrate-layout.')
        if cmd in ('upgrade', 'seat', 'index', 'lessons') or (cmd == 'init' and args.upgrade):
            coords.guard_default_coordinator(root)
        if cmd == 'init':
            init.init(root, args)
        elif cmd == 'upgrade':
            return init.upgrade(root, args)
        elif cmd == 'seats':
            print(core.read(core.inside(root, 'cowork/seats.tsv')), end='')
        elif cmd == 'seat':
            if args.action == 'swap' and args.all:
                return seats.swap_all(root, args)
            seats.project_seat_change(root, args, apply=args.action == 'set' or args.apply)
        elif cmd == 'new':
            cmd_new(root, args)
        elif cmd == 'project':
            index.new_project(root, args.name)
        elif cmd == 'lock':
            return locks.resource_lock(root, args)
        elif cmd == 'set':
            cmd_set(root, args)
        elif cmd == 'start':
            launch.start(root, args)
        elif cmd == 'check':
            status.check(root, args)
        elif cmd == 'approve':
            approve.approve(root, args.terminal)
        elif cmd == 'compact':
            watch.request_compact(root)
        elif cmd == 'watch':
            if args.action:
                watch.manage_watch(root, args.action, args.notify_only)
            else:
                asyncio.run(watch.watch_foreground(root, args.notify_only))
        elif cmd == 'monitor':
            if args.action == 'add':
                monitor.add(root, args)
                try:
                    watch.manage_watch(root, 'start')
                except (core.CWError, OSError) as exc:
                    raise core.CWError(f'Monitor installed but watcher startup failed: {exc}; '
                                       'run cw watch start or cw monitor rm.') from exc
            elif args.action == 'rm':
                monitor.remove(root, args.taskfile)
            else:
                print('\n'.join(monitor.lines(root)) or 'No monitors installed.')
        elif cmd == 'status':
            status.status(root, compact=args.compact)
        elif cmd == 'report':
            return report.report(root, args)
        elif cmd == 'ack':
            report.ack(root, args)
        elif cmd == 'handover':
            return handover.handover(root, args)
        elif cmd == 'rebind':
            handover.rebind(root, args)
        elif cmd == 'index':
            pages = index.project_indexes(root)
            for path, text in pages.items():
                index.write_index(root, path, text, pages)
        elif cmd == 'lessons':
            index.lessons(root, args.date)
        elif cmd == 'lint':
            return index.lint(root)
        return 0
    except core.Blocked as exc:
        print(f'cw: {exc}', file=sys.stderr)
        return 2
    except (core.CWError, OSError, ValueError, KeyError) as exc:
        print(f'cw: {exc}', file=sys.stderr)
        return 1
