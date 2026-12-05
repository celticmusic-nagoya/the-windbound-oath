"""Select changed JS/Python files and delegate syntax checks to existing TWO P0."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

from preflight import inspect

SUFFIXES = {'.js', '.mjs', '.cjs', '.py'}
EXCLUDED = {'vendor', 'node_modules', '.git', '__pycache__'}


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args])


def revision(root, value):
    if not re.fullmatch(r'[0-9a-f]{40}', value):
        raise ValueError('expected immutable SHA')
    if git(root, 'rev-parse', '--verify', value + '^{commit}').decode().strip() != value:
        raise ValueError('not exact commit')
    return value


def select(root, base, head):
    root = root.resolve(strict=True)
    if git(root, 'rev-parse', '--is-shallow-repository').strip() != b'false':
        raise ValueError('complete ancestry required')
    base, head = revision(root, base), revision(root, head)
    fork = git(root, 'merge-base', base, head).decode().strip()
    raw = git(root, 'diff', '--name-only', '-z', '--no-renames', '--diff-filter=ACMT', fork, head, '--')
    selected, skipped = [], []
    for name in map(os.fsdecode, filter(None, raw.split(b'\0'))):
        path = Path(name)
        if path.is_absolute() or '..' in path.parts:
            raise ValueError('unsafe Git path')
        if path.suffix not in SUFFIXES:
            continue
        if EXCLUDED.intersection(path.parts):
            skipped.append(name)
        else:
            selected.append(name)
    return selected, skipped


def run(root, base, head):
    root = root.resolve(strict=True)
    current = git(root, 'rev-parse', 'HEAD').decode().strip()
    # Inspect a clean, exact candidate checkout, not a dirty worktree or a guessed merge.
    if current != head or git(root, 'status', '--porcelain=v1', '-z', '--untracked-files=all'):
        raise ValueError('exact clean candidate checkout required')
    selected, skipped = select(root, base, head)
    results = []
    for name in selected:
        path = root / name
        try:
            if path.is_symlink() or any(p.is_symlink() for p in path.parents if p != root):
                raise ValueError('symlink source rejected')
            results.append(inspect(root, name))
        except (OSError, ValueError) as error:
            results.append({'path': name, 'status': 'FAIL', 'detail': str(error)})
    return {'scope': 'changed_js_python_syntax_only', 'base': base, 'head': head,
            'status': 'FAIL' if any(r['status'] != 'PASS' for r in results) else 'PASS' if results else 'NO_APPLICABLE_FILES',
            'excluded_paths': skipped, 'results': results}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--base', required=True)
    p.add_argument('--head', required=True)
    a = p.parse_args()
    try:
        report = run(a.root, a.base, a.head)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        report = {'status': 'FAIL', 'detail': str(error)}
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return int(report['status'] == 'FAIL')


if __name__ == '__main__':
    raise SystemExit(main())
