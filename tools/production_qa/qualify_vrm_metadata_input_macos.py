"""Run the exact metadata input helper against a synthetic, local-only AppKit window.
No VRoid, native asset, secrets, private API, uploads, or input to another application.
"""
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

FIXTURE = r'''
import AppKit
import CoreGraphics
import Foundation

final class FixtureWindow: NSWindow {
    override var canBecomeKey: Bool { true }
    override var canBecomeMain: Bool { true }
}

let app = NSApplication.shared
guard CommandLine.arguments.count == 2, NSScreen.screens.count == 1,
      let screen = NSScreen.main else { exit(2) }
let display = CGDisplayBounds(CGMainDisplayID())
let frame = screen.frame
guard display.minX == 0, display.minY == 0,
      frame.minX == 0, frame.minY == 0,
      frame.width == display.width, frame.height == display.height else { exit(3) }
let statePath = URL(fileURLWithPath: CommandLine.arguments[1])
let window = FixtureWindow(contentRect: frame, styleMask: [.borderless],
                           backing: .buffered, defer: false)
window.title = "TWO synthetic metadata qualification"
window.isReleasedWhenClosed = false
window.backgroundColor = .white
let content = NSView(frame: NSRect(origin: .zero, size: frame.size))
window.contentView = content
var fields: [NSTextField] = []
for row: CGFloat in [451, 545, 639] {
    let y = frame.height * (1 - row / 768)
    let field = NSTextField(frame: NSRect(x: frame.width * 0.25, y: y-16,
                                            width: frame.width * 0.5, height: 32))
    field.stringValue = ""
    field.isEditable = true
    field.isSelectable = true
    content.addSubview(field)
    fields.append(field)
}
app.setActivationPolicy(.regular)
window.makeKeyAndOrderFront(nil)
app.activate(ignoringOtherApps: true)
window.makeFirstResponder(nil)
let timer = Timer(timeInterval: 0.2, repeats: true) { _ in
    let active = NSWorkspace.shared.frontmostApplication?.processIdentifier == ProcessInfo.processInfo.processIdentifier
    let values = fields.map { $0.currentEditor()?.string ?? $0.stringValue }
    let state: [String: Any] = ["pid": Int(ProcessInfo.processInfo.processIdentifier),
                                "frontmost": active, "key": window.isKeyWindow,
                                "access": CGPreflightPostEventAccess(), "values": values,
                                "time": Date().timeIntervalSince1970]
    do {
        try JSONSerialization.data(withJSONObject: state).write(to: statePath, options: .atomic)
    } catch { app.terminate(nil) }
}
RunLoop.main.add(timer, forMode: .common)
app.run()
'''

def wait_state(process, state, predicate, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("synthetic fixture exited")
        try:
            data = json.loads(state.read_text())
            if (data.get("pid") == process.pid and data.get("frontmost") is True
                    and data.get("key") is True and data.get("access") is True
                    and 0 <= time.time() - data.get("time", 0) <= 2
                    and predicate(data.get("values"))):
                return
        except (FileNotFoundError, json.JSONDecodeError):
            pass
        time.sleep(0.2)
    raise RuntimeError("synthetic fixture foreground/access/readback not verified; no retry input")

def main():
    worker = Path(__file__).with_name("vrm_export_session.sh")
    body = worker.read_text().split("<<'PY'\n", 1)[1].rsplit("\nPY\n", 1)[0]
    tree = ast.parse(body)
    scripts = [n for n in tree.body if isinstance(n, ast.Assign)
               and any(isinstance(t, ast.Name) and t.id == "SCRIPT" for t in n.targets)]
    helpers = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "MetadataInput"]
    assert len(scripts) == len(helpers) == 1
    source = ast.literal_eval(scripts[0].value)
    digest = hashlib.sha256(source.encode()).hexdigest()
    assert digest == "e073cb12bbd1899a8105b3e8b5559c31a83087e78252e653d17ec352b2577c82"
    scope = dict(os=os, subprocess=subprocess, Path=Path)
    exec(compile(ast.Module(body=scripts+helpers, type_ignores=[]), "<exact helper>", "exec"), scope)
    with tempfile.TemporaryDirectory(prefix="two-synthetic-metadata-") as tmp:
        root = Path(tmp)
        fixture = root / "fixture.swift"
        fixture.write_text(FIXTURE)
        binary = root / "fixture"
        subprocess.run(["swiftc", str(fixture), "-o", str(binary)], check=True, timeout=60)
        state = root / "state.json"
        helper_dir = root / "helper"
        helper_dir.mkdir(mode=0o700)
        helper = scope["MetadataInput"](helper_dir)
        child = subprocess.Popen([str(binary), str(state)])
        try:
            values = ["", "", ""]
            wait_state(child, state, lambda v: v == values)
            identity = None
            for index, (row, value) in enumerate(zip((451, 545, 639), ("TWO-FIXTURE", "0.2", "QA-SYNTHETIC"))):
                wait_state(child, state, lambda v: v == values)
                assert helper.enter(row, value), "compiled helper failed; no further input"
                st = helper.binary.stat()
                current = (st.st_ino, st.st_mtime_ns, hashlib.sha256(helper.binary.read_bytes()).hexdigest())
                if identity is None:
                    identity = current
                assert identity == current, "helper binary changed within session"
                values[index] = value
                wait_state(child, state, lambda v: v == values)
                print("MACOS_SYNTHETIC_FIELD_READBACK_PASS", index+1, flush=True)
            print("MACOS_SYNTHETIC_METADATA_REUSE_PASS", digest, flush=True)
        finally:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)

if __name__ == "__main__":
    main()
