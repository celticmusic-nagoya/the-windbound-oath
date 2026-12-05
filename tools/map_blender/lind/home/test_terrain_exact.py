import unittest
import numpy as np
from terrain_exact import exact_survey

def plane(x0=0,x1=2,z=lambda x,y:x):
    a,b,c,d=[(x,y,z(x,y)) for x,y in [(x0,0),(x1,0),(x1,1),(x0,1)]]
    return np.array([[a,b,c],[a,c,d]],float)
class Test(unittest.TestCase):
    def test_plane(self):
        r=exact_survey({'g':plane()},[0,0,2,1]);self.assertTrue(r['volume_eligible']);self.assertAlmostEqual(r['level_BU'],1);self.assertAlmostEqual(r['cut_BU3'],.5);self.assertAlmostEqual(r['fill_BU3'],.5)
    def test_clipped(self):
        r=exact_survey({'g':plane()},[.5,0,1.5,1]);self.assertAlmostEqual(r['cut_BU3'],.125);self.assertAlmostEqual(r['fill_BU3'],.125)
    def test_flat(self):
        r=exact_survey({'g':plane(z=lambda x,y:3)},[0,0,2,1]);self.assertAlmostEqual(r['cut_BU3'],0);self.assertAlmostEqual(r['fill_BU3'],0)
    def test_seam(self):
        r=exact_survey({'a':plane(0,1),'b':plane(1,2)},[0,0,2,1]);self.assertTrue(r['volume_eligible']);self.assertAlmostEqual(r['cut_BU3'],.5)
    def test_hole(self):
        r=exact_survey({'a':plane(0,.99),'b':plane(1.01,2)},[0,0,2,1]);self.assertFalse(r['volume_eligible']);self.assertAlmostEqual(r['uncovered_area_BU2'],.02);self.assertNotIn('cut_BU3',r)
    def test_overlap(self):
        r=exact_survey({'a':plane(0,1.01),'b':plane(.99,2)},[0,0,2,1]);self.assertFalse(r['volume_eligible']);self.assertAlmostEqual(r['multiplicity_excess_area_BU2'],.02)
    def test_inside_same_mesh(self):
        r=exact_survey({'a':np.concatenate([plane(),plane(z=lambda x,y:x+1)])},[0,0,2,1]);self.assertFalse(r['volume_eligible']);self.assertAlmostEqual(r['multiplicity_excess_area_BU2'],2)
    def test_empty(self):
        r=exact_survey({'a':plane(3,4)},[0,0,2,1]);self.assertFalse(r['volume_eligible']);self.assertAlmostEqual(r['uncovered_area_BU2'],2)
    def test_bad_bounds(self):
        with self.assertRaises(ValueError):exact_survey({'a':plane()},[2,0,0,1])
    def test_invalid(self):
        with self.assertRaises(ValueError):exact_survey({'a':np.array([[[0,0,0],[0,1,0],[1,1,float('nan')]]])},[0,0,2,1])
    def test_reverse_winding(self):
        a=exact_survey({'a':plane()},[0,0,2,1]);b=exact_survey({'a':plane()[:,::-1]},[0,0,2,1]);self.assertAlmostEqual(a['cut_BU3'],b['cut_BU3'])
if __name__=='__main__':unittest.main()
