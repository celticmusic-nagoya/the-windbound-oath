"""Credential-free source binding tests. No real GUI, protected bytes, or upload."""
import ast, base64, hashlib, io, json, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
import pack_transfer as pack
import transfer_private_release as transfer
import restore_morwen_preserved as restore
import morwen_public_front_trial as ft
import morwen_public_recovery_reset08 as q
import morwen_w171_workcopy as w
import morwen_public_recovery as r

ROOT = Path(__file__).resolve().parents[2]
PROFILE = ROOT/'.github/morwen/vrm-export-profile.json'
SCRIPTS = Path(__file__).resolve().parent

def metadata_validator():
    code=(SCRIPTS/'vrm_export_session.sh').read_text().split("<<'PY'\n",1)[1].rsplit('\nPY',1)[0]
    tree=ast.parse(code)
    names={'SOURCE','REQUIRED_PRIVATE'}
    body=[n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in names for t in n.targets) or isinstance(n,ast.FunctionDef) and n.name in ('require','profile_metadata')]
    import re
    scope={'re':re}
    exec(compile(ast.Module(body=body,type_ignores=[]),'export-validator','exec'),scope)
    return scope['profile_metadata']

class TestReset10(unittest.TestCase):
    def setUp(self):
        self.profile=json.loads(PROFILE.read_text())
        self.validate=metadata_validator()
    def reviewed_fixture(self):
        return dict(self.profile,review_state='OWNER_ONLY_INTEGRATION_PROFILE',execution_authorized=True)
    def candidate_fixture(self):
        return dict(self.profile,review_state='CANDIDATE_REVIEW_REQUIRED',execution_authorized=False)
    def test_candidate_fixture_refused(self):
        with self.assertRaises(SystemExit):self.validate(self.candidate_fixture())
    def test_profile_mixed_flags_refused(self):
        for profile in (dict(self.candidate_fixture(),execution_authorized=True),
                        dict(self.reviewed_fixture(),execution_authorized=False),
                        dict(self.reviewed_fixture(),execution_authorized=1)):
            with self.subTest(profile_state=profile['review_state'],flag=profile['execution_authorized']):
                with self.assertRaises(SystemExit):self.validate(profile)
    def test_exact_reviewed_fixture(self):
        self.assertEqual(self.validate(self.reviewed_fixture())['name'],'Morwen-transfer-W171')
    def test_wrong_source(self):
        with self.assertRaises(SystemExit):self.validate(dict(self.reviewed_fixture(),source_sha256='0'*64))
    def test_wrong_pin(self):
        with self.assertRaises(SystemExit):self.validate(dict(self.reviewed_fixture(),source_evidence_pin_blob='0'*40))
    def test_wrong_rights(self):
        p=self.reviewed_fixture()
        p['expected_meta']=dict(p['expected_meta'],allowRedistribution=True)
        with self.assertRaises(SystemExit):self.validate(p)
    def test_wrong_sequence(self):
        with self.assertRaises(SystemExit):self.validate(dict(self.reviewed_fixture(),sequence='M01-44733016182-v1'))
    def test_profile_gate_before_gui(self):
        s=(SCRIPTS/'vrm_export_session.sh').read_text()
        self.assertLess(s.index('meta = profile_metadata(profile)'),s.index('subprocess.run(["bash", str(Path(scripts)/"capture_transfer_views.sh")'))
        self.assertNotIn('bash "$scripts/capture_transfer_views.sh"',s)
    def test_source_chain_pack_and_receive(self):
        self.assertEqual(pack.SOURCE,transfer.SOURCE)
        self.assertEqual(pack.SOURCE,w.NATIVE_SHA)
        self.assertEqual(pack.SOURCE,self.profile['source_sha256'])
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); root.chmod(0o700); (root/'views').mkdir()
            raw=b'synthetic-vrm-bytes'; (root/'Morwen-transfer.vrm').write_bytes(raw)
            captures={}
            for name in pack.VIEWS:
                b=name.encode(); (root/'views'/f'{name}.png').write_bytes(b)
                captures[name]=hashlib.sha256(b).hexdigest()
            rec=dict(scope='PRIVATE_TRANSFER_CANDIDATE_REVIEW_REQUIRED',native_sha256=w.NATIVE_SHA,vrm_structure={'version':'1.0'},vrm_sha256=hashlib.sha256(raw).hexdigest(),capture_sha256=captures)
            (root/'transfer-receipt.json').write_text(json.dumps(rec))
            out=root/'transfer.zip'; pack.pack(root,out)
            self.assertEqual(transfer.package(out.read_bytes())['native_sha256'],w.NATIVE_SHA)
            with self.assertRaises(ValueError): transfer.package(out.read_bytes(),restore.NATIVE_SHA)
    def test_restore_contract_fixture(self):
        p=dict(native_sha256=w.NATIVE_SHA,native_bytes=w.NATIVE_BYTES,blob=w.BLOB,evidence_asset=1,evidence_bytes=3,evidence_sha256='a'*64)
        pin=dict(status='READ_ONLY_LINEAGE_PIN_NOT_EXPORT_APPROVAL',export_authorized=False,candidate=p)
        def api(token,method,url,**kw):
            self.assertEqual(method,'GET')
            if '/git/blobs/' in url:return dict(sha=w.BLOB,encoding='base64',size=w.NATIVE_BYTES,content=base64.b64encode(b'fixture').decode())
            if kw.get('binary'):return b'abc'
            return dict(id=1,name='Morwen-native-recovery.zip',size=3,digest='sha256:'+'a'*64,state='uploaded')
        with patch.object(r,'private'),patch.object(ft,'pinned_blob',return_value=json.dumps(pin).encode()),patch.object(w,'check_native',return_value=b'fixture') as check,patch.object(q,'verify_evidence') as ev:
            self.assertEqual(restore.restore_w171(api,'fake'),b'fixture')
            check.assert_called_once_with(b'fixture')
            ev.assert_called_once_with(b'abc',p)
        p['native_sha256']='0'*64
        with patch.object(r,'private'),patch.object(ft,'pinned_blob',return_value=json.dumps(pin).encode()):
            with self.assertRaises(ValueError):restore.restore_w171(api,'fake')
    def assert_paired_state(self,contract,profile_bytes):
        profile=json.loads(profile_bytes)
        self.assertEqual(contract['restore_source'],'private_blob_w171')
        self.assertEqual(contract['profile_sha256'],hashlib.sha256(profile_bytes).hexdigest())
        state=contract['review_state']
        if state=='CANDIDATE_REVIEW_REQUIRED':
            self.assertEqual(profile['review_state'],'CANDIDATE_REVIEW_REQUIRED')
            self.assertIs(profile['execution_authorized'],False)
            with self.assertRaises(SystemExit):self.validate(profile)
        elif state=='REVIEWED_FOR_OWNER_LAUNCH':
            self.assertEqual(profile['review_state'],'OWNER_ONLY_INTEGRATION_PROFILE')
            self.assertIs(profile['execution_authorized'],True)
            self.assertEqual(self.validate(profile)['name'],'Morwen-transfer-W171')
        else:
            self.fail('unknown contract review state')
    def test_checked_in_contract_and_profile(self):
        c=json.loads((ROOT/'.github/morwen/reviewed-launch-contract.json').read_text())
        self.assert_paired_state(c,PROFILE.read_bytes())
    def test_both_consistent_states(self):
        for state,profile in [('CANDIDATE_REVIEW_REQUIRED',self.candidate_fixture()),
                              ('REVIEWED_FOR_OWNER_LAUNCH',self.reviewed_fixture())]:
            raw=json.dumps(profile).encode()
            with self.subTest(state=state):
                self.assert_paired_state(dict(review_state=state,restore_source='private_blob_w171',
                                              profile_sha256=hashlib.sha256(raw).hexdigest()),raw)
    def test_inconsistent_states_rejected(self):
        for state in ('CANDIDATE_REVIEW_REQUIRED','REVIEWED_FOR_OWNER_LAUNCH','UNKNOWN'):
            for profile in (self.candidate_fixture(),self.reviewed_fixture(),
                            dict(self.reviewed_fixture(),execution_authorized=False),
                            dict(self.candidate_fixture(),execution_authorized=True)):
                valid=(state=='CANDIDATE_REVIEW_REQUIRED' and profile==self.candidate_fixture()
                       or state=='REVIEWED_FOR_OWNER_LAUNCH' and profile==self.reviewed_fixture())
                if valid:continue
                raw=json.dumps(profile).encode()
                with self.subTest(state=state,profile_state=profile['review_state'],flag=profile['execution_authorized']):
                    with self.assertRaises(AssertionError):
                        self.assert_paired_state(dict(review_state=state,restore_source='private_blob_w171',
                                                      profile_sha256=hashlib.sha256(raw).hexdigest()),raw)
    def test_digest_mismatch_rejected(self):
        raw=json.dumps(self.candidate_fixture()).encode()
        with self.assertRaises(AssertionError):
            self.assert_paired_state(dict(review_state='CANDIDATE_REVIEW_REQUIRED',restore_source='private_blob_w171',
                                          profile_sha256='0'*64),raw)
    def test_no_manual_repo_vars_in_scoped_launch(self):
        launcher=(ROOT/'.github/workflows/morwen-request-launch.yml').read_text()
        worker=(ROOT/'.github/workflows/morwen-vroid-macos-probe.yml').read_text()
        for name in ('MORWEN_VRM_LAUNCH_REVIEWED','MORWEN_PRIVATE_TRANSFER_APPROVED','MORWEN_TRANSFER_ASSET_KEY'):
            self.assertNotIn('vars.'+name,launcher+worker)
        launcher=launcher.split('\n  accept-vrm-transfer:\n',1)[1]
        self.assertIn('TRANSFER_ASSET: MORWEN',launcher)
        self.assertLess(launcher.index('const request=validate('),launcher.index('verifyContract(contract,blob,profile,'))
        self.assertLess(launcher.index('verifyContract(contract,blob,profile,'),launcher.index('const reservation=cas("reserve"'))
        self.assertLess(launcher.index('const reservation=cas("reserve"'),launcher.index('wf+"/dispatches"'))
    def test_approval_derived_only_after_bound_lease(self):
        worker=(ROOT/'.github/workflows/morwen-vroid-macos-probe.yml').read_text()
        producer=worker.split('- name: Verify reviewed transfer fence and exact checkpoint profile',1)[1].split('- name: Restore preserved native checkpoint',1)[0]
        consumer=worker.split('- name: Verify same run-bound fence on Blender runner',1)[1].split('- name: Receive exact private VRM',1)[0]
        marker='f.write("MORWEN_PRIVATE_TRANSFER_APPROVED=true\\n")'
        self.assertEqual(worker.count(marker),2)
        for step in (producer,consumer):
            self.assertLess(step.index('token = await_bound' if step is producer else 'token=await_bound'),step.index(marker))
        self.assertLess(producer.index('assert approved["execution_authorized"] is True'),producer.index(marker))
        self.assertLess(producer.index('assert comment["body"]'),producer.index(marker))
        self.assertIn('needs: vrm-export-protected',worker)
        self.assertEqual(worker.count('environment: two-private-preservation'),2)
        self.assertNotIn('MORWEN_PRIVATE_TRANSFER_APPROVED: true',worker)
if __name__=='__main__':unittest.main()
