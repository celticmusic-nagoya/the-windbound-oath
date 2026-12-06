"""Shared environment protected transport adapter, candidate.
No live credential is read by this module's selftest. No authorization or lease takeover.
A reviewed main contract and an existing writer fence are prerequisites for live use.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/binary_registry"))
sys.path.insert(0, str(ROOT / "tools/production_qa"))
import twoput as br
from shared_asset_lease import assert_reservation
from shared_session_contract import asset_key

PUBLIC = "celticmusic-nagoya/the-windbound-oath"
VAULT = PUBLIC + "-handoff"
OWNERS = {421, 364, 482}
HEX40 = re.compile(r"[a-f0-9]{40}")
HEX64 = re.compile(r"[a-f0-9]{64}")
SAFE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,240}")
MAX = 95 * 1024 * 1024

def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def safe_path(v):
    return (isinstance(v, str) and SAFE.fullmatch(v) and
            all(p not in ("", ".", "..") for p in v.split("/")))

def digest(p):
    return br.file_digests(p)

def git(cwd, *args, out=None):
    return subprocess.run(["git", "-C", str(cwd), *args], check=True,
                          stdout=out if out is not None else subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=180).stdout

def restore(repo, commit, path, blob, sha, dest):
    """Exact tree entry plus actual Git blob and SHA-256, no checkout or external execution."""
    need(HEX40.fullmatch(commit) and HEX40.fullmatch(blob) and HEX64.fullmatch(sha)
         and safe_path(path), "SOURCE_PIN_INVALID")
    entry = git(repo, "ls-tree", "-z", commit, "--", path)
    need(entry == ("100644 blob " + blob + "\t" + path + "\0").encode()
         or entry == ("100755 blob " + blob + "\t" + path + "\0").encode(), "SOURCE_TREE_MISMATCH")
    size = int(git(repo, "cat-file", "-s", blob))
    need(0 < size <= MAX, "SOURCE_SIZE_LIMIT")
    need(not dest.exists(), "SOURCE_DEST_EXISTS")
    with dest.open("xb") as f:
        git(repo, "cat-file", "blob", blob, out=f)
    need(digest(dest) == (size, sha, blob), "SOURCE_READBACK_MISMATCH")
    return dest

def extract_native(source, member, sha, dest):
    """Only one exact member; no extractall, path traversal or unchecked ZIP expansion."""
    need(safe_path(member) and member.endswith(".blend") and HEX64.fullmatch(sha), "ZIP_MEMBER_PIN")
    with zipfile.ZipFile(source) as z:
        found = [i for i in z.infolist() if i.filename == member]
        need(len(found) == 1 and 0 < found[0].file_size <= MAX, "ZIP_MEMBER_MISSING_OR_SIZE")
        need((found[0].external_attr >> 16) & 0o170000 != 0o120000, "ZIP_SYMLINK")
        with z.open(found[0]) as inp, dest.open("xb") as out:
            remaining = found[0].file_size
            while remaining:
                block = inp.read(min(1048576, remaining))
                need(bool(block), "ZIP_SHORT")
                out.write(block); remaining -= len(block)
            need(not inp.read(1), "ZIP_SIZE_MISMATCH")
    need(digest(dest)[1] == sha, "ZIP_NATIVE_SHA")
    return dest

def validate_profile(p, reviewed):
    """Profile bytes come from the vault; reviewed scope is separately fixed on main.
    Do not infer writer migration, publication approval or scope from caller fields.
    """
    need(type(p) is dict and type(reviewed) is dict, "PROFILE_SCHEMA")
    need(reviewed.get("enabled") is True and reviewed.get("writer_migrated") is True
         and reviewed.get("independent_review") is True, "BLOCKED_REVIEW_OR_WRITER")
    for k in ("owner_pr", "asset_id", "owner_head", "operation", "approval_ref"):
        need(p.get(k) == reviewed.get(k), "PROFILE_SCOPE_" + k)
    need(type(p["owner_pr"]) is int and p["owner_pr"] in OWNERS, "OWNER_SCOPE")
    asset_key(p["asset_id"])
    need(HEX40.fullmatch(p["owner_head"]) and HEX40.fullmatch(p["source"]["commit"])
         and HEX40.fullmatch(p["source"]["blob"]) and HEX64.fullmatch(p["source"]["sha256"])
         and safe_path(p["source"]["path"]) and p["source"]["path"].startswith("production/"), "SOURCE_PIN")
    need(p["source"]["repo"] == VAULT and p["outputs"]["repo"] == VAULT
         and p["outputs"]["public_artifact"] is False, "PRIVATE_ONLY")
    need(p["outputs"]["branch"] == reviewed["dest_branch"]
         and p["outputs"]["prefix"] == reviewed["dest_prefix"]
         and safe_path(p["outputs"]["branch"]) and p["outputs"]["branch"] not in ("main", "master", "gh-pages")
         and safe_path(p["outputs"]["prefix"]) and p["outputs"]["prefix"].startswith("production/"), "DEST_SCOPE")
    need(p["operation"] in ("restore-reopen", "village-hollow", "forest-contact", "cliff-inventory"), "UNKNOWN_OPERATION")
    need(p["approval_ref"].startswith("https://github.com/"), "APPROVAL_REF")
    need(p["source"].get("member") is None or
         (safe_path(p["source"]["member"]) and HEX64.fullmatch(p["source"]["native_sha256"])), "MEMBER_SCOPE")
    if p["operation"] == "cliff-inventory":
        need(p["owner_pr"] == 421 and p["asset_id"] == "LIND-CLIFF", "INVENTORY_OWNER_SCOPE")
        source = p["source"]
        need(source["path"].endswith(".blend") and "member" not in source
             and "native_sha256" not in source, "INVENTORY_DIRECT_SOURCE")
        need(p.get("dependencies", []) == [], "INVENTORY_DEPENDENCY_TRANSFER")
    return p

def bind_profile(raw, reviewed, script_blob):
    """Bind the entire private profile to reviewed main metadata, never a caller's approval."""
    need(type(raw) is bytes and 0 < len(raw) <= 65536, "PROFILE_BYTES")
    need(HEX64.fullmatch(reviewed.get("profile_sha256", "")) and
         hashlib.sha256(raw).hexdigest() == reviewed["profile_sha256"], "PROFILE_SHA_MISMATCH")
    need(HEX40.fullmatch(reviewed.get("script_blob", "")) and
         script_blob == reviewed["script_blob"], "SCRIPT_BLOB_MISMATCH")
    return validate_profile(json.loads(raw), reviewed)


def private_request(profile, out, run, *, require_native=True, failure=False):
    """Generate binreg request; private-only, unique run prefix, no overwrite or PR."""
    need(re.fullmatch(r"[1-9][0-9]*", str(run)), "RUN_ID")
    files = []
    for f in sorted(out.iterdir()):
        need(f.is_file() and not f.is_symlink() and safe_path(f.name)
             and f.suffix in (".blend", ".png", ".json", ".txt"), "UNEXPECTED_OUTPUT")
        size, sha, blob = digest(f)
        need(0 < size <= MAX and not br.deep_check(f), "OUTPUT_FORMAT_OR_SIZE")
        dest = profile["outputs"]["prefix"] + "/run-" + str(run) + ("/failure/" if failure else "/") + f.name
        entry = {"src": str(f), "dest": dest, "size": size, "sha256": sha, "git_blob": blob,
                 "approval": "candidate-private", "approval_ref": profile["approval_ref"],
                 "rights": "TWO scoped protected production; no public distribution"}
        need(not br.gate(entry, "private"), "BINREG_PRIVATE_GATE")
        files.append(entry)
    need(files and (not require_native or any(f["dest"].endswith(".blend") for f in files)), "MISSING_NATIVE_OUTPUT")
    return {"schema": br.SCHEMA, "repo": VAULT, "branch": profile["outputs"]["branch"],
            "visibility": "private", "agent": "github-actions", "task": "TWO-ENV-PROTECTED",
            "pr": {"open": False, "automerge": False}, "files": files}

def selftest():
    import copy
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        subprocess.run(["git", "init", "-q", str(d)], check=True)
        (d / "production").mkdir()
        source = d / "production/fixture.bin"
        source.write_bytes(b"synthetic private transport fixture\n")
        git(d, "add", "production/fixture.bin")
        git(d, "-c", "user.name=QA", "-c", "user.email=qa@example.invalid", "commit", "-qm", "fixture")
        commit = git(d, "rev-parse", "HEAD").decode().strip()
        _, sha, blob = digest(source)
        p = {"owner_pr": 364, "asset_id": "LIND-BUILD", "owner_head": "a"*40,
             "operation": "restore-reopen", "approval_ref": "https://github.com/example/review",
             "source": {"repo": VAULT, "commit": commit, "path": "production/fixture.bin", "blob": blob, "sha256": sha},
             "outputs": {"repo": VAULT, "branch": "test/fixture", "prefix": "production/test", "public_artifact": False}}
        q = {k:p[k] for k in ("owner_pr","asset_id","owner_head","operation","approval_ref")}
        q.update(enabled=True, writer_migrated=True, independent_review=True,
                 dest_branch="test/fixture", dest_prefix="production/test")
        validate_profile(p,q)
        raw=json.dumps(p,sort_keys=True).encode()
        q.update(profile_sha256=hashlib.sha256(raw).hexdigest(),script_blob="e"*40)
        bind_profile(raw,q,"e"*40)
        restore(d,commit,p["source"]["path"],blob,sha,d/"restored.bin")
        need((d/"restored.bin").read_bytes()==source.read_bytes(), "fixture readback")
        cases = ["exact private profile", "exact source restore", "profile bytes and script pin"]
        def rejected(name, fn):
            try: fn()
            except (ValueError, KeyError, TypeError, FileExistsError): cases.append(name)
            else: raise AssertionError(name)
        rejected("profile bytes drift", lambda:bind_profile(raw+b" ",q,"e"*40))
        rejected("script blob drift", lambda:bind_profile(raw,q,"f"*40))
        for key in ("enabled","writer_migrated","independent_review"):
            rejected(key, lambda key=key: validate_profile(p,dict(q,**{key:False})))
        for name, change in (
            ("owner drift", lambda x:x.update(owner_pr=421)),
            ("unregistered asset", lambda x:x.update(asset_id="OTHER")),
            ("public output", lambda x:x["outputs"].update(public_artifact=True)),
            ("destination drift", lambda x:x["outputs"].update(branch="main")),
            ("source escape", lambda x:x["source"].update(path="production/../x")),
            ("source repo drift", lambda x:x["source"].update(repo=PUBLIC)),
            ("script operation drift", lambda x:x.update(operation="arbitrary")),
        ):
            x=copy.deepcopy(p);change(x);rejected(name,lambda x=x:validate_profile(x,q))
        rejected("wrong blob",lambda:restore(d,commit,p["source"]["path"],"b"*40,sha,d/"bad"))
        rejected("wrong sha",lambda:restore(d,commit,p["source"]["path"],blob,"c"*64,d/"bad2"))
        rejected("no overwrite",lambda:restore(d,commit,p["source"]["path"],blob,sha,d/"restored.bin"))
        z=d/"fixture.zip"
        with zipfile.ZipFile(z,"w") as zz: zz.writestr("native/fixture.blend",source.read_bytes())
        extract_native(z,"native/fixture.blend",sha,d/"native.blend")
        cases.append("exact zip member SHA")
        rejected("zip escape",lambda:extract_native(z,"../x.blend",sha,d/"escape"))
        rejected("zip member mismatch",lambda:extract_native(z,"native/fixture.blend","b"*64,d/"wrong"))
        print("PROTECTED_CONTRACT_SELFTEST_PASS",len(cases))

if __name__ == "__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--selftest",action="store_true")
    a=ap.parse_args()
    if a.selftest:selftest()
    else:ap.error("reviewed live worker not enabled; use existing qualified public route")
