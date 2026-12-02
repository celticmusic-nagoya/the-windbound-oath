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

class RestoreCheckpointTests(unittest.TestCase):
    def setUp(self):
        import test_morwen_public_recovery_clean_package as fixture
        self.fixture=fixture.CleanPackageTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.raw=self.fixture.pack()
        self.root=self.fixture.root/'restore'
        self.root.mkdir()
        self.env=dict(DEST_TOKEN='SYNTHETIC',GITHUB_RUN_ID='456',CANDIDATE_REVISION='c'*40)
        self.constants=dict(SOURCE_SIZE=len(self.raw),SOURCE_SHA=m.native.sha(self.raw),
                            SOURCE_RUN='123',SOURCE_REVISION='a'*40)

    def api(self,asset_changes=None):
        def call(token,method,url,**kw):
            self.assertEqual((token,method),('SYNTHETIC','GET'))
            if url==m.BASE: return dict(full_name=m.DEST,private=True,id=1420925740)
            if url==m.BASE+'/releases/tags/'+m.SOURCE_TAG:
                asset=dict(id=m.SOURCE_ASSET,name=m.SOURCE_NAME,size=m.SOURCE_SIZE,
                           state='uploaded',digest='sha256:'+m.SOURCE_SHA)
                asset.update(asset_changes or {})
                return dict(id=m.SOURCE_RELEASE,tag_name=m.SOURCE_TAG,draft=False,prerelease=True,assets=[asset])
            if url==m.BASE+'/releases/assets/'+str(m.SOURCE_ASSET):
                self.assertEqual(kw,dict(binary=True,limit=len(self.raw)))
                return self.raw
            self.fail('unexpected request')
        return call

    def test_restore_and_receipt(self):
        with patch.multiple(m,**self.constants):
            m.restore_standard(self.root,self.env,self.api())
        self.assertEqual((self.root/'restored-standard.bin').read_bytes(),self.fixture.doc.read_bytes())
        receipt=json.loads((self.root/'standard-private-receipt.json').read_text())
        self.assertEqual(receipt['source_run'],'123')
        self.assertEqual(receipt['source_revision'],'a'*40)
        self.assertEqual(receipt['source_zip_sha256'],self.constants['SOURCE_SHA'])
        self.assertEqual(receipt['native_sha256'],m.native.sha(self.fixture.doc.read_bytes()))
        self.assertEqual(receipt['run_id'],'456')
        self.assertEqual(receipt['revision'],'c'*40)

    def test_asset_metadata_mismatch(self):
        for field,value in dict(digest='sha256:'+'0'*64,size=1,name='other.zip',id=1,state='new').items():
            with self.subTest(field=field),patch.multiple(m,**self.constants):
                with self.assertRaises(ValueError):
                    m.restore_standard(self.root,self.env,self.api({field:value}))
                self.assertEqual(list(self.root.iterdir()),[])

    def test_receipt_source_mismatch(self):
        for field,value in dict(SOURCE_RUN='999',SOURCE_REVISION='b'*40).items():
            with self.subTest(field=field),patch.multiple(m,**{**self.constants,field:value}):
                with self.assertRaises(ValueError): m.restore_bytes(self.raw)

    def test_existing_output_unchanged(self):
        p=self.root/'restored-standard.bin';p.write_bytes(b'existing')
        with patch.multiple(m,**self.constants):
            with self.assertRaises(ValueError): m.restore_standard(self.root,self.env,self.api())
        self.assertEqual(p.read_bytes(),b'existing')
        self.assertFalse((self.root/'standard-private-receipt.json').exists())

class LocatorDiagnosticTests(unittest.TestCase):
    def setUp(self):
        import test_morwen_public_recovery_clean_package as fixture
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.root.chmod(0o700)
        self.ev=self.root/'evidence';self.ev.mkdir()
        self.doc=self.root/'model.vroid'
        self.raw=fixture.native()
        self.doc.write_bytes(self.raw)
        for n in ('model.vroid','standard-before-body.vroid'):
            (self.ev/n).write_bytes(self.raw)
        (self.ev/'body-stage.txt').write_text('BODY_HEAD_SIZE_LOCATE\n')
        self.e=dict(GITHUB_RUN_ID='456',CANDIDATE_REVISION='c'*40)
        (self.root/'standard-private-receipt.json').write_text(json.dumps(dict(
            scope='PRIVATE_CANDIDATE_READBACK_VERIFIED',stage='standard',
            run_id='456',revision='c'*40,native_sha256=m.native.sha(self.raw),
            source_run=m.SOURCE_RUN,source_revision=m.SOURCE_REVISION,source_zip_sha256=m.SOURCE_SHA)))
        (self.ev/'body-locator-attempts.tsv').write_text('body-before-0\t2\tROW_LABEL_ABSENT\nbody-before-1\t2\tROW_VISION_ERROR\n')
        for n in ('body-before','body-before-1'):
            (self.ev/(n+'.png')).write_bytes(fixture.png())
            (self.ev/(n+'.txt')).write_text('Body\nmodel.vroid\nSYNTHETIC OCR')
        # Exclude unlisted private contents even when they exist.
        (self.ev/'unrelated.txt').write_text('SYNTHETIC UNLISTED')

    def pack(self):
        return m.pack_locator_diagnostic(self.root,self.doc,self.e)

    def test_reproducible_screens_only(self):
        import io,zipfile
        raw=self.pack()
        self.assertEqual(raw,self.pack())
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(set(z.namelist()),{'body-locator-attempts.tsv','body-before.png',
                'body-before.txt','body-before-1.png','body-before-1.txt','receipt.json','SHA256SUMS.json'})
            receipt=json.loads(z.read('receipt.json'))
            self.assertTrue(receipt['native_unchanged'])
            self.assertFalse(receipt['formal_adoption'])
            self.assertEqual(receipt['attempt_count'],2)
            self.assertEqual(receipt['source_zip_sha256'],m.SOURCE_SHA)
            self.assertEqual(self.doc.read_bytes(),self.raw)
            hashes=json.loads(z.read('SHA256SUMS.json'))
            self.assertTrue(all(m.native.sha(z.read(n))==v for n,v in hashes.items()))

    def test_mutation_rejected(self):
        self.doc.write_bytes(b'changed')
        with self.assertRaises(ValueError): self.pack()

    def test_post_edit_rejected(self):
        (self.ev/'body-morph.json').write_text('{}')
        with self.assertRaises(ValueError): self.pack()

    def test_unknown_reason_rejected(self):
        (self.ev/'body-locator-attempts.tsv').write_text('body-before-0\t2\tRAW ERROR\n')
        with self.assertRaises(ValueError): self.pack()

    def test_success_row_rejected(self):
        (self.ev/'body-locator-attempts.tsv').write_text('body-before-0\t0\tROW_OK\n')
        with self.assertRaises(ValueError): self.pack()

    def test_missing_capture_rejected(self):
        (self.ev/'body-before-1.png').unlink()
        with self.assertRaises(ValueError): self.pack()

    def test_wrong_stage_rejected(self):
        (self.ev/'body-stage.txt').write_text('BODY_SAVE')
        with self.assertRaises(ValueError): self.pack()

    def test_source_marker_mismatch(self):
        p=self.root/'standard-private-receipt.json'
        d=json.loads(p.read_text());d['source_zip_sha256']='0'*64;p.write_text(json.dumps(d))
        with self.assertRaises(ValueError): self.pack()

class CameraObservationTests(unittest.TestCase):
    def setUp(self):
        import test_morwen_public_recovery_clean_package as fixture
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.root.chmod(0o700)
        self.ev=self.root/'evidence';self.ev.mkdir()
        self.doc=self.root/'model.vroid'
        self.data=fixture.native()
        self.doc.write_bytes(self.data)
        (self.ev/'body-candidate.vroid').write_bytes(self.data)
        (self.ev/'body-stage.txt').write_text('BODY_FIRST_MORPH_SAVED_REOPENED')
        self.e=dict(GITHUB_RUN_ID='456',CANDIDATE_REVISION='c'*40)
        (self.root/'morph-private-receipt.json').write_text(json.dumps(dict(
            scope='PRIVATE_CANDIDATE_READBACK_VERIFIED',stage='morph',run_id='456',
            revision='c'*40,native_sha256=m.native.sha(self.data),release_id=12,asset_id=34)))
        (self.ev/'camera-stage.txt').write_text('RETURN_SIMILAR_UNVERIFIED')
        self.trace=self.ev/'camera-observations.tsv'
        self.trace.write_text('0\tINITIAL_UNVERIFIED\t0\t0\n1\tCHANGED_DEPARTED\t0.025\t0.025\n2\tRETURN_SIMILAR_UNVERIFIED\t0.025\t0.002\n')
        for i in range(3):
            (self.ev/f'camera-view-{i}.png').write_bytes(fixture.png())

    def pack(self):
        return m.pack_camera_observation(self.root,self.doc,self.e)

    def test_observed_frames_no_angle_claim(self):
        import io,zipfile
        raw=self.pack()
        self.assertEqual(raw,self.pack())
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(set(z.namelist()),{'camera-observations.tsv','camera-view-0.png',
                'camera-view-1.png','camera-view-2.png','receipt.json','SHA256SUMS.json'})
            d=json.loads(z.read('receipt.json'))
            self.assertEqual(d['orientation'],'UNCLASSIFIED')
            self.assertEqual(d['scope'],'OBSERVATION_ONLY')
            self.assertEqual(d['morph_asset_id'],34)
            self.assertFalse(d['formal_adoption'])

    def test_fabricated_angle_rejected(self):
        (self.ev/'camera-stage.txt').write_text('BACK_180_PASS')
        with self.assertRaises(ValueError): self.pack()

    def test_inconsistent_observation_rejected(self):
        self.trace.write_text(self.trace.read_text().replace('0.025\t0.002','0.000\t0.002'))
        with self.assertRaises(ValueError): self.pack()

    def test_mutated_native_rejected(self):
        self.doc.write_bytes(b'changed')
        with self.assertRaises(ValueError): self.pack()

    def test_missing_prior_private_receipt_rejected(self):
        (self.root/'morph-private-receipt.json').unlink()
        with self.assertRaises(ValueError): self.pack()

    def test_no_change_retains_two_frames(self):
        self.trace.write_text('0\tINITIAL_UNVERIFIED\t0\t0\n1\tHOLD_NO_CHANGE\t0\t0\n')
        (self.ev/'camera-stage.txt').write_text('HOLD_NO_CHANGE')
        self.assertTrue(self.pack())

class FailureDiagnosticTests(unittest.TestCase):
    def setUp(self):
        import test_morwen_public_recovery_clean_package as fixture
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.root.chmod(0o700)
        self.ev=self.root/'evidence';self.ev.mkdir()
        self.doc=self.root/'model.vroid';self.original=fixture.native()
        self.doc.write_bytes(self.original)
        for n in ('model.vroid','standard-before-body.vroid'):
            (self.ev/n).write_bytes(self.original)
        self.e=dict(GITHUB_RUN_ID='456',CANDIDATE_REVISION='c'*40)
        (self.root/'standard-private-receipt.json').write_text(json.dumps(dict(
            scope='PRIVATE_CANDIDATE_READBACK_VERIFIED',stage='standard',run_id='456',revision='c'*40,
            native_sha256=m.native.sha(self.original),source_run=m.SOURCE_RUN,
            source_revision=m.SOURCE_REVISION,source_zip_sha256=m.SOURCE_SHA)))
        self.journal=self.ev/'verified-captures.jsonl'
        self.png=fixture.png()
        self.capture('body-before')
        self.capture('body-pre-edit')
        (self.ev/'unrelated.png').write_bytes(self.png)

    def capture(self,n):
        (self.ev/(n+'.png')).write_bytes(self.png)
        txt=b'SYNTHETIC OCR'
        (self.ev/(n+'.txt')).write_bytes(txt)
        with self.journal.open('a') as f:
            f.write(json.dumps(dict(shot=n,png=m.native.sha(self.png),ocr=m.native.sha(txt)))+'\n')

    def package(self,stage,kind='body'):
        import io,zipfile
        (self.ev/(kind+'-stage.txt')).write_text(stage)
        a=m.pack_failure_diagnostic(self.root,self.doc,self.e,kind)
        self.assertEqual(a,m.pack_failure_diagnostic(self.root,self.doc,self.e,kind))
        with zipfile.ZipFile(io.BytesIO(a)) as z:
            self.assertIsNone(z.testzip())
            self.assertFalse(any(n.endswith('.vroid') for n in z.namelist()))
            return json.loads(z.read('receipt.json')),set(z.namelist())

    def test_process_exit_and_navigation_retained(self):
        (self.ev/'body-locator-attempts.tsv').write_text('body-before-0\t134\tROW_UNEXPECTED_EXIT\n')
        (self.ev/'body-nav-reason.txt').write_text('HOLD_NO_BODY_ANCHORS\n')
        d,n=self.package('BODY_HEAD_SIZE_LOCATE')
        self.assertIn('body-locator-attempts.tsv',n)
        self.assertIn('body-nav-reason.txt',n)

    def test_adaptive_action_and_motion_trace_retained(self):
        (self.ev/'body-nav-actions.tsv').write_text('body-before\tSCROLL_DOWN_2\t2\nbody-before-1\tADAPT_HOVER_DOWN\t0\n')
        (self.ev/'body-panel-motion.tsv').write_text('body-before-1\tPANEL_ANCHORS_MOVED_UP\n')
        d,n=self.package('BODY_HEAD_SIZE_LOCATE')
        self.assertIn('body-nav-actions.tsv',n)
        self.assertIn('body-panel-motion.tsv',n)

    def test_unapproved_motion_rejected(self):
        (self.ev/'body-panel-motion.tsv').write_text('body-before-1\tRAW_SCREEN_TEXT\n')
        with self.assertRaises(ValueError): self.package('BODY_HEAD_SIZE_LOCATE')

    def test_invalid_adaptive_command_exit_rejected(self):
        (self.ev/'body-nav-actions.tsv').write_text('body-before\tADAPT_BODY_MOUSE\t256\n')
        with self.assertRaises(ValueError): self.package('BODY_HEAD_SIZE_LOCATE')

    def test_input_focus_frames_and_trace_retained(self):
        for shot in ('body-before-1','body-before-2','body-edit-hover','body-edit-focus',
                     'body-edit-focus-2','body-edit-typed','body-edit-cancel','body-edit-paste-hover',
                     'body-edit-paste-focus','body-edit-pasted','body-head-after'):
            self.capture(shot)
        (self.ev/'body-input-actions.tsv').write_text('click\tFIELD_LOCAL_CHANGE\nKEYS\tTARGET_MISMATCH\nCANCEL\tORIGINAL_VISIBLE\nPASTE\tTARGET_VISIBLE\n')
        (self.ev/'body-locator-attempts.tsv').write_text('body-edit-typed\t0\tROW_OK\n')
        d,n=self.package('BODY_HEAD_SIZE_READBACK')
        for shot in ('body-pre-edit','body-edit-focus','body-edit-typed','body-edit-pasted','body-head-after'):
            self.assertIn(shot+'.png',n)
        self.assertIn('body-input-actions.tsv',n)
    def test_unapproved_input_trace_rejected(self):
        (self.ev/'body-input-actions.tsv').write_text('KEYS\tRAW_SCREEN_TEXT\n')
        with self.assertRaises(ValueError): self.package('BODY_HEAD_SIZE_EDIT')

    def test_raw_locator_error_rejected(self):
        (self.ev/'body-locator-attempts.tsv').write_text('body-before-0\t134\tUNSANITIZED\n')
        with self.assertRaises(ValueError): self.package('BODY_HEAD_SIZE_LOCATE')

    def test_invalid_exit_rejected(self):
        (self.ev/'body-locator-attempts.tsv').write_text('body-before-0\t256\tROW_UNEXPECTED_EXIT\n')
        with self.assertRaises(ValueError): self.package('BODY_HEAD_SIZE_LOCATE')

    def test_preedit_failure(self):
        d,n=self.package('BODY_HEAD_SIZE_EDIT')
        self.assertTrue(d['local_disk_matches_checkpoint'])
        self.assertIn('body-pre-edit.png',n)
        self.assertNotIn('unrelated.png',n)

    def test_anchor_failure(self):
        self.capture('body-before-1')
        d,n=self.package('CAPTURE_CHECK_body-before-1')
        self.assertIn('body-before-1.png',n)

    def test_readback_failure(self):
        self.capture('body-head-after')
        d,n=self.package('BODY_HEAD_SIZE_READBACK')
        self.assertIn('body-head-after.png',n)
        self.assertEqual(d['in_memory_edit_state'],'UNVERIFIED_DO_NOT_REUSE')

    def test_partial_capture_not_included(self):
        (self.ev/'body-before-1.png').write_bytes(self.png)
        d,n=self.package('CAPTURE_POST_FOCUS_body-before-1')
        self.assertNotIn('body-before-1.png',n)

    def test_wrong_stage(self):
        with self.assertRaises(ValueError): self.package('UNRECOGNIZED')

    def test_hash_mismatch(self):
        (self.ev/'body-pre-edit.txt').write_text('changed')
        with self.assertRaises(ValueError): self.package('BODY_HEAD_SIZE_EDIT')

    def test_changed_local_disk_is_quarantined_not_exported(self):
        self.doc.write_bytes(b'ambiguous local bytes')
        d,n=self.package('BODY_SAVE')
        self.assertFalse(d['local_disk_matches_checkpoint'])

    def test_camera_failure_retains_verified_frames(self):
        (self.ev/'body-candidate.vroid').write_bytes(self.original)
        (self.ev/'body-stage.txt').write_text('BODY_FIRST_MORPH_SAVED_REOPENED')
        (self.root/'morph-private-receipt.json').write_text(json.dumps(dict(
            scope='PRIVATE_CANDIDATE_READBACK_VERIFIED',stage='morph',run_id='456',revision='c'*40,
            native_sha256=m.native.sha(self.original),release_id=12,asset_id=34)))
        self.capture('camera-view-0')
        self.capture('camera-view-1')
        d,n=self.package('CAMERA_COMPARE','camera')
        self.assertEqual(d['orientation'],'UNCLASSIFIED')
        self.assertEqual(d['morph_reference']['asset_id'],34)
        self.assertIn('camera-view-1.png',n)
        self.assertNotIn('body-before.png',n)

if __name__=='__main__':
    unittest.main()
