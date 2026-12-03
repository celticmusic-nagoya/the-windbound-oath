"""Read-only, explicit-file syntax preflight. Not a linter or production gate."""
import argparse
import hashlib
import json
import math
import pathlib
import subprocess
import sys


def inspect(root, relative):
    path = root / relative
    if pathlib.Path(relative).is_absolute() or '..' in pathlib.Path(relative).parts:
        raise ValueError('unsafe relative path')
    resolved = path.resolve()
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise ValueError('missing or external file')
    excluded = {'vendor', 'node_modules', '.git', '__pycache__'}
    if any(excluded.intersection(candidate.relative_to(root).parts) for candidate in (path, resolved)):
        raise ValueError('excluded path')
    content = path.read_bytes()
    report = {'path': relative, 'sha256': hashlib.sha256(content).hexdigest()}
    try:
        if path.suffix == '.py':
            compile(content, relative, 'exec', dont_inherit=True)
        elif path.suffix == '.json':
            def unique(pairs):
                result = {}
                for key, value in pairs:
                    if key in result:
                        raise ValueError('duplicate JSON key: ' + key)
                    result[key] = value
                return result
            def nonfinite(value):
                raise ValueError('non-finite JSON value: ' + value)
            def finite_float(value):
                parsed = float(value)
                if not math.isfinite(parsed):
                    nonfinite(value)
                return parsed
            json.loads(content, object_pairs_hook=unique, parse_constant=nonfinite, parse_float=finite_float)
        elif path.suffix in {'.js', '.mjs', '.cjs', '.sh'}:
            command = ['bash', '-n', str(path)] if path.suffix == '.sh' else ['node', '--check', str(path)]
            result = subprocess.run(command, capture_output=True, text=True, timeout=15)
            if result.returncode:
                raise ValueError(result.stderr.strip() or 'nonzero exit')
        else:
            raise ValueError('unsupported file type')
        report['status'] = 'PASS'
    except (OSError, ValueError, SyntaxError, subprocess.TimeoutExpired) as error:
        report.update(status='FAIL', detail=str(error))
    if path.read_bytes() != content:
        report.update(status='FAIL', detail='input changed during check')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=pathlib.Path, required=True)
    parser.add_argument('files', nargs='+')
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    reports = []
    for name in dict.fromkeys(args.files):
        try:
            reports.append(inspect(root, name))
        except (OSError, ValueError) as error:
            reports.append({'path': name, 'status': 'FAIL', 'detail': str(error)})
    print(json.dumps({'scope': 'syntax_only', 'results': reports}, indent=2))
    return 0 if reports and all(r['status'] == 'PASS' for r in reports) else 1


if __name__ == '__main__':
    sys.exit(main())
