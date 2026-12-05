"""Isolated real Git CAS/checkpoint tests; no production remote or native authoring."""
import os, re, sys, time, types, subprocess, tempfile, unittest
from pathlib import Path
# Native/blueprint-only paths are deliberately unavailable, not simulated as successful.
def unsupported(*args, **kwargs):
    raise AssertionError('native/blueprint operation not in this test')
blueprint=types.ModuleType('shared_blueprint_contract')
blueprint.matches_digest=lambda x: isinstance(x,str) and re.fullmatch(r'[0-9a-f]{64}',x) is not None
blueprint.digest_record=blueprint.measurement_issues=blueprint.target_issues=unsupported
sys.modules[blueprint.__name__]=blueprint
factory=types.ModuleType('shared_factory_stage'); factory.execute_factory_stage=unsupported
sys.modules[factory.__name__]=factory
from shared_asset_lease import acquire, assert_owned, release, checkpoint_ref, git, publish_checkpoint
from shared_asset_reservation import ref_for
from shared_session_controller import run
from shared_git_checkpoint_store import GitCheckpointStore, restore_checkpoint
from session_plan import sha

class RealCAS(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name); old=Path.cwd(); self.addCleanup(os.chdir,old)
        os.chdir(self.base); self.remote=str(self.base/'isolated.git'); git('init','--bare','-q',self.remote)
        git('init','-q','worker'); os.chdir(self.base/'worker')
        git('config','user.name','QA'); git('config','user.email','qa@invalid'); git('commit','--allow-empty','-qm','fixture')
        self.anchor=git('rev-parse','HEAD'); git('push',self.remote,f'{self.anchor}:refs/heads/revision')
        self.asset='QA-ENG-468-REMOTE-01'; self.root=Path.cwd()/'output'; self.root.mkdir(); self.records={}; self.calls=[]
        self.stages=[dict(id='a',deps=[],seconds=5,qualified=True,fingerprint='a'),dict(id='b',deps=['a'],seconds=5,qualified=True,fingerprint='b')]
        self.store=GitCheckpointStore(self.remote,self.asset,self.root)
    def execute(self,s,token,deadline):
        assert_owned(self.remote,self.asset,token)
        self.calls.append(s['id']); p=self.root/(s['id']+'.bin'); p.write_bytes(s['id'].encode())
        return dict(path=p.name,sha256=sha(p),reopened=True,fingerprint=s['fingerprint'])
    def session(self):
        return run(self.remote,self.asset,self.anchor,self.root,self.stages,self.records,self.execute,self.store,30,2,fenced=True)
    def refs(self): return git('ls-remote','--refs',self.remote)
    def lock(self): return git('ls-remote','--refs',self.remote,ref_for(self.asset))
    def cp(self): return git('ls-remote','--refs',self.remote,checkpoint_ref(self.asset))
    def test_real_publish_restore_resume(self):
        self.stages[1]['qualified']=False
        self.assertEqual(self.session(),['a']); first=self.store.previous; self.assertEqual(self.lock(),''); self.assertIn(first,self.cp())
        self.root=self.base/'restored'; self.records=restore_checkpoint(self.remote,self.asset,first,self.root,time.monotonic()+15)
        self.store=GitCheckpointStore(self.remote,self.asset,self.root,previous=first); self.stages[1]['qualified']=True
        self.assertEqual(self.session(),['b']); second=self.store.previous; self.assertNotEqual(first,second)
        git('merge-base','--is-ancestor',first,second); self.assertEqual(self.calls,['a','b']); self.assertEqual(self.lock(),'')
        before=self.refs(); self.assertEqual(self.session(),[]); self.assertEqual(self.refs(),before)
    def test_corrupt_file_fails_before_competing_writer(self):
        self.session(); old=self.store.previous; token=acquire(self.remote,self.asset,self.anchor)
        before=self.refs(); self.calls.clear(); (self.root/'a.bin').write_bytes(b'bad')
        with self.assertRaisesRegex(ValueError,'resume preflight failed.*SHA mismatch'): self.session()
        self.assertEqual(self.calls,[]); self.assertEqual(self.refs(),before); self.assertEqual(self.store.previous,old); assert_owned(self.remote,self.asset,token)
        release(self.remote,self.asset,token)
    def test_valid_competing_writer_rejected(self):
        self.session(); token=acquire(self.remote,self.asset,self.anchor); before=self.refs(); self.calls.clear()
        with self.assertRaises(subprocess.CalledProcessError): self.session()
        self.assertEqual(self.calls,[]); self.assertEqual(self.refs(),before); assert_owned(self.remote,self.asset,token); release(self.remote,self.asset,token)
    def test_stale_fence_cannot_publish_or_release(self):
        token=acquire(self.remote,self.asset,self.anchor); p=self.root/'a.bin'; p.write_bytes(b'a')
        records={'a':dict(path=p.name,sha256=sha(p),reopened=True,fingerprint='a')}
        successor=self.store(records,token,time.monotonic()+15); self.assertNotEqual(token,successor); before=self.refs()
        with self.assertRaisesRegex(RuntimeError,'lease lost'): publish_checkpoint(self.remote,self.asset,token,self.anchor)
        with self.assertRaisesRegex(RuntimeError,'lease lost'): release(self.remote,self.asset,token)
        self.assertEqual(self.refs(),before); assert_owned(self.remote,self.asset,successor); release(self.remote,self.asset,successor)
    def test_invalid_ledger_preserves_refs(self):
        self.session(); before=self.refs(); self.records['a']=None; self.calls.clear()
        with self.assertRaisesRegex(ValueError,'resume preflight failed'): self.session()
        self.assertEqual(self.calls,[]); self.assertEqual(self.refs(),before); self.assertEqual(self.lock(),'')
    def test_restored_bytes_reuse_after_damage(self):
        self.session(); rev=self.store.previous; before=self.refs(); damaged=self.root/'a.bin'; damaged.write_bytes(b'damaged'); self.calls.clear()
        with self.assertRaisesRegex(ValueError,'SHA mismatch'): self.session()
        self.root=self.base/'clean'; self.records=restore_checkpoint(self.remote,self.asset,rev,self.root,time.monotonic()+15)
        self.store=GitCheckpointStore(self.remote,self.asset,self.root,previous=rev)
        self.assertEqual(self.session(),[]); self.assertEqual(self.calls,[]); self.assertEqual(self.refs(),before); self.assertEqual(damaged.read_bytes(),b'damaged')

    def test_stale_pinned_revision_rejected_before_authoring(self):
        self.stages[1]['qualified']=False
        self.session(); first=self.store.previous
        first_records=dict(self.records)
        self.stages[1]['qualified']=True; self.session()
        self.records=first_records
        self.store=GitCheckpointStore(self.remote,self.asset,self.root,previous=first)
        before=self.refs(); self.calls.clear()
        with self.assertRaisesRegex(ValueError,'resume preflight failed.*checkpoint revision'):
            self.session()
        self.assertEqual(self.calls,[]); self.assertEqual(self.refs(),before)
    def test_missing_pin_rejected_before_authoring(self):
        self.session(); self.store=GitCheckpointStore(self.remote,self.asset,self.root)
        self.records={}; before=self.refs(); self.calls.clear()
        with self.assertRaisesRegex(ValueError,'resume preflight failed.*checkpoint revision'):
            self.session()
        self.assertEqual(self.calls,[]); self.assertEqual(self.refs(),before)
    def test_incomplete_local_ledger_rejected_before_authoring(self):
        self.session(); self.records.pop('b'); before=self.refs(); self.calls.clear()
        with self.assertRaisesRegex(ValueError,'resume preflight failed.*ledger differs'):
            self.session()
        self.assertEqual(self.calls,[]); self.assertEqual(self.refs(),before)
    def test_changed_local_fingerprint_rejected_before_authoring(self):
        self.session(); self.records['a']['fingerprint']='altered'; before=self.refs(); self.calls.clear()
        with self.assertRaisesRegex(ValueError,'resume preflight failed.*ledger differs'):
            self.session()
        self.assertEqual(self.calls,[]); self.assertEqual(self.refs(),before)

if __name__=='__main__': unittest.main(verbosity=2)
