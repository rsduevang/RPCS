from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import app
import band_transfer
from chart_sources import web_chart, chordie_search, chordie_versions, opensong_chart, paste_chart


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
        for data in ({"url": "https://localhost/a"}, {"url": "https://filksongbook.com/songs/Chordpro/example.pro"},
                     {"text": "Just lyrics"}, {"text": "<html>[A]song"}, {"text": "[A]hi", "tempo": "0"}):
            with self.assertRaises(ValueError):
                web_chart(data)

    def test_chordie_search_versions_and_chart(self):
        search_html = '<a class="search-result-song-link" href="/source-songs/1/"><span>My Song</span> <span class="search-result-artist">The Band</span><span class="search-result-excerpt">ignored</span></a><a href="/songs/23/">Versions</a>'
        version_html = '<li class="song-version"><div class="song-version-title"><h3><a href="/source-songs/4/">My Song</a></h3><span>The Band</span></div><span class="catalogue-format-label">Chords</span></li>'
        raw = '<pre class="chordpro">{title: My Song}\n{artist: The Band}\n{key: Am}\n[Am]Line [E7/G#]here &amp; there</pre>'
        with patch("chart_sources.fetch_text", side_effect=[search_html, version_html, raw]):
            matches = chordie_search("song", "band")
            self.assertEqual(matches[0]["artist"], "The Band")
            versions = chordie_versions(matches[0]["versions"])
            draft = web_chart({"url": versions[0]["url"]})
        self.assertIn("[Am]Line [E7/G#]here & there", draft)
        self.assertIn("chordie.com/source-songs/4/", draft)

    def test_opensong_section_order_and_metadata(self):
        xml = """<?xml version="1.0" encoding="UTF-8"?>
<song><title>Midnight</title><author>RPCS</author><copyright>MIT</copyright><key>Am</key><capo>2</capo><tempo>95</tempo><timesig>6/8</timesig><presentation>V1 C V2 C</presentation><lyrics>[V1]
.Am    E7/G#
 North wind
[C]
.F     G/B
 Come home
[V2]
.Dm    Am
 Clear sky</lyrics></song>"""
        chart = opensong_chart(xml.encode(), "file")
        self.assertIn("[Am]North [E7/G#]wind", chart)
        self.assertIn("[F]Come h[G/B]ome", chart)
        self.assertEqual(chart.count("{start_of_chorus: C}"), 2)
        for tag in ("{artist: RPCS}", "{copyright: MIT}", "{key: Am}", "{capo: 2}", "{tempo: 95}", "{time: 6/8}"):
            self.assertIn(tag, chart)
        self.assertIn("{end_of_chorus}\n\n{start_of_verse: V2}", chart)
        self.assertEqual(app.validate_song(chart)[1]["title"], "Midnight")
        with self.assertRaises(ValueError):
            opensong_chart(b"<set/>", "invalid")
        with self.assertRaises(ValueError):
            opensong_chart(b"<!DOCTYPE song><song><lyrics>test</lyrics></song>", "invalid")

    def test_paste_song_preserves_chords_sections_and_lyrics(self):
        data = {"title": "Original rehearsal tune", "artist": "RPCS", "key": "D", "tempo": "110", "text":
                "[Verse 1]\nD     A\nFirst phrase\nG Another line with A word\n[Chorus]\n**G** A new day\n**Em7/B** Last line\n[Chorus]\n[A]Existing chord"}
        result = paste_chart(data)
        text = result["text"]
        self.assertIn("{title: Original rehearsal tune}", text)
        self.assertIn("{key: D}", text)
        self.assertIn("{tempo: 110}", text)
        self.assertIn("[D]First [A]phrase", text)
        self.assertIn("[G]Another line with A word", text)
        self.assertIn("[G]A new day", text)
        self.assertIn("[Em7/B]Last line", text)
        self.assertIn("[A]Existing chord", text)
        self.assertEqual(text.count("{start_of_chorus: Chorus}"), 2)
        self.assertTrue(result["warnings"])

    def test_flattened_paste_and_unmarked_a(self):
        original = "[Verse 1] D First phrase about arriving in the morning G Second phrase about walking home in the evening D                 A Third phrase and then a long line about a dream that will not disappear [Chorus] **G** A new day **D** Home again"
        result = paste_chart({"title": "Original", "text": original})
        text = result["text"]
        self.assertIn("[D]First phrase", text)
        self.assertIn("[G]Second phrase", text)
        self.assertIn("[A]", text)
        self.assertIn("{start_of_chorus: Chorus}", text)
        self.assertIn("A new day", text)
        self.assertTrue(result["warnings"])
