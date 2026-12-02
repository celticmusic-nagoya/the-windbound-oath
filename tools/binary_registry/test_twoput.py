"""Offline tests for twoput (no network). Run: python3 -m unittest tools/binary_registry/test_twoput.py"""
import base64, json, os, pathlib, struct, subprocess, sys, tempfile, unittest, zipfile, zlib

sys.path.insert(0, os.path.dirname(__file__))
import twoput as T  # noqa: E402


def png_bytes(w=4, h=4, rgb=(10, 120, 200)):
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def glb_bytes():
    js = json.dumps({"asset": {"version": "2.0"}}).encode()
    js += b" " * (-len(js) % 4)
    body = struct.pack("<I4s", len(js), b"JSON") + js
    return b"glTF" + struct.pack("<II", 2, 12 + len(body)) + body


def webp_bytes():
    payload = b"WEBPVP8L" + struct.pack("<I", 6) + b"\x2f\x00\x00\x00\x00\x00"
    return b"RIFF" + struct.pack("<I", len(payload)) + payload


class T1(unittest.TestCase):
    def setUp(self):
        self.d = pathlib.Path(tempfile.mkdtemp())

    def w(self, name, data):
        p = self.d / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data); return p

    def test_digests_match_git(self):
        p = self.w("a.png", png_bytes())
        size, s256, s1 = T.file_digests(p)
        self.assertEqual(s1, subprocess.check_output(["git", "hash-object", str(p)]).decode().strip())
        self.assertEqual(size, p.stat().st_size)

    def test_deep_checks(self):
        self.assertEqual(T.deep_check(self.w("ok.png", png_bytes())), [])
        bad = bytearray(png_bytes()); bad[40] ^= 0xFF
        self.assertTrue(T.deep_check(self.w("bad.png", bytes(bad))))
        self.assertEqual(T.deep_check(self.w("m.glb", glb_bytes())), [])
        self.assertTrue(T.deep_check(self.w("t.glb", glb_bytes()[:-2])))
        self.assertEqual(T.deep_check(self.w("i.webp", webp_bytes())), [])
        self.assertTrue(T.deep_check(self.w("x.webp", png_bytes())))
        z = self.d / "a.zip"
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("x.txt", "hello" * 100)
        self.assertEqual(T.deep_check(z), [])
        self.assertTrue(T.deep_check(self.w("fake.vrm", b"notglb" * 10)))

    def test_gate(self):
        src = self.w("g.png", png_bytes())
        e = {"dest": "assets/x.png", "src": str(src)}
        self.assertIn("unapproved-for-public:None", T.gate(e, "public"))
        self.assertEqual(T.gate(e, "private"), [])
        ok = dict(e, approval="approved", approval_ref="PR#1", rights="original")
        self.assertEqual(T.gate(ok, "public"), [])
        self.assertIn("native-original-public-blocked", T.gate(dict(ok, dest="assets/m.blend"), "public"))
        self.assertIn("denied-name", T.gate(dict(ok, dest="cfg/.env"), "private"))
        self.assertIn("unsafe-path", T.gate(dict(ok, dest="../x.png"), "private"))
        leak = self.w("leak.txt", b"token=ghp_" + b"A" * 36)
        self.assertIn("secret-pattern", T.gate(dict(ok, dest="docs/leak.txt", src=str(leak)), "private"))

    def test_chunk_roundtrip_resume_and_corruption(self):
        data = os.urandom(3 * 1024 + 17)
        src = self.w("big.bin", data)
        for b64 in (False, True):
            out = self.d / ("c%d" % b64)
            man = T.chunk_out(src, out, part_size=1024, b64=b64, dest="assets/big.bin")
            self.assertEqual(len(man["parts"]), 4)
            T.chunk_in(out, self.d / "re.bin")
            self.assertEqual((self.d / "re.bin").read_bytes(), data)
            first = out / man["parts"][1]["file"]
            keep = first.read_bytes(); first.unlink()
            with self.assertRaisesRegex(T.BinregError, r"missing=\[2\]"):
                T.chunk_in(out, self.d / "re2.bin")
            first.write_bytes(keep[:-4] + (b"AAAA" if b64 else b"\0\0\0\0"))
            with self.assertRaisesRegex(T.BinregError, r"bad=\[2\]"):
                T.chunk_in(out, self.d / "re2.bin")
            self.assertFalse((self.d / "re2.bin").exists())
            first.write_bytes(keep)
            T.chunk_in(out, self.d / "re3.bin")  # resume: only the bad part re-sent
            self.assertEqual((self.d / "re3.bin").read_bytes(), data)

    def test_empty_file_chunks(self):
        src = self.w("empty.bin", b"")
        out = self.d / "ce"
        T.chunk_out(src, out, 1024)
        T.chunk_in(out, self.d / "e2.bin")
        self.assertEqual((self.d / "e2.bin").read_bytes(), b"")


class Merge(unittest.TestCase):
    def test_automerge_decision(self):
        f = {"dest": "a/x.png", "approval": "approved", "approval_ref": "r", "rights": "own", "sha256": "S"}
        r = {"automerge": True, "base": "main", "files": [f]}
        RN, CK = [".binreg/receipts/r.json"], {"a/x.png": "S"}
        D = lambda recs, ch, qa="PASS", ck=CK: T.automerge_decision(recs, ch, "main", qa, RN, ck, "public")
        self.assertEqual(D([r], ["a/x.png", ".binreg/receipts/r.json"]), "ELIGIBLE")
        self.assertEqual(D([r], ["a/x.png"], "FAIL"), "HELD_QA_FAIL")
        self.assertEqual(D([dict(r, base=None)], ["a/x.png"]), "HELD_BASE_NOT_EXPLICIT")
        self.assertEqual(D([dict(r, base="feat")], ["a/x.png"]), "HELD_BASE_NOT_EXPLICIT")
        self.assertEqual(D([r], ["a/x.png", ".github/workflows/w.yml"]), "HELD_PR_HAS_UNREGISTERED_CHANGES")
        self.assertEqual(D([dict(r, files=[dict(f, approval="candidate")])], ["a/x.png"]), "HELD_NOT_ALL_APPROVED")
        self.assertEqual(D([dict(r, automerge=False)], ["a/x.png"]), "NOT_REQUESTED")
        code = dict(f, dest="js/game.js")  # receipt listing code must never auto-merge
        self.assertEqual(D([dict(r, files=[code])], ["js/game.js"], ck={"js/game.js": "S"}), "HELD_PR_HAS_UNREGISTERED_CHANGES")
        self.assertEqual(D([r], ["a/x.png", ".binreg/receipts/x.vroid"]), "HELD_PR_HAS_UNREGISTERED_CHANGES")
        self.assertEqual(D([r], ["a/x.png"], ck={"a/x.png": "OTHER"}), "HELD_SHA256_NOT_VERIFIED")
        nat = dict(f, dest="a/m.blend")
        self.assertEqual(D([dict(r, files=[nat])], ["a/m.blend"], ck={"a/m.blend": "S"}), "HELD_GATE")

    def test_chunk_paths_contained(self):
        d = pathlib.Path(tempfile.mkdtemp())
        (d / "in").mkdir()
        with self.assertRaises(T.BinregError):
            T.contained(d / "in", "../etc")
        with self.assertRaises(T.BinregError):
            T.contained(d / "in", "/etc")
        os.symlink("/etc", d / "in" / "lnk")
        with self.assertRaises(T.BinregError):
            T.contained(d / "in", "lnk/passwd")
        src = d / "x.bin"; src.write_bytes(b"abc")
        man = T.chunk_out(src, d / "c", 2)
        man["parts"][0]["file"] = "../x.bin"
        (d / "c" / "chunks.json").write_text(json.dumps(man))
        with self.assertRaisesRegex(T.BinregError, "bad part name"):
            T.chunk_in(d / "c", d / "o.bin")


class GitRoute(unittest.TestCase):
    def setUp(self):
        self.d = pathlib.Path(tempfile.mkdtemp())
        self.bare = self.d / "remote.git"
        subprocess.check_call(["git", "init", "-q", "--bare", "-b", "main", str(self.bare)])
        subprocess.check_call(["git", "-C", str(self.bare), "config", "uploadpack.allowFilter", "true"])
        seed = self.d / "seed"
        subprocess.check_call(["git", "init", "-q", "-b", "main", str(seed)])
        (seed / "README.md").write_text("seed\n")
        subprocess.check_call(["git", "-C", str(seed), "add", "."])
        subprocess.check_call(["git", "-C", str(seed), "-c", "commit.gpgsign=false", "commit", "-qm", "seed"])
        subprocess.check_call(["git", "-C", str(seed), "push", "-q", str(self.bare), "main"])
        self.remote = "file://" + str(self.bare)
        os.environ["GIT_CONFIG_PARAMETERS"] = "'commit.gpgsign=false'"

    def tearDown(self):
        os.environ.pop("GIT_CONFIG_PARAMETERS", None)

    def test_git_commit_dedupe_and_readback(self):
        p = self.d / "x.png"; p.write_bytes(png_bytes())
        c1, parent = T.git_commit_push("o/r", "main", "asset/test", [("assets/x.png", str(p))], "add", remote=self.remote)
        self.assertTrue(c1)
        c2, _ = T.git_commit_push("o/r", "main", "asset/test", [("assets/x.png", str(p))], "add again", remote=self.remote)
        self.assertIsNone(c2)  # dedupe: identical bytes => no commit
        size, s256, _ = T.file_digests(p)
        vr = T.verify_git("o/r", "asset/test", [{"dest": "assets/x.png", "sha256": s256, "size": size}], remote=self.remote)
        self.assertTrue(vr[0]["ok"])
        main = subprocess.check_output(["git", "-C", str(self.bare), "rev-parse", "main"]).decode().strip()
        self.assertEqual(main, parent)  # main untouched

    def test_qa_tree(self):
        wc = self.d / "wc"
        subprocess.check_call(["git", "clone", "-q", self.remote, str(wc)])
        subprocess.check_call(["git", "-C", str(wc), "checkout", "-qb", "feat"])
        good = png_bytes(); (wc / "assets").mkdir()
        (wc / "assets/ok.png").write_bytes(good)
        size, s256, s1 = T.bytes_digests(good)
        (wc / ".binreg/receipts").mkdir(parents=True)
        (wc / ".binreg/receipts/r.json").write_text(json.dumps({"files": [{"dest": "assets/ok.png", "size": size, "sha256": s256,
                                                                        "approval": "approved", "approval_ref": "x", "rights": "own"}]}))
        subprocess.check_call(["git", "-C", str(wc), "add", "."])
        subprocess.check_call(["git", "-C", str(wc), "commit", "-qm", "a"])
        r = T.qa_tree(wc, "origin/main", strict=True)
        self.assertEqual(r["result"], "PASS", r)
        (wc / "assets/ok.png").write_bytes(png_bytes(rgb=(1, 2, 3)))
        subprocess.check_call(["git", "-C", str(wc), "commit", "-qam", "b"])
        r = T.qa_tree(wc, "origin/main", strict=True)
        self.assertEqual(r["result"], "FAIL")
        self.assertIn("receipt-sha256-mismatch", json.dumps(r))
        subprocess.check_call(["git", "-C", str(wc), "mv", "assets/ok.png", "assets/renamed.png"])
        subprocess.check_call(["git", "-C", str(wc), "commit", "-qm", "c"])
        r = T.qa_tree(wc, "origin/main", strict=True)
        self.assertIn("assets/renamed.png", json.dumps(r))  # renames are not skipped


if __name__ == "__main__":
    unittest.main()
