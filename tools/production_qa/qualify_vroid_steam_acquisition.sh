#!/usr/bin/env bash
# One-time authorized anonymous acquisition test. No account, purchase, protected data, or bypass.
set -euo pipefail
umask 077
test "$(uname -m)" = x86_64
test "$(id -u)" != 0
test "$GITHUB_EVENT_NAME" = pull_request
root="$(mktemp -d "$RUNNER_TEMP/two-steam-vroid.XXXXXX")"
mkdir "$root/client" "$root/home" "$root/app"
export HOME="$root/home"
export XDG_CONFIG_HOME="$HOME/.config" XDG_DATA_HOME="$HOME/.local/share"
# Fresh ephemeral runner; public Valve distribution only, never a third-party repack.
sudo -n apt-get install -y --no-install-recommends lib32gcc-s1 lib32stdc++6
curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' --max-time 60 --max-filesize 52428800 \
  https://steamcdn-a.akamaihd.net/client/installer/steamcmd_linux.tar.gz -o "$root/bootstrap.tgz"
sha256sum "$root/bootstrap.tgz" | awk '{print "STEAMCMD_BOOTSTRAP_SHA256", $1}'
python3 - "$root" <<'PY'
import pathlib, sys, tarfile
root = pathlib.Path(sys.argv[1])
with tarfile.open(root / "bootstrap.tgz", "r:gz") as archive:
    archive.extractall(root / "client", filter="data")
PY
cd "$root/client"
set +e
timeout --kill-after=10s 300s ./steamcmd.sh +@ShutdownOnFailedCommand 1 +@NoPromptForPassword 1 \
  +@sSteamCmdForcePlatformType macos +force_install_dir "$root/app" \
  +login anonymous +app_update 1486350 validate +quit </dev/null >"$root/steamcmd.log" 2>&1
rc=$?
set -e
# Anonymous client only; no token, binary or raw log is uploaded.
python3 - "$root" "$rc" <<'PY'
import hashlib, pathlib, plistlib, re, sys
root = pathlib.Path(sys.argv[1])
rc = int(sys.argv[2])
log = (root / "steamcmd.log").read_text(errors="replace")
print("STEAMCMD_EXIT", rc)
print("STEAM_ANONYMOUS_LOGIN", int(bool(re.search(r"Connecting anonymously to Steam Public.*OK", log, re.I))))
if re.search(r"No subscription|No license|not owned|Missing license|Access denied", log, re.I):
    raise SystemExit("STEAM_ANONYMOUS_ACQUISITION_DENIED")
if rc in (124, 137):
    raise SystemExit("STEAM_ACQUISITION_TIMEOUT")
if rc != 0 or not re.search(r"Success! App '1486350' fully installed", log):
    for line in log.splitlines():
        if re.search(r"ERROR|FAILED|Failure|No subscription|No license|not available", line, re.I):
            print("STEAM_DIAGNOSTIC", line[:240])
    raise SystemExit("STEAM_ACQUISITION_UNQUALIFIED")
manifest = root / "app/steamapps/appmanifest_1486350.acf"
if not manifest.is_file():
    raise SystemExit("STEAM_INSTALL_MANIFEST_MISSING")
data = manifest.read_text()
def unique(key):
    values = re.findall(r'"' + key + r'"\s+"([^"]+)"', data)
    if len(values) != 1:
        raise SystemExit("STEAM_MANIFEST_FIELD_INVALID " + key)
    return values[0]
assert unique("appid") == "1486350"
build = unique("buildid")
print("STEAM_BUILD_ID", build)
if build != "26907813":
    raise SystemExit("STEAM_BUILD_DIFFERS_FROM_2_17_0")
assert re.search(r'"1486352"\s*\{', data), "macOS depot missing"
assert "8585424802710573054" in data, "macOS depot manifest changed"
apps = list((root / "app").rglob("VRoidStudio.app/Contents/Info.plist"))
assert len(apps) == 1, "macOS application identity not unique"
info = plistlib.loads(apps[0].read_bytes())
version = info.get("CFBundleShortVersionString")
print("STEAM_MACOS_BUNDLE", info.get("CFBundleIdentifier"), version)
assert version == "2.17.0"
executable = apps[0].parent / "MacOS" / info["CFBundleExecutable"]
assert executable.is_file() and not executable.is_symlink() and executable.stat().st_size > 0
print("STEAM_MACOS_EXECUTABLE_SHA256", hashlib.file_digest(executable.open("rb"), "sha256").hexdigest())
print("STEAM_ACQUISITION_PASS_NOT_MACOS_LAUNCH")
PY
