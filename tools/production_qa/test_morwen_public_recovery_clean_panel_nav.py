"""Synthetic label fixtures. They are not screenshots from VRoid 2.16."""
import unittest
import morwen_public_recovery_clean_panel_nav as m

class BodyNavigationTests(unittest.TestCase):
    def test_above(self): self.assertEqual(m.choose_scroll("Body\nFem Height\nBody Size 0.000"),'SCROLL_DOWN_2')
    def test_below(self): self.assertEqual(m.choose_scroll("Body\nHead Width\nNeck Length"),'SCROLL_UP_2')
    def test_height(self): self.assertEqual(m.choose_scroll("Model's Height : 161.2 cm"),'SCROLL_DOWN_2')
    def test_visible(self): self.assertEqual(m.choose_scroll("Head Size 0.000"),'HOLD_VISIBLE_TARGET')
    def test_missing_target_between_neighbors(self): self.assertEqual(m.choose_scroll("Body Size\nHead Width"),'HOLD_TARGET_BETWEEN_ANCHORS')
    def test_wrong_panel(self): self.assertEqual(m.choose_scroll("Face Sets\nBody\nmodel.vroid"),'HOLD_NO_BODY_ANCHORS')
    def test_no_substring_match(self): self.assertEqual(m.anchors("Other Body Size extra"),())
    def test_stalled_once(self): self.assertEqual(m.choose_scroll("Fem Height",('Fem Height',)),'SCROLL_DOWN_4')
    def test_stalled_twice(self): self.assertEqual(m.choose_scroll("Fem Height",('Fem Height',),('Fem Height',)),'HOLD_SCROLL_NO_PROGRESS')
    def test_stalled_below(self): self.assertEqual(m.choose_scroll("Head Width",('Head Width',)),'SCROLL_UP_4')
    def test_changed(self): self.assertEqual(m.choose_scroll("Body Size",('Fem Height',),('Fem Height',)),'SCROLL_DOWN_2')
    def test_combined_value(self): self.assertEqual(m.anchors("  HEAD Size  −0.050\nNeck Length: 0.200"),('Head Size','Neck Length'))

if __name__=='__main__': unittest.main()
