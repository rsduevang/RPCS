"""Local-first ChordPro song library for RPCS."""

from __future__ import annotations

import base64
import band_transfer
import beatbuddy
import connections
import json
import os
import private_remote
import personal
from https_trust import create_context as github_update_context
import re
import io
import ipaddress
import platform
import secrets
import shutil
import socket
import ssl
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit


ROOT = Path(__file__).resolve().parent
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", ROOT))
WEB_DIR = RESOURCE_DIR / "web"
DATA_DIR = Path(os.environ.get("RPCS_DATA_DIR", ROOT / "data"))
SONGS_DIR = DATA_DIR / "songs"
VERSION_FILE = RESOURCE_DIR / "VERSION"
CHANGELOG_FILE = RESOURCE_DIR / "CHANGELOG.md"
DANISH_CHANGELOG_FILE = RESOURCE_DIR / "CHANGELOG.da.md"
DEMO_SONG_FILE = RESOURCE_DIR / "examples" / "the-last-bus-home.pro"
STATE_FILE = DATA_DIR / "state.json"
MAX_SONG_BYTES = 256 * 1024
MAX_MIDI_BYTES = 16 * 1024 * 1024
MAX_UPDATE_BYTES = 100 * 1024 * 1024
WRITE_LOCK = threading.RLock()
UPDATE_LOCK = threading.Lock()
SCREEN_SESSIONS: dict[str, float] = {}
SCREEN_SESSIONS_LOCK = threading.Lock()
TRANSPORT_BOOT = secrets.token_hex(8)
TRANSPORT_EPOCH = time.monotonic()
TEMPO_PATTERN = re.compile(r"(?im)^[ \t]*\{\s*tempo\s*:\s*([^}\r\n]*)\}[ \t]*$")
ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")
METADATA_PATTERN = re.compile(
    r"^\s*\{\s*(title|t|artist|key)\s*:\s*([^}]*)\}\s*$", re.IGNORECASE
)
STATIC_FILES = {
    "/static/beatbuddy.js": ("beatbuddy.js", "text/javascript; charset=utf-8"),
    "/static/stage.js": ("stage.js", "text/javascript; charset=utf-8"),
    "/static/autoscroll.js": ("autoscroll.js", "text/javascript; charset=utf-8"),
    "/static/stage.css": ("stage.css", "text/css; charset=utf-8"),
    "/static/chart-display.js": ("chart-display.js", "text/javascript; charset=utf-8"),
    "/static/chart-cache.js": ("chart-cache.js", "text/javascript; charset=utf-8"),
    "/static/presence.js": ("presence.js", "text/javascript; charset=utf-8"),
    "/static/app.css": ("app.css", "text/css; charset=utf-8"),
    "/static/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/static/screen.css": ("screen.css", "text/css; charset=utf-8"),
    "/static/screen.js": ("screen.js", "text/javascript; charset=utf-8"),
    "/static/rehearsal.js": ("rehearsal.js", "text/javascript; charset=utf-8"),
    "/static/rehearsal.css": ("rehearsal.css", "text/css; charset=utf-8"),
    "/static/i18n.js": ("i18n.js", "text/javascript; charset=utf-8"),
    "/static/rpcs.svg": ("rpcs.svg", "image/svg+xml; charset=utf-8"),
}


class SongError(ValueError):
    pass


NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def midi_text(data: bytes) -> str:
    return data.decode("utf-8", errors="replace").replace("\x00", "").strip()


def midi_vlq(data: bytes, offset: int) -> tuple[int, int]:
    value = 0
    for _ in range(4):
        if offset >= len(data):
            raise SongError("The MIDI file ends inside a variable-length value.")
        byte = data[offset]
        offset += 1
        value = (value << 7) | (byte & 0x7F)
        if not byte & 0x80:
            return value, offset
    raise SongError("The MIDI file contains an invalid variable-length value.")


def midi_pitch_name(pitch: int) -> str:
    return f"{NOTE_NAMES[pitch % 12]}{pitch // 12 - 1}"


def midi_to_chordpro(data: bytes, filename: str) -> tuple[str, dict[str, object]]:
    if len(data) < 14 or len(data) > MAX_MIDI_BYTES:
        raise SongError("MIDI file is empty, incomplete, or larger than 16 MB.")
    if data[:4] != b"MThd":
        raise SongError("This is not a Standard MIDI File (missing MThd header).")
    header_len = int.from_bytes(data[4:8], "big")
    if header_len < 6 or 8 + header_len > len(data):
        raise SongError("The MIDI header is incomplete or invalid.")
    midi_format = int.from_bytes(data[8:10], "big")
    track_count = int.from_bytes(data[10:12], "big")
    division = int.from_bytes(data[12:14], "big")
    if midi_format not in (0, 1) or not track_count:
        raise SongError("Only Standard MIDI format 0 and 1 files are supported.")
    if track_count > 256:
        raise SongError("MIDI files with more than 256 tracks are not supported.")
    if division & 0x8000 or division == 0:
        raise SongError("SMPTE-timed MIDI files are not supported; use PPQ timing.")

    offset = 8 + header_len
    tracks: list[dict[str, object]] = []
    tempos: list[tuple[int, int]] = []
    lyrics: list[tuple[int, str]] = []
    embedded_chords: list[tuple[int, str]] = []
    time_signatures: list[tuple[int, int, int]] = []
    total_events = 0
    for track_number in range(track_count):
        if offset + 8 > len(data) or data[offset:offset + 4] != b"MTrk":
            raise SongError(f"MIDI track {track_number + 1} is missing or invalid.")
        chunk_length = int.from_bytes(data[offset + 4:offset + 8], "big")
        offset += 8
        track_data = data[offset:offset + chunk_length]
        if len(track_data) != chunk_length:
            raise SongError(f"MIDI track {track_number + 1} is truncated.")
        offset += chunk_length
        cursor = tick = 0
        running_status = None
        track: dict[str, object] = {"name": f"Track {track_number + 1}", "notes": [], "count": 0}
        while cursor < len(track_data):
            delta, cursor = midi_vlq(track_data, cursor)
            tick += delta
            if cursor >= len(track_data):
                raise SongError("A MIDI event is incomplete.")
            first = track_data[cursor]
            if first & 0x80:
                status = first
                cursor += 1
            elif running_status is not None:
                status = running_status
            else:
                raise SongError("The MIDI file uses an invalid running status.")
            if status == 0xFF:
                if cursor >= len(track_data):
                    raise SongError("A MIDI meta event is incomplete.")
                meta_type = track_data[cursor]
                cursor += 1
                size, cursor = midi_vlq(track_data, cursor)
                value = track_data[cursor:cursor + size]
                if len(value) != size:
                    raise SongError("A MIDI meta event is truncated.")
                cursor += size
                if meta_type == 0x03 and value:
                    track["name"] = midi_text(value)[:100]
                elif meta_type == 0x51 and len(value) == 3:
                    micros = int.from_bytes(value, "big")
                    if micros:
                        tempos.append((tick, micros))
                elif meta_type == 0x58 and len(value) >= 2 and value[1] <= 5:
                    time_signatures.append((tick, value[0], 2 ** value[1]))
                elif meta_type == 0x05 and value:
                    lyric = midi_text(value)
                    if lyric and lyric != "_" and len(lyrics) < 5000:
                        lyrics.append((tick, lyric[:200]))
                elif meta_type == 0x01 and value:
                    text_event = midi_text(value)
                    if re.fullmatch(r"[A-Ga-g][#b]?(?:m|min|maj|dim|aug|sus\d?|add\d?)?(?:/[A-Ga-g][#b]?)?", text_event):
                        embedded_chords.append((tick, text_event))
                if meta_type == 0x2F:
                    break
                continue
            if status in (0xF0, 0xF7):
                size, cursor = midi_vlq(track_data, cursor)
                cursor += size
                if cursor > len(track_data):
                    raise SongError("A MIDI system-exclusive event is truncated.")
                continue
            if status >= 0xF0:
                raise SongError("This MIDI file contains an unsupported system event.")
            running_status = status
            event_type = status & 0xF0
            channel = status & 0x0F
            byte_count = 1 if event_type in (0xC0, 0xD0) else 2
            if cursor + byte_count > len(track_data):
                raise SongError("A MIDI channel event is truncated.")
            first_value = track_data[cursor]
            second_value = track_data[cursor + 1] if byte_count == 2 else 0
            cursor += byte_count
            if event_type == 0x90 and second_value > 0:
                notes = track["notes"]
                assert isinstance(notes, list)
                if total_events < 50000:
                    notes.append((tick, channel, first_value, second_value))
                track["count"] = int(track["count"]) + 1
                total_events += 1
        tracks.append(track)

    title = Path(filename).stem.strip() or "Imported MIDI song"
    title = title.replace("{", "(").replace("}", ")")
    tempo_map = sorted(tempos)
    tempo = tempo_map[0][1] if tempo_map else 500000
    bpm = round(60_000_000 / tempo)
    _signature_tick, numerator, denominator = sorted(time_signatures)[0] if time_signatures else (0, 4, 4)
    bar_ticks = max(1, round(division * 4 * numerator / denominator))
    bar_pitch_counts: dict[int, dict[int, int]] = {}
    note_preview: list[dict[str, object]] = []
    track_summaries = []
    for track in tracks:
        notes = track["notes"]
        count = int(track["count"])
        name = str(track["name"]).replace("{", "(").replace("}", ")")
        track_summaries.append({"name": name, "note_events": count})
        for tick, channel, pitch, _velocity in notes:
            if channel != 9:
                bar = tick // bar_ticks
                pitch_classes = bar_pitch_counts.setdefault(bar, {})
                pitch_classes[pitch % 12] = pitch_classes.get(pitch % 12, 0) + 1
            if len(note_preview) < 64:
                note_preview.append({"track": name, "beat": round(tick / division, 2), "pitch": midi_pitch_name(pitch)})

    chord_templates = (("", (0, 4, 7)), ("m", (0, 3, 7)), ("dim", (0, 3, 6)))
    estimated_chords: list[str] = []
    if bar_pitch_counts:
        for bar in range(max(bar_pitch_counts) + 1):
            counts = bar_pitch_counts.get(bar, {})
            candidates = []
            for root in range(12):
                for suffix, intervals in chord_templates:
                    chord_tones = [(root + interval) % 12 for interval in intervals]
                    if all(counts.get(pitch_class, 0) for pitch_class in chord_tones):
                        score = sum(counts[pitch_class] * weight for pitch_class, weight in zip(chord_tones, (1.4, 1.2, 1.0)))
                        candidates.append((score, NOTE_NAMES[root] + suffix))
            estimated_chords.append(max(candidates)[1] if candidates else "")

    lines = [f"{{title: {title}}}", f"{{tempo: {bpm}}}", "", f"{{comment: MIDI draft — {bpm} BPM, {numerator}/{denominator} time. Review all chord suggestions.}}"]
    if tempos and len({value for _, value in tempos}) > 1:
        lines.append("{comment: This song changes tempo; see MIDI source details.}")
    if embedded_chords:
        lines.extend(["", "{comment: Chord symbols from MIDI — verify before use.}"])
        lines.append(" ".join(f"[{chord}]" for _, chord in embedded_chords[:128]))
    elif estimated_chords and any(estimated_chords):
        lines.extend(["", "{comment: Estimated chords, one per measure — verify before use.}"])
        for start in range(0, len(estimated_chords), 4):
            measures = estimated_chords[start:start + 4]
            lines.append(" | ".join(f"[{chord}]" if chord else "—" for chord in measures))
    if lyrics:
        lyric_words = [word for _, word in sorted(lyrics, key=lambda item: item[0])]
        lines.extend(["", "{start_of_verse}"])
        for start in range(0, len(lyric_words), 8):
            lines.append(" ".join(lyric_words[start:start + 8]))
        lines.append("{end_of_verse}")
        lyric_status = f"Found {len(lyrics)} embedded lyric events."
    else:
        lines.extend(["", "{comment: No embedded lyrics found. Add lyrics in the editor before performance.}"])
        lyric_status = "No embedded lyrics found; add lyrics in the editor."
        if not embedded_chords and not any(estimated_chords):
            lines.append("{comment: No clear chord progression was detected. Add chords in the editor.}")
    chart = "\n".join(lines) + "\n"
    if len(chart.encode("utf-8")) > MAX_SONG_BYTES:
        raise SongError("This MIDI creates a draft larger than 256 KB. Try a smaller or simpler MIDI file.")
    info = {
        "format": midi_format,
        "tracks": track_summaries,
        "tempo_bpm": bpm,
        "tempo_changes": [{"beat": tick / division, "bpm": round(60_000_000 / value)} for tick, value in sorted(tempos)],
        "ticks_per_beat": division,
        "note_events": total_events,
        "note_events_in_draft": 0,
        "lyrics": lyric_status,
        "embedded_chords": len(embedded_chords),
        "estimated_chords": sum(bool(chord) for chord in estimated_chords),
        "time_signature": f"{numerator}/{denominator}",
        "note_preview": note_preview,
    }
    return chart, info


def normalize_song_text(value: object) -> str:
    if not isinstance(value, str):
        raise SongError("Song text must be a string.")
    text = value.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    if not text.strip():
        raise SongError("Song text is empty.")
    if len(text.encode("utf-8")) > MAX_SONG_BYTES:
        raise SongError("Song text is too large (maximum 256 KB).")
    if "\x00" in text:
        raise SongError("Song text contains an invalid character.")
    return text.rstrip() + "\n"


def song_metadata(text: str) -> dict[str, str]:
    result = {"title": "", "artist": "", "key": ""}
    for line in text.splitlines():
        match = METADATA_PATTERN.match(line)
        if not match:
            continue
        name, value = match.group(1).lower(), match.group(2).strip()
        field = "title" if name in ("title", "t") else name
        if field in result and value and not result[field]:
            result[field] = value
    return result


CHORD_TOKEN_PATTERN = re.compile(r"^([A-G])([#b♯♭]?)([^/]*(?:/\d+[^/]*)*)(?:/([A-G])([#b♯♭]?))?$", re.IGNORECASE)
PITCH_VALUES = {"C": 0, "B#": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "Fb": 4, "E#": 5, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11, "Cb": 11}
SHARP_PITCHES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
FLAT_PITCHES = ("C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B")


def key_prefers_flats(key: str, text: str) -> bool:
    normalized = key.strip().replace(" major", "").replace(" minor", "m")
    flat_keys = {"F", "Bb", "Eb", "Ab", "Db", "Gb", "Cb", "Dm", "Gm", "Cm", "Fm", "Bbm", "Ebm", "Abm"}
    if normalized in flat_keys or "b" in normalized:
        return True
    return bool(re.search(r"\[[A-G]b(?:[^\]]*)\]", text))


def transpose_pitch(note: str, semitones: int, prefer_flats: bool) -> str:
    value = PITCH_VALUES.get(note.replace("♯", "#").replace("♭", "b"))
    if value is None:
        return note
    pitches = FLAT_PITCHES if prefer_flats else SHARP_PITCHES
    return pitches[(value + semitones) % 12]


def transpose_chord_token(token: str, semitones: int, prefer_flats: bool) -> str:
    match = CHORD_TOKEN_PATTERN.fullmatch(token.strip())
    if match is None:
        return token
    root = f"{match.group(1).upper()}{match.group(2)}"
    suffix = match.group(3)
    if suffix not in (" major", " minor") and not re.fullmatch(r"(?:maj|min|dim|aug|sus|add|omit|no|alt|dom|m|M|Δ|ø|°|[0-9+#b()\-]|/\d+)*", suffix):
        return token
    bass = f"{match.group(4).upper()}{match.group(5)}" if match.group(4) else ""
    result = f"{transpose_pitch(root, semitones, prefer_flats)}{suffix}"
    if bass:
        result += f"/{transpose_pitch(bass, semitones, prefer_flats)}"
    return result


def transpose_chordpro_text(text: str, semitones: int) -> tuple[str, str]:
    metadata = song_metadata(text)
    original_key = metadata["key"]
    if semitones == 0:
        return text, original_key
    prefer_flats = key_prefers_flats(original_key, text)
    key_pattern = re.compile(r"^(\s*\{\s*key\s*:\s*)([^}]*)(\}\s*)$", re.IGNORECASE)
    output = []
    transposed_key = transpose_chord_token(original_key, semitones, prefer_flats) if original_key else ""
    for line in text.splitlines():
        key_match = key_pattern.match(line)
        if key_match:
            changed_key = transpose_chord_token(key_match.group(2).strip(), semitones, prefer_flats)
            line = f"{key_match.group(1)}{changed_key}{key_match.group(3)}"
        line = re.sub(r"\[([^\]]+)\]", lambda match: f"[{transpose_chord_token(match.group(1), semitones, prefer_flats)}]", line)
        output.append(line)
    return "\n".join(output), transposed_key


def transpose_song(song: dict[str, object] | None, state: dict[str, object]) -> dict[str, object] | None:
    if song is None:
        return None
    result = dict(song)
    song_id = result.get("id")
    semitones = state["transpose_semitones"] if song_id == state.get("transpose_song_id") else 0
    try:
        semitones = int(semitones)
    except (TypeError, ValueError):
        semitones = 0
    original_key = str(result.get("key") or "")
    result["original_key"] = original_key
    result["transpose_semitones"] = semitones
    if semitones:
        result["text"], result["key"] = transpose_chordpro_text(str(result.get("text") or ""), semitones)
    return result


CHART_DISPLAYS = ("chords", "bass", "nashville", "chords-nashville", "bass-nashville")
DISPLAY_CHOICES = ("follow", *CHART_DISPLAYS)


def display_choice(value, default="chords"):
    return value if value in CHART_DISPLAYS else default


def nashville_text(text, mode="nashville"):
    letters = "CDEFGAB"
    degrees = (0, 2, 4, 5, 7, 9, 11)
    root_pattern = re.compile(r"([A-G][#b]?)(?:((?:maj|min|dim|aug|sus|add|omit|no|alt|dom|m|M|Δ|ø|°|[0-9+#b()\-]|/\d+)*))?(?:/([A-G][#b]?))?")
    key_pattern = re.compile(r"^\s*\{\s*key\s*:\s*([^}]*)\}\s*$", re.I)
    key = None
    in_tab = False
    output = []
    for line in text.splitlines():
        key_match = key_pattern.match(line)
        if key_match:
            value = key_match[1].strip().replace("♯", "#").replace("♭", "b")
            match = re.fullmatch(r"([A-G][#b]?)(m|min|minor|major|maj)?", value.replace(" ", ""))
            key = None
            if match:
                note, quality = match.groups()
                minor = quality in ("m", "min", "minor")
                key = ((letters.index(note[0]) + (2 if minor else 0)) % 7,
                       (PITCH_VALUES[note] + (3 if minor else 0)) % 12)
        elif re.match(r"^\s*\{\s*(?:start_of_tab|sot)\s*\}", line, re.I):
            in_tab = True
        elif re.match(r"^\s*\{\s*(?:end_of_tab|eot)\s*\}", line, re.I):
            in_tab = False
        elif key and not in_tab and not line.lstrip().startswith(("{", "#")):
            def number(note):
                pitch = PITCH_VALUES[note]
                degree = (letters.index(note[0]) - key[0]) % 7
                difference = (pitch - key[1] - degrees[degree] + 6) % 12 - 6
                return ("#" * difference if difference > 0 else "b" * -difference) + str(degree + 1)

            def convert(match):
                symbol = match[1].strip().replace("♯", "#").replace("♭", "b")
                chord = root_pattern.fullmatch(symbol)
                if not chord:
                    return match[0]
                root, quality, bass = chord.groups()
                numbers = number(root) + (quality or "") + ("/" + number(bass) if bass else "")
                if mode == "chords-nashville":
                    numbers = symbol + " · " + numbers
                elif mode == "bass-nashville":
                    root_label = bass or root + ("m" if (quality or "").startswith("m") and not (quality or "").startswith("maj") else "")
                    numbers = root_label + " · " + numbers
                return "[" + numbers + "]"

            line = re.sub(r"\[([^\]\n]+)\]", convert, line)
        output.append(line)
    return "\n".join(output)


def member_chart(state, member_id, song):
    if not song:
        return song
    band = state["band"]
    member = next((m for m in band["members"] if m["id"] == member_id), {})
    return role_chart(state, member.get("instrument"), song, member.get("display"))


def role_chart(state, instrument, song, override=None):
    if not song:
        return song
    band = state["band"]
    role = next((r for r in band["roles"] if r["name"] == instrument), {})
    default = display_choice(band.get("musician_display"))
    display = display_choice(override, display_choice(role.get("display"), default))
    result = dict(song)
    if role.get("offset"):
        result["text"], result["key"] = transpose_chordpro_text(song["text"], role["offset"])
    result["display_source"] = result["text"]
    result["display_format"] = display
    if display == "bass":
        def bass(match):
            chord = match[1].strip()
            root = re.fullmatch(r"([A-G][#b♯♭]?)(?:(?:maj|min|dim|aug|sus|add|omit|no|alt|m|M|dom|Δ|ø|°|[0-9+#b()/-]))*(?:/([A-G][#b♯♭]?))?", chord)
            if not root:
                return match[0]
            if root[2]:
                return f"[{root[2]}]"
            quality = chord[len(root[1]):]
            minor = quality.startswith("m") and not quality.startswith("maj")
            return f"[{root[1]}{'m' if minor else ''}]"
        result["text"] = re.sub(r"\[([^\]\n]+)\]", bass, result["text"])
    elif display in ("nashville", "chords-nashville", "bass-nashville"):
        result["text"] = nashville_text(result["text"], display)
    return result


def reset_transposition_for_song(state: dict[str, object], song_id: object) -> None:
    if state.get("transpose_song_id") != song_id:
        state["transpose_semitones"] = 0
    state["transpose_song_id"] = song_id if isinstance(song_id, str) else None


def display_chart_cache(state, member_id, current):
    """Cache the active list without copying anyone's private notes."""
    if state["view"]["mode"] == "rehearsal":
        ids = state["rehearsal"]["song_ids"]
    else:
        active = next((item for item in state["setlists"] if item.get("id") == state["active_setlist_id"]), {})
        ids = active.get("song_ids", [])
    charts = {}
    if current:
        charts[current["id"]] = current
    for song_id in ids:
        if song_id in charts:
            continue
        record = read_song(song_id)
        if record:
            text, metadata = record
            charts[song_id] = member_chart(state, member_id, {"id": song_id, "text": text, **metadata})
    return list(charts.values())


def active_song_id(state: dict[str, object]) -> object:
    return state["rehearsal"].get("current_song_id") if state["view"]["mode"] == "rehearsal" else state.get("current_song_id")


def scroll_speed(value, default=0.2):
    if type(value) in (int, float) and 0.01 <= value <= 5:
        return value
    return default


def song_tempo(text):
    matches = TEMPO_PATTERN.findall(text)
    try:
        value = float(matches[-1])
        if 1 <= value <= 999:
            return value
    except (IndexError, ValueError):
        pass
    return 120


def song_count_in(text):
    matches = re.findall(r"(?im)^[ \t]*\{\s*meta\s*:\s*rpcs_count_in\s+([^}\r\n]*)\}[ \t]*$", text)
    if not matches:
        return 0
    value = matches[-1].strip().lower()
    match = re.match(r"^(\d{1,2})(?:\s|$)", value)
    if match:
        count = int(match[1])
        return count if 1 <= count <= 32 else 0
    return {"one": 1, "two": 2, "three": 3, "four": 4, "eight": 8,
            "en": 1, "et": 1, "to": 2, "tre": 3, "fire": 4, "otte": 8}.get(value.split()[0], 0) if value else 0


def remaining_count_in(transport, now):
    if transport["status"] == "counting":
        return max(0, transport["count_until"] - now)
    if transport["status"] == "count_paused":
        return transport["count_remaining"]
    return 0


def remaining_preparation(transport, now):
    if transport["status"] == "counting":
        return max(0, transport.get("prepare_until", now) - now)
    if transport["status"] == "count_paused":
        return transport.get("prepare_remaining", 0)
    return 0


def set_transport_tempo(transport, bpm, now):
    prepare = remaining_preparation(transport, now)
    remaining = prepare + max(0, remaining_count_in(transport, now) - prepare) * transport["bpm"] / bpm
    if transport["status"] == "counting":
        transport["count_until"] = now + remaining
    elif transport["status"] == "count_paused":
        transport["count_remaining"] = remaining
    phase = (-(remaining - prepare) * bpm / 60) % 1
    transport.update(bpm=bpm, beat_started=now + prepare - phase * 60 / bpm)


def sync_transport(state, now=None, *, reading=False):
    """Keep the host's clock scoped to the current performance chart."""
    now = time.monotonic() if now is None else now
    mode = state["view"]["mode"]
    song_id = active_song_id(state) if mode in ("live", "rehearsal") else None
    song = read_song(song_id) if isinstance(song_id, str) else None
    if not song:
        state["transport"] = None
        return None
    bpm = song_tempo(song[0])
    count = song_count_in(song[0])
    transport = state.get("transport")
    if not transport or (transport.get("boot"), transport.get("mode"), transport.get("song_id")) != (TRANSPORT_BOOT, mode, song_id):
        # Older state files have no clock; use a stable phase until the next write.
        epoch = TRANSPORT_EPOCH if reading else now
        transport = {"boot": TRANSPORT_BOOT, "mode": mode, "song_id": song_id,
                     "bpm": bpm, "status": "stopped", "elapsed": 0.0,
                     "started": epoch, "beat_started": epoch,
                     "reset_id": f"{TRANSPORT_BOOT}:{mode}:{song_id}:{epoch}"}
        state["transport"] = transport
    elif transport["status"] == "counting" and now >= transport["count_until"]:
        transport.update(status="running", started=transport["count_until"])
    if transport["bpm"] != bpm:
        set_transport_tempo(transport, bpm, now)
    transport["count_in"] = count
    return transport


def transport_payload(state, now=None):
    now = time.monotonic() if now is None else now
    transport = sync_transport(state, now, reading=True)
    if not transport:
        return None
    elapsed = transport["elapsed"]
    if transport["status"] == "running":
        elapsed += max(0, now - transport["started"])
    return {"mode": transport["mode"], "song_id": transport["song_id"],
            "bpm": transport["bpm"], "status": transport["status"],
            "elapsed": elapsed, "beat_phase": ((now - transport["beat_started"]) * transport["bpm"] / 60) % 1,
            "count_remaining": remaining_count_in(transport, now),
            "prepare_remaining": remaining_preparation(transport, now),
            "count_in": transport["count_in"],
            "count_direction": state["band"].get("count_direction", "ascending"),
            "reset_id": transport["reset_id"], "base_speed": scroll_speed(state["band"].get("scroll_speed")),
            "pulse": state["band"].get("bpm_pulse") is not False, "revision": state["revision"],
            "clock_id": TRANSPORT_BOOT, "sampled_at": now}


def transport_action(state, payload, now=None):
    now = time.monotonic() if now is None else now
    transport = sync_transport(state, now)
    if not transport or payload.get("mode") != transport["mode"] or payload.get("song_id") != transport["song_id"]:
        raise SongError("The current song changed. Try again.")
    command = payload.get("command")
    status = transport["status"]
    if command == "tempo":
        bpm = payload.get("bpm")
        if type(bpm) not in (int, float) or not 1 <= bpm <= 999:
            raise SongError("Enter a tempo between 1 and 999 BPM.")
        text, _ = read_song(transport["song_id"])
        directive = f"{{tempo: {bpm:g}}}"
        if TEMPO_PATTERN.search(text):
            text = TEMPO_PATTERN.sub(directive, text)
        else:
            lines = text.splitlines(keepends=True)
            index = 0
            while index < len(lines) and METADATA_PATTERN.match(lines[index]):
                index += 1
            lines.insert(index, directive + "\n")
            text = "".join(lines)
        write_song(transport["song_id"], validate_song(text)[0])
        set_transport_tempo(transport, bpm, now)
    elif command == "reset":
        transport.update(status="stopped", elapsed=0.0, started=now, reset_id=secrets.token_hex(8))
    elif command in ("start", "pause", "resume", "stop"):
        if status == "running" and command in ("pause", "stop"):
            transport["elapsed"] += max(0, now - transport["started"])
        if command == "start" and status == "stopped":
            if transport["elapsed"] == 0 and transport["count_in"]:
                delay = state["band"].get("count_delay", 0)
                transport.update(status="counting", prepare_until=now + delay, count_until=now + delay + transport["count_in"] * 60 / transport["bpm"], beat_started=now + delay)
            else:
                transport.update(status="running", started=now)
        elif command == "resume" and status == "count_paused":
            remaining = transport["count_remaining"]
            prepare = transport.get("prepare_remaining", 0)
            phase = (-(remaining - prepare) * transport["bpm"] / 60) % 1
            transport.update(status="counting", count_until=now + remaining, prepare_until=now + prepare, beat_started=now + prepare - phase * 60 / transport["bpm"])
        elif command == "resume" and status == "paused":
            transport.update(status="running", started=now)
        elif command == "pause":
            if status == "counting":
                transport.update(count_remaining=remaining_count_in(transport, now), prepare_remaining=remaining_preparation(transport, now), status="count_paused")
            elif status == "running":
                transport["status"] = "paused"
        elif command == "stop":
            transport["status"] = "stopped"
    else:
        raise SongError("Unknown transport command.")


def performance_action(state, payload):
    """Only accept commands for the chart the leader is looking at."""
    mode = state["view"]["mode"]
    song_id = active_song_id(state)
    if mode not in ("live", "rehearsal") or mode != payload.get("mode") or not song_id or song_id != payload.get("song_id"):
        raise SongError("The current song changed. Try again.")
    if payload["action"] == "jump":
        index = payload.get("index")
        song = read_song(song_id)
        if not song:
            raise SongError("Select a saved song first.")
        sections = re.findall(r"(?im)^[ \t]*\{[ \t]*(?:soc|start_of_[^}:\r\n]+?)[ \t]*(?::[^}\r\n]*)?\}[ \t]*$", song[0])
        if type(index) is not int or not 0 <= index <= len(sections):
            raise SongError("Unknown song section.")
        state["jump"] = {"mode": mode, "song_id": song_id, "index": index, "id": secrets.token_hex(8)}
        return
    step = payload.get("step")
    if type(step) is not int or step not in (-1, 1):
        raise SongError("Invalid pedal direction.")
    target = state if mode == "live" else state["rehearsal"]
    if mode == "live":
        playlist = next((s for s in state["setlists"] if s["id"] == state["active_setlist_id"]), {})
        if payload.get("setlist_id") != playlist.get("id"):
            raise SongError("The active set changed. Try again.")
    else:
        playlist = target
    ids = playlist.get("song_ids", [])
    if song_id not in ids:
        raise SongError("Select a song in the current list.")
    position = ids.index(song_id) + step
    if not 0 <= position < len(ids):
        raise SongError("First song" if step < 0 else "Last song")
    target["current_song_id"] = ids[position]
    reset_transposition_for_song(state, ids[position])


def validate_song(value: object) -> tuple[str, dict[str, str]]:
    text = normalize_song_text(value)
    metadata = song_metadata(text)
    if not metadata["title"]:
        raise SongError("Add a title directive, for example {title: Song name}.")
    return text, metadata


def song_id_for_title(title: str) -> str:
    normalized = unicodedata.normalize("NFKD", title)
    ascii_title = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_title).strip("-")
    return (slug or "song")[:80].strip("-") or "song"


def song_path(song_id: str) -> Path:
    if not ID_PATTERN.fullmatch(song_id):
        raise SongError("Invalid song ID.")
    return SONGS_DIR / f"{song_id}.pro"


def read_song(song_id: str) -> tuple[str, dict[str, str]] | None:
    path = song_path(song_id)
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    return text, song_metadata(text)


def write_song(song_id: str, text: str) -> None:
    SONGS_DIR.mkdir(parents=True, exist_ok=True)
    destination = song_path(song_id)
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=SONGS_DIR,
            prefix=f".{song_id}-", suffix=".tmp", delete=False
        ) as temp_file:
            temp_name = temp_file.name
            temp_file.write(text)
        os.replace(temp_name, destination)
    finally:
        if temp_name and os.path.exists(temp_name):
            os.unlink(temp_name)


def initialize_library() -> None:
    """Seed only a newly created library. An empty existing library stays empty."""
    try:
        SONGS_DIR.mkdir(parents=True)
    except FileExistsError:
        if not SONGS_DIR.is_dir():
            raise
        return
    if STATE_FILE.exists():
        return
    if DEMO_SONG_FILE.is_file():
        text, metadata = validate_song(DEMO_SONG_FILE.read_text(encoding="utf-8"))
        write_song(song_id_for_title(metadata["title"]), text)


def list_songs() -> list[dict[str, str]]:
    SONGS_DIR.mkdir(parents=True, exist_ok=True)
    songs = []
    for path in SONGS_DIR.glob("*.pro"):
        if not ID_PATTERN.fullmatch(path.stem):
            continue
        text = path.read_text(encoding="utf-8")
        metadata = song_metadata(text)
        if metadata["title"]:
            songs.append({"id": path.stem, **metadata})
    return sorted(songs, key=lambda song: (song["title"].casefold(), song["id"]))


def app_version() -> str:
    try:
        version = VERSION_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        version = "0.1.0-dev"
    return version or "0.1.0-dev"


RELEASES_URL = "https://github.com/rsduevang/RPCS/releases"
GITHUB_RELEASE_ACCESS_MESSAGE = "GitHub could not show the release. Open GitHub releases or use a read-only token if access is restricted."


def github_update_request(url, token=""):
    if not isinstance(token, str) or token and not re.fullmatch(r"[A-Za-z0-9_]{20,300}", token):
        raise SongError("Enter a valid GitHub access token.")
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "RPCS-local-updater"})
    if token:
        # Keep the token off redirected downloads.
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    return request


def installer_for_platform(release, tag):
    machine = platform.machine().lower()
    if sys.platform == "win32" and machine in ("amd64", "x86_64"):
        filename = "RPCS-Windows-x64-Setup.exe"
    elif sys.platform == "darwin" and machine in ("arm64", "aarch64"):
        filename = "RPCS-macOS-ARM64.dmg"
    elif sys.platform.startswith("linux") and machine in ("amd64", "x86_64"):
        filename = f"rpcs_{tag.removeprefix('v')}_amd64.deb"
    else:
        return ""
    expected = f"{RELEASES_URL}/download/{tag}/{filename}"
    assets = release.get("assets", [])
    if isinstance(assets, list) and any(isinstance(asset, dict) and asset.get("name") == filename and
                                        asset.get("browser_download_url") == expected for asset in assets):
        return expected
    return ""


def latest_github_release(token="") -> dict[str, object]:
    request = github_update_request("https://api.github.com/repos/rsduevang/RPCS/releases/latest", token)
    with urllib.request.urlopen(request, timeout=8, context=github_update_context()) as response:
        release = json.loads(response.read(2 * 1024 * 1024).decode("utf-8"))
    if not isinstance(release, dict):
        raise SongError("GitHub returned an invalid release.")
    tag = release.get("tag_name")
    archive = release.get("zipball_url")
    if not isinstance(tag, str) or not re.fullmatch(r"v?[A-Za-z0-9._-]{1,60}", tag):
        raise SongError("GitHub returned an invalid release version.")
    if not isinstance(archive, str) or not archive.startswith("https://api.github.com/repos/rsduevang/RPCS/zipball/"):
        raise SongError("GitHub did not provide a valid source archive.")
    current_parts = [int(value) for value in re.findall(r"\d+", app_version())[:3]]
    latest_parts = [int(value) for value in re.findall(r"\d+", tag)[:3]]
    current_parts += [0] * (3 - len(current_parts))
    latest_parts += [0] * (3 - len(latest_parts))
    current_is_dev = "dev" in app_version().lower()
    stable = bool(re.fullmatch(r"v?\d+(?:\.\d+){0,2}", tag)) and not release.get("draft") and not release.get("prerelease")
    available = stable and (latest_parts > current_parts or (latest_parts == current_parts and current_is_dev))
    installer_url = installer_for_platform(release, tag) if os.environ.get("RPCS_DESKTOP") == "1" or getattr(sys, "frozen", False) else ""
    assets = release.get("assets")
    asset = next((entry for entry in (assets if isinstance(assets, list) else []) if isinstance(entry, dict) and
                  installer_url and entry.get("browser_download_url") == installer_url), {})
    digest = asset.get("digest")
    size = asset.get("size")
    verified = isinstance(digest, str) and bool(re.fullmatch(r"sha256:[a-f0-9]{64}", digest)) and type(size) is int and 0 < size <= 1024**3
    notes, _, danish_notes = str(release.get("body") or "").partition("\n## Versionshistorik (Dansk)\n")
    return {
        "current_version": app_version(),
        "latest_version": tag,
        "update_available": available,
        "release_url": f"{RELEASES_URL}/tag/{tag}",
        "installer_url": installer_url,
        "installer_digest": digest if verified else "",
        "installer_size": size if verified else 0,
        "archive_url": archive,
        "release_name": str(release.get("name") or tag)[:160],
        "release_notes": notes[:16000],
        "release_notes_da": danish_notes[:16000],
    }


def update_preferences():
    try:
        value = json.loads((DATA_DIR / "update-preferences.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        value = {}
    return {"automatic": not isinstance(value, dict) or value.get("automatic") is not False}


def save_update_preferences(automatic):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=DATA_DIR, delete=False) as file:
            temp = file.name
            json.dump({"automatic": automatic}, file)
        os.replace(temp, DATA_DIR / "update-preferences.json")
    finally:
        if temp and os.path.exists(temp):
            os.unlink(temp)


def changelog(language="en") -> dict[str, object]:
    entries: list[dict[str, object]] = []
    current = None
    section = None
    try:
        path = DANISH_CHANGELOG_FILE if language == "da" else CHANGELOG_FILE
        text = path.read_text(encoding="utf-8")
    except OSError:
        text = ""
    for line in text.splitlines():
        heading = re.match(r"^##\s+(.+?)\s*$", line)
        if heading:
            current = {"heading": heading.group(1), "sections": []}
            entries.append(current)
            section = None
        elif current is not None and line.startswith("### "):
            section = {"heading": line[4:].strip(), "changes": []}
            sections = current["sections"]
            assert isinstance(sections, list)
            sections.append(section)
        elif current is not None and line.startswith("- "):
            if section is None:
                section = {"heading": "Ændringer" if language == "da" else "Changes", "changes": []}
                sections = current["sections"]
                assert isinstance(sections, list)
                sections.append(section)
            changes = section["changes"]
            assert isinstance(changes, list)
            changes.append(line[2:].strip())
    return {"version": app_version(), "entries": entries}


def load_state() -> dict[str, object]:
    try:
        with WRITE_LOCK:
            value = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        value = {}
    if not isinstance(value, dict):
        value = {}
    setlists = value.get("setlists", [])
    rehearsal = value.get("rehearsal", {})
    if not isinstance(rehearsal, dict):
        rehearsal = {}
    band = value.get("band", {})
    if not isinstance(band, dict):
        band = {}
    raw_kept = [item for item in rehearsal.get("kept", []) if isinstance(item, dict)] if isinstance(rehearsal.get("kept", []), list) else []
    raw_pending = [item for item in rehearsal.get("pending", []) if isinstance(item, dict)] if isinstance(rehearsal.get("pending", []), list) else []
    for note in raw_pending:
        note.setdefault("visibility", "private")
        note.setdefault("created_by", "member")
        note.setdefault("kept_at", note.get("created_at", int(time.time())))
    notes = raw_kept + raw_pending
    for note in notes:
        if note.get("visibility") not in ("private", "public"):
            note["visibility"] = "public" if note.get("participant_id") == "all" else "private"
        if note.get("visibility") == "public":
            note["participant_id"] = "all"
    members = []
    raw_members = band.get("members", [])
    if isinstance(raw_members, list):
        for member in raw_members[:40]:
            if not isinstance(member, dict):
                continue
            member_id = member.get("id")
            name = re.sub(r"[\x00-\x1f\x7f]", "", str(member.get("name", ""))).strip()[:60]
            instrument = re.sub(r"[\x00-\x1f\x7f]", "", str(member.get("instrument", ""))).strip()[:60]
            if isinstance(member_id, str) and re.fullmatch(r"[A-Za-z0-9_-]{8,40}", member_id) and name and instrument:
                members.append({"id": member_id, "name": name, "instrument": instrument, "sings": bool(member.get("sings", False)), "display": member.get("display") if member.get("display") in DISPLAY_CHOICES else "follow"})
    return {
        "view": value.get("view") or {"mode": "live", "selection": ""},
        "personal_profile_id": value.get("personal_profile_id") if any(m["id"] == value.get("personal_profile_id") for m in members) else None,
        "jump": value.get("jump") if isinstance(value.get("jump"), dict) else None,
        "transport": value.get("transport") if isinstance(value.get("transport"), dict) else None,
        "devices": value.get("devices") or {},
        "setlists": [item for item in setlists if isinstance(item, dict)] if isinstance(setlists, list) else [],
        "active_setlist_id": value.get("active_setlist_id"),
        "current_song_id": value.get("current_song_id"),
        "transpose_song_id": value.get("transpose_song_id") if isinstance(value.get("transpose_song_id"), str) else None,
        "transpose_semitones": max(-11, min(11, int(value.get("transpose_semitones", 0)))) if str(value.get("transpose_semitones", 0)).lstrip("-").isdigit() else 0,
        "lighting_mode": value.get("lighting_mode") if value.get("lighting_mode") in ("auto", "stage-dark", "bright-room") else "auto",
        "revision": int(value.get("revision", 0)) if str(value.get("revision", 0)).isdigit() else 0,
        "rehearsal": {
            "active": bool(rehearsal.get("active", False)),
            "pin": rehearsal.get("pin") if isinstance(rehearsal.get("pin"), str) and re.fullmatch(r"\d{6}", rehearsal["pin"]) else None,
            "participants": [item for item in rehearsal.get("participants", []) if isinstance(item, dict)] if isinstance(rehearsal.get("participants", []), list) else [],
            "pending": [],
            "kept": notes,
            "song_ids": [item for item in rehearsal.get("song_ids", []) if isinstance(item, str)] if isinstance(rehearsal.get("song_ids", []), list) else [],
            "current_song_id": rehearsal.get("current_song_id") if isinstance(rehearsal.get("current_song_id"), str) else None,
        },
        "band": {
            "name": re.sub(r"[\x00-\x1f\x7f]", "", str(band.get("name", ""))).strip()[:100],
            "language": band.get("language") if band.get("language") in ("en", "da") else "en",
            "members": members,
            "roles": band.get("roles", []),
            "master_display": display_choice(band.get("master_display")),
            "musician_display": display_choice(band.get("musician_display")),
            "scroll_speed": scroll_speed(band.get("scroll_speed")),
            "bpm_pulse": band.get("bpm_pulse") is not False,
            "count_direction": band.get("count_direction") if band.get("count_direction") in ("ascending", "descending") else "ascending",
            "count_delay": band.get("count_delay") if type(band.get("count_delay")) is int and 0 <= band["count_delay"] <= 60 else 0,
        },
    }


def save_state(state: dict[str, object]) -> None:
    jump = state.get("jump")
    if jump and (jump.get("mode") != state["view"]["mode"] or jump.get("song_id") != active_song_id(state)):
        state["jump"] = None
    sync_transport(state)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=DATA_DIR, prefix=".state-", suffix=".tmp", delete=False) as temp_file:
            temp_name = temp_file.name
            json.dump(state, temp_file, ensure_ascii=False, indent=2)
            temp_file.write("\n")
        with WRITE_LOCK:
            os.replace(temp_name, STATE_FILE)
    finally:
        if temp_name and os.path.exists(temp_name):
            os.unlink(temp_name)


def band_snapshot(state):
    songs = {entry["id"]: read_song(entry["id"])[0] for entry in list_songs()}
    note_fields = ("id", "participant_id", "visibility", "created_by", "name", "instrument",
                   "song_id", "song_title", "location", "note", "created_at", "updated_at", "kept_at")
    notes = {
        note["id"]: {field: note[field] for field in note_fields if field in note}
        for note in state["rehearsal"]["kept"] if note.get("id")
    }
    return {
        "songs": songs,
        "setlists": {item["id"]: item for item in state["setlists"]},
        "notes": notes,
        "settings": {key: value for key, value in {
            "band": state["band"], "lighting": state["lighting_mode"], "rehearsal": state["rehearsal"]["song_ids"],
            "active_setlist": state["active_setlist_id"], "current_song": state["current_song_id"],
            "rehearsal_song": state["rehearsal"]["current_song_id"],
        }.items() if value is not None},
    }


def scoped_snapshot(snapshot, member_id, include_private, *, delta=False):
    result = {key: dict(items) for key, items in snapshot.items()}
    result["notes"] = {
        key: note for key, note in snapshot["notes"].items()
        if (note["visibility"] == "public" and not (member_id and delta)) or (
            include_private and note["visibility"] == "private" and
            (not member_id or note["participant_id"] == member_id))
    }
    if member_id:
        band = snapshot["settings"]["band"]
        member = next((person for person in band["members"] if person["id"] == member_id), None)
        if member is None:
            raise SongError("Choose a musician configured in Settings.")
        if delta:
            result["settings"] = {}
            result["setlists"] = {}
        else:
            result["settings"]["band"] = {
                **band, "members": [member],
                "roles": [role for role in band["roles"] if role["name"] == member["instrument"]],
            }
    return result


def transfer_archive(payload, snapshot):
    kind = payload.get("kind")
    band_transfer.require(kind in ("backup", "changes", "home"), "Choose a transfer type.")
    base_file = payload.get("baseline")
    base = band_transfer.open_archive(base_file, validate_song) if base_file is not None else None
    member = base["member_id"] if base else payload.get("member_id", "")
    band_transfer.require(isinstance(member, str) and (not member or band_transfer.valid_key(member)))
    band_transfer.require(kind != "home" or bool(member), "Choose a musician for the home copy.")
    band_transfer.require(kind != "backup" or not member)
    if base:
        band_transfer.require(kind == "changes" and base["kind"] in ("backup", "home"),
                              "Use a backup or home copy as the changes baseline.")
    private = payload.get("include_private") is True
    current = scoped_snapshot(snapshot, member, private, delta=kind == "changes")
    if kind == "changes":
        previous = scoped_snapshot(base["content"], member, private, delta=True) if base else None
        current = band_transfer.changes_between(current, previous)
    archive = band_transfer.make_archive(kind, current, member)
    band_transfer.open_archive(archive, validate_song)
    return archive


def apply_band_snapshot(snapshot, state, *, restore=False):
    songs, settings = snapshot["songs"], snapshot["settings"]
    lists = list(snapshot["setlists"].values())
    band = settings.get("band", {"name": "", "language": "en", "members": [], "roles": []})
    for chart_list in [*(item["song_ids"] for item in lists), settings.get("rehearsal", [])]:
        band_transfer.require(all(song in songs for song in chart_list), "A set list refers to a missing song. Apply that song too.")
    notes = list(snapshot["notes"].values())
    band_transfer.require(all(note["song_id"] in songs for note in notes), "A note refers to a missing song. Apply that song too.")
    rehearsal = state["rehearsal"]
    if restore:
        state["devices"] = {}
        rehearsal.update(active=False, pin=None, participants=[], pending=[])
    else:
        members = {member["id"]: member for member in band["members"]}
        rehearsal["participants"] = [
            {**person, **members[person["id"]]} for person in rehearsal["participants"] if person.get("id") in members
        ]
    rehearsal["song_ids"] = settings.get("rehearsal", [])
    rehearsal["current_song_id"] = settings.get("rehearsal_song") if settings.get("rehearsal_song") in songs else None
    rehearsal["kept"] = notes
    active = next((item for item in lists if item["id"] == settings.get("active_setlist")), lists[0] if lists else None)
    ids = active["song_ids"] if active else []
    current = settings.get("current_song")
    state.update(band=band, setlists=lists, active_setlist_id=active["id"] if active else None,
                 current_song_id=current if current in ids else ids[0] if ids else None,
                 lighting_mode=settings.get("lighting", "auto"), jump=None, transport=None,
                 transpose_song_id=None, transpose_semitones=0, revision=state["revision"] + 1)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix=".rpcs-import-", dir=DATA_DIR))
    staged = temp / "new-songs"
    original = temp / "previous-songs"
    keep_original = False
    try:
        if SONGS_DIR.is_dir():
            shutil.copytree(SONGS_DIR, staged)
        else:
            staged.mkdir()
        for path in staged.glob("*.pro"):
            if ID_PATTERN.fullmatch(path.stem) and path.stem not in songs:
                path.unlink()
        for song_id, text in songs.items():
            (staged / song_path(song_id).name).write_text(text, encoding="utf-8", newline="\n")
        if SONGS_DIR.exists():
            os.replace(SONGS_DIR, original)
            keep_original = True
        try:
            os.replace(staged, SONGS_DIR)
            save_state(state)
        except OSError:
            if SONGS_DIR.exists():
                os.replace(SONGS_DIR, staged)
            if original.exists():
                os.replace(original, SONGS_DIR)
            keep_original = False
            raise
        keep_original = False
    finally:
        # If both the write and rollback fail, leave the original files available.
        if not keep_original:
            shutil.rmtree(temp, ignore_errors=True)


def ambient_light_lux() -> float | None:
    configured = os.environ.get("RPCS_LIGHT_SENSOR_PATH")
    candidates = [Path(configured)] if configured else list(Path("/sys/bus/iio/devices").glob("iio:device*/in_illuminance_input"))
    for path in candidates:
        try:
            value = float(path.read_text(encoding="utf-8").strip())
            if path.name.endswith("_raw"):
                scale = path.with_name("in_illuminance_scale")
                if scale.exists():
                    value *= float(scale.read_text(encoding="utf-8").strip())
            if value >= 0:
                return value
        except (OSError, ValueError):
            continue
    return None


def lighting_palette(mode, lux):
    if mode != "auto":
        return mode
    try:
        threshold = float(os.environ.get("RPCS_BRIGHT_LUX_THRESHOLD", "100"))
    except ValueError:
        threshold = 100.0
    return "bright-room" if lux is not None and lux >= threshold else "stage-dark"


def live_state() -> dict[str, object]:
    state = load_state()
    song = None
    song_id = state.get("current_song_id")
    if isinstance(song_id, str):
        result = read_song(song_id)
        if result is not None:
            text, metadata = result
            song = {"id": song_id, "text": text, **metadata}
    lux = ambient_light_lux()
    palette = lighting_palette(state["lighting_mode"], lux)
    active_set = next((item for item in state["setlists"] if item.get("id") == state.get("active_setlist_id")), None)
    set_song_ids = active_set.get("song_ids", []) if active_set else []
    try:
        set_index = set_song_ids.index(state.get("current_song_id"))
    except ValueError:
        set_index = -1
    next_song = None
    if 0 <= set_index < len(set_song_ids) - 1:
        next_result = read_song(set_song_ids[set_index + 1])
        if next_result is not None:
            next_text, next_metadata = next_result
            next_song = {"id": set_song_ids[set_index + 1], "text": next_text, **next_metadata}
    gig_song = transpose_song(song, state)
    transpose_semitones = state["transpose_semitones"] if active_song_id(state) == state.get("transpose_song_id") else 0
    return {
        "setlists": state["setlists"],
        "active_setlist_id": state["active_setlist_id"],
        "current_song_id": state["current_song_id"],
        "transpose_song_id": state.get("transpose_song_id"),
        "transpose_semitones": transpose_semitones,
        "lighting_mode": state["lighting_mode"],
        "revision": state["revision"],
        "rehearsal_active": state["rehearsal"]["active"],
        "band_name": state["band"]["name"],
        "language": state["band"]["language"],
        "gig_song": gig_song,
        "next_song": next_song,
        "set_position": {"current": set_index + 1 if set_index >= 0 else 0, "total": len(set_song_ids)},
        "song": followed_song(state),
        "jump": state.get("jump"),
        "transport": transport_payload(state),
        "mode": state["view"]["mode"],
        "version": app_version(),
        "ambient_lux": lux,
        "lighting_palette": palette,
    }


def participant_for_token(state: dict[str, object], token: object) -> dict[str, object] | None:
    if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{32,64}", token):
        return None
    rehearsal = state["rehearsal"]
    return next((person for person in rehearsal["participants"] if secrets.compare_digest(str(person.get("token", "")), token)), None)


def notes_for_member(state: dict[str, object], member_id: str, song_id: object) -> list[dict[str, object]]:
    if not song_id:
        return []
    return [
        note for note in state["rehearsal"]["kept"]
        if note.get("song_id") == song_id
        and (note.get("participant_id") == member_id or note.get("visibility") == "public" or note.get("participant_id") == "all")
    ]


def rehearsal_song(state: dict[str, object]) -> dict[str, object] | None:
    rehearsal = state["rehearsal"]
    song_id = rehearsal["current_song_id"]
    if not isinstance(song_id, str):
        return None
    result = read_song(song_id)
    if result is None:
        return None
    text, metadata = result
    return transpose_song({"id": song_id, "text": text, **metadata}, state)


def followed_song(state):
    view = state["view"]
    mode = view["mode"]
    if mode == "rehearsal":
        return rehearsal_song(state)
    if mode == "live":
        song_id = state["current_song_id"]
    elif mode == "songs":
        song_id = view["selection"]
    else:
        selected = next((s for s in state["setlists"] if s["id"] == view["selection"]), None)
        if not selected:
            return None
        titles = []
        for index, key in enumerate(selected["song_ids"], 1):
            item = read_song(key)
            if item:
                titles.append(f"{index}. {item[1]['title']}")
        return {"id": None, "title": selected["name"], "key": "",
                "text": "{title: " + selected["name"] + "}\n" + "\n".join(titles)}
    if not isinstance(song_id, str) or not ID_PATTERN.fullmatch(song_id):
        return None
    item = read_song(song_id)
    if item is None:
        return None
    song = {"id": song_id, "text": item[0], **item[1]}
    return transpose_song(song, state) if mode == "live" else song


def local_join_url(host_header: str, join_path: str = "/rehearsal") -> str:
    port = int(os.environ.get("RPCS_PORT", "8000"))
    host = host_header.strip()
    valid_host = bool(host and re.fullmatch(r"[A-Za-z0-9.\-\[\]:]+", host))
    hostname = host.rsplit(":", 1)[0].strip("[]") if valid_host and ":" in host else host
    if valid_host and hostname.lower() not in ("localhost", "127.0.0.1", "::1"):
        return f"http://{host}{join_path}"
    addresses = set()
    try:
        for result in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            address = result[4][0]
            if ipaddress.ip_address(address).is_private and not address.startswith("127."):
                addresses.add(address)
    except OSError:
        pass
    address = sorted(addresses)[0] if addresses else "<master-ip>"
    return f"http://{address}:{port}{join_path}"


class RPCSHandler(BaseHTTPRequestHandler):
    server_version = f"RPCS/{app_version()}"

    def send_bytes(self, status: int, content_type: str, data: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, status: int, payload: object) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_bytes(status, "application/json; charset=utf-8", data)

    def read_json(self, max_bytes=MAX_SONG_BYTES + 1024) -> dict[str, object]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise SongError("Invalid request length.") from exc
        if length < 1 or length > max_bytes:
            raise SongError("Request body is empty or too large.")
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SongError("Request must contain valid JSON.") from exc
        if not isinstance(payload, dict):
            raise SongError("Request body must be an object.")
        return payload

    def local_master(self):
        if ipaddress.ip_address(self.client_address[0]).is_loopback:
            return True
        password = os.environ.get("RPCS_ADMIN_PASSWORD", "")
        expected = "Basic " + base64.b64encode(f"admin:{password}".encode()).decode()
        if password and secrets.compare_digest(self.headers.get("Authorization", ""), expected):
            return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="RPCS master"')
        self.end_headers()
        return False

    def do_GET(self):
        request = urlsplit(self.path)
        path = request.path
        if path in ("/", "/index.html", "/personal-session", "/api/personal/profile", "/api/rehearsal/master", "/api/rehearsal/qr.svg",
                    "/api/update/check", "/api/demo-song") and not self.local_master():
            return
        if path == "/api/personal/profile":
            self.send_json(200, personal.profile(load_state()))
            return
        if path.startswith("/api/personal/share/"):
            archive = personal.read_share(path.rsplit("/", 1)[-1])
            if archive is None:
                self.send_json(404, {"error": "This sharing link has expired or was cancelled."})
            else:
                self.send_json(200, {"archive": archive})
            return
        if path == "/api/demo-song":
            try:
                text, metadata = validate_song(DEMO_SONG_FILE.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self.send_json(404, {"error": "The demo song is unavailable."})
                return
            self.send_json(200, {"text": text, **metadata})
            return
        if path == "/api/presence":
            self.send_json(200, {"roster": connections.touch("", None)})
            return
        if path == "/api/changelog":
            self.send_json(200, changelog(load_state()["band"]["language"]))
            return
        if path == "/api/update/check":
            self.check_for_updates()
            return
        if path == "/api/update/preferences":
            if self.local_update_request():
                self.send_json(200, update_preferences())
            return
        if path in ("/api/live", "/api/setlists"):
            query = parse_qs(request.query)
            screen_id = query.get("screen_id", [""])[0]
            member_id = query.get("member_id", [""])[0]
            note_token = self.headers.get("X-RPCS-Session", "")
            if re.fullmatch(r"[A-Za-z0-9._-]{1,48}", screen_id):
                with SCREEN_SESSIONS_LOCK:
                    SCREEN_SESSIONS[screen_id] = time.time()
            now = time.time()
            with SCREEN_SESSIONS_LOCK:
                for client_id, last_seen in list(SCREEN_SESSIONS.items()):
                    if now - last_seen > 15:
                        del SCREEN_SESSIONS[client_id]
                connected_screens = sorted(SCREEN_SESSIONS)
            state = live_state()
            state["connected_screens"] = connected_screens
            if path == "/api/live":
                note_state = load_state()
                authorized_participant = participant_for_token(note_state, note_token) if note_state["rehearsal"]["active"] else None
                authorized_member_id = authorized_participant.get("id") if authorized_participant else ""
                assigned_member_id = member_id if authorized_member_id == member_id and any(member.get("id") == member_id for member in note_state["band"]["members"]) else ""
                device = self.headers.get("X-RPCS-Device", "")
                if screen_id and re.fullmatch(r"[a-f0-9]{64}", device):
                    paired, code = connections.announce(note_state, device, screen_id[:48])
                    state["pairing"] = {"member": paired, "code": code}
                    if paired:
                        assigned_member_id = member_id = paired["id"]
                state["connected_screens"] = connections.touch("", None)
                # Public leader notes reach every screen; private notes need a member session token.
                state["notes"] = notes_for_member(note_state, assigned_member_id, (state.get("song") or {}).get("id"))
                if screen_id or member_id:
                    state["song"] = member_chart(note_state, member_id, state["song"])
                if screen_id and (query.get("cache") == ["1"] or query.get("cache_revision", [None])[0] != str(state["revision"])):
                    state["cached_charts"] = display_chart_cache(note_state, member_id, state["song"])
            self.send_json(200, state)
            return
        if path == "/api/settings":
            self.send_json(200, load_state()["band"])
            return
        if path == "/api/transport":
            self.send_json(200, {"transport": transport_payload(load_state())})
            return
        if path == "/api/rehearsal/master":
            state = load_state()
            rehearsal = state["rehearsal"]
            self.send_json(200, {
                "devices": connections.devices(state),
                "active": rehearsal["active"],
                "pin": rehearsal["pin"],
                "join_url": local_join_url(self.headers.get("Host", "")),
                "pending": rehearsal["pending"],
                "kept": rehearsal["kept"],
                "participants": [{"id": person.get("id"), "name": person.get("name"), "instrument": person.get("instrument")} for person in rehearsal["participants"]],
                "song_ids": rehearsal["song_ids"],
                "current_song_id": rehearsal["current_song_id"],
                "song": rehearsal_song(state),
                "mode": state["view"]["mode"],
                "revision": state["revision"],
                "transport": transport_payload(state),
            })
            return
        if path == "/api/rehearsal/qr.svg":
            try:
                import segno
                pin = load_state()["rehearsal"]["pin"]
                url = local_join_url(self.headers.get("Host", ""))
                if isinstance(pin, str) and re.fullmatch(r"\d{6}", pin):
                    url = f"{url}&pin={pin}" if "?" in url else f"{url}?pin={pin}"
                qr = segno.make(url, error="m")
                buffer = io.BytesIO()
                qr.save(buffer, kind="svg", scale=6, border=4, dark="#172435", light="#ffffff")
            except ImportError:
                message = "QR needs the Segno package. Install it with: py -3 -m pip install -r requirements.txt"
                svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="360" height="180" viewBox="0 0 360 180"><rect width="100%" height="100%" rx="12" fill="#20252c"/><text x="180" y="72" text-anchor="middle" fill="#ffffff" font-family="sans-serif" font-size="18">QR code unavailable</text><text x="180" y="108" text-anchor="middle" fill="#c7d2df" font-family="sans-serif" font-size="12">{message}</text></svg>'''.encode("utf-8")
                self.send_bytes(200, "image/svg+xml; charset=utf-8", svg)
                return
            except Exception as exc:
                message = f"QR generation failed: {exc}"
                svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="320" height="120" viewBox="0 0 320 120"><rect width="100%" height="100%" rx="12" fill="#20252c"/><text x="160" y="58" text-anchor="middle" fill="#ffffff" font-family="sans-serif" font-size="16">QR generation failed</text><text x="160" y="84" text-anchor="middle" fill="#c7d2df" font-family="sans-serif" font-size="11">Check the join link or restart RPCS.</text></svg>'''.encode("utf-8")
                self.send_bytes(200, "image/svg+xml; charset=utf-8", svg)
                return
            self.send_bytes(200, "image/svg+xml; charset=utf-8", buffer.getvalue())
            return
        if path == "/api/songs":
            self.send_json(200, {"songs": list_songs()})
            return
        if path.startswith("/api/songs/"):
            song_id = unquote(path.removeprefix("/api/songs/"))
            try:
                result = read_song(song_id)
            except SongError:
                result = None
            if result is None:
                self.send_json(404, {"error": "Song not found."})
                return
            text, metadata = result
            self.send_json(200, {"id": song_id, "text": text, **metadata})
            return
        if path in ("/", "/index.html"):
            self.serve_static(WEB_DIR / "index.html", "text/html; charset=utf-8")
            return
        if path == "/screen" or path.startswith("/screen/"):
            self.serve_static(WEB_DIR / "screen.html", "text/html; charset=utf-8")
            return
        if path in ("/rehearsal", "/rehearsal/", "/personal-session"):
            self.serve_static(WEB_DIR / "rehearsal.html", "text/html; charset=utf-8")
            return
        if path in STATIC_FILES:
            filename, content_type = STATIC_FILES[path]
            self.serve_static(WEB_DIR / filename, content_type)
            return
        self.send_json(404, {"error": "Not found."})

    def serve_static(self, path: Path, content_type: str) -> None:
        try:
            data = path.read_bytes()
        except FileNotFoundError:
            self.send_json(500, {"error": "The web app files are missing."})
            return
        self.send_bytes(200, content_type, data)

    def do_POST(self):
        request = urlsplit(self.path)
        if request.path == "/api/beatbuddy":
            if not self.local_master():
                return
            if self.headers.get("X-RPCS-MIDI") != "1":
                self.send_json(403, {"error": "Open BeatBuddy controls from RPCS."})
                return
            self.beatbuddy_action()
            return
        if request.path.startswith("/api/personal/"):
            if not self.local_master():
                return
            if self.headers.get("X-RPCS-Personal") != "1":
                self.send_json(403, {"error": "Open the personal workspace tools in RPCS."})
                return
            self.personal_action(request.path)
            return
        if request.path == "/api/update/preferences":
            if not self.local_update_request():
                return
            try:
                automatic = self.read_json().get("automatic")
                if type(automatic) is not bool:
                    raise SongError("Invalid update preference.")
                with UPDATE_LOCK:
                    save_update_preferences(automatic)
                self.send_json(200, update_preferences())
            except SongError as exc:
                self.send_json(400, {"error": str(exc)})
            except OSError:
                self.send_json(500, {"error": "Could not save update preference."})
            return
        if request.path == "/api/update/check":
            if not self.local_update_request():
                return
            try:
                token = self.read_json().get("token", "")
            except SongError as exc:
                self.send_json(400, {"error": str(exc)})
                return
            self.check_for_updates(token)
            return
        if request.path == "/api/transfer/private":
            # Private remote access is requested interactively on the home computer only.
            if not ipaddress.ip_address(self.client_address[0]).is_loopback or self.headers.get("X-RPCS-Transfer") != "1":
                self.send_json(403, {"error": "Use private transfer on the home computer."})
                return
            try:
                result = private_remote.remote_action(self.read_json(band_transfer.MAX_BYTES), validate_song)
                self.send_json(200, result)
            except urllib.error.HTTPError as exc:
                self.send_json(502, {"error": f"GitHub could not complete the transfer (HTTP {exc.code})."})
            except OSError:
                self.send_json(502, {"error": "Could not reach GitHub."})
            except (ValueError, RecursionError) as exc:
                self.send_json(400, {"error": str(exc)})
            return
        if request.path == "/api/paste-chart":
            if not self.local_master():
                return
            from chart_sources import paste_chart
            try:
                result = paste_chart(self.read_json())
                result["text"], _ = validate_song(result["text"])
                self.send_json(200, result)
            except ValueError as exc:
                self.send_json(400, {"error": str(exc)})
            return
        if request.path in ("/api/import-lyrics", "/api/web-chart", "/api/chordie-search"):
            # Never hold the performance state lock during an online search.
            if not ipaddress.ip_address(self.client_address[0]).is_loopback or self.headers.get("X-RPCS-Home") != "search":
                self.send_json(403, {"error": "Search on the master computer using localhost."})
                return
            if request.path == "/api/chordie-search":
                from chart_sources import chordie_search, chordie_versions
                try:
                    data = self.read_json()
                    if data.get("versions"):
                        matches = chordie_versions(str(data["versions"]))
                    else:
                        matches = chordie_search(str(data.get("title", "")), str(data.get("artist", "")))
                    self.send_json(200, {"matches": matches})
                except (OSError, UnicodeError):
                    self.send_json(502, {"error": "Chordie is unavailable. Try again or paste the chart."})
                except ValueError as exc:
                    self.send_json(400, {"error": str(exc)})
                return
            if request.path == "/api/web-chart":
                from chart_sources import web_chart
                try:
                    draft, _ = validate_song(web_chart(self.read_json()))
                    self.send_json(200, {"text": draft})
                except (OSError, UnicodeError):
                    self.send_json(502, {"error": "Chart unavailable. Check the link or paste the chart."})
                except ValueError as exc:
                    self.send_json(400, {"error": str(exc)})
                return
            from chart_sources import make_draft, search
            try:
                data = self.read_json()
                title = str(data.get("title", "")).strip()
                artist = str(data.get("artist", "")).strip()
                midi = data.get("midi", "")
                if not isinstance(midi, str) or max(len(title), len(artist)) > 160:
                    raise SongError("Check the search fields.")
                rows = search(title, artist)
                results = []
                for entry in rows[:20]:
                    draft = make_draft(entry, midi)
                    if len(draft.encode("utf-8")) <= MAX_SONG_BYTES:
                        results.append({"title": entry[0], "artist": entry[1], "credit": entry[2], "text": draft})
                self.send_json(200, {"results": results})
            except (OSError, json.JSONDecodeError, UnicodeError):
                self.send_json(502, {"error": "LRCLIB is unavailable. Check your internet connection and try again."})
            except ValueError as exc:
                self.send_json(400, {"error": str(exc)})
            return
        if request.path in ("/api/import-moises-pdf", "/api/import-musicxml"):
            if not self.local_master():
                return
            from moises_import import MAX_IMPORT_BYTES, import_moises_pdf, import_musicxml
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= MAX_IMPORT_BYTES:
                    raise SongError("Choose a chord chart file up to 16 MB.")
                raw = self.rfile.read(length)
                if len(raw) != length:
                    raise SongError("Chart upload was incomplete.")
                from urllib.parse import parse_qs
                filename = parse_qs(request.query).get("filename", ["Imported song"])[0]
                importer = import_moises_pdf if request.path.endswith("pdf") else import_musicxml
                result = importer(raw, Path(filename).name)
                result["text"], _ = validate_song(result["text"])
                self.send_json(200, result)
            except ImportError:
                self.send_json(503, {"error": "PDF import requires the pdfminer.six package. Install RPCS dependencies."})
            except ValueError as exc:
                self.send_json(400, {"error": str(exc)})
            return
        if request.path != "/api/rehearsal" and not self.local_master():
            return
        if request.path == "/api/update/download":
            with UPDATE_LOCK:
                self.post_action(request)
            return
        with WRITE_LOCK:
            self.post_action(request)

    def local_update_request(self):
        try:
            host = urlsplit("//" + self.headers.get("Host", "")).hostname
        except ValueError:
            host = None
        if (ipaddress.ip_address(self.client_address[0]).is_loopback and host in ("127.0.0.1", "localhost", "::1")
                and self.headers.get("X-RPCS-Update") == "1"):
            return True
        self.send_json(403, {"error": "Use a GitHub access token on the master computer."})
        return False

    def check_for_updates(self, token=""):
        try:
            self.send_json(200, latest_github_release(token))
        except urllib.error.HTTPError as exc:
            message = GITHUB_RELEASE_ACCESS_MESSAGE if exc.code in (401, 403, 404) else f"GitHub update check failed (HTTP {exc.code})."
            self.send_json(502, {"error": message})
        except SongError as exc:
            self.send_json(400, {"error": str(exc)})
        except urllib.error.URLError as exc:
            message = ("The GitHub HTTPS certificate could not be verified. Open GitHub releases to download manually."
                       if isinstance(exc.reason, ssl.SSLCertVerificationError) else "Could not check GitHub for updates.")
            self.send_json(502, {"error": message})
        except (OSError, ValueError):
            self.send_json(502, {"error": "Could not check GitHub for updates."})

    def post_action(self, request):
        if request.path in ("/api/transfer/export", "/api/transfer/preview", "/api/transfer/apply"):
            self.transfer_action(request.path)
            return
        if request.path == "/api/control":
            try:
                payload = self.read_json()
                state = load_state()
                action = payload.get("action")
                if action == "follow":
                    mode = payload.get("mode")
                    if mode not in ("live", "rehearsal", "songs", "setlists"):
                        raise SongError("Unknown mode.")
                    selected = payload.get("selection")
                    view = {"mode": mode, "selection": selected if isinstance(selected, str) else ""}
                    previous_song = state.get("current_song_id")
                    if mode == "live" and not previous_song:
                        active = next((s for s in state["setlists"] if s["id"] == state["active_setlist_id"]), None)
                        if active and active.get("song_ids"):
                            state["current_song_id"] = active["song_ids"][0]
                    if state["view"] == view and previous_song == state.get("current_song_id"):
                        self.send_json(200, view)
                        return
                    state["view"] = view
                    reset_transposition_for_song(state, active_song_id(state))
                elif action in ("jump", "pedal"):
                    performance_action(state, payload)
                elif action == "transport":
                    transport_action(state, payload)
                elif action in ("assign", "revoke"):
                    connections.assign(state, payload)
                elif action == "preview":
                    role = payload.get("role")
                    text = normalize_song_text(payload.get("text"))
                    song = role_chart(state, role, {"text": text, **song_metadata(text)})
                    self.send_json(200, song)
                    return
                else:
                    raise SongError("Unknown action.")
                state["revision"] += 1
                save_state(state)
                self.send_json(200, {"ok": True, "jump": state.get("jump"), "transport": transport_payload(state)})
            except ValueError as exc:
                self.send_json(400, {"error": str(exc)})
            return
        if request.path == "/api/update/download":
            temp_name = None
            try:
                payload = self.read_json()
                token = payload.get("token", "")
                if token and not self.local_update_request():
                    return
                release = latest_github_release(token)
                tag = release["latest_version"]
                if payload.get("tag") != tag or not release["update_available"]:
                    raise SongError("The latest release changed or this app is already up to date. Check for updates again.")
                updates_dir = DATA_DIR / "updates"
                updates_dir.mkdir(parents=True, exist_ok=True)
                destination = updates_dir / f"RPCS-{tag}.zip"
                if destination.exists():
                    self.send_json(200, {"latest_version": tag, "file": str(destination.resolve()), "already_downloaded": True})
                    return
                archive_request = github_update_request(str(release["archive_url"]), token)
                total = 0
                with urllib.request.urlopen(archive_request, timeout=30, context=github_update_context()) as response:
                    with tempfile.NamedTemporaryFile(mode="wb", dir=updates_dir, prefix=".download-", suffix=".tmp", delete=False) as archive:
                        temp_name = archive.name
                        while True:
                            chunk = response.read(1024 * 1024)
                            if not chunk:
                                break
                            total += len(chunk)
                            if total > MAX_UPDATE_BYTES:
                                raise SongError("The GitHub release archive is larger than 100 MB.")
                            archive.write(chunk)
                os.replace(temp_name, destination)
            except urllib.error.HTTPError as exc:
                if temp_name and os.path.exists(temp_name):
                    os.unlink(temp_name)
                self.send_json(502, {"error": f"GitHub download failed (HTTP {exc.code})."})
                return
            except SongError as exc:
                if temp_name and os.path.exists(temp_name):
                    os.unlink(temp_name)
                self.send_json(400, {"error": str(exc)})
                return
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                if temp_name and os.path.exists(temp_name):
                    os.unlink(temp_name)
                self.log_error("Could not download the GitHub release: %s", exc)
                self.send_json(502, {"error": "Could not download the GitHub release."})
                return
            self.send_json(200, {"latest_version": tag, "file": str(destination.resolve()), "already_downloaded": False})
            return
        if request.path == "/api/settings":
            try:
                payload = self.read_json()
                name = re.sub(r"[\x00-\x1f\x7f]", "", str(payload.get("name", ""))).strip()[:100]
                language = payload.get("language", "en")
                if language not in ("en", "da"):
                    raise SongError("Choose English or Danish.")
                raw_members = payload.get("members", [])
                if not isinstance(raw_members, list) or len(raw_members) > 40:
                    raise SongError("Add up to 40 band members.")
                members = []
                used_ids = set()
                for entry in raw_members:
                    if not isinstance(entry, dict):
                        continue
                    member_name = re.sub(r"[\x00-\x1f\x7f]", "", str(entry.get("name", ""))).strip()[:60]
                    instrument = re.sub(r"[\x00-\x1f\x7f]", "", str(entry.get("instrument", ""))).strip()[:60]
                    member_id = entry.get("id")
                    if not member_name or not instrument:
                        continue
                    if not isinstance(member_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{8,40}", member_id) or member_id in used_ids:
                        member_id = secrets.token_hex(8)
                    used_ids.add(member_id)
                    profile_display = entry.get("display", "follow")
                    if profile_display not in DISPLAY_CHOICES:
                        raise SongError("Invalid chart display.")
                    members.append({"id": member_id, "name": member_name, "instrument": instrument, "sings": bool(entry.get("sings", False)), "display": profile_display})
                state = load_state()
                raw_roles = payload.get("roles", state["band"]["roles"])
                if "lighting" in payload:
                    if payload["lighting"] not in ("auto", "stage-dark", "bright-room"):
                        raise SongError("Invalid lighting mode.")
                    state["lighting_mode"] = payload["lighting"]
                if not isinstance(raw_roles, list) or len(raw_roles) > 100:
                    raise SongError("Use up to 100 roles.")
                roles = {}
                for role in raw_roles:
                    if not isinstance(role, dict):
                        raise SongError("Invalid role.")
                    title = str(role.get("name", "")).strip()
                    display = role.get("display", "chords")
                    offset = role.get("offset", 0)
                    if not title or len(title) > 60 or title.casefold() in roles:
                        raise SongError("Give each role a unique name.")
                    if display not in DISPLAY_CHOICES or type(offset) is not int or abs(offset) > 12:
                        raise SongError("Invalid role display or transposition.")
                    roles[title.casefold()] = {"name": title, "display": display, "offset": offset}
                if "roles" in payload and any(m["instrument"] not in [r["name"] for r in roles.values()] for m in members):
                    raise SongError("Assign each member to an existing role.")
                master_display = payload.get("master_display", state["band"]["master_display"])
                musician_display = payload.get("musician_display", state["band"]["musician_display"])
                if master_display not in CHART_DISPLAYS or musician_display not in CHART_DISPLAYS:
                    raise SongError("Invalid chart display.")
                speed = scroll_speed(payload.get("scroll_speed", state["band"]["scroll_speed"]), None)
                if speed is None:
                    raise SongError("Scroll speed must be between 0.01 and 5.")
                pulse = payload.get("bpm_pulse", state["band"]["bpm_pulse"])
                if type(pulse) is not bool:
                    raise SongError("Invalid BPM indicator setting.")
                count_direction = payload.get("count_direction", state["band"]["count_direction"])
                if count_direction not in ("ascending", "descending"):
                    raise SongError("Choose a count-in direction.")
                count_delay = payload.get("count_delay", state["band"]["count_delay"])
                if type(count_delay) is not int or not 0 <= count_delay <= 60:
                    raise SongError("Enter a preparation delay from 0 to 60 seconds.")
                state["band"] = {"name": name, "language": language, "members": members, "roles": list(roles.values()),
                                 "master_display": master_display, "musician_display": musician_display,
                                 "scroll_speed": speed, "bpm_pulse": pulse, "count_direction": count_direction, "count_delay": count_delay}
                ids = {m["id"] for m in members}
                state["devices"] = {key: device for key, device in state["devices"].items() if device.get("member") in ids}
                session = state["rehearsal"]
                session["participants"] = [p for p in session["participants"] if p["id"] in ids]
                for person in session["participants"]:
                    person.update(next(m for m in members if m["id"] == person["id"]))
                state["revision"] = int(state["revision"]) + 1
                save_state(state)
            except SongError as exc:
                self.send_json(400, {"error": str(exc)})
                return
            self.send_json(200, state["band"])
            return
        if request.path == "/api/rehearsal":
            try:
                payload = self.read_json()
                state = load_state()
                rehearsal = state["rehearsal"]
                action = payload.get("action")
                remote = action in ("join", "state", "submit", "edit", "delete", "leave")
                if not remote and not self.local_master():
                    return
                if action == "leave":
                    person = participant_for_token(state, payload.get("token"))
                    if person:
                        connections.touch(person["token"], None)
                        rehearsal["participants"].remove(person)
                elif action == "start":
                    rehearsal["active"] = True
                    rehearsal["pin"] = f"{secrets.randbelow(900000) + 100000:06d}"
                    rehearsal["participants"] = []
                elif action == "stop":
                    for person in rehearsal["participants"]:
                        connections.touch(person["token"], None)
                    rehearsal["active"] = False
                    rehearsal["pin"] = None
                    rehearsal["participants"] = []
                elif action == "add-song":
                    song_id = payload.get("song_id")
                    if not isinstance(song_id, str) or read_song(song_id) is None:
                        raise SongError("Choose a saved song first.")
                    if song_id not in rehearsal["song_ids"]:
                        rehearsal["song_ids"].append(song_id)
                    rehearsal["current_song_id"] = song_id
                    reset_transposition_for_song(state, song_id)
                elif action == "select-song":
                    song_id = payload.get("song_id")
                    if not isinstance(song_id, str) or song_id not in rehearsal["song_ids"]:
                        raise SongError("Choose a song in the rehearsal list.")
                    if read_song(song_id) is None:
                        raise SongError("Song not found.")
                    rehearsal["current_song_id"] = song_id
                    reset_transposition_for_song(state, song_id)
                elif action in ("move-up", "move-down", "remove-song"):
                    song_id = payload.get("song_id")
                    if not isinstance(song_id, str) or song_id not in rehearsal["song_ids"]:
                        raise SongError("Choose a song from the rehearsal list.")
                    song_ids = rehearsal["song_ids"]
                    index = song_ids.index(song_id)
                    if action == "remove-song":
                        song_ids.pop(index)
                        if rehearsal["current_song_id"] == song_id:
                            rehearsal["current_song_id"] = song_ids[min(index, len(song_ids) - 1)] if song_ids else None
                            reset_transposition_for_song(state, rehearsal["current_song_id"])
                    else:
                        other = index + (-1 if action == "move-up" else 1)
                        if 0 <= other < len(song_ids):
                            song_ids[index], song_ids[other] = song_ids[other], song_ids[index]
                elif action == "join":
                    pin = payload.get("pin")
                    if not rehearsal["active"] or not rehearsal["pin"] or not isinstance(pin, str) or not secrets.compare_digest(pin, rehearsal["pin"]):
                        self.send_json(403, {"error": "That rehearsal PIN is incorrect or the session has ended."})
                        return
                    member = next((entry for entry in state["band"]["members"] if entry["id"] == payload.get("member_id")), None)
                    if member is None:
                        raise SongError("Choose a musician profile configured by the master.")
                    if len(rehearsal["participants"]) >= 40:
                        raise SongError("This rehearsal already has 40 connected musicians. Ask the master to restart the session.")
                    participant = {"id": member["id"], "token": secrets.token_urlsafe(32), "name": member["name"], "instrument": member["instrument"], "sings": member["sings"]}
                    rehearsal["participants"].append(participant)
                    save_state(state)
                elif action == "state":
                    participant = participant_for_token(state, payload.get("token"))
                    if not rehearsal["active"] or participant is None:
                        self.send_json(401, {"error": "Your rehearsal session ended. Join again with the current PIN."})
                        return
                if action in ("join", "state"):
                    connections.touch(participant["token"], f"{participant['name']} · {participant['instrument']}")
                    current_song = member_chart(state, participant["id"], followed_song(state))
                    original = read_song(current_song["id"]) if current_song and state["view"]["mode"] in ("live", "rehearsal", "songs") else None
                    self.send_json(200, {
                        "token": participant["token"], "mode": state["view"]["mode"],
                        "participant": {k: participant.get(k) for k in ("id", "name", "instrument", "sings")},
                        "song": current_song, "language": state["band"]["language"], "revision": state["revision"],
                        "lighting_palette": lighting_palette(state["lighting_mode"], ambient_light_lux()),
                        "jump": state.get("jump"),
                        "transport": transport_payload(state),
                        "notes": notes_for_member(state, participant["id"], (current_song or {}).get("id")),
                        **({"library_song": {"id": current_song["id"], "text": original[0], **original[1]}} if original and payload.get("personal") is True else {}),
                        **({"cached_charts": display_chart_cache(state, participant["id"], current_song)}
                           if payload.get("cache") is True or payload.get("cache_revision") != state["revision"] else {}),
                    })
                    return
                if action in ("start", "stop", "leave", "add-song", "select-song", "move-up", "move-down", "remove-song"):
                    pass
                elif action == "submit":
                    participant = participant_for_token(state, payload.get("token"))
                    if not rehearsal["active"] or participant is None:
                        self.send_json(401, {"error": "Your rehearsal session ended. Join again with the current PIN."})
                        return
                    song = followed_song(state)
                    if state["view"]["mode"] != "rehearsal" or not song or payload.get("song_id", song["id"]) != song["id"]:
                        raise SongError("The master has not selected a current song yet.")
                    note = str(payload.get("note", "")).strip()
                    if not note or len(note) > 2000:
                        raise SongError("Enter a note (up to 2,000 characters).")
                    location = re.sub(r"[\x00-\x1f\x7f]", "", str(payload.get("location", "Whole song"))).strip()[:120] or "Whole song"
                    created_at = int(time.time())
                    submission = {"id": secrets.token_hex(8), "participant_id": participant["id"], "visibility": "private", "created_by": "member", "name": participant["name"], "instrument": participant["instrument"], "song_id": song["id"], "song_title": song["title"], "location": location, "note": note, "created_at": created_at, "kept_at": created_at}
                    rehearsal["kept"].append(submission)
                elif action == "edit":
                    participant = participant_for_token(state, payload.get("token"))
                    if not rehearsal["active"] or participant is None:
                        self.send_json(401, {"error": "Your rehearsal session ended. Join again with the current PIN."})
                        return
                    note_id = payload.get("note_id")
                    submission = next((item for item in rehearsal["kept"] if item.get("id") == note_id and item.get("participant_id") == participant["id"] and item.get("created_by") != "band-leader"), None)
                    if submission is None:
                        raise SongError("That note is no longer available to edit.")
                    note = str(payload.get("note", "")).strip()
                    if not note or len(note) > 2000:
                        raise SongError("Enter a note (up to 2,000 characters).")
                    location = re.sub(r"[\x00-\x1f\x7f]", "", str(payload.get("location", submission.get("location", "Whole song")))).strip()[:120] or "Whole song"
                    submission["note"] = note
                    submission["location"] = location
                    submission["updated_at"] = int(time.time())
                    submission["kept_at"] = submission["updated_at"]
                elif action == "leader-add":
                    member_id = payload.get("member_id")
                    members = state["band"]["members"] if member_id == "all" else [entry for entry in state["band"]["members"] if entry["id"] == member_id]
                    if member_id != "all" and not members:
                        raise SongError("Choose a member configured in Band settings.")
                    song_id = payload.get("song_id") or rehearsal.get("current_song_id")
                    result = read_song(song_id) if isinstance(song_id, str) else None
                    if result is None:
                        raise SongError("Choose a current rehearsal song first.")
                    _, song_metadata = result
                    note = str(payload.get("note", "")).strip()
                    if not note or len(note) > 2000:
                        raise SongError("Enter a note (up to 2,000 characters).")
                    location = re.sub(r"[\x00-\x1f\x7f]", "", str(payload.get("location", "Whole song"))).strip()[:120] or "Whole song"
                    created_at = int(time.time())
                    if member_id == "all":
                        rehearsal["kept"].append({"id": secrets.token_hex(8), "participant_id": "all", "visibility": "public", "name": "All members", "instrument": "All parts", "song_id": song_id, "song_title": song_metadata["title"], "location": location, "note": note, "created_at": created_at, "kept_at": created_at, "created_by": "band-leader"})
                    else:
                        member = members[0]
                        rehearsal["kept"].append({"id": secrets.token_hex(8), "participant_id": member["id"], "visibility": "private", "name": member["name"], "instrument": member["instrument"], "song_id": song_id, "song_title": song_metadata["title"], "location": location, "note": note, "created_at": created_at, "kept_at": created_at, "created_by": "band-leader"})
                elif action == "delete":
                    participant = participant_for_token(state, payload.get("token"))
                    if not rehearsal["active"] or participant is None:
                        self.send_json(401, {"error": "Your rehearsal session ended. Join again with the current PIN."})
                        return
                    note_id = payload.get("note_id")
                    removed = False
                    collection = rehearsal["kept"]
                    match = next((item for item in collection if item.get("id") == note_id and item.get("participant_id") == participant["id"] and item.get("created_by") != "band-leader"), None)
                    if match is not None:
                        collection.remove(match)
                        removed = True
                    if not removed:
                        raise SongError("That note is no longer available to delete.")
                elif action == "leader-delete":
                    note_id = payload.get("note_id")
                    removed = False
                    collection = rehearsal["kept"]
                    match = next((item for item in collection if item.get("id") == note_id), None)
                    if match is not None:
                        collection.remove(match)
                        removed = True
                    if not removed:
                        raise SongError("That note no longer exists.")
                else:
                    raise SongError("Unknown rehearsal action.")
                state["revision"] = int(state["revision"]) + 1
                save_state(state)
            except SongError as exc:
                self.send_json(400, {"error": str(exc)})
                return
            if remote:
                self.send_json(200, {"ok": True})
                return
            self.send_json(200, {"active": rehearsal["active"], "pin": rehearsal["pin"], "pending": rehearsal["pending"], "kept": rehearsal["kept"], "participants": [{"id": person.get("id"), "name": person.get("name"), "instrument": person.get("instrument")} for person in rehearsal["participants"]]})
            return
        if request.path == "/api/import-opensong":
            from chart_sources import opensong_chart
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= MAX_SONG_BYTES:
                    raise SongError("Choose an OpenSong file up to 256 KB.")
                content = self.rfile.read(length)
                if len(content) != length:
                    raise SongError("OpenSong upload was incomplete.")
                from urllib.parse import parse_qs
                filename = parse_qs(request.query).get("filename", ["Imported song"])[0]
                text, metadata = validate_song(opensong_chart(content, filename))
                self.send_json(200, {"text": text, **metadata})
            except ValueError as exc:
                self.send_json(400, {"error": str(exc)})
            return
        if request.path == "/api/import-midi":
            try:
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError as exc:
                    raise SongError("Invalid MIDI upload length.") from exc
                if length < 14 or length > MAX_MIDI_BYTES:
                    raise SongError("Choose a MIDI file between 14 bytes and 16 MB.")
                data = self.rfile.read(length)
                if len(data) != length:
                    raise SongError("MIDI upload was incomplete.")
                from urllib.parse import parse_qs
                filename = parse_qs(request.query).get("filename", ["Imported MIDI song.mid"])[0]
                chart, info = midi_to_chordpro(data, Path(filename).name)
            except SongError as exc:
                self.send_json(400, {"error": str(exc)})
                return
            self.send_json(200, {"text": chart, "info": info})
            return
        if request.path == "/api/setlists":
            try:
                payload = self.read_json()
                state = load_state()
                setlists = state["setlists"]
                action = payload.get("action", "create")
                previous_song_id = state.get("current_song_id")
                setlist_id = payload.get("setlist_id")
                setlist = next((item for item in setlists if item.get("id") == setlist_id), None)
                if action == "create":
                    name = str(payload.get("name", "")).strip()
                    if not name or len(name) > 80:
                        raise SongError("Enter a set-list name (up to 80 characters).")
                    slug = song_id_for_title(name)
                    used = {item.get("id") for item in setlists}
                    new_id = slug
                    suffix = 2
                    while new_id in used:
                        new_id = f"{slug}-{suffix}"
                        suffix += 1
                    setlists.append({"id": new_id, "name": name, "song_ids": []})
                    if payload.get("activate", True) or not state.get("active_setlist_id"):
                        state["active_setlist_id"] = new_id
                        state["current_song_id"] = None
                elif action == "rename":
                    name = str(payload.get("name", "")).strip()
                    if setlist is None:
                        raise SongError("Set list not found.")
                    if not name or len(name) > 80:
                        raise SongError("Enter a set-list name (up to 80 characters).")
                    setlist["name"] = name
                elif action == "delete":
                    if setlist is None:
                        raise SongError("Set list not found.")
                    setlists.remove(setlist)
                    if state.get("active_setlist_id") == setlist_id:
                        state["active_setlist_id"] = setlists[0]["id"] if setlists else None
                        state["current_song_id"] = (setlists[0].get("song_ids") or [None])[0] if setlists else None
                elif action == "activate":
                    if setlist is None:
                        raise SongError("Set list not found.")
                    state["active_setlist_id"] = setlist["id"]
                    state["current_song_id"] = (setlist.get("song_ids") or [None])[0]
                elif action == "add-song":
                    song_id = payload.get("song_id")
                    if setlist is None:
                        raise SongError("Choose a set list first.")
                    if not isinstance(song_id, str) or read_song(song_id) is None:
                        raise SongError("Choose a saved song first.")
                    if song_id not in setlist["song_ids"]:
                        setlist["song_ids"].append(song_id)
                elif action in ("remove-song", "move-up", "move-down"):
                    song_id = payload.get("song_id")
                    if setlist is None or song_id not in setlist.get("song_ids", []):
                        raise SongError("Choose a song from this set list.")
                    song_ids = setlist["song_ids"]
                    index = song_ids.index(song_id)
                    if action == "remove-song":
                        song_ids.pop(index)
                        if state.get("active_setlist_id") == setlist_id and state.get("current_song_id") == song_id:
                            state["current_song_id"] = song_ids[min(index, len(song_ids) - 1)] if song_ids else None
                    else:
                        other = index + (-1 if action == "move-up" else 1)
                        if 0 <= other < len(song_ids):
                            song_ids[index], song_ids[other] = song_ids[other], song_ids[index]
                else:
                    raise SongError("Unknown set-list action.")
                if state.get("current_song_id") != previous_song_id:
                    state["transpose_semitones"] = 0
                    reset_transposition_for_song(state, state.get("current_song_id"))
                state["revision"] = int(state["revision"]) + 1
                save_state(state)
            except SongError as exc:
                self.send_json(400, {"error": str(exc)})
                return
            self.send_json(201 if payload.get("action", "create") == "create" else 200, live_state())
            return
        if request.path == "/api/live":
            try:
                payload = self.read_json()
                state = load_state()
                setlists = state["setlists"]
                action = payload.get("action")
                previous_song_id = state.get("current_song_id")
                active = next((item for item in setlists if item.get("id") == state.get("active_setlist_id")), None)
                if action == "transpose":
                    target_song_id = active_song_id(state)
                    mode = state["view"]["mode"]
                    if (mode not in ("live", "rehearsal") or
                            payload.get("mode", mode) != mode or
                            payload.get("song_id", target_song_id) != target_song_id):
                        raise SongError("The current song changed. Try again.")
                    if not isinstance(target_song_id, str) or read_song(target_song_id) is None:
                        raise SongError("Select a current song before transposing.")
                    direction = payload.get("direction")
                    if direction not in ("up", "down", "reset"):
                        raise SongError("Choose a semitone step or reset the key.")
                    if state.get("transpose_song_id") != target_song_id:
                        state["transpose_semitones"] = 0
                        state["transpose_song_id"] = target_song_id
                    if direction == "up":
                        state["transpose_semitones"] = min(11, state["transpose_semitones"] + 1)
                    elif direction == "down":
                        state["transpose_semitones"] = max(-11, state["transpose_semitones"] - 1)
                    else:
                        state["transpose_semitones"] = 0
                elif action == "set-lighting":
                    mode = payload.get("mode")
                    if mode not in ("auto", "stage-dark", "bright-room"):
                        raise SongError("Choose Auto, Stage dark, or Bright room lighting.")
                    state["lighting_mode"] = mode
                elif action == "activate-setlist":
                    active = next((item for item in setlists if item.get("id") == payload.get("setlist_id")), None)
                    if active is None:
                        raise SongError("Set list not found.")
                    state["active_setlist_id"] = active["id"]
                    state["current_song_id"] = (active.get("song_ids") or [None])[0]
                elif action == "select-song":
                    song_id = payload.get("song_id")
                    if not isinstance(song_id, str) or read_song(song_id) is None:
                        raise SongError("Song not found.")
                    if active is None or song_id not in active.get("song_ids", []):
                        raise SongError("That song is not in the active set list.")
                    state["current_song_id"] = song_id
                elif action in ("next", "previous"):
                    song_ids = active.get("song_ids", []) if active else []
                    if not song_ids:
                        raise SongError("Create a set list and add songs first.")
                    try:
                        index = song_ids.index(state.get("current_song_id"))
                    except ValueError:
                        index = -1 if action == "next" else 0
                    state["current_song_id"] = song_ids[(index + (1 if action == "next" else -1)) % len(song_ids)]
                elif action == "add-song":
                    song_id = payload.get("song_id")
                    if active is None:
                        raise SongError("Create or choose a set list first.")
                    if not isinstance(song_id, str) or read_song(song_id) is None:
                        raise SongError("Choose a saved song first.")
                    if song_id not in active["song_ids"]:
                        active["song_ids"].append(song_id)
                    if payload.get("make_current") or not state.get("current_song_id"):
                        state["current_song_id"] = song_id
                elif action == "add-request":
                    if active is None or active["id"] != payload.get("setlist_id"):
                        raise SongError("The active set changed. Try again.")
                    song_id = payload.get("song_id")
                    if not isinstance(song_id, str) or read_song(song_id) is None:
                        raise SongError("Choose a saved song first.")
                    current = state.get("current_song_id")
                    if current == song_id:
                        raise SongError("This song is already playing.")
                    songs_in_set = active["song_ids"]
                    if song_id in songs_in_set:
                        songs_in_set.remove(song_id)
                    position = songs_in_set.index(current) + 1 if current in songs_in_set else 0
                    songs_in_set.insert(position, song_id)
                elif action in ("move-up", "move-down", "remove-song"):
                    song_id = payload.get("song_id")
                    if active is None or song_id not in active.get("song_ids", []):
                        raise SongError("Choose a song from the active set list.")
                    songs_in_set = active["song_ids"]
                    index = songs_in_set.index(song_id)
                    if action == "remove-song":
                        songs_in_set.pop(index)
                        if state.get("current_song_id") == song_id:
                            state["current_song_id"] = songs_in_set[min(index, len(songs_in_set) - 1)] if songs_in_set else None
                    else:
                        other = index + (-1 if action == "move-up" else 1)
                        if 0 <= other < len(songs_in_set):
                            songs_in_set[index], songs_in_set[other] = songs_in_set[other], songs_in_set[index]
                else:
                    raise SongError("Unknown live-control action.")
                if state.get("current_song_id") != previous_song_id:
                    state["transpose_semitones"] = 0
                    reset_transposition_for_song(state, active_song_id(state))
                state["revision"] = int(state["revision"]) + 1
                save_state(state)
            except SongError as exc:
                self.send_json(400, {"error": str(exc)})
                return
            self.send_json(200, live_state())
            return
        if request.path != "/api/songs":
            self.send_json(404, {"error": "Not found."})
            return
        try:
            payload = self.read_json()
            text, metadata = validate_song(payload.get("text"))
            song_id = song_id_for_title(metadata["title"])
            if song_path(song_id).exists():
                self.send_json(409, {"error": "A song with this title already exists. Open it to edit."})
                return
            write_song(song_id, text)
        except SongError as exc:
            self.send_json(400, {"error": str(exc)})
            return
        self.send_json(201, {"id": song_id, "text": text, **metadata})

    def beatbuddy_action(self):
        try:
            payload = self.read_json()
            action = payload.get("action")
            state = load_state()
            mode = state["view"]["mode"]
            current = active_song_id(state) if mode in ("live", "rehearsal") else None
            song = read_song(current) if isinstance(current, str) else None
            mapping = beatbuddy.song_mapping(song[0]) if song else None
            controller = beatbuddy.controller
            if action == "discover":
                self.send_json(200, beatbuddy.discover(payload.get("kind")))
                return
            if action == "connect":
                controller.connect(payload, current)
            elif action == "disconnect":
                controller.disconnect()
            elif action == "sync":
                controller.sync(current, mapping)
            elif action == "test":
                controller.send(action)
            elif action in ("start", "stop", "fill", "transition", "select", "retry"):
                if mode not in ("live", "rehearsal"):
                    raise SongError("Open Live or Rehearsal to control BeatBuddy playback.")
                controller.send(action, mapping, payload.get("part", 127))
            elif action != "status":
                raise SongError("Unknown BeatBuddy command.")
            self.send_json(200, {**controller.status(), "mapping": mapping})
        except ImportError:
            self.send_json(503, {"error": "MIDI support is unavailable. Install python-rtmidi and bleak on this master."})
        except ValueError as exc:
            self.send_json(400, {"error": str(exc)})
        except Exception:
            self.send_json(503, {"error": "MIDI interface unavailable. Check your Bluetooth or wired connection."})

    def personal_action(self, path):
        try:
            payload = self.read_json(band_transfer.MAX_BYTES)
            if path == "/api/personal/profile":
                with WRITE_LOCK:
                    state = load_state()
                    personal.select_profile(state, payload, DISPLAY_CHOICES)
                    state["revision"] += 1
                    save_state(state)
                self.send_json(200, personal.profile(state))
                return
            if path == "/api/personal/export":
                with WRITE_LOCK:
                    state = load_state()
                    archive = personal.selected_archive(band_snapshot(state), payload, personal.profile(state)["member"])
                band_transfer.open_archive(archive, validate_song)
                if payload.get("share") is True:
                    token = personal.store_share(archive)
                    self.send_json(200, {"link": local_join_url(self.headers.get("Host", ""), "/api/personal/share/" + token), "token": token})
                else:
                    self.send_json(200, {"archive": archive})
                return
            if path == "/api/personal/cancel":
                personal.cancel_share(str(payload.get("token", "")))
                self.send_json(200, {"cancelled": True})
                return
            if path == "/api/personal/receive":
                status, result = personal.fetch_lan(payload.get("link"))
                if status == 200:
                    archive = band_transfer.open_archive(result.get("archive"), validate_song)
                    band_transfer.require(archive["kind"] == "changes", "Choose a shared songs archive.")
                self.send_json(status, result)
                return
            if path == "/api/personal/session":
                action = payload.get("action")
                link = payload.get("link")
                if action == "settings":
                    status, result = personal.fetch_lan(link, "/api/settings")
                    if status == 200:
                        result["local_profile"] = personal.profile(load_state())
                    self.send_json(status, result)
                    return
                if action == "transport":
                    status, result = personal.fetch_lan(link, "/api/transport")
                    self.send_json(status, result)
                    return
                band_transfer.require(action in ("join", "state", "submit", "edit", "delete", "leave", "review"), "Unknown session action.")
                values = {key: value for key, value in payload.items() if key != "link"}
                values.update(action="state" if action == "review" else action, personal=True)
                status, result = personal.fetch_lan(link, "/api/rehearsal", values)
                if status != 200 or action not in ("join", "state", "review"):
                    self.send_json(status, result)
                    return
                state = load_state()
                member = personal.profile(state)["member"]
                remote = result.get("library_song")
                if action == "review":
                    band_transfer.require(remote and remote.get("id") == payload.get("song_id"), "The host changed songs. Review the current song again.")
                    archive = personal.session_archive(remote, result.get("notes", []), band_snapshot(state), member, song_metadata, validate_song)
                    self.send_json(200, {"archive": archive})
                    return
                result["language"] = state["band"]["language"]
                result["local_profile"] = member
                if remote and member:
                    songs = {entry["id"]: read_song(entry["id"])[0] for entry in list_songs()}
                    match = personal.song_match(remote, songs, song_metadata)
                    existing = {note["id"] for note in result.get("notes", [])}
                    result["notes"].extend({**note, "song_id": remote["id"], "local_only": True}
                                           for note in notes_for_member(state, member["id"], match) if note["id"] not in existing)
                self.send_json(200, result)
                return
            self.send_json(404, {"error": "Not found."})
        except (ValueError, KeyError, TypeError, RecursionError, UnicodeError) as exc:
            self.send_json(400, {"error": str(exc) if isinstance(exc, ValueError) else "Invalid personal workspace data."})
        except OSError:
            self.send_json(500, {"error": "RPCS could not write the library. Check free space and try again."})

    def transfer_action(self, path):
        if self.headers.get("X-RPCS-Transfer") != "1":
            self.send_json(403, {"error": "Open the transfer tools from RPCS Settings."})
            return
        try:
            payload = self.read_json(band_transfer.MAX_BYTES)
            state = load_state()
            snapshot = band_snapshot(state)
            if path == "/api/transfer/export":
                archive = transfer_archive(payload, snapshot)
                band_transfer.require(len(band_transfer.canonical(archive)) <= band_transfer.MAX_BYTES - 4096,
                                      "The archive is too large.")
                self.send_json(200, {"archive": archive})
                return
            archive = band_transfer.open_archive(payload.get("archive"), validate_song)
            stamp = band_transfer.digest([payload["archive"]["sha256"], snapshot])
            rows = band_transfer.planned_changes(snapshot, archive)
            if path == "/api/transfer/preview":
                self.send_json(200, {"created": archive["created"], "kind": archive["kind"],
                                     "member_id": archive["member_id"], "stamp": stamp, "rows": rows,
                                     "counts": {group: len(archive["content"][group]) for group in band_transfer.COLLECTIONS}})
                return
            if stamp != payload.get("stamp"):
                self.send_json(409, {"error": "The library changed. Review the archive again before applying it."})
                return
            restore = archive["kind"] in ("backup", "home")
            if restore:
                band_transfer.require(payload.get("confirmed") is True, "Confirm the replacement before restoring.")
                snapshot = archive["content"]
                if archive["kind"] == "home":
                    state["personal_profile_id"] = archive["member_id"]
            else:
                chosen = payload.get("selected")
                band_transfer.require(isinstance(chosen, list) and all(isinstance(item, str) for item in chosen))
                chosen = set(chosen)
                band_transfer.require(bool(chosen), "Choose changes to apply.")
                available = {f"{row['group']}/{row['key']}": row for row in rows}
                band_transfer.require(chosen <= available.keys(), "Review the archive again before applying it.")
                for item in chosen:
                    row = available[item]
                    group, key, incoming = row["group"], row["key"], row["incoming"]
                    if archive["member_id"] and group == "notes":
                        for note in (row["local"], incoming):
                            band_transfer.require(note is None or note["participant_id"] == archive["member_id"],
                                                  "A home archive can only change its musician’s private notes.")
                    if incoming is None:
                        snapshot[group].pop(key, None)
                    else:
                        snapshot[group][key] = incoming
            apply_band_snapshot(snapshot, state, restore=restore)
            self.send_json(200, {"applied": True})
        except (ValueError, RecursionError, UnicodeError) as exc:
                self.send_json(400, {"error": str(exc) if isinstance(exc, SongError) or type(exc) is ValueError
                                 else "This archive contains invalid band data."})
        except OSError:
            self.send_json(500, {"error": "RPCS could not write the library. Check free space and try again."})

    def do_PUT(self) -> None:
        if not self.local_master():
            return
        with WRITE_LOCK:
            self.handle_PUT()

    def handle_PUT(self):
        path = urlsplit(self.path).path
        if not path.startswith("/api/songs/"):
            self.send_json(404, {"error": "Not found."})
            return
        song_id = unquote(path.removeprefix("/api/songs/"))
        try:
            existing_path = song_path(song_id)
            if not existing_path.is_file():
                self.send_json(404, {"error": "Song not found."})
                return
            payload = self.read_json()
            text, metadata = validate_song(payload.get("text"))
            write_song(song_id, text)
            state = load_state()
            if (state.get("jump") or {}).get("song_id") == song_id:
                state["jump"] = None
            state["revision"] += 1
            save_state(state)
        except SongError as exc:
            self.send_json(400, {"error": str(exc)})
            return
        self.send_json(200, {"id": song_id, "text": text, **metadata})

    def do_DELETE(self) -> None:
        if not self.local_master():
            return
        with WRITE_LOCK:
            self.handle_DELETE()

    def handle_DELETE(self):
        path = urlsplit(self.path).path
        if not path.startswith("/api/songs/"):
            self.send_json(404, {"error": "Not found."})
            return
        song_id = unquote(path.removeprefix("/api/songs/"))
        try:
            existing_path = song_path(song_id)
            if not existing_path.is_file():
                self.send_json(404, {"error": "Song not found."})
                return
            original_text = existing_path.read_text(encoding="utf-8")
            previous_state = load_state()
            state = load_state()
            active_set = next((entry for entry in state["setlists"] if entry.get("id") == state.get("active_setlist_id")), None)
            active_index = active_set.get("song_ids", []).index(song_id) if active_set and song_id in active_set.get("song_ids", []) else 0
            rehearsal = state["rehearsal"]
            rehearsal_index = rehearsal["song_ids"].index(song_id) if song_id in rehearsal["song_ids"] else 0
            for setlist in state["setlists"]:
                setlist["song_ids"] = [entry for entry in setlist.get("song_ids", []) if entry != song_id]
            rehearsal["song_ids"] = [entry for entry in rehearsal["song_ids"] if entry != song_id]
            if rehearsal.get("current_song_id") == song_id:
                rehearsal["current_song_id"] = rehearsal["song_ids"][min(rehearsal_index, len(rehearsal["song_ids"]) - 1)] if rehearsal["song_ids"] else None
            if state.get("current_song_id") == song_id:
                state["current_song_id"] = active_set["song_ids"][min(active_index, len(active_set["song_ids"]) - 1)] if active_set and active_set["song_ids"] else None
            rehearsal["kept"] = [note for note in rehearsal["kept"] if note.get("song_id") != song_id]
            rehearsal["pending"] = [note for note in rehearsal["pending"] if note.get("song_id") != song_id]
            state["revision"] = int(state["revision"]) + 1
            save_state(state)
            try:
                existing_path.unlink()
            except OSError:
                save_state(previous_state)
                raise
        except SongError as exc:
            self.send_json(400, {"error": str(exc)})
            return
        except OSError as exc:
            self.log_error("Could not delete song: %s", exc)
            self.send_json(500, {"error": "Could not delete song."})
            return
        self.send_json(200, {"deleted": song_id, "title": song_metadata(original_text)["title"]})

    def log_message(self, format_string: str, *args: object) -> None:
        print(f"[{self.log_date_time_string()}] {format_string % args}")


def main() -> None:
    initialize_library()
    host = os.environ.get("RPCS_HOST", "0.0.0.0")
    port = int(os.environ.get("RPCS_PORT", "8000"))
    server = ThreadingHTTPServer((host, port), RPCSHandler)
    connections.discover(server)
    print(f"RPCS - Rehearsal, Performance & Chord System listening on http://{host}:{port}")
    print(f"Song files are stored in: {SONGS_DIR}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping RPCS.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
