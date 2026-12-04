#!/usr/bin/env python3
"""TWO compact session sync receipt (read-only).

Thin wrapper over the existing authority checker (character_policy_preflight.py)
and the read-only PR/Actions REST views. It does not launch, write to GitHub,
take a lease or grant authority. A receipt is not writer authorization or QA.

  --hook                 never fail the caller; print AUTHORITY_UNVERIFIED instead
  --owner-pr N           show owner PR head and latest comment (repeatable)
  --check-active NAME    exit 3 if a queued/in-progress run whose workflow name
                         contains NAME already exists (duplicate-launch guard)
  --selftest             offline fixture tests
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import character_policy_preflight as pf  # noqa: E402  (existing authority checker)

CACHE = Path(os.environ.get("TWO_SYNC_CACHE", Path.home() / ".cache" / "two-session-sync"))
STALE_QUEUE_HOURS = 72


def decisions(agents_text, limit=6):
    seen = []
    for ident in re.findall(r"Decision `([A-Z0-9][A-Z0-9-]+)`", agents_text):
        if ident not in seen:
            seen.append(ident)
    return seen[:limit]


def authority(api=pf.api, live=pf.live, cache=CACHE):
    """Verified authority receipt; reuses a cached receipt when main HEAD is unchanged."""
    head = api("git/ref/heads/main")["object"]["sha"]
    cached = cache / head / "SYNC_AUTHORITY.json"
    if cached.is_file():
        rec = json.loads(cached.read_text())
        rec["reused_cache"] = True
        return rec
    files, start, end = live()
    rec = pf.check(files, start, end)
    rec["recent_decisions"] = decisions(files["AGENTS.md"][0].decode("utf-8"))
    cached.parent.mkdir(parents=True, exist_ok=True)
    cached.write_text(json.dumps(rec, ensure_ascii=False, indent=1))
    rec["reused_cache"] = False
    return rec


def active_runs(api=pf.api, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    out = []
    for status in ("in_progress", "queued"):
        for r in api(f"actions/runs?status={status}&per_page=50").get("workflow_runs", []):
            created = dt.datetime.fromisoformat(r["created_at"].replace("Z", "+00:00"))
            age_h = (now - created).total_seconds() / 3600
            out.append({"id": r["id"], "status": status, "name": r["name"],
                        "branch": r["head_branch"], "head_sha": r["head_sha"][:12],
                        "stale": status == "queued" and age_h > STALE_QUEUE_HOURS})
    return out


def owner_pr(n, api=pf.api):
    pr = api(f"pulls/{int(n)}")
    comments = api(f"issues/{int(n)}/comments?per_page=100")
    last = comments[-1] if comments else None
    return {"number": pr["number"], "state": pr["state"], "merged": pr.get("merged", False),
            "draft": pr.get("draft", False), "branch": pr["head"]["ref"],
            "head_sha": pr["head"]["sha"], "updated_at": pr["updated_at"],
            "latest_comment": None if not last else {
                "id": last["id"], "at": last["created_at"],
                "excerpt": re.sub(r"\s+", " ", last["body"])[:240]}}


def render(rec, runs, prs):
    lines = [f"TWO_SYNC main={rec['main_sha']} cache_reuse={rec['reused_cache']}",
             f"character_decision={rec['decision_id']}",
             "recent_decisions=" + ",".join(rec.get("recent_decisions", [])),
             "authority_blobs=" + ",".join(f"{Path(p).name}:{s[:10]}" for p, s in rec["blob_shas"].items())]
    live = [r for r in runs if not r["stale"]]
    lines.append(f"active_runs={len(live)} stale_queued={len(runs) - len(live)}")
    lines += [f"  run {r['id']} {r['status']} {r['name']} @{r['branch']} {r['head_sha']}" for r in live]
    for p in prs:
        c = p["latest_comment"]
        lines.append(f"owner_pr #{p['number']} {p['state']} merged={p['merged']} draft={p['draft']} "
                     f"{p['branch']} {p['head_sha'][:12]} upd={p['updated_at']}")
        if c:
            lines.append(f"  last_comment {c['id']} {c['at']}: {c['excerpt']}")
    lines.append("NOTE read-only receipt; not writer authorization, QA or adoption. "
                 "Next: AGENTS.md §Production-First v6 c/ok/qa/sync/status + .agents/skills/two-session-bootstrap.")
    return "\n".join(lines)


def selftest():
    import tempfile
    head = "c" * 40
    ident = "TWO-CHARACTER-HYBRID-20261201"
    agents = (f"Decision `TWO-NEW-20261204` x Decision `{ident}` Decision `TWO-NEW-20261204`").encode()
    dec = {"decision_id": ident, "primary": "VRoid_Studio", "routine_resolution_escalation": False,
           "retain_existing_gates": True}

    def pack(raw):
        return raw, pf.git_blob(raw)
    files = {p: pack(ident.encode()) for p in pf.PATHS}
    files["AGENTS.md"] = pack(agents)
    files[pf.PATHS[2]] = pack(json.dumps({pf.KEY: dec, "task_start_reconciliation": {"character_decision_id": ident}}).encode())
    files[pf.PATHS[3]] = pack(json.dumps({pf.KEY: dec}).encode())
    calls = {"live": 0}
    now = dt.datetime(2026, 12, 5, tzinfo=dt.timezone.utc)
    runs = {"in_progress": [{"id": 1, "name": "Morwen body", "head_branch": "b", "head_sha": "d" * 40,
                             "created_at": "2026-12-04T15:00:00Z"}],
            "queued": [{"id": 2, "name": "pages build", "head_branch": "main", "head_sha": "e" * 40,
                        "created_at": "2026-10-09T14:00:00Z"}]}

    def api(path):
        if path == "git/ref/heads/main":
            return {"object": {"sha": head}}
        m = re.match(r"actions/runs\?status=(\w+)", path)
        if m:
            return {"workflow_runs": runs[m.group(1)]}
        if path.startswith("pulls/"):
            return {"number": 9, "state": "open", "draft": True, "head": {"ref": "x", "sha": "f" * 40},
                    "updated_at": "2026-12-04T00:00:00Z"}
        if path.startswith("issues/"):
            return [{"id": 5, "created_at": "2026-12-04T00:00:00Z", "body": "Next:\n W1"}]
        raise AssertionError(path)

    def live():
        calls["live"] += 1
        return files, head, head
    ok = []
    with tempfile.TemporaryDirectory() as tmp:
        cache = Path(tmp)
        a = authority(api, live, cache)
        assert a["recent_decisions"] == ["TWO-NEW-20261204", ident] and not a["reused_cache"]
        b = authority(api, live, cache)
        assert b["reused_cache"] and calls["live"] == 1
        ok.append("same-HEAD cache reuse")
        files_bad = dict(files)
        files_bad["AGENTS.md"] = (b"old", files["AGENTS.md"][1])
        try:
            authority(api, lambda: (files_bad, "a" * 40, "a" * 40), cache / "n")
        except ValueError:
            ok.append("blob mismatch rejected")
        else:
            raise AssertionError("accepted changed bytes")
        try:
            authority(api, lambda: (files, head, "b" * 40), cache / "m")
        except ValueError:
            ok.append("moved main rejected")
        else:
            raise AssertionError("accepted moved main")
    r = active_runs(api, now)
    assert [x["stale"] for x in r] == [False, True]
    ok.append("stale queue separated")
    assert has_active(r, "morwen") and not has_active(r, "pages")
    ok.append("duplicate guard")
    txt = render(a, r, [owner_pr(9, api)])
    assert "active_runs=1 stale_queued=1" in txt and "last_comment 5" in txt
    ok.append("render")
    print("PASS:", len(ok), ok)


def has_active(runs, name):
    return any(name.lower() in r["name"].lower() and not r["stale"] for r in runs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hook", action="store_true")
    ap.add_argument("--owner-pr", type=int, action="append", default=[])
    ap.add_argument("--check-active")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    try:
        rec = authority()
        runs = active_runs()
        prs = [owner_pr(n) for n in a.owner_pr]
    except Exception as exc:  # fail closed for protected writes, open for session start
        print(f"AUTHORITY_UNVERIFIED: {type(exc).__name__}: {exc}. Block affected protected writes; "
              "continue only safe independent work.")
        sys.exit(0 if a.hook else 1)
    print(render(rec, runs, prs))
    if a.check_active and has_active(runs, a.check_active):
        print(f"DUPLICATE_ACTIVE_RUN: {a.check_active}")
        sys.exit(3)


if __name__ == "__main__":
    main()
