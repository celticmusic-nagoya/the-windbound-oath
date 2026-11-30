"""Review candidate: immutable Git ZIP backup with a separate CAS fence.

The caller must qualify the private destination and own the supplied backup
authorization. A production session token is never accepted for this namespace.
"""
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
from tempfile import TemporaryDirectory, TemporaryFile
import zipfile

from shared_asset_lease import acquire, assert_owned, git, lease_object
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
    metadata = json.loads(subprocess.check_output(["gh", "api", f"repos/{REPOSITORY}"],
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


def require_approval(owner_asset, digest, approval):
    asset_key(owner_asset)
    if approval != {"asset": owner_asset, "sha256": digest, "repository_id": REPOSITORY_ID,
                     "rights": "PRIVATE_REVIEW_BACKUP"}:
        raise ValueError("backup scope and rights receipt mismatch")


def acquire_backup(remote, owner_asset, digest, anchor, deadline, *, approval):
    # Authorization must be checked before the first remote mutation (the lease).
    require_approval(owner_asset, digest, approval)
    verify_destination(remote, deadline)
    key, lock, output = backup_refs(digest)
    if git("ls-remote", "--refs", remote, lock, output, deadline=deadline):
        raise RuntimeError("backup already exists or a writer is active")
    return acquire(remote, key, anchor)


def publish_backup(remote, owner_asset, path, digest, token, deadline, *, approval):
    require_approval(owner_asset, digest, approval)
    verify_destination(remote, deadline)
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
    if not GIT_SHA.fullmatch(revision):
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
