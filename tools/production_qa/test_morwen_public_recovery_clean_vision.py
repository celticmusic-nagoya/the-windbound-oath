"""Exercise the exact macOS Vision code on synthetic images, not GUI mocks."""
import math
import os
from pathlib import Path
import subprocess
import sys
import unittest

# The workflow supplies newly compiled, credential-free tools and fixtures.
if sys.platform != "darwin" or len(sys.argv) != 3:
    raise SystemExit("macOS synthetic fixture test only")
ROW=Path(sys.argv[1]).resolve()
ROOT=Path(sys.argv[2]).resolve()
sys.argv=sys.argv[:1]

# Ignore only the exact observed macOS driver diagnostic, never arbitrary stderr.
DRIVER_WARNING='IOServiceMatchingfailed for: AppleM2ScalerParavirtDriver'
def reason_lines(stderr):
    return [line for line in stderr.splitlines() if line != DRIVER_WARNING]

class RealVisionFixtureTests(unittest.TestCase):
    def run_tool(self,args):
        p=subprocess.run([str(x) for x in args],capture_output=True,text=True,timeout=40)
        # Synthetic inputs only. Bounded stderr is safe and distinguishes crashes.
        self.assertLessEqual(len(p.stdout),16384)
        print(f"FIXTURE_PROCESS_EXIT {p.returncode}",flush=True)
        return p

    def assert_exit(self,p,expected):
        self.assertEqual(p.returncode,expected,
                         f"stdout={p.stdout[-2048:]} stderr={p.stderr[-2048:]}")

    def test_full_frame_qualified_ocr_path(self):
        code='import Foundation; import Vision; let r=VNRecognizeTextRequest(); r.recognitionLevel = .accurate; try VNImageRequestHandler(url:URL(fileURLWithPath:CommandLine.arguments[1])).perform([r]); for o in r.results ?? [] { print(o.topCandidates(1).first?.string ?? "") }'
        p=self.run_tool(["swift","-e",code,ROOT/"target.png"])
        self.assert_exit(p,0)
        self.assertIn("Head Size",p.stdout)
        self.assertIn("0.000",p.stdout)

    def test_dual_scale_unique_target(self):
        p=self.run_tool([ROW,ROOT/"target.png","^Head Size$"])
        self.assert_exit(p,0)
        self.assertEqual(reason_lines(p.stderr),[])
        value,x,y=p.stdout.split()
        self.assertEqual(value,"0.000")
        self.assertTrue(.90<float(x)<1)
        self.assertTrue(.45<float(y)<.60)

    def test_blank_returns_known_reason(self):
        p=self.run_tool([ROW,ROOT/"blank.png","^Head Size$"])
        self.assert_exit(p,2)
        self.assertEqual(reason_lines(p.stderr),["ROW_LABEL_ABSENT"])
        self.assertEqual(p.stdout.strip(),"")

    def test_wrong_resolution_returns_known_reason(self):
        p=self.run_tool([ROW,ROOT/"wrong-size.png","^Head Size$"])
        self.assert_exit(p,2)
        self.assertEqual(reason_lines(p.stderr),["ROW_IMAGE_INVALID"])

    def test_local_focus_change(self):
        p=self.run_tool([ROW,"--field-focus",ROOT/"target.png",ROOT/"field-focus.png","0.50"])
        self.assert_exit(p,0)
        self.assertEqual(p.stdout.strip(),"FIELD_LOCAL_CHANGE")
    def test_unchanged_field_not_focus(self):
        p=self.run_tool([ROW,"--field-focus",ROOT/"target.png",ROOT/"target.png","0.50"])
        self.assert_exit(p,0)
        self.assertEqual(p.stdout.strip(),"FIELD_FOCUS_UNCONFIRMED")
    def test_shifted_row_not_focus(self):
        p=self.run_tool([ROW,"--field-focus",ROOT/"target.png",ROOT/"field-shift.png","0.50"])
        self.assert_exit(p,0)
        self.assertEqual(p.stdout.strip(),"FIELD_FOCUS_UNCONFIRMED")
    def test_actual_viewport_equal(self):
        p=self.run_tool([ROW,"--compare-viewport",ROOT/"blank.png",ROOT/"blank.png"])
        self.assert_exit(p,0)
        self.assertEqual(float(p.stdout),0)

    def test_actual_viewport_changed(self):
        p=self.run_tool([ROW,"--compare-viewport",ROOT/"blank.png",ROOT/"changed.png"])
        self.assert_exit(p,0)
        d=float(p.stdout)
        self.assertTrue(math.isfinite(d) and .1<d<=1)

if __name__=="__main__":
    unittest.main(verbosity=2)
