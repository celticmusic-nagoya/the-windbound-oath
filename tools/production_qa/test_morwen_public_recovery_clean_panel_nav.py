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

class AdaptiveRecoveryTests(unittest.TestCase):
    editor='Body\nmodel.vroid\n'
    def test_stalled_changes_input_method(self):
        s=self.editor+'Fem Height'
        used=[]
        for a in ('ADAPT_HOVER_DOWN','ADAPT_BODY_MOUSE','ADAPT_BODY_SHORTCUT','HOLD_RECOVERY_EXHAUSTED'):
            self.assertEqual(m.recover('HOLD_SCROLL_NO_PROGRESS',s,used),a)
            used.append(a)
    def test_stalled_below(self):
        self.assertEqual(m.recover('HOLD_SCROLL_NO_PROGRESS',self.editor+'Head Width',[]),'ADAPT_HOVER_UP')
    def test_hidden_panel_recovery(self):
        s=self.editor
        self.assertEqual(m.recover('HOLD_NO_BODY_ANCHORS',s,['ADAPT_BODY_SHORTCUT','ADAPT_BODY_MOUSE']),'ADAPT_PANEL_TOGGLE')
    def test_visible_panel_not_toggled(self):
        self.assertEqual(m.recover('HOLD_NO_BODY_ANCHORS',self.editor+'Parameters',['ADAPT_BODY_SHORTCUT','ADAPT_BODY_MOUSE']),'HOLD_RECOVERY_EXHAUSTED')
    def test_ambiguous_target_reobserve(self):
        s=self.editor+'Head Size'
        self.assertEqual(m.recover('HOLD_VISIBLE_TARGET',s,[]),'ADAPT_REOBSERVE')
        self.assertEqual(m.recover('HOLD_VISIBLE_TARGET',s,['ADAPT_REOBSERVE']),'ADAPT_CLEAR_HOVER')
        self.assertEqual(m.recover('HOLD_VISIBLE_TARGET',s,['ADAPT_REOBSERVE','ADAPT_CLEAR_HOVER']),'HOLD_RECOVERY_EXHAUSTED')
    def test_modal_blocks(self):
        self.assertEqual(m.recover('HOLD_NO_BODY_ANCHORS',self.editor+'Cancel',[]),'HOLD_UNSAFE_SCREEN')
    def test_missing_document_blocks(self):
        self.assertEqual(m.recover('HOLD_NO_BODY_ANCHORS','Body',[]),'HOLD_UNSAFE_SCREEN')
    def test_no_repeat_toggle(self):
        self.assertEqual(m.recover('HOLD_NO_BODY_ANCHORS',self.editor,['ADAPT_BODY_SHORTCUT','ADAPT_BODY_MOUSE','ADAPT_PANEL_TOGGLE']),'HOLD_RECOVERY_EXHAUSTED')

class EditorGuardTests(unittest.TestCase):
    def test_plain_editor(self):
        self.assertTrue(m.editor_safe('Body\nmodel.vroid\nFem Height'))
    def test_full_window_title(self):
        self.assertTrue(m.editor_safe('Body\nVRoid Studio 2.16.0 - model.vroid\nFem Height'))
    def test_reject_wrong_or_dirty_document_titles(self):
        for title in ('VRoid Studio 2.16.0 - model.vroid.backup',
                      'VRoid Studio 2.16.0 - model.vroid*',
                      'VRoid Studio 2.16.0 - other.vroid',
                      'model.vroid.backup','model.vroid*'):
            with self.subTest(title=title):
                self.assertFalse(m.editor_safe('Body\n'+title+'\nFem Height'))
    def test_modal_with_visible_parameter(self):
        for title in ('model.vroid','VRoid Studio 2.16.0 - model.vroid'):
            with self.subTest(title=title):
                self.assertFalse(m.editor_safe('Body\n'+title+'\nFem Height\nSave As'))

class MotionAdjustmentTests(unittest.TestCase):
    def test_same_labels_real_progress(self):
        self.assertEqual(m.motion_adjust('HOLD_SCROLL_NO_PROGRESS','Fem Height','PANEL_ANCHORS_MOVED_UP'),'SCROLL_DOWN_2')
    def test_reverse_search_progress(self):
        self.assertEqual(m.motion_adjust('SCROLL_UP_4','Head Width','PANEL_ANCHORS_MOVED_DOWN'),'SCROLL_UP_2')
    def test_wrong_direction(self):
        self.assertEqual(m.motion_adjust('HOLD_SCROLL_NO_PROGRESS','Fem Height','PANEL_ANCHORS_MOVED_DOWN'),'HOLD_SCROLL_NO_PROGRESS')
    def test_unknown_motion_never_overrides(self):
        for reason in ('PANEL_MOTION_UNCERTAIN','PANEL_INSUFFICIENT_ANCHORS','PANEL_OBSERVATION_INVALID'):
            self.assertEqual(m.motion_adjust('HOLD_SCROLL_NO_PROGRESS','Fem Height',reason),'HOLD_SCROLL_NO_PROGRESS')
    def test_ambiguous_target_never_overridden(self):
        self.assertEqual(m.motion_adjust('HOLD_VISIBLE_TARGET','Head Size','PANEL_ANCHORS_MOVED_UP'),'HOLD_VISIBLE_TARGET')

if __name__=='__main__': unittest.main()
