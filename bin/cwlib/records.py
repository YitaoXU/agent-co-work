"""Task headers, record layout, and Markdown sections."""

import datetime as dt
from pathlib import Path
import re
import shlex

from . import core


def task_name(name, field='Task'):
    if not core.TASK_RE.fullmatch(name):
        raise core.CWError(f'{field} names must match {core.TASK_RE.pattern}.')
    return name


def project_name(name):
    if name != '_misc' and not core.TASK_RE.fullmatch(name):
        raise core.CWError(f'Project names must match {core.TASK_RE.pattern} or be _misc.')
    return name


def task_reference(value):
    day, separator, name = value.partition('/')
    if not separator or not re.fullmatch(r'\d{8}', day):
        raise core.CWError(f'Task identities must use yyyymmdd/<task>: {value!r}.')
    task_name(name)
    return value


def task_identity(root, path):
    p = core.inside(root, path)
    message = f'Task record must be cowork/projects/<project>/<yyyymmdd>/<task>.md: {path}'
    try:
        relative = p.relative_to(root / 'cowork/projects')
        if len(relative.parts) != 3 or p.suffix != '.md':
            raise ValueError()
        folder, day, _ = relative.parts
        project_name(folder)
        if not re.fullmatch(r'\d{8}', day):
            raise ValueError()
        dt.datetime.strptime(day, '%Y%m%d')
        task_name(p.stem)
    except (ValueError, core.CWError) as exc:
        raise core.CWError(message) from exc
    return f'{day}/{p.stem}'


def valid_approval(value):
    match = re.fullmatch(r'user, (\d{4}-\d{2}-\d{2})', value)
    if not match:
        return False
    try:
        dt.date.fromisoformat(match[1])
    except ValueError:
        return False
    return True


def agent_override(value):
    if value == '-':
        return {}
    parts = value.split(':')
    if len(parts) not in (3, 4) or any(not part or re.search(r'\s|#', part) for part in parts):
        raise core.CWError('Task agent expects - or agent:model:effort[:life] with nonempty whitespace-free tokens.')
    agent, model, effort = parts[:3]
    if agent not in core.ADAPTERS:
        raise core.CWError(f'Unknown agent {agent}; known adapters: {", ".join(core.ADAPTERS)}')
    result = dict(agent=agent, model=model, effort=effort)
    if len(parts) == 4:
        if parts[3] not in ('short', 'long'):
            raise core.CWError(f'Invalid task agent lifetime: {parts[3]}')
        result['life'] = parts[3]
    return result


SESSION_ID = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.-]*')


def validate_task_header(values, path=None):
    try:
        task_name(values.get('task', ''))
        if values.get('parent', '-') != '-':
            task_name(values['parent'])
        if values.get('approved', '-') != '-' and not valid_approval(values['approved']):
            raise core.CWError('Invalid task approval; expected - or user, yyyy-mm-dd with a real calendar date.')
        if 'size' in values and values['size'] not in core.KINDS:
            raise core.CWError(f'Invalid task size: {values["size"]!r}.')
        kind = values.get('kind', core.KINDS.get(values.get('size')))
        if 'size' in values and kind != core.KINDS[values['size']]:
            raise core.CWError('Conflicting task kind and legacy size.')
        values['kind'] = kind
        values.setdefault('project', '-')
        values.setdefault('line', '-')
        for key, allowed in (('kind', ('task', 'step', 'seat')), ('status', core.TASK_STATUSES), ('line', ('main', 'side', '-'))):
            if values.get(key) not in allowed:
                raise core.CWError(f'Invalid task {key}: {values.get(key)!r}; expected {", ".join(allowed)}.')
        if values['project'] != '-':
            task_name(values['project'], 'Project')
        if 'closed_on' in values:
            try:
                if dt.datetime.strptime(values['closed_on'], '%Y%m%d').strftime('%Y%m%d') != values['closed_on']:
                    raise ValueError
            except ValueError:
                raise core.CWError('Invalid closed_on date; expected yyyymmdd.') from None
        if 'handover' in values and not re.fullmatch(rf'all|project {core.TASK_RE.pattern}', values['handover']):
            raise core.CWError('Invalid handover scope; expected all or project <name>.')
        if values.get('session', '-') != '-':
            agent, _, sid = values['session'].partition(':')
            if agent not in core.ADAPTERS or not SESSION_ID.fullmatch(sid):
                raise core.CWError('Invalid session; expected - or agent:id with no whitespace or leading dash.')
        agent_override(values.get('agent', '-'))
        extra_argv(values.get('args', '-'))
    except core.CWError as exc:
        raise core.CWError(f'{path}: {exc}' if path is not None else str(exc)) from exc


def header(text, path=None, task=True):
    source = f'{path}: ' if path is not None else ''
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != '---':
        raise core.CWError(source + 'Task file must begin with a frontmatter header.')
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == '---')
    except StopIteration as exc:
        raise core.CWError(source + 'Task header has no closing marker.') from exc
    values = {}
    for line in lines[1:end]:
        if ':' in line:
            k, v = line.split(':', 1)
            if k.strip() == 'handover' and 'handover' in values and task:
                raise core.CWError(source + 'Duplicate handover scope.')
            if k.strip() == 'session' and 'session' in values and task:
                raise core.CWError(source + 'Duplicate session field.')
            if k.strip() == 'args':
                comment = seat_comment(v)
                v = v.rstrip('\r\n')
                values['args'] = (v[:-len(comment)] if comment else v).strip()
            else:
                values[k.strip()] = re.split(r'\s+#', v.strip(), maxsplit=1)[0].rstrip()
    if task:
        validate_task_header(values, path)
    return values, lines, end


def project_path(root, name):
    project_name(name)
    return core.inside(root, f'cowork/projects/{name}/README.md')


def validate_project(root, name):
    p = project_path(root, name)
    if not p.is_file():
        raise core.CWError(f'Project does not exist: {name}')
    values = header(core.read(p), p, task=False)[0]
    if values.get('status') not in ('active', 'closed'):
        raise core.CWError(f'{p}: Invalid project status: {values.get("status")!r}.')
    mode = values.get('advisor', 'ask')
    if mode not in ('ask', 'always', 'auto', 'off'):
        raise core.CWError(f'{p}: Invalid advisor mode: {mode!r}; expected ask, always, auto or off.')
    return mode


def resolve_task(root, sender, target, paths=None):
    paths = task_paths(root) if paths is None else paths
    if re.fullmatch(r'\d{8}/[^/]+', target):
        identity = task_reference(target)
        candidates = [p for p in paths if task_identity(root, p) == identity]
    elif '/' in target:
        p = Path(target)
        if not p.is_absolute() and p.parts[0] != 'cowork':
            p = Path('cowork') / p
        if not p.suffix:
            p = p.with_suffix('.md')
        p = core.inside(root, p)
        task_identity(root, p)
        return p if p in paths else None
    else:
        task_name(target)
        candidates = sorted((p for p in paths if p.stem == target), key=lambda p: (p.parent.name, p.name))
        day = task_identity(root, sender).split('/')[0]
        same_day = [p for p in candidates if p.parent.name == day]
        candidates = same_day or candidates[-1:]
    if len(candidates) > 1:
        raise core.CWError(f'Ambiguous task identity: {target}')
    return candidates[0] if candidates else None


def new_task_path(root, name, project='-', parent=None, kind='task'):
    probe = core.inside(root, f'cowork/projects/_misc/{core.today()}/{name}.md')
    if resolve_task(root, probe, f'{core.today()}/{name}'):
        raise core.CWError(f'Task already exists today: {name}')
    folder = project if project != '-' else '_misc'
    if parent and parent != '-':
        record = resolve_task(root, probe, parent)
        if record:
            inherited = record.parent.parent.name
            if kind == 'step' and project != '-' and project != inherited:
                raise core.CWError('Step project must match its parent folder.')
            if project == '-' or kind == 'step':
                folder = inherited
    return core.inside(root, f'cowork/projects/{folder}/{core.today()}/{name}.md')


def approved_task(values):
    return (values['kind'] == 'task' and values['status'] in ('approved', 'running', 'blocked')
            and valid_approval(values.get('approved', '')))


def output_template(root):
    path = core.inside(root, 'AGENTS.md')
    if not path.is_file():
        return None
    text = re.sub(re.escape(core.BEGIN) + r'.*?' + re.escape(core.END), '', core.read(path), flags=re.S)
    declarations = re.findall(r'^cowork-outputs:[ \t]*(.*)$', text, flags=re.M)
    if not declarations:
        return None
    if len(declarations) != 1 or not declarations[0].strip():
        raise core.CWError('AGENTS.md needs one nonempty cowork-outputs: template outside the marked block.')
    return declarations[0].strip()


def default_outputs(root, path, values):
    project = resolved_project(root, path, values)
    fields = {'project': project if project != '-' else '_misc',
              'yyyymmdd': task_identity(root, path).split('/')[0], 'task': values['task']}
    template = output_template(root) or 'output/{project}/{yyyymmdd}/{task}/'
    relative = re.sub(r'\{(project|yyyymmdd|task)\}', lambda match: fields[match[1]], template)
    if '{' in relative or '}' in relative:
        raise core.CWError('cowork-outputs: supports only {project}, {yyyymmdd}, {task} placeholders.')
    return str(core.inside(root, relative)).rstrip('/') + '/'


def start_gate(root, path, values):
    if values['kind'] == 'task' and not approved_task(values):
        raise core.CWError('Tasks need status: approved and approved: user, yyyy-mm-dd (running/blocked may relaunch).')
    if values['kind'] == 'step' and values.get('parent', '-') != '-' and values['seat'] != 'advisor':
        parent = resolve_task(root, path, values['parent'])
        if not parent or not approved_task(load_task(root, parent)[2]):
            raise core.CWError('Worker steps need an approved parent task (approved/running/blocked).')


def edit_header(text, changes, path=None):
    source = f'{path}: ' if path is not None else ''
    values, lines, end = header(text, path)
    actual = {line.split(':', 1)[0].strip() for line in lines[1:end] if ':' in line}
    if 'kind' in changes and 'size' in actual:
        lines = [line for i, line in enumerate(lines) if not (0 < i < end and line.split(':', 1)[0].strip() == 'size')]
        end -= 1
        values.pop('size', None)
    for k, v in changes.items():
        if k not in core.FIELDS:
            raise core.CWError(f'{source}Unknown header field: {k}')
        if v and v.splitlines() != [v]:
            raise core.CWError(source + 'Header values must be one line.')
        if k in ('title', 'result') and re.search(r'\s+#', v.strip()):
            raise core.CWError(f'{source}{k} cannot contain whitespace before # (header comment).')
        if k not in actual:
            lines.insert(end, f'{k}: {v}\n')
            end += 1
            continue
        for i in range(1, end):
            if lines[i].split(':', 1)[0].strip() == k:
                if k == 'args':
                    comment = seat_comment(lines[i])
                    suffix = '  ' + comment if comment else ''
                else:
                    match = re.search(r'\s+#.*', lines[i].rstrip('\n'))
                    suffix = match[0] if match and not (k in ('title', 'result') and values[k].startswith('#')) else ''
                lines[i] = f'{k}: {v}' + suffix + '\n'
                break
    validate_task_header({**values, **changes}, path)
    updated = ''.join(lines)
    header(updated, path)
    return updated


def section_span(text, title):
    match = re.search(r'^## ' + re.escape(title) + r'\s*\n', text, re.M)
    if not match:
        return None
    end = re.search(r'^## ', text[match.end():], re.M)
    return match.end(), match.end() + end.start() if end else len(text)


def section(text, title):
    span = section_span(text, title)
    return text[span[0]:span[1]] if span else ''


def replace_section(text, title, body):
    span = section_span(text, title)
    if span:
        return text[:span[0]] + body + text[span[1]:]
    return text.rstrip() + f'\n\n## {title}\n' + body


def state_append(text, line):
    if '\n' in line or '\r' in line:
        raise core.CWError('State entries must be one line.')
    old = section(text, 'State').rstrip()
    return replace_section(text, 'State', (old + '\n' if old else '') + '- ' + line + '\n\n')


def next_receipt(text):
    numbers = re.findall(r' \[receipt: (\d+)\]\r?$', section(text, 'State') + section(text, 'Receipts'), re.M)
    return max(map(int, numbers), default=0) + 1


def receipt_append(text, line, outcome):
    """Keep an append-only order across State failures and completed receipts."""
    line += f' [receipt: {next_receipt(text)}]'
    if outcome == 'undelivered':
        return state_append(text, line)
    if '\n' in line or '\r' in line:
        raise core.CWError('Receipt entries must be one line.')
    if section_span(text, 'Receipts') is None:
        span = section_span(text, 'State')
        if span:
            text = text[:span[1]] + '## Receipts\n\n' + text[span[1]:]
    old = section(text, 'Receipts').rstrip()
    return replace_section(text, 'Receipts', (old + '\n' if old else '') + '- ' + line + '\n\n')


def load_task(root, path):
    p = core.inside(root, path)
    text = core.read(p)
    values = header(text, p)[0]
    return p, text, values


def update_task(root, path, update):
    """Read/modify/write current content under the short record-write lock."""
    with core.directory_lock(root / 'cowork'):
        p, original, _ = load_task(root, path)
        text = update(original)
        if text != original:
            core.write(root, p, text)
        return text


def task_paths(root):
    return sorted((p for p in (root / 'cowork/projects').glob('*/*/*.md')
                   if re.fullmatch(r'\d{8}', p.parent.name)),
                  key=lambda p: (p.parent.name, p.name, p.parent.parent.name))


def old_coordinator_address(root):
    path = core.inside(root, 'cowork/coordinator.addr')
    if not path.is_file():
        return False
    lines = core.read(path).strip().splitlines()
    return len(lines) == 1 and bool(re.fullmatch(rf'(?:{core.TID_RE}|-)\s+.+', lines[0]))


def legacy_layout(root):
    base = core.inside(root, 'cowork')
    projects = base / 'projects'
    return (any(p.is_dir() and re.fullmatch(r'\d{8}', p.name) for p in base.glob('*'))
            or any(projects.glob('*.md'))
            or any(p.name not in ('README.md', 'history.md', 'INDEX.md') and p.parent.name != 'archive'
                   for p in projects.glob('*/*.md'))
            or old_coordinator_address(root)
            or core.inside(root, projects / 'MIGRATING.json').exists())


def extra_argv(value):
    if value in ('', '-'):
        return []
    if '\n' in value or '\r' in value:
        raise core.CWError('Seat args must fit on one line.')
    try:
        return shlex.split(value)
    except ValueError as exc:
        raise core.CWError(f'Invalid seat args: {exc}') from exc


def seat_comment(line):
    # Only an unquoted, unescaped # starts a comment; args may contain #.
    quote, escaped = None, False
    for index, char in enumerate(line):
        if escaped:
            escaped = False
        elif char == '\\' and quote != "'":
            escaped = True
        elif quote:
            if char == quote:
                quote = None
        elif char in ("'", '"'):
            quote = char
        elif char == '#':
            return line[index:].rstrip('\r\n')
    return ''


def resolved_project(root, path, values=None):
    values = load_task(root, path)[2] if values is None else values
    project = values['project']
    if project == '-' and values.get('parent', '-') != '-':
        parent = resolve_task(root, path, values['parent'])
        if parent:
            project = load_task(root, parent)[2]['project']
    return project if project != '-' else '_misc'


def new_text(task, kind, parent, seat, project='-', line='-', *, handover=None):
    text = core.render('task.md', task=task, kind=kind, parent=parent or '-', seat=seat,
                       project=project, line=line)
    if kind == 'seat':
        if handover is not None:
            # Creation only. Keep transfer intent outside the fields editable via cw set.
            _, lines, end = header(text)
            lines.insert(end, f'handover: {handover}\n')
            text = ''.join(lines)
        text += '\n## Handover\n'
    return text


def is_coordinator_seat(values):
    return values.get('kind') == 'seat' and values.get('seat') in core.COORDINATOR_SEATS


def task_cwd(root, values):
    worktree = values.get('worktree', '-')
    return core.inside(root, worktree) if worktree != '-' else root


def task_terminal(values):
    value = values.get('terminal') or '-'
    match = re.search(r'\(([^()]+)\)$', value)
    return match[1] if match else value.split()[0]


def _receipt_events(text):
    events = []
    for line in (section(text, 'State') + section(text, 'Receipts')).splitlines():
        order = re.search(r' \[receipt: (\d+)\]$', line)
        events.append((int(order[1]) if order else 0, line[:order.start()] if order else line, line))
    # Legacy State receipts precede numbered events; stable sorting preserves
    # their original order. New failures cannot be cleared by older deliveries.
    return sorted(events, key=lambda event: event[0])


def _report_key(destination, payload):
    if destination:
        destination = re.sub(r' \([^()]+\)$', '', destination)
        # Details are JSON strings, so quoted brackets cannot change the key.
        payload = re.sub(r' \[detail: "(?:\\.|[^"\\])*"\]$', '', payload)
    return destination or 'coordinator', re.sub(r' \[fyi<=\d+\]$', '', payload)


def _unresolved_map(text, unread=False, queued=False, coordinator_only=False):
    """Map each pending report to its latest receipt number (zero for legacy lines)."""
    outcomes = {'queued'} if queued else {'undelivered'}
    if unread:
        outcomes.add('delivered')
    unresolved = {}
    for number, line, _ in _receipt_events(text):
        match = re.fullmatch(r'- REPORT(?: to (.+?))? \((undelivered|queued|delivered|read|skipped)\): (.*)', line)
        if not match:
            continue
        destination, outcome, payload = match.groups()
        if outcome == 'skipped':
            continue
        if outcome == 'read' and destination is None:
            cut = re.fullmatch(r'<=(\d+)', payload)
            if cut:
                limit = min(int(cut[1]), number)
                unresolved = {key: n for key, n in unresolved.items() if n > limit}
                continue
        key = _report_key(destination, payload)
        if outcome in outcomes and not (coordinator_only and outcome == 'delivered' and key[0] != 'coordinator'):
            unresolved[key] = number
        else:
            unresolved.pop(key, None)
    return unresolved


def unresolved_reports(text, unread=False):
    return set(_unresolved_map(text, unread))


def coordinator_pending(text):
    """All failures and unread coordinator deliveries. Ack and close still cover every destination."""
    return set(_unresolved_map(text, unread=True, coordinator_only=True))


def queued_reports(text):
    """Pending logical report keys and their exact queue receipt numbers."""
    return _unresolved_map(text, queued=True)


def pending_fyi(text):
    """FYI payloads after the highest cut a delivered report or watcher flush carried, in receipt order."""
    cut, fyi = 0, []
    for line in (section(text, 'State') + section(text, 'Receipts')).splitlines():
        match = re.fullmatch(r'- REPORT \((fyi|delivered|read|carried)\): (.*?)(?: \[fyi<=(\d+)\])? \[receipt: (\d+)\]', line)
        if match and match[1] == 'fyi':
            fyi.append((int(match[4]), match[2]))
        elif match and match[3]:
            cut = max(cut, int(match[3]))
    return [(number, payload) for number, payload in sorted(fyi) if number > cut]


def fyi_carry(fyi):
    """Message suffix and receipt cut marker carrying pending FYIs."""
    shown = [payload.rsplit(';', 1)[0].strip() for _, payload in fyi[:3]]
    rest = ' ...; rest in Receipts' if len(fyi) > 3 else ''
    return f' (+{len(fyi)} FYI: {" | ".join(shown)}{rest})', f' [fyi<={fyi[-1][0]}]'


def _without_timestamp(line):
    return re.sub(r'^(?:(?:\d{4}-\d{2}-\d{2}|\d{8})(?:[ T][0-9:.+Z-]+)?'
                  r'|\d{1,2}:[0-9:.+Z-]+)(?: UTC)?:?\s+', '', line)


def plain_reports(text):
    """Worker reports and lock notices, excluding FYIs, watcher carries and coordinator reads."""
    reports, queued = set(), set()
    for _, line, original in _receipt_events(text):
        if not line.startswith('- '):
            continue
        notice = _without_timestamp(line[2:])
        # Classify the outer outcome before considering any quoted payload.
        report = re.fullmatch(r'REPORT(?: to (.+?))? \(([^()]+)\): (.*)', notice)
        if report and report[2] in ('undelivered', 'queued', 'delivered', 'skipped'):
            key = _report_key(report[1], report[3])
            # The worker acted at enqueue. A later watcher completion belongs to that turn.
            if report[2] == 'queued' and key[0] != 'coordinator':
                queued.add(key)
            elif report[2] in ('delivered', 'undelivered') and key in queued:
                queued.remove(key)
                continue
        elif not re.match(rf'LOCK {core.TASK_RE.pattern} (?:released|expected)\b', notice):
            continue
        reports.add(original)
    return reports


def state_blocked(text):
    blocked = False
    for line in section(text, 'State').splitlines():
        line = re.sub(r'^- ', '', line)
        line = re.sub(r'^\d{4}-\d{2}-\d{2}(?:[ T][0-9:.+Z-]+(?: UTC)?)?: ', '', line)
        if line.startswith('BLOCKED:'):
            blocked = True
        elif line.startswith('UNBLOCKED:'):
            blocked = False
    return blocked


def recent_work_state(text, limit, *, max_chars=100):
    lines = []
    for raw in reversed(section(text, 'State').splitlines()):
        line = raw.strip().removeprefix('- ').strip()
        if not line or re.search(r'\[receipt: \d+\]', line):
            continue
        content = _without_timestamp(line)
        if not content.startswith(('REPORT (', 'REPORT to ', 'HANDOVER ', 'LOCK ', 'TERMINAL ')):
            lines.append(line[:max_chars])
            if len(lines) == limit:
                break
    return list(reversed(lines))
