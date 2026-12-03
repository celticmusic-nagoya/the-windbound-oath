"""Synthetic geometry and actual macOS OCR fixture tests, never native input."""
import sys
import subprocess
import unittest
from pathlib import Path
import morwen_public_recovery_clean_panel_motion as m

TOOL=ROOT=None
if len(sys.argv)==3:
    TOOL,ROOT=map(Path,sys.argv[1:])
    sys.argv=sys.argv[:1]

class Geometry(unittest.TestCase):
    a={'Fem Height':(780,250),'Body Size':(780,350),'Masc Height':(780,450)}
    def test_stationary(self):
        self.assertEqual(m.classify(self.a,self.a),'PANEL_ANCHORS_STATIONARY')
    def test_same_labels_shifted_up(self):
        self.assertEqual(m.classify(self.a,{k:(x,y-48) for k,(x,y) in self.a.items()}),'PANEL_ANCHORS_MOVED_UP')
    def test_same_labels_shifted_down(self):
        self.assertEqual(m.classify(self.a,{k:(x,y+48) for k,(x,y) in self.a.items()}),'PANEL_ANCHORS_MOVED_DOWN')
    def test_insufficient(self):
        self.assertEqual(m.classify(self.a,{'Fem Height':(780,200)}),'PANEL_INSUFFICIENT_ANCHORS')
    def test_inconsistent(self):
        self.assertEqual(m.classify(self.a,{'Fem Height':(780,200),'Body Size':(780,400)}),'PANEL_INCONSISTENT_MOTION')
    def test_horizontal_motion(self):
        self.assertEqual(m.classify(self.a,{k:(x+20,y-48) for k,(x,y) in self.a.items()}),'PANEL_INCONSISTENT_MOTION')
    def test_small_motion(self):
        self.assertEqual(m.classify(self.a,{k:(x,y-7) for k,(x,y) in self.a.items()}),'PANEL_MOTION_UNCERTAIN')
    def test_duplicate_anchor_excluded(self):
        def row(label,x,y): return dict(label=label,x=x,y=y,w=100,h=20)
        data=dict(screen_px=[1024,768],screenshot_sha256='a'*64,matches=[row('Fem Height',780,200),row('Fem Height',780,300),row('Body Size 0.000',780,400),row('Masc Height',300,500)])
        self.assertEqual(m.positions(data,'a'*64),{'Body Size':(780,400)})
        with self.assertRaises(ValueError): m.positions(data,'b'*64)

@unittest.skipUnless(TOOL is not None,'requires macOS synthetic fixture')
class ActualVision(unittest.TestCase):
    def check(self,a,b,result):
        p=subprocess.run([sys.executable,str(Path(m.__file__)),str(TOOL),str(ROOT/a),str(ROOT/b)],capture_output=True,text=True,timeout=100)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(p.stdout.strip(),result)
    def test_equal(self):
        self.check('panel-base.png','panel-base.png','PANEL_ANCHORS_STATIONARY')
    def test_translated(self):
        self.check('panel-base.png','panel-shift.png','PANEL_ANCHORS_MOVED_UP')
    def test_reverse(self):
        self.check('panel-shift.png','panel-base.png','PANEL_ANCHORS_MOVED_DOWN')
    def test_blank(self):
        self.check('panel-base.png','blank.png','PANEL_INSUFFICIENT_ANCHORS')
    def test_bound_output(self):
        import hashlib,json
        path=ROOT/'panel-base.png'
        p=subprocess.run([str(TOOL),'--panel-anchors',str(path)],capture_output=True,text=True,timeout=40)
        self.assertEqual(p.returncode,0,p.stderr[-1024:])
        data=json.loads(p.stdout)
        observed=m.positions(data,hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertGreaterEqual(len(observed),2)

if __name__=='__main__':
    unittest.main(verbosity=2)
