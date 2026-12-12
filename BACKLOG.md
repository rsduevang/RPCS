# RPCS Feature Backlog

This is the working feature list for the Raspberry Pi Concert System. Add new ideas under **Proposed**; once agreed, move them into a phase and write down what “done” means. Keep song content in ChordPro and musician-specific notes separate from shared charts.

## Working agreement

- **Proposed** means an idea is captured, not yet scheduled.
- **Planned** means it is accepted for a phase.
- **In progress** and **Done** show implementation status.
- Add new requirements with a short description, priority, and acceptance criteria when known.
- Keep scope small: finish and review one feature before starting the next.

## Phase 1 — Core system

| ID | Feature | Priority | Status | Acceptance criteria |
|---|---|---:|---|---|
| CORE-01 | Add and edit songs in ChordPro | High | Planned | Add by pasting or editing ChordPro; validate and preview the chart; save and reopen it. |
| CORE-02 | Song library and search | High | Planned | Browse and find songs by title or artist; open a song for editing. |
| CORE-03 | Set lists and master controls | High | Planned | Create/reorder a set list; select a song; advance and go back; all connected screens update. |
| CORE-04 | Musician profiles and screen pairing | High | Planned | Pair each slave screen to one musician profile and restore its pairing after restart. |
| CORE-05 | Private per-musician notes | High | Planned | Edit notes for a song from a musician screen; only that paired screen receives and displays those notes. |
| CORE-06 | Readable slave display | High | Planned | Show the current ChordPro chart fullscreen on a Pi-connected display and follow master song changes. |
| CORE-07 | Wi-Fi reconnect and offline resilience | High | Planned | After a temporary connection loss, a screen reconnects and shows the current song and its own notes. |

## Phase 2 — Rehearsal and stage workflow

| ID | Feature | Priority | Status | Acceptance criteria |
|---|---|---:|---|---|
| STAGE-01 | Song-section navigation | Medium | Proposed | Jump to marked sections such as intro, verse, chorus, bridge, and ending. |
| STAGE-02 | Per-song performance cues | Medium | Proposed | Store and display cues such as count-in, tempo, tuning, capo, ending, and who starts. |
| STAGE-03 | Transpose charts | Medium | Proposed | Change the displayed key without altering the saved original ChordPro chart; support a per-screen or whole-band choice. |
| STAGE-04 | Next-song preview | Medium | Proposed | Show the next set-list song on the control screen and optionally on slave screens. |
| STAGE-05 | Footswitch support | Medium | Proposed | Advance or return songs with a supported footswitch, with accidental presses handled safely. |
| STAGE-06 | Practice mode | Medium | Proposed | Rehearse a song or section outside the live set-list order; optionally loop a section. |

## Phase 3 — Personalization and maintenance

| ID | Feature | Priority | Status | Acceptance criteria |
|---|---|---:|---|---|
| UX-01 | Per-screen display settings | Medium | Proposed | Each musician can set font size, brightness where supported, and note placement. |
| UX-02 | Dark mode | Medium | Proposed | Provide a low-glare dark theme suitable for stage use. |
| DATA-01 | Export and restore | Medium | Proposed | Export and restore songs, set lists, profiles, and private notes from a backup. |
| DATA-02 | Local chart cache | Medium | Proposed | Slaves retain the current and set-list charts during a Wi-Fi interruption and resync on reconnect. |

## Proposed

Add new feature requests here using this template:

```text
- [ ] REQ-XX — Short feature name (priority: High/Medium/Low)
  - Need: What should the system let someone do?
  - Acceptance: How will we know it works?
  - Status: Proposed
```
