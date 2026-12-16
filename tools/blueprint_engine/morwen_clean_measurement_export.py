"""Clean-pair VRM export adapter, derived from pinned qualified GUI sequence
vrm_export_session.sh blob d87d369c5bd7114a0f21afaeaed6e76e5709257c.
The historical source-bound worker remains unchanged. This adapter does NOT
launch, retrieve credentials, publish, or grant execution authority. A reviewed
protected worker must supply a fresh, signed, exact-source reopen and separately
approved profile pin. All output is private; no D4 or art acceptance implied.
""" 
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import stat
import struct
import sys
import time
import tempfile
import zipfile
from PIL import Image
from production_qa.import_vrm_transfer import inspect_vrm
from production_qa import morwen_public_recovery_clean_package as native_package

CAP = 64 * 1024 * 1024

REQUIRED_PRIVATE = {"avatarPermission": "onlyAuthor", "commercialUsage": "personalNonProfit",
                    "allowRedistribution": False, "modification": "allowModification",
                    "creditNotation": "required", "allowExcessivelyViolentUsage": False,
                    "allowExcessivelySexualUsage": False, "allowPoliticalOrReligiousUsage": False,
                    "allowAntisocialOrHateUsage": False}


def require(ok, why):
    if not ok:
        raise SystemExit(why)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_pinned_json(path, expected):
    require(re.fullmatch(r"[0-9a-f]{64}", expected) is not None, "invalid external JSON pin")
    data = native_package.read_regular(path, 65536)
    require(digest(data) == expected, "reviewed JSON pin mismatch")
    return native_package.unique_json(data)


def profile_metadata(profile, pair, role, pair_pin):
    require(role in ("standard", "candidate"), "invalid source role")
    require(pair.get("status") == "VERIFIED_PRIVATE_MEASUREMENT_INPUTS_NOT_ADOPTED"
            and pair.get("head_size") == {"standard": 0.0, "candidate": .05}
            and set(pair.get("source_sha256", {})) == {"standard", "candidate"}
            and all(isinstance(x, str) and re.fullmatch(r"[0-9a-f]{64}", x)
                    for x in pair["source_sha256"].values())
            and pair["source_sha256"]["standard"] != pair["source_sha256"]["candidate"],
            "verified distinct pair required")
    source = pair["source_sha256"][role]
    require(profile.get("app_version") == "2.16.0"
            and profile.get("source_sha256") == source
            and profile.get("pair_receipt_sha256") == pair_pin
            and profile.get("role") == role
            and profile.get("sequence") == "CLEAN-BODY-MEASUREMENT-v1"
            and profile.get("review_state") == "REVIEWED_PRIVATE_MEASUREMENT_PROFILE"
            and isinstance(profile.get("license_review_ref"), str)
            and bool(profile["license_review_ref"].strip()),
            "exact source-bound reviewed measurement profile required")
    meta = profile.get("expected_meta", {})
    require(set(meta) == set(REQUIRED_PRIVATE) | {"name", "version", "authors"},
            "exact private metadata schema required")
    for key, value in REQUIRED_PRIVATE.items():
        require(type(meta.get(key)) is type(value) and meta[key] == value,
                "private permission profile mismatch: " + key)
    require(meta["name"] == "Morwen-measure-" + role, "role-specific export name required")
    require(isinstance(meta["version"],str) and
            re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,2}", meta["version"]) is not None,
            "reviewed version required")
    authors = meta["authors"]
    require(isinstance(authors, list) and len(authors) == 1 and isinstance(authors[0], str)
            and re.fullmatch(r"[A-Za-z0-9_. -]{1,64}", authors[0]) is not None,
            "one reviewed author required")
    return source, meta


def private_directory(path):
    require(path.is_dir() and not path.is_symlink() and path.stat().st_mode & 0o077 == 0,
            "owner-only directory required")


def check_source(path, staged, source, expected_members):
    live = native_package.read_regular(path, native_package.MODEL_CAP)
    original = native_package.read_regular(staged, native_package.MODEL_CAP)
    require(live == original and digest(live) == source
            and native_package.native_members(live) == expected_members,
            "live native does not match verified staged source")



def restore_role(pair_dir, pair, role, document):
    """Restore only into an empty disposable editor location; never replace."""
    require(role in ("standard", "candidate"), "invalid source role")
    pair_dir, document = Path(pair_dir), Path(document)
    private_directory(pair_dir)
    original = pair_dir / (role + ".vroid")
    source = pair["source_sha256"][role]
    members = pair["native_members"][role]
    check_source(original, original, source, members)
    raw = native_package.read_regular(original, native_package.MODEL_CAP)
    require(digest(raw) == source, "source changed before restore")
    require(document.parent.is_dir() and not document.parent.is_symlink()
            and not os.path.lexists(document), "refuse live document replacement")
    fd = os.open(document, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    check_source(document, original, source, members)


def home_anchor(text):
    require(any(a in text for a in ("Recently Edited", "Sample Models"))
            and not any(a in text for a in ("Save As:", "Cancel", "Untitled*", "model.vroid*",
                                            "Select a base to start with", "Welcome to VRoid Studio")),
            "fresh home screen required")


def reopened_anchor(text):
    require(exact_title(text) and "Face Sets" in text
            and not any(a in text for a in ("model.vroid*", "Untitled*", "Cancel", "Save As:")),
            "clean reopened editor required")


def qualified_home_helper():
    """Extract only the exact previously qualified Home word locator, not the
    startup/restore or authoring script. The protected worker owns launch."""
    path = Path(__file__).resolve().parents[1] / "production_qa/morwen_public_recovery_clean_start.sh"
    raw = native_package.read_regular(path, 131072)
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    require(blob == "e3d90daf991b31f34060f3478888a5b04762379e", "qualified home helper source changed")
    text = raw.decode("utf-8")
    start = 'cat > "$RUNNER_TEMP/vroid-clean-home-click.swift" <<\'SWIFT\'\n'
    require(text.count(start) == 1, "home helper boundary")
    # The source is a shell heredoc; only its Swift body is copied.
    body, end, _ = text.split(start, 1)[1].partition("\nSWIFT\n")
    require(bool(end) and "func reject()" in body, "home helper boundary")
    return body


def exact_title(text):
    parts = [x.strip() for x in re.split(r"[|\r\n]", text)]
    return "VRoid Studio 2.16.0 - model.vroid" in parts or "model.vroid" in parts


def verify_export(raw, meta):
    require(0 < len(raw) <= CAP, "export size")
    actual = inspect_vrm(raw)
    require(actual["version"] == "1.0" and
            all(type(actual["meta"].get(k)) is type(v) and actual["meta"][k] == v
                for k,v in meta.items()), "export metadata differs from reviewed private profile")
    return actual




def wait_verified_export(path, meta, *, attempts=30, interval=2, pause=time.sleep):
    """Observe a new export until complete GLB framing and two identical reads.

    Nonzero size alone is not completion. Never resend Save, overwrite a file,
    or retry a complete invalid VRM. A growing/truncated file may be observed
    again within the same bounded wait. Return exact validated bytes.
    """
    path = Path(path)
    require(type(attempts) is int and 2 <= attempts <= 30 and
            0 < interval <= 2, "bounded observation required")
    previous = None
    for i in range(attempts):
        current = None
        try:
            before = path.lstat()
        except FileNotFoundError:
            before = None
        if before is not None:
            require(stat.S_ISREG(before.st_mode), "unexpected VRM output type")
            require(before.st_size <= CAP, "VRM output cap")
            if before.st_size >= 12:
                try:
                    raw = native_package.read_regular(path, CAP)
                    after = path.lstat()
                except FileNotFoundError:
                    raw = None
                if raw is not None:
                    require(stat.S_ISREG(after.st_mode), "unexpected VRM output type")
                    def identity(st):
                        return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
                    if identity(before) == identity(after) and len(raw) == after.st_size:
                        magic, version, declared = struct.unpack_from("<4sII", raw)
                        require(magic == b"glTF" and version == 2 and 20 <= declared <= CAP,
                                "invalid VRM container header")
                        require(len(raw) <= declared, "VRM exceeds declared length")
                        if len(raw) == declared:
                            current = (identity(after), digest(raw))
                            if current == previous:
                                actual = verify_export(raw, meta)
                                return raw, actual
        previous = current
        if i + 1 < attempts:
            pause(interval)
    raise SystemExit("VRM_OUTPUT_NOT_COMPLETE_AND_STABLE")


def blue(image, x, y):
    r, g, b = image.getpixel((x, y))[:3]
    return r < 50 and 100 <= g <= 210 and b > 220


def state_ok(image, text, anchors):
    require(image.size == (1024, 768), "unqualified display dimensions")
    require(exact_title(text),
            "source editor title not verified")
    require(all(anchor.casefold() in text.casefold() for anchor in anchors), "unexpected dialog state")


METADATA_FIELDS = (
    ("name", 451, (267, 429, 743, 473)),
    ("version", 545, (267, 523, 743, 567)),
    ("creator", 639, (267, 617, 743, 663)),
)
DIALOG_BOX = (250, 65, 760, 675)


def dialog_flags(image, text):
    anchors = ("VRM Settings", "Avatar Name", "Version", "Creators")
    return (image.size == (1024, 768), exact_title(text),
            tuple(a.casefold() in text.casefold() for a in anchors))


def field_matches(ocr, value):
    return ocr.strip() == value


def blank_field(image):
    # The observed empty fields are near-uniform light gray. Do not append
    # to text that Vision cannot read.
    for low, high in image.getextrema():
        if low < 235 or high - low > 10:
            return False
    return True


def enter_empty_field(y, value):
    # Reuse the input event sequence observed in successful run 44733016182.
    # Wait for focus before emitting a single Unicode key-down event.
    script = """
import CoreGraphics
import Foundation
let display = CGDisplayBounds(CGMainDisplayID())
let source = CGEventSource(stateID: .combinedSessionState)
let env = ProcessInfo.processInfo.environment
guard let row = env["MORWEN_INPUT_ROW"], let y = Double(row),
      let value = env["MORWEN_INPUT_VALUE"] else { exit(1) }
let point = CGPoint(x: display.minX + 500 * display.width / 1024,
                    y: display.minY + CGFloat(y) * display.height / 768)
for kind in [CGEventType.mouseMoved, .leftMouseDown, .leftMouseUp] {
    guard let event = CGEvent(mouseEventSource: source, mouseType: kind,
                              mouseCursorPosition: point, mouseButton: .left) else { exit(1) }
    event.post(tap: .cgSessionEventTap)
    usleep(200000)
}
guard let key = CGEvent(keyboardEventSource: source, virtualKey: 0, keyDown: true) else { exit(1) }
let utf16 = Array(value.utf16)
utf16.withUnsafeBufferPointer {
    key.keyboardSetUnicodeString(stringLength: utf16.count, unicodeString: $0.baseAddress)
}
key.post(tap: .cgSessionEventTap)
usleep(400000)
"""
    environment = dict(os.environ, MORWEN_INPUT_ROW=str(y), MORWEN_INPUT_VALUE=value)
    return subprocess.run(["swift", "-e", script], env=environment,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def write_diagnostic(private_dir, field, phase, flags, dialog, dialog_ocr, crop, field_ocr, source):
    path = private_dir / "Morwen-metadata-diagnostic.zip"
    with path.open("xb") as output, zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("diagnostic.json", json.dumps(dict(field=field, phase=phase,
                         dimensions=flags[0], title=flags[1], anchors=flags[2],
                         source_sha256=source)))
        archive.writestr("dialog.png", dialog.read_bytes())
        archive.writestr("dialog.txt", dialog_ocr)
        if crop is not None:
            archive.writestr("field.png", crop.read_bytes())
            archive.writestr("field.txt", field_ocr)


def main():
    # A future reviewed protected worker must bind these pins and independently
    # verify exact native reopen. This script is not a launch/authorization gate.
    gui, native, out, profile_path, profile_pin, pair_dir, pair_pin, role = sys.argv[1:]
    require(sys.platform == "darwin" and os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("RUNNER_OS") == "macOS"
            and not any(os.environ.get(k) for k in ("DEST_TOKEN","GH_TOKEN","GITHUB_TOKEN")),
            "isolated token-free macOS worker required")
    native, out, pair_dir = map(Path, (native, out, pair_dir))
    private_directory(pair_dir)
    private_directory(out.parent)
    require(native == Path.home() / "Documents" / "model.vroid", "unexpected live document")
    pair = read_pinned_json(pair_dir/"pair-receipt.json", pair_pin)
    profile = read_pinned_json(Path(profile_path), profile_pin)
    source, meta = profile_metadata(profile, pair, role, pair_pin)
    original = pair_dir/(role+".vroid")
    members = pair["native_members"][role]
    docs = native.parent
    require(docs.is_dir() and not docs.is_symlink(), "unqualified Documents directory")
    staged = docs / (meta["name"] + ".vrm")
    target = out / "measurement.vrm"
    receipt = out / "export-receipt.json"
    require(not os.path.lexists(staged) and not os.path.lexists(out), "refuse output replacement")
    def source_ok():
        check_source(native, original, source, members)
    def frontmost():
        value = subprocess.check_output(["swift","-e",
            'import AppKit; print(NSWorkspace.shared.frontmostApplication?.bundleIdentifier ?? "")'],
            text=True).strip()
        require(value == "net.pixiv.vroid.macosx", "VRoid is not frontmost")
    def send(*args):
        frontmost()
        subprocess.run([gui, *map(str, args)], check=True)
    require(not os.path.lexists(native), "disposable document must be absent before reopen")
    out.mkdir(mode=0o700, exist_ok=False)
    private_dir = out
    def click(x, y):
        send("click", x / 1024, y / 768)
    def ocr(path):
        return subprocess.check_output([gui, "ocr", str(path)], text=True)
    def diagnostic_ocr(path):
        try:
            return ocr(path)
        except subprocess.CalledProcessError:
            return ""
    def observe(name, read_ocr=ocr):
        path = out / (name + ".png")
        send("screenshot", path)
        text = read_ocr(path)
        path.with_suffix(".txt").write_text(text)
        with Image.open(path) as im:
            im = im.convert("RGB")
        return path, text, im
    def shot(name, *anchors):
        path, text, im = observe(name)
        state_ok(im, text, anchors)
        return path, text, im
    def metadata_state(text, im):
        # Never log raw private OCR or click through an unknown modal.
        anchors = ("VRM Settings", "Export Format", "VRM1.0", "Avatar Name", "Creators")
        title = exact_title(text)
        present = [a.casefold() in text.casefold() for a in anchors]
        options = (all(a in text for a in ("Export as VRM", "Export Info", "Reduce Polygons", "Reduce Materials", "Reduce Bones"))
                   and [s.strip() for s in text.split("|")].count("Export") == 1)
        qualified = title and im.size == (1024, 768)
        if qualified and all(present):
            return "METADATA", present
        if qualified and not any(present) and options and all(blue(im,x,250) for x in (780,820,930,970)):
            return "OPTIONS_STILL_VISIBLE", present
        return "UNRECOGNIZED", present
    def await_metadata():
        # The first run stopped after the options click. Observe before deciding
        # whether a different, historically verified button locator is safe.
        for phase in range(2):
            states = []
            for attempt in range(5):
                time.sleep(3)
                _, text, im = observe(f"vrm-metadata-{phase}-{attempt}")
                state, present = metadata_state(text, im)
                states.append(state)
                print("VRM_METADATA_OBSERVATION", phase, attempt, state,
                      "anchors", "".join("1" if v else "0" for v in present), flush=True)
                if state == "METADATA":
                    return im
            if phase == 0 and states == ["OPTIONS_STILL_VISIBLE"] * 5:
                source_ok()
                # Historical 1024x768 options screen: blue button x743..1008 y236..264.
                # Four blue samples + unique exact OCR label + no metadata anchors required.
                click(876, 250)
            else:
                break
        raise SystemExit("VRM_METADATA_NOT_VERIFIED_NO_FURTHER_INPUT")
    # Start from the signed, qualified worker's fresh Home screen.
    # One role per disposable session; never switch over a live document.
    home, home_text, home_image = observe("measurement-home")
    require(home_image.size == (1024, 768), "unqualified display")
    home_anchor(home_text)
    helper = out / "qualified-home-click.swift"
    with helper.open("x", encoding="utf-8") as f:
        f.write(qualified_home_helper())
    restore_role(pair_dir, pair, role, native)
    frontmost()
    subprocess.run(["swift", str(helper), str(home), "Open"], check=True)
    time.sleep(4)
    p, text, im = observe("measurement-open-dialog")
    require(im.size == (1024, 768) and all(a in text for a in ("Documents", "Cancel", "model.vroid")),
            "unexpected open dialog")
    send("click-label", p, "model.vroid", "Cancel")
    time.sleep(2)
    _, text, im = observe("measurement-open-selected")
    require(im.size == (1024, 768) and all(a in text for a in ("model.vroid", "Cancel")),
            "selected native not verified")
    send("key", 36)
    time.sleep(35)
    _, text, im = observe("measurement-reopened-editor")
    require(im.size == (1024, 768), "unqualified display")
    reopened_anchor(text)
    source_ok()
    # Do not repeat the cropped perspective capture sequence: measurement uses
    # separate orthographic mesh evidence. Preserve the observed export options.
    _, editor_text, im = shot("export-editor", "Face", "Hairstyle", "Body", "Outfit")
    require(not any(x in editor_text for x in ("model.vroid*", "Save As:", "Cancel", "Recently Edited")),
            "dirty or modal editor")
    click(927, 77)
    time.sleep(5)
    p, _, _ = shot("export-menu", "Export as VRM", "Upload to VRoid Hub")
    send("click-label", p, "Export as VRM", "Export as VRM")
    time.sleep(10)
    p, t, _ = shot("vrm-options", "Export as VRM", "Export Info", "Reduce Polygons", "Reduce Materials", "Reduce Bones")
    require("VRM Settings" not in t and [s.strip() for s in t.split("|")].count("Export") == 1,
            "options Export is not unique")
    send("click-label", p, "Export", "Export Info")
    im = await_metadata()
    require(blue(im, 286, 189), "VRM1.0 selection not verified")
    values = dict(name=meta["name"], version=meta["version"], creator=meta["authors"][0])
    dialog = out / "metadata-dialog.png"
    im.crop(DIALOG_BOX).save(dialog)
    for field, y, region in METADATA_FIELDS:
        for phase in ("before", "after"):
            input_sent = True
            if phase == "after" and not already_matches:
                frontmost()
                input_sent = enter_empty_field(y, values[field])
                if input_sent:
                    # Blur on the non-interactive Avatar Information heading.
                    click(320, 273)
                    time.sleep(0.7)
            _, text, im = observe(f"metadata-{field}-{phase}", diagnostic_ocr)
            flags = dialog_flags(im, text)
            ready = flags[0] and flags[1] and all(flags[2]) and blue(im, 286, 189)
            crop = None
            field_ocr = ""
            matched = False
            if ready:
                im.crop(DIALOG_BOX).save(dialog)
                crop = out / f"metadata-{field}-{phase}-roi.png"
                field_image = im.crop(region)
                field_image.save(crop)
                field_ocr = diagnostic_ocr(crop)
                already_matches = field_matches(field_ocr, values[field])
                matched = input_sent and (already_matches or
                                           (phase == "before" and not field_ocr.strip() and blank_field(field_image)))
            print("VRM_METADATA_FIELD", field, phase, "dimensions", int(flags[0]),
                  "title", int(flags[1]), "anchors", "".join(str(int(v)) for v in flags[2]),
                  "input", int(input_sent), "match", int(matched), flush=True)
            if not matched:
                if dialog.is_file():
                    write_diagnostic(private_dir, field, phase, flags, dialog,
                                     diagnostic_ocr(dialog), crop, field_ocr, source)
                raise SystemExit(f"VRM_METADATA_FIELD_{field.upper()}_{phase.upper()}_BLOCKED")
    for _ in range(12):
        send("scroll", 650 / 1024, 650 / 768, -12, 0)
        time.sleep(0.15)
    time.sleep(2)
    p, _, _ = shot("vrm-metadata-bottom", "VRM Settings", "Redistribution", "Alterations allowed", "Attribution")
    send("click-label", p, "Alterations allowed", "Redistribution")
    time.sleep(2)
    _, _, im = shot("vrm-permissions", "VRM Settings", "Redistribution", "Alterations allowed", "Attribution", "Export", "Back")
    require(all(blue(im, x, y) for x, y in ((275, 148), (275, 290), (275, 395), (400, 594))),
            "private permission selections or foreground Export not verified")
    source_ok()
    click(505, 594)
    time.sleep(8)
    p, t, _ = shot("vrm-native-save", "Save As:", "Where:", meta["name"], "Documents", "Cancel", "Save")
    require("Replace" not in t and not os.path.lexists(staged), "unexpected overwrite dialog or existing file")
    send("click-label", p, "Save", "Save As:")
    # Wait for complete, stable bytes rather than racing the exporter on the
    # first nonzero-length file. No duplicate Save or blind retry.
    data, actual = wait_verified_export(staged, meta)
    source_ok()
    print("VRM_COMPLETE_STABLE_READBACK_VERIFIED", flush=True)
    result = dict(status="PRIVATE_MEASUREMENT_EXPORT_REVIEW_REQUIRED", role=role,
        native_sha256=source, pair_receipt_sha256=pair_pin, profile_sha256=profile_pin,
        head_size=pair["head_size"][role], vrm_sha256=digest(data), vrm_structure=actual,
        source_unchanged=True, formal_adoption=False, D4="NOT_ASSESSED",
        options_status="OBSERVED_DEFAULTS_REDUCTION_UNQUALIFIED",
        options_sha256=digest((out/"vrm-options.png").read_bytes()),
        reopen_png_sha256=digest((out/"measurement-reopened-editor.png").read_bytes()),
        reopen_ocr_sha256=digest((out/"measurement-reopened-editor.txt").read_bytes()))
    # Do not infer that geometry reduction was disabled or that anatomical
    # skin survives. Independent review of the options and geometry is required.
    with target.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    require(digest(native_package.read_regular(target, CAP)) == result["vrm_sha256"], "private copy mismatch")
    source_ok()
    with receipt.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2)



def _pack_measurement(pair_dir, pair_pin, exports, profiles, output, roles, budget, incomplete=False):
    """Revalidate both exact-source exports and create a local private ZIP.

    No launch, live restore, transfer, or authority grant. The existing protected
    worker must supply the reviewed pins and perform private transport separately.
    Geometry reduction and anatomical landmarks remain unqualified.
    """
    pair_dir, output = Path(pair_dir), Path(output)
    private_directory(pair_dir)
    private_directory(output.parent)
    require(set(roles) <= {"standard", "candidate"} and len(roles) in (1, 2)
            and set(exports) == set(profiles) == set(roles), "exact export roles required")
    require(not os.path.lexists(output), "refuse package replacement")
    require(not incomplete or len(roles) == 1, "incomplete evidence is single role only")
    pair_path = pair_dir / "pair-receipt.json"
    pair_raw = native_package.read_regular(pair_path, 65536)
    require(digest(pair_raw) == pair_pin, "pair receipt pin mismatch")
    pair = native_package.unique_json(pair_raw)
    entries = {"pair-receipt.json": pair_raw}
    vrm_hashes = {}
    for role in roles:
        directory = Path(exports[role])
        private_directory(directory)
        profile_path, pin = profiles[role]
        profile_raw = native_package.read_regular(Path(profile_path), 65536)
        require(digest(profile_raw) == pin, "profile pin mismatch")
        profile = native_package.unique_json(profile_raw)
        source, meta = profile_metadata(profile, pair, role, pair_pin)
        native = pair_dir / (role + ".vroid")
        check_source(native, native, source, pair["native_members"][role])
        raw = native_package.read_regular(directory / "measurement.vrm", CAP)
        actual = verify_export(raw, meta)
        options = native_package.read_regular(directory / "vrm-options.png", native_package.PNG_CAP)
        native_package.png_evidence(options)
        reopen_png = native_package.read_regular(directory / "measurement-reopened-editor.png", native_package.PNG_CAP)
        native_package.png_evidence(reopen_png)
        reopen_ocr = native_package.read_regular(directory / "measurement-reopened-editor.txt", 65536)
        reopened_anchor(reopen_ocr.decode("utf-8"))
        receipt_raw = native_package.read_regular(directory / "export-receipt.json", 65536)
        receipt = native_package.unique_json(receipt_raw)
        expected = dict(status="PRIVATE_MEASUREMENT_EXPORT_REVIEW_REQUIRED", role=role,
            native_sha256=source, pair_receipt_sha256=pair_pin, profile_sha256=pin,
            head_size=pair["head_size"][role], vrm_sha256=digest(raw), vrm_structure=actual,
            source_unchanged=True, formal_adoption=False, D4="NOT_ASSESSED",
            options_status="OBSERVED_DEFAULTS_REDUCTION_UNQUALIFIED",
            options_sha256=digest(options), reopen_png_sha256=digest(reopen_png),
            reopen_ocr_sha256=digest(reopen_ocr))
        require(receipt == expected and receipt["source_unchanged"] is True
                and receipt["formal_adoption"] is False, "export receipt mismatch")
        vrm_hashes[role] = digest(raw)
        entries.update({role + "/measurement.vrm": raw, role + "/vrm-options.png": options,
                        role + "/export-receipt.json": receipt_raw, role + "/profile.json": profile_raw,
                        role + "/measurement-reopened-editor.png": reopen_png,
                        role + "/measurement-reopened-editor.txt": reopen_ocr})
    if len(roles) == 2:
        require(vrm_hashes["standard"] != vrm_hashes["candidate"], "duplicate VRM bytes")
    label = "measurement-pair.json" if len(roles) == 2 else "measurement-role.json"
    entries[label] = json.dumps(dict(
        status=("PRIVATE_VRM_INCOMPLETE_SESSION_EVIDENCE_ONLY" if incomplete else
                "PRIVATE_VRM_PAIR_REVIEW_REQUIRED" if len(roles) == 2 else "PRIVATE_VRM_ROLE_REVIEW_REQUIRED"),
        session_status="QUIT_SOURCE_GATE_NOT_PASSED" if incomplete else "EXPORT_ONLY_REVIEW_REQUIRED",
        pair_receipt_sha256=pair_pin,
        vrm_sha256=vrm_hashes, formal_adoption=False, D4="NOT_ASSESSED",
        reduction="UNQUALIFIED", anatomical_ratio="NOT_MEASURED"),
        sort_keys=True, allow_nan=False).encode()
    entries["SHA256SUMS.json"] = json.dumps({n: digest(v) for n, v in entries.items()},
        sort_keys=True).encode()
    # Reuse the existing bounded private package limit; no implicit large-file
    # transfer or fallback to public artifacts.
    require(sum(map(len, entries.values())) <= budget - 65536,
            "export exceeds private package budget")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for name, raw in sorted(entries.items()):
            info = zipfile.ZipInfo(name)
            info.external_attr = 0o100600 << 16
            z.writestr(info, raw)
    package = buf.getvalue()
    require(len(package) <= budget, "package budget")
    with zipfile.ZipFile(io.BytesIO(package)) as z:
        require(z.testzip() is None and set(z.namelist()) == set(entries)
                and all(z.read(n) == v for n, v in entries.items()), "package verification")
    with tempfile.TemporaryDirectory(prefix=".package-", dir=output.parent) as scratch:
        pending = Path(scratch) / "package.zip"
        fd = os.open(pending, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(package)
            f.flush()
            os.fsync(f.fileno())
        require(native_package.read_regular(pending, budget) == package,
                "private package readback mismatch")
        # Atomic exclusive publication; an incomplete write is never the final ZIP.
        os.link(pending, output)
    require(native_package.read_regular(output, budget) == package,
            "published private package readback mismatch")
    return digest(package)


ROLE_PACKAGE_CAP = CAP + 2 * native_package.PNG_CAP + 1024 * 1024

def pack_measurement_pair(pair_dir, pair_pin, exports, profiles, output):
    return _pack_measurement(pair_dir, pair_pin, exports, profiles, output,
                             ("standard", "candidate"), native_package.CAP)

def pack_measurement_role(pair_dir, pair_pin, role, directory, profile, output, *, incomplete=False):
    require(role in ("standard", "candidate"), "exact role required")
    return _pack_measurement(pair_dir, pair_pin, {role: directory}, {role: profile}, output,
                             (role,), ROLE_PACKAGE_CAP, incomplete=incomplete)


if __name__ == "__main__":
    main()
