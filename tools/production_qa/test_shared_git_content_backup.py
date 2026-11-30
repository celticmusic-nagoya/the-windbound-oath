from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
from threading import Barrier
import time
import unittest
from unittest.mock import patch
import zipfile

from shared_asset_lease import git, release
from shared_git_content_backup import acquire_backup, backup_refs, publish_backup, restore_backup, verify_archive, verify_destination


class BackupTests(unittest.TestCase):
    def test_reject_unapproved_remote(self):
        with self.assertRaises(ValueError):
            verify_destination("https://github.com/other/public.git", time.monotonic() + 10)

    def test_reject_traversal_and_bad_crc_even_with_matching_archive_digest(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.zip"
            for name, error in (("../escape", "unsafe ZIP member"), ("safe", "ZIP CRC mismatch")):
                with zipfile.ZipFile(path, "w") as archive:
                    archive.writestr(name, b"unique-payload")
                raw = path.read_bytes()
                if name == "safe":
                    raw = raw.replace(b"unique-payload", b"broken-payload", 1)
                    path.write_bytes(raw)
                with self.assertRaisesRegex(ValueError, error):
                    verify_archive(path, hashlib.sha256(raw).hexdigest(), time.monotonic()+10)

    @patch("shared_git_content_backup.verify_destination")
    def test_atomic_create_reject_stale_and_restore(self, verify_destination):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            remote, writer, reader = (root / name for name in ("remote.git","writer","reader"))
            for path,args in ((remote, ["--bare"]), (writer, []), (reader, [])):
                subprocess.run(["git","init","--quiet",*args,str(path)], check=True)
            archive = root / "source.zip"
            with zipfile.ZipFile(archive,"w") as output:
                output.writestr("payload","check")
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            deadline = time.monotonic() + 30
            previous = Path.cwd()
            try:
                os.chdir(writer)
                git("config","user.name","Test")
                git("config","user.email","test@example.com")
                git("commit","--allow-empty","-m","anchor")
                anchor = git("rev-parse","HEAD")
                approval = {"asset": "LIND-CLIFF", "sha256": digest, "repository_id": 1420925740,
                            "rights": "PRIVATE_REVIEW_BACKUP"}
                with self.assertRaises(ValueError):
                    acquire_backup(str(remote),"LIND-CLIFF",digest,anchor,deadline,approval={})
                self.assertEqual(git("ls-remote","--refs",str(remote)), "")
                gate = Barrier(2)
                def contender():
                    gate.wait(timeout=5)
                    try:
                        return acquire_backup(str(remote),"LIND-CLIFF",digest,anchor,deadline,approval=approval)
                    except (RuntimeError, subprocess.CalledProcessError):
                        return None
                with ThreadPoolExecutor(max_workers=2) as pool:
                    results = list(pool.map(lambda _: contender(), range(2)))
                self.assertEqual(results.count(None), 1)
                token = next(result for result in results if result is not None)
                with self.assertRaises(RuntimeError):
                    acquire_backup(str(remote),"LIND-CLIFF",digest,anchor,deadline,approval=approval)
                with self.assertRaises(ValueError):
                    publish_backup(str(remote),"LIND-CLIFF",archive,digest,token,deadline,approval={})
                wrong = root / "other.zip"
                wrong.write_bytes(b"wrong bytes")
                with self.assertRaises(ValueError):
                    publish_backup(str(remote),"LIND-CLIFF",wrong,digest,token,deadline,approval=approval)

                def disconnected_before_delivery(*args, **kwargs):
                    if args[:2] == ("push", "--atomic"):
                        raise subprocess.CalledProcessError(1, args)
                    return git(*args, **kwargs)
                with patch("shared_git_content_backup.git", side_effect=disconnected_before_delivery):
                    with self.assertRaisesRegex(RuntimeError, "reconcile refs"):
                        publish_backup(str(remote),"LIND-CLIFF",archive,digest,token,
                                       deadline,approval=approval)
                self.assertEqual(git("ls-remote","--refs",str(remote),backup_refs(digest)[2]), "")
                def delivered_then_disconnected(*args, **kwargs):
                    result = git(*args, **kwargs)
                    if args[:2] == ("push", "--atomic"):
                        raise subprocess.CalledProcessError(1, args)
                    return result
                with patch("shared_git_content_backup.git", side_effect=delivered_then_disconnected):
                    revision, rotated = publish_backup(str(remote),"LIND-CLIFF",archive,digest,token,
                                                      deadline,approval=approval)
                with self.assertRaises(RuntimeError):
                    publish_backup(str(remote),"LIND-CLIFF",archive,digest,token,deadline,approval=approval)
                os.chdir(reader)
                destination = reader / "restored.zip"
                restore_backup(str(remote),"LIND-CLIFF",digest,revision,destination,deadline)
                self.assertEqual(destination.read_bytes(),archive.read_bytes())
                release(str(remote),backup_refs(digest)[0],rotated)
                with self.assertRaises(RuntimeError):
                    acquire_backup(str(remote),"LIND-CLIFF",digest,anchor,deadline,approval=approval)
                with self.assertRaises(ValueError):
                    restore_backup(str(remote),"LIND-WORLD",digest,revision,reader/"wrong.zip",deadline)
            finally:
                os.chdir(previous)
