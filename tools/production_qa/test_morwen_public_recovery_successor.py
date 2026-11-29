"""Credential-free tests of the successor staging/reopen/preservation boundary."""
import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import morwen_public_recovery_successor as s
from test_morwen_public_recovery_verified_trial import fixture, seal

class SuccessorStageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'morwen-private-recovery';self.root.mkdir()
        (self.root/'evidence').mkdir()
        self.home=Path(self.tmp.name)/'home';(self.home/'Documents').mkdir(parents=True)
        self.env=dict(DEST_TOKEN='private',GH_TOKEN='public',GITHUB_RUN_ID='1',RUNNER_TEMP=self.tmp.name,HOME=str(self.home))
        d,p,self.native=fixture()
        self.shot=b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRfixture'
        d.update({k:self.shot for k in s.VIEWS})
        self.archive,self.pin=seal(d,p)
        self.pin['status']='OWNER_REPORTED_PIN_NOT_INDEPENDENTLY_READ_BACK'
        self.pin_raw=json.dumps(self.pin).encode()
        self.patch_blob=patch.object(s,'PIN_BLOB',s.ft.git_sha(self.pin_raw));self.patch_blob.start();self.addCleanup(self.patch_blob.stop)
        self.calls=[]
        for name in ('identity','private','check_active'):
            p=patch.object(s.r,name,lambda *a,_name=name:self.calls.append(_name));p.start();self.addCleanup(p.stop)
        p=patch.object(s.ft,'pinned_blob',lambda *a:self.pin_raw);p.start();self.addCleanup(p.stop)
    def api(self,token,method,url,**kw):
        self.assertEqual(method,'GET');self.calls.append((token,url,kw))
        if '/git/ref/' in url:return {'ref':'refs/heads/feature/morwen-artdirected-sculpt-20261119','object':{'sha':self.pin['owner_head']}}
        if kw.get('binary'):return self.archive
        return dict(id=self.pin['asset_id'],name='Morwen-native-front-trial.zip',size=self.pin['size'],state='uploaded',digest='sha256:'+self.pin['archive_sha256'])
    def prepare(self):s.prepare(self.api,self.env,self.root)
    def reopened(self):
        self.prepare();ev=self.root/'evidence'
        (ev/'input-model.vroid').write_bytes(self.native)
        (self.home/'Documents/Morwen-resume.vroid').write_bytes(self.native)
        (ev/'recovery-result.txt').write_text('REOPENED_READONLY_SOURCE_UNCHANGED\n')
        (ev/'resumed-editor.txt').write_text('Morwen-resume.vroid\nFace\nBody')
        (ev/'resumed-editor.png').write_bytes(self.shot)
    def test_prepare_exact_readonly(self):
        self.prepare();p=Path(self.env['RUNNER_TEMP'])/'Morwen-resume.vroid'
        self.assertEqual(p.read_bytes(),self.native);self.assertEqual(p.stat().st_mode&0o777,0o400)
        self.assertEqual((self.root/'source.zip').read_bytes(),self.archive)
    def test_existing_path_blocks(self):
        p=Path(self.env['RUNNER_TEMP'])/'Morwen-resume.vroid';p.write_bytes(b'existing')
        with self.assertRaises(ValueError):self.prepare()
        self.assertEqual(p.read_bytes(),b'existing')
    def test_tampered_archive_blocks(self):
        self.archive=self.archive[:-1]+b'x'
        with self.assertRaises(ValueError):self.prepare()
        self.assertFalse((self.root/'source.zip').exists())
    def test_evidence_distinguishes_prior_views(self):
        self.reopened();out=s.evidence(self.root,self.env);receipt=json.loads(out['receipt.json'])
        self.assertEqual(receipt['scalp_registration'],'NOT_RUN')
        self.assertEqual(receipt['prior_view_origin'],'verified source archive; not fresh captures')
        self.assertEqual(set(out),set(s.VIEWS)|{'reopened-editor.png','receipt.json','SHA256SUMS.json'})
        self.assertEqual(json.loads(out['SHA256SUMS.json']),{k:s.r.sha(x) for k,x in out.items() if k!='SHA256SUMS.json'})
    def test_dirty_title_blocks(self):
        self.reopened();(self.root/'evidence/resumed-editor.txt').write_text('Morwen-resume.vroid*')
        with self.assertRaises(ValueError):s.evidence(self.root,self.env)
    def test_changed_copy_blocks(self):
        self.reopened();(self.home/'Documents/Morwen-resume.vroid').write_bytes(b'changed')
        with self.assertRaises(ValueError):s.evidence(self.root,self.env)
    def test_fence_blocks_changed_owner(self):
        self.prepare()
        def changed(*args,**kw):return {'ref':'refs/heads/feature/morwen-artdirected-sculpt-20261119','object':{'sha':'c'*40}}
        with self.assertRaises(ValueError):s.fence(changed,self.env,self.root)
    def test_preserve_only_verified_evidence(self):
        self.reopened()
        with patch.object(s.r,'publish_private') as publish:s.preserve(self.api,self.env,self.root)
        self.assertEqual(publish.call_count,1);a=publish.call_args.args
        self.assertEqual(a[-1],'recovery')
        with zipfile.ZipFile(io.BytesIO(a[-2])) as z:
            self.assertIsNone(z.testzip());self.assertNotIn('candidate.vroid',z.namelist())
            self.assertEqual(set(z.namelist()),set(s.VIEWS)|{'reopened-editor.png','receipt.json','SHA256SUMS.json'})
    def test_no_preserve_on_changed_copy(self):
        self.reopened();(self.home/'Documents/Morwen-resume.vroid').write_bytes(b'changed')
        with patch.object(s.r,'publish_private') as publish:
            with self.assertRaises(ValueError):s.preserve(self.api,self.env,self.root)
        publish.assert_not_called()

if __name__=='__main__':unittest.main()
