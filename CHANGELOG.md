# Changelog

All notable changes to RPCS - Rehearsal, Performance & Chord System are recorded here. Published versions are also tagged and documented with GitHub Releases. This file is served locally so it remains available on the band's Wi-Fi without internet access.

## [0.8.4] - Unreleased

### Added
- A local Python launcher opens the desktop library in a browser. Mac startup logs now record each launch stage. Automated checks exercise fresh and existing libraries in both the build and the DMG copy.

## [0.8.3] - 2026-12-21

### Fixed
- The Live Now playing area keeps a fixed height as songs change. Previous and Next remain equal-width across the left column and the active set and setlist remain in the same position, including when artist or key metadata is missing.

## [0.8.2] - 2026-12-21

### Fixed
- BeatBuddy is optional. The persistent Use BeatBuddy checkbox under Connect reveals its connection settings. Turning it off disconnects MIDI and hides the setup and performance controls. Live and Rehearsal show playback controls only while MIDI is connected.

## [0.8.1] - 2026-12-21

### Changed
- Live and Rehearsal now group song navigation, playback, transposition, footswitch and BeatBuddy controls in the left column. The right column reserves more space for the song, with BPM and elapsed time above the chart.

## [0.8.0] - 2026-12-21

### Added
- My profile provides an independent local musician workspace. Join another master from Connect, retain your own private notes, and review session charts and notes before adding them to your library.
- Share selected songs, arrangements and setlists by file or a time-limited local Wi-Fi link. Choose whether to include your own private notes and review conflicts on the receiving computer.
- BeatBuddy MIDI controls for wired and Bluetooth LE MIDI interfaces. Set folder/song numbers in Performance cues, choose the MIDI interface in Connect, and control the pedal in Live and Rehearsal. View transmitted commands, actual MIDI feedback when available and retry explicitly. Real-pedal and Yamaha MD-BT01 verification is pending.
- Count-in now defaults to ascending beats, with a descending option and an adjustable preparation delay in Settings.

## [0.7.0] - 2026-12-21

### Added
- Import Moises chord-chart PDFs directly from the Import file menu. RPCS preserves lyrics, chords, section headings and key in an editable ChordPro draft and flags uncertain chord placement.
- Import MusicXML chord charts with the recorded key, BPM, time signature and chord measures. Both file formats work offline and support batch review before saving.

## [0.6.3] - 2026-12-21

### Fixed
- Rehearsal semitone and reset controls apply to the selected rehearsal song and update the chart immediately. The current key and semitone offset are scoped to the correct workspace, and connected musician charts follow the temporary transposition.

## [0.6.2] - 2026-12-20

### Fixed
- Update availability and other hidden action buttons now respect their visibility state. The Update available indicator appears only when a newer public release has been detected.
- The song editor has a dedicated editable BPM field that updates the ChordPro draft. The rehearsal tempo field is visibly editable and saves the tempo to the song.

### Added
- A numeric count-in cue displays large countdown numbers on the master and connected musician charts at the song's BPM before autoscroll starts.

## [0.6.1] - 2026-12-20

### Added
- Optional automatic startup checks for newer public releases, with an update prompt in preparation workspaces and a persistent toggle under Application updates.
- Native update approval, download progress, cancellation and SHA-256 verification before handing the installer to Windows, macOS or Linux. Manual downloads remain available when automatic installation is unsupported.
- Release notes in English and Danish in the update dialog for bilingual releases.

## [0.6.0] - 2026-12-20

### Added
- Timer-based autoscroll in Live and Rehearsal. The base speed defaults to 0.2 in Settings and is multiplied by the song's BPM to determine pixels per second.
- An automatic green beat pulse, editable song tempo, elapsed timer and playback controls on the master. Musician screens follow the playback clock, with independent scroll speed, autoscroll and BPM indicator preferences.
- Keyboard controls in Live and Rehearsal. Enter starts or stops, Space pauses or resumes, holding Enter resets, and Up/Down navigate songs.

### Changed
- The Live header is removed to provide more chart space. Escape returns to the previous workspace.
- MIDI imports retain their initial tempo in the ChordPro source.

## [0.5.7] - 2026-12-19

### Fixed
- Backup and USB transfer is now available inside Application updates. Settings displays only the selected panel.

## [0.5.6] - 2026-12-19

### Added
- Search all documented ChordPro directives in the source editor right-click menu, with section wrapping, alias lookup and custom tag insertion.
- A reorganized Import menu with one file picker for every supported format, mixed-file review, and one LRCLIB entry for single-song and song-list searches.
- Paste chord sheets into an editable ChordPro draft with section detection, chord placement and review warnings. Open Ultimate Guitar in the browser to find authorized charts.

### Fixed
- The native updater and other explicit HTTPS requests load the bundled public CA certificate store alongside trusted system roots, retaining certificate and hostname verification.
- Native desktop backup export opens a Save dialog for full backups, home copies and changes archives.
- Nashville numbers can be displayed next to full chords or root notes, with independent choices on the master and musician screens.

## [0.5.5] - 2026-12-18

### Fixed
- The Windows native updater explicitly loads trusted system root certificates. Public RPCS releases can be checked without a GitHub account or access token.

## [0.5.4] - 2026-12-18

### Added
- Search Chordie by title or artist, select an arrangement and preview its raw ChordPro chart. Import one or more OpenSong XML files or collections exported by OpenChords.
- Select Nashville numbers for the master, roles or musician profiles. Each connected screen can follow its profile or select an independent local format. Minor keys use the relative major.

### Changed
- Use the workspace navigation bar to open Live and other sections. Live has an Exit Live button, and the updates and backup panels have consistent controls.

## [0.5.3] - 2026-12-18

### Changed
- Web chord chart import supports GitHub Raw and pasted charts. Open Filk search and downloads have been removed.

## [0.5.2] - 2026-12-16

### Added
- Import authorized web chord charts from Open Filk, GitHub Raw or pasted text. Review the draft, keep the supplied BPM or tap in a tempo before saving.

### Changed
- Switch preparation views with one click. Songs, Setlists and Rehearsal have larger controls and responsive layouts.
- Live shows the set list beside the chart and groups secondary performance controls. Search the local catalog to queue a crowd request immediately after the current song.

## [0.5.1] - 2026-12-16

### Fixed
- Danish covers the workspace, musician controls, prompts and status messages. Chart source and personal notes keep their original wording.
- What's new uses a complete Danish release history when Danish is selected.
- The update panel links to the signed-in GitHub releases page and accepts a read-only token for checks against the private repository. Desktop checks link to the matching installer when one is available.

## [0.5.0] - 2026-12-15

### Added
- Settings can save a full backup, create a musician’s home copy, or export changes against an original archive. Review conflicts and choose what to apply before importing by USB.
- On the home computer, upload or download archives manually through a private GitHub repository. Live and Rehearsal continue to operate on the local network.
- Connected displays keep the current chart and active list in memory during Wi-Fi interruptions. They can look through cached charts and resume following the leader when Wi-Fi reconnects.
- Stage dark and Bright room now theme the master, chart previews, and musician controls as well as the chart. Musicians can override the leader’s lighting on their own display.
- The original sample song demonstrates performance cues, section jumps and role displays. Open it again as a draft from Import → Demo song and use the English or Danish guide to try display preferences and notes.

### Fixed
- Musician display preview renders the selected role directly from the song draft. Root note mode keeps the minor marker, removes extensions and uses the bass note on slash chords.
- The “What's new” button now uses the selected language on the master, preview and musician screen.

## [0.4.1] - 2026-12-14

### Changed
- The native master starts maximized on first launch. It remembers the window position, size and maximized state between sessions.
- Press F11 to toggle fullscreen or Escape to leave it. Closing in fullscreen preserves the previous window layout.

## [0.4.0] - 2026-12-14

### Changed
- Live and Rehearsal show each song’s position and disable moves past either end of the list. Move earlier and Move later keep the same song on screen.

### Added
- Jump to marked sections or the start of a song in Live and Rehearsal. Connected screens follow the leader.
- Add count-in, tempo, tuning, capo, starting musician and ending cues in Song source. Save the draft to share cues.
- Set up a keyboard-style pedal under Connect → Footswitch, then enable it in Live or Rehearsal. Pedals stop at list boundaries and ignore held or rapid presses.
- New installations include “The Last Bus Home”, an original ChordPro sample with lyrics, chords and band cues. Existing libraries stay unchanged.
- Open Import from Songs or Rehearsal to choose a file, search LRCLIB or fetch a list of titles. Review each recording and save its draft individually, with optional keys and performance notes.
- Search LRCLIB by artist, title or both in Songs on the master computer. Preview a recording, then open the lyrics as an editable draft. Import MIDI first to optionally combine its chord suggestions with the lyrics. Save song remains a separate step.

## [0.3.0] - 2026-12-13

### Added
- Connect phones and computers once by QR or PIN. They follow Live, Rehearsal, Songs and Setlists. Hover over Connected to see the roster.
- Discover the master on local Wi-Fi and assign persistent screens by code in Connect. Revoke or reassign screens there.
- Open Settings from the Mode selector to manage musicians, roles, band name, language, screen lighting and updates. Preview full chords, root notes and instrument transposition in Songs.
- Select text in Songs and right-click to preview repeated ChordPro changes before applying them to the draft.
- Prepare charts at home with prepare.py using an HTTPS ChordPro catalog or LRCLIB lyrics with optional MIDI suggestions. Export a reviewed .cho file for the offline master.
- Add shared or member-specific notes from Chart preview on a saved song. Right-click a line, heading or gap between sections to place a cue.
- Added master controls to transpose the active song by semitones during rehearsal or live performance, with the updated chart and key shared to musician screens while preserving the saved source.
- Added source transposition controls in Songs. They update the ChordPro draft and only change the library when Save song is pressed.
- Added right-click rehearsal-chart note entry for a lyric line or section heading, with a popup to share it with all members or one selected member.
- Completed CORE-07: added a native desktop launcher around the local master, OS-specific persistent data folders, and Windows, macOS, and Linux installer builds through GitHub Actions.
- Completed CORE-05: added private note editing from a musician screen, immediate save without approval, member-token checks for private note delivery, and public leader notes visible to all screens.
- Added musician-screen note tools for creating, editing, and deleting private notes at whole-song or lyric-line locations. Notes stay separate from the shared ChordPro source.

## [0.2.0] - 2026-12-13

### Added
- Added review-first OnSong (`.onsong`) imports, converting song headers, metadata, sections, inline chords, and recognizable chord-over-lyric lines into editable ChordPro drafts.
- Added review-first MIDI and ChordPro file imports. MIDI drafts use embedded lyrics/chords when available, otherwise provide clearly labeled chord estimates and compact source details.
- Added persistent set lists with master controls for song selection, ordering, previous/next, and live updates to musician screens.
- Added a fullscreen musician screen with reconnect status, installed version, and offline changelog.
- Added a searchable song picker with title/artist sorting and A–Z navigation for large libraries.
- Added master lighting controls with ambient-sensor selection and stage-dark fallback, plus per-screen lighting and chart-format preferences.
- Added local recovery for the last selected song and unsaved editor drafts after reload.
- Added offline Raspberry Pi setup scripts for a master-hosted access point, slave auto-connect, and kiosk startup.
- Added connected-screen status to the master.
- Added a blue-accent music logo and responsive layouts.
- Added immediate private musician notes and public leader notes, shown only to the intended musician or all members on rehearsal and musician charts.
- Added song deletion from the Songs workspace, including cleanup from set lists, rehearsal lists, and attached notes.
- Added right-click section tagging for selected song lines, including Chorus, Verse, Bridge, Intro, Outro, and Instrumental sections.

### Changed
- Made the chorus accent line continuous across lyric spacing on master previews and musician screens.
- Showed notes anchored to a whole section directly under that section heading on musician charts.
- Renamed the product to RPCS - Rehearsal, Performance & Chord System; Raspberry Pi remains a supported platform.
- Set the default gap between lyric lines to 10px in rendered master and musician charts; editor source text is unchanged.
- Made the master chart preview dark by default, with an explicit bright-room option.
- Centered chart titles and artist names, and made section labels easier to read.
- Put chords directly above their lyrics and tuned the lyric-line gap to about 10 px.
- Normalize imported MIDI, OnSong, and ChordPro drafts to consistent line endings and spacing; OnSong imports remove per-line blank spacers while keeping section breaks. Each musician screen can save its own font size and line spacing without changing the song source.
- Kept normal master/slave operation independent from internet services; online source lookup remains a home-computer workflow planned for a later version.
