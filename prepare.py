"""Optional home-only RPCS chart preparation. Never imported by the master."""
import json
from pathlib import Path
import re
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from app import midi_to_chordpro, validate_song

LRCLIB = "https://lrclib.net/api/search"


def search(title, artist, catalog=""):
    if not title.strip() and not artist.strip():
        raise ValueError("Enter a title or artist.")
    url = catalog or LRCLIB + "?" + urlencode({"q": (title + " " + artist).strip()})
    if urlsplit(url).scheme != "https":
        raise ValueError("Use an HTTPS catalog.")
    agent = "RPCS/0.3.0 (https://github.com/rsduevang/RPCS)"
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


def make_draft(entry, midi=None):
    title, artist, credit, content, chart = entry
    def clean(value):
        return re.sub(r"[{}\r\n]", " ", value).strip()
    header = "{title: " + clean(title) + "}\n{artist: " + clean(artist) + "}\n"
    if chart:
        return content if re.search(r"(?im)^\s*\{(?:title|t)\s*:", content) else header + content
    lines = content.splitlines()
    if midi:
        text, _ = midi_to_chordpro(midi.read_bytes(), midi.name)
        chords = re.findall(r"\[[^\]\n]+\]", text.split("{start_of_verse}")[0])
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


def main():
    root = tk.Tk()
    root.title("RPCS · Home song preparation")
    pane = ttk.Frame(root, padding=14)
    pane.pack(fill="both", expand=True)
    fields = []
    for label in ("Song title", "Artist", "HTTPS chart catalog URL · leave blank for LRCLIB lyrics"):
        ttk.Label(pane, text=label).pack(anchor="w")
        field = ttk.Entry(pane)
        field.pack(fill="x", pady=(2, 6))
        fields.append(field)
    actions = ttk.Frame(pane)
    actions.pack(fill="x")
    choices = tk.Listbox(pane, height=5, exportselection=False)
    choices.pack(fill="x", pady=6)
    credit = tk.StringVar(value="Select a result to preview it, or enter your own ChordPro below.")
    ttk.Label(pane, textvariable=credit, wraplength=620).pack(anchor="w")
    draft = tk.Text(pane, width=80, height=16, undo=True)
    draft.pack(fill="both", expand=True, pady=8)
    rows = []

    def lookup():
        try:
            root.config(cursor="watch")
            root.update_idletasks()
            found = search(*(f.get().strip() for f in fields))
            rows[:] = found
            choices.delete(0, "end")
            for title, artist, *_ in rows:
                choices.insert("end", f"{title} · {artist}")
            if not rows:
                messagebox.showinfo("No matches", "Try fewer words or enter your own chart.")
        except (ValueError, OSError) as exc:
            messagebox.showerror("Search failed", str(exc))
        finally:
            root.config(cursor="")

    def preview(combine=False):
        if not choices.curselection():
            return messagebox.showinfo("Preview", "Select a search result first.")
        entry = rows[choices.curselection()[0]]
        midi = None
        if combine:
            if entry[-1]:
                return messagebox.showinfo("MIDI", "Choose LRCLIB lyrics to combine with a MIDI file.")
            path = filedialog.askopenfilename(filetypes=[("MIDI", "*.mid *.midi")])
            if not path:
                return
            midi = Path(path)
        try:
            text = make_draft(entry, midi)
            if draft.edit_modified() and not messagebox.askyesno("Replace draft?", "Discard unsaved edits?"):
                return
            draft.delete("1.0", "end")
            draft.insert("1.0", text)
            draft.edit_reset()
            draft.edit_modified(False)
            credit.set(entry[2])
        except (ValueError, OSError) as exc:
            messagebox.showerror("Preview failed", str(exc))

    def export():
        try:
            text, _ = validate_song(draft.get("1.0", "end-1c"))
            if not messagebox.askyesno("Review", "Have you checked the chart and your permission to use it?"):
                return
            path = filedialog.asksaveasfilename(defaultextension=".cho", filetypes=[("ChordPro", "*.cho")])
            if path:
                Path(path).write_text(text, encoding="utf-8")
                draft.edit_modified(False)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Could not export", str(exc))

    for label, fn in [("Search", lookup), ("Preview", preview), ("Preview lyrics with MIDI…", lambda: preview(True))]:
        ttk.Button(actions, text=label, command=fn).pack(side="left", padx=3)
    ttk.Button(pane, text="Export reviewed ChordPro…", command=export).pack(anchor="e")
    root.mainloop()


if __name__ == "__main__":
    main()
