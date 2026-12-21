import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import app
import band_transfer
import personal


class PersonalWorkspaceTest(unittest.TestCase):
    def setUp(self):
        self.folder = TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        root = Path(self.folder.name)
        paths = patch.multiple(app, DATA_DIR=root, SONGS_DIR=root / "songs", STATE_FILE=root / "state.json")
        paths.start()
        self.addCleanup(paths.stop)
        self.state = app.load_state()
        profile = {"action": "save", "name": "Alex", "instrument": "Bass", "band": "The Test Band", "display": "bass", "sings": True}
        personal.select_profile(self.state, profile, app.DISPLAY_CHOICES)
        self.member = personal.profile(self.state)["member"]
        personal.select_profile(self.state, {**profile, "name": "Sam", "instrument": "Guitar"}, app.DISPLAY_CHOICES)
        self.other = personal.profile(self.state)["member"]
        personal.select_profile(self.state, {"action": "select", "member_id": self.member["id"]}, app.DISPLAY_CHOICES)
        app.write_song("a", "{title: A}\n{artist: Test}\n{key: Am}\n[Am]Lyrics\n")
        app.write_song("b", "{title: B}\n[G]Other\n")
        self.state["setlists"] = [{"id": "set-one", "name": "One", "song_ids": ["a"]}]
        self.state["rehearsal"]["kept"] = [self.note("mine", self.member), self.note("other", self.other), self.note("public", None)]
        app.save_state(self.state)

    def note(self, identifier, member):
        return {"id": identifier, "participant_id": member["id"] if member else "all", "visibility": "private" if member else "public",
                "created_by": "member" if member else "band-leader", "name": member["name"] if member else "All", "instrument": member["instrument"] if member else "Band",
                "song_id": "a", "song_title": "A", "location": "Whole song", "note": identifier, "created_at": 1, "kept_at": 1}

    def test_profile_and_share_privacy(self):
        self.assertEqual(personal.profile(app.load_state())["member"]["id"], self.member["id"])
        snapshot = app.band_snapshot(app.load_state())
        for private, expected in ((False, {"public"}), (True, {"public", "mine"})):
            archive = personal.selected_archive(snapshot, {"setlist_ids": ["set-one"], "include_private": private}, self.member)
            opened = band_transfer.open_archive(archive, app.validate_song)
            self.assertEqual(set(opened["content"]["notes"]), expected)
            self.assertEqual(set(opened["content"]["songs"]), {"a"})
            self.assertFalse(opened["content"]["settings"])
        token = personal.store_share(archive)
        self.assertEqual(personal.read_share(token), archive)
        personal.cancel_share(token)
        self.assertIsNone(personal.read_share(token))

    def test_session_review_preserves_library(self):
        snapshot = app.band_snapshot(app.load_state())
        song = {"id": "host-song", "text": "{title: A}\n{artist: Test}\n{key: G}\n[G]Different arrangement\n"}
        host_note = dict(self.note("host-note", self.other), song_id="host-song")
        archive = personal.session_archive(song, [host_note], snapshot, self.member, app.song_metadata, app.validate_song)
        rows = band_transfer.planned_changes(snapshot, band_transfer.open_archive(archive, app.validate_song))
        self.assertEqual({(row["group"], row["status"]) for row in rows}, {("songs", "conflict"), ("notes", "add")})
        note = next(row["incoming"] for row in rows if row["group"] == "notes")
        self.assertEqual(note["participant_id"], self.member["id"])
        self.assertEqual(note["name"], self.other["name"])
        self.assertEqual(app.read_song("a")[1]["key"], "Am")

    def test_lan_only(self):
        self.assertEqual(personal.lan_target("http://192.168.10.5:8000/rehearsal?pin=123456")[:2], ("192.168.10.5", 8000))
        for bad in ("http://example.org", "https://192.168.1.1/rehearsal", "http://8.8.8.8/rehearsal", "http://192.168.1.1/admin"):
            with self.assertRaises(ValueError):
                personal.lan_target(bad)
