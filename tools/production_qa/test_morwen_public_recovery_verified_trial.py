import io, json, sys, types, unittest, zipfile
from unittest.mock import patch
import morwen_public_recovery_verified_trial as v

def pack(d):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:
        for k,x in d.items(): z.writestr(k,x)
    return b.getvalue()

def fixture():
    n=pack({k:b'fixture' for k in v.NAMES})
    shots={k:b'\x89PNG\r\n\x1a\nfixture' for k in ['W128-g2-brush.png','W128-reopened-front.png','W128-reopened-oblique.png','W128-reopened-g2.png']+[f'W128-test-{i}.png' for i in range(4)]}
    s='a'*64
    inner=dict(status='NEW_INDEPENDENT_GUIDE_SAVED_REOPENED_NOT_ADOPTED',save_reopen=True,source_sha256=s,candidate_sha256=v.sha(n),groups=['Freehand Group 1','Freehand Group 2'],screenshots={k:v.sha(x) for k,x in shots.items()})
    outer=dict(status='ISOLATED_NATIVE_CANDIDATE_NOT_ADOPTED',trial='W128_NEW_INDEPENDENT_GUIDE',public_run_id='123',source_sha256=s,candidate_sha256=v.sha(n))
    d={'candidate.vroid':n,'native-receipt.json':json.dumps(inner).encode(),'receipt.json':json.dumps(outer).encode(),**shots}
    p=dict(native_sha256=v.sha(n),source_sha256=s,run_id=123,owner_head='b'*40,asset_id=456)
    return d,p,n

def seal(d,p):
    a=pack({**d,'SHA256SUMS.json':json.dumps({k:v.sha(x) for k,x in d.items()}).encode()})
    return a,dict(p,size=len(a),archive_sha256=v.sha(a),manifest_count=len(d))

class SuccessorTrialTests(unittest.TestCase):
    def test_exact(self):
        d,p,n=fixture(); self.assertEqual(v.verify(*seal(d,p)),n)
    def test_tamper(self):
        d,p,_=fixture(); a,p=seal(d,p)
        with self.assertRaises(ValueError):v.verify(a[:-1]+b'x',p)
    def test_wrong_run(self):
        d,p,_=fixture();a,p=seal(d,p);p['run_id']=124
        with self.assertRaises(ValueError):v.verify(a,p)
    def test_missing_reopen(self):
        d,p,_=fixture();r=json.loads(d['native-receipt.json']);r['save_reopen']=False;d['native-receipt.json']=json.dumps(r).encode()
        with self.assertRaises(ValueError):v.verify(*seal(d,p))
    def test_wrong_native(self):
        d,p,_=fixture();d['candidate.vroid']=b'wrong'
        with self.assertRaises(ValueError):v.verify(*seal(d,p))
    def test_path_escape(self):
        d,p,_=fixture();d['../x']=b'x'
        with self.assertRaises(ValueError):v.verify(*seal(d,p))
    def test_manifest_count(self):
        d,p,_=fixture();a,p=seal(d,p);p['manifest_count']+=1
        with self.assertRaises(ValueError):v.verify(a,p)
    def test_bad_shot(self):
        d,p,_=fixture();d['W128-reopened-front.png']=b'bad'
        with self.assertRaises(ValueError):v.verify(*seal(d,p))
    def test_duplicate_json(self):
        with self.assertRaises(ValueError):v.unique_json(b'{"a":1,"a":2}')
    def test_no_quarantine(self):
        d,p,_=fixture();r=json.loads(d['receipt.json']);r['status']='QUARANTINED_FAILED_TRIAL_NOT_ADOPTED';d['receipt.json']=json.dumps(r).encode()
        with self.assertRaises(ValueError):v.verify(*seal(d,p))

    def transport(self, *, owner_ok=True, metadata_ok=True):
        d,p,n=fixture();a,p=seal(d,p); calls=[]
        r=types.SimpleNamespace(ORIGIN='origin',BASE='https://api.github.com/repos/private',identity=lambda e:calls.append('identity'),private=lambda *x:calls.append('private'),check_active=lambda *x:calls.append('fence'))
        def api(token,method,url,**kw):
            self.assertEqual(method,'GET');calls.append((token,url,kw))
            if '/git/ref/' in url:return {'ref':'refs/heads/feature/morwen-artdirected-sculpt-20261119','object':{'sha':p['owner_head'] if owner_ok else 'c'*40}}
            if kw.get('binary'):return a
            return dict(id=p['asset_id'],name='Morwen-native-front-trial.zip',size=p['size'],state='uploaded',digest='sha256:'+p['archive_sha256'] if metadata_ok else 'bad')
        with patch.dict(sys.modules,{'morwen_public_recovery':r}):
            env=dict(DEST_TOKEN='private',GH_TOKEN='public',GITHUB_RUN_ID='1')
            if owner_ok and metadata_ok:
                self.assertEqual(v.fetch_verified(api,env,p),n)
                self.assertEqual(calls[-1][2],{'binary':True,'limit':p['size']})
            else:
                with self.assertRaises(ValueError):v.fetch_verified(api,env,p)
                self.assertFalse(any(isinstance(x,tuple) and x[2].get('binary') for x in calls))
        self.assertEqual(calls[:3],['identity','private','fence'])
    def test_read_transport(self):self.transport()
    def test_owner_mismatch(self):self.transport(owner_ok=False)
    def test_metadata_mismatch(self):self.transport(metadata_ok=False)

if __name__=='__main__':unittest.main()
