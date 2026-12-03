"""Recognized startup menus and folder-trust dialogs."""

import hashlib
import json
from pathlib import Path
import re
import shlex
import sys
import time

from . import core, herdr


def approval_menu(screen, agent):
    # Strip terminal styling and box borders, but retain selection markers.
    screen = core.strip_ansi(screen)
    lines = [line.strip().strip('│┃').strip() for line in screen.splitlines()]
    options = []
    for line in lines:
        match = re.match(r'([>❯›●◉→*]?)[ \t]*(\d+)[.)][ \t]+(.+)', line)
        if match:
            options.append((bool(match[1]), match[3]))
        elif agent in ('claude', 'agy'):
            # Claude and agy list their trust options without numbers.
            match = re.fullmatch(r'([>❯›●◉→*]?)[ \t]*(No, exit|Yes, I trust (?:this folder|the files))', line, re.I)
            if match:
                options.append((bool(match[1]), match[2]))
    return lines, options


def codex_update_keys(screen):
    lines, options = approval_menu(screen, 'codex')
    if not any(re.match(r'^Update available\b', line) for line in lines):
        return None
    # Only the complete known menu is safe to navigate or confirm.
    if [choice for _, choice in options] != ['Update now', 'Skip', 'Skip until next version']:
        return None
    selected = [i for i, (marked, _) in enumerate(options) if marked]
    if len(selected) != 1:
        return None
    offset = 1 - selected[0]
    return ['down' if offset > 0 else 'up'] * abs(offset) + ['enter']


def skip_codex_update(name, screen, approved, deadline):
    identity = ('codex-update', name)
    keys = codex_update_keys(screen)
    if keys is None or identity in approved:
        return False
    if keys != ['enter']:
        herdr.hc('keys', name, *keys[:-1], '--json', deadline=deadline)
        # Never confirm the update if navigation was dropped or the menu
        # changed. Wait briefly for the exact Skip choice to be selected.
        for delay in (0, 0.2, 0.2):
            if delay:
                time.sleep(min(delay, herdr.startup_remaining(name, deadline)))
            screen = herdr.hc('read', name, '--lines', '0', raw=True, deadline=deadline)
            if codex_update_keys(screen) == ['enter']:
                break
        else:
            block_approval(name, screen, True)
    approved.add(identity)
    herdr.hc('keys', name, 'enter', '--json', deadline=deadline)
    return True


def approval_keys(root, screen, agent, cwd=None, require_selected=False):
    if agent not in core.APPROVALS:
        return None
    lines, options = approval_menu(screen, agent)
    screen = '\n'.join(lines)
    if not options:
        return None
    # Require the displayed directory itself, not merely a root substring in
    # prose (or a different directory with the root as a path prefix).
    # Claude omits the path in its compact menu; require its observed current
    # directory, never the launch folder or an empty/relative fallback.
    folders = []
    for line in lines:
        value = re.sub(r'^(?:Working directory|Current directory|Directory|Folder|Path|Workspace)\s*:\s*', '', line, flags=re.I)
        value = value.strip('`\"\' ')
        if value.startswith('/'):
            folders.append(Path(value).resolve())
    trust = (bool(re.search(r'\btrust\b', screen, re.I)) and
             bool(re.search(r'\b(folder|directory|workspace|files)\b', screen, re.I)) and
             (folders == [root] or
              (not folders and agent == 'claude' and isinstance(cwd, str) and
               Path(cwd).is_absolute() and Path(cwd).resolve() == root)))
    mode = 'trust' if trust else 'permission'
    if not trust:
        # Only agy's captured dialog has established command boundaries.
        # Do not infer a command from reason text, prior output, or a wrapped
        # region: every line between the two markers belongs to the request.
        if agent != 'agy' or lines.count('Requesting permission for:') != 1 or lines.count('Run this command?') != 1:
            return None
        start, end = lines.index('Requesting permission for:'), lines.index('Run this command?')
        if end != start + 2:
            return None
        command = lines[start + 1]
        if not command.startswith('cowork/cw ') or '$(' in command or '`' in command:
            return None
        try:
            lexer = shlex.shlex(command, posix=True, punctuation_chars=';&|<>')
            lexer.whitespace_split = True
            tokens = list(lexer)
        except ValueError:
            return None
        if any(re.fullmatch(r'[;&|<>]+', token) for token in tokens):
            return None
    pattern = core.APPROVALS[agent][mode]
    candidates = [i for i, (_, text) in enumerate(options)
                  if re.search(pattern, text, re.I) and
                  not re.search(r"\b(no|not|don't|do not|parent|all folders)\b", text, re.I)]
    if len(candidates) != 1:
        return None
    selected = [i for i, (marked, _) in enumerate(options) if marked]
    if len(selected) > 1 or (require_selected and len(selected) != 1):
        return None
    current = selected[0] if selected else 0
    offset = candidates[0] - current
    return ['down' if offset > 0 else 'up'] * abs(offset) + ['enter']


def block_approval(name, screen, pressed):
    herdr.print_screen_tail(screen)
    print(f'Blocked: inspect {name}; hc keys {name} <keys> requires a user decision for this prompt.', file=sys.stderr)
    detail = 'approval keys were already pressed; inspect before retrying.' if pressed else 'no keys were pressed.'
    raise core.Blocked(f'{name} requires user input; {detail}')


def claude_trust_identity(root, name, screen):
    _, options = approval_menu(screen, 'claude')
    choices = tuple(sorted(' '.join(text.split()).casefold() for _, text in options))
    if 'no, exit' not in choices or not any(re.fullmatch(r'yes, i trust (?:this folder|the files)', text) for text in choices):
        return None
    return ('claude-trust', name, str(root.resolve()), choices)


def claude_keys_pressed(seen, name):
    return any(isinstance(entry, tuple) and len(entry) > 1 and entry[1] == name and
               entry[0] in ('claude-trust', 'claude-navigation') for entry in seen or ())


def approve_claude_trust(root, name, seen, screen, deadline, required, repeats):
    seen = set() if seen is None else seen
    stable_screen, stable_since = screen, time.monotonic()
    navigation_screen, navigation_keys, navigation_identity = None, None, None
    attempts, pressed = 0, claude_keys_pressed(seen, name)
    while True:
        time.sleep(min(1, herdr.startup_remaining(name, deadline)))
        herdr.startup_remaining(name, deadline)
        screen = herdr.hc('read', name, '--lines', '0', raw=True, deadline=deadline)
        info = herdr.terminal(herdr.hc('get', name, '--json', deadline=deadline))
        cwd = (info.get('foreground') or {}).get('cwd')
        keys = approval_keys(root, screen, 'claude', cwd, require_selected=True)
        if isinstance(cwd, str) and Path(cwd).is_absolute() and not Path(cwd).resolve().is_relative_to(root.resolve()):
            keys = None
        identity = claude_trust_identity(root, name, screen)
        confirmed = identity is not None and identity in seen
        status = (info.get('status') or {}).get('state')
        if info.get('state') == 'finished':
            decision = 'exit'
        elif status in ('working', 'idle', 'done'):
            decision = 'ready'
        elif status not in ('blocked', None) or keys is None or identity is None or confirmed:
            decision = 'blocked'
        elif navigation_screen is None:
            # Live rechecks dropped even the first navigation key. Require
            # two seconds of unchanged, validated dialog before any input.
            if screen != stable_screen:
                stable_screen, stable_since = screen, time.monotonic()
            decision = ('defer' if time.monotonic() - stable_since < 2 else
                        'keys' if keys == ['enter'] else 'navigate')
        elif identity != navigation_identity:
            decision = 'blocked'
        elif keys == ['enter']:
            decision = 'keys'
        elif screen == navigation_screen and keys[:-1] == navigation_keys and attempts < 3:
            decision = 'navigate'
        else:
            decision = 'blocked'
        core.trace('approve.decision', name=name, agent='claude', cwd=cwd, keys=keys,
              keys_none=keys is None, screen_seen=confirmed, repeats=repeats,
              required=required, decision=decision, stage='confirm' if attempts else 'settle',
              navigation_attempts=attempts, stable_age=time.monotonic() - stable_since,
              prompt_id=identity, screen_sha1=hashlib.sha1(screen.encode('utf-8')).hexdigest())
        if decision == 'exit':
            raise core.TerminalExited(f'{name} stopped: {json.dumps(info)}')
        if decision == 'ready':
            return True
        if decision == 'blocked':
            block_approval(name, screen, pressed)
        if decision == 'defer':
            continue
        if decision == 'navigate':
            navigation_screen, navigation_keys, navigation_identity = screen, keys[:-1], identity
            attempts += 1
            pressed = True
            seen.add(('claude-navigation', *identity[1:]))
            herdr.hc('keys', name, *navigation_keys, '--json', deadline=deadline)
            continue
        # Confirmation history is separate from navigation, terminal-specific,
        # and insensitive to styling, selection changes or whitespace redraws.
        seen.add(identity)
        herdr.hc('keys', name, 'enter', '--json', deadline=deadline)
        return True


def approve(root, name, agent=None, seen=None, screen=None, required=True, deadline=None, repeats=0, allowed_folder=None):
    deadline = time.monotonic() + core.STARTUP_TIMEOUT if deadline is None else deadline
    if screen is None:
        screen = herdr.hc('read', name, '--lines', '0', raw=True, deadline=deadline)
    cwd = None
    if agent is None or agent == 'claude':
        info = herdr.terminal(herdr.hc('get', name, '--json', deadline=deadline))
        cwd = (info.get('foreground') or {}).get('cwd')
        status = info.get('status') or {}
        if agent is None:
            # Codex's startup trust screen has no status. A known nonblocked
            # status still prevents explicit approve from typing into a session.
            if info.get('status') is None or status.get('state') == 'blocked':
                foreground = (info.get('foreground') or {}).get('argv') or []
                argv = info.get('argv') or []
                # Launches use env followed by KEY=value entries and then
                # the executable. Never identify an adapter from task text.
                if argv and Path(argv[0]).name == 'env':
                    argv = argv[1:]
                    while argv and '=' in argv[0]:
                        argv = argv[1:]
                candidates = [foreground[0] if foreground else '', status.get('app') or '', argv[0] if argv else '']
                agent = next((Path(candidate).name for candidate in candidates if Path(candidate).name in core.APPROVALS), None)
    keys = approval_keys(root, screen, agent, cwd)
    if keys is None and allowed_folder is not None:
        folder = core.inside(root, allowed_folder)
        keys = approval_keys(folder, screen, agent, cwd)
        if keys is not None:
            # Pin the matched folder for Claude's stability and CWD guards.
            root = folder
    if agent == 'claude' and (info.get('state') == 'finished' or status.get('state') not in ('blocked', None)):
        keys = None
    identity = claude_trust_identity(root, name, screen) if agent == 'claude' else screen
    screen_seen = seen is not None and identity in seen
    decision = ('defer' if keys is None and not required else
                'blocked' if keys is None or screen_seen else 'keys')
    core.trace('approve.decision', name=name, agent=agent, cwd=cwd, keys=keys,
          keys_none=keys is None, screen_seen=screen_seen, repeats=repeats,
          required=required, decision=decision,
          screen_sha1=hashlib.sha1(screen.encode('utf-8')).hexdigest())
    if keys is None and not required:
        return False
    if keys is None or screen_seen:
        block_approval(name, screen, claude_keys_pressed(seen, name) if agent == 'claude' else bool(seen))
    if agent == 'claude':
        return approve_claude_trust(root, name, seen, screen, deadline, required, repeats)
    if seen is not None:
        seen.add(screen)
    herdr.hc('keys', name, *keys, '--json', deadline=deadline)
    return True
