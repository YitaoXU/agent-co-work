"""Project creation, indexes, lessons, and lint."""

import datetime as dt
import re

from . import coords, core, git, seats
from . import records as task_records


def task_age(path, text, values):
    """Suffix for open tasks/steps, using local calendar dates for age and mtime."""
    if values['status'] == 'closed' or values['kind'] not in ('task', 'step'):
        return ''
    started = dt.datetime.strptime(path.parent.name, '%Y%m%d').date()
    dates = []
    for title in ('State', 'Receipts'):
        for line in task_records.section(text, title).splitlines():
            match = re.match(r'^\s*(?:-\s+)?(\d{4}-\d{2}-\d{2}|\d{8})(?=[T\s:]|$)', line)
            if match:
                try:
                    dates.append(dt.datetime.strptime(match[1].replace('-', ''), '%Y%m%d').date())
                except ValueError:
                    pass
    updated = max(dates) if dates else dt.date.fromtimestamp(path.stat().st_mtime)
    return f' | started {started.isoformat()} ({(dt.date.today() - started).days}d), updated {updated.isoformat()}'


def new_project(root, name):
    if name == '_misc':
        raise core.CWError('Project name _misc is reserved.')
    path = task_records.project_path(root, name)
    if path.exists():
        raise core.CWError(f'Project already exists: {name}')
    # Inspect directory entries to preserve their casing on every filesystem.
    def matching_dirs(parent, target):
        return [p for p in parent.iterdir()
                if p.name.casefold() == target and not p.is_symlink() and p.is_dir()]

    index = None
    try:
        docs = matching_dirs(root, 'docs')
        plans = matching_dirs(docs[0], 'plans') if len(docs) == 1 else []
        if len(plans) == 1 and not any(p.name.casefold() == name.casefold() for p in plans[0].iterdir()):
            index = core.inside(root, plans[0] / name / 'README.md')
    except OSError:
        pass  # Optional plans discovery must not block project creation.
    coords.coordinator_rows(root)  # Validate before creating the project.
    core.write(root, path, core.render('project.md', project=name))
    core.write(root, path.parent / 'INDEX.md', project_index(root, name, []))
    # Create the linked history without replacing any retained history.
    try:
        with (path.parent / 'history.md').open('x', encoding='utf-8') as stream:
            stream.write(f'# {name} history\n')
    except FileExistsError:
        pass
    coords.update_coordinator_rows(root, lambda current: current.setdefault(name, current['*']))
    print(path.relative_to(root))
    if index is not None:
        core.write(root, index, core.asset('templates/plans-readme.md'))
        print(index.relative_to(root))
    else:
        print('Note: plans unchanged (requires unique readable non-symlink docs/ and plans/ directories and an absent project entry, ignoring case).')


def index_day_rows(records):
    children = {v['task']: [] for v, row in records if v['kind'] == 'task'}
    standalone_steps = []
    for v, row in records:
        if v['kind'] == 'step':
            parent = v.get('parent', '-')
            if parent in children:
                children[parent].append('  ' + row)
            else:
                standalone_steps.append(row)
    rows = []
    for v, row in records:
        if v['kind'] != 'step':
            rows.append(row)
            rows.extend(children.get(v['task'], ()))
    return rows + standalone_steps


def project_index(root, project, entries):
    days = {}
    for path, text in sorted(entries, key=lambda entry: (entry[0].parent.name, entry[0].name)):
        if path.parent.parent.name != project:
            continue
        task_records.task_identity(root, path)
        values = task_records.header(text, path)[0]
        relative = f'{path.parent.name}/{path.name}'
        row = (f'- [{values["task"]}]({relative}) | {values["kind"]} | {values["seat"]}'
               f' | {values["status"]} | {values["terminal"]}')
        if values['kind'] == 'step':
            row += f' | parent: {values.get("parent", "-")}'
        days.setdefault(path.parent.name, []).append((values, row, task_age(path, text, values)))
    navigation = '[Collaboration overview](../../README.md)'
    if project != '_misc':
        navigation = '[Project README](README.md) | ' + navigation
    active = []
    dated = []
    for day, records in days.items():
        active.extend(index_day_rows([(v, row + age) for v, row, age in records if v['status'] != 'closed']))
        dated.append('### ' + day + '\n\n' + '\n'.join(index_day_rows([(v, row) for v, row, _ in records])))
    return core.render('project-index.md', project=project, navigation=navigation,
                  active='\n'.join(active) or '- None.', dates='\n\n'.join(reversed(dated)) or '- None.')


def project_indexes(root):
    entries = [(p, core.read(p)) for p in task_records.task_paths(root)]
    base = root / 'cowork/projects'
    names = {p.parent.name for p in base.glob('*/README.md')}
    if (base / '_misc').exists() or any(p.parent.parent.name == '_misc' for p, _ in entries):
        names.add('_misc')
    return {core.inside(root, base / name / 'INDEX.md'): project_index(root, name, entries) for name in sorted(names)}


def overview(root, address=None, extra=None):
    groups, recent = {}, []
    cutoff = dt.date.today() - dt.timedelta(days=6)
    entries = [(p, core.read(p)) for p in task_records.task_paths(root)]
    if extra:
        entries.append(extra)
    texts = dict(entries)
    records = {p: task_records.header(text, p)[0] for p, text in texts.items()}
    counts = {}
    for p, v in records.items():
        if v['kind'] == 'step' and v.get('parent', '-') != '-':
            parent = task_records.resolve_task(root, p, v['parent'], records)
            if parent in records and records[parent]['kind'] == 'task':
                counts[parent] = counts.get(parent, 0) + 1
    for p, v in records.items():
        if v['kind'] == 'step':
            continue
        path = p.relative_to(root / 'cowork').as_posix()
        row = f'- [{v["task"]}]({path}) | {v["seat"]} | {v["status"]} | {v["terminal"]}'
        if v['kind'] == 'task':
            count = counts.get(p, 0)
            row += f' | {count} step' + ('' if count == 1 else 's')
        day = dt.datetime.strptime(task_records.task_identity(root, p).split('/')[0], '%Y%m%d').date()
        if v['status'] != 'closed':
            groups.setdefault((v['project'], v['line']), []).append(row + task_age(p, texts[p], v))
        if v['status'] == 'closed' and cutoff <= day <= dt.date.today():
            recent.append((day, row))
    address = address if address is not None else core.read(core.inside(root, 'cowork/coordinator.addr')).strip()
    address = '\n'.join('- ' + line for line in address.splitlines())
    active = []
    for (project, line), rows in sorted(groups.items()):
        label = (f'[{project}](projects/{project}/README.md) ([index](projects/{project}/INDEX.md))'
                 if project != '-' else 'Standalone ([index](projects/_misc/INDEX.md))')
        active.extend([f'### {label} / {line}', *rows])
    recent.sort(key=lambda entry: entry[0], reverse=True)
    recent_rows = [row for day, row in recent[:10]]
    if len(recent) > 10:
        recent_rows.append(f'- ... {len(recent) - 10} more in the project INDEX pages')
    result = core.render('cowork-readme.md', address=address, active='\n'.join(active) or '- None.',
                    recent='\n'.join(recent_rows) or '- None.')
    if len(result.splitlines()) > 60:
        print('over guideline: cowork/README.md: overview exceeds 60 lines; consider cowork-consolidate')
    return result


def lessons(root, day):
    day = day or core.today()
    try:
        if not re.fullmatch(r'\d{8}', day):
            raise ValueError()
        dt.datetime.strptime(day, '%Y%m%d')
    except ValueError as exc:
        raise core.CWError('Lessons date must be valid yyyymmdd.') from exc
    entries = []
    for p in task_records.task_paths(root):
        if task_records.task_identity(root, p).split('/')[0] == day:
            text = core.read(p)
            for line in (task_records.section(text, 'Wrap-up') + '\n' + task_records.section(text, 'Debrief')).splitlines():
                if line.startswith('- lesson:'):
                    link = p.relative_to(root / 'cowork').as_posix()
                    entries.append(f'{line} ([{p.stem}](../{link}))')
    p = core.inside(root, f'cowork/lessons/{day}.md')
    text = core.read(p) if p.exists() else core.render('lessons-day.md', date=day)
    updated = task_records.replace_section(text, 'From tasks', ('\n'.join(entries) or '- No lessons recorded.') + '\n\n')
    core.write(root, p, updated)
    print(p.relative_to(root))


def lint(root):
    version_path = core.inside(root, core.KIT_VERSION)
    version = core.read(version_path).strip() if version_path.exists() else ''
    print('kit: ' + (version or 'unknown'))
    violations = []
    warnings = []
    try:
        seats.seats(root)
    except core.CWError as exc:
        violations.append(str(exc))
    duplicates = {}
    template_lines = {line for name in core.LINT_TEMPLATES
                      for line in core.asset('templates/' + name).splitlines()}
    for path in sorted((root / 'cowork').rglob('*.md')):
        p = core.inside(root, path)
        if p.name == 'INDEX.md' and p.parent.parent == root / 'cowork/projects':
            continue
        text = core.read(p)
        rel = p.relative_to(root).as_posix()
        if p.name == 'README.md' and p.parent.parent == root / 'cowork/projects' and p.parent.name != '_misc':
            try:
                task_records.validate_project(root, p.parent.name)
            except core.CWError as exc:
                violations.append(str(exc))
            count = len([line for line in task_records.section(text, 'Decisions').splitlines() if line.strip()])
            if count > 20:
                warnings.append(f'{rel}: Decisions has {count} lines (guideline 20)')
        if p in task_records.task_paths(root):
            try:
                task_records.task_identity(root, p)
                if task_records.header(text, p)[0]['status'] == 'closed':
                    continue
            except core.CWError as exc:
                violations.append(f'{rel}: {exc}')
            for title, cap in (('Goal', 3), ('State', 10), ('Handover', 20)):
                count = len([line for line in task_records.section(text, title).splitlines() if line.strip()])
                if count > cap:
                    warnings.append(f'{rel}: {title} has {count} lines (guideline {cap})')
        cap = {'cowork/README.md': 60, 'cowork/lessons/README.md': 40}.get(rel)
        if cap and len(text.splitlines()) > cap:
            warnings.append(f'{rel}: {len(text.splitlines())} lines (guideline {cap})')
        lines = text.splitlines()
        frontmatter_end = 0
        if lines and lines[0].strip() == '---':
            frontmatter_end = next((i + 1 for i in range(1, len(lines)) if lines[i].strip() == '---'), len(lines))
        for number, line in enumerate(lines, 1):
            if number > frontmatter_end and len(line) > 40 and line not in template_lines:
                duplicates.setdefault(line, []).append(f'{rel}:{number}')
    for line, locations in duplicates.items():
        if len(locations) > 1:
            warnings.append(', '.join(locations) + f': Duplicate: {line}')
    for base in ('.agents/skills', 'skills'):
        for skill, cap in (('cowork-worker', 4096), ('cowork', 10240), ('cowork-research', 2560)):
            rel = f'{base}/{skill}/SKILL.md'
            path = core.inside(root, rel)
            if path.is_file():
                size = path.stat().st_size
                if size > cap:
                    warnings.append(f'{rel}: {size} bytes (guideline {cap})')
    for docs in sorted(p for p in root.iterdir() if p.name in ('docs', 'Docs') and p.is_dir()):
        for path in sorted((docs / 'plans').glob('*.md')):
            if path.name in ('README.md', 'INDEX.md', 'brief-template.md') or not path.is_file():
                continue
            lines = core.read(core.inside(root, path)).splitlines()[:30]
            if (lines and lines[0].startswith('Superseded by ')) or any(
                    re.match(r'(?i)^Status:[ \t]+(?:superseded|frozen)\b', line) for line in lines[:10]):
                continue
            if not any(re.fullmatch(r'##[ \t]+(?:Summary|Key Conclusions)(?:[ \t]+#+)?[ \t]*', line)
                       or line.startswith('Summary:') for line in lines):
                warnings.append(f'{path.relative_to(root).as_posix()}: missing Summary in the first 30 lines')
    for violation in violations:
        print(violation)
    for warning in warnings:
        print(f'over guideline: {warning}; consider cowork-consolidate')
    trunk, git_warnings = git.git_hygiene(root, dirty=True)
    for kind, name, labels, detail in git_warnings:
        print(f'git advisory (trunk={trunk}): {kind} {name!r}: {", ".join(labels)}'
              + (f'; {detail}' if detail else '') + '; review before cleanup')
    if not violations:
        count = len(warnings)
        print(f'Validation OK; {count} over guideline.' if count or git_warnings else 'Caps OK.')
    return 1 if violations else 0
