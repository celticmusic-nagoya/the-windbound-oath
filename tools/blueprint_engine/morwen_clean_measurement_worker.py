"""Candidate bridge for the existing protected Morwen workflow.

No public native files or secrets, no new controller. Separate authorized input,
token-free GUI and private registration steps. A reviewed private contract is
mandatory; its exact SHA256 is bound by the separately approved merge message.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import tempfile
import io
import zipfile

from binary_registry import twoput as registry
from blueprint_engine import morwen_body_source_pair as pair
from blueprint_engine import morwen_clean_measurement_export as export
from production_qa import morwen_public_recovery_clean_package as native
# Reuse the pinned transport, not the historical source-specific CLI module.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"private-preservation"))
from release_transport import request

REPO = "celticmusic-nagoya/the-windbound-oath"
DEST = REPO + "-handoff"
BASE = "https://api.github.com/repos/" + DEST
PREFIX = "[MORWEN-CLEAN-MEASUREMENT]"
CONTRACT_PATH = "reference/production/morwen-clean-measurement-contract.json"
CONTRACT_BRANCH = "candidate/morwen-measurement-contract-20261202"
ROLES = ("standard", "candidate")
GIT_ARCHIVE_ROOT = "reference/production/morwen-clean-measurement-c71/native-checkpoints"
GIT_ARCHIVE_PART_SIZE = 512 * 1024

def need(ok, why):
    if not ok:
        raise ValueError(why)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def sha(value, length=64):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{%d}" % length, value) is not None

def encoded(value):
    return json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode()

def write_new(path, raw):
    with Path(path).open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    need(Path(path).read_bytes() == raw, "local readback")

def admission(e, event):
    need(e.get("GITHUB_REPOSITORY") == REPO and e.get("GITHUB_EVENT_NAME") == "push"
         and e.get("GITHUB_REF") == "refs/heads/main" and e.get("GITHUB_ACTOR_ID") == "315379131"
         and e.get("GITHUB_RUN_ATTEMPT") == "1" and e.get("MORWEN_PRIVATE_TRANSFER_APPROVED") == "true"
         and e.get("RUNNER_ENVIRONMENT") == "github-hosted" and e.get("RUNNER_OS") == "macOS"
         and re.fullmatch("[1-9][0-9]{0,19}", e.get("GITHUB_RUN_ID","")), "protected admission")
    rev = e.get("GITHUB_SHA")
    before = event.get("before")
    need(event.get("repository",{}).get("private") is False
         and event["repository"].get("full_name") == REPO and event.get("ref") == "refs/heads/main"
         and all(event.get(k) is False for k in ("deleted","created","forced"))
         and sha(rev,40) and sha(before,40) and before != rev and before != "0"*40
         and event.get("after") == rev == event.get("head_commit",{}).get("id"), "event binding")
    first = event["head_commit"]["message"].splitlines()[0]
    m = re.fullmatch(re.escape(PREFIX) + r" ([0-9a-f]{64})", first)
    need(m is not None, "exact reviewed contract pin required")
    return m.group(1)

def private_repo(api, token):
    info = api(token,"GET",BASE)
    need(info.get("id") == 1420925740 and info.get("private") is True
         and info.get("full_name") == DEST, "private destination identity")

def contract_schema(c):
    need(set(c) - {"git_archives"} == {"schema","review_state","archives","pair_receipt_sha256","profiles","profile_sha256"}
         and c["schema"] == "two.morwen.measurement.contract.v1"
         and c["review_state"] == "INDEPENDENTLY_REVIEWED_PRIVATE_MEASUREMENT_INPUTS"
         and sha(c["pair_receipt_sha256"]), "reviewed contract schema")
    need(set(c["archives"]) == {"standard","morph"} and set(c["profiles"]) == set(c["profile_sha256"]) == set(ROLES),
         "both archive and profile roles required")
    for role, a in c["archives"].items():
        need(set(a) == {"sha256","size","run_id","revision","release_id","asset_id"}
             and sha(a["sha256"]) and sha(a["revision"],40)
             and isinstance(a["run_id"],str) and re.fullmatch("[1-9][0-9]{0,19}",a["run_id"])
             and type(a["size"]) is int and 0 < a["size"] <= native.CAP
             and all(type(a[k]) is int and a[k]>0 for k in ("release_id","asset_id")), "archive pin")
    a,b = c["archives"]["standard"],c["archives"]["morph"]
    need(all(a[k]!=b[k] for k in ("sha256","run_id","release_id","asset_id")), "distinct archives")
    for role in ROLES:
        need(sha(c["profile_sha256"][role]) and digest(encoded(c["profiles"][role])) == c["profile_sha256"][role],
             "reviewed profile pin")
    if "git_archives" in c:
        validate_git_locator(c["git_archives"])
    return c


def validate_git_locator(git):
    need(isinstance(git, dict) and set(git) == {"commit", "manifest_sha256"}
         and sha(git["commit"], 40), "immutable private Git archive locator")
    manifests = git["manifest_sha256"]
    need(isinstance(manifests, dict) and set(manifests) == set(ROLES)
         and all(sha(pin) for pin in manifests.values()), "Git archive manifest pins")

def fetch_contract(api, token, pin):
    private_repo(api,token)
    ref=api(token,"GET",BASE+"/git/ref/heads/"+CONTRACT_BRANCH)
    revision=ref.get("object",{}).get("sha")
    need(ref.get("ref")=="refs/heads/"+CONTRACT_BRANCH and ref.get("object",{}).get("type")=="commit"
         and sha(revision,40),"private review branch ref")
    obj=api(token,"GET",BASE+"/contents/"+CONTRACT_PATH+"?ref="+revision)
    need(obj.get("type")=="file" and obj.get("encoding")=="base64" and obj.get("size",0)<=65536,
         "private contract file")
    raw=base64.b64decode(obj["content"])
    need(0<len(raw)==obj["size"]<=65536 and digest(raw)==pin,"approved contract digest mismatch")
    private_repo(api,token)
    c=contract_schema(native.unique_json(raw))
    need(raw==encoded(c),"contract must use canonical JSON encoding")
    return c

def download_archive(api,token,role,a):
    private_repo(api,token)
    kind,name=("standard","Morwen-clean-standard-native.zip") if role=="standard" else ("body","Morwen-clean-body-native.zip")
    tag="morwen-clean-"+kind+"-native-run-"+a["run_id"]
    release=api(token,"GET",BASE+"/releases/tags/"+tag)
    assets=release.get("assets",[])
    need(release.get("id")==a["release_id"] and release.get("tag_name")==tag
         and release.get("draft") is False and release.get("prerelease") is True
         and len(assets)==1,"archive release identity")
    x=assets[0]
    need(x.get("id")==a["asset_id"] and x.get("name")==name and x.get("state")=="uploaded"
         and x.get("size")==a["size"] and x.get("digest")=="sha256:"+a["sha256"],"archive metadata")
    raw=api(token,"GET",BASE+"/releases/assets/"+str(a["asset_id"]),binary=True,limit=a["size"])
    need(len(raw)==a["size"] and digest(raw)==a["sha256"],"archive bytes")
    return raw

def download_git_archive(api, token, role, archive, locator):
    """Restore exact Release bytes from a reviewed immutable private Git copy."""
    private_repo(api, token)
    folder = {"standard": "standard", "morph": "candidate"}[role]
    prefix = f"{BASE}/contents/{GIT_ARCHIVE_ROOT}/{folder}"
    commit = locator["commit"]

    def fetch_file(name, cap):
        obj = api(token, "GET", f"{prefix}/{name}?ref={commit}", limit=2 * cap + 4096)
        need(obj.get("type") == "file" and obj.get("encoding") == "base64"
             and type(obj.get("size")) is int and 0 < obj["size"] <= cap,
             "private Git archive entry")
        raw = base64.b64decode("".join(obj["content"].split()), validate=True)
        need(len(raw) == obj["size"], "private Git archive entry size")
        return raw

    raw = fetch_file("chunks.json", 65536)
    need(digest(raw) == locator["manifest_sha256"][folder], "Git archive manifest SHA-256")
    manifest = native.unique_json(raw)
    final = manifest["final"]
    count = (archive["size"] + GIT_ARCHIVE_PART_SIZE - 1) // GIT_ARCHIVE_PART_SIZE
    parts = manifest["parts"]
    need(manifest.get("schema") == registry.SCHEMA and manifest.get("kind") == "chunked"
         and manifest.get("encoding") == "raw" and final["size"] == archive["size"]
         and final["sha256"] == archive["sha256"] and len(parts) == count, "Git archive manifest binding")
    with tempfile.TemporaryDirectory(prefix="morwen-private-archive-") as scratch:
        work = Path(scratch)
        write_new(work / "chunks.json", raw)
        for index, part in enumerate(parts, 1):
            name = f"part-{index:05d}.bin"
            size = min(GIT_ARCHIVE_PART_SIZE, archive["size"] - (index - 1) * GIT_ARCHIVE_PART_SIZE)
            need(part["n"] == index and part["file"] == name and part["size"] == size
                 and sha(part["sha256"]), "Git archive part order or size")
            data = fetch_file(name, size)
            need(len(data) == size and digest(data) == part["sha256"], "Git archive part SHA-256")
            write_new(work / name, data)
        restored = work / "archive.zip"
        registry.chunk_in(work, restored)
        data = native.read_regular(restored, native.CAP)
    need(len(data) == archive["size"] and digest(data) == archive["sha256"], "restored archive SHA-256")
    return data


def validate_source_run(role, archive, run, jobs):
    """Read-only provenance check, not launch eligibility or writer authority.

    Select the source run from the immutable archive pin, never a historical
    run number or the latest run. The standard may have been preserved before
    later morphology failed. A successful step is not proof of archive bytes.
    """
    need(role in ("standard", "morph"), "source role")
    run_id = archive["run_id"]
    need(isinstance(run_id, str) and re.fullmatch(r"[1-9][0-9]{0,19}", run_id)
         and sha(archive["revision"], 40), "source run pin")
    need(type(run.get("id")) is int and str(run["id"]) == run_id
         and run.get("head_sha") == archive["revision"]
         and run.get("workflow_id") == 433470232
         and run.get("path") == ".github/workflows/morwen-public-native-recovery.yml"
         and run.get("event") == "push" and run.get("head_branch") == "main"
         and run.get("run_attempt") == 1 and run.get("actor", {}).get("id") == 315379131
         and run.get("repository", {}).get("id") == 1408120919
         and run.get("head_repository", {}).get("id") == 1408120919
         and run.get("status") == "completed"
         and run.get("conclusion") in ("success", "failure"), "source run identity")
    rows = jobs.get("jobs")
    need(isinstance(rows, list) and 0 < len(rows) == jobs.get("total_count") <= 100
         and all(j.get("run_id") == run["id"] and j.get("run_attempt") == 1
                 and j.get("status") == "completed" for j in rows), "source jobs incomplete")
    body = [j for j in rows if j.get("name") == "clean-body-authoring"]
    need(len(body) == 1, "source authoring job ambiguous")
    steps = body[0].get("steps")
    need(isinstance(steps, list), "source steps missing")
    required = (
        ("Actual VRoid New Fem Save Reopen (disposable standard document)",
         "Preserve new standard native before morphology")
        if role == "standard" else
        ("Actual VRoid checkpoint reopen (exact verified fresh standard)",
         "Actual first body morphology edit, save and reopen",
         "Preserve actual new edited native in existing protected private repository")
    )
    positions = []
    for name in required:
        matches = [(i, step) for i, step in enumerate(steps) if step.get("name") == name]
        need(len(matches) == 1 and matches[0][1].get("status") == "completed"
             and matches[0][1].get("conclusion") == "success", "source preservation step")
        positions.append(matches[0][0])
    need(positions == sorted(positions), "source step order")
    return {"role": role, "run_id": run_id, "revision": archive["revision"],
            "status": "SOURCE_RUN_PROVENANCE_ONLY"}


def public_source_get(url):
    """Unauthenticated public Actions metadata only; never send the private token."""
    import urllib.request
    from release_transport import NoRedirect
    prefix = "https://api.github.com/repos/" + REPO + "/actions/runs/"
    need(url.startswith(prefix) and re.fullmatch(
         r"[1-9][0-9]{0,19}(?:/attempts/1/jobs\?per_page=100)?",
         url[len(prefix):]) is not None, "public source endpoint")
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "TWO-source-provenance"}, method="GET")
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=20) as response:
        raw = response.read(2 * 1024 * 1024 + 1)
    need(len(raw) <= 2 * 1024 * 1024, "public source metadata size")
    return native.unique_json(raw)


def fetch_source_run_provenance(archives, public_get):
    """Fetch only exact archive-pinned public runs, never launch or claim a writer."""
    need(set(archives) == {"standard", "morph"}, "source roles")
    result = {}
    for role in ("standard", "morph"):
        archive = archives[role]
        run_id = archive["run_id"]
        need(isinstance(run_id, str) and re.fullmatch(r"[1-9][0-9]{0,19}", run_id),
             "source run pin")
        url = "https://api.github.com/repos/" + REPO + "/actions/runs/" + run_id
        result[role] = validate_source_run(
            role, archive, public_get(url), public_get(url + "/attempts/1/jobs?per_page=100"))
    return result


def stage(root,c,api,token):
    for role in ("standard","morph"):
        archive = c["archives"][role]
        if "git_archives" in c:
            data = download_git_archive(api, token, role, archive, c["git_archives"])
        else:
            data = download_archive(api, token, role, archive)
        write_new(root / (role + ".zip"), data)
    pins={r:{k:v for k,v in a.items() if k not in ("release_id","asset_id")} for r,a in c["archives"].items()}
    data=pair.stage_pair(root/"standard.zip",root/"morph.zip",pins,root/"pair")
    need(digest((root/"pair/pair-receipt.json").read_bytes())==c["pair_receipt_sha256"],"reviewed pair receipt pin")
    for role in ROLES:
        export.profile_metadata(c["profiles"][role],data,role,c["pair_receipt_sha256"])
        write_new(root/(role+"-profile.json"),encoded(c["profiles"][role]))
    write_new(root/"contract.json",encoded(c))

class RegistrationCommandFailed(ValueError):
    """A failed registration subprocess, not an input validation failure."""


def binreg(root,token,args,name):
    tool=Path(__file__).resolve().parents[1]/"binary_registry/twoput.py"
    # Only this subprocess sees the existing private token; no credentials in GUI.
    env=dict(os.environ,GITHUB_TOKEN=token)
    env.pop("DEST_TOKEN",None)
    env.pop("GH_TOKEN",None)
    out=root/(name+".json")
    err=root/(name+".stderr")
    with out.open("xb") as f,err.open("xb") as g:
        p=subprocess.run([sys.executable,str(tool),*args],env=env,stdout=f,stderr=g,timeout=600)
    if p.returncode!=0:
        raise RegistrationCommandFailed("binreg command blocked")
    return native.unique_json(native.read_regular(out,262144))

def prepare(root,e,event):
    pin=admission(e,event)
    token=e.get("DEST_TOKEN")
    need(bool(token),"existing protected credential required")
    root.mkdir(mode=0o700,exist_ok=False)
    c=fetch_contract(request,token,pin)
    stage(root,c,request,token)
    probe=binreg(root,token,["probe","--repo",DEST,"--write-test"],"binreg-probe")
    need(probe.get("checks",{}).get("visibility")=="private"
         and any(x in probe.get("route_order",[]) for x in ("git","api")), "private binreg route unavailable")
    print("CLEAN_MEASUREMENT_INPUTS_AND_PRIVATE_ROUTE_VERIFIED")

def process_count():
    text=subprocess.check_output(["swift","-e",
        'import AppKit; print(NSRunningApplication.runningApplications(withBundleIdentifier: "net.pixiv.vroid.macosx").count)'],text=True)
    return int(text.strip())

def gui_roles(root, role):
    need(role in ROLES,"exact role required")
    need(sys.platform=="darwin" and os.environ.get("RUNNER_OS")=="macOS"
         and not any(os.environ.get(k) for k in ("DEST_TOKEN","GH_TOKEN","GITHUB_TOKEN")),"token-free GUI required")
    raw_contract=native.read_regular(root/"contract.json",65536)
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    pin=event["head_commit"]["message"].splitlines()[0]
    need(pin==PREFIX+" "+digest(raw_contract),"GUI contract binding")
    c=contract_schema(native.unique_json(raw_contract))
    temp=Path(os.environ["RUNNER_TEMP"])
    startup=Path(__file__).resolve().parents[1]/"production_qa/morwen_public_recovery_startup.sh"
    raw=native.read_regular(startup,131072)
    need(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()=="abdb65aeebc9ade3bbebaba7dabb5599d7d1d55c","startup pin")
    marker=b"# Preserve immutable input before attempting any GUI action."
    need(raw.count(marker)==1,"startup boundary")
    prefix=root/"startup.sh"
    if os.path.lexists(prefix):
        need(native.read_regular(prefix,131072)==raw.split(marker)[0],"startup prefix changed")
    else:
        write_new(prefix,raw.split(marker)[0])
    document=Path.home()/"Documents/model.vroid"
    gui=temp/"two-gui"
    if role=="candidate":
        need(native.read_regular(root/"standard-registered",64)==b"VERIFIED","standard private registration required")
    for role in (role,):
        need(process_count()==0 and not os.path.lexists(document),"fresh app session required")
        session=root/(role+"-session")
        session.mkdir(mode=0o700)
        (session/"evidence").mkdir(mode=0o700)
        write_new(session/"startup-started",b"STARTED")
        with (session/"startup.log").open("xb") as log:
            subprocess.run(["bash",str(prefix)],cwd=session,stdout=log,stderr=log,check=True,timeout=360)
            access=(session/"evidence/input-access.txt").read_text().splitlines()
            need("true" in access and "1024 768" in access,"qualified display/access")
            # Previously qualified welcome Skip, only on observed matching screen.
            shot=session/"welcome.png"
            subprocess.run([str(gui),"screenshot",str(shot)],stdout=log,stderr=log,check=True)
            ocr=subprocess.check_output([str(gui),"ocr",str(shot)],text=True)
            if "Welcome to VRoid Studio" in ocr:
                subprocess.run(["swift",str(temp/"vroid-click.swift"),str(shot),"Skip","Welcome to VRoid Studio"],
                               stdout=log,stderr=log,check=True)
                time.sleep(5)
            write_new(session/"export-started",b"STARTED")
            subprocess.run([sys.executable,"-m","blueprint_engine.morwen_clean_measurement_export",
                            str(gui),str(document),str(root/role),str(root/(role+"-profile.json")),
                            c["profile_sha256"][role],str(root/"pair"),c["pair_receipt_sha256"],role],
                           stdout=log,stderr=log,check=True,timeout=600)
            write_new(session/"export-returned",b"RETURNED")
        # Normal quit only. Never kill a dirty editor or replace a live model.
        subprocess.run(["osascript","-e",'tell application id "net.pixiv.vroid.macosx" to quit'],
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=30)
        for _ in range(20):
            if process_count()==0: break
            time.sleep(1)
        need(process_count()==0,"editor did not exit cleanly")
        data=export.read_pinned_json(root/"pair/pair-receipt.json",c["pair_receipt_sha256"])
        export.check_source(document,root/"pair"/(role+".vroid"),data["source_sha256"][role],data["native_members"][role])
        retired=session/"reopened-copy.vroid"
        need(not os.path.lexists(retired),"retired copy already exists")
        document.rename(retired)
        export.check_source(retired,root/"pair"/(role+".vroid"),data["source_sha256"][role],data["native_members"][role])
        write_new(session/"quit-verified",b"VERIFIED")
    print("CLEAN_MEASUREMENT_ROLE_EXPORT_REVIEW_REQUIRED",role)

def private_contract(root,e,event):
    pin=admission(e,event)
    token=e.get("DEST_TOKEN")
    need(bool(token),"existing protected credential required")
    private_repo(request,token)
    raw=native.read_regular(root/"contract.json",65536)
    need(digest(raw)==pin,"preservation contract binding")
    return contract_schema(native.unique_json(raw)),token

def preserve_role(root,e,event,role, recovery=False):
    need(role in ROLES,"exact role required")
    c,token=private_contract(root,e,event)
    need(native.read_regular(root/(role+"-session")/"quit-verified",32)==b"VERIFIED",
         "completed source-checked session required")
    output=root/("Morwen-clean-measurement-"+role+".zip")
    # A recovery revalidates the exact successful local export and compares a
    # newly built deterministic package before using the original package bytes.
    if os.path.lexists(output):
        need(recovery,"existing role package")
        check=root/("revalidated-"+role+".zip")
        pin=export.pack_measurement_role(root/"pair",c["pair_receipt_sha256"],role,
            root/role,(root/(role+"-profile.json"),c["profile_sha256"][role]),check)
        need(digest(native.read_regular(output,export.ROLE_PACKAGE_CAP))==pin,
             "role package differs on recovery")
    else:
        pin=export.pack_measurement_role(root/"pair",c["pair_receipt_sha256"],role,
            root/role,(root/(role+"-profile.json"),c["profile_sha256"][role]),output)
    register_private_package(root,e,token,output,pin,role,recovery=recovery)
    marker=root/(role+"-registered")
    if os.path.lexists(marker):
        need(recovery and native.read_regular(marker,64)==b"VERIFIED","registration marker mismatch")
    else:
        write_new(marker,b"VERIFIED")
    print("CLEAN_MEASUREMENT_ROLE_PRIVATE_READBACK_VERIFIED",role)

def validate_chunks(root,chunks,dest,digest_value,size):
    export.private_directory(chunks)
    manifest=native.unique_json(native.read_regular(chunks/"chunks.json",65536))
    need(manifest["final"]["sha256"]==digest_value and manifest["final"]["size"]==size
         and manifest["final"]["dest"]==dest and manifest["encoding"]=="raw","chunk identity")
    parts=manifest["parts"]
    need(isinstance(parts,list) and 1<=len(parts)<=3
         and [p["n"] for p in parts]==list(range(1,len(parts)+1))
         and all(p["file"]=="part-%05d.bin"%p["n"] for p in parts),"chunk inventory")
    files=[]
    for part in parts:
        name=part["file"]
        payload=native.read_regular(chunks/name,registry.API_MAX)
        need(digest(payload)==part["sha256"] and len(payload)==part["size"],"chunk pin")
        files.append((chunks/name,dest+".parts/"+name,part["sha256"],len(payload)))
    with tempfile.TemporaryDirectory(prefix=".assemble-",dir=root) as d:
        restored=Path(d)/"role.zip"
        registry.chunk_in(chunks,restored)
        need(digest(native.read_regular(restored,export.ROLE_PACKAGE_CAP))==digest_value,"chunk reconstruction")
    manifest_raw=native.read_regular(chunks/"chunks.json",65536)
    files.append((chunks/"chunks.json",dest+".parts/chunks.json",digest(manifest_raw),len(manifest_raw)))
    return files

def registration_files(root,output,digest_value,route,run,kind):
    raw=native.read_regular(output,export.ROLE_PACKAGE_CAP)
    need(digest(raw)==digest_value,"registration source mismatch")
    dest="assets/candidates/morwen-measurement/"+run+"/"+output.name
    if route=="git" or len(raw)<=registry.API_MAX:
        return [(output,dest,digest_value,len(raw))]
    chunks=root/("chunks-"+kind)
    if not os.path.lexists(chunks):
        with tempfile.TemporaryDirectory(prefix=".chunks-",dir=root) as d:
            pending=Path(d)/"parts"
            pending.mkdir(mode=0o700)
            registry.chunk_out(output,pending,part_size=32*1024*1024,dest=dest)
            validate_chunks(root,pending,dest,digest_value,len(raw))
            # Single worker, private directory. Never publish incomplete chunks.
            need(not os.path.lexists(chunks),"chunk publication conflict")
            pending.rename(chunks)
    return validate_chunks(root,chunks,dest,digest_value,len(raw))

def verify_registration(result,files,req):
    expected={d:(h,n) for _,d,h,n in files}
    rows=result.get("readback",[])
    need(result.get("visibility")=="private" and result.get("branch")==req["branch"]
         and result.get("status") in ("REGISTERED","ALREADY_REGISTERED")
         and len(rows)==len(expected) and {x.get("dest") for x in rows}==set(expected)
         and all(x.get("ok") is True and (x.get("sha256"),x.get("size"))==expected[x["dest"]] for x in rows),
         "private registration readback")

def write_receipt_at_tip(gh,branch,tip,path,raw):
    need(gh.ref_sha(branch)==tip,"receipt branch moved")
    tree=gh.call("GET","git/commits/"+tip)["tree"]["sha"]
    _,_,blob=registry.bytes_digests(raw)
    got=gh.call("POST","git/blobs",{"content":base64.b64encode(raw).decode(),"encoding":"base64"})["sha"]
    need(got==blob,"receipt blob mismatch")
    new_tree=gh.call("POST","git/trees",{"base_tree":tree,"tree":[{"path":path,"mode":"100644","type":"blob","sha":blob}]})["sha"]
    commit=gh.call("POST","git/commits",{"message":"binreg: recover verified role receipt","tree":new_tree,"parents":[tip]})["sha"]
    need(sha(commit,40) and gh.ref_sha(branch)==tip,"receipt branch moved")
    # Non-force: a concurrent different child cannot be overwritten.
    gh.call("PATCH","git/refs/heads/"+branch,{"sha":commit,"force":False})
    return commit

def recover_receipt(root,token,req_path,req,route,files):
    old={k:os.environ.get(k) for k in ("GITHUB_TOKEN","GH_TOKEN")}
    os.environ["GITHUB_TOKEN"]=token
    os.environ.pop("GH_TOKEN",None)
    try:
        full=registry.load_request(req_path)
        gh=registry.GH(DEST)
        need(gh.visibility()[0]=="private","private receipt destination")
        rid,path=registry.receipt_path(full)
        for attempt in range(2):
            tip=gh.ref_sha(req["branch"])
            need(sha(tip,40),"receipt branch tip")
            rows=registry.verify_api(gh,tip,full["files"])
            need(all(row.get("commit")==tip for row in rows),"readback commit mismatch")
            verify_registration(dict(visibility="private",branch=req["branch"],status="ALREADY_REGISTERED",
                                     readback=rows),files,req)
            obj=gh.call("GET","contents/"+path+"?ref="+tip,ok404=True)
            if obj is None:
                need(attempt==0,"receipt missing after bounded recovery")
                receipt=registry.make_receipt(full,rid,route,DEST,"private")
                raw=(json.dumps(receipt,indent=1,ensure_ascii=False)+"\n").encode()
                try:
                    write_receipt_at_tip(gh,req["branch"],tip,path,raw)
                except (ValueError,registry.BinregError):
                    # Recheck only if the observed ref actually changed.
                    need(gh.ref_sha(req["branch"])!=tip,"receipt write failed without ref change")
                continue
            saved=native.unique_json(base64.b64decode(obj["content"],validate=False))
            need(saved.get("id")==rid and saved.get("visibility")=="private"
                 and saved.get("repo")==DEST and saved.get("branch")==req["branch"]
                 and saved.get("automerge") is False
                 and len(saved["files"])==len(files)
                 and {(f["dest"],f["sha256"],f["size"]) for f in saved["files"]}==
                     {(d,h,n) for _,d,h,n in files},"receipt recovery mismatch")
            need(gh.ref_sha(req["branch"])==tip,"receipt branch moved after verification")
            return tip
        raise ValueError("receipt recovery exhausted")
    finally:
        for k,v in old.items():
            if v is None: os.environ.pop(k,None)
            else: os.environ[k]=v

def register_private_package(root,e,token,output,digest_value,kind,recovery=False):
    need(kind in (*ROLES,"failure","standard-incomplete","candidate-incomplete"),"registration scope")
    private_repo(request,token)
    probe=native.unique_json(native.read_regular(root/"binreg-probe.json",262144))
    need(probe.get("checks",{}).get("visibility")=="private","private probe required")
    routes=probe.get("route_order",[])
    route="git" if "git" in routes else "api" if "api" in routes else None
    # On a git transport failure switch to API only if it was independently
    # probed and the previous request used a single unsplit API-sized file.
    if recovery and route=="git" and "api" in routes and output.stat().st_size<=registry.API_MAX:
        route="api"
    need(route is not None,"private registration route unavailable")
    run=e["GITHUB_RUN_ID"]
    files=registration_files(root,output,digest_value,route,run,kind)
    req=dict(schema="binreg/1",repo=DEST,base="main",branch="asset/morwen-measurement-"+run+"-"+kind,
             agent="chatgpt",task="morwen-clean-measurement-"+run+"-"+kind,message="Register private clean VRM measurement "+kind,
             pr=dict(open=True,automerge=False,title="Private Morwen measurement "+kind),
             files=[dict(src=str(p.relative_to(root)),dest=d,sha256=h,
                         approval="candidate-private",approval_ref="Protected reviewed measurement run "+run,
                         rights="Private measurement only; no public distribution or formal adoption") for p,d,h,n in files])
    req_path=root/("binreg-"+kind+"-request.json")
    if os.path.lexists(req_path):
        need(recovery and native.read_regular(req_path,65536)==encoded(req),"registration request mismatch")
    else:
        write_new(req_path,encoded(req))
    suffix="-recover" if recovery else ""
    result=binreg(root,token,["push",str(req_path),"--transport",route],"binreg-"+kind+suffix+"-result")
    verify_registration(result,files,req)
    # Validate the durable receipt even for a successful fresh registration.
    recover_receipt(root,token,req_path,req,route,files)
    need(digest(native.read_regular(output,export.ROLE_PACKAGE_CAP))==digest_value,"local package changed")

# Only bounded fixed-name full-frame evidence. No native/VRM data, raw logs,
# OCR, profile contents, arbitrary paths or credentials.
FAILURE_STAGES={"startup-started":b"STARTED","export-started":b"STARTED",
                "export-returned":b"RETURNED","quit-verified":b"VERIFIED"}
FAILURE_SHOTS=("measurement-home","measurement-open-dialog","measurement-open-selected",
               "measurement-reopened-editor","export-editor","export-menu","vrm-options",
               *tuple(f"vrm-metadata-{p}-{i}" for p in range(2) for i in range(5)),
               *tuple(f"metadata-{f}-{p}" for f in ("name","version","creator") for p in ("before","after")),
               "vrm-metadata-bottom","vrm-permissions","vrm-native-save")

def failure_package(root,output,contract_pin,run,revision):
    root,output=Path(root),Path(output)
    export.private_directory(root)
    need(output.parent==root and sha(contract_pin) and sha(revision,40)
         and re.fullmatch("[1-9][0-9]{0,19}",run),"failure package identity")
    entries={}
    roles={}
    for role in ROLES:
        session=root/(role+"-session")
        directory=root/role
        state={"markers":[],"captures":[],"rejected":[]}
        roles[role]=state
        if os.path.lexists(session):
            export.private_directory(session)
            for name,value in FAILURE_STAGES.items():
                p=session/name
                if os.path.lexists(p):
                    if not p.is_symlink() and p.is_file() and p.stat().st_size<=32:
                        if p.read_bytes()==value:
                            state["markers"].append(name)
        if not os.path.lexists(directory):
            continue
        export.private_directory(directory)
        # Latest four available qualified full-screen captures per role.
        for name in reversed(FAILURE_SHOTS):
            p=directory/(name+".png")
            if not os.path.lexists(p):
                continue
            try:
                raw=native.read_regular(p,native.PNG_CAP)
                native.png_evidence(raw)
                need(sum(map(len,entries.values()))+len(raw)<=24*1024*1024,"diagnostic budget")
            except (ValueError,OSError):
                state["rejected"].append(name)
                continue
            entries[role+"/"+p.name]=raw
            state["captures"].append(name)
            if len(state["captures"])==4:
                break
    entries["failure-receipt.json"]=encoded(dict(status="PRIVATE_MEASUREMENT_FAILURE_DIAGNOSTIC_ONLY",
        run_id=run,revision=revision,contract_sha256=contract_pin,roles=roles,
        formal_adoption=False,D4="NOT_ASSESSED",anatomical_ratio="NOT_MEASURED",
        limitations=["No claim of export success; bounded screenshots only.",
                     "No native/VRM output included; no inferred failure cause."]))
    entries["SHA256SUMS.json"]=encoded({n:digest(raw) for n,raw in entries.items()})
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_STORED) as z:
        for name,raw in sorted(entries.items()):
            info=zipfile.ZipInfo(name)
            info.external_attr=0o100600<<16
            z.writestr(info,raw)
    raw=buf.getvalue()
    need(len(raw)<=native.CAP,"diagnostic cap")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(z.testzip() is None and set(z.namelist())==set(entries)
             and all(z.read(n)==v for n,v in entries.items()),"diagnostic readback")
    write_new(output,raw)
    return digest(raw)

def preserve_incomplete_role(root,e,event,role):
    need(role in ROLES,"exact role required")
    c,token=private_contract(root,e,event)
    session=root/(role+"-session")
    if not os.path.lexists(session/"export-returned"):
        print("CLEAN_MEASUREMENT_NO_COMPLETED_EXPORT_TO_PRESERVE",role)
        return
    need(native.read_regular(session/"export-returned",32)==b"RETURNED"
         and not os.path.lexists(session/"quit-verified"),"incomplete session required")
    output=root/("Morwen-clean-measurement-"+role+"-incomplete.zip")
    pin=export.pack_measurement_role(root/"pair",c["pair_receipt_sha256"],role,
         root/role,(root/(role+"-profile.json"),c["profile_sha256"][role]),output,incomplete=True)
    try:
        register_private_package(root,e,token,output,pin,role+"-incomplete")
    except (RegistrationCommandFailed,subprocess.TimeoutExpired):
        need(digest(native.read_regular(output,export.ROLE_PACKAGE_CAP))==pin,
             "incomplete package changed before recovery")
        register_private_package(root,e,token,output,pin,role+"-incomplete",recovery=True)
    print("CLEAN_MEASUREMENT_INCOMPLETE_EXPORT_PRIVATE_EVIDENCE_ONLY",role)

def preserve_failure(root,e,event):
    pin=admission(e,event)
    token=e.get("DEST_TOKEN")
    need(bool(token),"existing protected credential required")
    private_repo(request,token)
    raw=native.read_regular(root/"contract.json",65536)
    need(digest(raw)==pin,"failure contract binding")
    contract_schema(native.unique_json(raw))
    output=root/"Morwen-clean-measurement-failure.zip"
    digest_value=failure_package(root,output,pin,e["GITHUB_RUN_ID"],e["GITHUB_SHA"])
    register_private_package(root,e,token,output,digest_value,"failure")
    print("CLEAN_MEASUREMENT_FAILURE_DIAGNOSTIC_PRIVATE_READBACK_VERIFIED")


def review_packet(seed, standard_path, morph_path, output):
    """Offline, read-only input review prep; never mark a contract reviewed.

    Archive pins come from the non-author source QA seed. Actual source bytes
    determine the full native fingerprints and exactly serialized pair receipt.
    The reviewer separately supplies verified author/version/rights and signs
    off both roles. No native files are copied or GUI launched here.
    """
    need(seed.get("schema")=="two.morwen.measurement.seed.v1"
         and seed.get("review_state")=="PENDING_CONTRACT_REVIEW_NOT_EXECUTABLE"
         and seed.get("formal_adoption") is False,"pending source seed required")
    archives=seed["archives"]
    need(set(archives)=={"standard","morph"},"archive roles")
    pins={r:{k:v for k,v in a.items() if k not in ("release_id","asset_id")} for r,a in archives.items()}
    _, receipt=pair.validate_pair(native.read_regular(standard_path,native.CAP),
                                 native.read_regular(morph_path,native.CAP),pins)
    pin=digest(encoded(receipt))
    expected=seed["expected"]
    for role in ROLES:
        prefix=expected[role+"_native_sha256_prefix"]
        need(isinstance(prefix,str) and re.fullmatch("[0-9a-f]{8}",prefix)
             and receipt["source_sha256"][role].startswith(prefix),"source QA prefix mismatch")
        need(receipt["head_size"][role]==expected[role+"_head_size"],"source QA probe mismatch")
    out=Path(output)
    export.private_directory(out.parent)
    out.mkdir(mode=0o700,exist_ok=False)
    write_new(out/"pair-receipt.json",encoded(receipt))
    profiles={}
    for role in ROLES:
        profiles[role]=dict(app_version="2.16.0",source_sha256=receipt["source_sha256"][role],
            pair_receipt_sha256=pin,role=role,sequence="CLEAN-BODY-MEASUREMENT-v1",
            review_state="PENDING_PRIVATE_MEASUREMENT_PROFILE",license_review_ref=None,
            expected_meta=dict(export.REQUIRED_PRIVATE,name="Morwen-measure-"+role,version=None,authors=[]))
    pending=dict(schema="two.morwen.measurement.contract.v1",review_state="PENDING_CONTRACT_REVIEW_NOT_EXECUTABLE",
        archives=archives,pair_receipt_sha256=pin,profiles=profiles,
        profile_sha256={r:digest(encoded(v)) for r,v in profiles.items()})
    if "git_archives" in seed:
        validate_git_locator(seed["git_archives"])
        pending["git_archives"] = seed["git_archives"]
    write_new(out/"pending-contract.json",encoded(pending))
    return pending


def fetch_review_packet(seed_path, seed_pin, output, api, token, public_get=public_source_get):
    """Read-only reviewer convenience path, never an activation or write route.

    Uses the verified private Release reader or a pinned Git copy. No GitHub writes, application
    launch, credential changes, review approval, or native modifications.
    The separately supplied seed digest binds the independently verified pins.
    Downloaded ZIP bytes remain in a temporary owner-only scratch directory.
    """
    need(bool(token) and sha(seed_pin),"existing reviewer credential and seed pin required")
    raw=native.read_regular(seed_path,65536)
    need(digest(raw)==seed_pin,"review seed digest mismatch")
    seed=native.unique_json(raw)
    need(seed.get("schema")=="two.morwen.measurement.seed.v1"
         and seed.get("review_state")=="PENDING_CONTRACT_REVIEW_NOT_EXECUTABLE"
         and seed.get("formal_adoption") is False,"pending seed required")
    archives=seed.get("archives",{})
    need(set(archives)=={"standard","morph"},"two archive roles required")
    for a in archives.values():
        need(set(a)=={"sha256","size","run_id","revision","release_id","asset_id"}
             and sha(a["sha256"]) and sha(a["revision"],40)
             and isinstance(a["run_id"],str) and re.fullmatch("[1-9][0-9]{0,19}",a["run_id"])
             and type(a["size"]) is int and 0<a["size"]<=native.CAP
             and all(type(a[k]) is int and a[k]>0 for k in ("release_id","asset_id")),"invalid archive pin")
    need(all(archives["standard"][k]!=archives["morph"][k] for k in
             ("sha256","run_id","release_id","asset_id")),"distinct archives required")
    locator = seed.get("git_archives")
    if "git_archives" in seed:
        validate_git_locator(locator)
    out=Path(output)
    export.private_directory(out.parent)
    need(not os.path.lexists(out),"refuse existing review output")
    # Public source provenance is checked before any private archive download.
    # No private credential, contract digest, or native bytes enter the public request.
    fetch_source_run_provenance(archives, public_get)
    def get_only(credential,method,url,**kwargs):
        need(method=="GET","reviewer route is read-only")
        return api(credential,method,url,**kwargs)
    with tempfile.TemporaryDirectory(prefix=".morwen-review-",dir=out.parent) as d:
        work=Path(d)
        export.private_directory(work)
        for role in ("standard","morph"):
            if locator is None:
                data = download_archive(get_only, token, role, archives[role])
            else:
                data = download_git_archive(get_only, token, role, archives[role], locator)
            write_new(work / (role + ".zip"), data)
        pending=review_packet(seed,work/"standard.zip",work/"morph.zip",out)
    return pending

def existing_reviewer_token():
    # Never print or persist the token; use the reviewer's existing authentication.
    token=os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        token=subprocess.check_output(["gh","auth","token","--hostname","github.com"],
                                      stderr=subprocess.DEVNULL,text=True,timeout=15).strip()
    need(bool(token),"no existing reviewer credential")
    return token

def main():
    os.umask(0o077)
    step=sys.argv[1]
    if step=="review-packet-fetch":
        seed,pin,out=sys.argv[2:]
        fetch_review_packet(Path(seed),pin,Path(out),request,existing_reviewer_token())
        print("CLEAN_MEASUREMENT_REVIEW_PACKET_PENDING")
        return
    if step=="review-packet":
        seed,std,morph,out=map(Path,sys.argv[2:])
        review_packet(native.unique_json(native.read_regular(seed,65536)),std,morph,out)
        print("CLEAN_MEASUREMENT_REVIEW_PACKET_PENDING")
        return
    root=Path(os.environ["RUNNER_TEMP"])/"morwen-clean-measurement"
    if step=="gui":
        gui_roles(root,sys.argv[2])
    else:
        event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
        if step=="prepare": prepare(root,os.environ,event)
        elif step in ("preserve-role","recover-role"):
            preserve_role(root,os.environ,event,sys.argv[2],recovery=step=="recover-role")
        elif step=="preserve-incomplete": preserve_incomplete_role(root,os.environ,event,sys.argv[2])
        elif step=="preserve-failure": preserve_failure(root,os.environ,event)
        else: raise ValueError("unknown step")

if __name__=="__main__":
    try: main()
    except (Exception,SystemExit):
        print("CLEAN_MEASUREMENT_STEP_BLOCKED")
        raise SystemExit(1) from None
