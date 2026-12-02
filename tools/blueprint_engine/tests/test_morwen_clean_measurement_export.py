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

    def test_version_and_multiline_title(self):
        for version in ("0.1", "2.16.0"):
            self.meta["version"] = version
            self.verify()
        for version in ("0x1", "0", "0.1.2.3", "0\\x1"):
            self.meta["version"] = version
            with self.assertRaises(SystemExit): self.verify()
        for separator in ("\n", "\r\n", "|"):
            self.assertTrue(m.exact_title("Body" + separator + "model.vroid"))
        self.assertFalse(m.exact_title("Body\nmodel.vroid*"))


class PairExportPackageTests(unittest.TestCase):
    def fixture(self, root):
        import json
        from PIL import Image
        pair_dir = root / "pair"
        pair_dir.mkdir(mode=0o700)
        pair = dict(status="VERIFIED_PRIVATE_MEASUREMENT_INPUTS_NOT_ADOPTED",
                    head_size={"standard":0.0,"candidate":.05},
                    source_sha256={},native_members={})
        for role in ("standard", "candidate"):
            raw = native_model(role.encode())
            (pair_dir / (role + ".vroid")).write_bytes(raw)
            pair["source_sha256"][role] = m.digest(raw)
            pair["native_members"][role] = native.native_members(raw)
        pair_raw = json.dumps(pair).encode()
        (pair_dir / "pair-receipt.json").write_bytes(pair_raw)
        pair_pin = m.digest(pair_raw)
        exports, profiles, structures = {}, {}, {}
        for role in ("standard", "candidate"):
            d = root / role
            d.mkdir(mode=0o700)
            exports[role] = d
            meta = dict(m.REQUIRED_PRIVATE,name="Morwen-measure-"+role,version="0.1",authors=["Synthetic"])
            profile = dict(app_version="2.16.0", source_sha256=pair["source_sha256"][role],
                           pair_receipt_sha256=pair_pin, role=role, sequence="CLEAN-BODY-MEASUREMENT-v1",
                           review_state="REVIEWED_PRIVATE_MEASUREMENT_PROFILE",
                           license_review_ref="synthetic review", expected_meta=meta)
            p = d / "profile.json"
            p.write_bytes(json.dumps(profile).encode())
            pin = m.digest(p.read_bytes())
            profiles[role] = (p,pin)
            vrm = ("synthetic-" + role).encode()
            (d / "measurement.vrm").write_bytes(vrm)
            structures[vrm] = dict(version="1.0",meta=meta)
            Image.new("RGB",(1024,768)).save(d / "vrm-options.png")
            Image.new("RGB",(1024,768)).save(d / "measurement-reopened-editor.png")
            (d / "measurement-reopened-editor.txt").write_text("model.vroid | Face Sets")
            receipt = dict(status="PRIVATE_MEASUREMENT_EXPORT_REVIEW_REQUIRED",role=role,
                native_sha256=pair["source_sha256"][role],pair_receipt_sha256=pair_pin,
                profile_sha256=pin,head_size=pair["head_size"][role],vrm_sha256=m.digest(vrm),
                vrm_structure=structures[vrm],source_unchanged=True,formal_adoption=False,
                D4="NOT_ASSESSED",options_status="OBSERVED_DEFAULTS_REDUCTION_UNQUALIFIED",
                options_sha256=m.digest((d/"vrm-options.png").read_bytes()),
                reopen_png_sha256=m.digest((d/"measurement-reopened-editor.png").read_bytes()),
                reopen_ocr_sha256=m.digest((d/"measurement-reopened-editor.txt").read_bytes()))
            (d / "export-receipt.json").write_bytes(json.dumps(receipt).encode())
        return pair_dir,pair_pin,exports,profiles,structures

    def run_case(self, mutation=None):
        import json, zipfile
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            pair,pin,exports,profiles,structures = self.fixture(root)
            out = root / "private.zip"
            if mutation:
                mutation(pair,exports,profiles,out)
            with patch.object(m,"inspect_vrm",side_effect=lambda raw: structures[raw]):
                if mutation:
                    with self.assertRaises((ValueError,SystemExit)):
                        m.pack_measurement_pair(pair,pin,exports,profiles,out)
                    if not out.exists(): return
                    self.assertEqual(out.read_bytes(),b"protected")
                else:
                    digest = m.pack_measurement_pair(pair,pin,exports,profiles,out)
                    self.assertEqual(m.digest(out.read_bytes()),digest)
                    self.assertEqual(out.stat().st_mode & 0o077,0)
                    with zipfile.ZipFile(out) as z:
                        self.assertIsNone(z.testzip())
                        hashes=json.loads(z.read("SHA256SUMS.json"))
                        self.assertEqual(set(z.namelist()),set(hashes)|{"SHA256SUMS.json"})
                        self.assertTrue(all(m.digest(z.read(n))==v for n,v in hashes.items()))
                        self.assertFalse(any(n.endswith(".vroid") for n in z.namelist()))
                        self.assertEqual(json.loads(z.read("measurement-pair.json"))["D4"],"NOT_ASSESSED")

    def test_private_pack(self): self.run_case()
    def test_existing_package(self):
        self.run_case(lambda p,e,f,o: o.write_bytes(b"protected"))
    def test_missing_role(self):
        self.run_case(lambda p,e,f,o: e.pop("candidate"))
    def test_swapped_role(self):
        self.run_case(lambda p,e,f,o: e.update(candidate=e["standard"]))
    def test_changed_native(self):
        self.run_case(lambda p,e,f,o: (p/"standard.vroid").write_bytes(native_model(b"changed")))
    def test_changed_profile(self):
        self.run_case(lambda p,e,f,o: f["standard"][0].write_bytes(b"{}"))
    def test_changed_options(self):
        self.run_case(lambda p,e,f,o: (e["standard"]/"vrm-options.png").write_bytes(b"bad"))
    def test_changed_receipt(self):
        self.run_case(lambda p,e,f,o: (e["candidate"]/"export-receipt.json").write_bytes(b"{}"))

    def test_changed_reopen(self):
        self.run_case(lambda p,e,f,o: (e["candidate"]/"measurement-reopened-editor.txt").write_text("model.vroid* | Face Sets"))
    def test_restore_each_role(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            pair,_,_,_,_ = self.fixture(root)
            data = json.loads((pair/"pair-receipt.json").read_text())
            for role in ("standard","candidate"):
                dest = root / (role+".vroid")
                m.restore_role(pair,data,role,dest)
                self.assertEqual(dest.read_bytes(),(pair/(role+".vroid")).read_bytes())
                with self.assertRaises(SystemExit): m.restore_role(pair,data,role,dest)
    def test_restore_changed_source(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            pair,_,_,_,_ = self.fixture(root)
            data = json.loads((pair/"pair-receipt.json").read_text())
            (pair/"standard.vroid").write_bytes(native_model(b"wrong"))
            dest = root/"model.vroid"
            with self.assertRaises(SystemExit): m.restore_role(pair,data,"standard",dest)
            self.assertFalse(dest.exists())
    def test_home_and_reopen_guards(self):
        m.home_anchor("Recently Edited | New Open")
        m.reopened_anchor("model.vroid | Face Sets")
        for text in ("Recently Edited | Cancel","Sample Models | Untitled*"):
            with self.assertRaises(SystemExit): m.home_anchor(text)
        for text in ("model.vroid* | Face Sets","model.vroid | Cancel | Face Sets","model.vroid"):
            with self.assertRaises(SystemExit): m.reopened_anchor(text)
    def test_qualified_home_helper(self):
        self.assertIn("boundingBox(for:range)", m.qualified_home_helper())

class ExportCompletionTests(unittest.TestCase):
    def frame(self, body=b"synthetic-body"):
        import struct
        return struct.pack("<4sII",b"glTF",2,12+len(body))+body

    def test_wait_for_partial_file_then_two_identical_complete_reads(self):
        raw=self.frame()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"measurement.vrm"
            steps=[]
            def pause(_):
                steps.append(1)
                if len(steps)==1: p.write_bytes(raw[:8])
                if len(steps)==2: p.write_bytes(raw[:12])
                if len(steps)==3: p.write_bytes(raw)
            with patch.object(m,"verify_export",return_value={"version":"1.0"}) as check:
                got,meta=m.wait_verified_export(p,{},attempts=6,pause=pause)
            self.assertEqual(got,raw)
            self.assertEqual(meta,{"version":"1.0"})
            self.assertEqual(len(steps),4)
            check.assert_called_once_with(raw,{})

    def test_same_size_changed_bytes_require_fresh_stability(self):
        a=self.frame(b"first-version")
        b=self.frame(b"other-version")
        self.assertEqual(len(a),len(b))
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"measurement.vrm"
            p.write_bytes(a)
            steps=[]
            def pause(_):
                steps.append(1)
                if len(steps)==1:p.write_bytes(b)
            with patch.object(m,"verify_export",return_value={"version":"1.0"}) as check:
                got,_=m.wait_verified_export(p,{},attempts=4,pause=pause)
            self.assertEqual(got,b)
            self.assertEqual(len(steps),2)
            check.assert_called_once_with(b,{})

    def test_complete_invalid_vrm_is_not_retried(self):
        raw=self.frame()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"measurement.vrm";p.write_bytes(raw)
            pauses=[]
            with patch.object(m,"verify_export",side_effect=ValueError("invalid VRM")) as check:
                with self.assertRaisesRegex(ValueError,"invalid VRM"):
                    m.wait_verified_export(p,{},attempts=6,pause=lambda _:pauses.append(1))
            check.assert_called_once()
            self.assertEqual(len(pauses),1)

    def test_truncated_timeout_does_not_parse(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"measurement.vrm";p.write_bytes(self.frame()[:12])
            with patch.object(m,"verify_export") as check:
                with self.assertRaisesRegex(SystemExit,"VRM_OUTPUT_NOT_COMPLETE_AND_STABLE"):
                    m.wait_verified_export(p,{},attempts=3,pause=lambda _:None)
            check.assert_not_called()

    def test_wrong_type_and_invalid_header_stop(self):
        import struct
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"measurement.vrm"
            real=Path(tmp)/"real.vrm";real.write_bytes(self.frame())
            p.symlink_to(real)
            with self.assertRaisesRegex(SystemExit,"unexpected VRM output type"):
                m.wait_verified_export(p,{},attempts=2,pause=lambda _:None)
            p.unlink()
            p.write_bytes(struct.pack("<4sII",b"glTF",2,m.CAP+1))
            with self.assertRaisesRegex(SystemExit,"invalid VRM container header"):
                m.wait_verified_export(p,{},attempts=2,pause=lambda _:None)

class RolePackageTests(unittest.TestCase):
    fixture = PairExportPackageTests.fixture
    def test_single_role_survives_missing_other_role(self):
        import json, zipfile
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            pair,pin,exports,profiles,structures=self.fixture(root)
            (exports["candidate"]/"measurement.vrm").unlink()
            out=root/"standard.zip"
            with patch.object(m,"inspect_vrm",side_effect=lambda raw: structures[raw]):
                a=m.pack_measurement_role(pair,pin,"standard",exports["standard"],profiles["standard"],out)
                b=m.pack_measurement_role(pair,pin,"standard",exports["standard"],profiles["standard"],root/"repeat.zip")
            self.assertEqual(a,b)
            self.assertEqual(out.read_bytes(),(root/"repeat.zip").read_bytes())
            with zipfile.ZipFile(out) as z:
                self.assertEqual(set(json.loads(z.read("measurement-role.json"))["vrm_sha256"]),{"standard"})
                self.assertFalse(any(n.startswith("candidate/") for n in z.namelist()))
                self.assertEqual(z.testzip(),None)

    def test_interrupted_package_not_published_and_retry(self):
        import os
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            pair,pin,exports,profiles,structures=self.fixture(root)
            out=root/"standard.zip"
            args=(pair,pin,"standard",exports["standard"],profiles["standard"],out)
            with patch.object(m,"inspect_vrm",side_effect=lambda raw: structures[raw]):
                with patch.object(m.os,"fsync",side_effect=OSError("synthetic interruption")):
                    with self.assertRaises(OSError): m.pack_measurement_role(*args)
                self.assertFalse(out.exists())
                self.assertFalse(any(x.name.startswith(".package-") for x in root.iterdir()))
                self.assertEqual(m.pack_measurement_role(*args),m.digest(out.read_bytes()))

    def test_incomplete_package_is_not_success(self):
        import json, zipfile
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            pair,pin,exports,profiles,structures=self.fixture(root)
            out=root/"incomplete.zip"
            with patch.object(m,"inspect_vrm",side_effect=lambda raw: structures[raw]):
                m.pack_measurement_role(pair,pin,"standard",exports["standard"],profiles["standard"],out,incomplete=True)
            with zipfile.ZipFile(out) as z:
                info=json.loads(z.read("measurement-role.json"))
                self.assertEqual(info["status"],"PRIVATE_VRM_INCOMPLETE_SESSION_EVIDENCE_ONLY")
                self.assertEqual(info["session_status"],"QUIT_SOURCE_GATE_NOT_PASSED")
                self.assertFalse(info["formal_adoption"])
