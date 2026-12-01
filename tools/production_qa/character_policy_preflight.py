"""Read-only current character policy check. No launch, asset write, or authority grant."""
import argparse
import base64
import hashlib
import json
import os
import tempfile
import re
import sys
import urllib.request
from pathlib import Path

REPO = "celticmusic-nagoya/the-windbound-oath"
PATHS = ["AGENTS.md","docs/production/SESSION_CONTINUITY_INDEX.md","docs/policy/POLICY_REGISTRY.json","docs/policy/PRODUCTION_RULES.json","docs/policy/HYBRID_CUSTOM_CHARACTER_PRODUCTION_V7_20261127.md","docs/policy/MANDATORY_PREWORK_RULE_RECONCILIATION_20261123.md"]
KEY = "character_multi_tool_quality_research"
def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def check(files, head, final_head, receipt=None):
    need(isinstance(head, str) and re.fullmatch(r"[0-9a-f]{40}", head) and head == final_head, "STALE_OR_MOVED_MAIN")
    need(set(files) == set(PATHS), "MISSING_AUTHORITY_FILES")
    texts, hashes = {}, {}
    for p in PATHS:
        raw, declared = files[p]
        need(git_blob(raw) == declared, "BLOB_MISMATCH: " + p)
        texts[p], hashes[p] = raw.decode("utf-8"), declared
    registry = json.loads(texts[PATHS[2]])
    rules = json.loads(texts[PATHS[3]])
    decision = registry[KEY]
    need(decision == rules[KEY], "REGISTRY_RULES_MISMATCH")
    ident = decision["decision_id"]
    need(isinstance(ident, str) and re.fullmatch(r"TWO-CHARACTER-HYBRID-[0-9]{8}", ident), "UNKNOWN_DECISION_FORMAT")
    need(registry["task_start_reconciliation"]["character_decision_id"] == ident, "STALE_RECONCILIATION")
    need(all(ident in texts[p] for p in PATHS if not p.endswith(".json")), "STALE_TEXT_POLICY")
    need(decision["primary"] == "VRoid_Studio" and decision["routine_resolution_escalation"] is False and decision["retain_existing_gates"] is True, "UNRECOGNIZED_METHOD_REVIEW_REQUIRED")
    out = {"schema":"two.character.authority.v1","decision_id":ident,"main_sha":head,"blob_shas":hashes}
    if receipt is not None:
        need(receipt == out, "STALE_OR_INCOMPLETE_RECEIPT")
    return out

def api(path):
    headers = {"Accept":"application/vnd.github+json","User-Agent":"TWO-character-authority-readonly"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request("https://api.github.com/repos/" + REPO + "/" + path, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as res:
        return json.load(res)

def live():
    head = api("git/ref/heads/main")["object"]["sha"]
    files = {}
    for p in PATHS:
        a = api("contents/" + p + "?ref=" + head)
        need(a["type"] == "file" and a["encoding"] == "base64", "INVALID_SOURCE: " + p)
        files[p] = (base64.b64decode(a["content"]), a["sha"])
    return files, head, api("git/ref/heads/main")["object"]["sha"]

def export_snapshot(root, files, receipt):
    """Preserve exact verified bytes by revision; publish a pointer only on success."""
    root.mkdir(parents=True, exist_ok=True)
    dest = root / receipt["main_sha"]
    for path in PATHS:
        raw, declared = files[path]
        target = dest / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            need(target.is_file() and target.read_bytes() == raw, "EXISTING_SNAPSHOT_MISMATCH: " + path)
        else:
            with target.open("xb") as stream:
                stream.write(raw)
        need(git_blob(target.read_bytes()) == declared, "SNAPSHOT_READBACK_MISMATCH")
    encoded = (json.dumps(receipt,ensure_ascii=False,indent=2)+"\n").encode()
    immutable = dest / "CURRENT_AUTHORITY.json"
    if immutable.exists():
        need(immutable.read_bytes() == encoded, "EXISTING_RECEIPT_MISMATCH")
    else:
        with immutable.open("xb") as stream:
            stream.write(encoded)
    with tempfile.NamedTemporaryFile(dir=root, prefix=".authority-", delete=False) as stream:
        stream.write(encoded)
        pending = Path(stream.name)
    try:
        os.replace(pending, root / "CURRENT_AUTHORITY.json")
    finally:
        if pending.exists():
            pending.unlink()
    return dest

def selftest():
    head = "a"*40
    ident = "TWO-CHARACTER-HYBRID-20261201"
    decision = {"decision_id":ident,"primary":"VRoid_Studio","routine_resolution_escalation":False,"retain_existing_gates":True}
    def pack(raw): return raw, git_blob(raw)
    files = {p:pack(ident.encode()) for p in PATHS}
    files[PATHS[2]] = pack(json.dumps({KEY:decision,"task_start_reconciliation":{"character_decision_id":ident}}).encode())
    files[PATHS[3]] = pack(json.dumps({KEY:decision}).encode())
    receipt = check(files, head, head)
    need(check(files, head, head, receipt)==receipt,"receipt")
    tests = []
    def reject(name, f, h=head, end=head, rec=None):
        try: check(f,h,end,rec)
        except (ValueError, KeyError, TypeError): tests.append(name)
        else: raise AssertionError("accepted: "+name)
    reject("main moved",files,end="b"*40)
    reject("missing file",{p:v for p,v in files.items() if p!=PATHS[0]})
    reject("changed bytes",{**files,PATHS[0]:(b"old",files[PATHS[0]][1])})
    reject("old text",{**files,PATHS[0]:pack(b"old")})
    reject("different machine rules",{**files,PATHS[3]:pack(json.dumps({KEY:{**decision,"primary":"old"}}).encode())})
    reject("old receipt",files,rec={**receipt,"main_sha":"b"*40})
    reject("missing receipt fields",files,rec={"decision_id":ident})
    reject("old decision",files,rec={**receipt,"decision_id":"OLD"})
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        dest = export_snapshot(root,files,receipt)
        need(all(git_blob((dest/path).read_bytes()) == files[path][1] for path in PATHS),"export readback")
        need(json.loads((root/"CURRENT_AUTHORITY.json").read_text()) == receipt,"pointer readback")
        need(export_snapshot(root,files,receipt) == dest,"repeat export")
        (dest/PATHS[0]).write_bytes(b"changed")
        try: export_snapshot(root,files,receipt)
        except ValueError: tests.append("changed local snapshot")
        else: raise AssertionError("accepted modified snapshot")
    print("PASS: 5 positive +",len(tests),"negative cases",tests)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--selftest",action="store_true")
    p.add_argument("--verify-receipt",type=Path)
    p.add_argument("--local-root",type=Path,help="Static QA only; not a live synchronization receipt")
    p.add_argument("--export-dir",type=Path,help="Save exact verified live policies by revision and a current receipt pointer")
    args=p.parse_args()
    if args.selftest:
        selftest();return
    if args.local_root:
        need(not args.verify_receipt and not args.export_dir,"LOCAL_CHECK_NOT_LIVE")
        files={}
        for path in PATHS:
            raw=(args.local_root/path).read_bytes()
            files[path]=(raw,git_blob(raw))
        check(files,"0"*40,"0"*40)
        print("STATIC_POLICY_CONSISTENCY_PASS_NOT_LIVE")
        return
    files,head,end=live()
    receipt=json.loads(args.verify_receipt.read_text()) if args.verify_receipt else None
    verified = check(files,head,end,receipt)
    if args.export_dir:
        export_snapshot(args.export_dir,files,verified)
    print(json.dumps(verified,ensure_ascii=False,indent=2))

if __name__=="__main__":
    try: main()
    except Exception as exc:
        print("AUTHORITY_BLOCKED:",str(exc),file=sys.stderr)
        sys.exit(1)
