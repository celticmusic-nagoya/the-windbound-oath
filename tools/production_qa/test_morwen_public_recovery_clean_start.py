"""Linux mocked command-sequence tests; no VRoid or macOS execution."""
from pathlib import Path
import tempfile, os, subprocess, sys, zipfile
SCRIPT = Path(__file__).with_name('morwen_public_recovery_clean_start.sh')
MOCK = r'''#!/usr/bin/python3
import os,sys,pathlib,zipfile
n=pathlib.Path(sys.argv[0]).name; a=sys.argv[1:]
root=pathlib.Path(os.environ['RUNNER_TEMP']); state=root/'state'; mode=os.environ.get('TEST_MODE','ok'); docs=pathlib.Path(os.environ['HOME'])/'Documents'
s=state.read_text() if state.exists() else 'home'
def move(expected,new):
    if s!=expected: raise RuntimeError((s,expected,new,a))
    state.write_text(new)
if n=='git': print('abdb65aeebc9ade3bbebaba7dabb5599d7d1d55c')
elif n=='plistbuddy': print('2.16.0')
elif n in ('codesign','sleep'): pass
elif n=='osascript': print('VRoid Studio')
elif n=='swift' and a[0]=='-e':
    if 'NSWorkspace' in a[1]:
        print('com.apple.finder' if mode=='wrong_focus' else 'net.pixiv.vroid.macosx')
    elif 'VNRecognizeTextRequest' in a[1]:
        ss=pathlib.Path(a[2]).read_text(); print({'home':{'combined_home':'Recently Edited\nSample Models\nNew • Open','recent_only':'Recently Edited\nNew Open','unknown_home':'Unknown dialog','ambiguous_home':'Recently Edited\nNew\nNew Open','modal_home':'Recently Edited\nNew Open\nCancel'}.get(mode,'Recently Edited\nSample Models\nNew\nOpen'),'base':'Select a base to start with\nFem' if mode!='wrong_base' else 'Unknown dialog','editor':'Untitled*\nFace Sets','menu':'Save\nSave As','save':'Save As:\nmodel\nDocuments\nSave','saved':'model.vroid*\nFace Sets' if mode=='dirty' else 'model.vroid\nFace Sets','reopen_menu':'Save As\nBack to model selection','reopen_home':'Recently Edited\nNew Open','open':'Documents\nCancel\nmodel.vroid','selected':'Documents\nCancel\nmodel.vroid','reopened':'model.vroid\nFace Sets'}[ss])
    else: raise RuntimeError(a)
elif n=='swift' and a[0].endswith('vroid-clean-home-click.swift'):
    assert len(a)==3
    if mode=='ambiguous_home' or mode=='modal_home': sys.exit(2)
    if a[2]=='New': move('home','base')
    elif a[2]=='Open': move('reopen_home','open')
    else: raise RuntimeError(a)
elif n=='swift':
    assert len(a)==4
    label=a[2]; anchor=a[3]
    if label=='New': move('home','base')
    elif label=='Fem': move('base','editor')
    elif label=='Save' and s=='menu':
        move('menu','save')
        if mode=='pre_save_collision':(docs/'model.vroid').write_bytes(b'existing')
    elif label=='Save' and s=='save':
        move('save','saved')
        if mode!='no_output':
            with zipfile.ZipFile(docs/'model.vroid','w') as z:z.writestr('v1model/data.bin',b'new mock data')
    else: raise RuntimeError((s,a))
elif n=='two-gui':
    cmd=a[0]
    if cmd=='screenshot': pathlib.Path(a[1]).write_text(s)
    elif cmd=='ocr': raise RuntimeError('old joined-label OCR must not be used')
    elif cmd=='click':
        if s=='editor':move('editor','menu')
        else:move('saved','reopen_menu')
    elif cmd=='click-label':
        label=a[2]
        if label=='Back to model selection':move('reopen_menu','reopen_home')
        elif label=='Open':move('reopen_home','open')
        elif label=='model.vroid':move('open','selected')
        else: raise RuntimeError(a)
    elif cmd=='key':
        move('selected','reopened')
        if mode=='changed':(docs/'model.vroid').write_bytes(b'changed')
    else:raise RuntimeError(a)
else: raise RuntimeError(n)
'''

def execute(mode):
    with tempfile.TemporaryDirectory() as t:
        base=Path(t); runner=base/'runner'; runner.mkdir(); work=runner/'morwen-clean-test';work.mkdir(); home=base/'home'; docs=home/'Documents';docs.mkdir(parents=True)
        workspace=base/'workspace'; startup=workspace/'tools/production_qa/morwen_public_recovery_startup.sh'; startup.parent.mkdir(parents=True)
        startup.write_text('printf "true\\n1024 768\\n" > evidence/input-access.txt\ntouch "$RUNNER_TEMP/vroid-click.swift"\n# Preserve immutable input before attempting any GUI action.\nexit 91\n')
        app=runner/'VRoidStudio.app';app.mkdir(); bin=base/'bin';bin.mkdir()
        for name in ['git','plistbuddy','codesign','sleep','osascript','swift','two-gui']:
            p=(runner if name=='two-gui' else bin)/name;p.write_text(MOCK);p.chmod(0o755)
        # Only adapt absolute macOS PlistBuddy path for the Linux test harness.
        script=base/'test.sh';script.write_text(SCRIPT.read_text().replace('/usr/libexec/PlistBuddy','plistbuddy'))
        env=dict(os.environ,HOME=str(home),RUNNER_TEMP=str(runner),GITHUB_WORKSPACE=str(workspace),RUNNER_OS='macOS',GITHUB_ACTIONS='true',DEST_TOKEN='',GH_TOKEN='',GITHUB_TOKEN='',TEST_MODE=mode,PATH=str(bin)+os.pathsep+os.environ['PATH'])
        if mode=='legacy': (docs/'old.vroid').write_bytes(b'old')
        if mode=='legacy_staging':(runner/'old.vroidcustomitem').write_bytes(b'old')
        if mode=='evidence_exists':(work/'evidence').mkdir()
        if mode=='token':env['DEST_TOKEN']='not-a-real-token'
        if mode=='linux':env['RUNNER_OS']='Linux'
        if mode=='not_actions':env['GITHUB_ACTIONS']='false'
        if mode=='existing_prefix':(runner/'morwen-clean-home.sh').write_bytes(b'existing')
        result=subprocess.run(['bash',str(script)],cwd=work,env=env,capture_output=True,text=True)
        status=work/'evidence/clean-start-status.txt'
        if mode in ('ok','combined_home','recent_only'):
            assert result.returncode==0,(result.stderr,result.stdout)
            assert status.read_text().strip()=='FRESH_STANDARD_NATIVE_SAVED_REOPENED_REVIEW_REQUIRED'
            assert (docs/'model.vroid').read_bytes()==(work/'evidence/model.vroid').read_bytes()
        else:
            assert result.returncode!=0,(mode,result.stdout,result.stderr)
            assert not status.exists()
            if mode in ('legacy','legacy_staging','evidence_exists','token','linux','not_actions','existing_prefix'): assert not (runner/'state').exists()
            if mode in ('unknown_home','ambiguous_home','modal_home'): assert not (runner/'state').exists()
            if mode=='wrong_focus': assert (work/'evidence/qualification-stage.txt').read_text().strip()=='FOCUS_clean-home' and not (runner/'state').exists()
            if mode=='existing_prefix': assert (runner/'morwen-clean-home.sh').read_bytes()==b'existing'
            if mode=='pre_save_collision': assert (docs/'model.vroid').read_bytes()==b'existing'
        print(mode,'PASS')

if __name__=='__main__':
    for mode in ['ok','legacy','legacy_staging','evidence_exists','token','linux','wrong_base','no_output','dirty','changed','not_actions','existing_prefix','pre_save_collision','wrong_focus','combined_home','recent_only','unknown_home','ambiguous_home','modal_home']:execute(mode)
