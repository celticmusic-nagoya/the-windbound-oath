"""Qualify the exact wait and metadata helpers against a fresh VRoid UI.
The only altered helper global is the disposable editor title. Never export or save.
"""
import ast
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from PIL import Image

def main():
    gui, root = map(Path, sys.argv[1:])
    worker = Path(__file__).with_name("vrm_export_session.sh")
    body = worker.read_text().split("<<'PY'\n", 1)[1].rsplit("\nPY\n", 1)[0]
    tree = ast.parse(body)
    names = {"SCRIPT", "TITLE", "MENU", "OPTIONS", "METADATA_FIELDS", "EDITOR_TITLE",
             "export_ready", "wait_export", "MetadataInput", "dialog_flags", "blue", "blank_field", "field_matches"}
    selected = []
    found = set()
    for n in tree.body:
        key = n.name if isinstance(n, (ast.FunctionDef, ast.ClassDef)) else n.targets[0].id if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) else None
        if key in names:
            assert key not in found
            found.add(key)
            selected.append(n)
    assert found == names
    ns = dict(os=os, subprocess=subprocess, Path=Path, time=time)
    exec(compile(ast.Module(body=selected, type_ignores=[]), "<exact fixture helpers>", "exec"), ns)
    assert hashlib.sha256(ns["SCRIPT"].encode()).hexdigest() == "e073cb12bbd1899a8105b3e8b5559c31a83087e78252e653d17ec352b2577c82"
    def foreground():
        bundle = subprocess.check_output(["osascript", "-e", 'tell application "System Events" to get bundle identifier of first application process whose frontmost is true'], text=True, timeout=10).strip()
        assert bundle == "net.pixiv.vroid.macosx", "VRoid foreground not verified"
    def send(*args):
        foreground()
        subprocess.run([str(gui), *map(str, args)], check=True, timeout=30, stdout=subprocess.DEVNULL)
    def observe(label):
        foreground()
        p = root / (label + ".png")
        send("screenshot", p)
        text = subprocess.check_output([str(gui), "ocr", str(p)], text=True, timeout=10)
        with Image.open(p) as im:
            image = im.convert("RGB")
        return p, text, image
    def click(x, y):
        send("click", x/1024, y/768)
    _, text, im = observe("fixture-editor")
    assert im.size == (1024, 768) and all(v in text for v in ("Face", "Hairstyle", "Body", "Outfit"))
    titles = [s.strip() for s in text.split("|") if re.fullmatch(r"VRoid Studio 2\.16\.0\s*-\s*Untitled\*?", s.strip())]
    assert len(titles) == 1, "disposable editor title not verified"
    ns["TITLE"] = ns["EDITOR_TITLE"] = titles[0]
    click(927, 77)
    p, _, _ = ns["wait_export"](observe, "menu", timeout=20)
    print("VROID_FIXTURE_EXPORT_MENU_PASS", flush=True)
    send("click-label", p, "Export as VRM", "Export as VRM")
    p, _, _ = ns["wait_export"](observe, "options", timeout=25)
    print("VROID_FIXTURE_EXPORT_OPTIONS_PASS", flush=True)
    send("click-label", p, "Export", "Export Info")
    # Reuse the production metadata transition, including its conditional
    # alternate button locator. No second click unless all five observations
    # prove that the exact options screen is still present.
    mains = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main"]
    assert len(mains) == 1
    transition = [n for n in mains[0].body if isinstance(n, ast.FunctionDef)
                  and n.name in {"metadata_state", "await_metadata"}]
    assert {n.name for n in transition} == {"metadata_state", "await_metadata"}
    class DisposableTitle(ast.NodeTransformer):
        def visit_Constant(self, node):
            if node.value == "VRoid Studio 2.16.0 - Morwen-resume.vroid":
                return ast.copy_location(ast.Constant(value=titles[0]), node)
            return node
    module = ast.fix_missing_locations(DisposableTitle().visit(ast.Module(body=transition, type_ignores=[])))
    # No source file exists in this disposable test; the fixture is never saved.
    # Still check the foreground before the historically qualified alternate click.
    ns.update(observe=observe, click=click, source_ok=foreground)
    exec(compile(module, "<exact metadata transition>", "exec"), ns)
    im = ns["await_metadata"]()
    assert ns["blue"](im, 286, 189), "VRM1.0 selection not verified"
    print("VROID_FIXTURE_METADATA_DIALOG_PASS", flush=True)
    values = {"name": "Morwen-transfer-FIXTURE", "version": "0.2", "creator": "TWO-QA-FIXTURE"}
    with tempfile.TemporaryDirectory(dir=root, prefix="helper-") as tmp:
        helper = ns["MetadataInput"](tmp)
        identity = None
        for field, y, region in ns["METADATA_FIELDS"]:
            _, text, im = observe("fixture-" + field + "-before")
            flags = ns["dialog_flags"](im, text)
            assert flags[0] and flags[1] and all(flags[2]) and ns["blue"](im, 286, 189)
            crop = root / (field + "-before.png")
            image = im.crop(region)
            image.save(crop)
            before = subprocess.check_output([str(gui), "ocr", str(crop)], text=True, timeout=10)
            assert not before.strip() and ns["blank_field"](image), "unexpected nonblank field; no overwrite"
            foreground()
            assert helper.enter(y, values[field]), "metadata helper failed"
            st = helper.binary.stat()
            current = (st.st_ino, st.st_mtime_ns, hashlib.sha256(helper.binary.read_bytes()).hexdigest())
            if identity is None:
                identity = current
            assert identity == current
            click(320, 273)
            time.sleep(0.7)
            _, text, im = observe("fixture-" + field + "-after")
            flags = ns["dialog_flags"](im, text)
            assert flags[0] and flags[1] and all(flags[2])
            crop = root / (field + "-after.png")
            im.crop(region).save(crop)
            after = subprocess.check_output([str(gui), "ocr", str(crop)], text=True, timeout=10)
            assert ns["field_matches"](after, values[field]), "metadata readback mismatch; no further input"
            print("VROID_FIXTURE_METADATA_FIELD_PASS", field, flush=True)
    print("VROID_FIXTURE_NATIVE_UI_PASS_NOT_EXPORTED", flush=True)

if __name__ == "__main__":
    main()
