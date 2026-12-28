"""Project seats, adapter configuration, and machine defaults."""

from contextlib import nullcontext
import os
from pathlib import Path
import re
import shlex
import sys

from . import coords, core, herdr, records


def seat_rows(text, machine=False):
    result = {}
    for line in text.splitlines():
        try:
            row = shlex.split(line, comments=True)
        except ValueError as exc:
            raise core.CWError(f'Invalid seat row: {line}: {exc}') from exc
        if not row:
            continue
        if machine and len(row) != 5:
            raise core.CWError('Machine seat rows require five columns (no args).')
        if len(row) not in (5, 6) or any(not value or re.search(r'\s|#', value) for value in row[:5]):
            raise core.CWError(f'Invalid seat row: {line}')
        name, agent, model, effort, life = row[:5]
        extra_args = row[5] if len(row) == 6 else '-'
        records.extra_argv(extra_args)
        if agent not in core.ADAPTERS:
            raise core.CWError(f'Unknown agent {agent}; known adapters: {", ".join(core.ADAPTERS)}')
        if life not in ('short', 'long'):
            raise core.CWError(f'Invalid seat lifetime: {life}')
        if name in result:
            raise core.CWError(f'Duplicate seat: {name}')
        result[name] = dict(seat=name, agent=agent, model=model, effort=effort, life=life, args=extra_args)
    return result


def seats(root):
    return seat_rows(core.read(core.inside(root, 'cowork/seats.tsv')))


def get_seat(root, name):
    return lookup_seat(seats(root), name)


def effective_seat(root, name, override):
    return {**get_seat(root, name), **records.agent_override(override)}


def lookup_seat(rows, name):
    if name not in rows:
        rows = seat_rows(core.asset('templates/seats.tsv'))
    if name not in rows:
        raise core.CWError(f'Unknown seat: {name}')
    return rows[name]


def updated_seat(row, agent, model, effort, life=None, extra_args=None):
    if extra_args is None:
        extra_args = row['args'] if agent == row['agent'] else '-'
    return dict(seat=row['seat'], agent=agent, model=model, effort=effort,
                life=row['life'] if life is None else life, args=extra_args or '-')


def replace_seats(text, replacements):
    """Render validated rows together, leaving other rows and trailing comments intact."""
    pending = {}
    for name, row in replacements.items():
        fields = [row[key] for key in ('seat', 'agent', 'model', 'effort', 'life')]
        if row['args'] != '-':
            fields.append(row['args'])
        line = '\t'.join(map(shlex.quote, fields))
        seat_rows(line)
        pending[name] = line
    lines = text.splitlines(keepends=True)
    for i, line in enumerate(lines):
        fields = shlex.split(line, comments=True)
        if fields and fields[0] in pending:
            comment = records.seat_comment(line)
            ending = line[len(line.rstrip('\r\n')):]
            lines[i] = pending.pop(fields[0]) + ('  ' + comment if comment else '') + ending
    result = ''.join(lines)
    if pending:
        if result and not result.endswith(('\r', '\n')):
            result += '\n'
        result += ''.join(line + '\n' for line in pending.values())
    return result


def seat_config(row):
    return ' '.join(row[key] for key in ('agent', 'model', 'effort', 'life'))


def seat_changes(text, args, machine=False):
    """Validate the whole request in memory, preserving unselected rows and comments."""
    rows = seat_rows(text)
    if args.action == 'set':
        names = args.seat.split(',')
        if '' in names or len(set(names)) != len(names):
            raise core.CWError('Seat names must be nonempty and unique.')
    else:
        names = [name for name, row in rows.items() if row['model'] == args.old_model]
    changes = {}
    for name in names:
        before = lookup_seat(rows, name)
        agent = args.agent if args.agent is not None else before['agent']
        extra = '-' if machine else args.extra_args
        effort = before['effort'] if args.effort is None else args.effort
        life = args.life if args.action == 'set' and args.life is not None else before['life']
        after = updated_seat(before, agent, args.model, effort, life, extra)
        changes[name] = (before, after)
    replacements = {name: after for name, (before, after) in changes.items() if before != after or name not in rows}
    return replace_seats(text, replacements), changes


def show_seat_changes(args, changes):
    for name, (before, after) in changes.items():
        print(f"  {name}: {seat_config(before)} args={before['args']} -> {seat_config(after)} args={after['args']}")
        if args.extra_args is None and before['agent'] != after['agent'] and before['args'] not in ('', '-'):
            print(f"    dropped args: {before['args']}")


def project_seat_change(root, args, apply):
    path = core.inside(root, 'cowork/seats.tsv')
    with core.directory_lock(path.parent) if apply else nullcontext():
        old = core.read(path)
        new, changes = seat_changes(old, args)
        if getattr(args, 'all', False):
            other = [name for name in seat_rows(old) if name not in changes]
            if other:
                print('  Other seats: ' + ', '.join(other))
        if not changes:
            print(f'No seats match model {args.old_model}; nothing to do.')
            return False
        show_seat_changes(args, changes)
        changed = {name for name, (before, after) in changes.items() if before != after}
        if changed:
            for p in records.task_paths(root):
                _, text, values = records.load_task(root, p)
                if (values['seat'] in changed and values.get('agent', '-') == '-' and values['status'] != 'closed'
                        and (values['status'] in ('running', 'blocked') or records.state_blocked(text))):
                    print(f"  {records.task_identity(root, p)} ({values['kind']}, {values['status']}, {values['seat']}): "
                          "keeps the old model until relaunch")
        if apply and (args.action == 'set' or changed):
            task = coords.own_task(root, sync=False)
            summary = ', '.join(f"{name}: {seat_config(after)} args={shlex.quote(after['args'])}"
                                for name, (_, after) in changes.items())
            state = records.state_append(core.read(task), 'seat ' + summary)
            if old != new:
                core.write(root, path, new)
            try:
                core.write(root, task, state)
            except OSError:
                if old != new:
                    core.write(root, path, old)
                raise
        return bool(changed)


def machine_config_dir():
    return Path(os.environ.get('COWORK_CONFIG_DIR') or Path.home() / '.config/agent-co-work').expanduser().resolve()


def machine_seats(config):
    text = core.read(core.inside(config, 'seats.tsv'))
    if not seat_rows(text, machine=True):
        raise core.CWError(f'{config / "seats.tsv"}: empty machine seat table.')
    return text


def project_registry(config):
    try:
        text = core.read(core.inside(config, 'projects'))
    except FileNotFoundError:
        text = ''
    roots = {}
    for line in filter(None, text.splitlines()):
        path = Path(line)
        if not path.is_absolute():
            raise core.CWError(f'{config / "projects"}: expected an absolute project root: {line!r}')
        roots[path.resolve()] = None
    return text, list(roots)


def register_project(root):
    if os.environ.get('COWORK_NO_REGISTER') == '1' or '.tmp' in root.parts:
        return
    try:
        config = machine_config_dir()
        config.mkdir(parents=True, exist_ok=True)
        if '\n' in str(root) or '\r' in str(root):
            raise core.CWError('Cannot register a project path containing a newline.')
        with core.directory_lock(config):
            previous, roots = project_registry(config)
            if root not in roots:
                roots.append(root)
            updated = ''.join(f'{path}\n' for path in roots)
            if updated != previous:
                core.write(config, 'projects', updated)
    except OSError:
        # Installation still works on hosts without a writable machine registry.
        pass


def swap_coordinator_live(project, tid, name, *, peer):
    if tid == '-':
        return False
    try:
        info = herdr.terminal(herdr.hc('get', tid, '--json'))
    except core.CWError as exc:
        print(f'  {tid}: {exc}')
        return False
    if not peer:
        return info.get('state') == 'live' and info.get('address', tid) == tid
    if info.get('state') != 'live' or (info.get('address'), info.get('name')) != (tid, name):
        return False
    # cw start launches "env NAME=value ... agent". Read only its leading
    # assignments. A terminal's cwd may point at a worktree.
    env = info.get('env') or {}
    owner = env.get('COWORK_ROOT') if isinstance(env, dict) else None
    argv = info.get('argv') or []
    if argv[:1] in (['env'], ['/usr/bin/env']):
        for arg in argv[1:]:
            if arg.startswith('-'):
                return False
            key, sep, value = arg.partition('=')
            if not sep:
                break
            if key == 'COWORK_ROOT':
                owner = value
    return owner == str(project)


def swap_all(root, args):
    config = machine_config_dir()
    command = ['cowork/cw', 'seat', 'swap', args.old_model, args.model]
    for option, value in (('agent', args.agent), ('effort', args.effort), ('args', args.extra_args)):
        if value is not None:
            command.append(f'--{option}={value}')
    local_command = shlex.join([*command, '--apply'])
    requests = []
    # Only the calling project and machine defaults are writable here. Each
    # foreign coordinator performs its own local, guarded apply.
    with core.directory_lock(config) if args.apply and config.is_dir() else nullcontext():
        try:
            old = machine_seats(config)
        except FileNotFoundError:
            old = None
        print(f'Machine defaults: {config / "seats.tsv"}')
        if old is None:
            print('  missing (skipped); confirm machine defaults with cowork-init')
        else:
            new, changes = seat_changes(old, args, machine=True)
            show_seat_changes(args, changes)
            if not changes:
                print(f'No seats match model {args.old_model}; nothing to do.')
        # Check peers first so a bad registry entry cannot follow a local write.
        _, projects = project_registry(config)
        peers = [project for project in projects if project != root]
        for project in [*peers, root]:
            table = core.inside(project, 'cowork/seats.tsv')
            if table == core.inside(config, 'seats.tsv'):
                raise core.CWError('Machine defaults and project seats must use separate files.')
            if not table.is_file():
                print(f'{project}: missing (skipped)')
                continue
            tid, name = coords.coordinator_rows(project)['*']
            live = swap_coordinator_live(project, tid, name, peer=project != root)
            print(f'{project}: * coordinator {tid} {name} ({"live" if live else "offline or unverified"})')
            if project_seat_change(project, args, apply=args.apply and project == root) and project != root:
                requests.append((project, tid, name, live))
        if not args.apply:
            return 0
        if old is not None and new != old:
            core.write(config, 'seats.tsv', new)
    failed = False
    for project, tid, name, live in requests:
        message = f'Apply the requested seat change in {project}: {local_command}'
        if live and swap_coordinator_live(project, tid, name, peer=True):
            try:
                if coords.coordinator_rows(project)['*'] == (tid, name):
                    herdr.hc('send', tid, message, '--json')
                    print(f'Requested {tid}: {message}')
                    continue
            except (core.CWError, OSError) as exc:
                print(f'{project}: delivery unconfirmed: {exc}', file=sys.stderr)
                failed = True
        print(f'{project}: {local_command}')
    return 1 if failed else 0
