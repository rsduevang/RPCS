# RPCS - Rehearsal, Performance & Chord System

A local-first song and set-list system for rehearsals and gigs. One master controls the current song; each musician's screen follows it and can show private, instrument-specific notes.

Track feature requests and delivery versions in [GitHub Issues](https://github.com/rsduevang/RPCS/issues) and [Milestones](https://github.com/rsduevang/RPCS/milestones).

## Using RPCS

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
- Choose **Mode → Connect → Enable joining**. Share the QR code (PIN included) or local link and six-digit PIN. Musicians select a configured profile. **Stop joining** ends PIN sessions. Hover over or focus **Connected** to see names and roles. Inactive screens disappear after about 15 seconds.
- In Rehearsal, the leader can right-click a song line or section to add a note for every member or one musician; section-level notes appear at the start of that section on musician screens.
- Connected browsers follow Live, Rehearsal, the saved chart in Songs, and running order in Setlists. Connect and Settings leave the previous shared view in place.
- Under **Settings → Roles**, choose full chords or Root note and set the instrument offset in semitones. Root notes are suggestions. For example, Em gives E and D/F# gives F#. Check the arrangement in Songs with **Preview as slave** and the role selector.
- Highlight a phrase in Songs, right-click and choose **Apply to all matches**. Check the count and preview, then apply to the draft. Section tags wrap whole matching lines outside existing sections. Comments on partial lines preserve the lyric and chords. Save explicitly.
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

## Rehearsal tools in v0.4

- **Section jumps** — In Songs, select lines and right-click to mark a section, then save. In Live or Rehearsal, pick a section and press **Jump to section**. Repeated sections have separate entries. Choose **Top of song** to go back. Joined browsers and dedicated screens follow on their next local refresh. You can scroll independently between jumps.
- **Performance cues** — In **Songs → Song source → Performance cues**, enter the count-in, tempo, tuning, capo, starting musician and ending. Apply to the draft, then save the song. Cues are shared with everyone. The file uses tempo, tuning and capo directives plus ChordPro meta fields named `rpcs_count_in`, `rpcs_starts` and `rpcs_ending`.
- **Footswitch** — Pair a USB or Bluetooth keyboard-style pedal with the master computer. Select its key pair under **Connect → Footswitch**, below Paired screens. The first key goes back and the second advances. Page Up and Page Down are the defaults. Click **Pedal off** in Live or Rehearsal to arm it. Keep the master window focused. Changing mode or reloading disarms it. Held keys, presses less than 650 ms apart, typing, dialogs and menu interactions are ignored. Pedal navigation stops at either end of the list.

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

For a laptop-only tryout, open `http://127.0.0.1:8000` in your browser. Use Connect to invite musicians on the same Wi-Fi. The server stores ChordPro files in `data/songs/`; `data/` is excluded from Git so song files are not pushed with the application code. Set `RPCS_HOST`, `RPCS_PORT`, or `RPCS_DATA_DIR` to override the defaults.

For an offline Raspberry Pi, install the package in `requirements.txt` before taking the Pi offline, or download its wheel and transfer it with the application over USB. Rehearsal, the local join page, and QR generation do not need internet access once installed.

Fresh desktop and server installations start with [The Last Bus Home](examples/the-last-bus-home.pro), an original RPCS sample in G. Open **Songs → Browse library** to find it. For a short guide to role previews, section jumps, display options and notes, open **Import → Try the demo**. Choose **Import → Demo song** to open a fresh draft, then save it if you want to add it back. A deleted sample stays deleted across restarts, and upgrades preserve existing libraries.

### Backup, USB transfer and home rehearsal

Open **Settings → Backup and USB transfer**. All archive creation and review work over the local RPCS server without internet.

- **Full backup** saves charts, set lists, profiles and band settings. Enable **Include private musician notes** for a complete copy of the notes. Review the date and changes before restoring. Restore starts a new session and screens need to pair again. Keep a separate backup before restoring onto a working master.
- **Changes only** compares the current library with the original backup or home copy you select as a baseline. With no baseline, existing records with different content appear as conflicts. Review both values, leave a conflict unchecked to keep your local copy, or check it to apply the incoming change. Deletions require selection. If both versions contain useful edits to the same chart, use the displayed text to combine them in the song editor.
- **Home copy for one musician** includes the song library, that musician's profile and role, public notes, and optionally only that musician's private notes. Restore the home copy into the musician’s own RPCS installation and keep the original file. Start a rehearsal, open the join link in a browser on the same computer, select the profile, and rehearse or edit private notes. Use Songs to add charts or optionally combine MIDI chord suggestions with LRCLIB lyrics on the internet-connected computer.

After rehearsing at home, export **Changes only** using the original home file as the baseline. Enable private notes if the changes should include them. Copy the resulting `.rpcs` file to USB, open it in **Review an archive** on the offline master, and apply the chosen changes. For the reverse direction, export on the master, then open the file from USB on the home computer. RPCS checks a SHA-256 checksum for transfer errors. Only import archives received from people you trust, since that checksum does not authenticate the sender.

To share archives over the internet, create a private GitHub repository with an initial commit. Give access only to the intended recipients. Use a separate private repository per musician when sharing their notes. On an internet-connected home computer, open **Private GitHub transfer**, enter `owner/repository`, and use a fine-grained GitHub token limited to that repository. Give it **Contents: read** to list or download files and **Contents: read and write** if it needs to upload. Select the local `.rpcs` file in **Review an archive** before uploading it. Downloads remain files for USB or local review. Uploads create new files so existing remote archives stay available. See [GitHub's repository contents permissions](https://docs.github.com/en/rest/repos/contents?apiVersion=2022-11-28).

RPCS checks that the repository is private before transferring, and uses the token only for the requested operation. Closing the private transfer panel clears the token from the page. Revoke the token and remove the user's repository access to disable future remote access. Archives are readable files. Review who can access the repository and keep existing copies private.

### Wi-Fi interruptions

Keep the musician screen open. While it reconnects, it retains the current chart and offers **Offline charts** for browsing the cached set list or rehearsal list. The screen resumes following the master when Wi-Fi returns. The additional charts are held in memory while the page is open.

Press `Ctrl+C` in the terminal to stop the server.

The displayed development version is read from `VERSION`. Add dated release entries to `CHANGELOG.md` and matching Danish entries to `CHANGELOG.da.md`. Create a GitHub Release when publishing a version.

## Preparing charts at home

On the master computer, open **Songs → Import → LRCLIB search**. Enter an artist, a song title or both, select **Search**, choose a recording and review the preview. Select **Open in Song source**, edit the draft and click **Save song**. For chord suggestions, first use **Import → Song file** with a .mid or .midi file and leave **Use chords from the current MIDI draft** checked. Check the timing and key before saving.

For several songs, choose **Import → LRCLIB song list** in Songs or Rehearsal. Paste one title per line, for example `1. Example - Em (pause before chorus)`. Select **Fetch songs**. RPCS searches titles in order and keeps the key and parenthesized note locally as ChordPro directives. The key labels the draft without transposing it. Choose a recording and edit its text before **Save song and continue**. **Next song** skips a draft. Stop the search to retry a title with different spelling, then resume the list. Drafts remain available until you edit the list or reload the page. Saving creates a new library song and leaves existing songs and setlists alone.

Only an explicit search sends the title and artist to LRCLIB. MIDI stays on the computer. Search works in the desktop app or a browser on the master at 127.0.0.1. Offline file import, saved charts and musician screens work without the service.

### Separate home computer or custom catalogs

Run `py -3 prepare.py` on Windows or `python3 prepare.py` on Linux or macOS from the source folder with Tk installed. This separate tool needs internet only for searches.

1. Enter a title and/or artist. Leave the catalog blank for [LRCLIB lyrics](https://lrclib.net/docs), or enter the HTTPS address of a band-approved JSON chart catalog. Search downloads the catalog (up to 8 MB) and filters by title and artist locally.
2. Select a result and choose **Preview**. For LRCLIB, **Preview lyrics with MIDI** lets you select a local MIDI file. Suggestions are distributed across lines in order. Check chord positions, key, authorship and permissions before export.
3. Edit the draft, choose **Export reviewed ChordPro**, and transfer the .cho file by USB. In Songs on the master, choose **Import → Song file**, review and save.

A catalog is a JSON array with this structure. Author, license and source URL are optional. There is no bundled commercial chart service. Use sources you have permission to use. You can also paste your own chart directly into the draft.

```json
[{"title":"Example","artist":"My band","chordpro":"[C]One [G]two","author":"Band","license":"Band use only","url":"https://example.org/song"}]
```

## Native desktop master (CORE-07)

The first launch opens a maximized window. RPCS remembers the last position, size and maximized state in `window.json` in the desktop data folder. Press **F11** to toggle fullscreen or **Escape** to exit it. Closing in fullscreen restores the previous window layout on the next launch.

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

On startup the kiosk looks for RPCS via UDP broadcast on port 39843 and falls back to 10.42.0.1:8000. Re-run the slave setup to install discovery on older kiosks. Under **Connect**, match the six-character screen code, name it, select a member and choose **Assign**. Use **Revoke** to remove access. Pairing is independent of PIN sessions and stored per browser profile, screen address and master origin. Clearing browser storage or changing the master IP requires pairing again.

## Privacy boundary

Use trusted, isolated Wi-Fi. RPCS uses local HTTP. The shared PIN lets any holder choose any configured profile. Private notes are filtered by profile, and the leader can manage saved notes. This is not individual identity verification. Keep the PIN and QR code within the band.

Leader controls are available on the master via 127.0.0.1. For a remote leader, set RPCS_ADMIN_PASSWORD before startup and sign in as admin. The Pi master setup generates a password in /etc/rpcs-admin.env, readable locally with `sudo cat /etc/rpcs-admin.env`. Keep that password separate from the session PIN.

## License

RPCS is licensed under the MIT License. You may use, modify, and redistribute it, including commercially, subject to the attribution and warranty terms in [LICENSE](LICENSE).

### Web chord charts

On the master, open **Songs → Import → Web chord chart**. Search Chordie by title or artist, choose a result or view alternate versions, enter a direct Chordie chart or GitHub Raw URL, or paste authorized chart text. For plain text, enter a song title if the file lacks a title directive. Use spaces to align chord names over lyrics. Keep credits and per-song licenses intact. Check permission for your particular performance or distribution.

Leave the tempo blank to keep the chart's BPM, type a replacement or tap along. Choose **Preview in Songs**, check the ChordPro draft and click **Save song**. A saved chart includes the source metadata and works offline with the usual USB backup and transfer tools. Search and downloads require internet. Pasting works locally. Supported web pages provide the raw ChordPro view from Chordie. Redirects and lyrics-only files are unsupported.

[OpenEWLD](https://github.com/00sapo/OpenEWLD) would require a separate MusicXML conversion and individual chart checks. [Open Chord Charts](https://github.com/open-chord-charts/web-api) publishes API code, but a usable catalog and redistribution permissions have not been verified. Neither is enabled. Audio beat estimation with [librosa](https://librosa.org/doc/main/generated/librosa.beat.beat_track.html) would add audio decoding and scientific computing dependencies and require confirmation of half/double-time estimates. This version uses manual tempo or tap tempo.


### OpenSong and Nashville numbers

Choose **Songs → Import → Import file** to select one or several ChordPro, OnSong, MIDI or OpenSong files, including extensionless OpenSong files and exports from OpenChords. Review or edit each ChordPro draft and save it individually. Charts with explicit presentation order follow that order; duplicates are rejected by the normal song library.

In **Settings → Default settings**, choose a chord display for the master and a default for musicians. Roles and individual members can override the default. Each musician can also choose Full chords, Root note or Nashville numbers in their own Display settings, or follow the selected profile. The local choice is remembered on the device. Nashville numbers are calculated from each active key directive. Minor keys use their relative major (Am is 6m in C major). Chords with missing or unsupported key information stay visible in their original form. The song source remains editable and is never rewritten by these display choices.

Use **Paste song** to convert copied chord sheets into ChordPro, preview the chart and review ambiguous chord placements. The web importer can open Ultimate Guitar's normal search in your browser. Import charts you have permission to use through Paste song or the file picker. An authorized direct Ultimate Guitar retrieval integration has not been identified.
