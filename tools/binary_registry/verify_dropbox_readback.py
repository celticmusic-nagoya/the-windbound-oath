#!/usr/bin/env python3
"""Verify an authorized one-use Dropbox GET before passing bytes to binreg."""
import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import urllib.parse
import urllib.request

BLOCK = 4 * 1024 * 1024
MAX_URL = 8192


def allowed(url):
    try:
        if not url or len(url) > MAX_URL or any(ord(c) <= 32 or ord(c) == 127 for c in url):
            return False
        p = urllib.parse.urlsplit(url)
        h = p.hostname or ""
        return (p.scheme == "https" and p.username is None and p.password is None
                and p.port in (None, 443) and not p.fragment
                and (h.endswith(".dropboxusercontent.com") or h in
                     ("dropboxusercontent.com", "www.dropbox.com", "dl.dropbox.com")))
    except ValueError:
        return False


class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl):
            raise ValueError("REDIRECT_NOT_ALLOWED")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def validate(dest, size, sha256, content_hash):
    dest = Path(dest)
    if size < 0 or not all(re.fullmatch(r"[0-9a-f]{64}", h) for h in (sha256, content_hash)):
        raise ValueError("INVALID_PIN")
    if dest.exists() or dest.is_symlink():
        raise ValueError("OUTPUT_EXISTS")
    if not dest.parent.is_dir():
        raise ValueError("OUTPUT_PARENT_MISSING")
    return dest


def verify(stream, dest, size, sha256, content_hash):
    dest = validate(dest, size, sha256, content_hash)
    sha, drop, block = hashlib.sha256(), hashlib.sha256(), hashlib.sha256()
    n = in_block = 0
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=dest.parent, prefix=".readback-", delete=False) as f:
            temp = Path(f.name)
            while True:
                data = stream.read(min(65536, BLOCK - in_block, size - n + 1))
                if not data:
                    break
                n += len(data)
                if n > size:
                    raise ValueError("SIZE_LIMIT")
                sha.update(data)
                block.update(data)
                f.write(data)
                in_block += len(data)
                if in_block == BLOCK:
                    drop.update(block.digest())
                    block, in_block = hashlib.sha256(), 0
            if in_block:
                drop.update(block.digest())
            actual, actual_drop = sha.hexdigest(), drop.hexdigest()
            if n != size or not hmac.compare_digest(actual, sha256) or not hmac.compare_digest(actual_drop, content_hash):
                raise ValueError("INTEGRITY_MISMATCH")
            f.flush()
            os.fsync(f.fileno())
        os.link(temp, dest)
        return {"integrity": "PASS", "size": n, "sha256": actual, "dropbox_content_hash": actual_drop}
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--size", type=int, required=True)
    p.add_argument("--sha256", required=True)
    p.add_argument("--content-hash", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--local-test", type=Path)
    a = p.parse_args()
    try:
        validate(a.output, a.size, a.sha256, a.content_hash)
        if a.local_test:
            with a.local_test.open("rb") as stream:
                result = verify(stream, a.output, a.size, a.sha256, a.content_hash)
            result["source"] = "LOCAL_TEST_ONLY"
        else:
            url = sys.stdin.readline(MAX_URL + 2).rstrip("\r\n")
            if not allowed(url):
                raise ValueError("URL_NOT_ALLOWED")
            opener = urllib.request.build_opener(Redirect())
            req = urllib.request.Request(url, headers={"Accept-Encoding": "identity"}, method="GET")
            with opener.open(req, timeout=30) as response:
                if response.status != 200:
                    raise ValueError("HTTP_STATUS")
                result = verify(response, a.output, a.size, a.sha256, a.content_hash)
            result["source"] = "DROPBOX_GET"
        print(json.dumps(result))
        return 0
    except Exception as e:
        safe = {"INVALID_PIN", "OUTPUT_EXISTS", "SIZE_LIMIT", "INTEGRITY_MISMATCH",
                "URL_NOT_ALLOWED", "REDIRECT_NOT_ALLOWED", "HTTP_STATUS", "OUTPUT_PARENT_MISSING"}
        reason = str(e) if isinstance(e, ValueError) and str(e) in safe else type(e).__name__
        print(json.dumps({"integrity": "FAIL", "reason": reason}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
