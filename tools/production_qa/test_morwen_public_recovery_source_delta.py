import io,struct,unittest,zipfile,zlib
import morwen_public_recovery_source_delta as d
def chunk(t,b):
    return struct.pack('>I',len(b))+t+b+struct.pack('>I',zlib.crc32(t+b))
def png(v):
    return d.PNG+chunk(b'IHDR',struct.pack('>IIBBBBB',1,1,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(bytes([0,v,0,0])))+chunk(b'IEND',b'')
def model(raw):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:
        for n in sorted(d.v.NAMES):
            z.writestr(n,raw if n=='v1model/data.bin' else b'fixture')
    return b.getvalue()
class SourceDeltaTests(unittest.TestCase):
    def test_png_duplicate(self):
        p=png(3);a,b=d.png_inventory(b'x'+p+p)
        self.assertEqual(a,{d.r.sha(p):2});self.assertEqual(b,0)
    def test_png_crc_rejected(self):
        p=png(3);a,b=d.png_inventory(p[:-1]+bytes([p[-1]^1]))
        self.assertEqual(a,{});self.assertEqual(b,1)
    def test_wire_multiset(self):
        self.assertEqual(sum(d.wire_records(b'\x08\x01\x12\x02ab\x08\x01').values()),3)
    def test_wire_truncated(self):
        with self.assertRaises(ValueError):d.wire_records(b'\x12\x09abc')
    def test_compare_delta(self):
        a,b=png(3),png(4)
        rec=d.compare(model(a),model(a+b))
        self.assertEqual(rec['embedded_png']['new_unique_hashes'],[d.r.sha(b)])
        self.assertEqual(rec['embedded_png']['shared_count'],1)
        self.assertEqual(rec['wire']['status'],'UNRECOGNIZED_OR_UNSUPPORTED_WIRE_FORMAT')
        self.assertEqual(rec['vrm_export'],'NOT_RUN')
    def test_identical_wire(self):
        rec=d.compare(model(b'\x08\x01'),model(b'\x08\x01'))
        self.assertEqual(rec['wire']['identical_multiset_records'],1)
        self.assertEqual(rec['license_review'],'HOLD_SOURCE_BOUND_REVIEW_REQUIRED')
    def test_missing_member(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:z.writestr('meta.json',b'bad')
        with self.assertRaises(ValueError):d.compare(b.getvalue(),model(b'abc'))
if __name__=='__main__':unittest.main()
