import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import session_plan as planner

class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'root'; self.root.mkdir()
        self.stages=[dict(id=name,deps=deps,fingerprint='fixture-'+name,qualified=True,seconds=5) for name,deps in [('a',[]),('b',['a']),('c',[]),('d',['b'])]]
        self.records={}
        for s in self.stages:
            n=s['id']; p=self.root/(n+'.bin'); p.write_bytes(n.encode())
            self.records[n]=dict(path=p.name,fingerprint=s['fingerprint'],reopened=True,sha256=planner.sha(p))
    def ready(self): return planner.ready(self.stages,self.records,self.root,20,2)
    def test_unchanged(self): self.assertEqual(self.ready(),[])
    def test_tampered_parent(self):
        (self.root/'a.bin').write_bytes(b'bad'); self.assertEqual(self.ready(),['a'])
    def test_missing(self):
        (self.root/'a.bin').unlink(); self.assertEqual(self.ready(),['a'])
    def test_reopen_missing(self):
        self.records['a']['reopened']=False; self.assertEqual(self.ready(),['a'])
    def test_stale_fingerprint(self):
        self.records['a']['fingerprint']='old'; self.assertEqual(self.ready(),['a'])
    def test_escape(self):
        p=self.root.parent/'outside'; p.write_bytes(b'outside'); self.records['a'].update(path='../outside',sha256=planner.sha(p)); self.assertEqual(self.ready(),['a'])
    def test_invalid_path_null(self):
        self.records['a']['path']=None; self.assertEqual(self.ready(),['a'])
    def test_invalid_record_null(self):
        self.records['a']=None; self.assertEqual(self.ready(),['a'])
    def test_invalid_path_nul(self):
        self.records['a']['path']='bad\x00path'; self.assertEqual(self.ready(),['a'])
    def test_absolute_inside(self):
        self.records['a']['path']=str(self.root/'a.bin'); self.assertEqual(self.ready(),['a'])
    def test_hash_io_error(self):
        original=planner.sha
        def checked(path):
            if path.name=='a.bin': raise OSError('synthetic read failure')
            return original(path)
        with patch.object(planner,'sha',side_effect=checked): self.assertEqual(self.ready(),['a'])
    def test_unrelated_ready_and_descendants_not_read(self):
        self.records['a']['path']=None; del self.records['c']
        with patch.object(planner,'sha',wraps=planner.sha) as hashed:
            self.assertEqual(self.ready(),['a','c']); self.assertEqual(hashed.call_count,0)
    def test_budget_and_qualification(self):
        self.records={}; self.stages[0]['qualified']=False
        self.assertEqual(self.ready(),['c']); self.assertEqual(planner.ready(self.stages,self.records,self.root,6,2),[])
    def test_bad_graph(self):
        self.stages[0]['deps']=['d']; self.assertRaises(ValueError,self.ready)
    def test_symlink_escape(self):
        p=self.root.parent/'outside'; p.write_bytes(b'a'); (self.root/'a.bin').unlink(); (self.root/'a.bin').symlink_to(p); self.assertEqual(self.ready(),['a'])
    def test_symlink_loop(self):
        (self.root/'a.bin').unlink(); (self.root/'a.bin').symlink_to('a.bin'); self.assertEqual(self.ready(),['a'])
    def test_empty_record(self):
        self.records['a']={}; self.assertEqual(self.ready(),['a'])
    def test_relative_nested(self):
        (self.root/'nested').mkdir(); (self.root/'a.bin').rename(self.root/'nested/a.bin'); self.records['a']['path']='nested/a.bin'; self.assertEqual(self.ready(),[])

if __name__=='__main__': unittest.main()
