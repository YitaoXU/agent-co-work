"""Coordinator handover, adoption, and context packs."""

import os
from pathlib import Path
import re
import sys
import time
from urllib.parse import unquote, urlsplit

from . import coords, core, git, herdr, launch, monitor, records, report, seats, status, watch


def held_rows(rows, tid, project=None):
    return {key: row for key, row in rows.items()
            if tid != '-' and row[0] == tid and (project is None or project == key)}


def outgoing_record(root, rows, caller, reference, choice='--from RECORD'):
    paths = records.task_paths(root)
    if reference:
        probe = root / f'cowork/projects/_misc/{core.today()}/coordinator.md'
        path = records.resolve_task(root, probe, reference, paths)
        paths = [path] if path else []
    candidates = []
    for path in paths:
        record = records.load_task(root, path)
        values = record[2]
        if (records.is_coordinator_seat(values)
                and values['status'] != 'closed' and held_rows(rows, records.task_terminal(values))):
            candidates.append(record)
    if not reference and held_rows(rows, caller):
        candidates = [record for record in candidates if records.task_terminal(record[2]) == caller]
    if len(candidates) != 1:
        if candidates:
            names = ', '.join(str(record[0].relative_to(root)) for record in candidates)
            raise core.CWError(f'Ambiguous outgoing coordinator. Choose {choice}: {names}')
        raise core.CWError('No non-closed coordinator seat holding rows matches ' + (reference or 'the address table') + '.')
    return candidates[0]


def direction_docs(root, readme, direction):
    """Resolve Direction links from the README and backticked paths from the root first."""
    pattern = (r'\[[^\]\n]*\]\(\s*(<[^>\n]+>|[^\s)]+)'
               r'(?:\s+["\'][^\n]*?["\'])?\s*\)|`([^`\n]+)`')
    docs, seen = [], set()
    for match in re.finditer(pattern, direction):
        target = (match[1].strip('<>') if match[1] else match[2]).strip()
        if re.match(r'(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//)', target):
            continue
        url = urlsplit(target)
        if not url.path:
            continue
        local = unquote(url.path)
        path = (readme.parent / local).resolve()
        if not match[1]:
            rooted = (root / local).resolve()
            if rooted.exists():
                path = rooted
        exists = path.is_file()
        # Inline code also contains commands and names; require a file or path syntax.
        if path.is_dir() or (not match[1] and not exists and not ('/' in local or Path(local).suffix)):
            continue
        if path in seen:
            continue
        seen.add(path)
        label = str(path.relative_to(root)) if path.is_relative_to(root) else str(path)
        docs.append(label if exists else f'{label} (missing)')
    return docs


def active_plans(body):
    """Collect active rows in README order, using the table's Status column."""
    rows = []
    status_column = None
    previous = []
    for line in records.section(body, 'Plan').splitlines():
        if '|' not in line:
            status_column = None
            previous = []
            continue
        row = line.strip().removeprefix('|').removesuffix('|')
        cells = [cell.strip() for cell in re.split(r'(?<!\\)\|', row)]
        if all(re.fullmatch(r':?-+:?', cell) for cell in cells):
            if len(previous) == len(cells) and 'Status' in previous:
                status_column = previous.index('Status')
            previous = []
            continue
        if status_column is None:
            previous = cells
            continue
        if len(cells) <= status_column:
            continue
        state = cells[status_column].strip('*_').strip().casefold()
        if state.startswith(('closed', 'superseded')):
            continue
        rows.append(line)
    return rows


def status_excerpt(root):
    """Use actual directory entries even on case-insensitive filesystems."""
    limit = 1536
    try:
        names = os.listdir(root)
        for name in ('docs', 'Docs'):
            folder = root / name
            if name not in names or folder.is_symlink() or not folder.is_dir():
                continue
            path = folder / 'STATUS.md'
            if path.name not in os.listdir(folder) or path.is_symlink() or not path.is_file():
                continue
            with path.open('rb') as stream:
                data = stream.read(limit + 1)
            lines = data[:limit].decode('utf-8', errors='ignore').splitlines()
            if not any(line.strip() for line in lines[:25]):
                continue
            excerpt = [f'Status doc ({path.relative_to(root)}):', *lines[:25]]
            if len(data) > limit or len(lines) > 25:
                excerpt.append('... (truncated)')
            return excerpt
    except OSError:
        pass  # Optional context must not prevent the rest of the pack.
    return []


def without_generated_fields(contents):
    return re.sub(r'^- (?:(?:Read outgoing coordinator record|Launch prompt):[^\n]*|'
                  rf'Reason: (?:context|tokens|adopt|project {core.TASK_RE.pattern}))(?:\r?\n|\Z)',
                  '', contents, flags=re.M)


def summary_lines(text):
    body = without_generated_fields(records.section(text, 'Handover'))
    for line in body.splitlines():
        content = line.strip()
        if not content or re.fullmatch(r'[-*+](?:\s+(?:[^:]+:\s*)?-?)?', content):
            continue
        yield content


def has_handover_summary(text):
    return any(summary_lines(text))


def handover_pack(root, outgoing, rows, screen_lines=40):
    path, text, values = outgoing
    print('Rows:')
    print(coords.coordinator_text(rows), end='')
    print(f'\nOutgoing: {path.relative_to(root)}')
    # Wrapped prose continues the current item. Keep the separate launch gate unchanged.
    count = 0
    for line in summary_lines(text):
        if not count or re.match(r'(?:[-*+]|\d+[.)])\s+|(?:Now|Active|Open decisions|Next & guardrails):', line, re.I):
            count += 1
        if count == 2:
            break
    if count < 2:
        reason = 'single item' if count else 'missing'
        print(f'! Handover summary unverified ({reason}). Verify authority and pending replies before acting.')
    # Match the entire sections, including blank lines and Markdown indentation.
    for heading in ('State', 'Handover'):
        match = re.search(rf'^## {heading}[ \t]*\r?\n.*?(?=^## |\Z)', text, re.M | re.S)
        contents = match[0] if match else f'## {heading}\n'
        if heading == 'Handover':
            contents = without_generated_fields(contents)
        print(contents, end='')
    print('\nBoard:')
    try:
        board = status.collect_status(root, for_handover=True)
    except (core.CWError, OSError) as exc:
        print(f'Board unavailable: {exc}')
    else:
        for title, lines in board.items():
            print(f'{title}:', *(lines or ['-']), sep='\n')
    monitored = monitor.lines(root)
    if monitored:
        print('\nMonitors:', *monitored, sep='\n')
    excerpt = status_excerpt(root)
    if excerpt:
        print(*excerpt, sep='\n')
    print('\nProjects:')
    for project in coords.covered_projects(root, rows):
        readme = records.project_path(root, project)
        print(project)
        if not readme.is_file():
            print('Project README unavailable.')
            continue
        body = core.read(readme)
        direction = records.section(body, 'Direction').rstrip()
        print('Direction:', direction or '-', sep='\n')
        docs = direction_docs(root, readme, direction)
        if docs:
            print('Must read:', ', '.join(docs))
        plans = active_plans(body)
        if plans:
            print('Active plans:', *plans[:8], sep='\n')
        decisions = [line for line in records.section(body, 'Decisions').splitlines() if line.strip()]
        print('Decisions:', *(decisions[-3:] or ['-']), sep='\n')
        if len(plans) > 8:
            print(f'! {len(plans) - 8} active plan rows omitted. See {readme.relative_to(root)}#plan')
        if len(decisions) > 3:
            print(f'! {len(decisions) - 3} decision lines omitted. See {readme.relative_to(root)}#decisions')
    print('\nGit:')
    git.print_handover_git(root)
    if not screen_lines:
        return
    tid = records.task_terminal(values)
    print(f'\nScreen: {tid}')
    if not os.environ.get('HC_TERMINAL_ID'):
        print('Herdr unavailable.')
        return
    try:
        info = herdr.terminal(herdr.hc('get', tid, '--json'))
        if info.get('state') == 'live':
            screen = herdr.hc('read', '--lines', str(screen_lines), tid, raw=True)
            print('\n'.join(screen.splitlines()[-screen_lines:]))
        else:
            print(f'Terminal state: {info.get("state", "unknown")}.')
    except core.CWError as exc:
        print(f'Screen unavailable: {exc}')


def successor_record(root, outgoing, held, target, reason, live, adopt_project=None):
    path, _, values = outgoing
    projects = [key for key in held if key != '*']
    destination = projects[0] if len(projects) == 1 else '-'
    name = coords.choose_name(root, 'coordinator', live, reserve_file=True)
    task = name[9:]
    successor = records.new_task_path(root, task, project=destination, kind='seat')
    scope = reason if reason.startswith('project ') else 'all'
    if adopt_project:
        scope = f'project {adopt_project}'
    new = records.new_text(task, 'seat', values['task'], target, destination, handover=scope)
    body = f'- Read outgoing coordinator record: {path.relative_to(root)}\n- Reason: {reason}\n'
    return successor, records.replace_section(new, 'Handover', body), name


def transfer_project(values, text, *, replay=False):
    """Only an explicit all-row intent may select every row of the parent."""
    scope = values.get('handover')
    if scope is None:
        # Count possible fields liberally, then accept only the exact generated syntax.
        headings = [line for line in text.splitlines() if re.fullmatch(r'\s*##\s+Handover\s*', line, re.I)]
        reasons = [line for line in records.section(text, 'Handover').splitlines()
                   if re.match(r'\s*(?:[-*+]\s*)?Reason\s*:', line, re.I)]
        if replay and not reasons and len(headings) <= 1:
            return None  # A compacted legacy summary can only display existing ownership.
        if (len(headings) != 1 or len(reasons) != 1
                or not re.fullmatch(rf'- Reason: (?:context|tokens|adopt|project {core.TASK_RE.pattern})', reasons[0])):
            raise core.CWError('Missing or ambiguous handover scope; check the successor header and - Reason: line.')
        scope = reasons[0].removeprefix('- Reason: ')
    return scope.split()[1] if scope.startswith('project ') else None


def successor_rows(rows, outgoing, caller, text, values):
    """Return parent rows for transfer or existing successor rows for read-only replay."""
    if not records.is_coordinator_seat(values) or values.get('parent') != outgoing[2]['task']:
        raise core.CWError('Handover successor or parent changed; inspect the successor record.')
    bound = records.task_terminal(values)
    if bound not in ('-', caller):
        raise core.CWError(f'Handover successor is bound to another terminal ({bound}).')
    owned = held_rows(rows, bound)
    accepted = any(line.startswith('- HANDOVER acceptance ') for heading in ('Receipts', 'State')
                   for line in records.section(text, heading).splitlines())
    # A bound legacy adopt was created as part of the transfer, never as a pending launch.
    adopted = (bound != '-' and 'handover' not in values
               and '- Reason: adopt' in records.section(text, 'Handover').splitlines())
    if accepted or owned or adopted:
        project = transfer_project(values, text, replay=True)
        matching = held_rows(owned, bound, project)
        if not matching:
            raise core.CWError('Accepted successor holds no matching rows. Inspect the record and coordinator.addr.')
        return {}, matching
    if values['status'] == 'closed':
        raise core.CWError('Cannot transfer coordinator rows to a closed successor.')
    held = held_rows(rows, records.task_terminal(outgoing[2]), transfer_project(values, text))
    if not held:
        raise core.CWError('Parent no longer holds the requested coordinator rows.')
    return held, {}


def finish_notification(text, pending, line, outcome):
    """Replace the provisional marker with one numbered outcome, preserving concurrent edits."""
    body = records.section(text, 'Receipts')
    marker = re.search(rf'^- {re.escape(pending)}\r?$\n?', body, re.M)
    if not marker:
        raise core.CWError('Handover notification marker changed; inspect the successor record.')
    text = records.replace_section(text, 'Receipts', body[:marker.start()] + body[marker.end():])
    return records.receipt_append(text, line, outcome)


def check_adopt_source(previous, deadline):
    try:
        old = herdr.terminal(herdr.hc('get', previous, '--json', deadline=deadline))
    except core.HCError as exc:
        if exc.error.get('kind') == 'not_found':
            return
        raise
    if old.get('state') == 'live' and (old.get('status') or {}).get('state') == 'working':
        raise core.CWError('The outgoing coordinator is working; ask the user to stop it first.')


def require_unassigned(root, caller, operation):
    for record in records.task_paths(root):
        values = records.load_task(root, record)[2]
        if values['status'] != 'closed' and records.task_terminal(values) == caller:
            raise core.CWError(f'{operation} needs a fresh terminal. The caller is assigned to {record.relative_to(root)}.')


def rename_caller(caller, name, info):
    labels = info.get('labels') or {}
    herdr.rename_herdr_tab(caller, name, labels.get('herdr.space'), labels.get('herdr.tab'))
    if herdr.caller_is_agy(info):
        herdr.rename_agy_conversation(name)


def commit_assignment(root, path, original, updated, rows, previous, caller):
    """Called under the table lock. Replacement commits before staging cleanup."""
    updated = coords.with_session(path, updated)
    address = 'cowork/coordinator.addr'
    committed = set()
    try:
        core.write(root, path, updated, on_commit=lambda: committed.add(path))
        if rows is not None:
            core.write(root, address, coords.coordinator_text(rows), on_commit=lambda: committed.add(address))
    except Exception as exc:
        if path not in committed:
            raise
        if rows is None or address in committed:
            raise core.CWError(f'Assignment {previous} -> {caller} committed; cleanup failed: {exc}') from exc
        try:
            if original is None:
                path.unlink()  # Adopt created this successor.
            else:
                core.write(root, path, original)
        except Exception as rollback:
            raise core.CWError(f'{exc}; rollback failed: {rollback}. Inspect {path} and {address} '
                               f'for {previous} -> {caller}.') from rollback
        raise


def rebind_source(root, rows, taskfile, caller):
    if held_rows(rows, caller):
        raise core.CWError('Rebind needs a terminal that does not already hold coordinator rows.')
    if taskfile is None:
        record = outgoing_record(root, rows, None, None, choice='cowork/cw rebind <taskfile>')
    else:
        records.task_identity(root, taskfile)
        record = records.load_task(root, taskfile)
    values = record[2]
    coordinator = records.is_coordinator_seat(values)
    chat = values['kind'] == 'step' and values.get('seat') in core.CHAT_SEATS
    if values['status'] == 'closed' or not (coordinator or chat):
        raise core.CWError('Rebind requires a non-closed coordinator seat or discussion/research step.')
    if os.environ.get('COWORK_SEAT') not in (None, '', values['seat']):
        raise core.CWError('Conflicting COWORK_SEAT; unset COWORK_SEAT in the resumed shell.')
    previous = records.task_terminal(values)
    terminal = values.get('terminal', '-')
    named = re.fullmatch(rf'(.+) \({core.TID_RE}\)', terminal)
    if (not re.fullmatch(core.TID_RE, previous) or previous == caller
            or (terminal != previous and (not named or re.search(rf'\({core.TID_RE}\)', named[1])))):
        raise core.CWError('Rebind requires a single valid old terminal ID different from the caller.')
    held = held_rows(rows, previous)
    if coordinator != bool(held):
        raise core.CWError('A coordinator must still hold rows; a chat step must hold none.')
    return record, previous, held, named[1] if named else None


def rebind(root, args):
    caller = os.environ.get('HC_TERMINAL_ID', '')
    if not re.fullmatch(core.TID_RE, caller):
        raise core.CWError('Rebind needs a valid HC_TERMINAL_ID from the resumed terminal.')
    if os.environ.get('COWORK_TASK'):
        raise core.CWError('Stale launch environment; unset COWORK_TASK in the resumed shell before running cowork/cw rebind.')
    (path, _, pinned), previous, _, _ = rebind_source(root, coords.coordinator_rows(root), args.taskfile, caller)
    deadline = time.monotonic() + core.STARTUP_TIMEOUT
    info = herdr.terminal(herdr.hc('get', caller, '--json', deadline=deadline))
    if info.get('state') != 'live' or info.get('address', caller) != caller:
        raise core.CWError(f'Cannot verify live caller {caller}.')
    try:
        old = herdr.terminal(herdr.hc('get', previous, '--json', deadline=deadline))
    except core.HCError as exc:
        if exc.error.get('kind') != 'not_found':
            raise
    else:
        if old.get('state') != 'finished' or old.get('address') != previous:
            hint = (' Use cowork/cw handover adopt for a live idle coordinator.'
                    if old.get('state') == 'live' and records.is_coordinator_seat(pinned) else '')
            raise core.CWError(f'Cannot verify that {previous} exited.{hint}')

    # Serialize caller assignment with adopt, shutdown with close, and edits with report.
    with coords.coordinator_table_lock(root), monitor.task_lock(root, path), core.directory_lock(root / 'cowork'):
        rows = coords.coordinator_rows(root)
        (current, text, values), tid, held, prefix = rebind_source(root, rows, args.taskfile, caller)
        if (current, values['seat'], tid) != (path, pinned['seat'], previous):
            raise core.CWError('Rebind source changed during inspection; check the current record.')
        require_unassigned(root, caller, 'Rebind')
        name = prefix or info.get('name') or records.task_identity(root, path).replace('/', '-')
        updated = records.edit_header(text, {'terminal': f'{name} ({caller})'}, path)
        if records.task_terminal(records.header(updated, path)[0]) != caller:
            raise core.CWError('Cannot represent the resumed terminal name in this record.')
        updated = records.state_append(updated, f'{monitor.timestamp(time.time())}: TERMINAL rebind {previous} -> {caller}')
        rows.update(dict.fromkeys(held, (caller, name)))
        commit_assignment(root, path, text, updated, rows if held else None, previous, caller)

    print(f'Rebound {path.relative_to(root)}: {previous} -> {caller}')
    rename_caller(caller, name, info)
    try:
        for _, data in monitor.entries(root):
            if data.get('target') == previous and (data.get('until') is None or time.time() < data['until']):
                print(f'Warning: monitor for {data["taskfile"]} still targets {previous}; review --target.', file=sys.stderr)
    except (core.CWError, OSError, KeyError, ValueError) as exc:
        print(f'Warning: could not check monitor overrides for {previous}: {exc}', file=sys.stderr)


def accept_handover(root, args, caller, outgoing, scope, successor=None):
    """Pin the source before locking. Check ownership, reserve the record and transfer together."""
    previous = records.task_terminal(outgoing[2])
    adopting = successor is None
    skipped = adopting or not getattr(args, 'notify', False)
    deadline = time.monotonic() + core.STARTUP_TIMEOUT
    with coords.coordinator_table_lock(root) as rows:
        if adopting:
            held = held_rows(rows, previous, scope)
            if held_rows(rows, caller):
                raise core.CWError('Adopt needs a fresh terminal that does not already hold coordinator rows.')
            if not held:
                raise core.CWError('Parent no longer holds the requested coordinator rows.')
            require_unassigned(root, caller, 'Adopt')
            check_adopt_source(previous, deadline)
            live = herdr.terminals(herdr.hc('ls', '--json', deadline=deadline))
            seat = args.seat or outgoing[2]['seat']
            path, text, _ = successor_record(root, outgoing, held, seat, 'adopt', live, adopt_project=scope)
        else:
            path, text, values = records.load_task(root, successor)
            held, handover_rows = successor_rows(rows, outgoing, caller, text, values)
        if held:
            info = herdr.terminal(herdr.hc('get', caller, '--json', deadline=deadline))
            name = info.get('name') or info.get('title') or records.task_identity(root, path).replace('/', '-')
            # Never hold the record-write lock during hc. Use the latest bytes for both commit and rollback.
            with core.directory_lock(root / 'cowork'):
                if adopting:
                    require_unassigned(root, caller, 'Adopt')
                    if path.exists():
                        raise core.CWError('Adopt successor already exists; inspect the record.')
                else:
                    _, text, fresh = records.load_task(root, path)
                    if fresh != values or successor_rows(rows, outgoing, caller, text, fresh)[0] != held:
                        raise core.CWError('Handover successor changed during inspection; inspect the record.')
                updated = records.edit_header(text, {'terminal': f'{name} ({caller})', 'status': 'running'}, path)
                conclusion = f'Coordinator handover accepted; {path}'
                if skipped:
                    line = f'HANDOVER acceptance to {previous} (skipped): {conclusion} [no-notify]'
                    updated = records.receipt_append(updated, line, 'skipped')
                else:
                    pending = f'HANDOVER acceptance to {previous} (pending): {conclusion}'
                    receipts = records.section(updated, 'Receipts').rstrip()
                    updated = records.replace_section(updated, 'Receipts', f'{receipts}\n- {pending}\n\n')
                handover_rows = dict.fromkeys(held, (caller, name))
                rows.update(handover_rows)
                commit_assignment(root, path, None if adopting else text, updated, rows, previous, caller)

    delivered = True
    if held:
        print(f'Accepted coordinator rows {", ".join(held)}: {caller} {name}')
        rename_caller(caller, name, info)
        if not skipped:
            message = f'[{path.stem}] {conclusion}'
            delivered, detail = report.send_report(previous, message, deadline=deadline)
            outcome = 'delivered' if delivered else 'undelivered'
            line = f'HANDOVER acceptance to {previous} ({outcome}): {conclusion}'
            if detail:
                line += f' [{" ".join(detail.split())}]'
            records.update_task(root, path, lambda current: finish_notification(current, pending, line, outcome))
            if not delivered:
                print(f'Relay to previous coordinator: {message}')
    if adopting:
        print("Closing the old coordinator terminal requires the user's consent.")
    try:
        screen_lines = 0 if not adopting and has_handover_summary(outgoing[1]) else 40
        handover_pack(root, outgoing, handover_rows, screen_lines=screen_lines)
    except (core.CWError, OSError) as exc:
        print(f'Accepted coordinator rows; handover pack incomplete: {exc}', file=sys.stderr)
    return 0 if delivered else 1


def handover(root, args):
    reason = args.reason
    project = getattr(args, 'project', None)
    reference = getattr(args, 'outgoing', None)
    scope = getattr(args, 'adopt_project', None)
    if not args.accept:
        if getattr(args, 'notify', False):
            raise core.CWError('--notify requires --accept.')
        if getattr(args, 'no_notify', False):
            raise core.CWError('--no-notify requires --accept.')
    if args.accept and (reason or project):
        raise core.CWError('Use either a handover reason or --accept.')
    if reference and reason not in ('pack', 'adopt'):
        raise core.CWError('--from requires handover pack or adopt.')
    if (scope or getattr(args, 'seat', None)) and reason != 'adopt':
        raise core.CWError('--project and --seat require handover adopt.')
    if (reason == 'project') != bool(project):
        raise core.CWError('Only handover project takes a positional project name.')
    caller = os.environ.get('HC_TERMINAL_ID')
    rows = coords.coordinator_rows(root)
    if reason == 'pack':
        outgoing = outgoing_record(root, rows, caller, reference)
        handover_pack(root, outgoing, held_rows(rows, records.task_terminal(outgoing[2])))
        return 0
    if not caller:
        raise core.CWError('Handover needs HC_TERMINAL_ID; use the current Herdr coordinator.')
    if reason == 'adopt':
        if not re.fullmatch(core.TID_RE, caller) or held_rows(rows, caller) or os.environ.get('COWORK_TASK'):
            raise core.CWError('Adopt needs a fresh terminal that does not already hold coordinator rows or a task.')
        if scope:
            records.validate_project(root, scope)
        outgoing = outgoing_record(root, rows, caller, reference)
        return accept_handover(root, args, caller, outgoing, scope)
    if not args.accept:
        coords.guard_coordinator_identity(root)
    current = records.load_task(root, coords.own_task(root, sync=False))
    p, text, values = current
    if not records.is_coordinator_seat(values):
        raise core.CWError('Only a coordinator seat may hand over or accept.')
    if args.accept:
        body = records.section(text, 'Handover')
        # The saved path disambiguates coordinator names reused on another day.
        source = re.search(r'^- Read outgoing coordinator record: (.+)$', body, re.M)
        parent_ref = values['parent']
        if source and core.inside(root, source[1].strip()).is_file():
            parent_ref = source[1].strip()
        parent = records.resolve_task(root, p, parent_ref) if values['parent'] != '-' else None
        if parent is None:
            raise core.CWError('Handover acceptance requires a parent coordinator seat.')
        outgoing = records.load_task(root, parent)
        parent_values = outgoing[2]
        if (not records.is_coordinator_seat(parent_values)
                or parent_values['task'] != values['parent']):
            raise core.CWError('Handover parent must be a coordinator seat matching the parent header.')
        if records.task_terminal(parent_values) == '-':
            raise core.CWError('Handover parent has no terminal.')
        return accept_handover(root, args, caller, outgoing, None, p)
    if not reason:
        raise core.CWError('Choose handover context|tokens, project <name>, pack, adopt, or --accept.')
    held = held_rows(rows, caller, project)
    if not held or records.task_terminal(values) != caller:
        raise core.CWError('Only the current outgoing coordinator can initiate handover for its rows.')
    if not has_handover_summary(text) and not records.recent_work_state(text, 1):
        raise core.CWError('Write the outgoing session summary in ## Handover or update ## State before handing over.')
    if project:
        records.validate_project(root, project)
    target = (('coordinator-alt' if values['seat'] == 'coordinator' else 'coordinator')
              if reason == 'tokens' else values['seat'])
    deadline, approved = time.monotonic() + core.STARTUP_TIMEOUT, set()
    info = herdr.terminal(herdr.hc('get', caller, '--json', deadline=deadline))
    live = herdr.terminals(herdr.hc('ls', '--json', deadline=deadline))
    reason += ' ' + project if project else ''
    with coords.coordinator_table_lock(root) as rows:
        if held != held_rows(rows, caller, project):
            raise core.CWError('Outgoing coordinator rows changed before launch.')
        successor, new, name = successor_record(root, current, held, target, reason, live)
        sv = records.header(new, successor)[0]
        prompt = core.render('handover-prompt.txt', seat=target, task=sv['task'], name=name, taskfile=successor,
                        previous=p, reason=reason).strip()
        if '\n' in prompt or '\r' in prompt:
            raise core.CWError('Handover launch prompt must be one line.')
        new = records.replace_section(new, 'Handover', records.section(new, 'Handover').rstrip() + f'\n- Launch prompt: {prompt}\n')
        commands = launch.launch_plan(root, successor, sv, seats.get_seat(root, target), name, prompt, info, handover=True)
        core.write(root, successor, new)
    print(prompt, flush=True)
    addr_path = core.inside(root, 'cowork/coordinator.addr')
    acceptance = (addr_path, held)
    with watch.watch_lease(watch.startup_marker(root, name), 'Handover launch already in progress.'):
        tid = launch.launch_task(commands, root, successor, name, seats.get_seat(root, target)['agent'], deadline,
                          approved=approved, accept_path=acceptance, prompt=prompt)
        try:
            launch.wait_ready(tid, root, seats.get_seat(root, target)['agent'], deadline, approved, accept_path=acceptance)
        except core.Blocked:
            core.write(root, successor, records.edit_header(core.read(successor), {'status': 'blocked'}, successor))
            raise
    print(f'Handover accepted: {core.read(addr_path).strip()}')
