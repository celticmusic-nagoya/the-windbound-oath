import unittest
from terrain_overlap import classify, scan

class Test(unittest.TestCase):
    def test_single(self): self.assertEqual(classify({'a':2}, .01), ('SINGLE',0))
    def test_missing(self): self.assertEqual(classify({}, .01), ('MISSING',None))
    def test_coincident(self): self.assertEqual(classify({'a':2,'b':2}, .01), ('COINCIDENT',0))
    def test_conflict(self): self.assertEqual(classify({'a':2,'b':3}, .01), ('CONFLICT',1))
    def test_boundary(self): self.assertEqual(classify({'a':0,'b':.01}, .01)[0], 'COINCIDENT')
    def test_nonfinite(self):
        with self.assertRaises(ValueError): classify({'a':float('nan')}, .01)
    def test_tolerance(self):
        with self.assertRaises(ValueError): classify({}, -1)
    def test_225(self):
        r=scan([0,0,14,14],lambda x,y:{'a':x+y}); self.assertEqual(r['counts']['SINGLE'],225); self.assertTrue(r['earthworks_eligible'])
        self.assertEqual(r['top_heights'][14][14],28)
    def test_overlap_local(self):
        r=scan([0,0,2,2],lambda x,y:{'a':0,'b':1} if x==1 else {'a':0},3); self.assertEqual(r['counts']['CONFLICT'],3); self.assertFalse(r['earthworks_eligible']); self.assertEqual(len(r['exceptions']),3)
    def test_missing_local(self):
        r=scan([0,0,2,2],lambda x,y:{} if x==1 and y==1 else {'a':0},3); self.assertEqual(r['counts']['MISSING'],1); self.assertFalse(r['earthworks_eligible'])
    def test_seam(self):
        r=scan([0,0,2,2],lambda x,y:{'a':0,'b':0} if x==1 else {'a':0},3); self.assertTrue(r['earthworks_eligible']); self.assertEqual(r['counts']['COINCIDENT'],3)
    def test_bounds(self):
        with self.assertRaises(ValueError): scan([1,0,0,1],lambda x,y:{})
if __name__=='__main__': unittest.main()
