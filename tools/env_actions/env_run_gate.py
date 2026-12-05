#!/usr/bin/env python3
"""TWO shared environment execution gate (candidate, TWO-ENV-P9-R2).

One request file per execution: tools/env_actions/requests/<request_id>.json on an
existing owner branch. The shared workflow .github/workflows/two-env-blender-run.yml
calls `plan` to decide, per request, what may run and where outputs may go. It reuses
existing pieces only: tools/production_qa/install_blender_530.sh (pinned Blender 5.3.0),
the existing private Git transport pattern of two-native-edit-cross-run.yml
(TWO_CHECKPOINT_WRITE_TOKEN, credential helper, RUNNER_TEMP) and binreg receipt fields.
It is not a new engine, writer, lease or approval system.

Per-request controls (all mandatory, fail closed):
  source     repo / commit / path / sha256 / visibility (public|private)
  inputs     extra pinned inputs (public URL + sha256 + licence, e.g. Poly Haven CC0)
  owner_pr / asset / writer   one asset per request; concurrency group = asset
  script     repo path + git blob sha at the pushed commit, args
  outputs    private_dest (repo/branch/prefix) and/or public_artifact (bool)
  approval_ref               required for any private source or private destination;
                             must be listed in the approvals file read from MAIN
Decisions:
  RUN_PUBLIC   all inputs public + script pinned -> may run and upload a public artifact
               only if outputs.public_artifact and every input licence is redistributable
  RUN_PRIVATE  private source or destination with a main-listed approval matching
               asset + source prefix + destination + owner PR exactly
  BLOCKED_*    anything else; nothing is downloaded, nothing is uploaded
"""
import json
import re
import sys
from pathlib import Path, PurePosixPath

PRIVATE_REPO = "celticmusic-nagoya/the-windbound-oath-handoff"
PUBLIC_REPO = "celticmusic-nagoya/the-windbound-oath"
REDISTRIBUTABLE = {"CC0-1.0", "TWO-original-public-code"}
HEX40, HEX64 = re.compile(r"^[0-9a-f]{40}$"), re.compile(r"^[0-9a-f]{64}$")
ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,80}$")
ALLOWED_HOSTS = ("https://dl.polyhaven.org/file/ph-assets/",)


class Blocked(Exception):
    pass


def need(cond, code):
    if not cond:
        raise Blocked(code)


def safe_rel(p):
    pp = PurePosixPath(p or "")
    return bool(p) and not pp.is_absolute() and ".." not in pp.parts and "\\" not in p


def validate(req):
    need(isinstance(req, dict) and req.get("schema") == "two-env-run/1", "BLOCKED_SCHEMA")
    for k in ("request_id", "asset", "writer"):
        need(isinstance(req.get(k), str) and ID.match(req[k]), "BLOCKED_FIELD_" + k.upper())
    need(isinstance(req.get("owner_pr"), int) and req["owner_pr"] > 0, "BLOCKED_OWNER_PR")
    src = req.get("source")
    need(isinstance(src, dict) and src.get("visibility") in ("public", "private"), "BLOCKED_SOURCE")
    need(src.get("repo") in (PUBLIC_REPO, PRIVATE_REPO), "BLOCKED_SOURCE_REPO")
    need((src["repo"] == PRIVATE_REPO) == (src["visibility"] == "private"), "BLOCKED_SOURCE_VISIBILITY")
    need(HEX40.match(src.get("commit", "")) and HEX64.match(src.get("sha256", "")) and safe_rel(src.get("path")),
         "BLOCKED_SOURCE_PIN")
    for i in req.get("inputs", []):
        need(isinstance(i, dict) and HEX64.match(i.get("sha256", "")) and safe_rel(i.get("dest"))
             and isinstance(i.get("url"), str) and i["url"].startswith(ALLOWED_HOSTS)
             and isinstance(i.get("licence"), str), "BLOCKED_INPUT_PIN")
    s = req.get("script")
    need(isinstance(s, dict) and safe_rel(s.get("path")) and s["path"].startswith("tools/")
         and HEX40.match(s.get("blob", "")) and isinstance(s.get("args", []), list)
         and all(isinstance(x, str) for x in s.get("args", [])), "BLOCKED_SCRIPT_PIN")
    need(req.get("blender") == "5.3.0", "BLOCKED_BLENDER_VERSION")
    o = req.get("outputs")
    need(isinstance(o, dict) and isinstance(o.get("public_artifact"), bool), "BLOCKED_OUTPUTS")
    d = o.get("private_dest")
    if d is not None:
        need(isinstance(d, dict) and d.get("repo") == PRIVATE_REPO and safe_rel(d.get("prefix"))
             and d["prefix"].startswith("production/") and isinstance(d.get("branch"), str)
             and d["branch"] not in ("main", "master") and ID.match(d["branch"].replace("/", "-")),
             "BLOCKED_PRIVATE_DEST")
    need(d is not None or o["public_artifact"], "BLOCKED_NO_OUTPUT_ROUTE")
    return req


def approved(req, approvals):
    """Exact match against approvals read from main; no wildcard beyond a source path prefix."""
    src, d = req["source"], req["outputs"].get("private_dest") or {}
    for a in approvals.get("approvals", []):
        if (a.get("approval_ref") == req.get("approval_ref") and a.get("asset") == req["asset"]
                and a.get("owner_pr") == req["owner_pr"] and a.get("status") == "active"
                and src["path"].startswith(a.get("source_prefix", "\0"))
                and (not d or (d.get("branch") == a.get("dest_branch")
                               and d["prefix"].startswith(a.get("dest_prefix", "\0"))))):
            return True
    return False


def plan(req, approvals, blob_at_head):
    """Return the decision dict. blob_at_head: git blob sha of script path at the pushed commit."""
    try:
        validate(req)
        need(blob_at_head == req["script"]["blob"], "BLOCKED_SCRIPT_BLOB_MISMATCH")
        private = req["source"]["visibility"] == "private" or req["outputs"].get("private_dest") is not None
        if private:
            need(isinstance(req.get("approval_ref"), str) and req["approval_ref"].startswith("https://github.com/"),
                 "BLOCKED_NEEDS_PROTECTED_TRANSFER_APPROVAL")
            need(approved(req, approvals), "BLOCKED_NEEDS_PROTECTED_TRANSFER_APPROVAL")
        publish = req["outputs"]["public_artifact"]
        if publish:
            need(req["source"]["visibility"] == "public", "BLOCKED_PUBLIC_OUTPUT_FROM_PRIVATE_INPUT")
            need(all(i["licence"] in REDISTRIBUTABLE for i in req.get("inputs", [])), "BLOCKED_INPUT_LICENCE")
        return {"decision": "RUN_PRIVATE" if private else "RUN_PUBLIC", "request_id": req["request_id"],
                "asset": req["asset"], "owner_pr": req["owner_pr"], "writer": req["writer"],
                "public_artifact": publish, "private_dest": req["outputs"].get("private_dest"),
                "concurrency": "two-env-" + req["asset"]}
    except Blocked as exc:
        return {"decision": str(exc), "request_id": req.get("request_id") if isinstance(req, dict) else None,
                "public_artifact": False, "private_dest": None}


def selftest():
    blob = "b" * 40
    base = {"schema": "two-env-run/1", "request_id": "qual-cc0-001", "asset": "cliff-s1", "writer": "claude",
            "owner_pr": 421, "blender": "5.3.0",
            "source": {"repo": PUBLIC_REPO, "visibility": "public", "commit": "c" * 40, "path": "tools/x.py",
                       "sha256": "d" * 64},
            "inputs": [{"url": ALLOWED_HOSTS[0] + "a.jpg", "sha256": "e" * 64, "dest": "in/a.jpg",
                        "licence": "CC0-1.0"}],
            "script": {"path": "tools/env_actions/qual.py", "blob": blob, "args": []},
            "outputs": {"public_artifact": True}}
    priv = json.loads(json.dumps(base))
    priv.update(source={"repo": PRIVATE_REPO, "visibility": "private", "commit": "c" * 40,
                        "path": "production/p8/cliff/x.blend", "sha256": "d" * 64},
                outputs={"public_artifact": False, "private_dest": {"repo": PRIVATE_REPO,
                         "branch": "claude/env-p9", "prefix": "production/p9/cliff/"}},
                approval_ref="https://github.com/o/r/pull/421#issuecomment-1")
    appr = {"approvals": [{"approval_ref": priv["approval_ref"], "asset": "cliff-s1", "owner_pr": 421,
                           "status": "active", "source_prefix": "production/p8/cliff/",
                           "dest_branch": "claude/env-p9", "dest_prefix": "production/p9/cliff/"}]}
    cases = []

    def case(name, req, approvals, b, want):
        got = plan(req, approvals, b)["decision"]
        assert got == want, (name, got, want)
        cases.append(name)

    def mut(r, f):
        r = json.loads(json.dumps(r))
        f(r)
        return r
    case("public CC0 run", base, {}, blob, "RUN_PUBLIC")
    case("script blob drift", base, {}, "f" * 40, "BLOCKED_SCRIPT_BLOB_MISMATCH")
    case("private without approval", priv, {}, blob, "BLOCKED_NEEDS_PROTECTED_TRANSFER_APPROVAL")
    case("private approved exact", priv, appr, blob, "RUN_PRIVATE")
    case("approval for other asset", mut(priv, lambda r: r.update(asset="village-f01")), appr, blob,
         "BLOCKED_NEEDS_PROTECTED_TRANSFER_APPROVAL")
    case("approval other source", mut(priv, lambda r: r["source"].update(path="production/p8/rilde/x.zip")), appr,
         blob, "BLOCKED_NEEDS_PROTECTED_TRANSFER_APPROVAL")
    case("approval other dest", mut(priv, lambda r: r["outputs"]["private_dest"].update(branch="other")), appr,
         blob, "BLOCKED_NEEDS_PROTECTED_TRANSFER_APPROVAL")
    case("revoked approval", priv, {"approvals": [dict(appr["approvals"][0], status="revoked")]}, blob,
         "BLOCKED_NEEDS_PROTECTED_TRANSFER_APPROVAL")
    case("private input public artifact", mut(priv, lambda r: r["outputs"].update(public_artifact=True)), appr, blob,
         "BLOCKED_PUBLIC_OUTPUT_FROM_PRIVATE_INPUT")
    case("visibility/repo mismatch", mut(base, lambda r: r["source"].update(visibility="private")), appr, blob,
         "BLOCKED_SOURCE_VISIBILITY")
    case("unknown host", mut(base, lambda r: r["inputs"][0].update(url="https://example.com/a.jpg")), {}, blob,
         "BLOCKED_INPUT_PIN")
    case("non-redistributable input", mut(base, lambda r: r["inputs"][0].update(licence="unknown")), {}, blob,
         "BLOCKED_INPUT_LICENCE")
    case("path traversal", mut(base, lambda r: r["inputs"][0].update(dest="../x")), {}, blob, "BLOCKED_INPUT_PIN")
    case("dest main branch", mut(priv, lambda r: r["outputs"]["private_dest"].update(branch="main")), appr, blob,
         "BLOCKED_PRIVATE_DEST")
    case("wrong blender", mut(base, lambda r: r.update(blender="5.2.4")), {}, blob, "BLOCKED_BLENDER_VERSION")
    case("no output route", mut(base, lambda r: r["outputs"].update(public_artifact=False)), {}, blob,
         "BLOCKED_NO_OUTPUT_ROUTE")
    case("script outside tools", mut(base, lambda r: r["script"].update(path="x.py")), {}, blob,
         "BLOCKED_SCRIPT_PIN")
    print("PASS", len(cases), cases)


def main(argv):
    if argv[1:] == ["--selftest"]:
        return selftest()
    _, cmd, req_path, approvals_path, blob = argv
    need(cmd == "plan", "usage: plan REQUEST APPROVALS_FROM_MAIN BLOB_AT_HEAD")
    approvals = json.loads(Path(approvals_path).read_text()) if Path(approvals_path).is_file() else {}
    print(json.dumps(plan(json.loads(Path(req_path).read_text()), approvals, blob)))


if __name__ == "__main__":
    main(sys.argv)
