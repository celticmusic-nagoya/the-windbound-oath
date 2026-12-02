"""Version-bound, read-only navigation policy for VRoid body parameter search.

The ordered label hints come from third-party 2.14.0 observations, not a
qualified 2.16.0 macOS map. They steer scrolling only. A target may be edited
only after the existing dual-scale locator uniquely identifies it.
"""
import re
import sys
from pathlib import Path

ABOVE = ('Model\'s Height', 'Fem Height', 'Masc Height', 'Body Size')
TARGET = 'Head Size'
BELOW = ('Head Width', 'Head Tip (Y)', 'Neck Length', 'Neck Thickness',
         'Neck Width', 'Soften Collarbone', "Show Adam's Apple", 'Shoulder Width')
LABELS = (*ABOVE, TARGET, *BELOW)
MAX_STEPS = 8

def normalized(s):
    return ' '.join(s.replace('’', "'").replace('−', '-').casefold().split())

def anchors(text):
    lines = [normalized(s) for s in text.splitlines()]
    result=[]
    for label in LABELS:
        key=normalized(label)
        # OCR may combine a label and its numeric value on one line.
        pattern=re.escape(key)+r'(?:\s*:\s*|\s+)[+-]?\d+(?:\.\d+)?(?:\s*cm)?'
        if any(s==key or re.fullmatch(pattern,s) for s in lines):
            result.append(label)
    return tuple(result)

def choose_scroll(current, previous=(), previous2=()):
    """Return a bounded next navigation action, never permission to edit."""
    visible=anchors(current)
    if not visible:
        return 'HOLD_NO_BODY_ANCHORS'
    if TARGET in visible:
        return 'HOLD_VISIBLE_TARGET'
    above=any(v in ABOVE for v in visible)
    below=any(v in BELOW for v in visible)
    if above and below:
        return 'HOLD_TARGET_BETWEEN_ANCHORS'
    if not (above or below):
        return 'HOLD_NO_BODY_ANCHORS'
    if previous and visible==previous:
        if previous2 and visible==previous2:
            return 'HOLD_SCROLL_NO_PROGRESS'
        # One bounded larger step when the visible parameter set did not change.
        return 'SCROLL_DOWN_4' if above else 'SCROLL_UP_4'
    return 'SCROLL_DOWN_2' if above else 'SCROLL_UP_2'

RECOVERY_ACTIONS = ('ADAPT_HOVER_DOWN', 'ADAPT_HOVER_UP', 'ADAPT_BODY_SHORTCUT', 'ADAPT_BODY_MOUSE', 'ADAPT_PANEL_TOGGLE', 'ADAPT_REOBSERVE', 'ADAPT_CLEAR_HOVER', 'HOLD_RECOVERY_EXHAUSTED', 'HOLD_UNSAFE_SCREEN')
def editor_safe(current):
    lines={normalized(s) for s in current.splitlines()}
    # VRoid 2.16.0 can expose the complete window title as one OCR line.
    title=any(s=='model.vroid' or re.fullmatch(r'vroid studio \d+(?:\.\d+){1,3} - model\.vroid',s)
              for s in lines)
    return ('body' in lines and title
            and not lines.intersection({'cancel','save as','save changes','recently edited','open'}))

def recover(reason, current, used):
    """Only reversible UI navigation; never a parameter edit.
    A missing observation is not failure of the task. Different recovery
    mechanisms are attempted once per search, with a fresh capture after each.
    """
    lines={normalized(s) for s in current.splitlines()}
    if not editor_safe(current):
        return 'HOLD_UNSAFE_SCREEN'
    if reason=='HOLD_SCROLL_NO_PROGRESS':
        a=anchors(current)
        direction='ADAPT_HOVER_DOWN' if any(v in ABOVE for v in a) else 'ADAPT_HOVER_UP'
        options=(direction,'ADAPT_BODY_MOUSE','ADAPT_BODY_SHORTCUT')
    elif reason=='HOLD_NO_BODY_ANCHORS':
        options=('ADAPT_BODY_SHORTCUT','ADAPT_BODY_MOUSE')
        if 'parameters' not in lines and not anchors(current):
            options+=('ADAPT_PANEL_TOGGLE',)
    elif reason in ('HOLD_VISIBLE_TARGET','HOLD_TARGET_BETWEEN_ANCHORS'):
        options=('ADAPT_REOBSERVE','ADAPT_CLEAR_HOVER')
    else:
        return reason
    return next((a for a in options if a not in used),'HOLD_RECOVERY_EXHAUSTED')

def motion_adjust(action, current, motion):
    """A consistent displacement can invalidate a label-only stall.
    Never override ambiguous targets, unsafe editor state or reverse motion.
    """
    visible=anchors(current)
    above=any(v in ABOVE for v in visible)
    below=any(v in BELOW for v in visible)
    if action not in ('SCROLL_DOWN_4','SCROLL_UP_4','HOLD_SCROLL_NO_PROGRESS') or TARGET in visible or above==below:
        return action
    if above and motion=='PANEL_ANCHORS_MOVED_UP':
        return 'SCROLL_DOWN_2'
    if below and motion=='PANEL_ANCHORS_MOVED_DOWN':
        return 'SCROLL_UP_2'
    return action

def main():
    if len(sys.argv)==3 and sys.argv[1]=='--editor-safe':
        raise SystemExit(0 if editor_safe(Path(sys.argv[2]).read_text(encoding='utf-8')) else 1)
    if len(sys.argv)==5 and sys.argv[1]=='--motion':
        print(motion_adjust(sys.argv[2],Path(sys.argv[3]).read_text(encoding='utf-8'),sys.argv[4]))
        return
    if len(sys.argv)>=4 and sys.argv[1]=='--recover':
        print(recover(sys.argv[2],Path(sys.argv[3]).read_text(encoding='utf-8'),sys.argv[4:]))
        return
    if len(sys.argv) not in (2,3,4):
        raise SystemExit(2)
    texts=[Path(p).read_text(encoding='utf-8') for p in sys.argv[1:]]
    print(choose_scroll(texts[0], *(anchors(s) for s in texts[1:])))

if __name__=='__main__':
    main()
