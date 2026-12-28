"""Kit provenance, installation plans, and release upgrades."""

import datetime as dt
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys

from . import core, herdr, index, records, seats


def kit_version():
    """Identify only a kit's own checkout, never an enclosing project repo."""
    directory = core.cli_dir()
    if directory.name != 'bin':
        return 'unknown -'
    kit_root = directory.parent
    if (kit_root / 'cowork').exists() or (kit_root / 'tools/publish-kit').exists():
        print('Warning: development checkout is not for deployment; use a GitHub release clone.', file=sys.stderr)
    try:
        top = core.git_run(kit_root, 'rev-parse', '--show-toplevel')
        if top.returncode or Path(top.stdout.strip()).resolve() != kit_root:
            return 'unknown -'
        dirty = core.git_run(kit_root, 'status', '--porcelain=v1', '--untracked-files=all', '--', *core.KIT_PATHS)
        if dirty.returncode == 0 and dirty.stdout:
            print('Warning: kit checkout has uncommitted changes in kit paths; version records HEAD.', file=sys.stderr)
        head = core.git_run(kit_root, 'rev-parse', '--verify', 'HEAD^{commit}')
        sha = head.stdout.strip()
        if head.returncode or not re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', sha):
            return 'unknown -'
        remote = core.git_run(kit_root, 'remote', 'get-url', 'origin')
        origin = remote.stdout.strip() if remote.returncode == 0 else '-'
    except OSError:
        return 'unknown -'
    origin = re.sub(r'^(https?://)[^/]*@', r'\1', origin, flags=re.I)
    if not origin or '\n' in origin or '\r' in origin:
        origin = '-'
    return f'{sha} {origin}'


def cwlib_contents(assets):
    contents = {}
    for module in sorted((core.cli_dir() / 'cwlib').glob('*.py')):
        if not module.name.startswith('.') and module.is_file():
            contents[f'cowork/cwlib/{module.name}'] = core.read(module)
    contents['cowork/cwlib/_assets.py'] = (
        '"""Bundled templates and skills populated by cw init."""\n'
        f'EMBEDDED = {assets!r}  # bundled assets\n')
    return contents


def stale_modules(root, contents):
    package = root / 'cowork/cwlib'
    core.inside(root, package)
    if package.is_symlink() or (package.exists() and not package.is_dir()):
        raise core.CWError('Expected a directory at cowork/cwlib.')
    if not package.exists():
        return []
    removals = []
    for child in sorted(package.iterdir()):
        core.inside(root, child)
        path = 'cowork/cwlib/' + child.name
        if path in contents and child.is_symlink():
            raise core.CWError(f'Expected a regular package file at {path}.')
        if child.name == '__pycache__':
            if child.is_dir() and not child.is_symlink():
                for entry in child.rglob('*'):
                    core.inside(root, entry)
        elif path in contents or child.suffix not in ('.py', '.pyc', '.pyo', '.pyd') or child.is_dir():
            continue
        removals.append((path, 'remove', None))
    return removals


def symlink_in_path(root, path):
    return any((root / part).is_symlink() for part in (*reversed(path.parents), path))


def retired_skill(root, base):
    folder = Path(base) / 'cowork-research'
    skill = folder / 'SKILL.md'
    if symlink_in_path(root, skill) or not (root / skill).is_file():
        return []
    actions = [(str(skill), 'remove', None)]
    if list((root / folder).iterdir()) == [root / skill]:
        actions.append((str(folder), 'rmdir', None))
    return actions


def init(root, args):
    # Git does not read symlinked ignore files; reject this destination before planning any writes.
    if (core.inside(root, 'cowork') / '.gitignore').is_symlink():
        raise core.CWError('cowork/.gitignore is a symlink; replace it with a regular file before init.')
    seat_path = core.inside(root, 'cowork/seats.tsv')
    default_seats = core.asset('templates/seats.tsv')
    default_source = 'kit template'
    if not seat_path.exists() or args.upgrade:
        try:
            default_seats = seats.machine_seats(seats.machine_config_dir())
            default_source = 'machine defaults'
        except OSError:
            pass
    for override in args.seat:
        try:
            name, config = override.split('=', 1)
            agent, model, effort, life = config.split(':')
        except ValueError as exc:
            raise core.CWError('--seat expects seat=agent:model:effort:life') from exc
        base = seats.lookup_seat(seats.seat_rows(default_seats), name)
        default_seats = seats.replace_seats(default_seats, {name: seats.updated_seat(base, agent, model, effort, life)})
    table = core.read(seat_path) if seat_path.exists() else default_seats
    rows = seats.seat_rows(table)
    if args.upgrade and rows != seats.seat_rows(default_seats):
        print(f'Note: cowork/seats.tsv differs from {default_source}; keeping installed seats.')
    heading = ('Seat table (installed; unchanged):' if seat_path.exists()
               else 'Seat table (confirm with the user before --apply):')
    print(heading + '\n' + table.rstrip())
    if seat_path.exists() and args.seat:
        raise core.CWError('Seats already exist; use cw seat set to change them.')
    assets = {f'templates/{name}': core.asset(f'templates/{name}') for name in core.BUNDLED_TEMPLATES}
    assets.update({f'skills/{s}/SKILL.md': core.asset(f'skills/{s}/SKILL.md') for s in core.SKILLS})
    addr_path = core.inside(root, 'cowork/coordinator.addr')
    address, initial = None, None
    if not addr_path.exists():
        address, initial_terminal = '* - -', '-'
        caller = os.environ.get('HC_TERMINAL_ID')
        if caller and args.apply:
            info = herdr.terminal(herdr.hc('get', caller, '--json'))
            name = info.get('name') or info.get('title') or f'{core.today()}-coordinator'
            address = f'* {caller} {name}'
            initial_terminal = f'{name} ({caller})'
            labels = info.get('labels') or {}
            herdr.rename_herdr_tab(caller, name, labels.get('herdr.space'), labels.get('herdr.tab'))
            if herdr.caller_is_agy(info):
                herdr.rename_agy_conversation(name)
        initial = records.new_text('coordinator', 'seat', '-', 'coordinator')
        initial = records.edit_header(initial, {'status': 'running', 'terminal': initial_terminal})
        initial = records.state_append(initial, f'collaboration started {dt.date.today()}; seats: ' + ', '.join(seats.seat_rows(table)))
    coordinator = core.inside(root, f'cowork/projects/_misc/{core.today()}/coordinator.md')
    fresh = not core.inside(root, 'cowork/cw').exists()
    package = cwlib_contents(assets) if fresh or args.upgrade else {}
    removals = stale_modules(root, package) if package else []
    contents = {**package, 'cowork/seats.tsv': table}
    if address is not None:
        contents['cowork/coordinator.addr'] = address + '\n'
    contents.update({
        'cowork/cw': core.read(core.cli_script()),
        'cowork/lessons/README.md': core.asset('templates/lessons-readme.md'),
        'cowork/.gitignore': assets['templates/cowork-gitignore'],
    })
    plans = None
    docs_readme = None
    skip_plans = 'Note: plans unchanged (ambiguous, non-directory, symlinked, or unreadable docs entry).'
    try:
        docs = [p for p in root.iterdir() if p.name.casefold() == 'docs']
        if not docs:
            plans = 'docs/plans'
            docs_readme = 'docs/README.md'
        elif len(docs) != 1 or docs[0].is_symlink() or not docs[0].is_dir():
            print(skip_plans)
        else:
            has_plans = any(p.name.casefold() == 'plans' for p in docs[0].iterdir())
            docs_readme = f'{docs[0].name}/README.md'
            if not has_plans:
                plans = f'{docs[0].name}/plans'
    except OSError:
        print(skip_plans)
    if docs_readme is not None:
        path = root / docs_readme
        if not path.exists() and not path.is_symlink():
            contents[docs_readme] = assets['templates/docs-readme.md']
    if plans is not None:
        if fresh and not args.upgrade:
            contents[f'{plans}/README.md'] = assets['templates/plans-index.md']
            contents[f'{plans}/brief-template.md'] = assets['templates/brief-template.md']
        else:
            print('Note: existing installation or --upgrade; no plans folder found; docs/plans/ unchanged.')
    version = kit_version()
    # A plain init must not claim that an older installation has been upgraded.
    if fresh or args.upgrade:
        contents[core.KIT_VERSION] = version + '\n'
    # On later dates, rerunning init must not create another coordinator record.
    existing_seat = any(records.header(core.read(p), p)[0].get('kind') == 'seat' for p in records.task_paths(root))
    if initial is not None and not existing_seat:
        contents[str(coordinator.relative_to(root))] = initial
        contents['cowork/projects/_misc/INDEX.md'] = index.project_index(root, '_misc', [(coordinator, initial)])
    overview_path = core.inside(root, 'cowork/README.md')
    if not overview_path.exists():
        contents['cowork/README.md'] = index.overview(root, address, (coordinator, initial) if initial is not None and not existing_seat else None)
    else:
        contents['cowork/README.md'] = core.read(overview_path)
    for base in ('.claude/skills', '.agents/skills'):
        if args.upgrade:
            removals.extend(retired_skill(root, base))
        for s in core.SKILLS:
            contents[f'{base}/{s}/SKILL.md'] = assets[f'skills/{s}/SKILL.md']
    actions = []
    ignore = core.inside(root, '.gitignore')
    old_ignore = core.read(ignore) if ignore.exists() else ''
    new_ignore = old_ignore
    ignore_entries = {line.rstrip() for line in old_ignore.splitlines()}
    missing = [entry for entry in ('/cowork/', '/output/', '/.scratch/', '/.tmp/', '/.worktrees/')
               if entry not in ignore_entries and entry[1:] not in ignore_entries]
    if missing and fresh and not args.upgrade:
        newline = '\r\n' if '\r\n' in old_ignore else '\n'
        new_ignore += (newline if old_ignore and not old_ignore.endswith('\n') else '') + newline.join(missing) + newline
        print('.gitignore: add ' + ', '.join(missing))
    elif missing:
        print('Note: existing installation or --upgrade; .gitignore unchanged; missing defaults: ' + ', '.join(missing))
    actions.append(('.gitignore', 'unchanged' if old_ignore == new_ignore else 'append' if ignore.exists() else 'create', new_ignore))
    for path, content in contents.items():
        p = core.inside(root, path)
        # Git accepts ignore rules that are not valid UTF-8.
        bytewise = path == 'cowork/.gitignore'
        old = (p.read_bytes() if bytewise else core.read(p)) if p.exists() else None
        expected = content.encode('utf-8') if bytewise else content
        upgrade = (path == core.KIT_VERSION or args.upgrade and
                   (path in ('cowork/cw', 'cowork/.gitignore') or
                    path.startswith(('cowork/cwlib/', '.claude/skills/', '.agents/skills/'))))
        action = 'create' if old is None else 'replace' if upgrade and old != expected else 'unchanged'
        actions.append((path, action, content))
    p = core.inside(root, 'AGENTS.md')
    old = core.read(p) if p.exists() else ''
    block = core.render('agents-block.md', date=dt.date.today()).rstrip('\n')
    matches = list(re.finditer(r'<!-- agent-co-work:begin v\d+ -->', old))
    if matches or core.END in old:
        if len(matches) != 1 or old.count(core.END) != 1 or old.index(core.END) < matches[0].end():
            raise core.CWError('Malformed or duplicate agent-co-work markers in AGENTS.md.')
        a, b = matches[0].start(), old.index(core.END)
        if args.upgrade:
            date_match = re.search(r'started (\d{4}-\d{2}-\d{2})', old[a:b])
            if date_match:
                block = core.render('agents-block.md', date=date_match[1]).rstrip('\n')
            replacement = block[:block.index(core.END)]
            new = old[:a] + replacement + old[b:]
        else:
            new = old
    else:
        new = old + ('\n' if old and not old.endswith('\n') else '') + ('\n' if old else '') + block + '\n'
    actions.append(('AGENTS.md', 'unchanged' if old == new else 'create' if not p.exists() else 'replace' if matches else 'append', new))
    for path in core.POINTER_FILES:
        p = core.inside(root, path)
        old = core.read(p) if p.exists() else ''
        new = old if '@AGENTS.md' in old else old + ('\n' if old and not old.endswith('\n') else '') + '@AGENTS.md\n'
        actions.append((path, 'unchanged' if old == new else 'append' if p.exists() else 'create', new))
    if args.upgrade:
        actions.extend(removals)
    destinations = {}
    for path, action, content in actions:
        resolved = core.inside(root, path)
        if resolved in destinations:
            raise core.CWError(f'Init destinations {destinations[resolved]} and {path} alias the same file; use separate files before init.')
        destinations[resolved] = path
    for path, action, content in actions:
        if path == core.KIT_VERSION and action != 'unchanged':
            p = core.inside(root, path)
            old = core.read(p).split() if p.exists() else []
            previous = old[0] if old else 'unknown'
            print(f'kit: to {version.split()[0]}' if fresh else f'kit: from {previous} to {version.split()[0]}')
        print(f'{path}: {action}')
    changed = [(p, a, c) for p, a, c in actions if a != 'unchanged']
    if not changed:
        print('nothing to do')
    elif args.apply:
        # Install the package before switching entry points; remove retired modules last.
        for path, action, content in sorted(changed, key=lambda item: item[0] not in package):
            if action == 'rmdir' or (action == 'remove' and path.endswith('/SKILL.md')):
                if symlink_in_path(root, Path(path)):
                    raise core.CWError(f'Retired skill changed during upgrade: {path}')
                if action == 'rmdir':
                    (root / path).rmdir()
                else:
                    (root / path).unlink()
            elif action == 'remove':
                core.inside(root, path)
                target = root / path
                if target.is_dir() and not target.is_symlink():
                    shutil.rmtree(target)
                else:
                    target.unlink()
            else:
                core.write(root, path, content, executable=path == 'cowork/cw')
    else:
        print('Plan only. Confirm the upgrade plan, then rerun with --apply.' if args.upgrade else
              'Plan only. Confirm the seats, then rerun with --apply.')
    if args.apply:
        seats.register_project(root)


def upgrade(root, args):
    """Serialize access to a shared release clone for each plan or apply."""
    kit = Path(args.kit).expanduser().resolve()

    def check_release_files():
        for name in ('bin/cw', 'bin/cwlib/__init__.py'):
            if not (kit / name).is_file():
                raise core.CWError(f'Release clone is missing {kit / name}.')

    top = core.git_run(kit, 'rev-parse', '--show-toplevel')
    if top.returncode or Path(top.stdout.strip()).resolve() != kit:
        check_release_files()  # Preserve the missing-file diagnostic for invalid clones.
        raise core.CWError('Upgrade kit must be a git repository root.')
    git_dir = core.git_run(kit, 'rev-parse', '--absolute-git-dir')
    if git_dir.returncode:
        raise core.CWError('Cannot determine the release clone git directory.')
    # The directory itself is the guard, so no lock file dirties the clone.
    # Hold it during validation and until the release CLI has finished reading its assets.
    with core.directory_lock(Path(git_dir.stdout.rstrip('\n')),
                             on_wait=lambda: print(f'Waiting for another upgrade of {kit}.', flush=True)):
        check_release_files()
        if (kit / 'cowork').exists() or (kit / 'tools/publish-kit').exists():
            raise core.CWError('Upgrade refuses a development checkout; use a release clone.')
        dirty = core.git_run(kit, 'status', '--porcelain=v1', '--untracked-files=all')
        if dirty.returncode or dirty.stdout:
            raise core.CWError('Upgrade requires a clean release clone, including untracked files.')
        for name in ('cowork/cw', 'cowork/cwlib/__init__.py', 'cowork/seats.tsv'):
            if not core.inside(root, name).is_file():
                raise core.CWError(f'Installed project is missing {root / name}.')
        if not args.apply:
            pulled = core.git_run(kit, 'pull', '--ff-only')
            if pulled.returncode:
                pulled = core.git_run(kit, 'pull', '--ff-only')
            if pulled.returncode:
                fallback = shlex.join([sys.executable, str(kit / 'bin/cw'), '--root', str(root), 'init', '--upgrade'])
                raise core.CWError('Upgrade pull --ff-only failed after one retry: '
                              + (pulled.stderr.strip() or pulled.stdout.strip())
                              + f'\nAnother project may be upgrading from the same clone (wait and retry), or a sandbox may block network access and writes under {kit}/.git (rerun outside it).'
                              + f'\nManual fallback (review the existing clone first): {fallback}; '
                              + f'after confirming its plan: {fallback} --apply')
        head = core.git_run(kit, 'rev-parse', '--verify', 'HEAD^{commit}')
        if head.returncode:
            raise core.CWError('Upgrade kit has no HEAD commit.')
        print('Upgrade kit: ' + head.stdout.strip(), flush=True)
        command = [sys.executable, str(kit / 'bin/cw'), '--root', str(root), 'init', '--upgrade']
        if args.apply:
            command.append('--apply')
        result = subprocess.run(command)
    if result.returncode or not args.apply:
        return result.returncode
    return subprocess.run([sys.executable, str(core.inside(root, 'cowork/cw')),
                           '--root', str(root), 'lint']).returncode
