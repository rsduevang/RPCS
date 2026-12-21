from pathlib import Path
import unittest
from unittest.mock import patch

import app
from moises_import import import_moises_pdf, import_musicxml


PDF_FIXTURE = Path(__file__).parent / "fixtures" / "moises-chord-chart.pdf"
MUSICXML = b'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">
<score-partwise version="4.0">
  <work><work-title>RPCS Test Band_ Aftenlys</work-title></work>
  <part id="P1">
    <measure number="1">
      <attributes><key><fifths>-1</fifths><mode>minor</mode></key><time><beats>4</beats><beat-type>4</beat-type></time></attributes>
      <direction><sound tempo="120"/></direction>
      <harmony><root><root-step>D</root-step></root><kind>minor-13th</kind></harmony>
      <note><rest/><duration>4</duration></note>
    </measure>
    <measure number="2">
      <harmony><root><root-step>G</root-step></root><kind>dominant</kind><bass><bass-step>B</bass-step><bass-alter>-1</bass-alter></bass></harmony>
      <harmony><root><root-step>C</root-step></root><kind text="add9">major</kind><degree print-object="no"><degree-value>9</degree-value><degree-alter>0</degree-alter><degree-type>add</degree-type></degree></harmony>
    </measure>
    <measure number="3"><note><rest/><duration>4</duration></note></measure>
    <measure number="4"><harmony><root><root-step>A</root-step></root><kind>minor</kind></harmony></measure>
    <measure number="5"><harmony><root><root-step>F</root-step></root><kind>major-seventh</kind></harmony></measure>
  </part>
</score-partwise>'''


class MoisesImports(unittest.TestCase):
    def test_pdf_layout_and_repeated_sections(self):
        result = import_moises_pdf(PDF_FIXTURE.read_bytes(), PDF_FIXTURE.name)
        text, metadata = app.validate_song(result["text"])
        self.assertEqual(metadata, {"title": "Aftenlys", "artist": "RPCS Test Band", "key": "Am"})
        self.assertNotIn("{tempo:", text)
        self.assertIn("[Am13]Æbler og [G/B]blå skyer", text)
        self.assertIn("[F]Vi går [Cmaj7]mod lyset\n[Dm7]Hør den stil[E7]le vind\n{end_of_chorus}", text)
        self.assertIn("| [Am] | [G/B] |", text)
        self.assertEqual(text.count("{start_of_chorus:"), 2)
        self.assertEqual(text.count("{end_of_chorus}"), 2)
        self.assertNotIn("Moises.ai", text)
        self.assertEqual(result["warnings"], [])

    def test_pdf_warning_and_invalid_files(self):
        from moises_import import extract_pdf_rows
        rows, _ = extract_pdf_rows(PDF_FIXTURE.read_bytes())
        with patch("moises_import.extract_pdf_rows", return_value=(rows, True)):
            result = import_moises_pdf(PDF_FIXTURE.read_bytes(), PDF_FIXTURE.name)
            self.assertTrue(any("no selectable text" in warning for warning in result["warnings"]))
        with self.assertRaises(ValueError):
            import_moises_pdf(b"not a PDF", "sample.pdf")
        with self.assertRaises(ValueError):
            import_moises_pdf(b"%PDF-1.7\ntruncated", "sample.pdf")

    def test_musicxml_measure_order_and_metadata(self):
        with patch("socket.create_connection", side_effect=AssertionError("unexpected network access")):
            result = import_musicxml(MUSICXML, "chart.musicxml")
        text, metadata = app.validate_song(result["text"])
        self.assertEqual(metadata, {"title": "Aftenlys", "artist": "RPCS Test Band", "key": "Dm"})
        self.assertIn("{tempo: 120}\n{time: 4/4}", text)
        self.assertIn("| [Dm13] | [G7/Bb] [Cadd9] |  | [Am] |\n| [Fmaj7] |", text)
        self.assertIn("{start_of_instrumental}", text)
        self.assertTrue(any("no lyrics" in warning for warning in result["warnings"]))

    def test_musicxml_with_lyrics_and_invalid_input(self):
        source = MUSICXML.replace(b"<rest/><duration>4</duration>", b"<duration>4</duration><lyric><text>Aftenlys</text></lyric>", 1)
        result = import_musicxml(source, "chart.xml")
        self.assertIn("[Dm13]Aftenlys", result["text"])
        self.assertIn("{start_of_verse}", result["text"])
        self.assertEqual(result["warnings"], [])
        for invalid in (b"<score-timewise/>", b"<score-partwise/>", b"invalid XML",
                        '<!DOCTYPE x [<!ENTITY z "x">]><score-partwise/>'.encode("utf-16")):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                import_musicxml(invalid, "chart.xml")
