"""Synthetic admission/contract tests. No GUI, network, private credentials."""
import copy
import unittest
from blueprint_engine import morwen_clean_measurement_worker as m

class MeasurementWorkerTests(unittest.TestCase):
    def fixture(self):
        h="a"*40
        env=dict(GITHUB_REPOSITORY=m.REPO,GITHUB_EVENT_NAME="push",GITHUB_REF="refs/heads/main",
                 GITHUB_ACTOR_ID="315379131",GITHUB_RUN_ATTEMPT="1",MORWEN_PRIVATE_TRANSFER_APPROVED="true",
                 RUNNER_ENVIRONMENT="github-hosted",RUNNER_OS="macOS",GITHUB_RUN_ID="1",GITHUB_SHA=h)
        event=dict(repository=dict(private=False,full_name=m.REPO),ref="refs/heads/main",
                   deleted=False,created=False,forced=False,before="b"*40,after=h,
                   head_commit=dict(id=h,message=m.PREFIX+" "+"c"*64))
        return env,event

    def test_gate(self):
        e,v=self.fixture()
        self.assertEqual(m.admission(e,v),"c"*64)

    def test_gate_fail_closed(self):
        e,v=self.fixture()
        for key,val in (("GITHUB_EVENT_NAME","pull_request"),("GITHUB_RUN_ATTEMPT","2"),
                        ("GITHUB_ACTOR_ID","2"),("MORWEN_PRIVATE_TRANSFER_APPROVED","false"),
                        ("GITHUB_REF","refs/heads/candidate")):
            with self.assertRaises(ValueError): m.admission(dict(e,**{key:val}),v)
        for key in ("forced","created","deleted"):
            with self.assertRaises(ValueError): m.admission(e,dict(v,**{key:True}))
        v["head_commit"]["message"]=m.PREFIX
        with self.assertRaises(ValueError): m.admission(e,v)

    def test_contract(self):
        def pin(k):
            return dict(sha256=str(k)*64,size=10,run_id=str(k),revision=str(k)*40,release_id=k,asset_id=k+10)
        profiles={r:{"role":r} for r in m.ROLES}
        c=dict(schema="two.morwen.measurement.contract.v1",review_state="INDEPENDENTLY_REVIEWED_PRIVATE_MEASUREMENT_INPUTS",
               archives=dict(standard=pin(1),morph=pin(2)),pair_receipt_sha256="a"*64,
               profiles=profiles,profile_sha256={r:m.digest(m.encoded(v)) for r,v in profiles.items()})
        self.assertEqual(m.contract_schema(c),c)
        for mutation in (lambda x:x["archives"].update(morph=x["archives"]["standard"]),
                         lambda x:x["profiles"]["standard"].update(role="candidate"),
                         lambda x:x.update(review_state="PENDING")):
            d=copy.deepcopy(c);mutation(d)
            with self.assertRaises(ValueError):m.contract_schema(d)

    def test_private_repo(self):
        def api(*args): return dict(id=1420925740,private=True,full_name=m.DEST)
        m.private_repo(api,"synthetic")
        for info in (dict(id=1420925740,private=False,full_name=m.DEST),
                     dict(id=1,private=True,full_name=m.DEST)):
            with self.assertRaises(ValueError):m.private_repo(lambda *a:info,"synthetic")
