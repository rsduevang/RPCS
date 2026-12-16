from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import app
import band_transfer
from chart_sources import web_chart, filk_search


class WebCharts(unittest.TestCase):
    def test_permissioned_chart_offline(self):
        # Original RPCS test song, provided under the repository license.
        source = """Title: Out past midnight
Artist: RPCS
Key: Am
Time signature: 6/8
BPM: 100
{start_of_verse}
Am13    G/B
Lantern light
Fmaj7    Em
Over the sea
{end_of_verse}

{start_of_chorus}
[C]Bring the [G]boat in
[Am]Home to [F]me
{end_of_chorus}
{c:License (Lyrics & Music): MIT}"""
        with patch("chart_sources.download_chart", return_value=source):
            text, meta = app.validate_song(web_chart({"url": "https://raw.githubusercontent.com/example/chart.pro"}))
        self.assertEqual(meta["key"], "Am")
        for item in ("[Am13]Lantern [G/B]light", "[Fmaj7]Over the [Em]sea", "{tempo: 100}",
                     "{time: 6/8}", "{artist: RPCS}", "{c:License (Lyrics & Music): MIT}",
                     "{end_of_verse}\n\n{start_of_chorus}", "raw.githubusercontent.com"):
            self.assertIn(item, text)
        with tempfile.TemporaryDirectory() as folder, patch("socket.create_connection", side_effect=AssertionError):
            root = Path(folder)
            with patch.multiple(app, DATA_DIR=root, SONGS_DIR=root/"songs", STATE_FILE=root/"state.json"):
                app.write_song("midnight", text)
                archive = app.transfer_archive({"kind": "backup"}, app.band_snapshot(app.load_state()))
            with patch.multiple(app, DATA_DIR=root/"master", SONGS_DIR=root/"master"/"songs", STATE_FILE=root/"master"/"state.json"):
                restored = band_transfer.open_archive(archive, app.validate_song)["content"]["songs"]
                app.write_song("midnight", restored["midnight"])
                self.assertEqual(app.read_song("midnight")[0], text)

    def test_missing_and_override(self):
        for prefix in ("", "{tempo: 56}\n"):
            draft = web_chart({"title": "Tune", "text": prefix + "[Dm]Blue", "tempo": "122"})
            self.assertEqual(draft.count("{tempo:"), 1)
            self.assertIn("{tempo: 122}", draft)

    def test_reject_invalid(self):
        for data in ({"url": "https://localhost/a"}, {"url": "http://filksongbook.com/songs/x"},
                     {"text": "Just lyrics"}, {"text": "<html>[A]song"}, {"text": "[A]hi", "tempo": "0"}):
            with self.assertRaises(ValueError):
                web_chart(data)

    def test_index(self):
        url = "https://filksongbook.com/songs/Chordpro/example.pro"
        row = f"""<li class="song-entry"><a href='a'>My Song</a> (The Band) <a href='{url}' download>file</a></li>"""
        with patch("chart_sources.download_chart", return_value=row):
            self.assertEqual(filk_search("song", "band"), [{"label": "My Song (The Band)", "url": url}])
            self.assertFalse(filk_search("song", "other"))

