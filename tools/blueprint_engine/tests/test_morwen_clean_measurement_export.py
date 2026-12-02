"""Synthetic preflight tests for the clean-pair export adapter; no GUI."""
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from blueprint_engine import morwen_clean_measurement_export as m
from blueprint_engine.tests.test_morwen_body_source_pair import native_model
from production_qa import morwen_public_recovery_clean_package as native

class ExportTests(unittest.TestCase):
    def setUp(self):
        self.pin="a"*64
        self.pair=dict(status="VERIFIED_PRIVATE_MEASUREMENT_INPUTS_NOT_ADOPTED",
                       head_size={"standard":0.0,"candidate":.05},
                       source_sha256={"standard":"b"*64,"candidate":"c"*64})
        self.meta=dict(m.REQUIRED_PRIVATE,name="Morwen-measure-standard",version="0.1",authors=["Synthetic"])
        self.profile=dict(app_version="2.16.0",source_sha256="b"*64,pair_receipt_sha256=self.pin,
                     role="standard",sequence="CLEAN-BODY-MEASUREMENT-v1",
                     review_state="REVIEWED_PRIVATE_MEASUREMENT_PROFILE",
                     license_review_ref="synthetic review",expected_meta=self.meta)
    def verify(self):
        return m.profile_metadata(self.profile,self.pair,"standard",self.pin)
    def test_exact_role(self):
        self.assertEqual(self.verify(),("b"*64,self.meta))
    def test_candidate_role(self):
        self.profile.update(role="candidate",source_sha256="c"*64)
        self.meta["name"]="Morwen-measure-candidate"
        self.assertEqual(m.profile_metadata(self.profile,self.pair,"candidate",self.pin)[0],"c"*64)
    def test_wrong_source(self):
        self.profile["source_sha256"]="c"*64
        with self.assertRaises(SystemExit):self.verify()
    def test_wrong_pair(self):
        self.profile["pair_receipt_sha256"]="d"*64
        with self.assertRaises(SystemExit):self.verify()
    def test_old_sequence(self):
        self.profile["sequence"]="W171-RESET10-v1"
        with self.assertRaises(SystemExit):self.verify()
    def test_missing_review(self):
        self.profile["license_review_ref"]=""
        with self.assertRaises(SystemExit):self.verify()
    def test_wrong_name(self):
        self.meta["name"]="Morwen-measure-candidate"
        with self.assertRaises(SystemExit):self.verify()
    def test_permission_expansion(self):
        self.meta["allowRedistribution"]=True
        with self.assertRaises(SystemExit):self.verify()
    def test_extra_meta(self):
        self.meta["extra"]="x"
        with self.assertRaises(SystemExit):self.verify()
    def test_title_exact(self):
        self.assertTrue(m.exact_title("VRoid Studio 2.16.0 - model.vroid | Face"))
        self.assertTrue(m.exact_title("Body | model.vroid"))
        for s in ("model.vroid*", "other-model.vroid", "model.vroid.backup", "VRoid Studio 2.16.0 - wrong.vroid"):
            self.assertFalse(m.exact_title(s))
    def test_pinned_json(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.json";p.write_bytes(b'{"ok":true}')
            self.assertEqual(m.read_pinned_json(p,m.digest(p.read_bytes())),{"ok":True})
            with self.assertRaises(SystemExit):m.read_pinned_json(p,"f"*64)
    def test_native_copy_guard(self):
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/"live.vroid";b=Path(d)/"staged.vroid";raw=native_model(b"test")
            a.write_bytes(raw);b.write_bytes(raw)
            m.check_source(a,b,m.digest(raw),native.native_members(raw))
            a.write_bytes(native_model(b"wrong"))
            with self.assertRaises(SystemExit):m.check_source(a,b,m.digest(raw),native.native_members(raw))
    def test_export_metadata(self):
        with patch.object(m,"inspect_vrm",return_value=dict(version="1.0",meta=self.meta)):
            self.assertEqual(m.verify_export(b"synthetic",self.meta)["version"],"1.0")
    def test_export_rights_mismatch(self):
        with patch.object(m,"inspect_vrm",return_value=dict(version="1.0",meta=dict(self.meta,allowRedistribution=True))):
            with self.assertRaises(SystemExit):m.verify_export(b"synthetic",self.meta)
    def test_export_version_mismatch(self):
        with patch.object(m,"inspect_vrm",return_value=dict(version="0.0",meta=self.meta)):
            with self.assertRaises(SystemExit):m.verify_export(b"synthetic",self.meta)
