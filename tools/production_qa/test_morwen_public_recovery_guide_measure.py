import io
import unittest
from PIL import Image,ImageDraw
import morwen_public_recovery_guide_measure as m

def fixture(size=(1024,768),guide=True):
    im=Image.new('RGB',size,(235,235,235));d=ImageDraw.Draw(im)
    if guide:
        d.rectangle((470,280,550,355),outline=(194,217,65),width=3)
        for x in (485,510,535):
            d.ellipse((x-6,290-6,x+6,290+6),fill=(70,230,60))
            d.rectangle((x-1,289,x+1,291),fill=(255,255,255))
    d.rectangle((480,315,540,345),fill=(90,45,95))
    b=io.BytesIO();im.save(b,format='PNG');return b.getvalue()

class GuideMeasureTests(unittest.TestCase):
    def test_projected_handles(self):
        r,p=m.inspect(fixture(),'W128-g2-view-profile.png')
        self.assertEqual(r['confidence'],'GUIDE_SCREEN_OBSERVATION')
        self.assertEqual(len(r['handles']),3)
        self.assertEqual(r['wire_bounds_px'],[470,280,550,355])
        self.assertEqual(r['hair_color_proxy_bounds_px'],[480,315,540,345])
        self.assertTrue(p.startswith(b'\x89PNG'))
    def test_no_guide_is_hold(self):
        r,_=m.inspect(fixture(guide=False),'W128-g2-view-top.png')
        self.assertEqual(r['confidence'],'HOLD_WIRE_DETECTION')
        self.assertEqual(r['handles'],[])
    def test_art_is_only_proxy(self):
        r,_=m.inspect(fixture(),'W128-art-profile.png')
        self.assertEqual(r['confidence'],'VISIBLE_COLOR_PROXY_ONLY')
        self.assertEqual(r['handles'],[])
    def test_bad_resolution(self):
        with self.assertRaises(ValueError):m.inspect(fixture((800,600)),'W128-art-front.png')
    def test_empty_mask(self):
        import numpy as np
        self.assertIsNone(m.bounds(np.zeros((3,3),bool)))
if __name__=='__main__':unittest.main()
