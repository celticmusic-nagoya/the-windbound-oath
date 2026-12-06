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

class AllPredecodeRoutes(unittest.TestCase):
    def setUp(self):
        import runpy
        from q10_worker import prepare_helpers
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.ev=self.root/'evidence';self.ev.mkdir()
        self.doc=self.root/'model.vroid'
        self.derived=prepare_helpers(self.root,Path(__file__).resolve().parent)
        self.pack=runpy.run_path(str(self.derived/'q10_clean_package.py'))
    def oversize(self,raw,limit):
        import struct
        b=bytearray(raw);pos=b.index(b'PK\x01\x02');struct.pack_into('<I',b,pos+24,limit+1);return bytes(b)
    def guard(self,limit):
        # Catch both CRC and direct member reads, even if the CRC was removed.
        import zipfile
        from contextlib import ExitStack
        from unittest.mock import patch
        stack=ExitStack()
        for method in ('testzip','read','open'):
            original=getattr(zipfile.ZipFile,method)
            def guarded(z,*a,_original=original,**kw):
                if sum(v.file_size for v in z.infolist())>limit:
                    raise AssertionError('unsafe ZIP decode before bounds')
                return _original(z,*a,**kw)
            stack.enter_context(patch.object(zipfile.ZipFile,method,guarded))
        return stack
    def snippet(self,name,anchor):
        import re,sys
        from unittest.mock import patch
        s=(self.derived/name).read_text()
        chunks=[x for x in re.findall(r"<<'PY'\n(.*?)\nPY(?:\n|$)",s,re.S) if anchor in x]
        self.assertEqual(len(chunks),1)
        prev=Path.cwd()
        try:
            os.chdir(self.root)
            with patch.object(sys,'argv',['-',str(self.doc)]):
                exec(compile(chunks[0],name,'exec'),{})
        finally:os.chdir(prev)
    def test_derived_helpers_syntax_and_legacy_exclusion(self):
        import subprocess,re
        from q10_worker import START,BODY
        for name in (START,BODY):
            s=(self.derived/name).read_text()
            subprocess.run(['bash','-n',str(self.derived/name)],check=True)
            for body in re.findall(r"<<'PY'\n(.*?)\nPY(?:\n|$)",s,re.S):compile(body,name,'exec')
            self.assertNotIn('ZipFile(',s);self.assertNotIn('testzip(',s)
        self.assertNotIn('restored-standard.bin',(self.derived/START).read_text())
        self.assertNotIn('MORWEN_RESUME_STANDARD',(self.derived/START).read_text())
    def test_prepare_exclusive_and_pinned(self):
        from q10_worker import prepare_helpers,pinned_source,START
        with self.assertRaises(FileExistsError):prepare_helpers(self.root,Path(__file__).resolve().parent)
        with self.assertRaises(ValueError):pinned_source(Path(__file__).resolve().parent/START,'0'*40)
    def test_start_oversize(self):
        from q10_worker import START
        self.doc.write_bytes(self.oversize(RAW,128*1024*1024))
        with self.guard(128*1024*1024),self.assertRaisesRegex(ValueError,'native expansion bound'):
            self.snippet(START,'snapshot_native(')
        self.assertFalse((self.ev/'model.vroid').exists())
    def test_body_oversize_both(self):
        from q10_worker import BODY
        for baseline in (True,False):
            with self.subTest(baseline=baseline):
                (self.ev/'standard-before-body.vroid').write_bytes(self.oversize(RAW,128*1024*1024) if baseline else make_native(b'base'))
                self.doc.write_bytes(RAW if baseline else self.oversize(RAW,128*1024*1024))
                with self.guard(128*1024*1024),self.assertRaisesRegex(ValueError,'native expansion bound'):
                    self.snippet(BODY,'snapshot_edit(')
                self.assertFalse((self.ev/'body-candidate.vroid').exists())
    def test_start_and_body_valid(self):
        from q10_worker import START,BODY
        self.doc.write_bytes(make_native(b'base'));self.snippet(START,'snapshot_native(')
        (self.ev/'standard-before-body.vroid').write_bytes((self.ev/'model.vroid').read_bytes())
        self.doc.write_bytes(RAW);self.snippet(BODY,'snapshot_edit(')
        self.assertEqual((self.ev/'body-candidate.vroid').read_bytes(),RAW)
    def test_fresh_package_native_oversize(self):
        from test_morwen_public_recovery_clean_package import native
        raw=self.oversize(native(),64*1024*1024)
        with self.guard(64*1024*1024),self.assertRaisesRegex(ValueError,'native expansion bound'):
            self.pack['native_members'](raw)
    def test_local_package_outer_oversize(self):
        import zipfile
        from q10_worker import checked_local_archive
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w') as z:
            for i in range(25):z.writestr(str(i),b'fixture')
        raw=self.oversize(buf.getvalue(),64*1024*1024)
        with self.guard(64*1024*1024),self.assertRaises(ValueError):checked_local_archive(raw)
    def test_fresh_package_positive_and_inner_generated_outer_negative(self):
        import zipfile
        from unittest.mock import patch
        from test_morwen_public_recovery_clean_package import CleanPackageTests
        from q10_worker import fresh_package
        case=CleanPackageTests();case.setUp();self.addCleanup(case.doCleanups)
        # Copy only synthetic test evidence into our prepared workspace.
        for p in case.ev.iterdir():(self.ev/p.name).write_bytes(p.read_bytes())
        self.doc.write_bytes(case.doc.read_bytes())
        self.assertTrue(fresh_package(self.root,self.doc,'123','a'*40))
        OriginalBytesIO=io.BytesIO
        # Inject bad central-directory metadata at the generated outer package boundary.
        class BadOuter(OriginalBytesIO):
            def getvalue(inner):
                raw=super().getvalue()
                try:
                    with zipfile.ZipFile(OriginalBytesIO(raw)) as z: count=len(z.infolist())
                except zipfile.BadZipFile:return raw
                return self.oversize(raw,64*1024*1024) if count==25 else raw
        with self.guard(64*1024*1024),patch.object(io,'BytesIO',BadOuter):
            with self.assertRaises(ValueError):self.pack['pack'](self.root,self.doc,'123','a'*40)
    def test_consumer_reopened_oversize(self):
        from q10_worker import reopened_native
        from checkpoint_contract import sha
        raw=self.oversize(RAW,128*1024*1024);self.doc.write_bytes(raw)
        with self.guard(128*1024*1024),self.assertRaisesRegex(ValueError,'native expansion bound'):
            reopened_native(self.doc,sha(raw))
    def test_edited_receipt_uses_bounded_source(self):
        from q10_worker import source
        # Same source() entry as the pre-transfer workflow receipt, no token/API.
        home=self.root/'home';(home/'Documents').mkdir(parents=True)
        base=make_native(b'base');bad=self.oversize(RAW,128*1024*1024)
        for name,data in [('model.vroid',base),('standard-before-body.vroid',base),('body-candidate.vroid',bad),('clean-start-status.txt',b'FRESH_STANDARD_NATIVE_SAVED_REOPENED_REVIEW_REQUIRED'),('body-stage.txt',b'BODY_FIRST_MORPH_SAVED_REOPENED')]:
            (self.ev/name).write_bytes(data)
        (self.ev/'body-morph.json').write_text(json.dumps(dict(control='Head Size',status='FIRST_NATIVE_MORPH_SAVED_REOPENED_NOT_ADOPTED',before=0,after=.05,reopened=.05)))
        (home/'Documents/model.vroid').write_bytes(bad)
        with self.guard(128*1024*1024),self.assertRaisesRegex(ValueError,'native expansion bound'):source(self.root,home)

    def test_original_unsafe_heredocs_negative_control(self):
        # Reproduce the review finding without GUI input or actual oversized decompression.
        import re,sys
        from unittest.mock import patch
        from q10_worker import START,BODY,pinned_source,PINS
        src=Path(__file__).resolve().parent
        for name in (START,BODY):
            original=pinned_source(src/name,PINS[name])
            chunks=[s for s in re.findall(r"<<'PY'\n(.*?)\nPY(?:\n|$)",original,re.S) if 'zipfile.ZipFile(' in s]
            self.assertEqual(len(chunks),1)
            for baseline in ((False,) if name==START else (True,False)):
                with self.subTest(name=name,baseline=baseline):
                    bad=self.oversize(RAW,128*1024*1024)
                    (self.ev/'standard-before-body.vroid').write_bytes(bad if baseline else make_native(b'base'))
                    self.doc.write_bytes(RAW if baseline else bad)
                    prev=Path.cwd()
                    try:
                        os.chdir(self.root)
                        with patch.object(sys,'argv',['-',str(self.doc)]),self.guard(128*1024*1024),self.assertRaisesRegex(AssertionError,'unsafe ZIP decode before bounds'):
                            exec(compile(chunks[0],name,'exec'),{})
                    finally:os.chdir(prev)
        self.assertFalse((self.ev/'model.vroid').exists())
        self.assertFalse((self.ev/'body-candidate.vroid').exists())
