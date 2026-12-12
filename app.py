"""Local-first ChordPro song library for RPCS."""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import time
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit


ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT / "web"
DATA_DIR = Path(os.environ.get("RPCS_DATA_DIR", ROOT / "data"))
SONGS_DIR = DATA_DIR / "songs"
VERSION_FILE = ROOT / "VERSION"
CHANGELOG_FILE = ROOT / "CHANGELOG.md"
STATE_FILE = DATA_DIR / "state.json"
MAX_SONG_BYTES = 256 * 1024
MAX_MIDI_BYTES = 16 * 1024 * 1024
SCREEN_SESSIONS: dict[str, float] = {}
SCREEN_SESSIONS_LOCK = threading.Lock()
ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")
METADATA_PATTERN = re.compile(
    r"^\s*\{\s*(title|t|artist|key)\s*:\s*([^}]*)\}\s*$", re.IGNORECASE
)
STATIC_FILES = {
    "/static/app.css": ("app.css", "text/css; charset=utf-8"),
    "/static/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/static/screen.css": ("screen.css", "text/css; charset=utf-8"),
    "/static/screen.js": ("screen.js", "text/javascript; charset=utf-8"),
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

    lines = [f"{{title: {title}}}", "", f"{{comment: MIDI draft — {bpm} BPM, {numerator}/{denominator} time. Review all chord suggestions.}}"]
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


def changelog() -> dict[str, object]:
    entries: list[dict[str, object]] = []
    current = None
    section = None
    try:
        text = CHANGELOG_FILE.read_text(encoding="utf-8")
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
                section = {"heading": "Changes", "changes": []}
                sections = current["sections"]
                assert isinstance(sections, list)
                sections.append(section)
            changes = section["changes"]
            assert isinstance(changes, list)
            changes.append(line[2:].strip())
    return {"version": app_version(), "entries": entries}


def load_state() -> dict[str, object]:
    try:
        value = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        value = {}
    if not isinstance(value, dict):
        value = {}
    setlists = value.get("setlists", [])
    return {
        "setlists": [item for item in setlists if isinstance(item, dict)] if isinstance(setlists, list) else [],
        "active_setlist_id": value.get("active_setlist_id"),
        "current_song_id": value.get("current_song_id"),
        "lighting_mode": value.get("lighting_mode") if value.get("lighting_mode") in ("auto", "stage-dark", "bright-room") else "auto",
        "revision": int(value.get("revision", 0)) if str(value.get("revision", 0)).isdigit() else 0,
    }


def save_state(state: dict[str, object]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=DATA_DIR, prefix=".state-", suffix=".tmp", delete=False) as temp_file:
            temp_name = temp_file.name
            json.dump(state, temp_file, ensure_ascii=False, indent=2)
            temp_file.write("\n")
        os.replace(temp_name, STATE_FILE)
    finally:
        if temp_name and os.path.exists(temp_name):
            os.unlink(temp_name)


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
    try:
        threshold = float(os.environ.get("RPCS_BRIGHT_LUX_THRESHOLD", "100"))
    except ValueError:
        threshold = 100.0
    palette = state["lighting_mode"] if state["lighting_mode"] != "auto" else ("bright-room" if lux is not None and lux >= threshold else "stage-dark")
    return {**state, "song": song, "version": app_version(), "ambient_lux": lux, "lighting_palette": palette}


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

    def read_json(self) -> dict[str, object]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise SongError("Invalid request length.") from exc
        if length < 1 or length > MAX_SONG_BYTES + 1024:
            raise SongError("Request body is empty or too large.")
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SongError("Request must contain valid JSON.") from exc
        if not isinstance(payload, dict):
            raise SongError("Request body must be an object.")
        return payload

    def do_GET(self) -> None:
        request = urlsplit(self.path)
        path = request.path
        if path == "/api/changelog":
            self.send_json(200, changelog())
            return
        if path in ("/api/live", "/api/setlists"):
            screen_id = parse_qs(request.query).get("screen_id", [""])[0]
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
            self.send_json(200, state)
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

    def do_POST(self) -> None:
        request = urlsplit(self.path)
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
                name = str(payload.get("name", "")).strip()
                if not name or len(name) > 80:
                    raise SongError("Enter a set-list name (up to 80 characters).")
                state = load_state()
                setlists = state["setlists"]
                slug = song_id_for_title(name)
                used = {item.get("id") for item in setlists}
                setlist_id = slug
                suffix = 2
                while setlist_id in used:
                    setlist_id = f"{slug}-{suffix}"
                    suffix += 1
                setlists.append({"id": setlist_id, "name": name, "song_ids": []})
                state["active_setlist_id"] = setlist_id
                state["current_song_id"] = None
                state["revision"] = int(state["revision"]) + 1
                save_state(state)
            except SongError as exc:
                self.send_json(400, {"error": str(exc)})
                return
            self.send_json(201, live_state())
            return
        if request.path == "/api/live":
            try:
                payload = self.read_json()
                state = load_state()
                setlists = state["setlists"]
                action = payload.get("action")
                active = next((item for item in setlists if item.get("id") == state.get("active_setlist_id")), None)
                if action == "set-lighting":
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
                    if not state.get("current_song_id"):
                        state["current_song_id"] = song_id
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

    def do_PUT(self) -> None:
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
        except SongError as exc:
            self.send_json(400, {"error": str(exc)})
            return
        self.send_json(200, {"id": song_id, "text": text, **metadata})

    def log_message(self, format_string: str, *args: object) -> None:
        print(f"[{self.log_date_time_string()}] {format_string % args}")


def main() -> None:
    SONGS_DIR.mkdir(parents=True, exist_ok=True)
    host = os.environ.get("RPCS_HOST", "0.0.0.0")
    port = int(os.environ.get("RPCS_PORT", "8000"))
    server = ThreadingHTTPServer((host, port), RPCSHandler)
    print(f"RPCS song library listening on http://{host}:{port}")
    print(f"Song files are stored in: {SONGS_DIR}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping RPCS.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
