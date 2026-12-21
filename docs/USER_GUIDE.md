# RPCS user guide

[Back to README](../README.md) · [Releases](https://github.com/rsduevang/RPCS/releases/latest)

## Installing the master

Get a native installer from GitHub Releases. Windows uses the WebView2 runtime, macOS uses the system WebKit view, and Linux uses Qt and requires a graphical session. Install dependencies before taking a device offline. Unsigned macOS builds may require opening RPCS from Finder with **Open** the first time.

For a native development launch, use the commands below.

**Windows**

```powershell
py -3 -m pip install -r requirements-desktop.txt
py -3 desktop.py
```

**Linux or macOS**

```bash
python3 -m pip install -r requirements-desktop.txt
python3 desktop.py
```

The native app opens maximized on first launch, remembers its window layout and supports **F11** for fullscreen and **Escape** to exit fullscreen. Allow RPCS through the operating system firewall when musician devices need to connect.

The desktop user data is separate from the installed program.

| System | Data directory |
|---|---|
| Windows | `%LOCALAPPDATA%\RPCS` |
| macOS | `~/Library/Application Support/RPCS` |
| Linux | `$XDG_DATA_HOME/rpcs` or `~/.local/share/rpcs` |

The source server uses `data/songs/` by default. Override the defaults using `RPCS_HOST`, `RPCS_PORT` and `RPCS_DATA_DIR`. The desktop launcher copies a legacy source data folder only when its destination is empty. Source data is ignored by Git.

RPCS checks for public releases in the background when starting on the master computer. You can turn this off under **Settings → Application updates → Check for updates at startup** and check manually whenever you are online. A new release is offered in preparation workspaces, after leaving Live or Rehearsal.

Approve **Update now** to download the installer and verify its SHA-256 digest. The installed desktop app then closes and starts the platform installation process. Windows may show an administrator prompt. On macOS, automatic replacement requires write access to the installed RPCS app's parent directory; a previous app bundle is retained as a rollback copy. Linux uses the system package installer through its graphical administrator prompt when available. The program opens again after the update attempt. Downloads can be cancelled before installation starts.

If automatic installation is unavailable, use **Open installer download**. Source and Raspberry Pi master installations can download the archive for manual or USB transfer after stopping RPCS. Back up the data before applying a source update. The optional GitHub token is available if repository access is restricted. An unavailable internet connection does not prevent normal RPCS startup or performance.

## Connect the band

Set up musicians, roles and the band name under **Settings**. In **Connect**, enable joining and share the join link or QR code, which includes the PIN. Musicians select their configured profile. Choose **Stop joining** to end PIN sessions. Hover over the connected count to see names and roles.

Dedicated musician displays can open `/screen/<screen-id>`. Under **Connect**, match the displayed pairing code, select a profile and assign the device. Pairing is independent of PIN sessions. Clear or revoke pairing if the device changes hands.

The master and musicians use local HTTP on a trusted isolated Wi-Fi network. Keep the PIN and QR code within the band. Anyone holding the shared PIN can choose a configured profile, so it is important to protect access. Private notes are scoped by profile, and the band leader can manage stored notes.

Master controls are available on localhost. To sign in as a remote administrator, set `RPCS_ADMIN_PASSWORD` before startup. The Pi setup script generates a password in `/etc/rpcs-admin.env`. Keep it separate from the joining PIN.

## Songs and imports

Open **Songs → Import** to add material.

- **Import file** accepts one or several ChordPro, OnSong, MIDI, OpenSong, OpenChords, Moises PDF or MusicXML song files. OpenSong XML files can be extensionless. Review each draft and save it into the library.
- **Paste song** converts chord rows, inline chords and headings into ChordPro. Review placement warnings and edit the chart before saving.
- **Web chord chart** searches Chordie by artist or title and offers alternate chart versions, direct Chordie and GitHub Raw links, and a browser link to Ultimate Guitar. Use Paste song or Import file for material you have permission to reproduce. Direct automated Ultimate Guitar retrieval is not implemented.
- **LRCLIB lyrics** searches for lyrics for one song or a list. A list can include keys and notes, such as `1. Example - Em (pause before chorus)`. When importing MIDI first, you can combine lyric search results with the current MIDI chord suggestions.
- **Demo song** opens an original sample chart for exploring section jumps, cues and display settings.

MIDI accepts Standard MIDI format 0 and 1 files up to 16 MB. Check estimated chords and lyric timing by ear. The MIDI details show tempo, meter, tracks and sample note timing. Online searches need internet, while file imports, paste conversion and saved charts work offline. Imports create new drafts and require an explicit save. Duplicates are rejected by the normal library.

For Moises, export a selectable-text chord PDF to include lyrics and section headings, or an uncompressed MusicXML chord chart to include measures and any encoded key, BPM and meter. Both files can be up to 16 MB. Review any placement warnings. A PDF without a recorded tempo leaves the BPM unset, and a MusicXML export without lyrics produces a chord-only chart.

## Personal workspace and sharing

In **Settings → My profile**, select an existing musician or create your own profile. Your computer keeps its own offline library, setlists and rehearsal notes. A home-copy archive restores the original band member identity on another device. The individual profile controls the chord format and defaults to your own notes when adding a cue.

To join another host, enter its local join link in **Connect → Join another RPCS master**. Confirm your matching band profile and PIN. Matching local notes appear alongside the host's authorized chart. Select **Leave and review song and notes for my library** to compare and import the original chart and host notes. Existing arrangements are identified as conflicts, and you can keep your local version. Return to your library when finished.

In **Settings → Application updates → Backup and USB transfer**, select songs or setlists under **Share songs and setlists**. Setlists include their songs automatically. Save a portable RPCS file or create a ten-minute Wi-Fi link. The recipient uses **Review shared songs** (or opens the portable archive) to review and choose changes. Public notes are included. Your own private notes require explicit consent. Anyone with the sharing link can retrieve that selected archive until it expires or is cancelled.

## BeatBuddy MIDI

1. Connect the BeatBuddy MIDI input to a wired MIDI interface, or attach a compatible Bluetooth LE MIDI adapter to the pedal's MIDI in/out connections. For a Yamaha MD-BT01, confirm the MIDI OUT connection supplies the required power and use the correct BeatBuddy MIDI breakout cable for your model.
2. In **Connect → BeatBuddy MIDI**, check **Use BeatBuddy** to reveal the connection settings. Select wired/system MIDI or Bluetooth LE MIDI, find the device, choose the pedal model and matching MIDI IN channel, and enable MIDI. Allow Bluetooth access if prompted. For wired feedback, connect the pedal MIDI OUT and choose the corresponding feedback input. The BLE path subscribes to MIDI notifications. Enable relevant feedback messages on the pedal. Uncheck Use BeatBuddy to disconnect and hide the setup and performance controls.
3. Open a song's **Performance cues** and enter its folder/song position, such as `3/4` for folder 3, song 4. Apply to the draft and save. Enable automatic mapping in Connect if desired. Mapped song selection sends bank and program changes only when the chart changes while the pedal is stopped. You can explicitly select a song in Live or Rehearsal.
4. Use **Start drums**, **Stop drums** (outro), **Fill**, or **Next part**. The status shows a transmitted command and actual confirmation when matching MIDI feedback is received. The test command sends a MIDI active-sensing message without initiating drum playback. The Retry button resends the last command deliberately. On disconnection, reconnect and choose the command to send.

The software uses the original BeatBuddy MIDI command table and the corresponding BeatBuddy 2 controls. Wired and BLE paths have simulated-message tests, and physical BeatBuddy and MD-BT01 verification is pending. Actual device feedback depends on its MIDI OUT settings and the command. The master has no internet dependency during MIDI use. For source installations, use Python 3.12 with `python-rtmidi` and `bleak` installed for wired and Bluetooth MIDI, respectively. Raspberry Pi source installations may require ALSA development packages for RtMidi and BlueZ for BLE, and a wired USB MIDI interface is a fallback if BLE discovery or pairing fails.

MIDI references: [BeatBuddy MIDI controls](https://forum.singularsound.com/uploads/short-url/eNqoutx8xwWlF4Sdl47NUvLnv5.pdf), [Yamaha MD-BT01](https://usa.yamaha.com/musical-instruments/keyboards/products/accessories/md-bt01/).

## Count-in settings

Under **Settings → Default settings**, choose count-up (1, 2, 3, 4) or count-down (4, 3, 2, 1). The optional preparation delay (0–60 seconds) begins when Start is pressed for a song with a count-in. The master and connected musician screens display the preparation time, then the beat count, followed by the normal song timer and scrolling.

The song editor stores standard ChordPro text. Select lyrics and right-click to wrap a section or choose **Apply to all matches**. The searchable **All ChordPro tags** menu contains the official directive catalogue and custom tags. RPCS preserves formatter directives that it does not render itself.

Set the tempo directly in the **Tempo (BPM)** field in Song source and save the song. Use **Performance cues** to set count-in, tempo, tuning, capo, starting member and ending. Transpose the source with the plus/minus controls and save when ready. Live transposition changes the currently displayed chart for the performance.

## Rehearsal, Live and display preferences

Build and reorder set lists in **Setlists**. In **Rehearsal**, the band can play through songs and add private or shared notes to lyric lines, section headings and gaps. Notes are saved separately from the chart. The leader can add notes for one musician or everyone and edit or delete them.

Enter **Live** for a focused song chart, set list and performance controls. Navigate previous/next, reorder the list, jump to a section or queue a crowd request from the library. Connected screens follow the master. Press **Esc** or select the compact Exit Live shortcut to return to the previous workspace.

### Autoscroll and tempo

In **Live** and **Rehearsal**, the green BPM dot begins pulsing when a song is selected. The tempo comes from its ChordPro `{tempo: 108}` directive or defaults to 120 BPM. Editing the BPM field saves the tempo to the song. The pulse is independent of autoscroll.

Set **Count-in** to a number of beats, for example 4, in **Songs → Performance cues** and save the song. When starting from the beginning, RPCS displays 4, 3, 2, 1 at the song's tempo on the master and connected screens. The elapsed timer and chart scrolling start after the countdown. Space pauses or resumes the count-in and holding Enter resets it.

Set **Base scroll speed** under **Settings → Default settings**. The default 0.2 multiplied by a song at 108 BPM scrolls at 21.6 pixels per second. Adjust this setting for your band's charts.

| Key | Action |
|---|---|
| Enter | Start / Stop |
| Space | Pause / Resume |
| Hold Enter | Reset scrolling and timer |
| Up / Down | Previous / Next song |
| Esc | Exit Live |

These transport shortcuts operate in Live and Rehearsal when you are outside editing fields and dialogs. Each musician can override the base speed and indicator or disable autoscroll in their display settings. Manual scrolling remains available. If Wi-Fi is interrupted, automatic movement pauses until connection returns.

Under **Settings**, choose the default musician display, master display, role offsets and musician overrides. Each screen can independently follow its profile or select:

- Full chords
- Root notes (minor markers retained, slash bass note shown)
- Nashville numbers
- Full chords + Nashville numbers
- Root notes + Nashville numbers

Nashville numbers follow the current key. Minor keys use their relative major, so Am is 6m in C major. Unrecognized chords remain visible. Chord display choices never rewrite the saved source. Screen settings include font size, line spacing and lighting. Dedicated screens also support stacked or inline chords. The app supports English and Danish.

Lighting can be **Auto**, **Stage dark** or **Bright room**. Auto uses the IIO ambient-light sensor or a value file configured with `RPCS_LIGHT_SENSOR_PATH`. The bright-room threshold is configurable through `RPCS_BRIGHT_LUX_THRESHOLD`, defaulting to 100 lux. When no sensor is available, Auto uses Stage dark.

For keyboard-style USB or Bluetooth footswitches, choose the key pair under **Connect → Footswitch**. Page Up and Page Down are the defaults. Arm the pedal in Live or Rehearsal, and keep the master window focused. Changing workspace or reloading disarms it.

During Wi-Fi interruptions, musician screens retain the current chart and may browse cached charts in the active set or rehearsal list. They resume following the master when Wi-Fi returns. The additional charts are held in memory while the page is open.

## Backups and home rehearsal

Use **Settings → Application updates → Backup and USB transfer** to save an archive as a local `.rpcs` file.

| Archive | Purpose |
|---|---|
| Full backup | Songs, setlists, profiles and settings. Optionally include private notes. |
| Changes only | Compare current data with a selected original backup or home copy. |
| Home copy for one musician | Library, selected profile and role, shared notes and optional private notes for that member. |

For home rehearsal, restore a home copy into the musician's own installation, keep the original archive and join a local rehearsal session. When ready, export Changes only using the original as baseline. Review and apply the desired changes on the master through **Review an archive**. Conflicting records and deletions require deliberate selection.

A full restore replaces the selected computer's band library and starts a new session. Screens will need to pair again. Keep a backup before restoring onto a working master. Archives are readable files, so store copies containing private notes securely. RPCS checks the archive's integrity with SHA-256, which does not authenticate the sender.

For online sharing, create a private GitHub repository and use **Private GitHub transfer** with a token scoped to that repository. Give it Contents read permission for downloading or read/write for uploading. RPCS verifies repository privacy and uses the token only for the requested operation. Closing the panel clears the token. Use repositories you trust and grant access only to the intended recipients.

## Raspberry Pi Wi-Fi and kiosk setup

Install Python dependencies from [requirements.txt](../requirements.txt) and prepare Chromium and NetworkManager before taking the Pi offline. RPCS does not need the desktop GUI dependencies on a Pi running the browser master.

On the master Pi, from the RPCS source folder, run:

```bash
sudo bash scripts/setup-master-ap.sh
```

Enter the Wi-Fi network name and password. The script configures a WPA2 access point and starts the master at boot. Its fixed local address is `10.42.0.1`.

On each musician Pi, run the slave setup script with its own screen ID:

```bash
sudo bash scripts/setup-slave.sh bass
```

Enter the same Wi-Fi credentials. NetworkManager reconnects automatically and Chromium opens the kiosk when installed. Otherwise, open [http://10.42.0.1:8000/screen/bass](http://10.42.0.1:8000/screen/bass) manually. Kiosks look for the master via local UDP discovery (port 39843) and fall back to the fixed IP. Assign the screen under **Connect**.

Raspberry Pi Zero 2 W is recommended for new low-cost musician screens. Full-size Pi models and the original Zero W can also run browser-based displays, subject to available processing power.

## Development and custom catalogs

The optional home preparation tool (`prepare.py`, with Tk installed) can search LRCLIB or a band-approved HTTPS JSON catalog. Preview results, review lyrics and chord suggestions, then export ChordPro to the master.

A custom catalog is a JSON array with title, artist and ChordPro fields. Optional author, license and URL fields preserve credits.

```json
[
  {
    "title": "Example song",
    "artist": "My band",
    "chordpro": "[C]One [G]two",
    "author": "Band",
    "license": "Band use only"
  }
]
```

Run automated tests from the project directory:

```bash
python -m unittest discover -s tests
```

Version history lives in [CHANGELOG.md](../CHANGELOG.md) and [CHANGELOG.da.md](../CHANGELOG.da.md), with the active version in `VERSION`. Tagged releases trigger native installer builds on GitHub Actions. Feature requests and planned work live in [GitHub Issues](https://github.com/rsduevang/RPCS/issues) and [Milestones](https://github.com/rsduevang/RPCS/milestones).
