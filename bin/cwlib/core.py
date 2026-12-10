"""Shared CLI paths, file operations, defaults, and errors."""

from contextlib import contextmanager
import datetime as dt
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile

from . import _assets

POINTER_FILES = ('CLAUDE.md',)
SKILLS = ('cowork', 'cowork-worker', 'cowork-init', 'cowork-seat', 'cowork-consolidate', 'cowork-away', 'cowork-research')
# Keep the dirty-check scope aligned with the release export's kit paths.
KIT_PATHS = ('README.md', 'README.zh.md', '.gitignore', 'index.html', '.nojekyll',
             'bin', 'skills', 'templates', 'tests', 'guide')
KIT_VERSION = 'cowork/kit-version'
ADAPTERS = {
    'claude': ['claude', '-n', '{name}', '--model', '{model}', '--effort', '{effort}', '{prompt}'],
    'agy': ['agy', '--model', '{model}', '--effort', '{effort}'],
    'codex': ['codex', '--no-daemon', '-m', '{model}', '-c', 'model_reasoning_effort={effort}'],
}
SEAT_ROLES = {
    'coordinator': 'plan, dispatch and accept work',
    'coordinator-alt': 'take over coordination',
    'advisor': 'review plans and briefs',
    'worker-heavy': 'cross-module, unclear or critical work',
    'worker-light': 'specified, mechanical or batch work',
    'worker-text': 'writing, translation and other text work',
    'auditor': 'independent checks of high-risk changes',
    'discussion': 'discuss a topic with the user',
    'research': 'own ideas and plan docs; talk with the user',
}
APPROVALS = {
    'codex': {'trust': r'^Trust and continue\b'},
    'claude': {'trust': r'^Yes, I trust (?:this folder|the files)'},
    'agy': {'trust': r'\btrust\b', 'permission': r'\balways allow in this conversation\b'},
}
TASK_RE = re.compile(r'[a-z0-9]([a-z0-9-]{0,18}[a-z0-9])?')
TID_RE = r't[a-zA-Z0-9]+'
COORDINATOR_SEATS = ('coordinator', 'coordinator-alt')
CHAT_SEATS = ('discussion', 'research')
BUNDLED_TEMPLATES = ('seats.tsv', 'task.md', 'project.md', 'project-index.md', 'agents-block.md',
                     'start-prompt.txt', 'discuss-prompt.txt', 'research-prompt.txt', 'handover-prompt.txt', 'adopt-prompt.txt',
                     'lessons-day.md', 'lessons-readme.md', 'cowork-readme.md', 'plans-index.md',
                     'plans-readme.md', 'brief-template.md', 'docs-readme.md', 'cowork-gitignore')
LINT_TEMPLATES = tuple(name for name in BUNDLED_TEMPLATES if name not in
                       ('seats.tsv', 'project-index.md', 'plans-index.md', 'plans-readme.md', 'brief-template.md', 'docs-readme.md'))
BEGIN = '<!-- agent-co-work:begin v2 -->'
END = '<!-- agent-co-work:end -->'
FIELDS = {'task', 'kind', 'project', 'line', 'parent', 'seat', 'agent', 'args', 'terminal', 'status', 'approved', 'worktree'}
KINDS = {'large': 'task', 'small': 'step', 'seat': 'seat'}
TASK_STATUSES = ('draft', 'approved', 'running', 'blocked', 'wrap-up', 'closed')
WAIT_TIMEOUT = 20
WAIT_GRACE = 1
STARTUP_TIMEOUT = 120


class CWError(Exception):
    pass


class Blocked(CWError):
    pass


class TerminalExited(CWError):
    pass


class HCError(CWError):
    def __init__(self, message, error=None):
        super().__init__(message)
        self.error = error or {}


class HCTimeout(CWError):
    pass


def cli_dir():
    return Path(__file__).resolve().parent.parent


def cli_script():
    return cli_dir() / 'cw'


ENTRY_SCRIPT = cli_script()


def today():
    return dt.date.today().strftime('%Y%m%d')


def read(path):
    # Instruction files may use CRLF; append/upgrade must preserve their bytes.
    with Path(path).open(encoding='utf-8', newline='') as stream:
        return stream.read()


def asset(name):
    # Only a repository bin/cw consults external assets. Vendored scripts use the
    # captured defaults even when the target project has its own templates/.
    directory = cli_dir()
    candidate = directory.parent / name
    if directory.name == 'bin' and candidate.is_file():
        return read(candidate)
    if name in _assets.EMBEDDED:
        return _assets.EMBEDDED[name]
    raise CWError(f'Missing bundled asset: {name}')


def render(template, **values):
    return asset('templates/' + template).format(**values)


def inside(root, path):
    p = Path(path)
    if not p.is_absolute():
        p = root / p
    p = p.resolve()
    if not p.is_relative_to(root):
        raise CWError(f'Path escapes project root: {path}')
    return p


def write(root, path, text, executable=False, on_commit=None):
    p = inside(root, path)
    p.parent.mkdir(parents=True, exist_ok=True)
    mode = stat.S_IMODE(p.stat().st_mode) if p.exists() else None
    # Replace the resolved in-root entry, leaving any other hard links intact.
    # A private staging directory gives new files their normal umask-based mode.
    with tempfile.TemporaryDirectory(prefix='.cw-', dir=p.parent) as staging:
        replacement = Path(staging) / p.name
        replacement.write_text(text, encoding='utf-8')
        if mode is not None:
            replacement.chmod(mode)
        if executable:
            replacement.chmod(replacement.stat().st_mode | 0o111)
        replacement.replace(p)
        if on_commit is not None:
            on_commit()


def root_for(args):
    if args.root:
        return Path(args.root).resolve()
    cwd = Path.cwd().resolve()
    configured = os.environ.get('COWORK_ROOT')
    if configured:
        configured = Path(configured).resolve()
        script = ENTRY_SCRIPT
        if script.parent.name == 'cowork':
            invoked = script.parent.parent.resolve()
            if invoked != configured and not same_worktree_project(configured, invoked):
                raise CWError('COWORK_ROOT belongs to a different project; pass --root or unset COWORK_ROOT.')
    if args.command == 'init':
        return cwd
    if configured:
        return configured
    for p in (cwd, *cwd.parents):
        if (p / 'cowork/seats.tsv').is_file():
            return p
    raise CWError('No cowork/seats.tsv found; run cw init or use --root.')


def same_worktree_project(root, other):
    # Both must be checkout roots, not unrelated nested projects in one repo.
    for path in (root, other):
        top = read_git(path, 'rev-parse', '--show-toplevel')
        if not top or Path(top.strip()).resolve() != path:
            return False
    return any(Path(row['worktree']).resolve() == other
               for row in git_worktrees(root) if 'worktree' in row)


def trace(event, **fields):
    """Append opt-in JSONL diagnostics, including to a file outside the project."""
    path = os.environ.get('COWORK_TRACE')
    if not path:
        return
    path = Path(path)
    if not path.is_absolute():
        raise CWError('COWORK_TRACE must be an absolute file path.')
    entry = {'time': dt.datetime.now(dt.timezone.utc).isoformat(timespec='milliseconds'),
             'pid': os.getpid(), 'event': event, **fields}
    with path.open('a', encoding='utf-8') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        stream.write(json.dumps(entry, ensure_ascii=False) + '\n')
        stream.flush()


@contextmanager
def directory_lock(directory, on_wait=None):
    # The directory survives atomic replacement of its tables. No lock file
    # is created on invalid requests or no-match applies.
    fd = os.open(directory, os.O_RDONLY)
    try:
        if on_wait is None:
            fcntl.flock(fd, fcntl.LOCK_EX)
        else:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                on_wait()
                fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def strip_ansi(screen):
    return re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', screen)


def git_run(root, *args, text=True):
    return subprocess.run(['git', '--no-optional-locks', '-C', str(root), *args],
                          text=text, capture_output=True)


def read_git(root, *args, return_code=False):
    """Optional, read-only Git queries shared by the advisory checks."""
    try:
        result = git_run(root, *args, text=False)
        return result.returncode if return_code else (os.fsdecode(result.stdout) if result.returncode == 0 else None)
    except OSError:
        return None


def git_worktrees(root):
    output = read_git(root, 'worktree', 'list', '--porcelain', '-z') or ''
    # NUL records preserve paths containing whitespace, quotes or newlines.
    return [dict(field.partition(' ')[::2] for field in block.split('\0'))
            for block in output.rstrip('\0').split('\0\0') if block]
