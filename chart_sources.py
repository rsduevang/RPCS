"""Only explicit home searches access external services."""
import json
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

LRCLIB = "https://lrclib.net/api/search"


def search(title, artist, catalog=""):
    if not title.strip() and not artist.strip():
        raise ValueError("Enter a title or artist.")
    url = catalog or LRCLIB + "?" + urlencode({"q": (title + " " + artist).strip()})
    if urlsplit(url).scheme != "https":
        raise ValueError("Use an HTTPS catalog.")
    agent = "RPCS/0.5.1 (https://github.com/rsduevang/RPCS)"
    with urlopen(Request(url, headers={"User-Agent": agent, "X-User-Agent": agent}), timeout=12) as res:
        if urlsplit(res.url).scheme != "https":
            raise ValueError("Catalog redirected away from HTTPS.")
        raw = res.read(8_000_001)
    if len(raw) > 8_000_000:
        raise ValueError("Catalog exceeds 8 MB.")
    entries = json.loads(raw)
    if not isinstance(entries, list):
        raise ValueError("Expected a JSON array.")
    result = []
    for row in entries:
        if not isinstance(row, dict):
            continue
        name = row.get("title" if catalog else "trackName")
        by = row.get("artist" if catalog else "artistName") or ""
        content = row.get("chordpro" if catalog else "plainLyrics")
        if not all(isinstance(s, str) for s in (name, by, content)) or not content.strip():
            continue
        if title.casefold() not in name.casefold() or artist.casefold() not in by.casefold():
            continue
        source = (row.get("url") or url.split("?")[0]) if catalog else "LRCLIB #" + str(row.get("id"))
        credit = f"{source} · Author {row.get('author') or 'unknown'} · License {row.get('license') or 'unspecified'}"
        result.append((name, by, credit, content, bool(catalog)))
    return result


def make_draft(entry, midi_chart=""):
    title, artist, credit, content, chart = entry
    def clean(value):
        return re.sub(r"[{}\r\n]", " ", value).strip()
    header = "{title: " + clean(title) + "}\n{artist: " + clean(artist) + "}\n"
    if chart:
        return content if re.search(r"(?im)^\s*\{(?:title|t)\s*:", content) else header + content
    lines = content.splitlines()
    if midi_chart:
        chords = re.findall(r"\[[^\]\n]+\]", midi_chart.split("{start_of_verse}")[0])
        indices = [i for i, line in enumerate(lines) if line.strip()]
        if not chords or not indices:
            raise ValueError("No matching material. Preview the lyrics without MIDI instead.")
        # Distribute in order without losing suggestions or claiming beat alignment.
        groups = [[] for _ in indices]
        for i, chord in enumerate(chords):
            groups[i * len(indices) // len(chords)].append(chord)
        for i, group in zip(indices, groups):
            lines[i] = "".join(group) + lines[i]
        header += "{comment: Rough MIDI chord placement. Check timing and key.}\n"
    return header + "\n" + "\n".join(lines)

# Restrict server-side downloads to known file hosts. Never follow redirects
# into the band's LAN or forward credentials to a chart provider.
def download_chart(url):
    from urllib.request import build_opener, HTTPRedirectHandler

    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None

    parts = urlsplit(url)
    allowed = {"filksongbook.com": "/songs/", "raw.githubusercontent.com": "/"}
    if (parts.scheme != "https" or parts.netloc not in allowed
            or not parts.path.startswith(allowed[parts.netloc]) or parts.query or parts.fragment):
        raise ValueError("Use a direct HTTPS file link from Open Filk or GitHub Raw, or paste the chart.")
    with build_opener(NoRedirect).open(url, timeout=10) as response:
        raw = response.read(262145)
    if len(raw) > 262144:
        raise ValueError("Chart exceeds 256 KB.")
    return raw.decode("utf-8-sig")


CHORD = re.compile(r"(?:[A-G][#b♯♭]?(?:maj|min|dim|aug|sus|add|alt|no|[mM°ø0-9+#b()\-])*(?:/[A-G][#b♯♭]?)?|N\.C\.)")


def web_chart(data):
    url = str(data.get("url", "")).strip()
    pasted = str(data.get("text", "")).strip("\r\n")
    source = pasted if pasted.strip() else download_chart(url)
    if "\x00" in source or re.search(r"(?i)<!doctype|<html\b|<body\b|<script\b", source):
        raise ValueError("Unsupported page. Paste chart text or use a direct chart file.")
    lines = source.lstrip("\ufeff").expandtabs(8).splitlines()
    result = []
    found = False
    tempo = str(data.get("tempo") or "").strip()
    if tempo and not re.fullmatch(r"[1-9]\d{0,2}", tempo):
        raise ValueError("Enter a tempo from 1 to 999 BPM.")
    title = re.sub(r"[{}\r\n]", "", str(data.get("title", ""))).strip()

    def chord_row(line):
        return bool(line.strip()) and all(CHORD.fullmatch(t) for t in line.split())

    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        i += 1
        meta = re.fullmatch(r"\s*(title|artist|key|time|time signature|capo|tempo|bpm|copyright|license):\s*(.+)", line, re.I)
        if meta:
            key = meta[1].lower()
            name = {"time signature": "time", "bpm": "tempo", "license": "comment"}.get(key, key)
            value = line if key == "license" else meta[2]
            line = "{" + name + ": " + value + "}"
        if re.match(r"^\s*\{(?:tempo|bpm):", line, re.I):
            if tempo:
                continue
            line = re.sub(r"(?i)^\s*\{(?:tempo|bpm):\s*(\d+)(?:\s*bpm)?\s*\}$", r"{tempo: \1}", line)
        if chord_row(line):
            found = True
            lyric = ""
            if (i < len(lines) and lines[i].strip() and not chord_row(lines[i])
                    and not lines[i].lstrip().startswith(("{", "["))):
                lyric = lines[i].rstrip()
                i += 1
            pieces = []
            cursor = 0
            for match in re.finditer(r"\S+", line):
                pieces.extend((lyric[cursor:match.start()], "[" + match[0] + "]"))
                cursor = match.start()
            line = "".join(pieces) + lyric[cursor:]
        elif not line.lstrip().startswith(("{", "#")):
            found |= any(CHORD.fullmatch(c) is not None for c in re.findall(r"\[([^\[\]]+)\]", line))
        if line or (result and result[-1]):
            result.append(line)
    if not found:
        raise ValueError("No chords found. Choose a chart with chords above or inside the lyrics.")
    if not any(re.match(r"^\s*\{(?:title|t):", l, re.I) for l in result):
        if not title:
            raise ValueError("Enter a song title for this chart.")
        result.insert(0, "{title: " + title + "}")
    if tempo:
        result.insert(1, "{tempo: " + tempo + "}")
    credit = "Pasted chart" if pasted.strip() else url
    credit = re.sub(r"[{}\r\n]", "", credit)
    result.insert(1, "{meta: source " + credit + "}")
    return "\n".join(result).rstrip() + "\n"



def filk_search(title, artist):
    """Filter the public title index locally. Only fetch the chosen arrangement."""
    from html import unescape
    title, artist = title.strip().casefold(), artist.strip().casefold()
    if not (title or artist):
        raise ValueError("Enter a title or artist.")
    index = download_chart("https://filksongbook.com/songs/_index/by_title__en.html")
    matches = []
    for row in index.split('class="song-entry"')[1:]:
        row = row.partition("</li>")[0]
        link = re.search(r"""href=['"](https://filksongbook\.com/songs/Chordpro/[^'"]+\.pro)['"]""", row)
        if not link:
            continue
        name, _, by = row[:link.start()].partition("</a>")
        name = unescape(re.sub("<[^>]+>", "", "<li " + name)).strip()
        by = unescape(re.sub("<[^>]*>?", "", by)).strip()
        if title in name.casefold() and artist in by.casefold():
            matches.append({"label": f"{name} {by}", "url": link[1]})
    return matches

