"""Validate and stage the two preserved clean native sources for private measurement.

Local-only, no network, GUI, launch or permission changes. Expected ZIP pins must
come from the independently reviewed run-bound input contract, not the packages.
Staged copies are measurement inputs, not a canonical writer handoff.
Run from tools: python -m blueprint_engine.morwen_body_source_pair STANDARD.zip
  MORPH.zip REVIEWED_INPUTS.json NEW_PRIVATE_DIRECTORY
"""
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
import zipfile

from production_qa import morwen_public_recovery_clean_package as native

STD = "Morwen-clean-standard-not-adopted.vroid"
BEFORE = "fresh-standard-before-morph.vroid"
AFTER = "Morwen-clean-body-first-morph.vroid"
STD_NAMES = {STD, "receipt.json", "SHA256SUMS.json"} | {
    n+ext for n in native.STAGES for ext in (".png",".txt")}
MORPH_NAMES = {BEFORE, AFTER, "receipt.json", "SHA256SUMS.json"} | {
    n+".png" for n in ("body-before","body-pre-edit","body-head-after",
                        "body-saved","body-reopened","body-reopened-panel")}

def need(ok, label):
    if not ok:
        raise ValueError(label)

def package(raw, pin, names):
    need(set(pin)=={"sha256","size","run_id","revision"}, "exact package pin required")
    need(type(pin["size"]) is int and 0<len(raw)==pin["size"]<=native.CAP and
         re.fullmatch(r"[0-9a-f]{64}",pin["sha256"]) and native.sha(raw)==pin["sha256"],
         "package digest or size mismatch")
    need(isinstance(pin["run_id"],str) and re.fullmatch(r"[1-9][0-9]{0,19}",pin["run_id"]) and
         isinstance(pin["revision"],str) and re.fullmatch(r"[0-9a-f]{40}",pin["revision"]),
         "invalid reviewed run identity")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        need(len(infos)==len(names) and set(z.namelist())==names and
             all(not i.is_dir() and not i.flag_bits&1 and
                 not stat.S_ISLNK(i.external_attr>>16) and i.file_size>0 for i in infos) and
             sum(i.file_size for i in infos)<=native.CAP and z.testzip() is None,
             "package entries or CRC")
        hashes=native.unique_json(z.read("SHA256SUMS.json"))
        need(isinstance(hashes,dict) and set(hashes)==names-{"SHA256SUMS.json"} and
             all(native.sha(z.read(n))==v for n,v in hashes.items()),"internal hashes")
        receipt=native.unique_json(z.read("receipt.json"))
        need(receipt.get("run_id")==pin["run_id"] and receipt.get("revision")==pin["revision"] and
             receipt.get("formal_adoption") is False and "source_native" in receipt and
             receipt["source_native"] is None, "receipt identity or scope")
        result={n:z.read(n) for n in names if n.endswith(".vroid")}
    return receipt,result

def validate_pair(standard_raw, morph_raw, contract):
    need(set(contract)=={"standard","morph"},"two distinct reviewed source pins required")
    p,q=contract["standard"],contract["morph"]
    need(p["run_id"]!=q["run_id"] and p["sha256"]!=q["sha256"],"distinct runs and archives required")
    a,sa=package(standard_raw,p,STD_NAMES)
    b,sb=package(morph_raw,q,MORPH_NAMES)
    std,old,new=sa[STD],sb[BEFORE],sb[AFTER]
    sm,nm=native.native_members(std),native.native_members(new)
    need(a.get("status")==native.STATUS and a.get("native_sha256")==native.sha(std) and
         a.get("native_members")==sm,"standard receipt mismatch")
    need(b.get("status")=="FIRST_NATIVE_MORPH_SAVED_REOPENED_NOT_ADOPTED" and
         b.get("restored_from")==dict(run=p["run_id"],revision=p["revision"],zip_sha256=p["sha256"]),
         "morph lineage mismatch")
    need(std==old and std!=new and b.get("fresh_standard_sha256")==native.sha(std) and
         b.get("candidate_sha256")==native.sha(new) and b.get("native_members")==nm,
         "native pair or receipt mismatch")
    need(sm["v1model/data.bin"]!=nm["v1model/data.bin"] and all(
         sm[n]==nm[n] for n in ("meta.json","v1model/meta.json")),"unexpected native member changes")
    morph=b.get("morph",{})
    need(morph.get("control")=="Head Size" and
         morph.get("status")=="FIRST_NATIVE_MORPH_SAVED_REOPENED_NOT_ADOPTED" and
         all(type(morph.get(k)) in (int,float) and abs(morph[k]-v)<=1e-6
             for k,v in (("before",0.0),("after",.05),("reopened",.05))),
         "unexpected sensitivity probe receipt")
    return {"standard":std,"candidate":new},dict(
        status="VERIFIED_PRIVATE_MEASUREMENT_INPUTS_NOT_ADOPTED",
        input_contract=contract,
        source_sha256={"standard":native.sha(std),"candidate":native.sha(new)},
        native_members={"standard":sm,"candidate":nm},
        head_size={"standard":0.0,"candidate":.05},
        limitations=["Receipt and member verification, not an independent protobuf diff.",
                     "Does not authorize export, restore to a live editor, or canonical writes."])

def stage_pair(standard, morph, contract, out):
    out=Path(out)
    need(out.parent.is_dir() and not out.parent.is_symlink() and
         out.parent.stat().st_mode&0o077==0,"owner-only private parent required")
    inputs,receipt=validate_pair(native.read_regular(standard,native.CAP),
        native.read_regular(morph,native.CAP),contract)
    # Validate both completely before any write. Never reuse an existing output directory.
    out.mkdir(mode=0o700,exist_ok=False)
    for role,raw in inputs.items():
        p=out/(role+".vroid")
        fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"wb") as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        need(native.read_regular(p,native.MODEL_CAP)==raw,"staged native readback mismatch")
    fd=os.open(out/"pair-receipt.json",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as f:
        json.dump(receipt,f,sort_keys=True,indent=2,allow_nan=False)
    return receipt

def main(args):
    standard,morph,contract,out=map(Path,args)
    pins=native.unique_json(native.read_regular(contract,16384))
    stage_pair(standard,morph,pins,out)
    print("CLEAN_BODY_PAIR_STAGED_NOT_EXPORTED")

if __name__=="__main__":
    main(sys.argv[1:])
