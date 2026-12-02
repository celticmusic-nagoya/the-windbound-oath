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

def main():
    if len(sys.argv) not in (2,3,4):
        raise SystemExit(2)
    texts=[Path(p).read_text(encoding='utf-8') for p in sys.argv[1:]]
    print(choose_scroll(texts[0], *(anchors(s) for s in texts[1:])))

if __name__=='__main__':
    main()
