import unittest

import app


class NashvilleDisplayTest(unittest.TestCase):
    def test_quality_accidentals_and_key_changes(self):
        song = "{title: Test}\n{key: C}\n[C]one [G]two [Am]three [F]four\n[Ebmaj7/G]flat [F#dim]sharp [C6/9]six\n{key: Am}\n[Am]minor [E7/G#]dominant\n{key: D}\n[D]new [F#m]key\n[unknown]as written"
        result = app.nashville_text(song)
        self.assertIn("[1]one [5]two [6m]three [4]four", result)
        self.assertIn("[b3maj7/5]flat [#4dim]sharp [16/9]six", result)
        self.assertIn("[6m]minor [37/#5]dominant", result)
        self.assertIn("[1]new [3m]key", result)
        self.assertIn("[unknown]as written", result)
        self.assertEqual(app.nashville_text("[Am]no key"), "[Am]no key")
        shifted, initial = app.transpose_chordpro_text(song, 2)
        self.assertEqual(initial, "D")
        self.assertIn("[1]one [5]two [6m]three [4]four", app.nashville_text(shifted))

    def test_profile_role_band_and_raw_source(self):
        text = "{title: Test}\n{key: C}\n[Am13]line"
        state = {"band": {
            "musician_display": "nashville",
            "members": [
                {"id": "memberone", "instrument": "Guitar", "display": "chords"},
                {"id": "membertwo", "instrument": "Bass", "display": "follow"},
                {"id": "memberthree", "instrument": "Keys", "display": "follow"},
            ],
            "roles": [
                {"name": "Guitar", "display": "follow", "offset": 0},
                {"name": "Bass", "display": "bass", "offset": 0},
                {"name": "Keys", "display": "follow", "offset": 2},
            ]
        }}
        song = {"id": "test", "text": text, "key": "C"}
        guitar = app.member_chart(state, "memberone", song)
        bass = app.member_chart(state, "membertwo", song)
        keys = app.member_chart(state, "memberthree", song)
        self.assertEqual(guitar["text"], text)
        self.assertIn("[Am]line", bass["text"])
        self.assertIn("[6m13]line", keys["text"])
        self.assertIn("[Bm13]line", keys["display_source"])
        self.assertEqual(song["text"], text)


    def test_combined_displays(self):
        text = "{title: Combined}\n{key: C}\n[Am13]line [E7/G#]two\n{key: D}\n[F#m]three"
        self.assertIn("[Am13 · 6m13]line [E7/G# · 37/#5]two", app.nashville_text(text, "chords-nashville"))
        self.assertIn("[Am · 6m13]line [G# · 37/#5]two", app.nashville_text(text, "bass-nashville"))
        self.assertIn("[F#m · 3m]three", app.nashville_text(text, "chords-nashville"))
        self.assertEqual(app.nashville_text("[Am]no key", "bass-nashville"), "[Am]no key")
