"""Coordinator addresses, task ownership, and terminal names."""

from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re

from . import core, herdr, records

_AGY_SELF_SYNCED = False


def coordinator_rows(root, text=None):
    """Parse the address table once for routing, identity and handover."""
    text = core.read(core.inside(root, 'cowork/coordinator.addr')) if text is None else text
    rows = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        fields = line.split(maxsplit=2)
        if len(fields) != 3:
            raise core.CWError('Invalid coordinator address table; expected <project|*> <t-id> <name>.')
        project, tid, name = fields
        if project != '*':
            records.task_name(project, 'Project')
        if project in rows or (tid != '-' and not re.fullmatch(core.TID_RE, tid)):
            raise core.CWError(f'Invalid or duplicate coordinator row: {line}')
        rows[project] = (tid, name)
    if '*' not in rows:
        raise core.CWError('Coordinator address table requires a * row.')
    return rows


def coordinator_text(rows):
    return ''.join(f'{project} {tid} {name}\n' for project, (tid, name) in rows.items())


@contextmanager
def coordinator_table_lock(root):
    with core.inside(root, 'cowork/.coordinator.flock').open('a') as guard:
        fcntl.flock(guard, fcntl.LOCK_EX)
        yield coordinator_rows(root)


def update_coordinator_rows(root, change):
    """Serialize distinct project handovers without dropping another row update."""
    with coordinator_table_lock(root) as rows:
        result = change(rows)
        core.write(root, 'cowork/coordinator.addr', coordinator_text(rows))
        return result


def coordinator_address(root, sender):
    rows = coordinator_rows(root)
    return rows.get(records.resolved_project(root, sender), rows['*'])


def covered_projects(root, held):
    """Include projects routed to * only when no explicit address overrides it."""
    projects = [key for key in held if key != '*']
    if '*' in held:
        rows = coordinator_rows(root)
        projects.extend(sorted(p.parent.name for p in (root / 'cowork/projects').glob('*/README.md')
                               if p.parent.name not in rows and p.parent.name not in held
                               and (p.parent.name == '_misc' or core.TASK_RE.fullmatch(p.parent.name))))
    return projects


def guard_coordinator_identity(root):
    caller = os.environ.get('HC_TERMINAL_ID')
    if not caller or os.environ.get('COWORK_TASK'):
        return
    addresses = {row[0] for row in coordinator_rows(root).values()} - {'-'}
    if addresses and caller not in addresses:
        expected = ', '.join(sorted(addresses))
        raise core.CWError(f'HC_TERMINAL_ID={caller} but cowork/coordinator.addr is {expected}; '
                           f'if you are {expected}, rerun with HC_TERMINAL_ID={expected}; '
                           f'if {expected} exited and this tab resumed it, run cowork/cw rebind')


def guard_default_coordinator(root):
    """Repo-wide writes belong to the default coordinator; offline use remains valid."""
    path = core.inside(root, 'cowork/coordinator.addr')
    if not path.exists():
        return
    caller = os.environ.get('HC_TERMINAL_ID')
    guard_coordinator_identity(root)
    expected = coordinator_rows(root)['*'][0]
    if caller and expected != '-' and caller != expected:
        raise core.CWError('Only the default (*) coordinator may perform repo-wide work.')


def main_codex_thread(sid):
    home = Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex')
    try:
        rollout, = (home / 'sessions').glob(f'*/*/*/rollout-*-{sid}.jsonl')
        with rollout.open(encoding='utf-8') as stream:
            meta = json.loads(stream.readline())
        payload = meta.get('payload')
        return (meta.get('type') == 'session_meta' and payload.get('id') == sid
                and payload.get('source') == 'cli')
    except (OSError, ValueError, AttributeError):
        return False


def with_session(path, text):
    """Merge into a locked record only after checking the new binding."""
    caller = os.environ.get('HC_TERMINAL_ID')
    values = records.header(text, path)[0]
    if not caller or records.task_terminal(values) != caller or values['status'] == 'closed':
        return text
    # The running CLI can differ from a seat table edited after launch.
    keys = {'codex': 'CODEX_THREAD_ID', 'agy': 'ANTIGRAVITY_CONVERSATION_ID', 'claude': 'CLAUDE_CODE_SESSION_ID'}
    active = [(agent, os.environ[key]) for agent, key in keys.items() if os.environ.get(key)]
    if len(active) != 1:
        return text
    agent, sid = active[0]
    if values.get('agent', '-') != '-' and not values['agent'].startswith(agent + ':'):
        return text
    session = f'{agent}:{sid}'
    if not records.SESSION_ID.fullmatch(sid) or values.get('session') == session:
        return text
    if agent == 'agy' and os.environ.get('ANTIGRAVITY_ROOT_CONVERSATION_ID') != sid:
        return text
    if agent == 'codex' and not main_codex_thread(sid):
        return text
    return records.edit_header(text, {'session': session}, path)


def own_task(root, sync=True, allow_chat=False):
    path = find_own_task(root, sync, allow_chat)
    if sync and os.environ.get('HC_TERMINAL_ID'):
        records.update_task(root, path, lambda text: with_session(path, text))
    return path


def find_own_task(root, sync, allow_chat):
    global _AGY_SELF_SYNCED
    env = os.environ.get('COWORK_TASK')
    if env:
        path = core.inside(root, env)
        caller = os.environ.get('HC_TERMINAL_ID')
        if sync and not _AGY_SELF_SYNCED and caller:
            values = records.header(core.read(path), path)[0]
            if records.task_terminal(values) == caller:
                _AGY_SELF_SYNCED = True
                match = re.fullmatch(rf'(.+) \({core.TID_RE}\)', values['terminal'])
                herdr.rename_agy_conversation(match[1] if match else records.task_identity(root, path).replace('/', '-'))
        return path
    rows = coordinator_rows(root)
    caller = os.environ.get('HC_TERMINAL_ID') or rows['*'][0]
    if caller != '-' and caller not in {row[0] for row in rows.values()}:
        if allow_chat:
            matches = []
            for p in records.task_paths(root):
                path, _, values = records.load_task(root, p)
                if (values['kind'] == 'step' and values.get('seat') in core.CHAT_SEATS
                        and values['status'] != 'closed' and records.task_terminal(values) == caller):
                    matches.append(path)
            if len(matches) == 1:
                return matches[0]
        raise core.CWError('Caller is not a coordinator address; set COWORK_TASK.')
    for p in reversed(records.task_paths(root)):
        values = records.header(core.read(p), p)[0]
        if (records.is_coordinator_seat(values)
                and values['status'] != 'closed' and (caller == '-' or records.task_terminal(values) == caller)):
            return core.inside(root, p)
    raise core.CWError('Cannot find caller task; set COWORK_TASK.')


def choose_name(root, task, live, reserve_file=False):
    today = core.today()
    base = f'{today}-{task}'
    reserved = {p.stem for p in records.task_paths(root) if p.parent.name == today} if reserve_file else set()
    used = {herdr.terminal(t).get('name') for t in live if herdr.terminal(t).get('state') != 'finished'}
    for suffix in ('', *(f'-{n}' for n in range(2, 100))):
        name = base + suffix
        if name not in used and task + suffix not in reserved:
            return name
    raise core.CWError(f'All terminal names {base} through {base}-99 are taken.')
