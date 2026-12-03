"""Read-only Pages budget experiment. Never deploy or delete tracked files."""
import argparse
import hashlib
import json
import posixpath
import re
import subprocess
import tempfile
import unittest
import zlib
from pathlib import Path
from urllib.parse import unquote, urlsplit

PREFIXES = ("docs/field/qa", "docs/qa/evidence", "docs/art/qa",
            "docs/art/delivered", "docs/art/reference")
TEXT = {".md", ".html", ".css", ".js", ".mjs", ".cjs", ".json", ".py",
        ".yml", ".yaml", ".sh", ".txt", ".tsv", ".csv", ".svg", ".log",
        ".patch", ".swift", ".ps1"}
LINKS = re.compile(r"""(?:\]\(\s*<?|(?:href|src)\s*=\s*["']|url\(\s*["']?)([^"'<> \t\r\n)]+)""", re.I)
LITERALS = re.compile(r"""(?:docs/(?:field/qa|qa/evidence|art/(?:qa|delivered|reference)))(?=$|[/\s"'<>),:#?])""")

def excluded(path):
    return any(path == p or path.startswith(p + "/") for p in PREFIXES)

def resolve(source, value):
    try:
        u = urlsplit(value)
    except ValueError:
        return None
    if u.scheme or u.netloc or not u.path:
        return None
    target = unquote(u.path)
    if target.startswith("/the-windbound-oath/"):
        target = target[len("/the-windbound-oath/"):]
    elif target.startswith("/"):
        target = target.lstrip("/")
    else:
        target = posixpath.join(posixpath.dirname(source), target)
    return posixpath.normpath(target)

def git_paths(root):
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=root)
    return [p.decode("utf-8") for p in raw.split(b"\0") if p]

def audit(root):
    paths = git_paths(root)
    stats = {"tracked": len(paths), "candidate_files": 0, "candidate_bytes": 0,
             "retained_text_scanned": 0, "retained_nontext": 0,
             "symlink_paths": [], "decode_errors": [], "literal_hits": 0,
             "relative_link_hits": 0, "examples": []}
    for path in paths:
        f = root / path
        if f.is_symlink():
            stats["symlink_paths"].append(path)
            continue
        if excluded(path):
            stats["candidate_files"] += 1
            stats["candidate_bytes"] += f.stat().st_size
            continue
        if f.suffix.lower() not in TEXT:
            stats["retained_nontext"] += 1
            continue
        try:
            content = f.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            stats["decode_errors"].append(path)
            continue
        stats["retained_text_scanned"] += 1
        # Raw literals catch direct paths and prefixes; relative markup links
        # catch references from nested documents. Neither proves dynamic closure.
        for number, line in enumerate(content.splitlines(), 1):
            literal = LITERALS.search(line)
            relative = [v for v in LINKS.findall(line)
                        if (target := resolve(path, v)) and excluded(target)]
            if literal:
                stats["literal_hits"] += 1
            stats["relative_link_hits"] += len(relative)
            if (literal or relative) and len(stats["examples"]) < 80:
                stats["examples"].append({"source": path, "line": number,
                    "literal": literal.group(0) if literal else None,
                    "relative": relative[:3]})
    return stats

def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def inventory(root):
    result = {}
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            raise ValueError("Unexpected symlink in built output: " + str(p))
        if p.is_file():
            result[p.relative_to(root).as_posix()] = (p.stat().st_size, sha256(p))
    return result

def compressed_tar_estimate(root):
    # Same broad shape as Pages tar-in-ZIP transport, but no upload or
    # assertion of byte equality with GitHub's artifact packaging.
    proc = subprocess.Popen(["tar", "-cf", "-", "-C", str(root), "."],
                            stdout=subprocess.PIPE)
    compressor = zlib.compressobj(6, zlib.DEFLATED, -15)
    size = 0
    try:
        while chunk := proc.stdout.read(1024 * 1024):
            size += len(compressor.compress(chunk))
        size += len(compressor.flush())
    finally:
        proc.stdout.close()
        code = proc.wait()
    if code:
        raise RuntimeError("tar failed: " + str(code))
    return size

def compare(full, candidate, compress=True):
    a, b = inventory(full), inventory(candidate)
    removed = sorted(a.keys() - b.keys())
    added = sorted(b.keys() - a.keys())
    changed = sorted(p for p in a.keys() & b.keys() if a[p] != b[p])
    unexpected = [p for p in removed if not excluded(p)]
    remaining = [p for p in b if excluded(p)]
    essential = ("index.html", "js/game.js", "js/save-continue.js",
                 "tools/production-studio/index.html",
                 "tools/production-studio/audio-compare.js",
                 "tools/production-studio/music-preview/D18-R02-B.ogg")
    missing_essential = [p for p in essential if p not in b]
    result = {"baseline_files": len(a), "candidate_files": len(b),
              "baseline_bytes": sum(v[0] for v in a.values()),
              "candidate_bytes": sum(v[0] for v in b.values()),
              "removed": len(removed), "added": added[:100],
              "added_count": len(added), "changed": changed[:100],
              "changed_count": len(changed), "unexpected_removed": unexpected[:100],
              "unexpected_removed_count": len(unexpected),
              "excluded_paths_remaining": remaining[:100],
              "excluded_paths_remaining_count": len(remaining),
              "missing_essential": missing_essential}
    if compress:
        result["baseline_deflate_tar_estimate"] = compressed_tar_estimate(full)
        result["candidate_deflate_tar_estimate"] = compressed_tar_estimate(candidate)
    result["retained_bytes_gate"] = "PASS" if not (
        added or changed or unexpected or remaining or missing_essential) else "HOLD"
    result["deployment_authorized"] = False
    return result

class Tests(unittest.TestCase):
    def test_exact_prefix(self):
        self.assertTrue(excluded("docs/art/qa/a.png"))
        self.assertFalse(excluded("docs/art/qa-extra/a.png"))
        self.assertFalse(excluded("assets/images/a.png"))
    def test_relative_and_encoded_links(self):
        self.assertEqual(resolve("docs/art/README.md", "qa/a%20b.png#x"),
                         "docs/art/qa/a b.png")
        self.assertEqual(resolve("index.html", "/the-windbound-oath/docs/art/qa/a.png"),
                         "docs/art/qa/a.png")
        self.assertIsNone(resolve("index.html", "https://example.org/docs/art/qa/a.png"))
        self.assertIsNone(resolve("index.html", "#local"))
    def test_markup(self):
        self.assertEqual(LINKS.findall('[ref](../qa/a.png) <img src="qa/b.png">'),
                         ["../qa/a.png", "qa/b.png"])
        self.assertTrue(LITERALS.search("docs/art/delivered/"))
        self.assertFalse(LITERALS.search("docs/art/delivered-other/"))
    def test_compare(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"a", Path(tmp)/"b"
            a.mkdir(); b.mkdir()
            for d in (a,b):
                (d/"index.html").write_text("same")
                (d/"js").mkdir()
                (d/"js/game.js").write_text("same")
            (a/"docs/art/qa").mkdir(parents=True)
            (a/"docs/art/qa/a.png").write_bytes(b"image")
            (b/"js/game.js").write_text("different")
            result = compare(a,b,compress=False)
            self.assertEqual(result["removed"],1)
            self.assertEqual(result["unexpected_removed_count"],0)
            self.assertEqual(result["changed"],["js/game.js"])
            self.assertEqual(result["retained_bytes_gate"],"HOLD")
            self.assertFalse(result["deployment_authorized"])
    def test_unexpected_removal(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b=Path(tmp)/"a",Path(tmp)/"b"
            a.mkdir();b.mkdir()
            (a/"lost.txt").write_text("lost")
            self.assertEqual(compare(a,b,False)["unexpected_removed"],["lost.txt"])

def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="cmd",required=True)
    a=sub.add_parser("scan");a.add_argument("root",type=Path)
    c=sub.add_parser("compare");c.add_argument("baseline",type=Path);c.add_argument("candidate",type=Path)
    sub.add_parser("selftest")
    args=p.parse_args()
    if args.cmd=="selftest":
        suite=unittest.defaultTestLoader.loadTestsFromTestCase(Tests)
        raise SystemExit(0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1)
    result=audit(args.root) if args.cmd=="scan" else compare(args.baseline,args.candidate)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
