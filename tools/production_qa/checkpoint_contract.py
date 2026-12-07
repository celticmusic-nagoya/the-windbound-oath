"""Q10 candidate offline package verifier. No network or production authorization."""
import hashlib, io, json, math, os, re, stat, zipfile
from pathlib import Path
NATIVE='checkpoint.vroid'; META='receipt.json'; LIMIT=32*1024*1024
SCOPE='Q10_DISPOSABLE_STANDARD_NOT_ADOPTED'
def need(ok, reason):
    if not ok: raise ValueError(reason)
def sha(b): return hashlib.sha256(b).hexdigest()
def unique_json(raw):
    def pairs(seq):
        d={}
        for k,v in seq:
            need(k not in d,'duplicate JSON key'); d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=pairs)
def identity(run,revision):
    need(isinstance(run,str) and re.fullmatch(r'[1-9][0-9]{0,19}',run) is not None,'run identity')
    need(isinstance(revision,str) and re.fullmatch(r'[0-9a-f]{40}',revision) is not None and revision!='0'*40,'revision identity')
def zip_inventory(z, expanded, maximum, *, exact=None, stored=False):
    entries=z.infolist(); names=[v.filename for v in entries]
    need(0<len(entries)<=maximum and len(names)==len(set(names)),'ZIP member inventory')
    if exact is not None: need(set(names)==set(exact),'ZIP exact inventory')
    for v in entries:
        n=v.filename.rstrip('/')
        need(bool(n) and not n.startswith('/') and '\\' not in n and ':' not in n and all(part not in ('','.','..') for part in n.split('/')),'ZIP member path')
        mode=stat.S_IFMT(v.external_attr>>16)
        need(not (v.flag_bits&1) and mode in (0,stat.S_IFDIR if v.is_dir() else stat.S_IFREG),'ZIP member type')
        need(v.file_size>=0 and v.compress_size>=0,'ZIP member size')
        if stored:
            need(not v.is_dir() and v.compress_type==zipfile.ZIP_STORED and v.file_size==v.compress_size,'ZIP stored member')
    need(sum(v.file_size for v in entries)<=expanded,'native expansion bound')
    return names
def native_check(raw):
    need(0<len(raw)<=LIMIT,'native size')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=zip_inventory(z,128*1024*1024,2048)
        need('v1model/data.bin' in names and z.getinfo('v1model/data.bin').file_size>0,'native data')
        need(z.testzip() is None,'native CRC')
def edit_check(before,after,reopened):
    need(all(type(v) in (int,float) and math.isfinite(v) for v in (before,after,reopened)),'edit number')
    need(abs(before)<=.001 and abs(after-.05)<=.001 and .049<=after-before<=.051 and abs(reopened-after)<=.001,'disposable edit scope')
def package(raw,run,revision,before,after,reopened):
    identity(run,revision); native_check(raw)
    edit_check(before,after,reopened)
    receipt=dict(scope=SCOPE,producer_run=run,revision=revision,native_sha256=sha(raw),native_bytes=len(raw),control='Head Size',before=before,after=after,reopened=reopened)
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED) as z:
        for name,data in ((NATIVE,raw),(META,json.dumps(receipt,sort_keys=True,separators=(',',':')).encode())):
            info=zipfile.ZipInfo(name,(1980,1,1,0,0,0)); info.create_system=3; info.external_attr=(stat.S_IFREG|0o600)<<16
            z.writestr(info,data)
    return out.getvalue()
def verify(blob, *, run, revision, archive_sha, native_sha, size):
    identity(run,revision)
    need(type(size) is int and 0<size<=LIMIT+16384 and len(blob)==size,'archive size')
    need(sha(blob)==archive_sha,'archive digest')
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        entries=z.infolist()
        need(len(entries)==2 and {v.filename for v in entries}=={NATIVE,META},'archive members')
        for v in entries:
            need(stat.S_IFMT(v.external_attr>>16)==stat.S_IFREG and not (v.flag_bits&1),'archive member type')
            need(v.compress_type==zipfile.ZIP_STORED and v.file_size==v.compress_size,'archive compression')
            need(0<v.file_size<=(LIMIT if v.filename==NATIVE else 4096),'member size')
        need(z.testzip() is None,'archive CRC')
        raw=z.read(NATIVE); r=unique_json(z.read(META))
    need(set(r)=={'scope','producer_run','revision','native_sha256','native_bytes','control','before','after','reopened'},'receipt keys')
    need(r['scope']==SCOPE and r['producer_run']==run and r['revision']==revision and r['control']=='Head Size','receipt binding')
    need(type(r['native_bytes']) is int and r['native_bytes']==len(raw) and r['native_sha256']==native_sha==sha(raw),'native binding')
    edit_check(r['before'],r['after'],r['reopened'])
    native_check(raw); return raw,r

def restore(blob, target, **pins):
    raw,r=verify(blob,**pins)
    target=Path(target)
    need(target.parent.is_dir() and not target.parent.is_symlink() and not os.path.lexists(target),'restore target')
    # Independent exclusive stage. Retain incomplete stages as failure evidence.
    import tempfile
    fd,stage=tempfile.mkstemp(prefix='.q10-stage-',dir=target.parent)
    with os.fdopen(fd,'wb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    stage=Path(stage)
    need(sha(stage.read_bytes())==pins['native_sha'],'stage SHA')
    os.link(stage,target,follow_symlinks=False)
    need(target.read_bytes()==raw,'restore readback')
    return r
