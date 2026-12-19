"""Only explicit home searches access external services."""
import json
import re
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from https_trust import create_context

LRCLIB = "https://lrclib.net/api/search"


def search(title, artist, catalog=""):
    if not title.strip() and not artist.strip():
        raise ValueError("Enter a title or artist.")
    url = catalog or LRCLIB + "?" + urlencode({"q": (title + " " + artist).strip()})
    if urlsplit(url).scheme != "https":
        raise ValueError("Use an HTTPS catalog.")
    agent = "RPCS/0.5.1 (https://github.com/rsduevang/RPCS)"
    with urlopen(Request(url, headers={"User-Agent": agent, "X-User-Agent": agent}), timeout=12, context=create_context()) as res:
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

CHORDIE = "https://www.chordie.com"


def fetch_text(url, limit=1_000_000):
    """Retrieve an explicit public request without following redirects."""
    from urllib.request import build_opener, HTTPRedirectHandler, HTTPSHandler

    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None

    request = Request(url, headers={"User-Agent": "RPCS (https://github.com/rsduevang/RPCS)"})
    with build_opener(NoRedirect, HTTPSHandler(context=create_context())).open(request, timeout=12) as response:
        raw = response.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Chart exceeds the import size limit.")
    return raw.decode("utf-8-sig")


class ChordieHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.results = []
        self.result = None
        self.field = ""
        self.raw = []
        self.in_chart = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get("class", "").split()
        if tag == "a" and "search-result-song-link" in classes:
            path = attrs.get("href", "")
            if re.fullmatch(r"/source-songs/\d+/", path):
                self.result = {"url": CHORDIE + path, "title": "", "artist": ""}
                self.field = "title"
        elif tag == "a" and self.results and re.fullmatch(r"/songs/\d+/", attrs.get("href", "")):
            self.results[-1]["versions"] = CHORDIE + attrs["href"]
        elif tag == "span" and self.result:
            if "search-result-artist" in classes:
                self.field = "artist"
            elif "search-result-excerpt" in classes:
                self.field = ""
        elif tag == "pre" and "chordpro" in classes:
            self.in_chart = True

    def handle_endtag(self, tag):
        if tag == "a" and self.result:
            if self.result["title"].strip():
                self.results.append({key: value.strip() for key, value in self.result.items()})
            self.result = None
            self.field = ""
        elif tag == "span" and self.result:
            self.field = ""
        elif tag == "pre":
            self.in_chart = False

    def handle_data(self, data):
        if self.in_chart:
            self.raw.append(data)
        elif self.result and self.field:
            self.result[self.field] += data


def chordie_search(title, artist):
    title, artist = title.strip(), artist.strip()
    if not (title or artist) or max(len(title), len(artist)) > 160:
        raise ValueError("Check the search fields.")
    # Search by title if present, since Chordie's combined text search can
    # omit a title when an artist has been added to the same query.
    parser = ChordieHTML()
    parser.feed(fetch_text(CHORDIE + "/search/?" + urlencode({"query": title or artist, "mode": "all"})))
    matches = [
        row for row in parser.results
        if (not title or title.casefold() in row["title"].casefold())
        and (not artist or artist.casefold() in row["artist"].casefold())
    ]
    return list({row["url"]: row for row in matches}.values())


def chordie_versions(url):
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.netloc != "www.chordie.com" or not re.fullmatch(r"/songs/\d+/", parts.path):
        raise ValueError("Choose a Chordie song from the search results.")
    markup = fetch_text(CHORDIE + parts.path)
    matches = []
    for row in re.findall(r'<li class="song-version">(.*?)</li>', markup, re.S):
        title = re.search(r'<h3>\s*<a href="(/source-songs/\d+/)">(.+?)</a>\s*</h3>\s*<span>(.*?)</span>', row, re.S)
        if not title:
            continue
        def clean(value):
            return unescape(re.sub(r"<[^>]*>", "", value)).strip()
        labels = [clean(value) for value in re.findall(r'<span class="catalogue-format-label">(.*?)</span>', row, re.S)]
        matches.append({
            "url": CHORDIE + title[1], "title": clean(title[2]),
            "artist": clean(title[3]), "format": " · ".join(labels),
        })
    return matches


# Only allow the public chart paths supported by RPCS.
def download_chart(url):
    parts = urlsplit(url)
    if parts.scheme == "https" and parts.netloc == "www.chordie.com" and re.fullmatch(r"/source-songs/\d+/?", parts.path):
        parser = ChordieHTML()
        parser.feed(fetch_text(CHORDIE + parts.path.rstrip("/") + "/?transpose=0&mode=chordpro"))
        chart = "".join(parser.raw).strip()
        if not chart:
            raise ValueError("Chordie did not return a ChordPro chart. Open the chart and paste its text.")
        if len(chart.encode("utf-8")) > 262144:
            raise ValueError("Chart exceeds 256 KB.")
        return chart
    if (parts.scheme != "https" or parts.netloc != "raw.githubusercontent.com"
            or not parts.path.startswith("/") or parts.query or parts.fragment):
        raise ValueError("Use a direct HTTPS chart link from Chordie or GitHub Raw, or paste the chart.")
    return fetch_text(url, limit=262144)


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



SECTION_HEADING = re.compile(r"\[(verse|chorus|bridge|pre[- ]chorus|intro|outro|instrumental|solo|interlude|tag)(?:\s+([^\]\n]+))?\]", re.I)
PASTED_CHORD = re.compile(r"(?:[A-G][#b♯♭]?(?:maj|min|dim|aug|sus|add|omit|alt|no|dom|[mMΔ°ø0-9+#b()\-]|/\d+)*(?:/[A-G][#b♯♭]?)?|N\.C\.)")


def paste_chart(data):
    """Convert pasted chart text while flagging placement guesses for review."""
    source = data.get("text", "")
    if not isinstance(source, str) or not source.strip() or "\x00" in source:
        raise ValueError("Paste a song to convert.")
    if len(source.encode("utf-8")) > 256 * 1024:
        raise ValueError("Chart exceeds 256 KB.")
    if re.search(r"(?i)<!doctype|<html\b|<body\b|<script\b", source):
        raise ValueError("Unsupported page. Paste chart text or use a direct chart file.")

    def clean(value):
        return re.sub(r"[{}\r\n]", " ", str(value or "")).strip()

    def strip_bold(line):
        return re.sub(r"\*\*([^*]+)\*\*", lambda m: m[1] if PASTED_CHORD.fullmatch(m[1]) else m[0], line)

    def chord_row(line):
        return bool(line.strip()) and all(PASTED_CHORD.fullmatch(token) for token in strip_bold(line).split())

    def align(chords, lyric):
        pieces = []
        cursor = 0
        for offset, symbol in chords:
            position = min(max(cursor, offset), len(lyric))
            pieces.extend([lyric[cursor:position], "[" + symbol + "]"])
            cursor = position
        return "".join(pieces) + lyric[cursor:]

    source = source.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").expandtabs(8)
    source = SECTION_HEADING.sub(lambda m: "\n" + m[0] + "\n", source)
    lines = source.splitlines()
    known_chord_context = any(chord_row(line) or re.match(r"^\s*[B-G](?:[#b][^\s]*)?\s+", line) for line in lines)
    output = []
    section = None
    guessed = False
    ambiguous_a = False
    found = False

    def close_section():
        nonlocal section
        if section:
            while output and not output[-1].strip():
                output.pop()
            output.append("{end_of_" + section + "}")
            section = None

    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        i += 1
        stripped = line.strip()
        heading = SECTION_HEADING.fullmatch(stripped)
        if heading:
            close_section()
            section = heading[1].lower().replace("-", "_").replace(" ", "_")
            label = " " + clean(heading[2]) if heading[2] else ""
            output.append("{start_of_" + section + ": " + heading[1].title() + label + "}")
            continue
        metadata = re.fullmatch(r"\s*(title|artist|key|tempo|bpm|capo|time|time signature|copyright):\s*(.+)", line, re.I)
        if metadata:
            field = {"bpm": "tempo", "time signature": "time"}.get(metadata[1].lower(), metadata[1].lower())
            output.append("{" + field + ": " + clean(metadata[2]) + "}")
            continue
        if not stripped or stripped.startswith(("{", "#")):
            if re.match(r"^\{\s*(?:start_of_|soc|sov)", stripped, re.I):
                close_section()
            if stripped or (output and output[-1] and not output[-1].startswith("{start_of_")):
                output.append(line)
            continue
        if chord_row(line):
            found = True
            chords = [(match.start(), match[0]) for match in re.finditer(r"\S+", strip_bold(line))]
            lyric = ""
            if i < len(lines) and lines[i].strip() and not chord_row(lines[i]) and not lines[i].lstrip().startswith(("{", "[")):
                lyric = lines[i].rstrip()
                i += 1
            output.append(align(chords, lyric))
            continue
        if any(PASTED_CHORD.fullmatch(token) for token in re.findall(r"\[([^\[\]]+)\]", line)):
            found = True
            output.append(line)
            continue

        # Explicit bold chord markers are unambiguous. Bare letter A in running
        # lyrics is kept unless spacing or its position identifies a chord.
        tokens = list(re.finditer(r"\*\*([^*\n]+)\*\*|\S+", line))
        candidates = []
        for match in tokens:
            symbol = match[1] if match[1] is not None else match[0]
            if not PASTED_CHORD.fullmatch(symbol):
                continue
            bold = match[1] is not None
            before = line[:match.start()]
            after = line[match.end():]
            separated = bool(re.search(r"\s{2,}$", before) or re.match(r"\s{2,}", after))
            if symbol == "A" and not bold and before.strip() and not separated:
                ambiguous_a = True
                continue
            if symbol == "A" and not bold and not before.strip() and not separated:
                ambiguous_a = True
                if not known_chord_context:
                    continue
            candidates.append((match.start(), match.end(), symbol))
        if not candidates:
            output.append(line)
            continue
        found = True
        guessed = True
        # A flattened web paste can contain several former chord rows. Split at
        # successive chord runs, then apply their relative columns to the lyrics.
        if len(line) > 160 and len(candidates) >= 3:
            groups = []
            for item in candidates:
                if groups and not line[groups[-1][-1][1]:item[0]].strip():
                    groups[-1].append(item)
                else:
                    groups.append([item])
            if line[:groups[0][0][0]].strip():
                output.append(line[:groups[0][0][0]].rstrip())
            for index, group in enumerate(groups):
                end = groups[index + 1][0][0] if index + 1 < len(groups) else len(line)
                lyric = line[group[-1][1]:end].strip()
                first = group[0][0]
                output.append(align([(start - first, symbol) for start, _, symbol in group], lyric))
        else:
            pieces, cursor = [], 0
            for start, end, symbol in candidates:
                pieces.extend([line[cursor:start], "[" + symbol + "]"])
                cursor = end
                # The space used to separate a chord label from its lyric is
                # not part of the lyric itself.
                if cursor < len(line) and line[cursor] == " ":
                    cursor += 1
            output.append("".join(pieces) + line[cursor:])
    close_section()
    if not found and not ambiguous_a:
        raise ValueError("No chords found. Choose a chart with chords above or inside the lyrics.")
    missing_metadata = []
    for field in ("title", "artist", "key", "tempo"):
        aliases = "title|t" if field == "title" else field
        if not any(re.match(r"^\s*\{\s*(?:" + aliases + r")\s*:", line, re.I) for line in output):
            value = clean(data.get(field))
            if field == "title" and not value:
                raise ValueError("Enter a song title for this chart.")
            if field == "tempo" and value and not re.fullmatch(r"[1-9]\d{0,2}", value):
                raise ValueError("Enter a tempo from 1 to 999 BPM.")
            if value:
                missing_metadata.append("{" + field + ": " + value + "}")
    output = missing_metadata + output
    if data.get("source"):
        output.insert(1, "{meta: source " + clean(data["source"]) + "}")
    warnings = []
    if guessed:
        warnings.append("Some inline chord positions were inferred. Review the chart before saving.")
    if ambiguous_a:
        warnings.append("Unmarked A may be a lyric word or a chord. Check its placement and brackets before saving.")
    return {"text": "\n".join(output).strip() + "\n", "warnings": warnings}


def opensong_chart(raw, filename):
    """Convert an OpenSong XML song, including explicitly ordered sections."""
    from pathlib import Path
    from xml.etree import ElementTree

    if not raw or len(raw) > 262144:
        raise ValueError("Choose an OpenSong file up to 256 KB.")
    if b"<!doctype" in raw.replace(b"\x00", b"").lower():
        raise ValueError("Invalid OpenSong XML.")
    try:
        song = ElementTree.fromstring(raw)
    except (ElementTree.ParseError, LookupError) as exc:
        raise ValueError("Invalid OpenSong XML.") from exc
    if song.tag != "song" or song.find("lyrics") is None:
        raise ValueError("This is not an OpenSong song file.")

    def clean(value):
        return re.sub(r"[{}\r\n]", " ", value or "").strip()

    header = ["{title: " + (clean(song.findtext("title")) or clean(Path(filename).stem) or "Imported song") + "}"]
    for field, directive in (
        ("author", "artist"), ("copyright", "copyright"), ("key", "key"),
        ("capo", "capo"), ("tempo", "tempo"), ("timesig", "time"), ("ccli", "ccli"),
    ):
        value = clean(song.findtext(field))
        if value:
            header.append("{" + directive + ": " + value + "}")
    presentation = clean(song.findtext("presentation"))
    if presentation:
        header.append("{meta: opensong_presentation " + presentation + "}")
    header.append("{meta: source OpenSong}")

    def insert_chords(chord_line, lyric_line):
        pieces, cursor = [], 0
        for match in re.finditer(r"\S+", chord_line):
            position = min(len(lyric_line), match.start())
            pieces.extend([lyric_line[cursor:position], "[" + match.group() + "]"])
            cursor = position
        return "".join(pieces) + lyric_line[cursor:]

    blocks = []
    label = ""
    lines = []
    pending = None

    def flush_pending():
        nonlocal pending
        if pending is not None:
            lines.append(insert_chords(pending, ""))
            pending = None

    def finish_section():
        flush_pending()
        if label or any(line.strip() for line in lines):
            blocks.append((label, list(lines)))
        lines.clear()

    for raw_line in (song.findtext("lyrics") or "").expandtabs(8).splitlines():
        stripped = raw_line.strip()
        section = re.fullmatch(r"\[([^\[\]]+)\]", stripped)
        if section:
            finish_section()
            label = section[1].strip()
        elif raw_line.startswith("."):
            flush_pending()
            pending = raw_line[1:].rstrip()
        elif stripped:
            lyric = raw_line[1:] if raw_line.startswith(" ") else raw_line
            # OpenSong's double bar marker forces a slide break.
            lyric = lyric.replace("||", " ")
            if pending is not None:
                lines.append(insert_chords(pending, lyric.rstrip()))
                pending = None
            else:
                lines.append(lyric.rstrip())
        else:
            flush_pending()
            if lines and lines[-1]:
                lines.append("")
    finish_section()
    if not blocks:
        raise ValueError("The OpenSong song has no lyrics or chords.")

    def section_key(value):
        value = value.strip("[]").casefold()
        return "v" + value if value.isdigit() else value

    labelled = {section_key(name): (name, body) for name, body in blocks if name}
    order = [section_key(value) for value in presentation.split()]
    if order and len(labelled) == sum(bool(name) for name, _ in blocks) and all(value in labelled for value in order):
        blocks = [(name, body) for name, body in blocks if not name] + [labelled[value] for value in order]

    section_names = {
        "v": "verse", "c": "chorus", "b": "bridge", "p": "pre_chorus",
        "t": "tag", "i": "intro", "o": "outro",
    }
    output = header
    for name, body in blocks:
        output.append("")
        if name:
            key = section_key(name)
            kind = section_names.get(key[0], "section")
            output.append("{start_of_" + kind + ": " + clean(name) + "}")
        output.extend(body)
        if name:
            output.append("{end_of_" + kind + "}")
    return "\n".join(output).rstrip() + "\n"
