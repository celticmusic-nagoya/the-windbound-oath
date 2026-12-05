import unittest,tempfile,os,json,contextlib,io
from pathlib import Path
from test_checkpoint_contract import RAW,make_native
from test_private_checkpoint_transport import E,EVENT,API,Missing
from q10_worker import worker
class Worker(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.src=self.root/'src';self.dst=self.root/'dst';self.home=self.root/'home';self.other=self.root/'other'
        for p in (self.src,self.dst,self.home,self.other):p.mkdir(mode=0o700)
        for p in (self.home,self.other):(p/'Documents').mkdir()
        ev=self.src/'evidence';ev.mkdir();base=make_native(b'baseline');self.ev=ev
        for n,b in [('model.vroid',base),('standard-before-body.vroid',base),('body-candidate.vroid',RAW),('clean-start-status.txt',b'FRESH_STANDARD_NATIVE_SAVED_REOPENED_REVIEW_REQUIRED'),('body-stage.txt',b'BODY_FIRST_MORPH_SAVED_REOPENED')]: (ev/n).write_bytes(b)
        (ev/'body-morph.json').write_text(json.dumps(dict(control='Head Size',status='FIRST_NATIVE_MORPH_SAVED_REOPENED_NOT_ADOPTED',before=0.,after=.05,reopened=.05)))
        (self.home/'Documents/model.vroid').write_bytes(RAW);self.out=self.root/'out';self.out.touch();self.env=dict(E,DEST_TOKEN='fake',GITHUB_OUTPUT=str(self.out));self.api=API()
    def prod(self):
        worker('produce',self.src,self.home,self.env,EVENT,self.api,Missing)
        pins=dict(l.split('=',1) for l in self.out.read_text().splitlines());return dict(self.env,**{'Q10_'+k.upper():v for k,v in pins.items()})
    def test_roundtrip(self):
        e=self.prod();n=len(self.api.calls);worker('consume',self.dst,self.other,e,EVENT,self.api,Missing);self.assertEqual((self.other/'Documents/model.vroid').read_bytes(),RAW);self.assertTrue(all(m=='GET' for m,u in self.api.calls[n:]))
    def test_bad_source(self):
        (self.home/'Documents/model.vroid').write_bytes(b'other')
        with self.assertRaises(ValueError):self.prod()
        self.assertEqual(self.api.calls,[])
    def test_existing_target(self):
        e=self.prod();p=self.other/'Documents/model.vroid';p.write_bytes(b'old');n=len(self.api.calls)
        with self.assertRaises(ValueError):worker('consume',self.dst,self.other,e,EVENT,self.api,Missing)
        self.assertEqual(p.read_bytes(),b'old');self.assertEqual(len(self.api.calls),n)
    def test_preflight(self):
        worker('preflight',self.src,self.home,self.env,EVENT,self.api,Missing);self.assertEqual(self.api.writes(),[])
    def test_wrong_pin(self):
        e=self.prod();e['Q10_NATIVE_SHA']='0'*64
        with self.assertRaises(ValueError):worker('consume',self.dst,self.other,e,EVENT,self.api,Missing)
        self.assertFalse((self.other/'Documents/model.vroid').exists())
    def test_pr_rejected(self):
        with self.assertRaises(ValueError):worker('preflight',self.src,self.home,dict(self.env,GITHUB_EVENT_NAME='pull_request'),EVENT,self.api,Missing)
        self.assertEqual(self.api.calls,[])
    def assert_oversize_blocked(self,baseline):
        import struct,zipfile
        from unittest.mock import patch
        data=bytearray(make_native(b'oversize-fixture'))
        pos=data.index(b'PK\x01\x02')
        struct.pack_into('<I',data,pos+24,128*1024*1024+1)
        if baseline:
            for name in ('model.vroid','standard-before-body.vroid'):(self.ev/name).write_bytes(data)
        else:
            (self.ev/'body-candidate.vroid').write_bytes(data)
            (self.home/'Documents/model.vroid').write_bytes(data)
        original=zipfile.ZipFile.testzip
        def guarded(z):
            if sum(i.file_size for i in z.infolist())>128*1024*1024:
                raise AssertionError('unsafe CRC before expansion bound')
            return original(z)
        with patch.object(zipfile.ZipFile,'testzip',guarded):
            with self.assertRaisesRegex(ValueError,'native expansion bound'):self.prod()
        self.assertEqual(self.api.calls,[])
    def test_oversize_baseline_predecode(self):self.assert_oversize_blocked(True)
    def test_oversize_edited_predecode(self):self.assert_oversize_blocked(False)
