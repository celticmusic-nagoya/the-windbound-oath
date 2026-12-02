#!/usr/bin/env python3
"""binreg / twoput — automatic binary registration for celticmusic-nagoya repositories.

Stdlib only. Routes (auto-selected by `probe`, overridable with --transport):
  git      authenticated git plumbing: blobless fetch -> hash-object -> commit-tree -> non-force push
  api      GitHub Git Data API: create_blob(base64) -> create_tree -> create_commit -> create/update ref
  inbox    chunked AI-to-AI handoff: SHA-256 manifested parts pushed (resumable) to binreg/inbox/<id>;
           the binreg-intake Action assembles, verifies, gates, commits, opens PR, runs QA, optional merge
  release  files > GIT_MAX: release asset upload + committed pointer JSON (release://TAG/NAME dest)
Every route: policy gate before any byte leaves the machine, git-blob SHA-1 + SHA-256 integrity,
dedupe (no commit when identical bytes already registered), post-write readback, JSON receipt.
Credentials are never printed or written; tokens come only from GITHUB_TOKEN/GH_TOKEN or the
environment's authenticated proxy / git credential helper.
"""
import argparse, base64, hashlib, json, os, pathlib, re, subprocess, sys, tempfile, time
import urllib.error, urllib.parse, urllib.request

SCHEMA = "binreg/1"
MiB = 1024 * 1024
GIT_MAX = 95 * MiB          # GitHub hard limit is 100 MiB per git object
API_MAX = 40 * MiB          # base64 JSON body stays well below API request limits
WARN_SIZE = 50 * MiB        # GitHub warns above 50 MiB
DEFAULT_PART = 4 * MiB
PUBLIC_OK = {"approved", "studio-wip-authorized"}
NATIVE_EXT = {".vroid", ".blend", ".blend1", ".psd", ".clip", ".kra", ".spp", ".ztl", ".max", ".ma", ".mb"}
DENY_NAME = re.compile(r"(^|/)(\.env(\..*)?|id_rsa.*|id_ed25519.*|.*\.pem|.*\.key|.*\.p12|.*\.pfx|credentials(\.json)?|\.npmrc|\.netrc|secrets?\.(json|ya?ml|txt))$", re.I)
SECRET_RE = re.compile(rb"(gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|xox[baprs]-[A-Za-z0-9-]{10,}|sk-[A-Za-z0-9]{32,})")
TEXT_SCAN_LIMIT = 8 * MiB
MAGIC = {
    ".png": [b"\x89PNG\r\n\x1a\n"], ".jpg": [b"\xff\xd8\xff"], ".jpeg": [b"\xff\xd8\xff"],
    ".gif": [b"GIF87a", b"GIF89a"], ".glb": [b"glTF"], ".vrm": [b"glTF"], ".zip": [b"PK\x03\x04", b"PK\x05\x06"],
    ".ogg": [b"OggS"], ".flac": [b"fLaC"], ".pdf": [b"%PDF"], ".blend": [b"BLENDER"],
    ".vroid": [b"PK\x03\x04"],
}
BINARY_EXT = set(MAGIC) | {".webp", ".wav", ".mp4", ".mov", ".webm", ".mp3", ".m4a", ".fbx", ".obj", ".bin",
                           ".exr", ".hdr", ".tga", ".tif", ".tiff", ".ktx2", ".basis", ".7z", ".gz"} | NATIVE_EXT


class BinregError(Exception):
    pass


# ---------------------------------------------------------------- hashing
def file_digests(path):
    """Return (size, sha256, git_blob_sha1) streaming."""
    p = pathlib.Path(path)
    size = p.stat().st_size
    s256, s1 = hashlib.sha256(), hashlib.sha1(b"blob %d\0" % size)
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(MiB), b""):
            s256.update(chunk); s1.update(chunk)
    return size, s256.hexdigest(), s1.hexdigest()


def bytes_digests(data):
    return len(data), hashlib.sha256(data).hexdigest(), hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


# ---------------------------------------------------------------- content checks
def magic_ok(path, head):
    ext = pathlib.Path(path).suffix.lower()
    if ext == ".webp":
        return head[:4] == b"RIFF" and head[8:12] == b"WEBP"
    if ext == ".wav":
        return head[:4] == b"RIFF" and head[8:12] == b"WAVE"
    if ext in (".mp4", ".mov", ".m4a"):
        return head[4:8] == b"ftyp"
    if ext == ".mp3":
        return head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0)
    sigs = MAGIC.get(ext)
    return True if not sigs else any(head.startswith(s) for s in sigs)


def deep_check(path):
    """Format-level integrity beyond magic bytes. Returns list of problems."""
    import struct, zipfile, zlib
    p, probs = pathlib.Path(path), []
    ext = p.suffix.lower()
    with open(p, "rb") as fh:
        head = fh.read(64)
    if not magic_ok(p, head):
        probs.append("magic-mismatch:%s" % ext)
        return probs
    try:
        if ext in (".zip", ".vroid"):
            with zipfile.ZipFile(p) as z:
                bad = z.testzip()
                if bad:
                    probs.append("zip-crc:%s" % bad)
        elif ext in (".glb", ".vrm"):
            ver, length = struct.unpack("<II", head[4:12])
            if ver != 2 or length != p.stat().st_size:
                probs.append("glb-header-length")
        elif ext == ".png":
            data = p.read_bytes()
            i = 8
            while i < len(data):
                ln, typ = struct.unpack(">I4s", data[i:i + 8])
                if zlib.crc32(data[i + 4:i + 8 + ln]) & 0xFFFFFFFF != struct.unpack(">I", data[i + 8 + ln:i + 12 + ln])[0]:
                    probs.append("png-crc:%s" % typ.decode("latin1")); break
                i += 12 + ln
                if typ == b"IEND":
                    break
            else:
                probs.append("png-no-IEND")
        elif ext in (".webp", ".wav"):
            riff = struct.unpack("<I", head[4:8])[0]
            if riff + 8 != p.stat().st_size:
                probs.append("riff-length")
    except Exception as exc:  # malformed structure
        probs.append("parse-error:%s" % type(exc).__name__)
    return probs


def secret_scan(path):
    p = pathlib.Path(path)
    if p.stat().st_size > TEXT_SCAN_LIMIT and p.suffix.lower() in BINARY_EXT:
        return False
    with open(p, "rb") as fh:
        return bool(SECRET_RE.search(fh.read(TEXT_SCAN_LIMIT)))


def gate(entry, visibility):
    """Policy gate. visibility: public|private|internal. Returns list of violations (empty = pass)."""
    dest = entry["dest"]
    errs = []
    name = dest.split("://", 1)[-1]
    if DENY_NAME.search(name):
        errs.append("denied-name")
    if ".." in name.split("/") or name.startswith("/"):
        errs.append("unsafe-path")
    if name.startswith(".github/workflows/"):
        errs.append("workflow-path-not-binary-route")
    src = entry.get("src")
    if src and secret_scan(src):
        errs.append("secret-pattern")
    if visibility != "private":
        if entry.get("approval") not in PUBLIC_OK:
            errs.append("unapproved-for-public:%s" % entry.get("approval"))
        if not entry.get("approval_ref"):
            errs.append("missing-approval_ref")
        if not entry.get("rights"):
            errs.append("missing-rights")
        if pathlib.PurePosixPath(name).suffix.lower() in NATIVE_EXT and not entry.get("public_native_approval_ref"):
            errs.append("native-original-public-blocked")
    return errs


# ---------------------------------------------------------------- GitHub REST
class GH:
    def __init__(self, repo, api="https://api.github.com"):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo or ""):
            raise BinregError("bad repo")
        self.repo, self.api = repo, api
        self.token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

    def call(self, method, path, body=None, raw=False, ok404=False, data=None, ctype=None, host=None, tries=4):
        url = path if path.startswith("https://") else ("%s/repos/%s" % (self.api, self.repo)) + ("/" + path.lstrip("/") if path else "")
        if urllib.parse.urlsplit(url).hostname not in ("api.github.com", "uploads.github.com"):
            raise BinregError("refusing non-GitHub host")
        hdr = {"Accept": "application/vnd.github.raw" if raw else "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "binreg/1"}
        if self.token:
            hdr["Authorization"] = "Bearer " + self.token
        payload = data
        if body is not None:
            payload = json.dumps(body).encode(); hdr["Content-Type"] = "application/json"
        elif data is not None:
            hdr["Content-Type"] = ctype or "application/octet-stream"
        for attempt in range(tries):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, data=payload, headers=hdr, method=method), timeout=300) as r:
                    out = r.read()
                    return out if raw else (json.loads(out) if out else {})
            except urllib.error.HTTPError as e:
                if e.code == 404 and ok404:
                    return None
                if e.code in (429, 500, 502, 503, 504) and attempt + 1 < tries:
                    time.sleep(min(30, 2 ** attempt * 2)); continue
                msg = e.read()[:300].decode("utf8", "replace")
                raise BinregError("HTTP %s %s %s: %s" % (e.code, method, path.split("?")[0], msg)) from None
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                if attempt + 1 < tries:
                    time.sleep(min(30, 2 ** attempt * 2)); continue
                raise BinregError("network %s %s: %s" % (method, path.split("?")[0], type(e).__name__)) from None

    def visibility(self):
        d = self.call("GET", "")
        return d.get("visibility") or ("private" if d.get("private") else "public"), d.get("default_branch", "main"), d.get("permissions", {})

    def ref_sha(self, branch):
        d = self.call("GET", "git/ref/heads/" + urllib.parse.quote(branch), ok404=True)
        return d["object"]["sha"] if d else None

    def tree_entry_sha(self, tree_sha, path, cache):
        parts, cur = path.split("/"), tree_sha
        for i, part in enumerate(parts):
            key = cur
            if key not in cache:
                cache[key] = {e["path"]: e for e in self.call("GET", "git/trees/" + cur)["tree"]}
            ent = cache[key].get(part)
            if ent is None:
                return None
            if i == len(parts) - 1:
                return ent["sha"] if ent["type"] == "blob" else None
            if ent["type"] != "tree":
                return None
            cur = ent["sha"]
        return None


# ---------------------------------------------------------------- probe
def run(cmd, cwd=None, env=None, check=True, inp=None):
    r = subprocess.run(cmd, cwd=cwd, env=env, input=inp, capture_output=True)
    if check and r.returncode:
        raise BinregError("%s failed (%d): %s" % (cmd[0:3], r.returncode, r.stderr.decode("utf8", "replace")[-400:]))
    return r.stdout.decode("utf8", "replace").strip()


def probe(repo, write_test=False):
    res = {"schema": SCHEMA, "repo": repo, "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "checks": {}}
    c = res["checks"]
    c["python"] = sys.version.split()[0]
    try:
        c["git_binary"] = run(["git", "--version"])
        head = run(["git", "ls-remote", "https://github.com/%s" % repo, "HEAD"])
        c["git_read"] = bool(head)
    except Exception as e:
        c["git_binary"] = c.get("git_binary") or False; c["git_error"] = str(e)[:200]
    gh = GH(repo)
    try:
        vis, default, perms = gh.visibility()
        c.update(api_read=True, visibility=vis, default_branch=default, api_push_permission=bool(perms.get("push")))
    except Exception as e:
        c.update(api_read=False, api_error=str(e)[:200])
    if write_test and c.get("api_read"):
        try:
            d = gh.call("POST", "git/blobs", {"content": base64.b64encode(b"binreg probe\n").decode(), "encoding": "base64"})
            c["api_create_blob"] = d.get("sha") == bytes_digests(b"binreg probe\n")[2]
        except Exception as e:
            c["api_create_blob"] = False; c["api_blob_error"] = str(e)[:200]
    if write_test and c.get("git_read"):
        c["git_push"] = git_push_probe(repo)
    try:
        gh.call("GET", "actions/runs?per_page=1"); c["actions_read"] = True
    except Exception:
        c["actions_read"] = False
    order = []
    if c.get("git_push"):
        order.append("git")
    if c.get("api_create_blob"):
        order.append("api")
    if order:
        order.append("inbox")          # chunked parts travel over git or api; intake runs in Actions
    if c.get("api_create_blob"):
        order.append("release")        # release assets need REST write (uploads.github.com)
    else:
        c["release_note"] = "release route not available here; >95MiB files go via inbox->Actions or an API-capable executor"
    order.append("manual-last-resort")
    res["route_order"] = order
    return res


def git_push_probe(repo):
    """Prove authenticated git write without leaving refs: `git push --dry-run` runs the authenticated
    receive-pack handshake (GitHub rejects it without push rights) but creates nothing."""
    d = tempfile.mkdtemp(prefix="binreg-probe-")
    try:
        run(["git", "init", "-q"], cwd=d)
        tree = run(["git", "hash-object", "-t", "tree", "-w", "--stdin"], cwd=d, inp=b"")
        commit = run(["git", "-c", "commit.gpgsign=false", "commit-tree", tree, "-m", "binreg probe"], cwd=d)
        r = subprocess.run(["git", "push", "--dry-run", "https://github.com/%s" % repo,
                            "%s:refs/heads/binreg/probe-dry-run" % commit], cwd=d, capture_output=True)
        return r.returncode == 0
    except Exception:
        return False


# ---------------------------------------------------------------- manifest
def load_request(path):
    req = json.loads(pathlib.Path(path).read_text())
    if req.get("schema") != SCHEMA:
        raise BinregError("schema must be %s" % SCHEMA)
    base = pathlib.Path(path).parent
    for f in req["files"]:
        if "src" in f:
            f["src"] = str((base / f["src"]).resolve()) if not os.path.isabs(f["src"]) else f["src"]
        size, s256, s1 = file_digests(f["src"])
        if f.get("sha256") and f["sha256"] != s256:
            raise BinregError("declared sha256 mismatch for %s" % f["dest"])
        f.update(size=size, sha256=s256, git_blob=s1)
    if not re.fullmatch(r"[A-Za-z0-9._/-]+", req["branch"]) or req["branch"] in ("main", "master", "gh-pages"):
        raise BinregError("branch must be a work branch (not main/master/gh-pages)")
    return req


def plan(req, visibility):
    out = []
    for f in req["files"]:
        errs = gate(f, visibility)
        if f["dest"].startswith("release://"):
            route = "release"
        elif f["size"] > GIT_MAX:
            route = "release-required"; errs.append("size>git-max:use release://TAG/NAME dest")
        else:
            route = "auto"
        out.append({"dest": f["dest"], "size": f["size"], "sha256": f["sha256"], "route": route, "violations": errs,
                    "warn": ["size>50MiB"] if f["size"] > WARN_SIZE else []})
    return out


def receipt_path(req):
    rid = hashlib.sha256(json.dumps(sorted((f["dest"], f["sha256"]) for f in req["files"])).encode()).hexdigest()[:16]
    return rid, ".binreg/receipts/%s-%s.json" % (time.strftime("%Y%m%d"), rid)


def make_receipt(req, rid, transport, repo, visibility):
    return {"schema": SCHEMA, "id": rid, "repo": repo, "visibility": visibility, "branch": req["branch"], "base": req.get("base"),
            "transport": transport, "agent": req.get("agent", os.environ.get("BINREG_AGENT", "unknown")),
            "task": req.get("task", ""), "automerge": bool(req.get("pr", {}).get("automerge")),
            "pr_title": req.get("pr", {}).get("title"), "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "files": [{k: f.get(k) for k in ("dest", "size", "sha256", "git_blob", "approval", "approval_ref", "rights",
                                             "public_native_approval_ref", "source", "release_url", "pointer") if f.get(k) is not None}
                      for f in req["files"]]}


# ---------------------------------------------------------------- git transport
def git_commit_push(repo, base, branch, items, message, workdir=None, remote=None):
    """items: list of (dest, local_path). Non-force push; one rebuild retry on race. Returns (commit|None, parent)."""
    url = remote or "https://github.com/%s" % repo
    d = workdir or tempfile.mkdtemp(prefix="binreg-git-")
    run(["git", "init", "-q"], cwd=d)
    env = dict(os.environ, GIT_INDEX_FILE=os.path.join(d, ".binreg-index"))
    for attempt in range(2):
        has_branch = bool(run(["git", "ls-remote", "--heads", url, branch], cwd=d))
        src_ref = branch if has_branch else base
        run(["git", "fetch", "-q", "--depth", "1", "--filter=blob:none", url, src_ref], cwd=d)
        parent = run(["git", "rev-parse", "FETCH_HEAD"], cwd=d)
        run(["git", "read-tree", parent], cwd=d, env=env)
        for dest, path in items:
            sha = run(["git", "hash-object", "-w", path], cwd=d)
            run(["git", "update-index", "--add", "--cacheinfo", "100644,%s,%s" % (sha, dest)], cwd=d, env=env)
        tree = run(["git", "write-tree"], cwd=d, env=env)
        if tree == run(["git", "rev-parse", parent + "^{tree}"], cwd=d):
            return None, parent
        commit = run(["git", "commit-tree", tree, "-p", parent, "-m", message], cwd=d)
        r = subprocess.run(["git", "push", "-q", url, "%s:refs/heads/%s" % (commit, branch)], cwd=d, capture_output=True)
        if r.returncode == 0:
            return commit, parent
        if attempt == 0 and b"rejected" in r.stderr + r.stdout:
            continue
        raise BinregError("git push failed: %s" % r.stderr.decode("utf8", "replace")[-400:])
    raise BinregError("git push lost race twice")


# ---------------------------------------------------------------- api transport
def api_commit(gh, base, branch, items, message, log=print):
    """items: list of (dest, local_path or bytes). Resumable: existing blobs are not re-uploaded."""
    tip = gh.ref_sha(branch)
    create = tip is None
    parent = tip or gh.ref_sha(base)
    if not parent:
        raise BinregError("base ref not found")
    base_tree = gh.call("GET", "git/commits/" + parent)["tree"]["sha"]
    cache, tree_items = {}, []
    for dest, src in items:
        data = src if isinstance(src, bytes) else pathlib.Path(src).read_bytes()
        _, _, blob = bytes_digests(data)
        if gh.tree_entry_sha(base_tree, dest, cache) == blob:
            log("  = unchanged %s" % dest); continue
        if gh.call("GET", "git/blobs/" + blob, ok404=True) is None:
            if len(data) > API_MAX:
                raise BinregError("%s exceeds API_MAX; use git or inbox route" % dest)
            got = gh.call("POST", "git/blobs", {"content": base64.b64encode(data).decode(), "encoding": "base64"})["sha"]
            if got != blob:
                raise BinregError("server blob sha %s != local %s for %s" % (got, blob, dest))
            log("  + uploaded %s (%d bytes, blob %s)" % (dest, len(data), blob[:12]))
        else:
            log("  ~ blob already on server %s" % dest)
        tree_items.append({"path": dest, "mode": "100644", "type": "blob", "sha": blob})
    if not tree_items:
        return None, parent
    tree = gh.call("POST", "git/trees", {"base_tree": base_tree, "tree": tree_items})["sha"]
    commit = gh.call("POST", "git/commits", {"message": message, "tree": tree, "parents": [parent]})["sha"]
    if create:
        gh.call("POST", "git/refs", {"ref": "refs/heads/" + branch, "sha": commit})
    else:
        gh.call("PATCH", "git/refs/heads/" + urllib.parse.quote(branch), {"sha": commit, "force": False})
    return commit, parent


def commit_items(gh, transport, base, branch, items, msg, remote=None, log=print):
    """Dispatch to git or api transport. items: (dest, path|bytes)."""
    if transport == "api":
        return api_commit(gh, base, branch, items, msg, log)
    tmpd = tempfile.mkdtemp(prefix="binreg-items-")
    paths = []
    for dest, src in items:
        if isinstance(src, bytes):
            fp = os.path.join(tmpd, hashlib.sha1(dest.encode()).hexdigest()); pathlib.Path(fp).write_bytes(src); src = fp
        paths.append((dest, src))
    return git_commit_push(gh.repo, base, branch, paths, msg, remote=remote)


# ---------------------------------------------------------------- release transport
def release_upload(gh, tag, name, path, target):
    rel = gh.call("GET", "releases/tags/" + urllib.parse.quote(tag), ok404=True)
    if rel is None:
        for r in gh.call("GET", "releases?per_page=100"):
            if r.get("tag_name") == tag:
                rel = r; break
    if rel is None:
        rel = gh.call("POST", "releases", {"tag_name": tag, "target_commitish": target, "name": tag, "draft": True,
                                           "body": "binreg large-file store (draft; not a public distribution)"})
    size, s256, _ = file_digests(path)
    for a in rel.get("assets", []):
        if a["name"] == name:
            if a.get("digest") == "sha256:" + s256 or (a["size"] == size and not a.get("digest")):
                return rel, a, False
            raise BinregError("release asset %s exists with different bytes; choose a new name" % name)
    up = "https://uploads.github.com/repos/%s/releases/%d/assets?name=%s" % (gh.repo, rel["id"], urllib.parse.quote(name))
    with open(path, "rb") as fh:
        asset = gh.call("POST", up, data=fh.read())
    return rel, asset, True


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def release_readback(gh, asset):
    """Download the asset (auth only to api.github.com; signed redirect fetched without credentials)."""
    url = "%s/repos/%s/releases/assets/%d" % (gh.api, gh.repo, asset["id"])
    hdr = {"Accept": "application/octet-stream", "User-Agent": "binreg/1", "X-GitHub-Api-Version": "2022-11-28"}
    if gh.token:
        hdr["Authorization"] = "Bearer " + gh.token
    opener = urllib.request.build_opener(_NoRedirect())
    try:
        with opener.open(urllib.request.Request(url, headers=hdr), timeout=600) as r:
            return bytes_digests(r.read())
    except urllib.error.HTTPError as e:
        if e.code not in (301, 302, 303, 307, 308):
            raise BinregError("release readback HTTP %s" % e.code) from None
        loc = e.headers.get("Location", "")
        host = urllib.parse.urlsplit(loc).hostname or ""
        if not (loc.startswith("https://") and (host.endswith(".githubusercontent.com") or host.endswith("github.com"))):
            raise BinregError("unexpected release redirect host") from None
        with urllib.request.urlopen(urllib.request.Request(loc, headers={"User-Agent": "binreg/1"}), timeout=600) as r:
            return bytes_digests(r.read())


# ---------------------------------------------------------------- verify
def verify_api(gh, ref, files):
    sha = gh.ref_sha(ref) or ref
    tree = gh.call("GET", "git/commits/" + sha)["tree"]["sha"]
    cache, out = {}, []
    for f in files:
        dest = f["dest"]
        if dest.startswith("release://"):
            continue
        blob = gh.tree_entry_sha(tree, dest, cache)
        if blob is None:
            out.append({"dest": dest, "ok": False, "why": "missing"}); continue
        data = gh.call("GET", "git/blobs/" + blob, raw=True)
        n, s256, s1 = bytes_digests(data)
        out.append({"dest": dest, "ok": s256 == f["sha256"] and n == f["size"], "sha256": s256, "size": n, "commit": sha})
    return out


def verify_git(repo, ref, files, remote=None):
    d = tempfile.mkdtemp(prefix="binreg-verify-")
    url = remote or "https://github.com/%s" % repo
    run(["git", "init", "-q"], cwd=d)
    run(["git", "fetch", "-q", "--depth", "1", "--filter=blob:none", url, ref], cwd=d)
    out = []
    for f in files:
        if f["dest"].startswith("release://"):
            continue
        r = subprocess.run(["git", "cat-file", "blob", "FETCH_HEAD:" + f["dest"]], cwd=d, capture_output=True)
        if r.returncode:
            out.append({"dest": f["dest"], "ok": False, "why": "missing"}); continue
        n, s256, _ = bytes_digests(r.stdout)
        out.append({"dest": f["dest"], "ok": s256 == f["sha256"] and n == f["size"], "sha256": s256, "size": n})
    return out


# ---------------------------------------------------------------- chunking (AI-to-AI handoff)
def chunk_out(src, outdir, part_size=DEFAULT_PART, b64=False, dest=None):
    outdir = pathlib.Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    size, s256, s1 = file_digests(src)
    parts = []
    with open(src, "rb") as fh:
        n = 0
        while True:
            buf = fh.read(part_size)
            if not buf and n:
                break
            n += 1
            name = "part-%05d.%s" % (n, "b64" if b64 else "bin")
            (outdir / name).write_bytes(base64.b64encode(buf) if b64 else buf)
            parts.append({"n": n, "file": name, "size": len(buf), "sha256": hashlib.sha256(buf).hexdigest()})
            if not buf:
                break
    man = {"schema": SCHEMA, "kind": "chunked", "final": {"name": pathlib.Path(src).name, "dest": dest, "size": size,
                                                         "sha256": s256, "git_blob": s1}, "encoding": "base64" if b64 else "raw", "parts": parts}
    (outdir / "chunks.json").write_text(json.dumps(man, indent=1))
    return man


PART_RE = re.compile(r"part-\d{5}\.(bin|b64)")


def contained(root, rel):
    """Resolve rel under root; refuse absolute paths, traversal and symlinks."""
    root = pathlib.Path(root).resolve()
    cand = root / rel
    if os.path.isabs(str(rel)) or ".." in pathlib.PurePosixPath(str(rel)).parts:
        raise BinregError("path escapes inbox: %s" % rel)
    cur = root
    for part in pathlib.PurePosixPath(str(rel)).parts:
        cur = cur / part
        if cur.is_symlink():
            raise BinregError("symlink refused: %s" % rel)
    if not str(cand.resolve()).startswith(str(root) + os.sep) and cand.resolve() != root:
        raise BinregError("path escapes inbox: %s" % rel)
    return cand


def chunk_in(indir, out):
    indir = pathlib.Path(indir)
    if indir.is_symlink() or (indir / "chunks.json").is_symlink():
        raise BinregError("symlink refused")
    man = json.loads((indir / "chunks.json").read_text())
    missing, bad = [], []
    h = hashlib.sha256(); total = 0
    tmp = pathlib.Path(str(out) + ".partial")
    with open(tmp, "wb") as fo:
        for p in sorted(man["parts"], key=lambda x: x["n"]):
            if not PART_RE.fullmatch(str(p.get("file", ""))):
                raise BinregError("bad part name %r" % p.get("file"))
            fp = indir / p["file"]
            if fp.is_symlink():
                raise BinregError("symlink refused: %s" % p["file"])
            if not fp.exists():
                missing.append(p["n"]); continue
            buf = fp.read_bytes()
            if man.get("encoding") == "base64" or p["file"].endswith(".b64"):
                buf = base64.b64decode(b"".join(buf.split()), validate=True)
            if hashlib.sha256(buf).hexdigest() != p["sha256"] or len(buf) != p["size"]:
                bad.append(p["n"]); continue
            fo.write(buf); h.update(buf); total += len(buf)
    if missing or bad:
        tmp.unlink(missing_ok=True)
        raise BinregError("chunks incomplete: missing=%s bad=%s (re-send only these parts)" % (missing, bad))
    if h.hexdigest() != man["final"]["sha256"] or total != man["final"]["size"]:
        tmp.unlink(missing_ok=True)
        raise BinregError("assembled sha256/size mismatch")
    os.replace(tmp, out)
    return man


# ---------------------------------------------------------------- QA over a git diff
def qa_tree(root, base, strict=False, visibility="public"):
    root = pathlib.Path(root)
    changed = run(["git", "diff", "--name-only", "--no-renames", "--diff-filter=ACMRT", "%s...HEAD" % base], cwd=root).splitlines()
    receipts = {}
    for rp in sorted((root / ".binreg/receipts").glob("*.json")) if (root / ".binreg/receipts").exists() else []:
        r = json.loads(rp.read_text())
        for f in r.get("files", []):
            receipts[f["dest"]] = (rp.name, f, r)
    report = {"base": base, "checked": [], "fail": [], "warn": []}
    for path in changed:
        p = root / path
        ext = p.suffix.lower()
        if path.startswith(".binreg/receipts/") and path.endswith(".json"):
            continue
        if path.startswith(".binreg/"):
            report["fail"].append({"path": path, "why": "unexpected-file-under-.binreg"}); continue
        if ext in BINARY_EXT and not p.exists():  # sparse/partial checkout: materialize the committed blob
            r = subprocess.run(["git", "cat-file", "blob", "HEAD:" + path], cwd=root, capture_output=True)
            if r.returncode == 0:
                p = pathlib.Path(tempfile.mkdtemp(prefix="binreg-qa-")) / pathlib.PurePosixPath(path).name
                p.write_bytes(r.stdout)
        if ext not in BINARY_EXT or not p.exists():
            if DENY_NAME.search(path):
                report["fail"].append({"path": path, "why": "denied-name"})
            continue
        size, s256, s1 = file_digests(p)
        item = {"path": path, "size": size, "sha256": s256}
        probs = deep_check(p)
        if size > GIT_MAX:
            probs.append("size>git-max")
        rec = receipts.get(path)
        if rec:
            _, f, r = rec
            item["receipt"] = rec[0]
            if f["sha256"] != s256 or f["size"] != size:
                probs.append("receipt-sha256-mismatch")
            if visibility != "private":
                probs += gate(dict(f, dest=path), visibility)
        else:
            if visibility != "private" and ext in NATIVE_EXT:
                probs.append("native-original-public-blocked")
            (report["fail"] if strict else report["warn"]).append({"path": path, "why": "no-binreg-receipt"})
        if probs:
            report["fail"].append({"path": path, "why": probs})
        report["checked"].append(item)
    report["result"] = "FAIL" if report["fail"] else "PASS"
    return report


# ---------------------------------------------------------------- PR / merge
def open_pr(gh, branch, base, title, body):
    owner = gh.repo.split("/")[0]
    prs = gh.call("GET", "pulls?state=open&head=%s:%s&base=%s" % (owner, urllib.parse.quote(branch), urllib.parse.quote(base)))
    if prs:
        return prs[0]
    return gh.call("POST", "pulls", {"title": title, "head": branch, "base": base, "body": body, "draft": False})


def wait_checks(gh, sha, names, timeout=1200):
    t0 = time.time()
    while time.time() - t0 < timeout:
        runs = gh.call("GET", "commits/%s/check-runs?per_page=100" % sha).get("check_runs", [])
        sel = [r for r in runs if any(n in r["name"] for n in names)]
        if sel and all(r["status"] == "completed" for r in sel):
            return all(r["conclusion"] == "success" for r in sel), [(r["name"], r["conclusion"]) for r in sel]
        time.sleep(15)
    return False, "timeout"


def merge_pr(gh, number, head_sha, method="squash"):
    return gh.call("PUT", "pulls/%d/merge" % number, {"sha": head_sha, "merge_method": method})


# ---------------------------------------------------------------- push orchestration
def do_push(req, transport="auto", open_pull=True, log=print, remote=None):
    repo = req["repo"]
    gh = GH(repo)
    try:
        visibility, default, perms = gh.visibility()
    except BinregError:
        if not remote:
            raise
        visibility, default, perms = req.get("visibility", "private"), req.get("base", "main"), {}
    base = req.get("base", default)
    pl = plan(req, visibility)
    viol = [p for p in pl if p["violations"]]
    if viol:
        raise BinregError("policy gate FAIL (nothing uploaded): %s" % json.dumps(viol, ensure_ascii=False))
    # release assets first so pointer + receipt carry the URL
    items = []
    for f in req["files"]:
        if f["dest"].startswith("release://"):
            tag, name = f["dest"][len("release://"):].split("/", 1)
            rel, asset, new = release_upload(gh, tag, name, f["src"], base)
            n, s256, _ = release_readback(gh, asset)
            if s256 != f["sha256"]:
                raise BinregError("release readback sha256 mismatch for %s" % name)
            f["release_url"] = asset.get("browser_download_url") or asset.get("url")
            pointer = {"schema": SCHEMA, "kind": "release-pointer", "tag": tag, "asset": name, "asset_id": asset["id"],
                       "size": f["size"], "sha256": f["sha256"], "draft": rel.get("draft")}
            pp = f.get("pointer") or "assets/.binreg-release/%s/%s.json" % (tag, name)
            f["pointer"] = pp
            items.append((pp, json.dumps(pointer, indent=1).encode() + b"\n"))
            log("  R release asset %s %s" % (name, "uploaded" if new else "already present"))
        else:
            items.append((f["dest"], f["src"]))
    rid, rpath = receipt_path(req)
    if transport == "auto":  # authenticated git first (director/user priority), Git Data API second
        transport = "git" if (remote or git_push_probe(repo)) else "api"
    receipt = make_receipt(req, rid, transport, repo, visibility)
    msg = req.get("message") or "binreg: register %d file(s) [%s]" % (len(req["files"]), rid)
    if req.get("trailer"):
        msg += "\n\n" + req["trailer"]
    # dedupe check before receipt commit: skip everything if all bytes already present at branch tip
    body = json.dumps(receipt, indent=1, ensure_ascii=False).encode() + b"\n"
    commit, parent = commit_items(gh, transport, base, req["branch"], items, msg, remote, log)
    if commit:
        commit, _ = commit_items(gh, transport, base, req["branch"], [(rpath, body)], msg + " (receipt)", remote, log)
    status = "REGISTERED" if commit else "ALREADY_REGISTERED"
    files = [f for f in req["files"] if not f["dest"].startswith("release://")]
    vr = verify_git(repo, req["branch"], files, remote=remote) if transport == "git" else verify_api(gh, req["branch"], files)
    ok = all(v["ok"] for v in vr)
    out = {"status": status if ok else "READBACK_FAIL", "transport": transport, "commit": commit, "branch": req["branch"],
           "receipt": rpath if commit else None, "readback": vr, "visibility": visibility}
    if ok and commit and open_pull and req.get("pr", {}).get("open", True) and not remote:
        try:  # best effort: where REST writes are blocked the binreg Action opens the PR from the pushed receipt
            pr = open_pr(gh, req["branch"], base, req.get("pr", {}).get("title") or msg.splitlines()[0],
                         req.get("pr", {}).get("body", "") + "\n\nbinreg receipt: `%s`\n" % rpath)
            out["pr"] = pr["number"]; out["pr_url"] = pr["html_url"]
        except BinregError as e:
            out["pr"] = "DELEGATED_TO_ACTIONS"; out["pr_note"] = str(e)[:160]
    if not ok:
        raise BinregError("readback mismatch: %s" % json.dumps(out))
    return out


# ---------------------------------------------------------------- inbox (chunked handoff to Actions)
def inbox_push(req, part_size=DEFAULT_PART, batch_bytes=32 * MiB, log=print, transport="auto"):
    gh = GH(req["repo"])
    visibility, default, _ = gh.visibility()
    viol = [p for p in plan(req, visibility) if p["violations"]]
    if viol:
        raise BinregError("policy gate FAIL (nothing uploaded): %s" % json.dumps(viol, ensure_ascii=False))
    rid, _ = receipt_path(req)
    branch = "binreg/inbox/" + rid
    root = ".binreg/inbox/%s" % rid
    work = pathlib.Path(tempfile.mkdtemp(prefix="binreg-inbox-"))
    items = []
    clean = {k: v for k, v in req.items() if k != "files"}
    clean["files"] = []
    for i, f in enumerate(req["files"]):
        cdir = work / ("f%03d" % i)
        man = chunk_out(f["src"], cdir, part_size, dest=f["dest"])
        meta = {k: v for k, v in f.items() if k != "src"}
        meta["chunks"] = "%s/f%03d" % (root, i)
        clean["files"].append(meta)
        for p in man["parts"]:
            items.append(("%s/f%03d/%s" % (root, i, p["file"]), str(cdir / p["file"])))
        items.append(("%s/f%03d/chunks.json" % (root, i), str(cdir / "chunks.json")))
    batches, cur, acc = [], [], 0
    for it in items:
        sz = pathlib.Path(it[1]).stat().st_size
        if cur and acc + sz > batch_bytes:
            batches.append(cur); cur, acc = [], 0
        cur.append(it); acc += sz
    if cur:
        batches.append(cur)
    base = req.get("base", default)
    if transport == "auto":
        transport = "git" if git_push_probe(req["repo"]) else "api"
    for k, b in enumerate(batches):  # each batch is a commit: interruption keeps progress, rerun resumes
        commit_items(gh, transport, base, branch, b, "binreg inbox %s parts %d/%d" % (rid, k + 1, len(batches)), log=log)
    # request.json last: its arrival triggers intake
    commit_items(gh, transport, base, branch, [(root + "/request.json", json.dumps(clean, indent=1, ensure_ascii=False).encode())],
                 "binreg inbox %s request" % rid, log=log)
    return {"status": "INBOX_SUBMITTED", "inbox_branch": branch, "transfer_id": rid, "parts": len(items), "transport": transport}


def intake(root_dir, inbox_dir, repo, visibility, log=print):
    """Run inside Actions checkout of the inbox branch: assemble -> verify -> gate -> request for git route."""
    root = pathlib.Path(root_dir)
    inbox_root = contained(root, inbox_dir)
    req = json.loads(contained(root, pathlib.PurePosixPath(inbox_dir) / "request.json").read_text())
    out = pathlib.Path(tempfile.mkdtemp(prefix="binreg-intake-"))
    for i, f in enumerate(req["files"]):
        target = out / ("f%03d.bin" % i)
        cdir = contained(root, f["chunks"])
        if not str(cdir.resolve()).startswith(str(inbox_root.resolve()) + os.sep):
            raise BinregError("chunks outside this inbox: %s" % f["chunks"])
        man = chunk_in(cdir, target)
        size, s256, s1 = file_digests(target)
        if s256 != f["sha256"] or man["final"]["dest"] != f["dest"]:
            raise BinregError("intake sha256/dest mismatch for %s" % f["dest"])
        f["src"] = str(target); f["size"] = size; f["git_blob"] = s1
        f.pop("chunks", None)
        log("  assembled %s sha256=%s" % (f["dest"], s256[:16]))
    req["repo"] = repo
    viol = [p for p in plan(req, visibility) if p["violations"]]
    if viol:
        raise BinregError("intake policy gate FAIL: %s" % json.dumps(viol, ensure_ascii=False))
    return req


def automerge_decision(recs, changed, pr_base, qa_result, receipt_names=None, checked=None, visibility="public"):
    """Auto-merge only pure, approved, QA-passed binary registrations into an explicitly named base.
    checked: {path: sha256} of committed bytes measured by QA."""
    if qa_result != "PASS":
        return "HELD_QA_FAIL"
    if not recs or not all(r.get("automerge") for r in recs):
        return "NOT_REQUESTED"
    if not all(r.get("base") == pr_base for r in recs):
        return "HELD_BASE_NOT_EXPLICIT"
    if not all(f.get("approval") == "approved" for r in recs for f in r["files"]):
        return "HELD_NOT_ALL_APPROVED"
    receipt_names = set(receipt_names or [])
    entries = {f["dest"]: f for r in recs for f in r["files"]}
    pointers = {f.get("pointer") for f in entries.values() if f.get("pointer")}
    checked = checked or {}
    for c in changed:
        if c in receipt_names:
            continue
        if c in pointers and c.endswith(".json"):
            continue
        f = entries.get(c)
        if f is None or pathlib.PurePosixPath(c).suffix.lower() not in BINARY_EXT:
            return "HELD_PR_HAS_UNREGISTERED_CHANGES"
        if gate(dict(f, src=None), visibility):
            return "HELD_GATE"
        if checked.get(c) != f.get("sha256"):
            return "HELD_SHA256_NOT_VERIFIED"
    return "ELIGIBLE"


def serve(root, repo, branch, base, visibility, head_sha, log=print):
    """Actions side: QA the branch, open/refresh PR with the report, auto-merge when every new receipt allows it."""
    gh = GH(repo)

    def receipts_vs(b):
        names = [x for x in run(["git", "diff", "--name-only", "--no-renames", "--diff-filter=ACMRT", "origin/%s...HEAD" % b], cwd=root).splitlines()
                 if x.startswith(".binreg/receipts/") and x.endswith(".json")]
        return names, [json.loads(run(["git", "cat-file", "blob", "HEAD:" + x], cwd=root)) for x in names]
    new_receipts, recs = receipts_vs(base)
    want_base = next((r.get("base") for r in reversed(recs) if r.get("base")), None)
    if want_base and want_base != base:  # receipt targets another integration branch (e.g. a feature PR)
        run(["git", "fetch", "-q", "--filter=blob:none", "origin", "+refs/heads/%s:refs/remotes/origin/%s" % (want_base, want_base)], cwd=root)
        base = want_base
        new_receipts, recs = receipts_vs(base)
    rep = qa_tree(root, "origin/" + base, strict=False, visibility=visibility)
    lines = ["### binreg QA: **%s**" % rep["result"], "", "| file | size | sha256 | receipt |", "|---|---:|---|---|"]
    for c in rep["checked"]:
        lines.append("| `%s` | %d | `%s` | %s |" % (c["path"], c["size"], c["sha256"][:16], c.get("receipt", "-")))
    for f in rep["fail"]:
        lines.append("- FAIL `%s`: %s" % (f["path"], f["why"]))
    for w in rep["warn"]:
        lines.append("- WARN `%s`: %s" % (w["path"], w["why"]))
    body = "\n".join(lines)
    out = {"qa": rep["result"], "receipts": new_receipts}
    if not recs:
        return out, rep
    pr = open_pr(gh, branch, base, recs[-1].get("pr_title") or "binreg: %s" % branch, body)
    out["pr"] = pr["number"]
    gh.call("POST", "issues/%d/comments" % pr["number"], {"body": body + "\n\nhead `%s`" % head_sha})
    changed = run(["git", "diff", "--name-only", "--no-renames", "origin/%s...HEAD" % base], cwd=root).splitlines()
    out["merge"] = automerge_decision(recs, changed, base, rep["result"], new_receipts,
                                      {c["path"]: c["sha256"] for c in rep["checked"]}, visibility)
    if out["merge"] == "ELIGIBLE" and pr["base"]["ref"] != base:
        out["merge"] = "HELD_PR_BASE_MISMATCH"
    if out["merge"] == "ELIGIBLE":
        if gh.call("GET", "pulls/%d" % pr["number"])["head"]["sha"] != head_sha:
            out["merge"] = "HELD_HEAD_MOVED"
        else:
            out["merge"] = merge_pr(gh, pr["number"], head_sha).get("sha")
            if out["merge"]:  # registration branch fully merged: remove it (API merges skip auto-delete)
                gh.call("DELETE", "git/refs/heads/" + urllib.parse.quote(branch), ok404=True)
    return out, rep


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(prog="twoput", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("probe"); s.add_argument("--repo", required=True); s.add_argument("--write-test", action="store_true")
    s = sub.add_parser("hash"); s.add_argument("files", nargs="+")
    s = sub.add_parser("plan"); s.add_argument("request")
    s = sub.add_parser("push"); s.add_argument("request"); s.add_argument("--transport", default="auto", choices=["auto", "git", "api"])
    s.add_argument("--no-pr", action="store_true"); s.add_argument("--remote", help="test-only git remote override")
    s = sub.add_parser("inbox-push"); s.add_argument("request"); s.add_argument("--part-size", type=int, default=DEFAULT_PART)
    s.add_argument("--transport", default="auto", choices=["auto", "git", "api"])
    s = sub.add_parser("intake"); s.add_argument("--inbox-dir", required=True); s.add_argument("--repo", required=True)
    s.add_argument("--visibility", required=True); s.add_argument("--emit-request", required=True)
    s = sub.add_parser("chunk-out"); s.add_argument("src"); s.add_argument("outdir"); s.add_argument("--part-size", type=int, default=DEFAULT_PART)
    s.add_argument("--b64", action="store_true"); s.add_argument("--dest")
    s = sub.add_parser("chunk-in"); s.add_argument("indir"); s.add_argument("out")
    s = sub.add_parser("verify"); s.add_argument("--repo", required=True); s.add_argument("--ref", required=True)
    s.add_argument("--receipt", required=True)
    s = sub.add_parser("qa"); s.add_argument("--root", default="."); s.add_argument("--base", required=True)
    s.add_argument("--strict", action="store_true"); s.add_argument("--visibility", default="public")
    s.add_argument("--json-out")
    s = sub.add_parser("serve"); s.add_argument("--repo", required=True); s.add_argument("--branch", required=True)
    s.add_argument("--base", default="main"); s.add_argument("--visibility", required=True); s.add_argument("--head", required=True)
    s.add_argument("--root", default=".")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "probe":
            res = probe(a.repo, a.write_test)
        elif a.cmd == "hash":
            res = [dict(zip(("path", "size", "sha256", "git_blob"), (f,) + file_digests(f))) for f in a.files]
        elif a.cmd == "plan":
            req = load_request(a.request)
            res = plan(req, GH(req["repo"]).visibility()[0])
        elif a.cmd == "push":
            res = do_push(load_request(a.request), a.transport, not a.no_pr, log=lambda m: print(m, file=sys.stderr), remote=a.remote)
        elif a.cmd == "inbox-push":
            res = inbox_push(load_request(a.request), a.part_size, log=lambda m: print(m, file=sys.stderr), transport=a.transport)
        elif a.cmd == "intake":
            req = intake(".", a.inbox_dir, a.repo, a.visibility, log=lambda m: print(m, file=sys.stderr))
            pathlib.Path(a.emit_request).write_text(json.dumps(req, indent=1, ensure_ascii=False))
            res = {"status": "ASSEMBLED", "files": [f["dest"] for f in req["files"]]}
        elif a.cmd == "serve":
            res, rep = serve(a.root, a.repo, a.branch, a.base, a.visibility, a.head)
            print(json.dumps(res, indent=1))
            return 1 if rep["result"] == "FAIL" else 0
        elif a.cmd == "chunk-out":
            res = chunk_out(a.src, a.outdir, a.part_size, a.b64, a.dest)
        elif a.cmd == "chunk-in":
            res = chunk_in(a.indir, a.out)["final"]
        elif a.cmd == "verify":
            r = json.loads(pathlib.Path(a.receipt).read_text())
            res = verify_api(GH(a.repo), a.ref, r["files"])
            if not all(x["ok"] for x in res):
                print(json.dumps(res, indent=1)); return 2
        elif a.cmd == "qa":
            res = qa_tree(a.root, a.base, a.strict, a.visibility)
            if a.json_out:
                pathlib.Path(a.json_out).write_text(json.dumps(res, indent=1))
            print(json.dumps(res, indent=1, ensure_ascii=False))
            return 1 if res["result"] == "FAIL" else 0
        print(json.dumps(res, indent=1, ensure_ascii=False))
        return 0
    except BinregError as e:
        print("BINREG_FAIL: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
