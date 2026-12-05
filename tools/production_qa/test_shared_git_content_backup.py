from concurrent.futures import ThreadPoolExecutor
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from threading import Barrier
import time
import unittest
from unittest.mock import Mock, patch
import zipfile

from shared_asset_lease import git, release
from shared_git_content_backup import DESTINATION, require_approval, acquire_backup, backup_refs, publish_backup, restore_backup, verify_archive, verify_destination


class BackupTests(unittest.TestCase):
    def test_reject_unapproved_remote(self):
        with self.assertRaises(ValueError):
            verify_destination("https://github.com/other/public.git", time.monotonic() + 10)

    @patch("shared_git_content_backup.subprocess.check_output")
    @patch("shared_git_content_backup.subprocess.run")
    @patch("shared_git_content_backup.git")
    def test_destination_positive_private_metadata_and_timeout(self, remote, config, api):
        remote.return_value = DESTINATION
        config.return_value = Mock(returncode=1)
        api.return_value = json.dumps({"id":1420925740,"private":True})
        self.assertIsNone(verify_destination(DESTINATION,time.monotonic()+10))
        api.return_value = json.dumps({"id":1420925740,"private":False})
        with self.assertRaises(ValueError):
            verify_destination(DESTINATION,time.monotonic()+10)
        api.side_effect = subprocess.TimeoutExpired("gh",1)
        with self.assertRaises(subprocess.TimeoutExpired):
            verify_destination(DESTINATION,time.monotonic()+10)

    @patch("shared_git_content_backup.subprocess.check_output")
    def test_trusted_receipt_is_fetched_and_scope_checked(self, api):
        record = {"asset":"LIND-CLIFF","sha256":"a"*64,"repository_id":1420925740,
                  "rights":"PRIVATE_REVIEW_BACKUP","schema":1}
        api.return_value=json.dumps({"type":"file","encoding":"base64","size":250,
            "content":base64.b64encode(json.dumps(record).encode()).decode()})
        require_approval("LIND-CLIFF","a"*64,time.monotonic()+10)
        with self.assertRaises(ValueError):
            require_approval("LIND-WORLD","a"*64,time.monotonic()+10)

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

    @patch("shared_git_content_backup.require_approval")
    @patch("shared_git_content_backup.verify_destination")
    def test_atomic_create_reject_stale_and_restore(self, verify_destination, approved):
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
                with patch("shared_git_content_backup.require_approval", side_effect=ValueError):
                    with self.assertRaises(ValueError):
                        acquire_backup(str(remote),"LIND-CLIFF",archive,digest,anchor,deadline)
                wrong = root / "other.zip"
                wrong.write_bytes(b"wrong bytes")
                with self.assertRaises(ValueError):
                    acquire_backup(str(remote),"LIND-CLIFF",wrong,digest,anchor,deadline)
                self.assertEqual(git("ls-remote","--refs",str(remote)), "")
                def lost_acquire_response(*args, **kwargs):
                    result = git(*args, **kwargs)
                    if args[:2] == ("push", "--porcelain"):
                        raise subprocess.TimeoutExpired(args, 1)
                    return result
                with patch("shared_git_content_backup.git", side_effect=lost_acquire_response):
                    confirmed = acquire_backup(str(remote),"LIND-CLIFF",archive,digest,anchor,deadline)
                release(str(remote),backup_refs(digest)[0],confirmed)
                gate = Barrier(2)
                def contender():
                    gate.wait(timeout=5)
                    try:
                        return acquire_backup(str(remote),"LIND-CLIFF",archive,digest,anchor,deadline)
                    except (RuntimeError, subprocess.CalledProcessError):
                        return None
                with ThreadPoolExecutor(max_workers=2) as pool:
                    results = list(pool.map(lambda _: contender(), range(2)))
                self.assertEqual(results.count(None), 1)
                token = next(result for result in results if result is not None)
                with self.assertRaises(RuntimeError):
                    acquire_backup(str(remote),"LIND-CLIFF",archive,digest,anchor,deadline)
                with self.assertRaises(ValueError):
                    publish_backup(str(remote),"LIND-CLIFF",wrong,digest,token,deadline)

                def disconnected_before_delivery(*args, **kwargs):
                    if args[:2] == ("push", "--atomic"):
                        raise subprocess.CalledProcessError(1, args)
                    return git(*args, **kwargs)
                with patch("shared_git_content_backup.git", side_effect=disconnected_before_delivery):
                    with self.assertRaisesRegex(RuntimeError, "reconcile refs"):
                        publish_backup(str(remote),"LIND-CLIFF",archive,digest,token,
                                       deadline)
                self.assertEqual(git("ls-remote","--refs",str(remote),backup_refs(digest)[2]), "")
                def delivered_then_disconnected(*args, **kwargs):
                    result = git(*args, **kwargs)
                    if args[:2] == ("push", "--atomic"):
                        raise subprocess.CalledProcessError(1, args)
                    return result
                with patch("shared_git_content_backup.git", side_effect=delivered_then_disconnected):
                    revision, rotated = publish_backup(str(remote),"LIND-CLIFF",archive,digest,token,
                                                      deadline)
                with self.assertRaises(RuntimeError):
                    publish_backup(str(remote),"LIND-CLIFF",archive,digest,token,deadline)
                os.chdir(reader)
                destination = reader / "restored.zip"
                restore_backup(str(remote),"LIND-CLIFF",digest,revision,destination,deadline)
                self.assertEqual(destination.read_bytes(),archive.read_bytes())
                release(str(remote),backup_refs(digest)[0],rotated)
                with self.assertRaises(RuntimeError):
                    acquire_backup(str(remote),"LIND-CLIFF",archive,digest,anchor,deadline)
                # Model a writer publishing and releasing after our initial absent-ref view.
                def race_after_lookup(*args, **kwargs):
                    if args[:2] == ("ls-remote", "--refs") and len(args) == 5:
                        return ""
                    return git(*args, **kwargs)
                os.chdir(writer)
                with patch("shared_git_content_backup.git", side_effect=race_after_lookup):
                    with self.assertRaisesRegex(RuntimeError,"appeared during acquisition"):
                        acquire_backup(str(remote),"LIND-CLIFF",archive,digest,anchor,deadline)
                lock, output = backup_refs(digest)[1:]
                self.assertEqual(git("ls-remote","--refs",str(remote),lock,output),f"{revision}\t{output}")
                os.chdir(reader)
                with self.assertRaises(ValueError):
                    restore_backup(str(remote),"LIND-WORLD",digest,revision,reader/"wrong.zip",deadline)
            finally:
                os.chdir(previous)
