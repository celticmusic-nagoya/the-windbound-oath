"""Synthetic archive provenance tests; no private files or credentials."""
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from blueprint_engine import morwen_body_source_pair as m
from production_qa import morwen_public_recovery_clean_package as native

def zipped(items):
    f=io.BytesIO()
    with zipfile.ZipFile(f,"w") as z:
        for k,v in items.items():z.writestr(k,v)
    return f.getvalue()

def encoded(v):
    return json.dumps(v,sort_keys=True).encode()

def native_model(data):
    return zipped({"meta.json":encoded(dict(vroidVersionMajor=2,vroidVersionMinor=16,vroidVersionPatch=0)),
                   "v1model/meta.json":b"{}", "v1model/data.bin":data,
                   "thumbnails/thumbnail.jpg":b"synthetic"})

def package(items,receipt):
    items=dict(items,**{"receipt.json":encoded(receipt)})
    return zipped(dict(items,**{"SHA256SUMS.json":encoded({k:native.sha(v) for k,v in items.items()})}))

def pin(raw,run,rev):
    return dict(sha256=native.sha(raw),size=len(raw),run_id=run,revision=rev)

def contents(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return {n:z.read(n) for n in z.namelist() if n not in ("receipt.json","SHA256SUMS.json")},json.loads(z.read("receipt.json"))

class PairTests(unittest.TestCase):
    def setUp(self):
        self.old=native_model(b"original");self.new=native_model(b"changed")
        common=dict(source_native=None,formal_adoption=False)
        self.std=package({n:self.old if n==m.STD else b"fixture" for n in m.STD_NAMES-{"receipt.json","SHA256SUMS.json"}},
                         dict(common,status=native.STATUS,run_id="1",revision="a"*40,
                              native_sha256=native.sha(self.old),native_members=native.native_members(self.old)))
        p=pin(self.std,"1","a"*40)
        self.morph=package({n:self.old if n==m.BEFORE else self.new if n==m.AFTER else b"fixture"
                            for n in m.MORPH_NAMES-{"receipt.json","SHA256SUMS.json"}},
                           dict(common,status="FIRST_NATIVE_MORPH_SAVED_REOPENED_NOT_ADOPTED",
                                run_id="2",revision="b"*40,restored_from=dict(run="1",revision="a"*40,zip_sha256=p["sha256"]),
                                fresh_standard_sha256=native.sha(self.old),candidate_sha256=native.sha(self.new),
                                native_members=native.native_members(self.new),morph=dict(control="Head Size",
                                  status="FIRST_NATIVE_MORPH_SAVED_REOPENED_NOT_ADOPTED",before=0,after=.05,reopened=.05)))
        self.contract=dict(standard=p,morph=pin(self.morph,"2","b"*40))

    def mutate(self,fn):
        items,r=contents(self.morph);fn(items,r)
        self.morph=package(items,r)
        self.contract["morph"]=pin(self.morph,"2","b"*40)

    def verify(self):
        return m.validate_pair(self.std,self.morph,self.contract)

    def test_pair(self):
        inputs,receipt=self.verify()
        self.assertEqual(inputs,{"standard":self.old,"candidate":self.new})
        self.assertEqual(receipt["head_size"],{"standard":0,"candidate":.05})

    def test_wrong_zip_pin(self):
        self.contract["morph"]["sha256"]="c"*64
        with self.assertRaises(ValueError):self.verify()

    def test_wrong_run(self):
        self.contract["morph"]["run_id"]="3"
        with self.assertRaises(ValueError):self.verify()

    def test_wrong_lineage(self):
        self.mutate(lambda i,r:r["restored_from"].update(run="3"))
        with self.assertRaises(ValueError):self.verify()

    def test_original_replaced(self):
        self.mutate(lambda i,r:i.update({m.BEFORE:self.new}))
        with self.assertRaises(ValueError):self.verify()

    def test_wrong_probe(self):
        self.mutate(lambda i,r:r["morph"].update(after=.1))
        with self.assertRaises(ValueError):self.verify()

    def test_formal_adoption_rejected(self):
        self.mutate(lambda i,r:r.update(formal_adoption=True))
        with self.assertRaises(ValueError):self.verify()

    def test_duplicate_extra_member_rejected(self):
        self.mutate(lambda i,r:i.update({"unrelated.txt":b"not allowed"}))
        with self.assertRaises(ValueError):self.verify()

    def test_inner_hash(self):
        with zipfile.ZipFile(io.BytesIO(self.morph)) as z:
            items={n:z.read(n) for n in z.namelist()}
        items[m.AFTER]=self.old
        self.morph=zipped(items);self.contract["morph"]=pin(self.morph,"2","b"*40)
        with self.assertRaises(ValueError):self.verify()

    def test_stage_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/"a.zip";b=root/"b.zip";out=root/"staged"
            a.write_bytes(self.std);b.write_bytes(self.morph)
            m.stage_pair(a,b,self.contract,out)
            self.assertEqual((out/"standard.vroid").read_bytes(),self.old)
            self.assertEqual((out/"candidate.vroid").read_bytes(),self.new)
            self.assertEqual((out/"standard.vroid").stat().st_mode&0o077,0)
            self.assertEqual(a.read_bytes(),self.std);self.assertEqual(b.read_bytes(),self.morph)
            with self.assertRaises(FileExistsError):m.stage_pair(a,b,self.contract,out)

    def test_invalid_pair_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/"a.zip";b=root/"b.zip";out=root/"staged"
            a.write_bytes(self.std);b.write_bytes(self.morph)
            self.contract["morph"]["size"]+=1
            with self.assertRaises(ValueError):m.stage_pair(a,b,self.contract,out)
            self.assertFalse(out.exists())
