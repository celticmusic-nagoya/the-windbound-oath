import io,json,stat,tempfile,unittest,zipfile,os
from pathlib import Path
from unittest.mock import patch
from checkpoint_contract import *
RUN='47512864135'; REV='5efad4ba9926f0259ed69d5ef311ccc5f2036031'
def make_native(data=b'synthetic-edited-fixture'):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:z.writestr('v1model/data.bin',data)
    return b.getvalue()
RAW=make_native(); BLOB=package(RAW,RUN,REV,0.,.05,.05)
def pins(blob=BLOB,**kw):
    return dict(dict(run=RUN,revision=REV,archive_sha=sha(blob),native_sha=sha(RAW),size=len(blob)),**kw)
def rewrite(entries):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:
        for n,v,mode in entries:
            i=zipfile.ZipInfo(n);i.create_system=3;i.external_attr=mode<<16;z.writestr(i,v)
    return b.getvalue()
with zipfile.ZipFile(io.BytesIO(BLOB)) as z: RECEIPT=z.read(META)
REG=stat.S_IFREG|0o600
class Cases(unittest.TestCase):
    def reject(self,blob,**kw):
        with self.assertRaises((ValueError,zipfile.BadZipFile)):verify(blob,**pins(blob,**kw))
    def test_normal(self):self.assertEqual(verify(BLOB,**pins())[0],RAW)
    def test_deterministic(self):self.assertEqual(BLOB,package(RAW,RUN,REV,0.,.05,.05))
    def test_wrong_run(self):self.reject(BLOB,run='123')
    def test_wrong_revision(self):self.reject(BLOB,revision='a'*40)
    def test_wrong_digest(self):self.reject(BLOB,archive_sha='0'*64)
    def test_wrong_size(self):self.reject(BLOB,size=len(BLOB)+1)
    def test_wrong_native_digest(self):self.reject(BLOB,native_sha='0'*64)
    def test_truncated(self):self.reject(BLOB[:-10])
    def test_extra_path(self):self.reject(rewrite([(NATIVE,RAW,REG),(META,RECEIPT,REG),('../x',b'x',REG)]))
    def test_symlink(self):self.reject(rewrite([(NATIVE,RAW,stat.S_IFLNK|0o777),(META,RECEIPT,REG)]))
    def test_duplicate(self):self.reject(rewrite([(NATIVE,RAW,REG),(NATIVE,RAW,REG)]))
    def test_duplicate_json(self):self.reject(rewrite([(NATIVE,RAW,REG),(META,RECEIPT[:-1]+b',"scope":"x"}',REG)]))
    def test_forged_edit(self):
        r=json.loads(RECEIPT);r['reopened']=.1;self.reject(rewrite([(NATIVE,RAW,REG),(META,json.dumps(r).encode(),REG)]))
    def test_forged_scope(self):
        r=json.loads(RECEIPT);r['scope']='ADOPTED';self.reject(rewrite([(NATIVE,RAW,REG),(META,json.dumps(r).encode(),REG)]))
    def test_corrupt_native(self):
        r=json.loads(RECEIPT);raw=b'invalid';r.update(native_bytes=len(raw),native_sha256=sha(raw));self.reject(rewrite([(NATIVE,raw,REG),(META,json.dumps(r).encode(),REG)]),native_sha=sha(raw))
    def test_restore(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'model.vroid';restore(BLOB,p,**pins());self.assertEqual(p.read_bytes(),RAW)
    def test_existing(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'model.vroid';p.write_bytes(b'existing')
            with self.assertRaises(ValueError):restore(BLOB,p,**pins())
            self.assertEqual(p.read_bytes(),b'existing')
    def test_dangling_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'model.vroid';p.symlink_to(Path(d)/'absent')
            with self.assertRaises(ValueError):restore(BLOB,p,**pins())
            self.assertTrue(p.is_symlink())
    def test_race(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'model.vroid'; real=os.link
            def race(src,dst,**kw):
                Path(dst).write_bytes(b'competing');return real(src,dst,**kw)
            with patch('os.link',race):
                with self.assertRaises(FileExistsError):restore(BLOB,p,**pins())
            self.assertEqual(p.read_bytes(),b'competing')
            self.assertEqual(len(list(Path(d).glob('.q10-stage-*'))),1)
    def test_wrong_edit_baseline(self):
        with self.assertRaises(ValueError):package(RAW,RUN,REV,.5,.55,.55)
    def test_out_of_scope_edit(self):
        with self.assertRaises(ValueError):package(RAW,RUN,REV,10,10.05,10.05)
    def test_forged_edit_scope_in_receipt(self):
        r=json.loads(RECEIPT);r.update(before=.5,after=.55,reopened=.55)
        self.reject(rewrite([(NATIVE,RAW,REG),(META,json.dumps(r).encode(),REG)]))
    def test_native_unsafe_path(self):
        for path in ('../unexpected','/absolute','v1model/../../unexpected','C:/x','v1model\\linked','v1model//x'):
            with self.subTest(path=path),self.assertRaises(ValueError):
                package(rewrite([('v1model/data.bin',b'fixture',REG),(path,b'fixture',REG)]),RUN,REV,0,.05,.05)
    def test_native_symlink(self):
        with self.assertRaises(ValueError):package(rewrite([('v1model/data.bin',b'fixture',REG),('v1model/linked',b'fixture',stat.S_IFLNK|0o777)]),RUN,REV,0,.05,.05)
    def test_native_directory_valid(self):
        raw=rewrite([('v1model/',b'',stat.S_IFDIR|0o700),('v1model/data.bin',b'fixture',REG)])
        blob=package(raw,RUN,REV,0,.05,.05)
        self.assertEqual(verify(blob,**pins(blob,native_sha=sha(raw)))[0],raw)
if __name__=='__main__': unittest.main(verbosity=2)
