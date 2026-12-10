"""Review candidate: immutable Git ZIP backup with a separate CAS fence.

The caller must qualify the private destination and own the supplied backup
authorization. A production session token is never accepted for this namespace.
"""
import base64
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
from tempfile import TemporaryDirectory, TemporaryFile
import time
import zipfile

from shared_asset_lease import release, assert_owned, git, lease_object
from shared_asset_reservation import ref_for
from shared_git_checkpoint_store import GIT_SHA, read_blob, sha_stream
from shared_session_contract import asset_key

DESTINATION = "https://github.com/celticmusic-nagoya/the-windbound-oath-handoff.git"
REPOSITORY = "celticmusic-nagoya/the-windbound-oath-handoff"
REPOSITORY_ID = 1420925740


def verify_destination(remote, deadline):
    if remote != DESTINATION or git("ls-remote", "--get-url", remote, deadline=deadline) != DESTINATION:
        raise ValueError("backup remote is not the approved private repository")
    config = subprocess.run(["git", "config", "--get-regexp", r"^url\..*\.pushinsteadof$"],
                            capture_output=True, text=True, timeout=max(.001, deadline - time.monotonic()))
    if config.returncode != 1:
        raise ValueError("backup push URL could be rewritten")
    metadata = json.loads(subprocess.check_output(["gh", "api", "--hostname", "github.com", f"repos/{REPOSITORY}"],
                          text=True, timeout=max(.001, deadline - time.monotonic())))
    if metadata.get("id") != REPOSITORY_ID or metadata.get("private") is not True:
        raise ValueError("unverified private backup destination")


MAX_ARCHIVE = 100 * 1024 * 1024


def backup_refs(digest):
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("expected lowercase SHA-256")
    key = "CONTENT-BACKUP-" + digest.upper()
    return key, ref_for(key), "refs/heads/two-backup/v1/" + digest


def verify_archive(path, digest, deadline):
    if not 0 < path.stat().st_size <= MAX_ARCHIVE:
        raise ValueError("ZIP outside supported size")
    with path.open("rb") as stream:
        if sha_stream(stream, deadline) != digest:
            raise ValueError("ZIP SHA mismatch")
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)) or len(names) > 250:
                raise ValueError("invalid ZIP member inventory")
            if sum(entry.file_size for entry in archive.infolist()) > 256 * 1024 * 1024:
                raise ValueError("ZIP expands beyond supported size")
            for entry in archive.infolist():
                name = entry.filename
                if (PurePosixPath(name).is_absolute() or "\\" in name
                        or any(c in name for c in "\r\n\t")
                        or any(part in ("", ".", "..") for part in name.split("/"))
                        or (entry.external_attr >> 16) & 0o170000 == 0o120000):
                    raise ValueError("unsafe ZIP member")
            if archive.testzip() is not None:
                raise ValueError("ZIP CRC mismatch")


def require_approval(owner_asset, digest, deadline):
    asset_key(owner_asset)
    backup_refs(digest)
    # Maintainer-reviewed private main is the trust root. Absent records fail closed.
    # A caller cannot substitute a receipt, ref, repository, or path.
    endpoint = f"repos/{REPOSITORY}/contents/manifests/content-backup-approvals/{digest}.json?ref=main"
    result = json.loads(subprocess.check_output(
        ["gh", "api", "--hostname", "github.com", endpoint], text=True,
        timeout=max(.001, deadline - time.monotonic())))
    if result.get("type") != "file" or result.get("encoding") != "base64" or result.get("size", 65536) > 4096:
        raise ValueError("invalid trusted backup receipt")
    receipt = json.loads(base64.b64decode(result["content"]))
    expected = {"asset": owner_asset, "sha256": digest, "repository_id": REPOSITORY_ID,
                "rights": "PRIVATE_REVIEW_BACKUP", "schema": 1}
    if receipt != expected:
        raise ValueError("backup scope and rights receipt mismatch")


def acquire_backup(remote, owner_asset, path, digest, anchor, deadline):
    verify_destination(remote, deadline)
    require_approval(owner_asset, digest, deadline)
    verify_archive(Path(path), digest, deadline)
    key, lock, output = backup_refs(digest)
    if git("ls-remote", "--refs", remote, lock, output, deadline=deadline):
        raise RuntimeError("backup already exists or a writer is active; verify readback")
    token = lease_object(anchor, deadline=deadline)
    try:
        git("push", "--porcelain", f"--force-with-lease={lock}:", remote,
            f"{token}:{lock}", deadline=deadline)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        try:
            assert_owned(remote, key, token, deadline=deadline)
        except (RuntimeError, subprocess.SubprocessError):
            raise RuntimeError("backup lease acquisition uncertain; reconcile refs before retry") from None
    assert_owned(remote, key, token, deadline=deadline)
    if git("ls-remote", "--refs", remote, output, deadline=deadline):
        release(remote, key, token)
        raise RuntimeError("backup appeared during acquisition; verify readback")
    return token


def publish_backup(remote, owner_asset, path, digest, token, deadline):
    verify_destination(remote, deadline)
    require_approval(owner_asset, digest, deadline)
    key, lock, output = backup_refs(digest)
    path = Path(path)
    assert_owned(remote, key, token, deadline=deadline)
    verify_archive(path, digest, deadline)

    blob = git("hash-object", "-w", "--no-filters", str(path), deadline=deadline)
    with TemporaryFile() as captured:
        read_blob(blob, captured, deadline)
        captured.seek(0)
        if sha_stream(captured, deadline) != digest:
            raise ValueError("captured ZIP SHA mismatch")
    receipt = json.dumps(
        dict(schema=1, purpose="immutable-review-backup", owner_asset=owner_asset, sha256=digest),
        sort_keys=True,
    )
    ledger = git("hash-object", "-w", "--stdin", stdin=receipt+"\n", deadline=deadline)
    tree = git("mktree", stdin=f"100644 blob {blob}\tarchive.zip\n100644 blob {ledger}\tledger.json\n",
               deadline=deadline)
    revision = git("commit-tree", tree, "-m", "Immutable review backup " + digest, deadline=deadline)
    successor = lease_object(revision, deadline=deadline)
    try:
        git("push", "--atomic", "--porcelain",
            f"--force-with-lease={lock}:{token}", f"--force-with-lease={output}:",
            remote, f"{successor}:{lock}", f"{revision}:{output}", deadline=deadline)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        observed = set(git("ls-remote", "--refs", remote, lock, output,
                           deadline=deadline).splitlines())
        if observed != {f"{successor}\t{lock}", f"{revision}\t{output}"}:
            raise RuntimeError("backup push uncertain; reconcile refs before retry") from None
    assert_owned(remote, key, successor, deadline=deadline)
    if git("ls-remote", "--refs", remote, output, deadline=deadline) != f"{revision}\t{output}":
        raise RuntimeError("published backup not confirmed")
    return revision, successor


def restore_backup(remote, owner_asset, digest, revision, destination, deadline):
    owner_asset = asset_key(owner_asset)
    verify_destination(remote, deadline)
    _, _, output = backup_refs(digest)
    if not isinstance(revision, str) or not GIT_SHA.fullmatch(revision):
        raise ValueError("pinned backup commit required")
    git("fetch", "--no-tags", remote, output, deadline=deadline)
    if git("rev-parse", "FETCH_HEAD", deadline=deadline) != revision:
        raise RuntimeError("backup revision mismatch")
    receipt = json.loads(git("show", f"{revision}:ledger.json", deadline=deadline))
    if receipt != dict(schema=1, purpose="immutable-review-backup", owner_asset=owner_asset, sha256=digest):
        raise ValueError("backup ledger mismatch")
    destination = Path(destination)
    # Publish the verified file without overwriting a pre-existing path.
    with TemporaryDirectory(dir=destination.parent) as stage:
        pending = Path(stage) / "archive.zip"
        with pending.open("xb") as stream:
            read_blob(f"{revision}:archive.zip", stream, deadline)
        verify_archive(pending, digest, deadline)
        os.link(pending, destination)
    return receipt
