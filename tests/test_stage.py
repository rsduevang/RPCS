"""Regression checks for master commands. Run with python -m unittest discover -s tests."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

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

    def test_request_moves_an_existing_song_to_next_without_interrupting_live(self):
        state = self.state
        state["setlists"][0]["song_ids"] = ["previous", "a", "b", "request"]
        state["revision"] = 1
        state["jump"] = {"song_id": "a", "index": 2, "mode": "live"}
        handler = Mock()
        handler.read_json.return_value = {"action": "add-request", "setlist_id": "set", "song_id": "request"}
        with patch.object(app, "load_state", return_value=state), patch.object(app, "read_song", return_value=("", {})), \
                patch.object(app, "save_state") as save, patch.object(app, "live_state", return_value={}):
            app.RPCSHandler.post_action(handler, SimpleNamespace(path="/api/live"))
            save.assert_called_once_with(state)
            handler.send_json.assert_called_once_with(200, {})
        self.assertEqual(state["setlists"][0]["song_ids"], ["previous", "a", "request", "b"])
        self.assertEqual(state["current_song_id"], "a")
        self.assertEqual(state["transpose_semitones"], 2)
        self.assertEqual(state["jump"]["index"], 2)

    def test_request_rejects_a_changed_set_list(self):
        handler = Mock()
        handler.read_json.return_value = {"action": "add-request", "setlist_id": "previous-set", "song_id": "b"}
        with patch.object(app, "load_state", return_value=self.state), patch.object(app, "save_state") as save:
            app.RPCSHandler.post_action(handler, SimpleNamespace(path="/api/live"))
        save.assert_not_called()
        handler.send_json.assert_called_once_with(400, {"error": "The active set changed. Try again."})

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
