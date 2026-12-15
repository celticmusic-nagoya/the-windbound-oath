"""Trusted-main protected environment worker. Candidate; no profile is activated by this file.
Stages have distinct credential scopes. Private diagnostics never enter public stdout.
Only exact reviewed public code and exact pinned private data are accepted.
"""
import contextlib
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import protected_env as p
import twoput as br
from shared_asset_lease import claim_reservation, assert_owned, release
from shared_production_readiness import readiness_issues

PUBLIC_URL = "https://github.com/" + p.PUBLIC + ".git"
VAULT_URL = "https://github.com/" + p.VAULT + ".git"
REGISTRY = p.ROOT / "docs/policy/ENV_PROTECTED_TRANSFER_APPROVALS.json"
OWNER_ID = 315379131
PROFILE_ID = re.compile(r"[a-z0-9][a-z0-9-]{2,63}")
COMMAND = re.compile(r"/two-env-protected-run ([a-z0-9][a-z0-9-]{2,63}) main=([0-9a-f]{40}) reservation=([0-9a-f]{40})")
SCRIPT_PATHS = {
    "cliff-inventory": "tools/env_actions/protected_env_native.py",
    "village-hollow": "tools/map_blender/lind/rilde/c6h_f01_hollow.py",
    "forest-contact": "tools/moss/leaf/leaf557_petiole.py",
}
ACTIVE = ("queued","in_progress","waiting","requested","pending")

def read_json(path):
    return json.loads(path.read_text())

def write_json(path, data):
    with path.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)

def need(ok, name):
    p.need(ok,name)

def event_request(event, attempt, revision, now):
    c=event.get("comment",{}); issue=event.get("issue",{})
    match=COMMAND.fullmatch(c.get("body",""))
    need(event.get("action")=="created" and event.get("repository",{}).get("full_name")==p.PUBLIC
         and event.get("repository",{}).get("id")==1408120919 and issue.get("number") in p.OWNERS
         and issue.get("state")=="open" and isinstance(issue.get("pull_request"),dict)
         and event.get("sender",{}).get("id")==OWNER_ID and c.get("user",{}).get("id")==OWNER_ID
         and c.get("author_association")=="OWNER" and type(c.get("id")) is int and c["id"]>0
         and c.get("created_at")==c.get("updated_at") and attempt=="1" and match is not None,
         "EVENT_IDENTITY")
    from datetime import datetime
    age=now-datetime.fromisoformat(c["created_at"].replace("Z","+00:00")).timestamp()
    need(0<=age<=600 and match[2]==revision,"EVENT_FRESHNESS_REVISION")
    return dict(profile_id=match[1],revision=match[2],reservation=match[3],owner_pr=issue["number"],comment_id=c["id"])

def registry_entry(registry,q):
    need(registry.get("schema")=="two-env-protected-transfer/1" and registry.get("live_enabled") is True,
         "LIVE_DISABLED")
    matches=[a for a in registry.get("approvals",[]) if a.get("profile_id")==q["profile_id"]]
    need(len(matches)==1,"PROFILE_NOT_ALLOWLISTED")
    a=matches[0]
    need(a.get("owner_pr")==q["owner_pr"] and a.get("enabled") is True
         and a.get("independent_review") is True and a.get("writer_migrated") is True
         and a.get("activation_review_ref","").startswith("https://github.com/") and p.HEX40.fullmatch(a.get("owner_head",""))
         and p.HEX40.fullmatch(a.get("profile_commit","")) and p.HEX40.fullmatch(a.get("profile_blob",""))
         and p.HEX64.fullmatch(a.get("profile_sha256","")) and p.HEX40.fullmatch(a.get("script_blob","")),
         "REVIEW_OR_PIN_MISSING")
    need(a.get("operation") in SCRIPT_PATHS and a.get("script_path")==SCRIPT_PATHS[a["operation"]],
         "OPERATION_NOT_REVIEWED")
    need({"village-hollow":364,"forest-contact":482,"cliff-inventory":421}[a["operation"]]==q["owner_pr"],"OPERATION_OWNER_SCOPE")
    need(a.get("workflow_path")==".github/workflows/two-env-protected-transport.yml","WORKFLOW_SCOPE")
    need(a.get("asset_id") in ("LIND-CLIFF","LIND-HOME","LIND-BUILD","LIND-WORLD"),"ASSET_SCOPE")
    need(isinstance(a.get("writer_paths"),list) and a["writer_paths"],"WRITER_INVENTORY")
    if a["operation"] == "cliff-inventory":
        need(a["asset_id"] == "LIND-CLIFF", "INVENTORY_OWNER_SCOPE")
        need(a.get("readiness_request", {}).get("dependency_hashes") == {},
             "INVENTORY_DEPENDENCY_TRANSFER")
    return a

def check_main_and_owner(gh,a,q):
    need(gh.ref_sha("main")==q["revision"],"MAIN_MOVED")
    pr=gh.call("GET","pulls/"+str(q["owner_pr"]))
    need(pr.get("state")=="open" and pr["head"]["sha"]==a["owner_head"]
         and pr["head"]["repo"]["full_name"]==p.PUBLIC and pr["head"]["ref"]==a["owner_branch"],
         "OWNER_MOVED")

def check_live_comment(gh,event,q):
    c=gh.call("GET","issues/comments/"+str(q["comment_id"]))
    e=event["comment"]
    need(all(c.get(k)==e.get(k) for k in ("id","body","created_at","updated_at","author_association"))
         and c.get("user",{}).get("id")==OWNER_ID and c.get("issue_url")==
         "https://api.github.com/repos/"+p.PUBLIC+"/issues/"+str(q["owner_pr"]),"COMMENT_CHANGED")

def check_no_active_writers(gh,a,current_run):
    # Query each reviewed writer workflow, all live statuses, strict count/coverage.
    for path in a["writer_paths"]:
        need(isinstance(path,str) and path.startswith(".github/workflows/") and
             p.safe_path(path.removeprefix(".github/workflows/")),"WRITER_PATH")
        workflow=Path(path).name
        for status in ACTIVE:
            result=gh.call("GET","actions/workflows/"+workflow+"/runs?status="+status+"&per_page=100")
            n=result.get("total_count"); rows=result.get("workflow_runs")
            need(type(n) is int and 0<=n<=100 and isinstance(rows,list) and len(rows)==n,"INCOMPLETE_WRITER_INVENTORY")
            need(all(type(x.get("id")) is int and x.get("status")==status for x in rows),"WRITER_RESPONSE")
            need(not any(x["id"]!=current_run for x in rows),"ACTIVE_WRITER")

@contextlib.contextmanager
def git_auth(repo,token):
    """Only the caller stage receives this token. No auth file or token in argv."""
    need(bool(token),"EXISTING_CREDENTIAL_UNAVAILABLE")
    changes={
        "ENV_STAGE_GIT_TOKEN":token,
        "GIT_CONFIG_COUNT":"3",
        "GIT_CONFIG_KEY_0":"credential.helper","GIT_CONFIG_VALUE_0":"",
        "GIT_CONFIG_KEY_1":"credential.useHttpPath","GIT_CONFIG_VALUE_1":"true",
        "GIT_CONFIG_KEY_2":"credential.https://github.com/"+repo+".git.helper",
        "GIT_CONFIG_VALUE_2":'!f() { if [ "$1" = get ]; then printf "username=x-access-token\\npassword=%s\\n" "$ENV_STAGE_GIT_TOKEN"; fi; }; f',
        "GIT_TERMINAL_PROMPT":"0","GIT_ALLOW_PROTOCOL":"https",
    }
    old={k:os.environ.get(k) for k in changes}
    os.environ.update(changes)
    try:yield
    finally:
        for k,v in old.items():
            if v is None:os.environ.pop(k,None)
            else:os.environ[k]=v

def fetch_commit(repo,remote,commit):
    need(p.HEX40.fullmatch(commit),"COMMIT_PIN")
    p.git(repo,"fetch","-q","--depth=1","--filter=blob:none",remote,commit)
    need(p.git(repo,"cat-file","-t",commit).strip()==b"commit","COMMIT_MISSING")

def setup_repo(path,url):
    path.mkdir(mode=0o700)
    p.git(path,"init","-q")
    p.git(path,"remote","add","origin",url)

def pinned_main(q):
    need(os.environ.get("GITHUB_EVENT_NAME")=="issue_comment" and
         os.environ.get("GITHUB_REF")=="refs/heads/main" and
         os.environ.get("GITHUB_SHA")==q["revision"] and
         os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted" and
         os.environ.get("GITHUB_REPOSITORY")==p.PUBLIC and
         p.git(p.ROOT,"rev-parse","HEAD").decode().strip()==q["revision"],"NOT_TRUSTED_MAIN")

def prepare(root):
    event=read_json(Path(os.environ["GITHUB_EVENT_PATH"]))
    q=event_request(event,os.environ["GITHUB_RUN_ATTEMPT"],os.environ["GITHUB_SHA"],time.time())
    pinned_main(q)
    a=registry_entry(read_json(REGISTRY),q)
    gh=br.GH(p.PUBLIC)
    check_main_and_owner(gh,a,q);check_live_comment(gh,event,q)
    check_no_active_writers(gh,a,int(os.environ["GITHUB_RUN_ID"]))
    # Existing owner-confirmed readiness handoff is checked, never synthesized from the request.
    req=a.get("readiness_request",{}); handoff=a.get("readiness_handoff")
    need(req.get("asset_id")==a["asset_id"] and req.get("head_sha")==a["owner_head"]
         and req.get("branch")==a["owner_branch"] and req.get("workflow_path")==a["workflow_path"]
         and not readiness_issues(req,handoff,a["writer_paths"]),"OWNER_READINESS_BLOCKED")
    root.mkdir(mode=0o700)
    for name in ("work","out","logs","home"):
        (root/name).mkdir(mode=0o700)
    # Only explicitly reviewed blob from the pinned owner revision; never checkout its workflow.
    with git_auth(p.PUBLIC,os.environ.get("GH_TOKEN")):
        script_revision = q["revision"] if a["operation"] == "cliff-inventory" else a["owner_head"]
        if a["operation"] != "cliff-inventory":
            fetch_commit(p.ROOT,"origin",script_revision)
        data=p.git(p.ROOT,"show",script_revision+":"+a["script_path"])
        need(len(data)<=1048576 and br.bytes_digests(data)[2]==a["script_blob"],"SCRIPT_PIN")
        (root/"work/operation.py").write_bytes(data)
        check_main_and_owner(gh,a,q)
        check_no_active_writers(gh,a,int(os.environ["GITHUB_RUN_ID"]))
        claimed=claim_reservation(PUBLIC_URL,a["asset_id"],q["reservation"],a["owner_head"])
    write_json(root/"state.json",{"request":q,"reviewed":a,"claim":claimed})

def state(root):
    s=read_json(root/"state.json");q=s["request"];pinned_main(q)
    a=registry_entry(read_json(REGISTRY),q)
    need(s["reviewed"]==a and p.HEX40.fullmatch(s["claim"]),"STATE_DRIFT")
    need(p.digest(root/"work/operation.py")[2]==a["script_blob"],"LOCAL_SCRIPT_DRIFT")
    return s,a,q

def restore_private(root):
    s,a,q=state(root)
    token=os.environ.get("TWO_CHECKPOINT_TOKEN")
    need(bool(token),"EXISTING_CREDENTIAL_UNAVAILABLE")
    # Private visibility is checked before any access. Never fall back to assumed private visibility.
    gh=br.GH(p.VAULT);gh.token=token
    need(gh.visibility()[0]=="private","VAULT_NOT_PRIVATE")
    repo=root/"vault";setup_repo(repo,VAULT_URL)
    with git_auth(p.VAULT,token):
        fetch_commit(repo,"origin",a["profile_commit"])
        profile_path="production/route-profiles/"+q["profile_id"]+".json"
        raw_path=root/"profile.json"
        p.restore(repo,a["profile_commit"],profile_path,a["profile_blob"],a["profile_sha256"],raw_path)
        profile=p.bind_profile(raw_path.read_bytes(),a,a["script_blob"])
        src=profile["source"]
        need(a["readiness_request"]["source_sha256"]==src.get("native_sha256",src["sha256"]),"READINESS_SOURCE_DRIFT")
        fetch_commit(repo,"origin",src["commit"])
        raw=root/"work"/("source.zip" if src.get("member") else "source.blend")
        p.restore(repo,src["commit"],src["path"],src["blob"],src["sha256"],raw)
        if src.get("member"):
            p.extract_native(raw,src["member"],src["native_sha256"],root/"work/source.blend")
        # Only explicit pinned dependencies; paths relative to isolated native working directory.
        for dep in profile.get("dependencies",[]):
            target=dep["target"]
            need(p.safe_path(target) and target.startswith("dependencies/"),"DEPENDENCY_TARGET")
            dest=root/"work"/target;dest.parent.mkdir(parents=True,exist_ok=True)
            fetch_commit(repo,"origin",dep["commit"])
            p.restore(repo,dep["commit"],dep["path"],dep["blob"],dep["sha256"],dest)
        expected={d["target"]:d["sha256"] for d in profile.get("dependencies",[])}
        need(len(expected)==len(profile.get("dependencies",[])) and expected==a["readiness_request"]["dependency_hashes"],"DEPENDENCY_SCOPE_DRIFT")
        write_json(root/"work/dependencies.json",expected)
    need(p.digest(root/"work/source.blend")[1]==a["readiness_request"]["source_sha256"],"NATIVE_SHA")

def cliff_inventory(root, profile, reviewed, run, run_id):
    source = root / "work/source.blend"
    checker = root / "work/operation.py"
    output = root / "out"
    before = p.digest(source)
    need(before[1] == profile["source"]["sha256"] == reviewed["readiness_request"]["source_sha256"],
         "INVENTORY_SOURCE_DRIFT")
    need(p.digest(checker)[2] == reviewed["script_blob"], "INVENTORY_CHECKER_DRIFT")
    need(not any(output.iterdir()), "INVENTORY_OUTPUT_EXISTS")
    report_path = output / "inventory.json"
    run([source, "--python", checker, "--", "inventory", report_path, before[1]], "inventory")
    need(p.digest(source) == before, "SOURCE_CHANGED")
    report = read_json(report_path)
    need(report.get("status") == "INVENTORY_ONLY_NOT_PREFLIGHT"
         and report.get("source_sha256") == before[1] and report.get("blender") == "5.3.0"
         and isinstance(report.get("holds"), list), "INVENTORY_REPORT_INVALID")
    write_json(output / "milestone.json", {"state": "INVENTORY_ONLY_NOT_PREFLIGHT",
               "source_sha256": before[1], "run_id": run_id})
    need({item.name for item in output.iterdir()} == expected_outputs("cliff-inventory"),
         "OUTPUT_ALLOWLIST")


def native(root,blender):
    s,a,q=state(root)
    profile=p.bind_profile((root/"profile.json").read_bytes(),a,a["script_blob"])
    need(not any(os.environ.get(k) for k in ("GH_TOKEN","GITHUB_TOKEN","TWO_CHECKPOINT_TOKEN","ENV_STAGE_GIT_TOKEN")),"NATIVE_CREDENTIAL_PRESENT")
    source=root/"work/source.blend";out=root/"out";before=p.digest(source)
    qa_contract=profile.get("geometry_qa")
    # Root filesystem is not a sandbox against malicious code. Only independently reviewed scripts
    # are allowed; Blender auto-execution disabled, isolated HOME, clean environment and no network.
    clean={"HOME":str(root/"home"),"PATH":"/usr/bin:/bin","LANG":"C.UTF-8",
           "TMPDIR":str(root/"work"),"PYTHONNOUSERSITE":"1"}
    def run(args,label):
        with (root/"logs"/(label+".txt")).open("xb") as log:
            cmd=["sudo","unshare","--net","--","setpriv","--reuid",str(os.getuid()),
                 "--regid",str(os.getgid()),"--clear-groups","env","-i"]+[k+"="+v for k,v in clean.items()]
            cmd += [str(blender),"-b","--factory-startup","--disable-autoexec","--python-exit-code","1"]+[str(x) for x in args]
            result=subprocess.run(cmd,stdout=log,stderr=log,env=clean,timeout=1800)
        need(result.returncode==0,"NATIVE_STAGE_FAILED")
    if a["operation"] == "cliff-inventory":
        cliff_inventory(root, profile, a, run, os.environ["GITHUB_RUN_ID"])
        return
    need(type(qa_contract) is dict,"GEOMETRY_QA_CONTRACT_MISSING")
    contract_path=root/"work/geometry-qa.json";write_json(contract_path,qa_contract)
    checker=p.ROOT/"tools/env_actions/protected_env_native.py"
    geometry=p.ROOT/"tools/env_actions/protected_env_geometry_qa.py"
    run([source,"--python",checker,"--","preflight",out/"preflight.json",root/"work"],"preflight")
    if a["operation"]=="forest-contact":
        # The pinned owner script is provenance only: do NOT rerun its mesh edit.
        run([source,"--python",geometry,"--","forest",contract_path,out/"contact.json"],"contact")
        need(p.digest(source)==before,"SOURCE_CHANGED")
        report=read_json(out/"contact.json")
        need(report.get("state") in ("HOLD","SURFACE_CONTACT_OBSERVED"),"FOREST_REPORT_INVALID")
        write_json(out/"milestone.json",{"state":"READ_ONLY_SURFACE_QA","source_sha256":before[1],
            "contact":report["state"],"containment":"NOT_RUN","G2":"NOT_RUN","LOD":"NOT_RUN",
            "run_id":os.environ["GITHUB_RUN_ID"]})
        return
    # Snapshot and render from independent fresh opens, never mutate the source.
    run([source,"--python",geometry,"--","village-snapshot",contract_path,out/"before.json"],"before")
    run([source,"--python",geometry,"--","village-render",contract_path,out,"before"],"before-render")
    run([source,"--python",root/"work/operation.py","--",out/"candidate.blend",out/"production.json"],"operation")
    run([out/"candidate.blend","--python",checker,"--","reopen",out/"reopen.json",root/"work"],"reopen")
    need(p.digest(source)==before and p.digest(out/"candidate.blend")[1]!=before[1],"NATIVE_DELTA")
    prod=read_json(out/"production.json")
    need(prod.get("peaceful_twin_unchanged") is True and prod.get("other_objects_changed")==[]
         and prod.get("lid_faces_remaining")==0 and prod.get("interior_probe_floor_hits",0)>0,"C6H_LOCAL_QA")
    run([out/"candidate.blend","--python",geometry,"--","village-snapshot",contract_path,out/"after.json"],"after")
    run([out/"candidate.blend","--python",geometry,"--","village-compare",contract_path,out/"comparison.json",
         out/"before.json",out/"after.json"],"compare")
    run([out/"candidate.blend","--python",geometry,"--","village-render",contract_path,out,"after"],"after-render")
    comparison=read_json(out/"comparison.json")
    need(p.digest(source)==before,"SOURCE_CHANGED")
    write_json(out/"milestone.json",{"state":"NATIVE_CANDIDATE_ONLY","source_sha256":before[1],
        "native_reopen":"PASS","local_hollow_qa":comparison["state"],"full_scene_g2_g4":"NOT_RUN",
        "run_id":os.environ["GITHUB_RUN_ID"],"reviewed_script_blob":a["script_blob"]})
    need(comparison["state"]=="LOCAL_HOLLOW_QA_PASS","INDEPENDENT_METHOD_HOLLOW_HOLD")

def fence(root,finish=False):
    s,a,q=state(root);gh=br.GH(p.PUBLIC)
    check_main_and_owner(gh,a,q)
    with git_auth(p.PUBLIC,os.environ.get("GH_TOKEN")):
        assert_owned(PUBLIC_URL,a["asset_id"],s["claim"])
        if finish:
            receipt=read_json(root/"preserved.json")
            need(receipt.get("readback") is True and receipt.get("run")==os.environ["GITHUB_RUN_ID"],"PRIVATE_PRESERVATION_UNCONFIRMED")
            release(PUBLIC_URL,a["asset_id"],s["claim"])

def expected_outputs(operation):
    if operation == "cliff-inventory":
        return {"inventory.json", "milestone.json"}
    if operation=="forest-contact":
        return {"preflight.json","contact.json","milestone.json"}
    need(operation=="village-hollow","OUTPUT_OPERATION")
    return {"candidate.blend","preflight.json","production.json","reopen.json","milestone.json",
            "before.json","after.json","comparison.json"} | {
            f"{label}_{phase}_{i}.png" for label in ("before","after")
            for phase in ("peaceful","aftermath") for i in range(2)}

def preserve(root, failure=False):
    s,a,q=state(root)
    profile=p.bind_profile((root/"profile.json").read_bytes(),a,a["script_blob"])
    token=os.environ.get("TWO_CHECKPOINT_TOKEN")
    need(bool(token),"EXISTING_CREDENTIAL_UNAVAILABLE")
    gh=br.GH(p.VAULT);gh.token=token
    need(gh.visibility()[0]=="private","VAULT_NOT_PRIVATE")
    out=root/"out";run=os.environ["GITHUB_RUN_ID"]
    if failure:
        # Preserve bounded private diagnostics and recoverable, format-valid outputs.
        # The claim remains held; this does not certify a production milestone.
        dest=root/"failure";dest.mkdir(mode=0o700)
        import shutil
        for folder in (root/"logs",out):
            for f in folder.iterdir():
                if (f.is_file() and not f.is_symlink() and p.safe_path(f.name)
                    and f.suffix in (".txt",".json",".blend",".png") and 0<f.stat().st_size<=p.MAX
                    and not br.deep_check(f) and not br.secret_scan(f)):
                    target=dest/("log-"+f.name if folder.name=="logs" else f.name)
                    shutil.copyfile(f,target)
        write_json(dest/"failure.json",{"state":"FAILED_PRIVATE_EVIDENCE_ONLY","run_id":run,"lease_retained":True})
        out=dest
    else:
        names={f.name for f in out.iterdir()}
        expected=expected_outputs(a["operation"])
        need(names==expected,"OUTPUT_ALLOWLIST")
    req=p.private_request(profile,out,run,require_native=not failure and a["operation"]=="village-hollow",failure=failure)
    # Only new run-specific paths on the existing private work branch. Never replace prior bytes.
    tip=gh.ref_sha(req["branch"])
    need(bool(tip),"DEST_BRANCH_MISSING")
    tree=gh.call("GET","git/commits/"+tip)["tree"]["sha"]
    cache={}
    need(all(gh.tree_entry_sha(tree,f["dest"],cache) is None for f in req["files"]),"DEST_EXISTS")
    rid,rpath=br.receipt_path(req)
    need(gh.tree_entry_sha(tree,rpath,cache) is None,"RECEIPT_EXISTS")
    receipt=br.make_receipt(req,rid,"git",p.VAULT,"private")
    items=[(f["dest"],f["src"]) for f in req["files"]]
    items.append((rpath,(json.dumps(receipt,indent=1)+"\n").encode()))
    with git_auth(p.VAULT,token):
        commit,parent=br.commit_items(gh,"git","main",req["branch"],items,"TWO protected environment candidate",remote=VAULT_URL,log=lambda *_:None)
        need(bool(commit),"PRIVATE_COMMIT_MISSING")
        # Fetch exact resulting commit and verify every byte and receipt.
        repo=root/"vault";fetch_commit(repo,"origin",commit)
        for f in req["files"]:
            data=p.git(repo,"show",commit+":"+f["dest"])
            need(br.bytes_digests(data)==(f["size"],f["sha256"],f["git_blob"]),"PRIVATE_READBACK")
        need(json.loads(p.git(repo,"show",commit+":"+rpath))==receipt,"PRIVATE_RECEIPT_READBACK")
    write_json(root/("failure-preserved.json" if failure else "preserved.json"),{"readback":True,"run":run,"commit":commit,"receipt":rpath})

def selftest():
    import copy
    from datetime import datetime,timezone
    now=datetime(2026,12,5,tzinfo=timezone.utc).timestamp()
    stamp="2026-12-05T00:00:00Z"
    e={"action":"created","repository":{"full_name":p.PUBLIC,"id":1408120919},
       "issue":{"number":364,"state":"open","pull_request":{}},"sender":{"id":OWNER_ID},
       "comment":{"id":1,"user":{"id":OWNER_ID},"author_association":"OWNER","created_at":stamp,
                  "updated_at":stamp,"body":"/two-env-protected-run village-test main="+"a"*40+" reservation="+"b"*40}}
    q=event_request(e,"1","a"*40,now)
    assert q["owner_pr"]==364
    count=1
    def reject(fn):
        nonlocal count
        try:fn()
        except (ValueError,KeyError,TypeError):count+=1
        else:raise AssertionError("unsafe request accepted")
    reject(lambda:event_request(e,"2","a"*40,now))
    reject(lambda:event_request(e,"1","c"*40,now))
    reject(lambda:event_request(e,"1","a"*40,now+601))
    for field,value in (("sender",{"id":1}),("issue",{"number":427,"state":"open","pull_request":{}})):
        x=copy.deepcopy(e);x[field]=value
        reject(lambda x=x:event_request(x,"1","a"*40,now))
    x=copy.deepcopy(e);x["comment"]["body"]+="\nanything"
    reject(lambda:event_request(x,"1","a"*40,now))
    reject(lambda:registry_entry(read_json(REGISTRY),q))
    # A valid shape is not sufficient without the separate review and writer flags.
    a={"profile_id":"village-test","owner_pr":364,"enabled":True,"independent_review":True,
       "writer_migrated":True,"activation_review_ref":"https://github.com/example/review",
       "owner_head":"a"*40,"profile_commit":"b"*40,"profile_blob":"c"*40,"profile_sha256":"d"*64,
       "script_blob":"e"*40,"operation":"village-hollow","script_path":SCRIPT_PATHS["village-hollow"],
       "workflow_path":".github/workflows/two-env-protected-transport.yml","asset_id":"LIND-BUILD",
       "writer_paths":[".github/workflows/two-env-protected-transport.yml"]}
    reg={"schema":"two-env-protected-transfer/1","live_enabled":True,"approvals":[a]}
    assert registry_entry(reg,q)==a;count+=1
    for k in ("enabled","independent_review","writer_migrated"):
        x=copy.deepcopy(reg);x["approvals"][0][k]=False
        reject(lambda x=x:registry_entry(x,q))
    x=copy.deepcopy(reg);x["approvals"][0]["script_path"]="unreviewed.py"
    reject(lambda:registry_entry(x,q))
    assert len(expected_outputs("village-hollow"))==16;count+=1
    assert expected_outputs("forest-contact")=={"preflight.json","contact.json","milestone.json"};count+=1
    x=copy.deepcopy(reg);x["approvals"][0].update(operation="forest-contact",script_path=SCRIPT_PATHS["forest-contact"])
    reject(lambda:registry_entry(x,q))
    cliff_request = dict(q, owner_pr=421)
    cliff = dict(a, operation="cliff-inventory", owner_pr=421, asset_id="LIND-CLIFF",
                 script_path=SCRIPT_PATHS["cliff-inventory"], readiness_request={"dependency_hashes": {}})
    assert registry_entry(dict(reg, approvals=[cliff]), cliff_request) == cliff;count+=1
    for wrong in (dict(cliff, asset_id="LIND-BUILD"), dict(cliff, script_path=a["script_path"]),
                  dict(cliff, readiness_request={"dependency_hashes": {"external": "x"}})):
        reject(lambda wrong=wrong:registry_entry(dict(reg, approvals=[wrong]), cliff_request))
    reject(lambda:registry_entry(dict(reg, approvals=[cliff]), q))
    cliff.update(approval_ref="https://github.com/example/review",
                 dest_branch="fixture/outputs", dest_prefix="production/fixture/outputs")
    profile = {key: cliff[key] for key in ("owner_pr", "asset_id", "owner_head", "operation", "approval_ref")}
    profile["source"] = {"repo": p.VAULT, "commit": "a"*40, "blob": "b"*40,
                         "path": "production/fixture.blend", "sha256": "c"*64}
    profile["outputs"] = {"repo": p.VAULT, "public_artifact": False,
                          "branch": cliff["dest_branch"], "prefix": cliff["dest_prefix"]}
    assert p.validate_profile(profile, cliff) == profile;count+=1
    reject(lambda:p.validate_profile(dict(profile, dependencies=[{}]), cliff))
    reject(lambda:p.validate_profile(dict(profile, source=dict(profile["source"], path="production/fixture.zip")), cliff))
    assert expected_outputs("cliff-inventory") == {"inventory.json", "milestone.json"};count+=1
    print("PROTECTED_WORKER_GATE_SELFTEST_PASS",count)

def main():
    if sys.argv[1:]==["selftest"]:selftest();return
    stage=sys.argv[1];root=Path(sys.argv[2]).resolve()
    need(root.parent==Path(os.environ["RUNNER_TEMP"]).resolve() and root.name=="two-env-private","STAGING_SCOPE")
    actions={"prepare":prepare,"restore":restore_private,"native":lambda root:native(root,Path(sys.argv[3])),
             "fence":fence,"preserve":preserve,"preserve-failure":lambda root:preserve(root,True),"finish":lambda root:fence(root,True)}
    try:
        actions[stage](root)
    except Exception:
        # Public Actions logs intentionally contain only a fixed stage code.
        # Do not print private exceptions, paths, script stdout or credentials.
        print("PROTECTED_STAGE_BLOCKED",stage,flush=True)
        sys.exit(1)
    print("PROTECTED_STAGE_PASS",stage,flush=True)

if __name__=="__main__":main()
