import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import band_transfer as transfer
import private_remote
import desktop
from types import SimpleNamespace
import sys
import json


class BandTransferTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.enterContext(patch.multiple(app, DATA_DIR=root, SONGS_DIR=root / "songs", STATE_FILE=root / "state.json"))
        app.write_song("first-song", "{title: First song}\n[Am13]Original\n")
        self.state = app.load_state()
        self.state["band"]["name"] = "Example band"
        self.state["band"]["members"] = [
            {"id": key, "name": name, "instrument": "Bass", "sings": False}
            for key, name in (("member0001", "First"), ("member0002", "Second"))
        ]
        self.state["setlists"] = [{"id": "set-one", "name": "First set", "song_ids": ["first-song"]}]
        self.state["active_setlist_id"] = "set-one"
        self.state["current_song_id"] = "first-song"
        self.state["rehearsal"]["kept"] = [
            {"id": key, "song_id": "first-song", "song_title": "First song", "participant_id": person["id"],
             "name": person["name"], "instrument": person["instrument"], "visibility": "private",
             "note": key, "location": "Whole song", "created_by": "member", "created_at": 1}
            for key, person in zip(("note-one", "note-two"), self.state["band"]["members"])
        ]
        app.save_state(self.state)
        self.snapshot = app.band_snapshot(app.load_state())

    def test_nashville_preferences_survive_offline_archive(self):
        self.state["band"]["master_display"] = "nashville"
        self.state["band"]["musician_display"] = "bass"
        self.state["band"]["roles"] = [{"name": "Bass", "display": "nashville", "offset": 0}]
        self.state["band"]["members"][0]["display"] = "chords"
        app.save_state(self.state)
        snapshot = app.band_snapshot(app.load_state())
        archive = app.transfer_archive({"kind": "backup"}, snapshot)
        restored = transfer.open_archive(archive, app.validate_song)["content"]["settings"]["band"]
        self.assertEqual(restored["master_display"], "nashville")
        self.assertEqual(restored["musician_display"], "bass")
        self.assertEqual(restored["roles"][0]["display"], "nashville")
        self.assertEqual(restored["members"][0]["display"], "chords")

    def test_native_save_for_all_archive_types(self):
        baseline = app.transfer_archive({"kind": "backup"}, self.snapshot)
        archives = [
            baseline,
            app.transfer_archive({"kind": "home", "member_id": "member0001"}, self.snapshot),
            app.transfer_archive({"kind": "changes", "baseline": baseline}, self.snapshot),
        ]
        for archive in archives:
            destination = app.DATA_DIR / (archive["kind"] + ".rpcs")
            window = SimpleNamespace(create_file_dialog=lambda *args, **kwargs: (str(destination),))
            with patch.dict(sys.modules, {"webview": SimpleNamespace(FileDialog=SimpleNamespace(SAVE=30))}):
                result = desktop.save_transfer_archive(window, archive, app.validate_song)
            self.assertTrue(result["saved"])
            restored = json.loads(destination.read_text(encoding="utf-8"))
            self.assertEqual(restored, archive)
            transfer.open_archive(restored, app.validate_song)

    def test_backup_integrity_and_note_consent(self):
        clean = app.transfer_archive({"kind": "backup"}, self.snapshot)
        private = app.transfer_archive({"kind": "backup", "include_private": True}, self.snapshot)
        self.assertEqual(clean["content"]["notes"], {})
        self.assertEqual(transfer.open_archive(private, app.validate_song)["content"], self.snapshot)
        private["content"]["songs"]["first-song"] += "Changed elsewhere"
        with self.assertRaisesRegex(ValueError, "integrity"):
            transfer.open_archive(private, app.validate_song)

    def test_home_changes_keep_other_musicians_private_and_find_conflicts(self):
        home = app.transfer_archive({"kind": "home", "member_id": "member0001", "include_private": True}, self.snapshot)
        self.assertEqual(list(home["content"]["notes"]), ["note-one"])
        self.assertEqual([p["id"] for p in home["content"]["settings"]["band"]["members"]], ["member0001"])
        workstation = copy.deepcopy(home["content"])
        workstation["notes"]["note-one"]["note"] = "Home edit"
        delta = app.transfer_archive({"kind": "changes", "baseline": home, "include_private": True}, workstation)
        body = transfer.open_archive(delta, app.validate_song)
        self.assertEqual(body["content"]["songs"], {})
        self.assertEqual(list(body["content"]["notes"]), ["note-one"])
        self.assertEqual(transfer.planned_changes(self.snapshot, body)[0]["status"], "update")
        self.snapshot["notes"]["note-one"]["note"] = "Edited at rehearsal"
        self.assertEqual(transfer.planned_changes(self.snapshot, body)[0]["status"], "conflict")

    def test_restore_and_rollback_on_write_error(self):
        replacement = copy.deepcopy(self.snapshot)
        replacement["songs"]["first-song"] = "{title: First song}\n[Dm]Updated\n"
        with patch.object(app, "save_state", side_effect=OSError("test I/O failure")):
            with self.assertRaises(OSError):
                app.apply_band_snapshot(replacement, app.load_state(), restore=True)
        self.assertEqual(app.band_snapshot(app.load_state()), self.snapshot)
        app.apply_band_snapshot(replacement, app.load_state(), restore=True)
        self.assertEqual(app.band_snapshot(app.load_state()), replacement)
        self.assertFalse(app.load_state()["rehearsal"]["active"])

    @patch.object(private_remote, "github_request")
    def test_remote_requires_private_repository_and_uses_immutable_names(self, request):
        archive = app.transfer_archive({"kind": "backup"}, self.snapshot)
        payload = {"action": "upload", "repository": "example/band", "token": "ghp_example_token_for_unit_test", "archive": archive}
        request.return_value = {"private": False}
        with self.assertRaisesRegex(ValueError, "private"):
            private_remote.remote_action(payload, app.validate_song)
        self.assertEqual(request.call_count, 1)
        request.reset_mock()
        request.side_effect = [{"private": True}, {}]
        result = private_remote.remote_action(payload, app.validate_song)
        self.assertTrue(result["name"].endswith(archive["sha256"] + ".rpcs"))
        upload = request.call_args
        self.assertEqual(upload.args[-1], "/contents/rpcs-archives/" + result["name"])
        self.assertNotIn(b'"sha":', upload.kwargs["body"])
