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
    agent = "RPCS/0.3.1 (https://github.com/rsduevang/RPCS)"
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
