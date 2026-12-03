"""Measure PNG IDAT-only recompression in memory. Never write source assets."""
import argparse
import hashlib
import json
import struct
import subprocess
import unittest
import zlib
from pathlib import Path

SIG = b"\x89PNG\r\n\x1a\n"
MAX_RAW = 128 * 1024 * 1024
GROUPS = ("img/battle/", "img/field/", "assets/images/")

def sha(b):
    return hashlib.sha256(b).hexdigest()

def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind+data))

def parse(blob):
    if not blob.startswith(SIG):
        raise ValueError("signature")
    pos, chunks = len(SIG), []
    while pos < len(blob):
        if len(blob)-pos < 12:
            raise ValueError("truncated chunk")
        n = struct.unpack_from(">I", blob, pos)[0]
        end = pos + n + 12
        if end > len(blob):
            raise ValueError("truncated data")
        kind, data = blob[pos+4:pos+8], blob[pos+8:end-4]
        if zlib.crc32(kind+data) != struct.unpack_from(">I", blob, end-4)[0]:
            raise ValueError("CRC")
        chunks.append((kind,data,blob[pos:end]))
        pos = end
        if kind == b"IEND":
            break
    if pos != len(blob) or not chunks or chunks[0][0] != b"IHDR" or chunks[-1][:2] != (b"IEND",b""):
        raise ValueError("boundary")
    if len(chunks[0][1]) != 13 or sum(c[0]==b"IHDR" for c in chunks)!=1:
        raise ValueError("IHDR")
    if any(c[0] in (b"acTL", b"fcTL", b"fdAT") for c in chunks):
        raise ValueError("APNG excluded")
    ids = [i for i,c in enumerate(chunks) if c[0]==b"IDAT"]
    if not ids or ids != list(range(ids[0],ids[-1]+1)):
        raise ValueError("IDAT sequence")
    return chunks, ids

def inflate(chunks, ids):
    packed = b"".join(chunks[i][1] for i in ids)
    dec = zlib.decompressobj()
    raw = dec.decompress(packed, MAX_RAW+1)
    if len(raw)>MAX_RAW or dec.unconsumed_tail or dec.unused_data or not dec.eof:
        raise ValueError("inflate bound or trailing stream")
    return raw

def non_idat(chunks):
    return [c[2] for c in chunks if c[0]!=b"IDAT"]

def optimize(blob):
    chunks, ids = parse(blob)
    raw = inflate(chunks, ids)
    width,height,depth,color,cm,fm,interlace = struct.unpack(">IIBBBBB",chunks[0][1])
    # Exact filtered scanline stream equality preserves all sample values,
    # including palette/alpha, padding and Adam7 passes; metadata is byte exact.
    if not width or not height or cm or fm or interlace not in (0,1):
        raise ValueError("unsupported header")
    best, strategy = blob, "original"
    for name, mode in (("default",zlib.Z_DEFAULT_STRATEGY),("filtered",zlib.Z_FILTERED),("rle",zlib.Z_RLE)):
        comp = zlib.compressobj(9,zlib.DEFLATED,15,9,mode)
        packed = comp.compress(raw)+comp.flush()
        if len(packed)+12 >= sum(len(chunks[i][2]) for i in ids):
            continue
        trial = SIG+b"".join(c[2] for c in chunks[:ids[0]])+chunk(b"IDAT",packed)+b"".join(c[2] for c in chunks[ids[-1]+1:])
        if len(trial)<len(best):
            best,strategy=trial,name
    new,newids=parse(best)
    if non_idat(chunks)!=non_idat(new) or inflate(new,newids)!=raw:
        raise RuntimeError("lossless proof failed")
    # Independent file-level compression proxy; not the Pages archive size.
    return best, {"width":width,"height":height,"depth":depth,"color_type":color,
                  "interlace":interlace,"filtered_bytes":len(raw),
                  "filtered_sha256":sha(raw),"non_idat_sha256":sha(b"".join(non_idat(chunks))),
                  "original_sha256":sha(blob),"candidate_sha256":sha(best),
                  "original_bytes":len(blob),"candidate_bytes":len(best),
                  "saved_bytes":len(blob)-len(best),"strategy":strategy,
                  "original_deflate_proxy":len(zlib.compress(blob,6)),
                  "candidate_deflate_proxy":len(zlib.compress(best,6)),
                  "exact_stream_and_metadata":"PASS"}

def fixture(level=0):
    raw = (b"\0"+b"\x11\x22\x33\x80"*32)*32
    return SIG+chunk(b"IHDR",struct.pack(">IIBBBBB",32,32,8,6,0,0,0))+chunk(b"tEXt",b"Comment\0preserve")+chunk(b"IDAT",zlib.compress(raw,level))+chunk(b"IEND",b"")

class Tests(unittest.TestCase):
    def test_lossless_rgba(self):
        source=fixture()
        dest,report=optimize(source)
        self.assertLess(len(dest),len(source))
        self.assertEqual(report["exact_stream_and_metadata"],"PASS")
        a,ai=parse(source);b,bi=parse(dest)
        self.assertEqual(inflate(a,ai),inflate(b,bi))
        self.assertEqual(non_idat(a),non_idat(b))
    def test_corrupt_crc(self):
        damaged=bytearray(fixture());damaged[-1]^=1
        with self.assertRaisesRegex(ValueError,"CRC"):
            optimize(bytes(damaged))
    def test_trailing_bytes(self):
        with self.assertRaisesRegex(ValueError,"boundary"):
            optimize(fixture()+b"junk")
    def test_apng_rejected(self):
        source=fixture()
        with self.assertRaisesRegex(ValueError,"APNG"):
            optimize(source[:33]+chunk(b"acTL",struct.pack(">II",1,0))+source[33:])
    def test_never_grows(self):
        source=fixture(9)
        dest,report=optimize(source)
        self.assertLessEqual(len(dest),len(source))
        self.assertGreaterEqual(report["saved_bytes"],0)
    def test_split_idat(self):
        a,ids=parse(fixture())
        packed=b"".join(a[i][1] for i in ids)
        source=SIG+b"".join(x[2] for x in a[:ids[0]])+chunk(b"IDAT",packed[:7])+chunk(b"IDAT",packed[7:])+a[-1][2]
        dest,_=optimize(source)
        b,bi=parse(dest)
        self.assertEqual(inflate(a,ids),inflate(b,bi))
        self.assertEqual(non_idat(a),non_idat(b))

def sample(root):
    paths=[p.decode("utf-8") for p in subprocess.check_output(["git","ls-files","-z"],cwd=root).split(b"\0") if p]
    result={"method":"deterministic 8 per group: four largest plus four distributed size ranks; not representative statistical sample",
            "scope":"in-memory IDAT-only, no writes or deployment","zlib":zlib.ZLIB_RUNTIME_VERSION,"groups":[]}
    for group in GROUPS:
        files=sorted((p for p in paths if p.startswith(group) and p.lower().endswith(".png")),key=lambda p:(-(root/p).stat().st_size,p))
        ranks=sorted(set(range(min(4,len(files))))|{round((len(files)-1)*q) for q in (.25,.5,.75,1)}) if files else []
        rows=[]
        for i in ranks:
            p=files[i];f=root/p
            if f.is_symlink():
                raise ValueError("symlink: "+p)
            data=f.read_bytes()
            try:
                _,row=optimize(data)
                row.update(path=p,size_rank=i+1)
            except ValueError as error:
                row={"path":p,"size_rank":i+1,"original_bytes":len(data),"status":"HOLD","reason":str(error)}
            rows.append(row)
        good=[x for x in rows if x.get("exact_stream_and_metadata")=="PASS"]
        result["groups"].append({"group":group,"total_pngs":len(files),"total_png_bytes":sum((root/p).stat().st_size for p in files),
                                 "sampled":len(rows),"verified":len(good),"hold":len(rows)-len(good),
                                 "sample_original_bytes":sum(x["original_bytes"] for x in good),
                                 "sample_candidate_bytes":sum(x["candidate_bytes"] for x in good),
                                 "sample_saved_bytes":sum(x["saved_bytes"] for x in good),
                                 "sample_deflate_proxy_saved_bytes":sum(x["original_deflate_proxy"]-x["candidate_deflate_proxy"] for x in good),
                                 "rows":rows})
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest="cmd",required=True)
    sub.add_parser("selftest")
    p=sub.add_parser("sample");p.add_argument("root",type=Path)
    args=parser.parse_args()
    if args.cmd=="selftest":
        result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
        raise SystemExit(0 if result.wasSuccessful() else 1)
    sample(args.root)
