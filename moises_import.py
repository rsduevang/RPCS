"""Local conversion of Moises chord charts into editable ChordPro drafts."""
from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import re
from xml.etree import ElementTree as ET

from chart_sources import PASTED_CHORD

MAX_IMPORT_BYTES = 16 * 1024 * 1024
MAX_PAGES = 60
MAX_GLYPHS = 180_000
SECTION_NAMES = {
    "intro": "intro", "verse": "verse", "vers": "verse", "chorus": "chorus",
    "omkvæd": "chorus", "omk": "chorus", "refrain": "chorus", "bridge": "bridge",
    "bro": "bridge", "pre-chorus": "pre_chorus", "pre chorus": "pre_chorus",
    "instrumental solo": "instrumental", "instrumental": "instrumental",
    "solo": "solo", "interlude": "interlude", "mellemspil": "interlude",
    "outro": "outro", "coda": "coda", "tag": "tag", "afslutning": "outro",
}
SECTION = re.compile(r"^\[?(" + "|".join(sorted(SECTION_NAMES, key=len, reverse=True)) +
                     r")(?:\s+([0-9]+|[A-Z]))?\]?:?$", re.I)
METADATA = re.compile(r"^(title|titel|artist|kunstner|by|af|key|toneart|original key|"
                      r"tempo|bpm|time|time signature|taktart)\s*:\s*(.+)$", re.I)
KEY = re.compile(r"^([A-G])([#b♯♭]?)(?:\s*(major|maj|minor|min|m|dur|mol))?$", re.I)
BAR = re.compile(r"^[|‖:]+$")


def clean(value):
    return re.sub(r"[{}\r\n\x00]", " ", str(value or "")).strip()


def normalize_key(value):
    match = KEY.fullmatch(clean(value))
    if not match:
        return ""
    suffix = "m" if (match[3] or "").lower() in ("minor", "min", "m", "mol") else ""
    return match[1].upper() + match[2].replace("♯", "#").replace("♭", "b") + suffix


def normalize_tempo(value):
    match = re.fullmatch(r"(\d{1,3}(?:\.\d+)?)\s*(?:BPM)?", clean(value), re.I)
    if match and 1 <= float(match[1]) <= 999:
        return f"{float(match[1]):g}"
    return ""


def split_title(value):
    """Moises names uploads 'Artist_ Song title' when the name contains a colon."""
    title = clean(value)
    match = re.fullmatch(r"(.+?)_\s+(.+)", title)
    if match:
        return match[2].strip(), match[1].strip()
    return title, ""


def header_lines(metadata, filename):
    title = metadata.get("title") or clean(Path(filename).stem.replace("_", " ")) or "Imported song"
    title, inferred_artist = split_title(title)
    fields = {"title": title, "artist": metadata.get("artist") or inferred_artist,
              "key": metadata.get("key"), "tempo": metadata.get("tempo"), "time": metadata.get("time")}
    return [f"{{{name}: {clean(value)}}}" for name, value in fields.items() if value]


@dataclass(frozen=True)
class PdfRow:
    page: int
    page_height: float
    y: float
    size: float
    text: str
    positions: tuple[float, ...]
    right: float
    chord_color: bool

    def chords(self):
        tokens = [(self.positions[m.start()], m[0]) for m in re.finditer(r"\S+", self.text)]
        if not tokens:
            return []
        chords = []
        for position, text in tokens:
            if BAR.fullmatch(text):
                continue
            symbol = text.strip("[]")
            if symbol.upper() in ("NC", "N.C", "N.C."):
                symbol = "N.C."
            if not PASTED_CHORD.fullmatch(symbol):
                return []
            chords.append((position, symbol))
        return chords


def pdf_row(chars, page_number, page_height):
    chars = sorted(chars, key=lambda char: char.x0)
    size = max(float(char.size) for char in chars)
    text = []
    positions = []
    previous = None
    colored = 0
    for char in chars:
        value = char.get_text()
        color = char.graphicstate.ncolor
        if isinstance(color, (tuple, list)) and len(color) == 3 and color[1] - color[0] > .2 and color[2] - color[0] > .2:
            colored += 1
        if previous is not None and not value.isspace() and text and not text[-1].isspace():
            if char.x0 - previous.x1 > max(1.0, min(char.size, previous.size) * .17):
                text.append(" ")
                positions.append((char.x0 + previous.x1) / 2)
        if value.isspace():
            if text and not text[-1].isspace():
                text.append(" ")
                positions.append(char.x0)
        else:
            width = (char.x1 - char.x0) / max(1, len(value))
            for index, character in enumerate(value):
                text.append(character)
                positions.append(char.x0 + width * index)
        previous = char
    while text and text[-1].isspace():
        text.pop()
        positions.pop()
    return PdfRow(page_number, page_height, float(chars[0].matrix[5]), size, "".join(text),
                  tuple(positions), max(char.x1 for char in chars), colored > len(chars) * .75)


def extract_pdf_rows(raw):
    if not raw.startswith(b"%PDF-"):
        raise ValueError("This file is not a PDF.")
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LAParams, LTChar
    from pdfminer.pdfexceptions import PDFException
    from pdfminer.psexceptions import PSException

    def characters(element):
        if isinstance(element, LTChar):
            if element.upright:
                yield element
        elif hasattr(element, "__iter__"):
            for child in element:
                yield from characters(child)

    rows = []
    image_only = False
    total = 0
    try:
        for page_number, page in enumerate(extract_pages(BytesIO(raw), laparams=LAParams(all_texts=True)), 1):
            if page_number > MAX_PAGES:
                raise ValueError("PDF chord charts must have 60 pages or fewer.")
            chars = sorted(characters(page), key=lambda char: (-char.matrix[5], char.x0))
            total += len(chars)
            if total > MAX_GLYPHS:
                raise ValueError("The PDF contains too much text to import as one song.")
            if not chars:
                image_only = True
                continue
            grouped = []
            for char in chars:
                if grouped and abs(char.matrix[5] - grouped[-1][0].matrix[5]) <= 1.8:
                    grouped[-1].append(char)
                else:
                    grouped.append([char])
            rows.extend(row for group in grouped if (row := pdf_row(group, page_number, page.height)).text)
    except (PDFException, PSException, EOFError, OSError, RecursionError, TypeError) as error:
        raise ValueError("Could not read the PDF. Export an unlocked, text-based chord chart.") from error
    if not rows:
        raise ValueError("No selectable text was found in the PDF. Export a text-based chord chart.")
    return rows, image_only


def section_heading(text):
    match = SECTION.fullmatch(text.strip())
    if not match:
        return None
    name = SECTION_NAMES[match[1].lower()]
    label = match[1].title() + (" " + match[2] if match[2] else "")
    return name, label


def pdf_metadata(rows, warnings, filename):
    metadata = {}
    header = True
    body = []
    title_size = 0
    for index, row in enumerate(rows):
        text = row.text.strip()
        if re.fullmatch(r"(?:chords generated with moises\.ai|moises)", text, re.I):
            continue
        if re.fullmatch(r"(?:page\s+)?\d+(?:\s*/\s*\d+)?", text, re.I) and (
                row.y < 42 or row.y > row.page_height - 42):
            continue
        if row.page > 1 and text == metadata.get("title") and row.y > row.page_height * .8:
            continue
        match = METADATA.fullmatch(text)
        if match and header:
            field = match[1].lower()
            value = clean(match[2])
            if field in ("title", "titel"):
                metadata["title"] = value
            elif field in ("artist", "kunstner", "by", "af"):
                metadata["artist"] = value
            elif field in ("key", "toneart", "original key"):
                metadata["key"] = normalize_key(value)
            elif field in ("tempo", "bpm"):
                metadata["tempo"] = normalize_tempo(value)
            elif re.fullmatch(r"\d+/\d+", value):
                metadata["time"] = value
            continue
        if header and not metadata.get("title") and row.size >= 15 and not section_heading(text) and not row.chords():
            metadata["title"] = text
            title_size = row.size
            continue
        if (header and title_size and not metadata.get("artist") and not split_title(metadata["title"])[1]
                and row.size < title_size and not section_heading(text) and not row.chords() and not body
                and len(text) <= 80 and row.y > row.page_height * .75
                and index + 1 < len(rows)
                and (METADATA.fullmatch(rows[index + 1].text) or section_heading(rows[index + 1].text))):
            metadata["artist"] = text
            warnings.add("Artist was inferred from the PDF header. Check before saving.")
            title_size = 0
            continue
        header = False
        body.append(row)
    if not metadata.get("title"):
        warnings.add("Song title was taken from the filename. Check before saving.")
    return header_lines(metadata, filename), body


def align_pdf_chords(chords, lyric, warnings):
    pieces = []
    cursor = 0
    for x, symbol in chords:
        if x >= lyric.right:
            position = len(lyric.text)
        elif x <= lyric.positions[0]:
            position = 0
        else:
            position = min(range(len(lyric.positions)), key=lambda index: abs(lyric.positions[index] - x))
            if lyric.text[position].isspace():
                position += 1
        position = max(cursor, position)
        if (pieces and position == cursor) or x > lyric.right + lyric.size:
            warnings.add("Some chords share a lyric position or extend past the lyric. Check their placement.")
        pieces.extend((lyric.text[cursor:position], f"[{symbol}]"))
        cursor = position
    return "".join(pieces) + lyric.text[cursor:]


def import_moises_pdf(raw, filename):
    if not 0 < len(raw) <= MAX_IMPORT_BYTES:
        raise ValueError("PDF files must be 16 MB or smaller.")
    rows, image_only = extract_pdf_rows(raw)
    warnings = set()
    if image_only:
        warnings.add("Some PDF pages have no selectable text and could not be imported.")
    metadata, rows = pdf_metadata(rows, warnings, filename)
    output = []
    section = None
    chord_count = 0
    index = 0
    while index < len(rows):
        row = rows[index]
        index += 1
        heading = section_heading(row.text)
        if heading:
            if section:
                output.extend((f"{{end_of_{section}}}", ""))
            section, label = heading
            output.append(f"{{start_of_{section}: {label}}}")
            continue
        chords = row.chords()
        if not chords:
            if row.chord_color:
                warnings.add("A colored chord row could not be interpreted. Its text was preserved.")
            output.append(row.text)
            continue
        chord_count += len(chords)
        following = rows[index] if index < len(rows) else None
        if following and not section_heading(following.text) and not following.chords() and not following.chord_color:
            same_page = following.page == row.page
            if (same_page and 0 < row.y - following.y <= max(26, row.size * 2.4)) or not same_page:
                if not same_page:
                    warnings.add("A chord row was aligned to lyrics across a PDF page break. Check its placement.")
                if not row.chord_color and len(chords) == 1 and chords[0][1] == "A":
                    warnings.add("An isolated A was interpreted as a chord. Check its placement.")
                output.append(align_pdf_chords(chords, following, warnings))
                index += 1
                continue
        symbols = iter(symbol for _, symbol in chords)
        output.append(" ".join(token if BAR.fullmatch(token) else f"[{next(symbols)}]"
                               for token in row.text.split()))
    if section:
        output.append(f"{{end_of_{section}}}")
    if not chord_count:
        raise ValueError("No chord symbols were found in the PDF. Choose a Moises chord chart.")
    return {"text": "\n".join(metadata + [""] + output) + "\n", "warnings": sorted(warnings)}


KIND_SUFFIX = {
    "major": "", "minor": "m", "augmented": "aug", "diminished": "dim", "dominant": "7",
    "major-seventh": "maj7", "minor-seventh": "m7", "diminished-seventh": "dim7",
    "augmented-seventh": "aug7", "half-diminished": "m7b5", "major-minor": "mMaj7",
    "major-sixth": "6", "minor-sixth": "m6", "dominant-ninth": "9", "major-ninth": "maj9",
    "minor-ninth": "m9", "dominant-11th": "11", "major-11th": "maj11", "minor-11th": "m11",
    "dominant-13th": "13", "major-13th": "maj13", "minor-13th": "m13",
    "suspended-second": "sus2", "suspended-fourth": "sus4", "power": "5", "other": "",
}
MAJOR_KEYS = ("Cb", "Gb", "Db", "Ab", "Eb", "Bb", "F", "C", "G", "D", "A", "E", "B", "F#", "C#")
MINOR_KEYS = ("Abm", "Ebm", "Bbm", "Fm", "Cm", "Gm", "Dm", "Am", "Em", "Bm", "F#m", "C#m", "G#m", "D#m", "A#m")


def xml_pitch(element, name):
    step = (element.findtext(f"{name}-step") or "").upper()
    alter = element.findtext(f"{name}-alter") or "0"
    if step not in "ABCDEFG" or len(step) != 1 or alter not in ("-2", "-1", "0", "1", "2"):
        return ""
    return step + ("bb" if alter == "-2" else "b" if alter == "-1" else "##" if alter == "2" else "#" if alter == "1" else "")


def xml_harmony(element, warnings):
    kind = element.find("kind")
    root = element.find("root")
    if kind is not None and kind.text == "none":
        return "N.C."
    if kind is None or root is None or not (pitch := xml_pitch(root, "root")):
        warnings.add("Some MusicXML harmonies could not be represented as chord symbols.")
        return ""
    suffix = (kind.get("text") or "").strip() or KIND_SUFFIX.get(kind.text, "")
    if kind.text not in KIND_SUFFIX and not suffix:
        warnings.add("Some MusicXML chord qualities were unclear. Check the draft.")
    for degree in element.findall("degree"):
        value = degree.findtext("degree-value") or ""
        if not re.fullmatch(r"\d{1,2}", value):
            continue
        alter = degree.findtext("degree-alter", "0")
        accidental = {"-1": "b", "0": "", "1": "#"}.get(alter)
        if accidental is None:
            warnings.add("Some MusicXML chord alterations need review.")
            continue
        prefix = {"add":"add", "subtract":"no", "alter":""}.get(degree.findtext("degree-type"), "")
        degree_text = prefix + accidental + value
        if degree_text not in suffix and not (degree.get("print-object") == "no" and value in suffix):
            suffix += degree_text
    bass = element.find("bass")
    bass_note = xml_pitch(bass, "bass") if bass is not None else ""
    return clean(pitch + suffix + ("/" + bass_note if bass_note else "")).replace("[", "").replace("]", "")


def import_musicxml(raw, filename):
    if not 0 < len(raw) <= MAX_IMPORT_BYTES:
        raise ValueError("MusicXML files must be 16 MB or smaller.")
    # MusicXML commonly has a public DOCTYPE. ElementTree never loads its
    # external DTD, and internal entity declarations are rejected.
    if re.search(rb"<!ENTITY|<!DOCTYPE[^>]*\[", raw.replace(b"\x00", b""), re.I):
        raise ValueError("MusicXML files with custom XML entities are not supported.")
    try:
        root = ET.fromstring(raw)
    except (ET.ParseError, ValueError) as error:
        raise ValueError("Could not read the MusicXML chord chart.") from error
    for element in root.iter():
        element.tag = element.tag.rsplit("}", 1)[-1]
    if root.tag != "score-partwise":
        raise ValueError("Choose an uncompressed, partwise MusicXML chord chart.")
    warnings = set()
    title = root.findtext("work/work-title") or root.findtext("movement-title") or ""
    artist = next((creator.text for creator in root.findall("identification/creator")
                   if creator.get("type") in ("artist", "performer", "composer") and creator.text), "")
    metadata = {"title": title, "artist": artist}
    part = next((part for part in root.findall("part") if part.find(".//harmony") is not None), None)
    if part is None:
        raise ValueError("No chord symbols were found in the MusicXML file.")
    key = part.find(".//key")
    if key is not None and re.fullmatch(r"-?\d", key.findtext("fifths", "")):
        fifths = int(key.findtext("fifths"))
        mode = key.findtext("mode")
        if -7 <= fifths <= 7 and mode in ("major", "minor"):
            metadata["key"] = (MINOR_KEYS if mode == "minor" else MAJOR_KEYS)[fifths + 7]
    time = part.find(".//time")
    if time is not None:
        meter = f"{time.findtext('beats', '')}/{time.findtext('beat-type', '')}"
        if re.fullmatch(r"\d+/\d+", meter):
            metadata["time"] = meter
    sound = next((element for element in part.iter("sound") if element.get("tempo")), None)
    metadata["tempo"] = normalize_tempo(sound.get("tempo") if sound is not None else part.findtext(".//per-minute"))
    has_lyrics = any(lyric.findtext("text") for lyric in part.iter("lyric"))
    if not has_lyrics:
        warnings.add("This MusicXML chart contains chords but no lyrics. Import the PDF for lyrics.")
    measures = []
    chord_count = 0
    for measure in part.findall("measure"):
        pieces = []
        for child in measure:
            if child.tag == "harmony":
                symbol = xml_harmony(child, warnings)
                if symbol:
                    chord_count += 1
                    pieces.append(f"[{symbol}]")
            elif child.tag == "note" and has_lyrics:
                lyric = child.find("lyric")
                if lyric is not None and (text := lyric.findtext("text")):
                    pieces.append(clean(text) + (" " if lyric.findtext("syllabic") not in ("begin", "middle") else ""))
        measures.append(("".join(pieces) if has_lyrics else " ".join(pieces)).strip())
    if not chord_count:
        raise ValueError("No supported chord symbols were found in the MusicXML file.")
    lines = ["| " + " | ".join(measures[index:index + 4]) + " |" for index in range(0, len(measures), 4)]
    return {"text": "\n".join(header_lines(metadata, filename) + ["", "{start_of_instrumental}" if not has_lyrics else "{start_of_verse}"]
                                  + lines + ["{end_of_instrumental}" if not has_lyrics else "{end_of_verse}", ""]),
            "warnings": sorted(warnings)}
