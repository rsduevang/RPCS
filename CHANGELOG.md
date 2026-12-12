# Changelog

All notable RPCS software changes are recorded here. Published versions are also tagged and documented with GitHub Releases. This file is served locally so it remains available on the band's Wi-Fi without internet access.

## [Unreleased] - 2026-12-12

### Added
- Added persistent set lists with master controls for song selection, ordering, previous/next, and a live musician screen that follows the master locally.
- Added the installed version and offline changelog to the actual musician screen.
- Added per-screen chart-format and lighting preferences, a dark master chart preview, and master lighting broadcast with an ambient-sensor fallback.
- The master editor now restores the last selected song or unsaved draft from local browser storage after reload.
- Added offline Raspberry Pi setup scripts for a master-hosted Wi-Fi access point and slave auto-connect/kiosk startup, plus connected-screen status on the master.
- Added review-first MIDI and ChordPro file imports. MIDI imports show a readable chord draft, clearly label estimated chords, and keep source track/timing details in a compact disclosure.
- Added a full-screen preview that shows the selected chart in a slave-style display.
- Added a searchable song picker with title/artist sorting and A–Z navigation for large libraries.
- Added an in-app changelog and version display for the master and slave-style preview.
- Added a master-side lighting selector for stage-dark, bright-room, and automatic slave-preview palettes.
- Added a blue-accent music logo and improved narrow-window layouts.

### Changed
- Centered chart titles and artist names, and made section labels easier to read.
