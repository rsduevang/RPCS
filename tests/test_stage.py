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

    def test_rehearsal_transpose_targets_selected_song_and_rejects_stale_click(self):
        state = self.state
        state["view"]["mode"] = "rehearsal"
        state["revision"] = 1
        state["rehearsal"]["current_song_id"] = "c"
        live_text = "{title: Live}\n{key: G}\n[G]Live song\n"
        rehearsal_text = "{title: Rehearsal}\n{key: Em}\n[Em13]Rehearsal song [B7/D#]line\n"
        songs = {"a": (live_text, app.song_metadata(live_text)), "c": (rehearsal_text, app.song_metadata(rehearsal_text))}
        handler = Mock()
        handler.read_json.return_value = {"action": "transpose", "direction": "up", "mode": "rehearsal", "song_id": "c"}
        request = SimpleNamespace(path="/api/live")
        with patch.object(app, "load_state", return_value=state), \
                patch.object(app, "read_song", side_effect=songs.get), \
                patch.object(app, "save_state") as save, \
                patch.object(app, "live_state", return_value={}), \
                patch.object(app, "write_song") as write:
            app.RPCSHandler.post_action(handler, request)
            self.assertEqual(state["transpose_song_id"], "c")
            self.assertEqual(state["transpose_semitones"], 1)
            self.assertEqual(state["current_song_id"], "a")
            self.assertEqual(app.rehearsal_song(state)["key"], "Fm")
            self.assertIn("[Fm13]Rehearsal song [C7/E]line", app.rehearsal_song(state)["text"])
            self.assertEqual(app.transpose_song({"id":"a", "text":live_text, "key":"G"}, state)["text"], live_text)
            save.assert_called_once_with(state)
            write.assert_not_called()
            handler.read_json.return_value = {"action": "transpose", "direction": "up", "mode": "live", "song_id": "a"}
            handler.send_json.reset_mock()
            save.reset_mock()
            app.RPCSHandler.post_action(handler, request)
            handler.send_json.assert_called_once_with(400, {"error":"The current song changed. Try again."})
            save.assert_not_called()
            handler.read_json.return_value = {"action": "transpose", "direction": "reset", "mode": "rehearsal", "song_id": "c"}
            app.RPCSHandler.post_action(handler, request)
            self.assertEqual(app.rehearsal_song(state)["text"], rehearsal_text)
            write.assert_not_called()

    @patch.object(app, "read_song", return_value=("{title: Test}\n{tempo: 108}\n[G]Hello\n", {}))
    def test_autoscroll_clock_and_song_changes(self, _read):
        state = self.state
        state.update(band={"scroll_speed": 0.2, "bpm_pulse": True}, revision=1)
        command = {"mode": "live", "song_id": "a"}
        initial = app.transport_payload(state, 10)
        self.assertEqual(initial["status"], "stopped")
        self.assertEqual(initial["bpm"], 108)
        self.assertEqual(initial["base_speed"], 0.2)
        app.transport_action(state, {**command, "command": "start"}, 10)
        self.assertEqual(app.transport_payload(state, 13)["elapsed"], 3)
        app.transport_action(state, {**command, "command": "pause"}, 14)
        self.assertEqual(app.transport_payload(state, 20)["elapsed"], 4)
        app.transport_action(state, {**command, "command": "resume"}, 20)
        self.assertEqual(app.transport_payload(state, 22)["elapsed"], 6)
        app.transport_action(state, {**command, "command": "stop"}, 23)
        self.assertEqual(app.transport_payload(state, 30)["elapsed"], 7)
        app.transport_action(state, {**command, "command": "reset"}, 30)
        reset = app.transport_payload(state, 31)
        self.assertEqual(reset["elapsed"], 0)
        self.assertNotEqual(reset["reset_id"], initial["reset_id"])
        self.send("pedal", step=1)
        next_song = app.transport_payload(state, 32)
        self.assertEqual(next_song["song_id"], "b")
        self.assertEqual(next_song["status"], "stopped")
        self.assertEqual(next_song["elapsed"], 0)
        with self.assertRaises(app.SongError):
            app.transport_action(state, {**command, "command": "start"}, 33)

    def test_tempo_edit_preserves_chart(self):
        self.state.update(band={"scroll_speed": 0.2}, revision=1)
        source = "{title: Test}\n{tempo: 108}\n[G]Hello\n"
        with patch.object(app, "read_song", return_value=(source, {})), patch.object(app, "write_song") as write:
            app.transport_action(self.state, {"mode": "live", "song_id": "a", "command": "tempo", "bpm": 132}, 10)
            write.assert_called_once_with("a", source.replace("108", "132"))
        self.assertEqual(app.song_tempo("No tempo"), 120)
        self.assertEqual(app.song_tempo("{tempo: 96.5}"), 96.5)

    @patch.object(app, "read_song", return_value=("{title: Test}\n{tempo: 120}\n{meta: rpcs_count_in 4}\n[G]Hello\n", {}))
    def test_count_in_delays_scroll_and_elapsed_clock(self, _read):
        state = self.state
        state.update(band={"scroll_speed": 0.2}, revision=1)
        command = {"mode": "live", "song_id": "a"}
        app.transport_action(state, {**command, "command": "start"}, 10)
        first = app.transport_payload(state, 10)
        self.assertEqual(first["status"], "counting")
        self.assertEqual(first["count_remaining"], 2)
        self.assertEqual(first["count_direction"], "ascending")
        state["band"]["count_direction"] = "descending"
        self.assertEqual(app.transport_payload(state, 10)["count_direction"], "descending")
        self.assertEqual(first["elapsed"], 0)
        self.assertEqual(app.transport_payload(state, 11)["count_remaining"], 1)
        app.transport_action(state, {**command, "command": "pause"}, 11)
        self.assertEqual(app.transport_payload(state, 20)["count_remaining"], 1)
        app.transport_action(state, {**command, "command": "resume"}, 20)
        self.assertEqual(app.transport_payload(state, 20.5)["count_remaining"], .5)
        playing = app.transport_payload(state, 21.5)
        self.assertEqual(playing["status"], "running")
        self.assertEqual(playing["elapsed"], .5)
        self.assertEqual(playing["count_remaining"], 0)
        app.transport_action(state, {**command, "command": "reset"}, 22)
        self.assertEqual(app.transport_payload(state, 22)["status"], "stopped")
        app.transport_action(state, {**command, "command": "start"}, 23)
        self.assertEqual(app.transport_payload(state, 23)["count_remaining"], 2)
        self.assertEqual(app.song_count_in("{meta: rpcs_count_in Four beats}"), 4)
        self.assertEqual(app.song_count_in("{meta: rpcs_count_in 0}"), 0)

    @patch.object(app, "read_song", return_value=("{title: Test}\n{tempo: 120}\n{meta: rpcs_count_in 4}\n[G]Hello\n", {}))
    def test_preparation_delay_and_pause(self, _read):
        state = self.state
        state.update(band={"scroll_speed": 0.2, "count_delay": 5}, revision=1)
        command = {"mode": "live", "song_id": "a"}
        app.transport_action(state, {**command, "command": "start"}, 10)
        first = app.transport_payload(state, 10)
        self.assertEqual((first["prepare_remaining"], first["count_remaining"]), (5, 7))
        app.transport_action(state, {**command, "command": "pause"}, 12)
        paused = app.transport_payload(state, 20)
        self.assertEqual((paused["prepare_remaining"], paused["count_remaining"]), (3, 5))
        app.transport_action(state, {**command, "command": "resume"}, 20)
        count = app.transport_payload(state, 23)
        self.assertEqual((count["prepare_remaining"], count["count_remaining"]), (0, 2))
        self.assertEqual(app.transport_payload(state, 25.5)["elapsed"], .5)
