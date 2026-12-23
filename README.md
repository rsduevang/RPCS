# RPCS — Rehearsal, Performance & Chord System

RPCS keeps the whole band on the same song during rehearsals and live gigs. The band leader runs a master on a computer or Raspberry Pi, and every musician follows the current chart on their own screen over local Wi-Fi.

**Designed to work offline on stage.**

[Download the latest release](https://github.com/rsduevang/RPCS/releases/latest) · [Report a bug or request a feature](https://github.com/rsduevang/RPCS/issues) · [Roadmap](https://github.com/rsduevang/RPCS/milestones)

## Get started

Install the native master app on **Windows (x64)**, **macOS (Apple Silicon)** or **Linux (amd64 Debian/Ubuntu)**.

1. Open RPCS and set up your band's members and roles in **Settings**.
2. Add songs in **Songs → Import** and organize them in **Setlists**.
3. Open **Connect**, enable joining and share the QR code or link and PIN with the band.
4. Choose **Rehearsal** to prepare songs or **Live** to perform.

Musicians can join from a phone, tablet, laptop or Raspberry Pi using a browser on the same Wi-Fi. A sample song is included for trying out the features.

## Features

| Feature | What it does |
|---|---|
| Song library | Searchable ChordPro charts, section tags, song previews, transposition and tempo |
| Song imports | ChordPro, OnSong, MIDI, OpenSong, OpenChords, Moises PDF, MusicXML and pasted chord sheets, plus Chordie and LRCLIB search |
| Personal workspaces | Independent libraries, local musician profiles and selective song sharing |
| BeatBuddy | Wired and Bluetooth MIDI transport, song mapping and playback controls (hardware verification pending) |
| Live performance | Focused set list and chart, previous/next, section jumps, on-the-spot requests and keyboard-style footswitches |
| Musician screens | Full chords, root notes, Nashville numbers or combined displays, with independent spacing, font size and lighting |
| Rehearsal | Shared band notes and private notes for each musician, attached to specific songs or lines |
| Offline data | Backup, restore, USB transfer, home rehearsal copies and temporary chart caching during Wi-Fi interruptions |
| Languages | English and Danish, with light and dark stage themes |

## Run from source

Python 3.12 is the tested release runtime. The master web server runs without a desktop GUI.

**Windows**

```powershell
py -3 -m pip install -r requirements.txt
py -3 app.py
```

**Linux, macOS or Raspberry Pi**

```bash
python3 -m pip install -r requirements.txt
python3 app.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) on the master.

## Mac startup and browser fallback

If the Mac window does not open, quit all RPCS processes before using the same library in a browser. Download the source for this version, unzip it and open Terminal in the extracted folder. With Python 3.12 installed, run these commands once to set up the environment. The first install needs internet access.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Start RPCS with `.venv/bin/python browser_launcher.py`. It checks the home page and opens your default browser. If the browser stays closed, use the address printed in Terminal. Keep Terminal open and press Ctrl+C to stop the server. This mode is local to your Mac. Use the regular master for musician screens on Wi-Fi.

The launcher uses the desktop library in `~/Library/Application Support/RPCS`. To test with a separate library, run `RPCS_DATA_DIR="$(mktemp -d)" .venv/bin/python browser_launcher.py`. Temporary libraries may be deleted by macOS.

### Diagnosing a native launch

In Finder, press Shift+Command+G and check the timestamps in `~/Library/Logs/RPCS/startup.log` and `~/Library/Application Support/RPCS/desktop.log`. The latter records the actual server port, display setup, window and page events. A missing or stale log can also mean the folder was unwritable.

If neither log changes, use Activity Monitor to sample the hanging RPCS process. In Console, start streaming before launch and filter for RPCS. Record the time, macOS version and app version. Review reports for private information before sharing. Leave macOS security controls enabled. The automated test checks the executable from both bundles. A Finder launch of a downloaded DMG still needs a separate check on the affected Mac.

## Documentation

- [User guide](docs/USER_GUIDE.md) — setup, importing songs, notes, live operation, backups and Raspberry Pi configuration
- [Release history](CHANGELOG.md) · [Versionshistorik på dansk](CHANGELOG.da.md)
- [ChordPro format](https://www.chordpro.org/chordpro/)
- [GitHub Issues](https://github.com/rsduevang/RPCS/issues) and [Milestones](https://github.com/rsduevang/RPCS/milestones)

## License

RPCS is open source under the [MIT License](LICENSE).

Created by Rasmus Sülau Duevang.
