"""Credential-free regression of the protected main-push admission boundary."""
import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import morwen_public_recovery_clean_body_preserve as m

class MainAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.payload = Path(self.tmp.name) / 'event.json'
        self.rev = 'a'*40
        self.event = dict(repository=dict(private=False, full_name=m.REPO),
            ref='refs/heads/main', deleted=False, created=False, forced=False,
            before='b'*40, after=self.rev,
            head_commit=dict(id=self.rev, message=m.ACTIVATION+' recovery'))
        self.env = dict(GITHUB_REPOSITORY=m.REPO, GITHUB_EVENT_NAME='push',
            GITHUB_REF='refs/heads/main', GITHUB_ACTOR_ID='315379131',
            GITHUB_RUN_ATTEMPT='1', MORWEN_PRIVATE_TRANSFER_APPROVED='true',
            DEST_TOKEN='SYNTHETIC_NOT_A_SECRET', RUNNER_ENVIRONMENT='github-hosted',
            GITHUB_EVENT_PATH=str(self.payload), GITHUB_SHA=self.rev,
            CANDIDATE_REVISION=self.rev, GITHUB_RUN_ID='123')
        self.destination = dict(full_name=m.DEST, private=True, id=1420925740)

    def check(self, env=None, event=None, dest=None, allowed=False, requests=0):
        self.payload.write_text(json.dumps(self.event if event is None else event))
        with patch.dict(os.environ, self.env if env is None else env, clear=True):
            with patch.object(m, 'request', return_value=self.destination if dest is None else dest) as api:
                if allowed:
                    m.gate()
                else:
                    with self.assertRaises((ValueError, KeyError, TypeError, AttributeError)):
                        m.gate()
                self.assertEqual(api.call_count, requests)
                if requests:
                    api.assert_called_once_with('SYNTHETIC_NOT_A_SECRET','GET',m.BASE)

    def test_exact_main_owner_push(self):
        self.check(allowed=True, requests=1)

    def test_environment_rejections(self):
        for key,value in dict(GITHUB_EVENT_NAME='pull_request', GITHUB_REF='refs/pull/711/merge',
            GITHUB_ACTOR_ID='1', GITHUB_RUN_ATTEMPT='2', MORWEN_PRIVATE_TRANSFER_APPROVED='false',
            DEST_TOKEN='', RUNNER_ENVIRONMENT='self-hosted', GITHUB_SHA='c'*40,
            CANDIDATE_REVISION='d'*40, GITHUB_RUN_ID='0', GITHUB_REPOSITORY='other/repo').items():
            with self.subTest(key=key):
                self.check(env={**self.env,key:value})

    def test_event_rejections(self):
        for key,value in dict(ref='refs/heads/other', deleted=True, created=True, forced=True,
            before='0'*40, after='c'*40, repository=dict(private=True,full_name=m.REPO),
            head_commit=dict(id=self.rev,message='Unrelated main push')).items():
            with self.subTest(key=key):
                self.check(event={**self.event,key:value})

    def test_destination_rejections(self):
        for key,value in dict(private=False,id=1,full_name='other/repo').items():
            with self.subTest(key=key):
                self.check(dest={**self.destination,key:value},requests=1)

class CleanTransportTests(unittest.TestCase):
    def fake(self, *, existing=False, bad_readback=0, public_at=0, stage='morph'):
        raw=b'SYNTHETIC ZIP'; state=dict(mutations=[],reads=0,private_reads=0)
        tag=('morwen-clean-standard-native-run-' if stage=='standard' else 'morwen-clean-body-native-run-')+'123'
        name='Morwen-clean-standard-native.zip' if stage=='standard' else 'Morwen-clean-body-native.zip'
        def api(token,method,url,body=None,content_type='application/json',binary=False,limit=None):
            self.assertEqual(token,'SYNTHETIC')
            if url==m.BASE:
                state['private_reads']+=1
                return dict(full_name=m.DEST,private=state['private_reads']!=public_at,id=1420925740)
            if url==m.BASE+'/git/ref/heads/main':
                return dict(ref='refs/heads/main',object=dict(type='commit',sha='b'*40))
            if '/releases?per_page=100&page=' in url:
                return [dict(tag_name=tag)] if existing else []
            if '/releases/tags/' in url or '/git/ref/tags/' in url:
                raise m.TransportError(404)
            if method=='POST' and url==m.BASE+'/releases':
                state['mutations'].append('create')
                self.assertTrue(json.loads(body)['draft'])
                self.assertEqual(json.loads(body)['tag_name'],tag)
                return dict(id=7,tag_name=tag,draft=True)
            if method=='POST' and 'uploads.github.com' in url:
                state['mutations'].append('upload')
                self.assertEqual(body,raw)
                self.assertTrue(url.endswith('?name='+name))
                return dict(id=8,name=name,state='uploaded',
                            size=len(raw),digest='sha256:'+m.native.sha(raw))
            if method=='GET' and url.endswith('/releases/assets/8'):
                state['reads']+=1
                self.assertTrue(binary)
                self.assertEqual(limit,len(raw))
                return b'WRONG' if state['reads']==bad_readback else raw
            if method=='PATCH' and url.endswith('/releases/7'):
                state['mutations'].append('finalize')
                self.assertFalse(json.loads(body)['draft'])
                return dict(id=7,tag_name=tag,draft=False,prerelease=True)
            raise AssertionError((method,url))
        return raw,state,api

    def invoke(self, raw, api):
        return m.publish_clean_body(raw,'SYNTHETIC','123','a'*40,'7307351529',api)

    def test_create_only_double_readback(self):
        raw,state,api=self.fake()
        receipt=self.invoke(raw,api)
        self.assertEqual(receipt['scope'],'PRIVATE_CANDIDATE_READBACK_VERIFIED')
        self.assertEqual(state['mutations'],['create','upload','finalize'])
        self.assertEqual(state['reads'],2)

    def test_standard_checkpoint_uses_distinct_namespace(self):
        raw,state,api=self.fake(stage='standard')
        receipt=m.publish_clean_body(raw,'SYNTHETIC','123','a'*40,'7307351529',api,stage='standard')
        self.assertEqual(receipt['scope'],'PRIVATE_CANDIDATE_READBACK_VERIFIED')
        self.assertEqual(state['mutations'],['create','upload','finalize'])
        self.assertEqual(state['reads'],2)

    def test_unknown_stage_rejected_before_network(self):
        raw,state,api=self.fake()
        with self.assertRaises(ValueError):
            m.publish_clean_body(raw,'SYNTHETIC','123','a'*40,'7307351529',api,stage='other')
        self.assertEqual(state['private_reads'],0)
        self.assertEqual(state['mutations'],[])

    def test_restore_wrong_bytes_rejected(self):
        with self.assertRaises(ValueError):
            m.restore_bytes(b'wrong checkpoint')

    def test_restore_source_identity_rejected_before_binary(self):
        def api(token,method,url,**kw):
            if url==m.BASE:
                return dict(full_name=m.DEST,private=True,id=1420925740)
            return dict(id=m.SOURCE_RELEASE+1,tag_name=m.SOURCE_TAG,draft=False,prerelease=True)
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                m.restore_standard(Path(d),dict(DEST_TOKEN='SYNTHETIC'),api)
            self.assertEqual(list(Path(d).iterdir()),[])

    def test_existing_release_no_mutation(self):
        raw,state,api=self.fake(existing=True)
        with self.assertRaises(ValueError): self.invoke(raw,api)
        self.assertEqual(state['mutations'],[])

    def test_draft_readback_mismatch_no_finalize(self):
        raw,state,api=self.fake(bad_readback=1)
        with self.assertRaises(ValueError): self.invoke(raw,api)
        self.assertEqual(state['mutations'],['create','upload'])

    def test_final_readback_mismatch_no_pass(self):
        raw,state,api=self.fake(bad_readback=2)
        with self.assertRaises(ValueError): self.invoke(raw,api)
        self.assertEqual(state['mutations'],['create','upload','finalize'])

    def test_destination_public_before_mutation(self):
        raw,state,api=self.fake(public_at=2)
        with self.assertRaises(ValueError): self.invoke(raw,api)
        self.assertEqual(state['mutations'],[])

if __name__=='__main__':
    unittest.main()
