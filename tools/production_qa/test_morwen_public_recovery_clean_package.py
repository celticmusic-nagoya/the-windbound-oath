"""Synthetic local evidence validation; never invokes VRoid or private transport."""
import io
import json
import struct
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path
import morwen_public_recovery_clean_package as m


def native(version=0):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        z.writestr('meta.json', json.dumps(dict(vroidVersionMajor=2, vroidVersionMinor=16, vroidVersionPatch=version)))
        z.writestr('v1model/meta.json', '{}')
        z.writestr('v1model/data.bin', b'SYNTHETIC')
        z.writestr('thumbnails/thumbnail.jpg', b'SYNTHETIC')
    return buf.getvalue()


def png(width=1024):
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, 768, 8, 0, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(b'\0' * ((width + 1) * 768))) + chunk(b'IEND', b'')


class CleanPackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.ev = self.root / 'evidence'; self.ev.mkdir()
        self.doc = self.root / 'model.vroid'
        b = native(); self.doc.write_bytes(b); (self.ev / 'model.vroid').write_bytes(b)
        (self.ev / 'new-native.json').write_text(json.dumps(dict(sha256=m.sha(b), members=m.native_members(b), status='FRESH_SAVE_REOPEN_PENDING')))
        (self.ev / 'clean-start-status.txt').write_text(m.STATUS)
        labels = {'clean-home-ready': 'Sample Models\nNew', 'clean-base-choice': 'Select a base to start with\nFem', 'clean-new-editor': 'Untitled*\nFace Sets', 'clean-save-dialog': 'Save As:\nDocuments\nmodel', 'clean-saved-editor': 'model.vroid', 'clean-reopen-home': 'Recently Edited\nOpen', 'clean-open-selected': 'model.vroid\nCancel', 'clean-reopened-editor': 'model.vroid\nFace Sets'}
        shot = png()
        for n in m.STAGES:
            (self.ev / (n + '.png')).write_bytes(shot)
            (self.ev / (n + '.txt')).write_text(labels.get(n, 'SYNTHETIC'))

    def pack(self):
        return m.pack(self.root, self.doc, '123', 'a' * 40)

    def test_reproducible_roundtrip(self):
        a = self.pack(); self.assertEqual(a, self.pack())
        with zipfile.ZipFile(io.BytesIO(a)) as z:
            self.assertEqual(len(z.namelist()), 25)
            self.assertEqual(z.testzip(), None)
            hashes = json.loads(z.read('SHA256SUMS.json'))
            self.assertTrue(all(m.sha(z.read(n)) == v for n, v in hashes.items()))
            receipt = json.loads(z.read('receipt.json'))
            self.assertIsNone(receipt['source_native']); self.assertFalse(receipt['formal_adoption'])

    def test_recent_only_home(self):
        (self.ev / 'clean-home-ready.txt').write_text('Recently Edited\nNew Open')
        self.assertTrue(self.pack())

    def test_no_home_anchor(self):
        (self.ev / 'clean-home-ready.txt').write_text('New Open')
        with self.assertRaises(ValueError): self.pack()

    def test_bad_status(self):
        (self.ev / 'clean-start-status.txt').write_text('NOT_RUN')
        with self.assertRaises(ValueError): self.pack()

    def test_changed_document(self):
        self.doc.write_bytes(b'changed')
        with self.assertRaises(ValueError): self.pack()

    def test_wrong_version(self):
        with self.assertRaises(ValueError): m.native_members(native(1))

    def test_duplicate_native_entry(self):
        buf = io.BytesIO(native())
        with zipfile.ZipFile(buf, 'a') as z: z.writestr('extra', 'extra')
        with self.assertRaises(ValueError): m.native_members(buf.getvalue())

    def test_manifest_changed(self):
        (self.ev / 'new-native.json').write_text('{}')
        with self.assertRaises(ValueError): self.pack()

    def test_duplicate_manifest_key(self):
        with self.assertRaises(ValueError): m.unique_json(b'{"a":1,"a":2}')

    def test_wrong_screenshot_dimensions(self):
        (self.ev / 'clean-reopened-editor.png').write_bytes(png(1000))
        with self.assertRaises(ValueError): self.pack()

    def test_corrupt_png_crc(self):
        a = bytearray(png()); a[-1] ^= 1
        (self.ev / 'clean-reopened-editor.png').write_bytes(a)
        with self.assertRaises(ValueError): self.pack()

    def test_missing_stage(self):
        (self.ev / 'clean-base-choice.png').unlink()
        with self.assertRaises(ValueError): self.pack()

    def test_dirty_title(self):
        (self.ev / 'clean-reopened-editor.txt').write_text('model.vroid*\nFace Sets')
        with self.assertRaises(ValueError): self.pack()

    def test_wrong_screen(self):
        (self.ev / 'clean-base-choice.txt').write_text('Unknown screen')
        with self.assertRaises(ValueError): self.pack()

    def test_symlink(self):
        p = self.ev / 'model.vroid'; p.unlink(); p.symlink_to(self.doc)
        with self.assertRaises(ValueError): self.pack()


if __name__ == '__main__': unittest.main(verbosity=2)
