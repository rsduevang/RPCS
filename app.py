"""Local-first ChordPro song library for RPCS."""

from __future__ import annotations

import json
import os
import re
import tempfile
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT / "web"
DATA_DIR = Path(os.environ.get("RPCS_DATA_DIR", ROOT / "data"))
SONGS_DIR = DATA_DIR / "songs"
MAX_SONG_BYTES = 256 * 1024
ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")
METADATA_PATTERN = re.compile(
    r"^\s*\{\s*(title|t|artist|key)\s*:\s*([^}]*)\}\s*$", re.IGNORECASE
)
STATIC_FILES = {
    "/static/app.css": ("app.css", "text/css; charset=utf-8"),
    "/static/app.js": ("app.js", "text/javascript; charset=utf-8"),
}


class SongError(ValueError):
    pass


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


class RPCSHandler(BaseHTTPRequestHandler):
    server_version = "RPCS/0.1"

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
        path = urlsplit(self.path).path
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
        if urlsplit(self.path).path != "/api/songs":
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
