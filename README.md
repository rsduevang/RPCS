# Raspberry Pi Concert System

A local-first song and set-list system for rehearsals and gigs. One master controls the current song; each musician's screen follows it and can show private, instrument-specific notes.

Track feature requests and delivery versions in [GitHub Issues](https://github.com/rsduevang/RPCS/issues) and [Milestones](https://github.com/rsduevang/RPCS/milestones).

## First-version behavior

- The master selects a set list and advances or returns to a song.
- Every connected slave screen changes to the same song in real time.
- Songs are stored as ChordPro files, with a browser-based form to add a song by pasting ChordPro text or editing a new entry.
- Each musician has a profile (for example, `Bass`, `Drums`, `Lead vocal`) and a screen identity.
- A musician can save notes for a song under their own profile. Those notes are sent only to that musician's screen; other slaves never receive them.
- Song charts and set lists live on the master and are backed up as ordinary files.
- The system works on a private local Wi-Fi network without internet access.

## Suggested layout

```text
Master Pi
  Web app + song library + set lists + musician profiles
  Local Wi-Fi access point (or a dedicated travel router)
  Master control page
       | local Wi-Fi
       +-- Slave Pi + display: /screen/bass
       +-- Slave Pi + display: /screen/drums
       +-- Slave Pi + display: /screen/vocals
```

The master is the source of truth for the active set and current song. Slaves reconnect to it after Wi-Fi interruptions and receive the current state when they return.

## ChordPro and notes

ChordPro files hold shared song material, such as title, artist, key, and lyrics with chords. Personal notes are stored separately, keyed by song and musician profile, so one musician's cues never become part of the shared chart. For example, bass notes might say `hold root through second chorus`, while the vocalist has a harmony cue at the same point.

The add-song flow should accept pasted ChordPro text, let the user preview the rendered chart, and save it into the library. It should also support editing an existing song and organizing songs into set lists. Notes should be editable from the musician's own screen, with a master-side option for initial profile setup and recovery.

## Screen and control model

- `/control`: set-list selection, song selection, previous/next, and song management.
- `/screen/<screen-id>`: fullscreen chart for a registered musician profile, with that profile's notes.
- Shared song changes are broadcast to all screens. Personal note edits are scoped to one musician profile and delivered only to its registered screen.
- A screen identity is paired once on each slave (for example, `bass-pi` maps to the `Bass` profile) using a per-screen token, then the display can start directly in fullscreen mode.

## Initial implementation choices

- Local web application, usable from a phone, tablet, or Pi-connected display browser.
- ChordPro text files for portable song content; separate small database for set lists, screen/profile mapping, and private notes.
- Real-time updates over a persistent local connection, with a normal refresh/reconnect path if that connection drops.
- Prefer Raspberry Pi Zero 2 W for new slaves; the original Zero W can render simple charts but has less processing headroom.

## Run the first song-library version

The app uses Python 3.9 or newer's standard library and does not need internet access or third-party packages. On Windows, open PowerShell in the project folder; on macOS or Linux, open a terminal there.

```bash
# Windows
py -3 app.py

# macOS or Linux
python3 app.py
```

For a laptop-only tryout, open `http://127.0.0.1:8000` in your browser. To try it from another device on the same trusted Wi-Fi network, open `http://<laptop-address>:8000` instead. The server stores ChordPro files in `data/songs/`; `data/` is excluded from Git so song files are not pushed with the application code. Set `RPCS_HOST`, `RPCS_PORT`, or `RPCS_DATA_DIR` to override the defaults.

To check the main flow, select **New song**, paste this sample, preview it, and save it:

```text
{title: Test Song}
{artist: Test Artist}
{key: C}

[C]Hello [G]world
```

Search for “Test Song” in the library, open it again, and confirm the chart is still there. Press `Ctrl+C` in the terminal to stop the server.

This first version has no login or pairing yet. Run it only on a trusted private network until musician profiles and screen pairing are implemented.

## Privacy boundary

Notes are private to the musician profile in the app's display and delivery logic: a screen token is bound to one profile, and the server returns only that profile's notes to that screen. This is privacy within the band's local system, not end-to-end encryption or protection from someone with physical/admin access to the master. The system is intended for a trusted, isolated band network; it is not an internet-hosted multi-tenant service. The master should require a local admin PIN before editing shared songs, set lists, or profiles. A musician should be able to edit only their own notes from their assigned screen.
