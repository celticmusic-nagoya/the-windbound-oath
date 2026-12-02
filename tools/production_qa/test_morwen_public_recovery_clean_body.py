"""Actual shell execution against synthetic GUI commands; not macOS qualification."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

SCRIPT=Path(__file__).with_name('morwen_public_recovery_clean_body.sh')
MOCK=r'''#!/usr/bin/env python3
import hashlib,json,os,struct,sys,zlib,zipfile
from pathlib import Path
n=Path(sys.argv[0]).name
a=sys.argv[1:]
root=Path(os.environ['RUNNER_TEMP'])
mode=os.environ['TEST_MODE']
ev=Path('evidence')
with (root/'commands.jsonl').open('a') as f:
    f.write(json.dumps([n,*a])+ '\n')
def fail(): sys.exit(2)
def png(path,step):
    def chunk(tag,data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data)&0xffffffff)
    raw=(b'\0'+bytes([step%256])*1024)*768
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',1024,768,8,0,0,0,0))+
                     chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b''))
def set_state(name,value):
    (root/name).write_text(value)
def state(name,default=''):
    p=root/name
    return p.read_text() if p.exists() else default
def count_scrolls():
    p=root/'scrolls'
    return int(p.read_text()) if p.exists() else 0
def search_label():
    if mode in ('motion_progress','motion_reverse','motion_invalid'):
        return 'Head Size' if count_scrolls()>=3 else 'Fem Height\nBody Size'
    if mode=='panel_recover':
        return 'Head Size' if (root/'panel_open').exists() else ''
    if mode=='modal_scroll':
        return 'Fem Height\nSave As'
    return None
if n=='sleep': pass
elif n=='osascript':
    if mode!='focus_fail': (root/'focus_lost').unlink(missing_ok=True)
elif n=='swift':
    if a[0]=='-e':
        if 'NSWorkspace' in a[1]:
            print('com.apple.finder' if (root/'focus_lost').exists() else 'net.pixiv.vroid.macosx')
        elif 'VNRecognizeTextRequest' in a[1]:
            shot=Path(a[2]).stem
            if mode=='ocr_fail' and shot=='body-before-2': fail()
            labels={'body-save-menu':'Save\nSave As','body-reopen-menu':'Save As\nBack to model selection',
                    'body-home':'Recently Edited\nOpen','body-open':'Documents\nCancel\nmodel.vroid',
                    'body-open-selected':'Documents\nCancel\nmodel.vroid'}
            if shot=='body-before':
                labels[shot]='Body\nVRoid Studio 2.16.0 - model.vroid\n'+('Head Size' if mode=='initial_target' else 'Neck Length' if mode=='below_target' else '' if mode=='wrong_panel' else 'Fem Height')
            elif shot=='body-before-1':
                labels[shot]='Body\nVRoid Studio 2.16.0 - model.vroid\n'+('Fem Height' if mode in ('stalled_scroll','adaptive_scroll') else '' if mode=='wrong_panel' else 'Body Size')
            elif shot.startswith('body-before-'):
                labels[shot]='Body\nVRoid Studio 2.16.0 - model.vroid\n'+('Fem Height' if mode=='stalled_scroll' or (mode=='adaptive_scroll' and shot=='body-before-2') else '' if mode=='wrong_panel' else 'Head Size')
            if shot=='body-before' or shot.startswith('body-before-'):
                label=search_label()
                if label is not None: labels[shot]='Body\nVRoid Studio 2.16.0 - model.vroid\n'+label
            if shot=='body-pre-edit' and mode=='modal_preedit':
                labels[shot]='Body\nVRoid Studio 2.16.0 - model.vroid\nHead Size\nSave As'
            if shot=='body-pre-edit' and mode=='wrong_doc_preedit':
                labels[shot]='Body\nVRoid Studio 2.16.0 - model.vroid.backup\nHead Size'
            print(labels.get(shot,'Body\nVRoid Studio 2.16.0 - model.vroid'))
        else: fail()
    elif a[0].endswith('vroid-click.swift'):
        with zipfile.ZipFile(Path.home()/'Documents/model.vroid','w') as z: z.writestr('v1model/data.bin',b'edited synthetic')
    elif not a[0].endswith('vroid-clean-home-click.swift'): fail()
elif n=='pbcopy':
    set_state('clipboard',sys.stdin.read())
elif n=='two-gui':
    if a[0] in ('click','double-click') and a[1:3]==['.95','.50']:
        set_state('field_focus','yes' if mode!='field_no_focus' and (mode!='field_double_click' or a[0]=='double-click') else 'no')
    elif a[0]=='key' and state('field_focus')=='yes':
        if a[1:]==['0','cmd']: set_state('typed','')
        elif a[1:]==['9','cmd']: set_state('typed',state('clipboard') if mode!='paste_mismatch' else '0.000')
        elif a[1:]==['36']: set_state('field_focus','no')
        elif len(a)==2:
            chars=dict(zip(('29','18','19','20','21','23','22','26','28','25','47','27'),'0123456789.-'))
            if a[1] in chars and mode not in ('paste_recover','paste_mismatch'):
                set_state('typed',state('typed')+chars[a[1]])
    elif a[:2]==['vroid-shortcut','cancel']:
        set_state('field_focus','no');set_state('typed','')
    elif a[0]=='scroll' and a[3] in ('-2','2','-4','4'):
        p=root/'scrolls'; v=int(p.read_text())+1 if p.exists() else 1; p.write_text(str(v))
        if v==2 and mode in ('focus_recover','focus_fail'): (root/'focus_lost').touch()
        if mode=='adaptive_scroll' and v==1: sys.exit(2)
    elif a[:2]==['vroid-shortcut','parameter-panel'] and mode=='panel_recover':
        (root/'panel_open').touch()
    elif a[0]=='screenshot':
        shot=Path(a[1]).stem
        if shot=='body-before-2' and mode in ('shot_recover','shot_fail'): fail()
        if mode in ('motion_progress','motion_reverse','motion_invalid','panel_recover','modal_scroll'):
            png(Path(a[1]),count_scrolls())
        else:
            Path(a[1]).write_text('synthetic screenshot')
    elif a[0]=='slider': fail()
elif n=='screencapture':
    if mode=='shot_fail': fail()
    Path(a[1]).write_text('alternate synthetic screenshot')
elif n=='clean-body-row':
    if a[0]=='--field-focus':
        print('FIELD_LOCAL_CHANGE' if state('field_focus')=='yes' else 'FIELD_FOCUS_UNCONFIRMED')
        sys.exit(0)
    if a[0]=='--panel-anchors':
        if mode=='motion_invalid': fail()
        path=Path(a[1])
        shot=path.stem
        step=int(shot.rsplit('-',1)[1]) if shot.rsplit('-',1)[1].isdigit() else 0
        delta=step*(24 if mode=='motion_reverse' else -24)
        print(json.dumps(dict(screen_px=[1024,768],screenshot_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
              matches=[dict(label=label,x=780,y=y+delta,w=100,h=18)
                       for label,y in [('Fem Height',300),('Body Size',400)]])))
        sys.exit(0)
    if a[0]=='--compare-viewport':
        idx=int(Path(a[2]).stem.rsplit('-',1)[1])
        previous=int(Path(a[1]).stem.rsplit('-',1)[1])
        if mode=='camera_no_change': print('0.00000000')
        elif idx==3 and previous==0: print('0.00200000')
        else: print('0.02500000')
        sys.exit(0)
    assert a[1]=='^Head Size$'
    shot=Path(a[0]).stem
    if mode in ('driver_warning','driver_warning_unknown','driver_warning_duplicate','driver_warning_wrong_exit'):
        print('IOServiceMatchingfailed for: AppleM2ScalerParavirtDriver',file=sys.stderr)
        if mode!='driver_warning':
            print('ROW_LABEL_ABSENT',file=sys.stderr)
            if mode=='driver_warning_unknown': print('unexpected stderr',file=sys.stderr)
            if mode=='driver_warning_duplicate': print('ROW_LABEL_ABSENT',file=sys.stderr)
            sys.exit(7 if mode=='driver_warning_wrong_exit' else 2)
    if mode=='unexpected_locator':
        print('unclassified synthetic failure',file=sys.stderr);sys.exit(7)
    if shot.startswith('body-before') and search_label() is not None:
        if search_label()!='Head Size':
            print('ROW_LABEL_ABSENT',file=sys.stderr);fail()
        print('0.000 .95 .50');sys.exit(0)
    if (shot in ('body-before-0','body-before-1') and mode!='initial_target') or mode in ('no_row','stalled_scroll','wrong_panel') or (mode=='adaptive_scroll' and shot=='body-before-2'):
        print('ROW_LABEL_ABSENT',file=sys.stderr);fail()
    if shot=='body-pre-edit' and mode=='stale_value':
        print('0.010 .95 .50');sys.exit(0)
    if shot=='body-pre-edit' and mode=='stale_coordinates':
        print('0.000 .97 .50');sys.exit(0)
    if shot in ('body-edit-typed','body-edit-pasted'):
        print((state('typed') or '0.000')+' .95 .50');sys.exit(0)
    if shot=='body-head-after':
        if mode=='readback_missing': print('ROW_VALUE_ABSENT',file=sys.stderr);fail()
        print(('0.020' if mode=='wrong_value' else '0.050')+' .95 .50')
    elif shot.startswith('body-reopened-panel'):
        print(('0.020' if mode=='wrong_reopen' else '0.050')+' .95 .50')
    else: print(('0.00' if mode=='short_decimal' else '0.000')+' .95 .50')
else: fail()
'''

class BodyShellTests(unittest.TestCase):
    def execute(self,mode,expected=None):
        with tempfile.TemporaryDirectory() as t:
            base=Path(t); runner=base/'runner'; runner.mkdir()
            home=base/'home'; docs=home/'Documents'; docs.mkdir(parents=True)
            work=runner/'morwen-clean-test'; ev=work/'evidence'; ev.mkdir(parents=True)
            doc=docs/'model.vroid'
            with zipfile.ZipFile(doc,'w') as z: z.writestr('v1model/data.bin',b'standard synthetic')
            original=doc.read_bytes()
            (ev/'model.vroid').write_bytes(original)
            (ev/'clean-start-status.txt').write_text('FRESH_STANDARD_NATIVE_SAVED_REOPENED_REVIEW_REQUIRED\n')
            bin=base/'bin'; bin.mkdir()
            for name in ('two-gui','clean-body-row','sleep','swift','osascript','screencapture','pbcopy'):
                p=(runner if name in ('two-gui','clean-body-row') else bin)/name
                p.write_text(MOCK);p.chmod(0o755)
            env=dict(os.environ,HOME=str(home),RUNNER_TEMP=str(runner),RUNNER_OS='macOS',
                     DEST_TOKEN='',GH_TOKEN='',GITHUB_TOKEN='',TEST_MODE=mode,PATH=str(bin)+os.pathsep+os.environ['PATH'])
            result=subprocess.run(['bash',str(SCRIPT)],cwd=work,env=env,capture_output=True,text=True,timeout=90)
            self.assertTrue((runner/'commands.jsonl').is_file(),(mode,result.returncode,result.stderr,result.stdout))
            calls=[json.loads(x) for x in (runner/'commands.jsonl').read_text().splitlines()]
            stage=(ev/'body-stage.txt').read_text().strip()
            self.assertEqual((ev/'model.vroid').read_bytes(),original)
            self.assertFalse(any(a[:2]==['two-gui','text'] for a in calls))
            edits=[a for a in calls if a[:2]==['two-gui','key'] and
                   (a[2:] in (['9','cmd'],['29'],['47'],['23'],['27']))]
            expected_keys=[['two-gui','key',k] for k in ('29','47','29','23','29')]
            saves=[a for a in calls if a[0]=='swift' and a[1].endswith('vroid-click.swift')]
            self.assertFalse(any(a[:2]==['two-gui','slider'] for a in calls))
            if expected is None:
                self.assertEqual(result.returncode,0,(mode,stage,result.stderr))
                self.assertEqual(stage,'BODY_FIRST_MORPH_SAVED_REOPENED')
                self.assertEqual(edits,expected_keys+([['two-gui','key','9','cmd']] if mode=='paste_recover' else []))
                self.assertTrue((ev/'body-edit-typed.png').is_file())
                self.assertEqual(len(saves),1)
                self.assertFalse(any(a[:3] in (['two-gui','vroid-shortcut','turn-left'],['two-gui','vroid-shortcut','turn-right']) for a in calls))
                self.assertEqual(doc.read_bytes(),(ev/'body-candidate.vroid').read_bytes())
                self.assertNotEqual(doc.read_bytes(),original)
                self.assertEqual(json.loads((ev/'body-morph.json').read_text())['reopened'],.05)
                if mode in ('camera_changed','camera_no_change'):
                    start=len(calls)
                    camera=subprocess.run(['bash',str(SCRIPT),'--observe-camera'],cwd=work,env=env,capture_output=True,text=True,timeout=90)
                    self.assertEqual(camera.returncode,0,camera.stderr)
                    extra=[json.loads(x) for x in (runner/'commands.jsonl').read_text().splitlines()][start:]
                    self.assertEqual((ev/'body-stage.txt').read_text().strip(),'BODY_FIRST_MORPH_SAVED_REOPENED')
                    self.assertEqual(doc.read_bytes(),(ev/'body-candidate.vroid').read_bytes())
                    self.assertFalse(any(a[:2]==['two-gui','text'] for a in extra))
                    rows=(ev/'camera-observations.tsv').read_text().splitlines()
                    stop='HOLD_NO_CHANGE' if mode=='camera_no_change' else 'RETURN_SIMILAR_UNVERIFIED'
                    self.assertEqual((ev/'camera-stage.txt').read_text().strip(),stop)
                    self.assertEqual(len(rows),2 if mode=='camera_no_change' else 4)
                    # Assert each real input is followed by a capture and both comparisons before the next input.
                    indices=[i for i,a in enumerate(extra) if a[:3]==['two-gui','vroid-shortcut','turn-left']]
                    self.assertEqual(len(indices),len(rows)-1)
                    for j,i in enumerate(indices):
                        batch=extra[i+1:indices[j+1] if j+1<len(indices) else len(extra)]
                        self.assertTrue(any(a[:2]==['two-gui','screenshot'] for a in batch))
                        self.assertEqual(sum(a[:2]==['clean-body-row','--compare-viewport'] for a in batch),2)
            else:
                self.assertNotEqual(result.returncode,0,(mode,stage))
                self.assertEqual(stage,expected)
                if mode=='wrong_reopen':
                    self.assertEqual(len(saves),1)
                else:
                    self.assertEqual(saves,[])
                    self.assertEqual(doc.read_bytes(),original)
                if mode in ('focus_fail','shot_fail','ocr_fail','no_row','stalled_scroll','wrong_panel','modal_scroll','modal_preedit','wrong_doc_preedit','short_decimal','unexpected_locator','driver_warning_unknown','driver_warning_duplicate','driver_warning_wrong_exit','stale_value','stale_coordinates'):
                    self.assertEqual(edits,[])
            if mode in ('focus_recover','focus_fail'):
                self.assertEqual(sum(a[0]=='osascript' for a in calls),1)
            if mode in ('shot_recover','shot_fail'):
                self.assertEqual(sum(a[0]=='screencapture' for a in calls),1)
            scroll_calls=[a for a in calls if a[:2]==['two-gui','scroll']]
            # Synthetic test for both actual emitted wheel routes, based on the
            # independently reviewed Parameters list bounds at 1024x768.
            for a in scroll_calls:
                self.assertIn(tuple(a[2:4]),(('0.76','0.83'),('0.80','0.74')))
                self.assertTrue(744 <= float(a[2])*1024 < 930)
                self.assertTrue(480 < float(a[3])*768 < 651)
            scrolls=[a[4] for a in scroll_calls]
            if mode=='initial_target': self.assertEqual(scrolls,[])
            if mode=='below_target': self.assertEqual(scrolls,['2','-2'])
            if mode=='wrong_panel':
                self.assertEqual(scrolls,[])
                self.assertEqual((ev/'body-nav-reason.txt').read_text().strip(),'HOLD_RECOVERY_EXHAUSTED')
                self.assertTrue(any(a[:3]==['two-gui','vroid-shortcut','parameter-panel'] for a in calls))
                self.assertTrue(any(a[:2]==['two-gui','click-label'] and a[-2:] == ['Body','model.vroid'] for a in calls))
            if mode=='stalled_scroll':
                self.assertEqual(scrolls,['-2','-4','-4'])
                self.assertEqual((ev/'body-nav-reason.txt').read_text().strip(),'HOLD_RECOVERY_EXHAUSTED')
                self.assertTrue(any(a[:4]==['two-gui','move','0.80','0.74'] for a in calls))
            if mode=='adaptive_scroll':
                self.assertEqual(scrolls,['-2','-4','-4'])
                self.assertEqual([tuple(a[2:4]) for a in scroll_calls],
                                 [('0.76','0.83'),('0.76','0.83'),('0.80','0.74')])
                self.assertTrue(any(a[:4]==['two-gui','scroll','0.80','0.74'] for a in calls))
                trace=(ev/'body-nav-actions.tsv').read_text().splitlines()
                self.assertIn('body-before\\tSCROLL_DOWN_2\\t2'.replace('\\t','\t'),trace)
                self.assertIn('body-before-2\\tADAPT_HOVER_DOWN\\t0'.replace('\\t','\t'),trace)
            if mode in ('motion_progress','motion_reverse','motion_invalid'):
                trace=(ev/'body-panel-motion.tsv').read_text().splitlines()
                expected_motion={'motion_progress':'PANEL_ANCHORS_MOVED_UP',
                                 'motion_reverse':'PANEL_ANCHORS_MOVED_DOWN',
                                 'motion_invalid':'PANEL_OBSERVATION_INVALID'}[mode]
                self.assertEqual(trace[:2],[f'body-before-{i}\t{expected_motion}' for i in (1,2)])
                self.assertEqual(scrolls,['-2','-2','-2'] if mode=='motion_progress' else ['-2','-4','-4'])
                if mode=='motion_progress':
                    # Navigation should not need an alternate hover when anchors
                    # are moving coherently. The later field-focus probe must move
                    # onto the value field, so scope the old assertion to search.
                    boundary=next(i for i,a in enumerate(calls) if
                                  a[:2]==['two-gui','screenshot'] and Path(a[2]).stem=='body-pre-edit')
                    self.assertFalse(any(a[:2]==['two-gui','move'] for a in calls[:boundary]))
                    self.assertEqual([a for a in calls[boundary:] if a[:2]==['two-gui','move']],
                                     [['two-gui','move','.95','.50']])
                else:
                    self.assertTrue(any(a[:4]==['two-gui','scroll','0.80','0.74'] for a in calls))
            if mode=='panel_recover':
                self.assertEqual(scrolls,[])
                self.assertEqual(sum(a[:3]==['two-gui','vroid-shortcut','parameter-panel'] for a in calls),1)
                self.assertTrue(any(a[:2]==['two-gui','click-label'] and a[-2:]==['Body','model.vroid'] for a in calls))
            if mode=='modal_scroll':
                self.assertEqual(scrolls,[])
                self.assertEqual((ev/'body-nav-reason.txt').read_text().strip(),'HOLD_UNSAFE_SCREEN')
            if mode in ('modal_preedit','wrong_doc_preedit'):
                self.assertFalse(any(a[:2]==['two-gui','click'] for a in calls))
                self.assertFalse(any(a[:2]==['two-gui','key'] for a in calls))
                self.assertFalse(any(a[:2]==['clean-body-row','evidence/body-pre-edit.png'] for a in calls))
                self.assertTrue((ev/'body-pre-edit.png').is_file())
            if mode in ('field_double_click','field_no_focus'):
                self.assertEqual(sum(a[:2]==['two-gui','double-click'] for a in calls),1)
                self.assertTrue((ev/'body-edit-focus-2.png').is_file())
            if mode=='field_no_focus':
                self.assertEqual(edits,[])
                self.assertFalse(any(a[:3]==['two-gui','key','36'] for a in calls))
            if mode in ('paste_recover','paste_mismatch'):
                self.assertEqual(sum(a[:3]==['two-gui','vroid-shortcut','cancel'] for a in calls),1)
                self.assertEqual(sum(a[0]=='pbcopy' for a in calls),1)
                self.assertTrue((ev/'body-edit-pasted.png').is_file())
                if mode=='paste_mismatch':
                    self.assertFalse(any(a[:3]==['two-gui','key','36'] for a in calls))
            if mode=='unexpected_locator':
                self.assertEqual((ev/'body-row-reason.txt').read_text().strip(),'ROW_UNEXPECTED_EXIT')
                self.assertEqual((ev/'body-locator-attempts.tsv').read_text(),'body-before-0\t7\tROW_UNEXPECTED_EXIT\n')
            if mode=='readback_missing':
                self.assertEqual((ev/'body-row-reason.txt').read_text().strip(),'ROW_VALUE_ABSENT')
            if mode=='driver_warning':
                rows=(ev/'body-locator-attempts.tsv').read_text().splitlines()
                self.assertEqual(rows[:2],['body-before-0\t2\tROW_LABEL_ABSENT','body-before-1\t2\tROW_LABEL_ABSENT'])
            if mode in ('driver_warning_unknown','driver_warning_duplicate','driver_warning_wrong_exit'):
                self.assertEqual(scrolls,[])
                self.assertEqual((ev/'body-row-reason.txt').read_text().strip(),'ROW_UNEXPECTED_EXIT')

    def test_driver_warning_recoverable(self): self.execute('driver_warning')
    def test_driver_warning_unknown_stops(self): self.execute('driver_warning_unknown','BODY_HEAD_SIZE_LOCATE')
    def test_driver_warning_duplicate_stops(self): self.execute('driver_warning_duplicate','BODY_HEAD_SIZE_LOCATE')
    def test_driver_warning_wrong_exit_stops(self): self.execute('driver_warning_wrong_exit','BODY_HEAD_SIZE_LOCATE')
    def test_unexpected_locator_stops_before_scroll(self): self.execute('unexpected_locator','BODY_HEAD_SIZE_LOCATE')
    def test_already_visible_no_scroll(self): self.execute('initial_target')
    def test_below_target_scrolls_up(self): self.execute('below_target')
    def test_unknown_panel_no_scroll(self): self.execute('wrong_panel','BODY_HEAD_SIZE_LOCATE')
    def test_alternate_scroll_recovers(self): self.execute('adaptive_scroll')
    def test_actual_shell_motion_progress(self): self.execute('motion_progress')
    def test_actual_shell_reverse_motion_recovers(self): self.execute('motion_reverse')
    def test_actual_shell_observation_failure_recovers(self): self.execute('motion_invalid')
    def test_actual_shell_panel_toggle_recovers(self): self.execute('panel_recover')
    def test_modal_during_search_no_scroll(self): self.execute('modal_scroll','BODY_HEAD_SIZE_LOCATE')
    def test_stalled_scroll_bounded(self): self.execute('stalled_scroll','BODY_HEAD_SIZE_LOCATE')
    def test_modal_after_target_found_no_mutation(self): self.execute('modal_preedit','BODY_HEAD_SIZE_EDIT')
    def test_wrong_document_after_target_found_no_mutation(self): self.execute('wrong_doc_preedit','BODY_HEAD_SIZE_EDIT')
    def test_stale_value_no_mutation(self): self.execute('stale_value','BODY_HEAD_SIZE_EDIT')
    def test_stale_coordinates_no_mutation(self): self.execute('stale_coordinates','BODY_HEAD_SIZE_EDIT')
    def test_camera_feedback(self): self.execute('camera_changed')
    def test_camera_no_change_stops(self): self.execute('camera_no_change')
    def test_complete_once(self): self.execute('ok')
    def test_double_click_focus_recovery(self): self.execute('field_double_click')
    def test_unconfirmed_focus_no_numeric_keys(self): self.execute('field_no_focus','BODY_HEAD_SIZE_EDIT')
    def test_key_mismatch_paste_recovers(self): self.execute('paste_recover')
    def test_paste_mismatch_no_commit(self): self.execute('paste_mismatch','BODY_HEAD_SIZE_EDIT')
    def test_focus_recovered(self): self.execute('focus_recover')
    def test_focus_still_lost(self): self.execute('focus_fail','CAPTURE_FOCUS_body-before-2')
    def test_alternate_screenshot(self): self.execute('shot_recover')
    def test_both_screenshot_routes_fail(self): self.execute('shot_fail','CAPTURE_FALLBACK_body-before-2')
    def test_ocr_failure_separate(self): self.execute('ocr_fail','CAPTURE_OCR_body-before-2')
    def test_no_unique_row(self): self.execute('no_row','BODY_HEAD_SIZE_LOCATE')
    def test_short_decimal_rejected(self): self.execute('short_decimal','BODY_HEAD_SIZE_EDIT')
    def test_readback_reason(self): self.execute('readback_missing','BODY_HEAD_SIZE_READBACK')
    def test_wrong_value_no_save(self): self.execute('wrong_value','BODY_HEAD_SIZE_READBACK')
    def test_reopen_mismatch_no_completion(self): self.execute('wrong_reopen','BODY_REOPEN_VALUE')

if __name__=='__main__':
    unittest.main()
