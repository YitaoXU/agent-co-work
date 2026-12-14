"""Read-only Git status and worktree advice."""

import json
from pathlib import Path
import time

from . import core, records


def git_status_entries(output):
    """Porcelain v1 -z puts the destination first and the rename/copy source in the next field."""
    fields = iter(output.split('\0'))
    for field in fields:
        if field:
            status = field[:2]
            source = next(fields) if 'R' in status or 'C' in status else None
            yield status, field[3:], source


def git_hygiene(root, dirty=False):
    """Return trunk and labeled items, never permission to remove anything."""
    if (core.read_git(root, 'rev-parse', '--is-inside-work-tree') or '').strip() != 'true':
        return None, []
    trunk = (core.read_git(root, 'symbolic-ref', '--quiet', 'HEAD') or '').strip()
    trunk_name = trunk.removeprefix('refs/heads/') or '(detached HEAD; ancestry skipped)'
    tasks, active_paths, active_branches = {}, set(), set()
    for path in records.task_paths(root):
        try:
            values = records.header(core.read(core.inside(root, path)), path)[0]
        except core.CWError:
            # Existing validation owns malformed records; don't call them missing.
            tasks[path.stem] = {}
            continue
        tasks[path.stem] = values
        worktree = values.get('worktree', '-')
        if values['status'] != 'closed' and worktree != '-':
            assigned = (root / worktree).resolve()
            active_paths.add(assigned)
            active_branches.add('refs/heads/' + assigned.name)
    worktrees = core.git_worktrees(root)
    checked_out = {record['branch'] for record in worktrees if 'branch' in record}
    allowed = (root / '.worktrees').resolve()
    items = []
    for index, record in enumerate(worktrees):
        if 'worktree' not in record:
            continue
        path = Path(record['worktree']).resolve()
        task = tasks.get(path.name) if path.parent == allowed else None
        active = path in active_paths or (task is not None and task.get('status') != 'closed')
        if active and 'branch' in record:
            active_branches.add(record['branch'])
        labels = []
        if 'prunable' in record:
            labels.append('prunable')
        if index != 0 and not path.is_relative_to(root):
            labels.append('outside root')
        elif index != 0 and not path.is_relative_to(allowed):
            labels.append('outside .worktrees/')
        if index != 0 and path != root:
            if not active and trunk and record.get('HEAD') and core.read_git(
                    root, 'merge-base', '--is-ancestor', record['HEAD'], trunk) is not None:
                labels.append('merged worktree')
            if path.parent == allowed and not active:
                if task is None or task.get('status') == 'closed':
                    labels.append('missing task' if task is None else 'closed task')
        if labels:
            detail = ''
            if dirty and 'prunable' not in record and path.is_dir():
                output = core.read_git(path, 'status', '--porcelain=v1', '-z', '--untracked-files=normal')
                if output is None:
                    detail = 'uncommitted=unknown'
                else:
                    detail = f'uncommitted={sum(1 for _ in git_status_entries(output))}'
            items.append(('worktree', str(path), labels, detail))
    branches = core.read_git(root, 'for-each-ref', '--format=%(refname)%00%(committerdate:unix)', 'refs/heads/')
    if trunk and branches:
        cutoff = time.time() - 7 * 24 * 60 * 60
        for line in branches.splitlines():
            branch, _, stamp = line.partition('\0')
            if branch == trunk:
                continue
            # Distinguish "not ancestor" from a failed query before calling it stale.
            ancestry = core.read_git(root, 'merge-base', '--is-ancestor', branch, trunk, return_code=True)
            labels = []
            if ancestry == 0 and branch not in checked_out and branch not in active_branches:
                labels.append('merged branch without worktree')
            elif ancestry == 1 and stamp.isdigit() and int(stamp) < cutoff:
                labels.append('stale unmerged branch (>7 days; not removable)')
            if labels:
                items.append(('branch', branch.removeprefix('refs/heads/'), labels, ''))
    return trunk_name, items


def warn_closed_worktree(root, values):
    worktree = values.get('worktree', '-')
    if worktree == '-':
        return
    path = (root / worktree).resolve()
    records = core.git_worktrees(root)
    matching = [record for record in records if Path(record.get('worktree', '')).resolve() == path]
    branches = {record['branch'] for record in matching if 'branch' in record}
    branches.add('refs/heads/' + path.name)
    remaining = [branch.removeprefix('refs/heads/') for branch in sorted(branches)
                 if core.read_git(root, 'show-ref', '--verify', '--quiet', branch) is not None]
    if path.exists() or matching or remaining:
        print(f'Warning: closing task with remaining worktree/branch: {worktree!r}'
              + (f'; branches: {", ".join(remaining)}' if remaining else '')
              + '; record each retained item and reason in Wrap-up.')


def print_handover_git(root):
    # Let Git filter both sides of renames before grouping untracked entries.
    changes = core.read_git(root, 'status', '--porcelain=v1', '-z', '--untracked-files=normal', '--', '.',
                            ':(exclude)cowork/', ':(exclude)output/', ':(exclude).scratch/', ':(exclude).tmp/')
    if changes is None:
        print('Git status unavailable.')
        return
    if not changes:
        print('Clean.')
        return

    def display(path):
        return path if path.isprintable() and '"' not in path and '\\' not in path else json.dumps(path)

    untracked = {}
    for status, path, source in git_status_entries(changes):
        if status == '??':
            folder, slash, _ = path.partition('/')
            untracked.setdefault(folder + slash, []).append(path)
        else:
            change = f'{display(source)} -> {display(path)}' if source is not None else display(path)
            print(f'{status} {change}')

    root_files = 0
    for group, paths in sorted(untracked.items()):
        if not group.endswith('/'):
            root_files += 1
            if root_files > 10:
                continue
        entry = display(paths[0]) if len(paths) == 1 else f'{display(group)} ({len(paths)} entries)'
        print(f'?? {entry}')
    if root_files > 10:
        print(f'... {root_files - 10} more')
