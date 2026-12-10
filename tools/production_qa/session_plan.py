"""Production OS local checkpoint planner; no remote execution or lease acquisition."""
import hashlib
from pathlib import Path

def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(1048576),b''): h.update(b)
    return h.hexdigest()

def _checkpoint_valid(root, stage, record):
    # An unreadable or malformed receipt is not a completed stage.
    if not isinstance(record, dict) or record.get('fingerprint') != stage['fingerprint'] or record.get('reopened') is not True:
        return False
    name=record.get('path')
    if not isinstance(name, str) or not name:
        return False
    rel=Path(name)
    # Match the existing durable checkpoint path contract (portable relative paths).
    if (rel.is_absolute() or '\\' in name or any(part in ('', '.', '..', '.git') for part in name.split('/'))
            or any(ch in name for ch in '\r\n\t\0')
            or name == 'ledger.json' or name.startswith(('ledger.json/', 'quarantine/'))):
        return False
    try:
        p=(root/rel).resolve()
        return p.is_relative_to(root) and p.is_file() and sha(p)==record.get('sha256')
    except (OSError, ValueError, RuntimeError):
        return False

def ready(stages, completed, root, remaining, reserve):
    ids={s['id'] for s in stages}
    if len(ids)!=len(stages): raise ValueError('duplicate stage')
    resolved=set(); pending=list(stages)
    while pending:
        batch=[s for s in pending if set(s['deps'])<=resolved]
        if not batch: raise ValueError('cyclic or missing dependency')
        for s in batch: resolved.add(s['id']); pending.remove(s)
    root=root.resolve()
    valid=set()
    pending=list(stages)
    while pending:
        batch=[s for s in pending if not (set(s['deps']) & {x['id'] for x in pending})]
        for s in batch:
            pending.remove(s)
            if set(s['deps'])<=valid and _checkpoint_valid(root,s,completed.get(s['id'])): valid.add(s['id'])
    return [s['id'] for s in stages if s['id'] not in valid and set(s['deps'])<=valid and s.get('qualified') is True and 0<s['seconds']<=remaining-reserve]
