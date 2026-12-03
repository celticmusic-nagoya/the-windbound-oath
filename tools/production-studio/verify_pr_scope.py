"""Studio scope guard: narrow exception for newly added Ogg registration receipts."""
import hashlib
import json
import os
import re
import subprocess
import sys
import unittest

ALLOWED = {
    ".github/workflows/production-studio-qa.yml",
    ".github/workflows/production-studio-sync-preview.yml",
    ".github/workflows/production-studio-prepare-pages.yml",
    ".github/workflows/production-studio-publish.yml",
    ".github/workflows/production-studio-discovery-audit.yml",
}
RECEIPT = re.compile(r"\.binreg/receipts/\d{8}-([0-9a-f]{16})\.json")
OGG = re.compile(r"tools/production-studio/music-preview/[A-Za-z0-9][A-Za-z0-9._-]*\.ogg")
LIMIT = 16 * 1024 * 1024  # existing direct player limit
PREVIEW_DIR = "tools/production-studio/music-preview/"
PREVIEW_METADATA = {PREVIEW_DIR + name for name in ("README.md", "CREDITS-D09-D18.txt")}
PROTECTED_SUFFIXES = (
    ".ogg", ".opus", ".wav", ".flac", ".aiff", ".aif", ".mp3", ".m4a", ".aac",
    ".mid", ".midi", ".abc", ".sf2", ".sf3", ".sfz", ".zip", ".7z", ".rar",
    ".tar", ".gz", ".bz2", ".xz", ".blend", ".vroid", ".psd", ".kra", ".als",
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def blob_sha(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def verify_scope(changes, read, repo, branch, base):
    covered = set()
    required = set()
    for path, status in changes.items():
        if path.startswith(PREVIEW_DIR):
            if path in PREVIEW_METADATA:
                require(status in ("A", "M"), "preview metadata must remain present")
                raw = read(path)
                require(len(raw) <= 131072 and b"\0" not in raw, "invalid preview metadata")
                raw.decode("utf-8", errors="strict")
            else:
                require(OGG.fullmatch(path) is not None and status == "A",
                        "only newly added review Ogg allowed: " + path)
                required.add(path)
            continue
        if path.startswith("tools/production-studio/"):
            require(not path.lower().endswith(PROTECTED_SUFFIXES),
                    "protected audio/archive/native file outside preview intake: " + path)
            continue
        if path in ALLOWED:
            continue
        match = RECEIPT.fullmatch(path)
        require(match is not None and status == "A", "outside Studio scope: " + path)
        raw = read(path)
        require(len(raw) <= 65536, "oversized receipt")
        receipt = json.loads(raw, object_pairs_hook=unique_object)
        require(isinstance(receipt, dict), "receipt must be object")
        for key, expected in {
            "schema": "binreg/1", "id": match.group(1), "repo": repo,
            "visibility": "public", "branch": branch, "base": base,
        }.items():
            require(receipt.get(key) == expected, "receipt mismatch: " + key)
        require(receipt.get("automerge") is False, "automerge must be false")
        files = receipt.get("files")
        require(isinstance(files, list) and 0 < len(files) <= 100, "invalid receipt files")
        for entry in files:
            require(isinstance(entry, dict), "invalid receipt entry")
            dest = entry.get("dest")
            require(isinstance(dest, str) and OGG.fullmatch(dest) is not None,
                    "receipt destination outside Studio Ogg scope")
            require(changes.get(dest) == "A" and dest not in covered,
                    "destination must be uniquely added in this PR: " + dest)
            require(entry.get("approval") in ("approved", "studio-wip-authorized"),
                    "missing preview approval")
            for key in ("approval_ref", "rights"):
                require(isinstance(entry.get(key), str) and bool(entry[key].strip()),
                        "missing " + key)
            size = entry.get("size")
            require(type(size) is int and 4 < size <= LIMIT, "invalid Ogg size")
            data = read(dest)
            require(len(data) == size and data.startswith(b"OggS"), "Ogg size/header mismatch")
            require(hashlib.sha256(data).hexdigest() == entry.get("sha256"), "Ogg SHA-256 mismatch")
            require(blob_sha(data) == entry.get("git_blob"), "Ogg Git blob mismatch")
            covered.add(dest)
    require(required == covered, "unregistered Ogg or unexpected receipt destination: " +
            repr(sorted(required.symmetric_difference(covered))))
    return covered


def git(*args):
    return subprocess.check_output(["git", *args])


def main():
    os.chdir(git("rev-parse", "--show-toplevel").decode().strip())
    base_sha, head_sha = os.environ["BASE_SHA"], os.environ["HEAD_SHA"]
    require(all(re.fullmatch(r"[0-9a-f]{40}", s) for s in (base_sha, head_sha)), "invalid commit SHA")
    fields = git("-c", "diff.relative=false", "diff", "--no-renames", "--name-status", "-z",
                 base_sha + "..." + head_sha).decode().split("\0")
    require(fields[-1] == "" and len(fields[:-1]) % 2 == 0, "invalid diff")
    changes = dict(zip(fields[1:-1:2], fields[:-1:2]))

    def read(path):
        listing = git("ls-tree", "-z", head_sha, "--", path).decode()
        require(listing.endswith("\0") and listing.count("\0") == 1, "missing Git tree entry")
        metadata, actual = listing[:-1].split("\t", 1)
        mode, kind, blob = metadata.split()
        require(actual == path and mode == "100644" and kind == "blob", "non-regular Git file")
        require(int(git("cat-file", "-s", blob)) <= LIMIT, "oversized Git blob")
        return git("cat-file", "blob", blob)

    covered = verify_scope(changes, read, os.environ["GITHUB_REPOSITORY"],
                           os.environ["GITHUB_HEAD_REF"], os.environ["GITHUB_BASE_REF"])
    print("PASS: complete PR scope", len(changes), "files;", len(covered), "verified Ogg receipt destinations")


class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.path = ".binreg/receipts/20261202-0123456789abcdef.json"
        self.dest = "tools/production-studio/music-preview/test.ogg"
        self.data = b"OggSsynthetic-test"
        self.entry = dict(dest=self.dest, size=len(self.data), sha256=hashlib.sha256(self.data).hexdigest(),
                          git_blob=blob_sha(self.data), approval="studio-wip-authorized",
                          approval_ref="test", rights="test")
        self.receipt = dict(schema="binreg/1", id="0123456789abcdef", repo="owner/repo",
                            visibility="public", branch="work/test", base="main",
                            automerge=False, files=[self.entry])
        self.changes = {self.path: "A", self.dest: "A"}

    def check(self):
        return verify_scope(self.changes,
                            lambda p: json.dumps(self.receipt).encode() if p == self.path else self.data,
                            "owner/repo", "work/test", "main")

    def test_valid(self):
        self.assertEqual(self.check(), {self.dest})

    def test_legacy(self):
        self.changes = {"tools/production-studio/audio-compare.js": "M",
                        ".github/workflows/production-studio-qa.yml": "M"}
        self.assertEqual(self.check(), set())

    def test_arbitrary_paths(self):
        for path in ("index.html", ".binreg/inbox/x.json", ".binreg/receipts/bad.json"):
            self.changes[path] = "A"
            with self.assertRaises(ValueError):
                self.check()
            del self.changes[path]

    def test_receipt_not_new(self):
        for status in ("M", "D", "T"):
            self.changes[self.path] = status
            with self.assertRaises(ValueError):
                self.check()

    def test_identity(self):
        for key in ("schema", "id", "repo", "visibility", "branch", "base", "automerge"):
            old = self.receipt[key]
            self.receipt[key] = "wrong"
            with self.assertRaises(ValueError):
                self.check()
            self.receipt[key] = old

    def test_dest_scope(self):
        for dest in ("assets/test.ogg", "tools/production-studio/music-preview/../x.ogg",
                     "tools/production-studio/music-preview/test.flac", "tools/production-studio/test.js"):
            self.entry["dest"] = dest
            with self.assertRaises(ValueError):
                self.check()

    def test_dest_not_added(self):
        for status in ("M", "D", None):
            self.changes.pop(self.dest, None)
            if status:
                self.changes[self.dest] = status
            with self.assertRaises(ValueError):
                self.check()

    def test_entry_metadata(self):
        for key in ("size", "sha256", "git_blob", "approval", "approval_ref", "rights"):
            old = self.entry[key]
            self.entry[key] = ""
            with self.assertRaises(ValueError):
                self.check()
            self.entry[key] = old

    def test_duplicate_dest(self):
        self.receipt["files"].append(dict(self.entry))
        with self.assertRaises(ValueError):
            self.check()

    def test_changed_bytes(self):
        self.data = b"OggSdifferent-test"
        with self.assertRaises(ValueError):
            self.check()

    def test_unregistered_preview(self):
        del self.changes[self.path]
        with self.assertRaisesRegex(ValueError, "unregistered Ogg"):
            self.check()

    def test_preview_allowlist(self):
        for name in ("master.flac", "private.zip", "source.mid", "score.abc",
                     "nested/test.ogg", "extra.txt", "renamed.bin", "x.OGG"):
            path = PREVIEW_DIR + name
            self.changes[path] = "A"
            with self.assertRaises(ValueError):
                self.check()
            del self.changes[path]

    def test_protected_outside_preview(self):
        for name in ("archive.zip", "master.FLAC", "native.blend", "raw.wav", "candidate.ogg"):
            path = "tools/production-studio/published/" + name
            self.changes[path] = "A"
            with self.assertRaises(ValueError):
                self.check()
            del self.changes[path]

    def test_preview_metadata(self):
        changes = {PREVIEW_DIR + "README.md": "M"}
        self.assertEqual(verify_scope(changes, lambda p: b"valid text", "owner/repo", "work/test", "main"), set())
        for content in (b"\x00binary", b"\xff"):
            with self.assertRaises((ValueError, UnicodeError)):
                verify_scope(changes, lambda p: content, "owner/repo", "work/test", "main")
        changes[PREVIEW_DIR + "README.md"] = "D"
        with self.assertRaises(ValueError):
            verify_scope(changes, lambda p: b"text", "owner/repo", "work/test", "main")

    def test_duplicate_json_key(self):
        with self.assertRaises(ValueError):
            json.loads('{"id":"a","id":"b"}', object_pairs_hook=unique_object)


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        unittest.main(argv=[sys.argv[0]], verbosity=2)
    else:
        main()
