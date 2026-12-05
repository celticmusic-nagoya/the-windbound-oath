"""Synthetic admission/contract tests. No GUI, network, private credentials."""
import base64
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

    def test_source_run_provenance_dynamic(self):
        for role, run_id, conclusion, names in (
            ("standard", 900001, "failure", (
                "Actual VRoid New Fem Save Reopen (disposable standard document)",
                "Preserve new standard native before morphology")),
            ("morph", 900002, "success", (
                "Actual VRoid checkpoint reopen (exact verified fresh standard)",
                "Actual first body morphology edit, save and reopen",
                "Preserve actual new edited native in existing protected private repository")),
        ):
            archive = dict(run_id=str(run_id), revision="d" * 40)
            run = dict(id=run_id, head_sha=archive["revision"], workflow_id=433470232,
                       path=".github/workflows/morwen-public-native-recovery.yml",
                       event="push", head_branch="main", run_attempt=1,
                       actor=dict(id=315379131), repository=dict(id=1408120919),
                       head_repository=dict(id=1408120919), status="completed",
                       conclusion=conclusion)
            steps = [dict(name=name, status="completed", conclusion="success") for name in names]
            jobs = dict(total_count=1, jobs=[dict(name="clean-body-authoring",
                        run_id=run_id, run_attempt=1, status="completed", steps=steps)])
            result = m.validate_source_run(role, archive, run, jobs)
            self.assertEqual(result["run_id"], str(run_id))
            self.assertEqual(result["status"], "SOURCE_RUN_PROVENANCE_ONLY")
            for key, value in (("id", run_id + 1), ("head_sha", "e" * 40),
                               ("run_attempt", 2), ("status", "in_progress"),
                               ("event", "pull_request"), ("workflow_id", 1),
                               ("actor", dict(id=1)), ("repository", dict(id=1)),
                               ("head_repository", dict(id=1))):
                with self.subTest(role=role, key=key), self.assertRaises(ValueError):
                    m.validate_source_run(role, archive, dict(run, **{key: value}), jobs)
            for mutation in (
                lambda x: x.update(total_count=2),
                lambda x: x["jobs"][0].update(run_id=run_id+1),
                lambda x: x["jobs"][0].update(status="in_progress"),
                lambda x: x["jobs"][0]["steps"][-1].update(conclusion="skipped"),
                lambda x: x["jobs"][0]["steps"][-1].update(status="in_progress"),
                lambda x: x["jobs"][0]["steps"].reverse(),
                lambda x: x["jobs"][0]["steps"].append(x["jobs"][0]["steps"][-1]),
            ):
                bad = copy.deepcopy(jobs)
                mutation(bad)
                with self.assertRaises(ValueError):
                    m.validate_source_run(role, archive, run, bad)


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

    def test_pinned_git_archive_restore(self):
        commit = "a" * 40
        data = b"v" * m.GIT_ARCHIVE_PART_SIZE + b"roid"
        chunks = [data[:m.GIT_ARCHIVE_PART_SIZE], data[m.GIT_ARCHIVE_PART_SIZE:]]
        archive = dict(size=len(data), sha256=m.digest(data))
        parts = [dict(n=index, file=f"part-{index:05d}.bin", size=len(raw), sha256=m.digest(raw))
                 for index, raw in enumerate(chunks, 1)]
        manifest = dict(schema=m.registry.SCHEMA, kind="chunked", encoding="raw",
                        final=archive, parts=parts)
        contents = {part["file"]: raw for part, raw in zip(parts, chunks)}
        contents["chunks.json"] = m.encoded(manifest)
        locator = dict(commit=commit, manifest_sha256={"candidate": m.digest(contents["chunks.json"])})
        requests = []

        def api(token, method, url, **kwargs):
            self.assertEqual(method, "GET")
            if url == m.BASE:
                return dict(id=1420925740, private=True, full_name=m.DEST)
            prefix = f"{m.BASE}/contents/{m.GIT_ARCHIVE_ROOT}/candidate/"
            self.assertTrue(url.startswith(prefix) and url.endswith("?ref=" + commit))
            name = url[len(prefix):].split("?")[0]
            requests.append(name)
            raw = contents[name]
            return dict(type="file", encoding="base64", size=len(raw),
                        content=base64.b64encode(raw).decode())

        self.assertEqual(m.download_git_archive(api, "synthetic", "morph", archive, locator), data)
        self.assertEqual(requests, ["chunks.json", "part-00001.bin", "part-00002.bin"])
        contents["part-00002.bin"] = b"bad!"
        with self.assertRaisesRegex(ValueError, "part SHA-256"):
            m.download_git_archive(api, "synthetic", "morph", archive, locator)
        parts.reverse()
        contents["chunks.json"] = m.encoded(manifest)
        locator["manifest_sha256"]["candidate"] = m.digest(contents["chunks.json"])
        with self.assertRaisesRegex(ValueError, "part order"):
            m.download_git_archive(api, "synthetic", "morph", archive, locator)

    def test_private_repo(self):
        def api(*args): return dict(id=1420925740,private=True,full_name=m.DEST)
        m.private_repo(api,"synthetic")
        for info in (dict(id=1420925740,private=False,full_name=m.DEST),
                     dict(id=1,private=True,full_name=m.DEST)):
            with self.assertRaises(ValueError):m.private_repo(lambda *a:info,"synthetic")

    def test_review_packet_is_not_executable(self):
        from pathlib import Path
        import tempfile
        from blueprint_engine.tests.test_morwen_body_source_pair import PairTests
        fixture=PairTests()
        fixture.setUp()
        _, receipt=fixture.verify()
        archives={r:dict(a,release_id=i+10,asset_id=i+20) for i,(r,a) in enumerate(fixture.contract.items())}
        seed=dict(schema="two.morwen.measurement.seed.v1",review_state="PENDING_CONTRACT_REVIEW_NOT_EXECUTABLE",
                  formal_adoption=False,archives=archives,
                  expected={r+"_native_sha256_prefix":v[:8] for r,v in receipt["source_sha256"].items()})
        seed["expected"].update({r+"_head_size":v for r,v in receipt["head_size"].items()})
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); a=root/"standard.zip"; b=root/"morph.zip"; out=root/"review"
            a.write_bytes(fixture.std); b.write_bytes(fixture.morph)
            c=m.review_packet(seed,a,b,out)
            self.assertEqual(c["pair_receipt_sha256"],m.digest((out/"pair-receipt.json").read_bytes()))
            self.assertEqual(c["review_state"],"PENDING_CONTRACT_REVIEW_NOT_EXECUTABLE")
            self.assertEqual(set(p.name for p in out.iterdir()),{"pair-receipt.json","pending-contract.json"})
            with self.assertRaises(ValueError):m.contract_schema(c)
            with self.assertRaises(FileExistsError):m.review_packet(seed,a,b,out)
            seed["expected"]["candidate_native_sha256_prefix"]="f"*8
            with self.assertRaises(ValueError):m.review_packet(seed,a,b,root/"wrong")
            self.assertFalse((root/"wrong").exists())

    def test_contract_fetch_immutable_review_branch(self):
        import base64
        def pin(k):
            return dict(sha256=str(k)*64,size=10,run_id=str(k),revision=str(k)*40,release_id=k,asset_id=k+10)
        profiles={r:{"role":r} for r in m.ROLES}
        c=dict(schema="two.morwen.measurement.contract.v1",review_state="INDEPENDENTLY_REVIEWED_PRIVATE_MEASUREMENT_INPUTS",
               archives=dict(standard=pin(1),morph=pin(2)),pair_receipt_sha256="a"*64,
               profiles=profiles,profile_sha256={r:m.digest(m.encoded(v)) for r,v in profiles.items()})
        raw=m.encoded(c)
        calls=[]
        def api(token,method,url):
            calls.append(url)
            if url==m.BASE:return dict(id=1420925740,private=True,full_name=m.DEST)
            if url==m.BASE+"/git/ref/heads/"+m.CONTRACT_BRANCH:
                return dict(ref="refs/heads/"+m.CONTRACT_BRANCH,object=dict(type="commit",sha="a"*40))
            if url==m.BASE+"/contents/"+m.CONTRACT_PATH+"?ref="+"a"*40:
                return dict(type="file",encoding="base64",content=base64.b64encode(raw).decode(),size=len(raw))
            raise AssertionError(url)
        self.assertEqual(m.fetch_contract(api,"synthetic",m.digest(raw)),c)
        with self.assertRaises(ValueError):m.fetch_contract(api,"synthetic","0"*64)
        self.assertFalse(any(url.endswith("/heads/main") for url in calls))

    def test_failure_pack_allowlist_and_integrity(self):
        from pathlib import Path
        import json
        import tempfile
        import zipfile
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            session=root/"standard-session"
            session.mkdir(mode=0o700)
            (session/"export-started").write_bytes(b"STARTED")
            (session/"startup.log").write_text("never include")
            (session/"reopened-copy.vroid").write_bytes(b"never include")
            role=root/"standard"
            role.mkdir(mode=0o700)
            for n in ("measurement-home","measurement-open-dialog","measurement-open-selected",
                      "measurement-reopened-editor","export-editor"):
                Image.new("RGB",(1024,768)).save(role/(n+".png"))
            (role/"vrm-options.png").write_bytes(b"corrupt")
            (role/"measurement.vrm").write_bytes(b"never include")
            (role/"export-editor.txt").write_text("never include")
            (role/"arbitrary.png").write_bytes(b"never include")
            out=root/"failure.zip"
            pin=m.failure_package(root,out,"a"*64,"1","b"*40)
            self.assertEqual(pin,m.digest(out.read_bytes()))
            with zipfile.ZipFile(out) as z:
                self.assertIsNone(z.testzip())
                names=set(z.namelist())
                self.assertEqual(len(names),6)
                self.assertNotIn("standard/measurement-home.png",names)
                self.assertTrue(all(n.endswith(".png") or n.endswith(".json") for n in names))
                receipt=json.loads(z.read("failure-receipt.json"))
                self.assertEqual(receipt["roles"]["standard"]["markers"],["export-started"])
                self.assertEqual(receipt["roles"]["standard"]["rejected"],["vrm-options"])
                self.assertEqual(receipt["D4"],"NOT_ASSESSED")
                hashes=json.loads(z.read("SHA256SUMS.json"))
                self.assertEqual(set(hashes),names-{"SHA256SUMS.json"})
                self.assertTrue(all(m.digest(z.read(n))==v for n,v in hashes.items()))
            with self.assertRaises(FileExistsError):
                m.failure_package(root,out,"a"*64,"1","b"*40)

    def test_failure_pack_no_captures(self):
        from pathlib import Path
        import json
        import tempfile
        import zipfile
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            out=root/"failure.zip"
            m.failure_package(root,out,"a"*64,"1","b"*40)
            with zipfile.ZipFile(out) as z:
                self.assertEqual(set(z.namelist()),{"failure-receipt.json","SHA256SUMS.json"})
                receipt=json.loads(z.read("failure-receipt.json"))
                self.assertEqual(receipt["roles"]["candidate"]["captures"],[])
                self.assertFalse(receipt["formal_adoption"])

    def test_readonly_fetch_review_packet(self):
        import tempfile
        from pathlib import Path
        from blueprint_engine.tests.test_morwen_body_source_pair import PairTests
        f=PairTests(); f.setUp()
        _, receipt=f.verify()
        archives={r:dict(a,release_id=i+10,asset_id=i+20) for i,(r,a) in enumerate(f.contract.items())}
        seed=dict(schema="two.morwen.measurement.seed.v1",review_state="PENDING_CONTRACT_REVIEW_NOT_EXECUTABLE",
                  formal_adoption=False,archives=archives,
                  expected={r+"_native_sha256_prefix":v[:8] for r,v in receipt["source_sha256"].items()})
        seed["expected"].update({r+"_head_size":v for r,v in receipt["head_size"].items()})
        blobs={"standard":f.std,"morph":f.morph}
        calls=[]
        def api(token,method,url,**kwargs):
            self.assertEqual(method,"GET")
            calls.append(url)
            if url==m.BASE:return dict(id=1420925740,private=True,full_name=m.DEST)
            for role,a in archives.items():
                kind,name=("standard","Morwen-clean-standard-native.zip") if role=="standard" else ("body","Morwen-clean-body-native.zip")
                tag="morwen-clean-"+kind+"-native-run-"+a["run_id"]
                if url==m.BASE+"/releases/tags/"+tag:
                    return dict(id=a["release_id"],tag_name=tag,draft=False,prerelease=True,
                                assets=[dict(id=a["asset_id"],name=name,state="uploaded",
                                             size=a["size"],digest="sha256:"+a["sha256"])])
                if url==m.BASE+"/releases/assets/"+str(a["asset_id"]):
                    self.assertEqual(kwargs,dict(binary=True,limit=a["size"]))
                    return blobs[role]
            raise AssertionError(url)
        public_calls=[]
        def public_get(url):
            public_calls.append(url)
            for role,a in archives.items():
                prefix="https://api.github.com/repos/"+m.REPO+"/actions/runs/"+a["run_id"]
                rid=int(a["run_id"])
                if url==prefix:
                    return dict(id=rid,head_sha=a["revision"],workflow_id=433470232,
                                path=".github/workflows/morwen-public-native-recovery.yml",
                                event="push",head_branch="main",run_attempt=1,
                                actor=dict(id=315379131),repository=dict(id=1408120919),
                                head_repository=dict(id=1408120919),status="completed",conclusion="success")
                if url==prefix+"/attempts/1/jobs?per_page=100":
                    names=(("Actual VRoid New Fem Save Reopen (disposable standard document)",
                            "Preserve new standard native before morphology")
                           if role=="standard" else
                           ("Actual VRoid checkpoint reopen (exact verified fresh standard)",
                            "Actual first body morphology edit, save and reopen",
                            "Preserve actual new edited native in existing protected private repository"))
                    return dict(total_count=1,jobs=[dict(name="clean-body-authoring",
                                run_id=rid,run_attempt=1,status="completed",
                                steps=[dict(name=n,status="completed",conclusion="success") for n in names])])
            raise AssertionError(url)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); p=root/"seed.json";p.write_bytes(m.encoded(seed))
            pin=m.digest(p.read_bytes())
            out=root/"review"
            c=m.fetch_review_packet(p,pin,out,api,"synthetic",public_get)
            self.assertEqual(c["review_state"],"PENDING_CONTRACT_REVIEW_NOT_EXECUTABLE")
            self.assertEqual(set(x.name for x in root.iterdir()),{"seed.json","review"})
            self.assertEqual(set(x.name for x in out.iterdir()),{"pair-receipt.json","pending-contract.json"})
            self.assertEqual(len(calls),6)
            self.assertEqual(len(public_calls),4)
            def bad_public(url):
                raise ValueError("public source unavailable")
            with self.assertRaises(ValueError):
                m.fetch_review_packet(p,pin,root/"no-source",api,"synthetic",bad_public)
            self.assertEqual(len(calls),6)
            self.assertFalse((root/"no-source").exists())
            with self.assertRaises(ValueError): m.fetch_review_packet(p,pin,out,api,"synthetic",public_get)
            with self.assertRaises(ValueError): m.fetch_review_packet(p,"f"*64,root/"wrong",api,"synthetic",public_get)
            self.assertEqual(len(calls),6)
            blobs["morph"]=b"wrong"
            with self.assertRaises(ValueError): m.fetch_review_packet(p,pin,root/"bad",api,"synthetic",public_get)
            self.assertFalse((root/"bad").exists())
            self.assertEqual(set(x.name for x in root.iterdir()),{"seed.json","review"})

    def test_role_transfer_chunks_and_reconstruction(self):
        from pathlib import Path
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            p=root/"role.zip"
            p.write_bytes(b"x"*33*1024*1024)
            pin=m.digest(p.read_bytes())
            with patch.object(m.registry,"API_MAX",32*1024*1024):
                rows=m.registration_files(root,p,pin,"api","1","standard")
                self.assertEqual(len(rows),3)
                self.assertEqual(rows,m.registration_files(root,p,pin,"api","1","standard"))
                rows[0][0].write_bytes(b"wrong")
                with self.assertRaises((ValueError,m.registry.BinregError)):
                    m.registration_files(root,p,pin,"api","1","standard")

    def test_registration_readback_exact_all_parts(self):
        from pathlib import Path
        files=[(Path("a"),"a","a"*64,10),(Path("b"),"b","b"*64,20)]
        req={"branch":"asset/test"}
        good=dict(visibility="private",branch=req["branch"],status="REGISTERED",
                  readback=[dict(dest=d,sha256=h,size=n,ok=True) for _,d,h,n in files])
        m.verify_registration(good,files,req)
        for bad in (dict(good,visibility="public"),dict(good,readback=good["readback"][:1]),
                    dict(good,readback=[dict(good["readback"][0],sha256="c"*64),good["readback"][1]])):
            with self.assertRaises(ValueError):m.verify_registration(bad,files,req)

    def test_recover_missing_receipt_only_after_exact_readback(self):
        from pathlib import Path
        import base64, json, tempfile, os
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); p=root/"role.zip"; p.write_bytes(b"verified synthetic package")
            h=m.digest(p.read_bytes()); n=p.stat().st_size
            files=[(p,"assets/candidates/test/role.zip",h,n)]
            req=dict(schema="binreg/1",repo=m.DEST,base="main",branch="asset/test",
                pr=dict(open=False,automerge=False),files=[dict(src=p.name,dest=files[0][1],
                    sha256=h,approval="candidate-private",rights="synthetic")])
            rp=root/"request.json"; rp.write_bytes(m.encoded(req))
            writes=[]; store={}; valid=[True]; tip=["a"*40]; reads=[]
            class FakeGH:
                def __init__(self,repo): self.repo=repo
                def visibility(self): return ("private","main",{})
                def ref_sha(self,ref): return tip[0]
                def call(self,method,path,**kwargs):
                    self.assert_pinned = path.endswith("?ref="+tip[0])
                    if not self.assert_pinned: raise AssertionError("receipt ref not pinned")
                    if not store: return None
                    return {"content":base64.b64encode(next(iter(store.values()))).decode()}
            def readback(gh,revision,entries):
                reads.append(revision)
                return [dict(dest=files[0][1],sha256=h if valid[0] else "0"*64,size=n,ok=valid[0],commit=revision)]
            def commit(gh,branch,parent,path,raw):
                self.assertEqual(parent,tip[0])
                writes.append((branch,path))
                store[path]=raw
                tip[0]="b"*40
                return tip[0]
            before={k:os.environ.get(k) for k in ("GITHUB_TOKEN","GH_TOKEN")}
            with patch.object(m.registry,"GH",FakeGH),patch.object(m.registry,"verify_api",readback),patch.object(m,"write_receipt_at_tip",commit):
                valid[0]=False
                with self.assertRaises(ValueError): m.recover_receipt(root,"synthetic",rp,req,"api",files)
                self.assertEqual(writes,[])
                valid[0]=True
                m.recover_receipt(root,"synthetic",rp,req,"api",files)
                self.assertEqual(len(writes),1)
                self.assertEqual(json.loads(next(iter(store.values())))["files"][0]["sha256"],h)
                m.recover_receipt(root,"synthetic",rp,req,"api",files)
                self.assertEqual(len(writes),1)
            self.assertEqual(reads,["a"*40,"a"*40,"b"*40,"b"*40])
            self.assertEqual({k:os.environ.get(k) for k in before},before)

    def test_chunk_interruption_can_retry_without_final_partial(self):
        from pathlib import Path
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); p=root/"role.zip"
            p.write_bytes(b"x"*33*1024*1024)
            pin=m.digest(p.read_bytes())
            def interrupted(src,out,**kwargs):
                (out/"part-00001.bin").write_bytes(b"partial")
                raise OSError("synthetic interruption")
            with patch.object(m.registry,"API_MAX",32*1024*1024):
                with patch.object(m.registry,"chunk_out",interrupted):
                    with self.assertRaises(OSError):
                        m.registration_files(root,p,pin,"api","1","standard")
                self.assertFalse((root/"chunks-standard").exists())
                self.assertEqual(set(root.iterdir()),{p})
                self.assertEqual(len(m.registration_files(root,p,pin,"api","1","standard")),3)

    def test_receipt_recovery_rejects_readback_from_other_commit(self):
        from pathlib import Path
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            p=root/"role.zip"; p.write_bytes(b"data")
            h=m.digest(p.read_bytes())
            req=dict(schema="binreg/1",repo=m.DEST,base="main",branch="asset/test",
                     pr=dict(open=False,automerge=False),
                     files=[dict(src=p.name,dest="assets/test.zip",sha256=h,approval="candidate-private",rights="synthetic")])
            rp=root/"request.json"; rp.write_bytes(m.encoded(req))
            class FakeGH:
                def __init__(self,repo): pass
                def visibility(self): return ("private","main",{})
                def ref_sha(self,ref): return "a"*40
            rows=[dict(dest="assets/test.zip",sha256=h,size=4,ok=True,commit="b"*40)]
            with patch.object(m.registry,"GH",FakeGH),patch.object(m.registry,"verify_api",return_value=rows),patch.object(m,"write_receipt_at_tip") as writer:
                with self.assertRaisesRegex(ValueError,"readback commit mismatch"):
                    m.recover_receipt(root,"synthetic",rp,req,"api",[(p,"assets/test.zip",h,4)])
                writer.assert_not_called()

    def test_incomplete_transport_recovery_is_bounded_and_exact(self):
        from pathlib import Path
        import tempfile
        import subprocess
        from unittest.mock import patch
        for scenario in ("command", "timeout", "validation", "corruption", "double", "quit"):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as d:
                root=Path(d)
                session=root/"standard-session"
                session.mkdir(mode=0o700)
                (session/"export-returned").write_bytes(b"RETURNED")
                if scenario=="quit":
                    (session/"quit-verified").write_bytes(b"VERIFIED")
                payload=b"verified synthetic incomplete package"
                pin=m.digest(payload)
                contract={"pair_receipt_sha256":"a"*64,"profile_sha256":{"standard":"b"*64}}
                def pack(*args,**kwargs):
                    self.assertEqual(kwargs,{"incomplete":True})
                    args[-1].write_bytes(payload)
                    return pin
                calls=[]
                def register(*args,**kwargs):
                    calls.append((args,kwargs))
                    if len(calls)==1:
                        if scenario=="corruption":
                            args[3].write_bytes(b"corrupt")
                        if scenario=="timeout":
                            raise subprocess.TimeoutExpired("synthetic",1)
                        if scenario=="validation":
                            raise ValueError("validation mismatch")
                        raise m.RegistrationCommandFailed("synthetic failed command")
                    if scenario=="double":
                        raise m.RegistrationCommandFailed("second failure")
                with patch.object(m,"private_contract",return_value=(contract,"synthetic")),patch.object(m.export,"pack_measurement_role",side_effect=pack) as packer,patch.object(m,"register_private_package",side_effect=register):
                    if scenario in ("command","timeout"):
                        m.preserve_incomplete_role(root,{},{},"standard")
                    else:
                        with self.assertRaises(ValueError):
                            m.preserve_incomplete_role(root,{},{},"standard")
                    if scenario=="quit":
                        self.assertEqual(len(calls),0)
                        packer.assert_not_called()
                    else:
                        self.assertEqual(packer.call_count,1)
                        self.assertEqual(len(calls),2 if scenario in ("command","timeout","double") else 1)
                        if len(calls)==2:
                            self.assertEqual(calls[0][0],calls[1][0])
                            self.assertEqual(calls[1][1],{"recovery":True})
                    self.assertFalse((root/"standard-registered").exists())
                    self.assertFalse((root/"candidate-registered").exists())
