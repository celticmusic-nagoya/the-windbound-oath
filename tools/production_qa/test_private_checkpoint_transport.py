import copy,json,unittest
from private_checkpoint_transport import *
from test_checkpoint_contract import RAW,RUN,REV
E=dict(GITHUB_RUN_ID=RUN,GITHUB_SHA=REV,GITHUB_REPOSITORY=REPO,GITHUB_EVENT_NAME='push',GITHUB_REF='refs/heads/main',GITHUB_ACTOR_ID='315379131',GITHUB_RUN_ATTEMPT='1',RUNNER_ENVIRONMENT='github-hosted',RUNNER_OS='macOS',MORWEN_PRIVATE_TRANSFER_APPROVED='true')
EVENT=dict(repository=dict(id=1408120919,full_name=REPO,private=False),ref='refs/heads/main',created=False,deleted=False,forced=False,after=REV,before=ACTIVATION_BEFORE,head_commit=dict(id=REV,message=ACTIVATION))
class Missing(Exception):
    def __init__(self,status=404):self.status=status
class API:
    def __init__(self):self.calls=[];self.release=None;self.blob=None;self.asset=None;self.fail=None;self.private_count=0
    def __call__(self,token,method,url,body=None,content_type=None,**kw):
        assert token=='fake'; self.calls.append((method,url));tag=tag_for(RUN)
        if url==BASE:
            self.private_count+=1;return dict(id=1420925740,full_name=DEST,private=not(self.fail=='public' or self.fail=='privacy_change' and self.private_count>=3))
        if url.endswith('/git/ref/heads/main'):return dict(ref='refs/heads/main',object=dict(type='commit',sha='c'*40))
        if '/releases?per_page=' in url:return [dict(tag_name=tag)] if self.fail=='collision' else []
        if '/git/ref/tags/' in url:raise Missing(403 if self.fail=='forbidden' else 404)
        if '/releases/tags/' in url:
            if self.release is None:raise Missing()
            return dict(self.release,assets=[self.asset])
        if method=='POST' and url==BASE+'/releases':self.release=dict(json.loads(body),id=1);return self.release.copy()
        if method=='POST' and url.startswith('https://uploads.github.com/'):
            self.blob=body;self.asset=dict(id=2,name=NAME,state='uploaded',size=len(body),digest='sha256:'+('0'*64 if self.fail=='digest' else sha(body)));return self.asset.copy()
        if method=='GET' and url.endswith('/releases/assets/2'):
            assert kw==dict(binary=True,limit=len(self.blob));return b'bad' if self.fail=='readback' else self.blob
        if method=='PATCH' and url.endswith('/releases/1'):self.release.update(json.loads(body));return self.release.copy()
        raise AssertionError((method,url))
    def writes(self):return [m for m,u in self.calls if m!='GET']
class Tests(unittest.TestCase):
    def publish(self,a,e=E,event=EVENT,raw=RAW):return publish(a,'fake',e,event,raw,0.,.05,.05,Missing)
    def test_round_trip(self):
        a=API(); p=self.publish(a);self.assertEqual(a.writes(),['POST','POST','PATCH']);before=len(a.calls);self.assertEqual(verify(receive(a,'fake',E,EVENT,p),**checkpoint_pins(p))[0],RAW);self.assertTrue(all(m=='GET' for m,u in a.calls[before:]))
    def test_admission_env(self):
        for key,val in [('GITHUB_EVENT_NAME','pull_request'),('GITHUB_REF','refs/heads/branch'),('GITHUB_RUN_ATTEMPT','2'),('GITHUB_ACTOR_ID','1'),('MORWEN_PRIVATE_TRANSFER_APPROVED','false'),('RUNNER_OS','Linux'),('GITHUB_REPOSITORY','other'),('RUNNER_ENVIRONMENT','self-hosted')]:
            with self.subTest(key=key):
                a=API()
                with self.assertRaises(ValueError):self.publish(a,dict(E,**{key:val}))
                self.assertEqual(a.calls,[])
    def test_admission_event(self):
        for key,val in [('forced',True),('created',True),('deleted',True),('after','a'*40),('before',REV),('head_commit',dict(id=REV,message='other')),('repository',dict(id=1408120919,full_name=REPO,private=True))]:
            with self.subTest(key=key):
                a=API()
                with self.assertRaises(ValueError):self.publish(a,event=dict(EVENT,**{key:val}))
                self.assertEqual(a.calls,[])
    def test_bad_native(self):
        a=API()
        with self.assertRaises(Exception):self.publish(a,raw=b'bad')
        self.assertEqual(a.calls,[])
    def test_prewrite_reject(self):
        for mode in ('public','collision','forbidden'):
            with self.subTest(mode=mode):
                a=API();a.fail=mode
                with self.assertRaises(ValueError):self.publish(a)
                self.assertEqual(a.writes(),[])
    def test_partial_failure(self):
        for mode,writes in [('privacy_change',['POST']),('digest',['POST','POST']),('readback',['POST','POST'])]:
            with self.subTest(mode=mode):
                a=API();a.fail=mode
                with self.assertRaises(ValueError):self.publish(a)
                self.assertEqual(a.writes(),writes);self.assertTrue(a.release['draft'])
    def test_receive_wrong_pin(self):
        a=API();p=self.publish(a);before=len(a.calls)
        with self.assertRaises(ValueError):receive(a,'fake',E,EVENT,dict(p,run='123'))
        self.assertEqual(len(a.calls),before)
    def test_receive_draft(self):
        a=API();p=self.publish(a);a.release['draft']=True
        with self.assertRaises(ValueError):receive(a,'fake',E,EVENT,p)
    def test_receive_corrupt(self):
        a=API();p=self.publish(a);a.fail='readback'
        with self.assertRaises(ValueError):receive(a,'fake',E,EVENT,p)
    def test_receive_duplicate_asset(self):
        a=API();p=self.publish(a)
        def duplicate(*args,**kwargs):
            r=a(*args,**kwargs)
            if '/releases/tags/' in args[2]:r['assets']*=2
            return r
        with self.assertRaises(ValueError):receive(duplicate,'fake',E,EVENT,p)
    def test_receive_wrong_release_id(self):
        a=API();p=self.publish(a);a.release['id']=99;n=len(a.calls)
        with self.assertRaisesRegex(ValueError,'release ID mismatch'):receive(a,'fake',E,EVENT,p)
        self.assertFalse(any('/releases/assets/' in u for m,u in a.calls[n:]))
    def test_receive_wrong_asset_id(self):
        a=API();p=self.publish(a);a.asset['id']=99;n=len(a.calls)
        with self.assertRaisesRegex(ValueError,'asset ID mismatch'):receive(a,'fake',E,EVENT,p)
        self.assertFalse(any('/releases/assets/' in u for m,u in a.calls[n:]))
    def test_receive_invalid_ids(self):
        a=API();p=self.publish(a);n=len(a.calls)
        for key in ('release_id','asset_id'):
            for value in (0,-1,True,'2',2**63):
                with self.subTest(key=key,value=value),self.assertRaises(ValueError):receive(a,'fake',E,EVENT,dict(p,**{key:value}))
        self.assertEqual(len(a.calls),n)
    def test_publish_final_metadata_changed(self):
        a=API()
        def changed(*args,**kwargs):
            r=a(*args,**kwargs)
            if '/releases/tags/' in args[2] and r.get('draft') is False:r['assets']=[dict(a.asset,id=99)]
            return r
        with self.assertRaisesRegex(ValueError,'asset ID mismatch'):self.publish(changed)
        self.assertEqual(a.writes(),['POST','POST','PATCH'])
        self.assertFalse(a.release['draft'])
    def test_later_main_activation_marker_rejected(self):
        a=API()
        later='d'*40
        event=dict(EVENT,before=REV,after=later,head_commit=dict(id=later,message=ACTIVATION))
        with self.assertRaisesRegex(ValueError,'single authorized main transition'):
            self.publish(a,e=dict(E,GITHUB_SHA=later,GITHUB_RUN_ID='47586188686'),event=event)
        self.assertEqual(a.calls,[])
    def test_consumer_later_main_rejected(self):
        a=API();p=self.publish(a);n=len(a.calls)
        with self.assertRaisesRegex(ValueError,'single authorized main transition'):
            receive(a,'fake',E,dict(EVENT,before='d'*40),p)
        self.assertEqual(len(a.calls),n)
    def test_stale_base_and_rerun_rejected(self):
        for change in ({'before':'d'*40},{'before':None},{'forced':True}):
            with self.subTest(change=change):
                a=API()
                with self.assertRaises(ValueError):self.publish(a,event=dict(EVENT,**change))
                self.assertEqual(a.calls,[])
        a=API()
        with self.assertRaises(ValueError):self.publish(a,e=dict(E,GITHUB_RUN_ATTEMPT='2'))
        self.assertEqual(a.calls,[])
if __name__=='__main__':unittest.main(verbosity=2)
