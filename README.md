# RPCS - Rehearsal, Performance & Chord System

A local-first song and set-list system for rehearsals and gigs. One master controls the current song; each musician's screen follows it and can show private, instrument-specific notes.

Track feature requests and delivery versions in [GitHub Issues](https://github.com/rsduevang/RPCS/issues) and [Milestones](https://github.com/rsduevang/RPCS/milestones).

## First-version behavior

- The master selects a set list and advances or returns to a song.
- Every connected slave screen changes to the same song in real time.
- Songs are stored as ChordPro files, with a browser-based form to add a song by pasting ChordPro text or editing a new entry.
- Import plain-text OnSong (`.onsong`), MIDI (`.mid`, `.midi`), and ChordPro (`.pro`, `.chopro`, `.cho`, or `.txt` containing ChordPro) files as editable drafts; imports never replace an existing song automatically. OnSong titles, artist, key and section headings are converted, and chord lines above lyrics are aligned as inline chords when recognizable.
- The library includes a searchable, alphabetic picker designed for hundreds of songs, with sorting by title or artist.
- The editor can open a full-screen preview in the same chart layout intended for a slave display.
- Transpose chords and key directly in the source editor by semitone; changes stay in the draft until you save the song.
- In the ChordPro source editor, select lyric lines and right-click to wrap them in section tags such as Chorus, Verse, Bridge, Intro, Outro, or Instrumental.
- The master can choose Auto, Stage dark, or Bright room lighting for the slave preview; Auto currently falls back to stage-dark until a master sensor is connected.
- The master page shows the current app version and an offline-readable changelog; the slave-style preview provides the same access.
- The master can create and reorder set lists, choose the current song, and advance or go back; musician screens follow the active song.
- Start a rehearsal on the master and invite band members using a six-digit PIN, a local join URL, or a QR code generated on the master; phones, tablets, and computers can join over the same Wi-Fi.
- In Rehearsal, the leader can right-click a song line or section to add a note for every member or one musician; section-level notes appear at the start of that section on musician screens.
- In Live mode, enable phone/tablet joining and share its separate PIN and QR code; joined devices follow the gig set's current song without starting rehearsal.
- Musicians can submit instrument/voice notes from their browser; notes are saved immediately and remain separate from the shared chart. Private notes are visible only to that member, and public leader notes are visible to everyone.
- Rehearsal notes can target lyric lines; musicians can edit or delete their own notes, and the band leader can add or remove notes for one member or everyone.
- Band settings choose English or Danish for the master, rehearsal join, and musician pages.
- Open `/screen/<screen-id>` on each musician display for the live, dark-stage chart view, version, changelog, and local reconnect status.
- Each musician screen can locally select stacked or inline chords and follow the master's lighting choice or override it for that screen; those preferences persist in that browser.
- Each musician has a profile (for example, `Bass`, `Drums`, `Lead vocal`) and a screen identity.
- A musician can save notes for a song under their own profile. Those notes are sent only to that musician's screen; other slaves never receive them.
- Song charts and set lists live on the master and are backed up as ordinary files.
- The complete master/slave setup works with no internet connection, including song selection, charts, musician notes, and reconnects.
- The master hosts the private Wi-Fi access point; slaves connect directly to that local network.
- Normal use is fully offline. When internet is available, the master can manually check GitHub for a release and download its source archive to `data/updates/`; that archive can also be transferred to an offline master by USB.

## Suggested layout

```text
Master Pi
  Web app + song library + set lists + musician profiles
  Master-hosted private Wi-Fi access point
  Master control page
       | local Wi-Fi
       +-- Slave Pi + display: /screen/bass
       +-- Slave Pi + display: /screen/drums
       +-- Slave Pi + display: /screen/vocals
```

The master is the source of truth for the active set and current song. Slaves reconnect to it after Wi-Fi interruptions and receive the current state when they return.

## Offline operation and USB updates

The master and slaves must not depend on internet access, cloud services, external DNS, hosted fonts, or third-party web assets to run. The master serves the app and song data locally over Wi-Fi. Rehearsals and gigs continue to work if the venue has no internet or its internet connection fails. GitHub is contacted only when a leader explicitly selects **Check for updates** in Band settings.

The master lighting setting supports Auto, Stage dark, and Bright room. Auto reads an IIO ambient-light value from `/sys/bus/iio/devices/iio:device*/in_illuminance_input`, or a custom sensor value file set with `RPCS_LIGHT_SENSOR_PATH`; if neither is readable, it safely uses Stage dark. The bright-room threshold defaults to 100 lux and can be set with `RPCS_BRIGHT_LUX_THRESHOLD`. A musician's per-screen override takes precedence over the master palette.

When the band wants to bring in changes from home, an internet-connected computer can retrieve or prepare a versioned bundle from the band's private source. Copy that bundle to a USB thumb drive and import it on the offline master. Changes made on the master can travel back by exporting a bundle to USB and uploading it from the computer. This transfer workflow is tracked in GitHub issues #16 and #21; it is separate from normal offline operation.

## ChordPro and notes

ChordPro files hold shared song material, such as title, artist, key, and lyrics with chords. Personal notes are stored separately, keyed by song and musician profile, so one musician's cues never become part of the shared chart. For example, bass notes might say `hold root through second chorus`, while the vocalist has a harmony cue at the same point.

The add-song flow should accept pasted ChordPro text, let the user preview the rendered chart, and save it into the library. It should also support editing an existing song and organizing songs into set lists. Notes should be editable from the musician's own screen, with a master-side option for initial profile setup and recovery.

MIDI imports accept Standard MIDI format 0 and 1 files up to 16 MB. The chart preview stays compact: embedded lyric/chord text is used when present; otherwise, RPCS offers clearly labeled chord estimates from the MIDI notes. Check these suggestions by ear and add lyrics or chords that are missing. Tempo, meter, track names, note counts, and sample note timing are available under the MIDI source-details disclosure. Review and edit the draft before saving it.

## Screen and control model

- `/`: song library/editor and master set-list controls, including previous/next.
- `/screen/<screen-id>`: fullscreen chart for a registered musician profile, with that profile's notes.
- Shared song changes are broadcast to all screens. Personal note edits are scoped to one musician profile and delivered only to its registered screen.
- A screen identity is paired once on each slave (for example, `bass-pi` maps to the `Bass` profile) using a per-screen token, then the display can start directly in fullscreen mode.

## Initial implementation choices

- Local web application, usable from a phone, tablet, or Pi-connected display browser.
- ChordPro text files for portable song content; separate small database for set lists, screen/profile mapping, and private notes.
- Real-time updates over a persistent local connection, with a normal refresh/reconnect path if that connection drops.
- Prefer Raspberry Pi Zero 2 W for new slaves; the original Zero W can render simple charts but has less processing headroom.

## Run the first song-library version

The app uses Python 3.9 or newer. Install its small QR-code dependency once on the computer that runs the master. The QR code is generated locally; the app does not contact an online QR service.

```bash
# Windows
py -3 -m pip install -r requirements.txt
py -3 app.py

# macOS or Linux
python3 -m pip install -r requirements.txt
python3 app.py
```

For a laptop-only tryout, open `http://127.0.0.1:8000` in your browser. To use the master from a phone, tablet, or computer on the same Wi-Fi, open `http://<laptop-address>:8000` on that device. The master page displays a rehearsal join URL and QR code when a session is active. The server stores ChordPro files in `data/songs/`; `data/` is excluded from Git so song files are not pushed with the application code. Set `RPCS_HOST`, `RPCS_PORT`, or `RPCS_DATA_DIR` to override the defaults.

For an offline Raspberry Pi, install the package in `requirements.txt` before taking the Pi offline, or download its wheel and transfer it with the application over USB. Rehearsal, the local join page, and QR generation do not need internet access once installed.

To check the main flow, select **New song**, paste this sample, preview it, and save it:

```text
{title: Test Song}
{artist: Test Artist}
{key: C}

[C]Hello [G]world
```

Search for “Test Song” in the library, open it again, and confirm the chart is still there. Press `Ctrl+C` in the terminal to stop the server.

The displayed development version is read from `VERSION`. Add dated release entries to `CHANGELOG.md`; create a GitHub Release when publishing a version.

## Native desktop master (CORE-07)

The desktop launcher opens the same local master interface in a native window and starts its local server automatically. The server listens on the computer's network interfaces so musicians on the same Wi-Fi can still join using the URL, QR code, and PIN. The app itself and all song/session data work without internet access. Allow RPCS through the operating system firewall when prompted if musician devices need to connect.

For a development launch, install the desktop dependencies and start the native window:

```bash
# Windows
py -3 -m pip install -r requirements-desktop.txt
py -3 desktop.py

# macOS or Linux
python3 -m pip install -r requirements-desktop.txt
python3 desktop.py
```

Desktop data is stored separately from the program so replacing/upgrading the app keeps the band's data:

- Windows: `%LOCALAPPDATA%\RPCS`
- macOS: `~/Library/Application Support/RPCS`
- Linux: `$XDG_DATA_HOME/rpcs`, or `~/.local/share/rpcs`

If the desktop launcher finds an existing `data/` folder beside a source checkout and the desktop data folder is empty, it copies the existing data once. It never merges over an existing desktop data folder. Raspberry Pi installations continue to run `app.py` as a local web server and use browser-based musician screens; they do not need the desktop GUI dependencies.

GitHub Actions builds a Windows installer, macOS disk image, and Linux `.deb` package for version tags and attaches them to the matching GitHub Release. macOS uses the system WebKit view, Windows needs the WebView2 runtime, and Linux uses the Qt web engine with the libraries listed by the package. Prepare these GUI runtimes before taking a computer offline. macOS builds are not code-signed yet, so Gatekeeper may require opening RPCS from Finder with **Open** the first time. Linux desktop builds target 64-bit Debian/Ubuntu systems and need a graphical session.

## Raspberry Pi Wi-Fi setup

On Raspberry Pi OS with NetworkManager available, run the master setup script locally on the master Pi. It creates a WPA2 access point, starts RPCS at boot, and uses the master's fixed local address `10.42.0.1`; it does not install packages or need internet access:

```bash
sudo bash scripts/setup-master-ap.sh
```

Enter the network name and password when prompted. On each slave, run the setup script with a unique screen ID and enter the same Wi-Fi credentials:

```bash
sudo bash scripts/setup-slave.sh bass
```

The slave uses NetworkManager auto-connect and, when Chromium is already installed, opens `/screen/bass` in kiosk mode after the desktop starts. If not, open `http://10.42.0.1:8000/screen/bass` manually. Local Wi-Fi drops are handled by NetworkManager reconnecting and the screen polling the master for the current song again. Use the fixed IP; normal operation does not rely on internet DNS.

This first version has no login or pairing yet. Run it only on a trusted private network until musician profiles and screen pairing are implemented.

## Privacy boundary

Notes are private to the musician profile in the app's display and delivery logic: a screen token is bound to one profile, and the server returns only that profile's notes to that screen. This is privacy within the band's local system, not end-to-end encryption or protection from someone with physical/admin access to the master. The system is intended for a trusted, isolated band network; it is not an internet-hosted multi-tenant service. The master should require a local admin PIN before editing shared songs, set lists, or profiles. A musician should be able to edit only their own notes from their assigned screen.

## License

RPCS is licensed under the MIT License. You may use, modify, and redistribute it, including commercially, subject to the attribution and warranty terms in [LICENSE](LICENSE).
