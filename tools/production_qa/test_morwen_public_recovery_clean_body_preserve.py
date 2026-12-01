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

if __name__=='__main__':
    unittest.main()
