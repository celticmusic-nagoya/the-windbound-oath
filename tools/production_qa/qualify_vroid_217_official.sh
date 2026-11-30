#!/usr/bin/env bash
# Independent publisher-distribution acquisition probe; not Steam authentication.
# Never launch, agree to terms interactively, alter ads, save a model, or upload.
set -euo pipefail
umask 077
test "$GITHUB_EVENT_NAME" = pull_request
test "$(uname -s)" = Darwin
root="$(mktemp -d "$RUNNER_TEMP/two-vroid217.XXXXXX")"
mount="$root/mount"
mkdir "$mount"
attached=0
cleanup() {
  if [ "$attached" = 1 ]; then hdiutil detach "$mount" >/dev/null || true; fi
}
trap cleanup EXIT
curl --fail --silent --show-error --proto '=https' --max-time 45 \
  --max-filesize 20000000 'https://vroid.com/en/studio' -o "$root/page.html"
url="$(python3 - "$root/page.html" <<'PY'
import html, pathlib, re, sys
from html.parser import HTMLParser
class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.hrefs.extend(v for k,v in attrs if k == "href" and v)
pattern = r"https://download\.vroid\.com/dist/[A-Za-z0-9_-]+/VRoidStudio-v2\.17\.0-mac\.dmg"
def resolve(raw):
    p = Links()
    p.feed(raw)
    hits = {v for v in p.hrefs if re.fullmatch(pattern, v)}
    hits |= set(re.findall(pattern + r'(?=["\s<\\])', html.unescape(raw).replace(r"\/", "/")))
    if len(hits) != 1:
        raise ValueError("OFFICIAL_217_LINK_UNRESOLVED; no guessed installer")
    return hits.pop()
fixture = "https://download.vroid.com/dist/FIXTURE/VRoidStudio-v2.17.0-mac.dmg"
assert resolve('<a href="' + fixture + '">macOS</a>') == fixture
assert resolve('<script>const x="' + fixture + '";</script>') == fixture
for wrong in (fixture.replace("2.17.0","2.16.0"), fixture.replace("download.vroid.com","example.com"), fixture + "?x", fixture + '.evil', fixture + '" ' + fixture.replace("FIXTURE","OTHER") + '"'):
    try:
        resolve('<a href="' + wrong + '">x</a>')
    except ValueError:
        pass
    else:
        raise AssertionError("unsafe or ambiguous link accepted")
print("OFFICIAL_LINK_RESOLVER_7_CASES_PASS", file=sys.stderr)
print(resolve(pathlib.Path(sys.argv[1]).read_text()))
PY
)"
printf 'OFFICIAL_217_URL %s\n' "$url"
# No redirects or execution of downloaded contents.
curl --fail --silent --show-error --proto '=https' --max-time 300 \
  --max-filesize 1600000000 "$url" -o "$root/VRoid217.dmg"
shasum -a 256 "$root/VRoid217.dmg" | awk '{print "OFFICIAL_217_DMG_SHA256", $1}'
hdiutil verify "$root/VRoid217.dmg" > "$root/verify.log" 2>&1
hdiutil attach -readonly -nobrowse -mountpoint "$mount" "$root/VRoid217.dmg" > "$root/attach.log" 2>&1
attached=1
app="$(python3 - "$mount" <<'PY'
import pathlib, plistlib, sys
root=pathlib.Path(sys.argv[1])
apps=[p for p in root.iterdir() if p.is_dir() and p.suffix==".app" and not p.is_symlink()]
assert len(apps)==1, "app identity ambiguous"
p=apps[0]
d=plistlib.loads((p/"Contents/Info.plist").read_bytes())
assert d.get("CFBundleIdentifier")=="net.pixiv.vroid.macosx", "bundle identity mismatch"
assert d.get("CFBundleShortVersionString")=="2.17.0", "bundle version mismatch"
print(p)
PY
)"
codesign --verify --deep --strict "$app"
spctl --assess --type execute -vv "$app"
codesign -dv --verbose=4 "$app" 2>&1 | grep -E '^(Identifier|TeamIdentifier|Authority|CDHash)='
printf 'OFFICIAL_217_SIGNED_BUNDLE_PASS_NOT_LAUNCHED\n'
