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

    def test_direct_store_bundle_continuation(self):
        # Native-edit adapter pattern: publish directly, transport a bundle,
        # restore in a fresh Git object store, then append a pending stage.
        token=acquire(self.remote,self.asset,self.anchor)
        first=self.execute(self.stages[0],token,time.monotonic()+15)
        records={'a':first}
        token=self.store(records,token,time.monotonic()+15)
        release(self.remote,self.asset,token)
        revision=self.store.previous; source_refs=self.refs()
        bundle=self.base/'transport.bundle'
        git('--git-dir',self.remote,'bundle','create',str(bundle),'--all')
        bundle_sha=sha(bundle)
        resumed_remote=str(self.base/'transport.git')
        git('clone','--bare','-q',str(bundle),resumed_remote)
        fresh=self.base/'fresh-worker'; fresh.mkdir(); os.chdir(fresh)
        git('init','-q'); git('config','user.name','QA'); git('config','user.email','qa@invalid')
        git('fetch','--no-tags',resumed_remote,'refs/heads/revision')
        self.root=self.base/'fresh-output'
        restored=restore_checkpoint(resumed_remote,self.asset,revision,self.root,time.monotonic()+15)
        self.assertEqual(restored,records)
        restored_store=GitCheckpointStore(resumed_remote,self.asset,self.root,previous=revision)
        restored_store.validate_resume(restored,time.monotonic()+15)
        token=acquire(resumed_remote,self.asset,self.anchor)
        pending=self.root/'b.bin'; pending.write_bytes(b'b')
        successor={**restored,'b':dict(path=pending.name,sha256=sha(pending),reopened=True,fingerprint='b')}
        token=restored_store(successor,token,time.monotonic()+15)
        release(resumed_remote,self.asset,token)
        checked=restore_checkpoint(resumed_remote,self.asset,restored_store.previous,self.base/'verified',time.monotonic()+15)
        self.assertEqual(checked,successor); self.assertEqual(checked['a'],first)
        git('merge-base','--is-ancestor',revision,restored_store.previous)
        self.assertEqual(self.refs(),source_refs); self.assertEqual(sha(bundle),bundle_sha)
        self.assertEqual(git('ls-remote','--refs',resumed_remote,ref_for(self.asset)),'')


class HomeAdapterCompatibility(unittest.TestCase):
    """Actual HOME transport adapter with synthetic bytes, never native production input."""
    WRAPPER = '''import hashlib, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from home_p0 import git_actions_checkpoint as adapter
adapter.OWNER = hashlib.sha256(b"synthetic owner").hexdigest()
adapter.ISOLATED = hashlib.sha256(b"synthetic checkpoint").hexdigest()
adapter.DESIGN = {"fixture/design.json": hashlib.sha256(b"{}\\n").hexdigest()}
sys.argv = ["git_actions_checkpoint.py", *sys.argv[2:]]
adapter.main()
'''
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name); self.package=self.base/'package'; self.package.mkdir()
        self.restore=self.base/'restore'; self.restore.mkdir()
        self.design=self.base/'design'; (self.design/'fixture').mkdir(parents=True)
        (self.design/'fixture/design.json').write_bytes(b'{}\n')
        inputs=self.package/'input'; inputs.mkdir()
        (inputs/'owner.blend').write_bytes(b'synthetic owner')
        (inputs/'isolated.blend').write_bytes(b'synthetic checkpoint')
    def adapter(self, mode, work):
        return subprocess.run([sys.executable,'-B','-c',self.WRAPPER,str(Path(__file__).resolve().parent),mode,str(work),str(self.design)],
                              cwd=self.base,env={**os.environ,'GIT_ALLOW_PROTOCOL':'file'},capture_output=True,text=True,timeout=45)
    def transport(self):
        packaged=self.adapter('package',self.package)
        self.assertEqual(packaged.returncode,0,packaged.stderr)
        for name in ('checkpoint.bundle','bundle.json'):
            (self.restore/name).write_bytes((self.package/name).read_bytes())
    def test_home_package_and_fresh_restore(self):
        self.transport(); restored=self.adapter('restore',self.restore)
        self.assertEqual(restored.returncode,0,restored.stderr)
        self.assertIn('GIT_BUNDLE_RESTORE_PASS completed_reruns=0 dependency_invalidation=PASS',restored.stdout)
        self.assertEqual((self.restore/'restored/owner.blend').read_bytes(),b'synthetic owner')
        self.assertEqual((self.restore/'restored/isolated.blend').read_bytes(),b'synthetic checkpoint')
        self.assertEqual((self.package/'input/owner.blend').read_bytes(),b'synthetic owner')
    def test_home_tampered_bundle_rejected(self):
        self.transport()
        path=self.restore/'checkpoint.bundle'; path.write_bytes(path.read_bytes()+b'tampered')
        restored=self.adapter('restore',self.restore)
        self.assertNotEqual(restored.returncode,0)
        self.assertIn('bundle provenance mismatch',restored.stderr)
        self.assertFalse((self.restore/'restored').exists())

if __name__=='__main__': unittest.main(verbosity=2)
