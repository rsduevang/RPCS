"""Optional home-only RPCS chart preparation. Never imported by the master."""
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from app import midi_to_chordpro, validate_song
from chart_sources import make_draft, search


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
            chart = midi_to_chordpro(midi.read_bytes(), midi.name)[0] if midi else ""
            text = make_draft(entry, chart)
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
