"""Regression checks for master commands. Run with python -m unittest discover -s tests."""
import unittest
from unittest.mock import patch

import app


class StageTest(unittest.TestCase):
    def setUp(self):
        self.state = {
            "view": {"mode": "live"},
            "active_setlist_id": "set",
            "current_song_id": "a",
            "setlists": [{"id": "set", "song_ids": ["a", "b"]}],
            "rehearsal": {"current_song_id": "a", "song_ids": ["a", "c"]},
            "transpose_song_id": "a",
            "transpose_semitones": 2,
        }

    def send(self, action, **changes):
        args = dict(mode="live", song_id="a", setlist_id="set", action=action)
        app.performance_action(self.state, {**args, **changes})

    @patch.object(app, "read_song", return_value=("{soc}\n{eoc}\n{start_of_chorus}\n{end_of_chorus}\n{start_of_ending}", {}))
    def test_section_repeats_and_bounds(self, _read):
        self.send("jump", index=2)
        first = self.state["jump"]
        self.send("jump", index=2)
        self.assertNotEqual(first["id"], self.state["jump"]["id"])
        self.send("jump", index=3)
        self.send("jump", index=0)
        for index in (-1, 4, True, "2"):
            with self.assertRaises(app.SongError):
                self.send("jump", index=index)

    def test_pedal_does_not_wrap_or_skip(self):
        for args in (dict(step=-1), dict(step=2), dict(step=True), dict(step=1, setlist_id="old")):
            with self.assertRaises(app.SongError):
                self.send("pedal", **args)
        self.send("pedal", step=1)
        self.assertEqual(self.state["current_song_id"], "b")
        self.assertEqual(self.state["transpose_semitones"], 0)
        with self.assertRaises(app.SongError):
            self.send("pedal", step=1)
        with self.assertRaises(app.SongError):
            self.send("pedal", song_id="b", step=1)
        self.send("pedal", song_id="b", step=-1)
        self.assertEqual(self.state["current_song_id"], "a")

    def test_rehearsal_does_not_move_live_set(self):
        self.state["view"]["mode"] = "rehearsal"
        with self.assertRaises(app.SongError):
            self.send("pedal", step=1)
        self.send("pedal", mode="rehearsal", step=1)
        self.assertEqual(self.state["rehearsal"]["current_song_id"], "c")
        self.assertEqual(self.state["current_song_id"], "a")
