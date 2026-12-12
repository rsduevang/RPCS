const searchInput = document.querySelector("#search");
const songList = document.querySelector("#song-list");
const songCount = document.querySelector("#song-count");
const libraryMessage = document.querySelector("#library-message");
const browseSongsButton = document.querySelector("#browse-songs");
const importSongButton = document.querySelector("#import-song");
const songFileInput = document.querySelector("#song-file");
const songPickerDialog = document.querySelector("#song-picker-dialog");
const pickerSearchInput = document.querySelector("#picker-search");
const pickerSort = document.querySelector("#picker-sort");
const letterIndex = document.querySelector("#letter-index");
const pickerSongList = document.querySelector("#picker-song-list");
const pickerCount = document.querySelector("#picker-count");
const slavePreviewDialog = document.querySelector("#slave-preview-dialog");
const slaveChartPreview = document.querySelector("#slave-chart-preview");
const changelogDialog = document.querySelector("#changelog-dialog");
const changelogEntries = document.querySelector("#changelog-entries");
const changelogVersion = document.querySelector("#changelog-version");
const appVersionBadge = document.querySelector("#app-version");
const slaveVersionBadge = document.querySelector("#slave-version");
const chordproInput = document.querySelector("#chordpro");
const midiImportDetails = document.querySelector("#midi-import-details");
const midiImportSummary = document.querySelector("#midi-import-summary");
const midiTrackDetails = document.querySelector("#midi-track-details");
const midiNoteDetails = document.querySelector("#midi-note-details");
const activeSetlistSelect = document.querySelector("#active-setlist");
const liveSongSelect = document.querySelector("#live-song-select");
const liveStatus = document.querySelector("#live-status");
const addOpenSongButton = document.querySelector("#add-open-song");
const preview = document.querySelector("#chart-preview");
const previewButton = document.querySelector("#preview-song");
const slaveLightingMode = document.querySelector("#slave-lighting-mode");
const lightingStatus = document.querySelector("#lighting-status");
const newSongButton = document.querySelector("#new-song");
const saveButton = document.querySelector("#save-song");
const saveStatus = document.querySelector("#save-status");
const WORKSPACE_STORAGE_KEY = "rpcs.masterWorkspace";
const validationMessage = document.querySelector("#validation-message");
const workspaceTitle = document.querySelector("#workspace-title");
const metaChips = document.querySelector("#song-meta");

let songs = [];
let activeSongId = null;
let isNewSong = false;
let pickerLetter = "";

function parseMetadata(text) {
  const metadata = { title: "", artist: "", key: "" };
  for (const line of text.split(/\r?\n/)) {
    const match = line.match(/^\s*\{\s*(title|t|artist|key)\s*:\s*([^}]*)\}\s*$/i);
    if (!match) continue;
    const name = match[1].toLowerCase();
    const field = name === "t" ? "title" : name;
    const value = match[2].trim();
    if (value && !metadata[field]) metadata[field] = value;
  }
  return metadata;
}

function setSaveStatus(message, kind = "") {
  saveStatus.textContent = message;
  saveStatus.dataset.kind = kind;
}

function setEditorEnabled(enabled) {
  chordproInput.disabled = !enabled;
  previewButton.disabled = !enabled;
  saveButton.disabled = !enabled;
}

function renderSongList() {
  const query = searchInput.value.trim().toLocaleLowerCase();
  const filtered = songs.filter((song) =>
    `${song.title} ${song.artist} ${song.key}`.toLocaleLowerCase().includes(query),
  );
  songCount.textContent = String(filtered.length);
  songList.replaceChildren();
  const visible = filtered.slice(0, 8);
  libraryMessage.hidden = filtered.length > 0 && filtered.length <= visible.length;
  if (!filtered.length) {
    libraryMessage.textContent = songs.length ? "No songs match that search." : "No songs yet. Add your first ChordPro chart.";
  } else if (filtered.length > visible.length) {
    libraryMessage.hidden = false;
    libraryMessage.textContent = `Showing ${visible.length} of ${filtered.length}. Use Browse library to see every song.`;
  }

  for (const song of visible) {
    const item = document.createElement("li");
    item.className = "song-item";
    const button = document.createElement("button");
    button.className = "song-button";
    button.type = "button";
    button.setAttribute("aria-current", String(song.id === activeSongId));
    const icon = document.createElement("span");
    icon.className = "song-icon";
    icon.setAttribute("aria-hidden", "true");
    icon.textContent = "♫";
    const copy = document.createElement("span");
    copy.className = "song-copy";
    const title = document.createElement("span");
    title.className = "song-title";
    title.textContent = song.title;
    const subtitle = document.createElement("span");
    subtitle.className = "song-subtitle";
    subtitle.textContent = [song.artist, song.key ? `Key ${song.key}` : ""].filter(Boolean).join(" · ") || "ChordPro chart";
    copy.append(title, subtitle);
    button.append(icon, copy);
    button.addEventListener("click", () => openSong(song.id));
    item.append(button);
    songList.append(item);
  }
}

function pickerSortValue(song) {
  return pickerSort.value === "artist" ? (song.artist || song.title) : song.title;
}

function pickerInitial(song) {
  const first = pickerSortValue(song).trim().charAt(0).toLocaleUpperCase();
  return /^[A-Z]$/.test(first) ? first : "#";
}

function makePickerButton(song) {
  const item = document.createElement("li");
  item.className = "picker-song-item";
  const button = document.createElement("button");
  button.type = "button";
  const title = document.createElement("span");
  title.className = "picker-song-title";
  title.textContent = song.title;
  const meta = document.createElement("span");
  meta.className = "picker-song-meta";
  meta.textContent = [song.artist, song.key ? `Key ${song.key}` : ""].filter(Boolean).join(" · ");
  button.append(title, meta);
  button.addEventListener("click", () => {
    songPickerDialog.close();
    openSong(song.id);
  });
  item.append(button);
  return item;
}

function renderSongPicker() {
  const query = pickerSearchInput.value.trim().toLocaleLowerCase();
  const matching = songs.filter((song) => `${song.title} ${song.artist} ${song.key}`.toLocaleLowerCase().includes(query));
  const letters = new Set(matching.map(pickerInitial));
  letterIndex.replaceChildren();

  const choices = ["All", "#", ..."ABCDEFGHIJKLMNOPQRSTUVWXYZ"];
  for (const letter of choices) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = letter;
    button.setAttribute("aria-pressed", String((letter === "All" && !pickerLetter) || letter === pickerLetter));
    button.disabled = letter !== "All" && !letters.has(letter);
    button.addEventListener("click", () => {
      pickerLetter = letter === "All" ? "" : letter;
      renderSongPicker();
    });
    letterIndex.append(button);
  }

  const filtered = matching
    .filter((song) => !pickerLetter || pickerInitial(song) === pickerLetter)
    .sort((a, b) => pickerSortValue(a).localeCompare(pickerSortValue(b), undefined, { sensitivity: "base" }) || a.title.localeCompare(b.title));
  pickerCount.textContent = `${filtered.length} ${filtered.length === 1 ? "song" : "songs"}${pickerLetter ? ` starting with ${pickerLetter}` : ""}`;
  pickerSongList.replaceChildren();
  if (!filtered.length) {
    const empty = document.createElement("li");
    empty.className = "picker-empty";
    empty.textContent = "No songs match. Try a different title, artist, or letter.";
    pickerSongList.append(empty);
    return;
  }
  for (const song of filtered) pickerSongList.append(makePickerButton(song));
}

function openSongPicker() {
  pickerSearchInput.value = searchInput.value;
  pickerLetter = "";
  renderSongPicker();
  songPickerDialog.showModal();
  pickerSearchInput.focus();
}

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || `Request failed (${response.status}).`);
  return result;
}

async function refreshSongs(restore = false) {
  try {
    const result = await requestJson("/api/songs");
    songs = result.songs;
    renderSongList();
    refreshLiveState();
    if (restore) restoreWorkspace();
  } catch (error) {
    libraryMessage.hidden = false;
    libraryMessage.textContent = `Could not load the song library: ${error.message}`;
  }
}

async function openSong(songId) {
  try {
    const song = await requestJson(`/api/songs/${encodeURIComponent(songId)}`);
    activeSongId = song.id;
    isNewSong = false;
    chordproInput.value = song.text;
    workspaceTitle.textContent = song.title;
    validationMessage.textContent = "";
    setSaveStatus("Saved song");
    setEditorEnabled(true);
    renderSongList();
    addOpenSongButton.disabled = false;
    rememberSavedSong(song.id);
    renderPreview(song.text);
  } catch (error) {
    setSaveStatus(error.message, "error");
  }
}

function startNewSong() {
  activeSongId = null;
  isNewSong = true;
  chordproInput.value = "{title: New Song}\n{artist: }\n{key: C}\n\n[C]Add lyrics with [G]chords in brackets.\n";
  workspaceTitle.textContent = "New song";
  validationMessage.textContent = "";
  setSaveStatus("Unsaved changes");
  setEditorEnabled(true);
  renderSongList();
  renderPreview(chordproInput.value);
  rememberDraft();
  chordproInput.focus();
}

function rememberSavedSong(songId) {
  try {
    localStorage.setItem(WORKSPACE_STORAGE_KEY, JSON.stringify({ type: "song", id: songId }));
  } catch { /* Local recovery is optional when browser storage is unavailable. */ }
}

function rememberDraft() {
  try {
    localStorage.setItem(WORKSPACE_STORAGE_KEY, JSON.stringify({ type: "draft", text: chordproInput.value, songId: activeSongId }));
  } catch { /* Local recovery is optional when browser storage is unavailable. */ }
}

function restoreWorkspace() {
  let saved;
  try {
    saved = JSON.parse(localStorage.getItem(WORKSPACE_STORAGE_KEY) || "null");
  } catch { return; }
  if (!saved || typeof saved !== "object") return;
  if (saved.type === "song" && songs.some((song) => song.id === saved.id)) {
    openSong(saved.id);
    return;
  }
  if (saved.type === "draft" && typeof saved.text === "string" && saved.text.length <= 256 * 1024) {
    activeSongId = typeof saved.songId === "string" && songs.some((song) => song.id === saved.songId) ? saved.songId : null;
    isNewSong = !activeSongId;
    chordproInput.value = saved.text;
    const metadata = parseMetadata(saved.text);
    workspaceTitle.textContent = metadata.title || (activeSongId ? "Editing song" : "Unsaved song draft");
    validationMessage.textContent = "Restored unsaved changes from this browser. Save when ready.";
    setSaveStatus("Unsaved changes");
    setEditorEnabled(true);
    addOpenSongButton.disabled = !activeSongId;
    renderSongList();
    renderPreview(saved.text);
    return;
  }
  try { localStorage.removeItem(WORKSPACE_STORAGE_KEY); } catch { /* Ignore unavailable storage. */ }
}

function addPair(line, chord, lyric) {
  const pair = document.createElement("span");
  pair.className = "chart-pair";
  const chordNode = document.createElement("span");
  chordNode.className = "chart-chord";
  chordNode.textContent = chord;
  const lyricNode = document.createElement("span");
  lyricNode.className = "chart-lyric";
  lyricNode.textContent = lyric || "\u00a0";
  pair.append(chordNode, lyricNode);
  line.append(pair);
}

function renderLyricLine(lineText, chorus) {
  const line = document.createElement("div");
  line.className = chorus ? "chart-line chorus" : "chart-line";
  const chordPattern = /\[([^\]]+)\]/g;
  let cursor = 0;
  let activeChord = "";
  let match;
  while ((match = chordPattern.exec(lineText)) !== null) {
    const lyric = lineText.slice(cursor, match.index);
    if (lyric || activeChord) addPair(line, activeChord, lyric);
    activeChord = match[1].trim();
    cursor = chordPattern.lastIndex;
  }
  const remainder = lineText.slice(cursor);
  if (remainder || activeChord || cursor === 0) addPair(line, activeChord, remainder);
  return line;
}

function renderPreview(text) {
  const metadata = parseMetadata(text);
  preview.replaceChildren();
  metaChips.replaceChildren();

  for (const value of [metadata.artist, metadata.key ? `Key ${metadata.key}` : ""]) {
    if (!value) continue;
    const chip = document.createElement("span");
    chip.className = "meta-chip";
    chip.textContent = value;
    metaChips.append(chip);
  }

  if (!text.trim()) {
    const empty = document.createElement("div");
    empty.className = "empty-preview";
    empty.textContent = "Add ChordPro text to preview the chart.";
    preview.append(empty);
    syncSlavePreview();
    return;
  }

  if (metadata.title) {
    const title = document.createElement("h4");
    title.className = "chart-title";
    title.textContent = metadata.title;
    preview.append(title);
  }
  if (metadata.artist) {
    const artist = document.createElement("p");
    artist.className = "chart-artist";
    artist.textContent = metadata.artist;
    preview.append(artist);
  }

  let chorus = false;
  for (const rawLine of text.split(/\r?\n/)) {
    const directive = rawLine.trim().match(/^\{\s*([^}:]+)\s*(?::\s*([^}]*))?\s*\}$/);
    if (directive) {
      const name = directive[1].trim().toLowerCase();
      const value = (directive[2] || "").trim();
      if (["soc", "start_of_chorus"].includes(name)) {
        chorus = true;
        const label = document.createElement("div");
        label.className = "chart-section-label";
        label.textContent = "Chorus";
        preview.append(label);
      } else if (["eoc", "end_of_chorus"].includes(name)) {
        chorus = false;
      } else if (name.startsWith("start_of_") && name !== "start_of_chorus") {
        const label = document.createElement("div");
        label.className = "chart-section-label";
        label.textContent = name.slice("start_of_".length).replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
        preview.append(label);
      } else if (["c", "comment"].includes(name) && value) {
        const comment = document.createElement("div");
        comment.className = "chart-comment";
        comment.textContent = value;
        preview.append(comment);
      }
      continue;
    }
    if (/^\s*\{[^}]*\}\s*$/.test(rawLine)) continue;
    preview.append(renderLyricLine(rawLine, chorus));
  }
  syncSlavePreview();
}

function syncSlavePreview() {
  slaveChartPreview.replaceChildren(...Array.from(preview.childNodes, (node) => node.cloneNode(true)));
}

function renderChangelog(data) {
  const version = data.version || "0.1.0-dev";
  appVersionBadge.textContent = `v${version}`;
  slaveVersionBadge.textContent = `v${version}`;
  changelogVersion.textContent = `Current version: v${version}`;
  changelogEntries.replaceChildren();
  if (!data.entries?.length) {
    const empty = document.createElement("p");
    empty.className = "changelog-empty";
    empty.textContent = "No release notes are available yet.";
    changelogEntries.append(empty);
    return;
  }
  for (const entry of data.entries) {
    const section = document.createElement("section");
    section.className = "changelog-entry";
    const heading = document.createElement("h3");
    heading.textContent = entry.heading;
    section.append(heading);
    for (const changeSection of entry.sections || []) {
      const category = document.createElement("h4");
      category.className = "changelog-category";
      category.textContent = changeSection.heading;
      section.append(category);
      if (!changeSection.changes.length) continue;
      const list = document.createElement("ul");
      for (const change of changeSection.changes) {
        const item = document.createElement("li");
        item.textContent = change;
        list.append(item);
      }
      section.append(list);
    }
    changelogEntries.append(section);
  }
}

async function loadChangelog() {
  changelogEntries.textContent = "Loading release notes…";
  try {
    renderChangelog(await requestJson("/api/changelog"));
  } catch (error) {
    changelogEntries.replaceChildren();
    const message = document.createElement("p");
    message.className = "changelog-error";
    message.textContent = `Could not load the changelog: ${error.message}`;
    changelogEntries.append(message);
  }
}

function openChangelog() {
  changelogDialog.showModal();
  loadChangelog();
}

function applySlaveLighting(mode, persist = false, autoPalette = "stage-dark") {
  const validModes = ["auto", "stage-dark", "bright-room"];
  const selectedMode = validModes.includes(mode) ? mode : "auto";
  const palette = selectedMode === "bright-room" ? "bright-room" : selectedMode === "auto" && autoPalette === "bright-room" ? "bright-room" : "stage-dark";
  slaveLightingMode.value = selectedMode;
  slaveChartPreview.dataset.lighting = palette;
  preview.dataset.lighting = palette;
  if (selectedMode === "auto") {
    lightingStatus.textContent = `Auto follows the master sensor; this preview is ${palette === "bright-room" ? "bright-room" : "stage-dark"}.`;
  } else if (selectedMode === "stage-dark") {
    lightingStatus.textContent = "The master will use the stage-dark palette for slave screens.";
  } else {
    lightingStatus.textContent = "The master will use the bright-room palette for slave screens.";
  }
  if (persist) {
    try {
      localStorage.setItem("rpcs.slaveLightingMode", selectedMode);
      requestJson("/api/live", { method: "POST", body: JSON.stringify({ action: "set-lighting", mode: selectedMode }) })
        .then((data) => applySlaveLighting(data.lighting_mode || selectedMode, false, data.lighting_palette))
        .catch(() => { lightingStatus.textContent += " The master could not save this setting."; });
    } catch (error) {
      lightingStatus.textContent += " This preference could not be saved in this browser.";
    }
  }
}

function validateForSave(text) {
  if (!text.trim()) return "Song text is empty.";
  if (!parseMetadata(text).title) return "Add a title directive, for example {title: Song name}.";
  if (new TextEncoder().encode(text).length > 256 * 1024) return "Song text is too large (maximum 256 KB).";
  return "";
}

async function saveSong() {
  const text = chordproInput.value;
  const validation = validateForSave(text);
  validationMessage.textContent = validation;
  if (validation) return;

  saveButton.disabled = true;
  setSaveStatus("Saving…");
  try {
    const result = await requestJson(
      isNewSong ? "/api/songs" : `/api/songs/${encodeURIComponent(activeSongId)}`,
      { method: isNewSong ? "POST" : "PUT", body: JSON.stringify({ text }) },
    );
    await refreshSongs();
    activeSongId = result.id;
    isNewSong = false;
    rememberSavedSong(result.id);
    workspaceTitle.textContent = result.title;
    validationMessage.textContent = "";
    setSaveStatus("Saved");
    renderSongList();
    addOpenSongButton.disabled = false;
    renderPreview(result.text);
  } catch (error) {
    setSaveStatus(error.message, "error");
  } finally {
    saveButton.disabled = false;
  }
}

let liveState = null;

function renderLiveState(data) {
  liveState = data;
  const setlists = data.setlists || [];
  activeSetlistSelect.replaceChildren();
  if (!setlists.length) {
    const option = document.createElement("option");
    option.value = "";
    option.textContent = "Create a set list";
    activeSetlistSelect.append(option);
  }
  for (const setlist of setlists) {
    const option = document.createElement("option");
    option.value = setlist.id;
    option.textContent = `${setlist.name} (${setlist.song_ids.length})`;
    option.selected = setlist.id === data.active_setlist_id;
    activeSetlistSelect.append(option);
  }
  const active = setlists.find((setlist) => setlist.id === data.active_setlist_id);
  const connectedCount = data.connected_screens?.length || 0;
  liveSongSelect.replaceChildren();
  if (active) {
    for (const songId of active.song_ids) {
      const song = songs.find((entry) => entry.id === songId);
      const option = document.createElement("option");
      option.value = songId;
      option.textContent = song?.title || songId;
      option.selected = songId === data.current_song_id;
      liveSongSelect.append(option);
    }
  }
  const hasSelection = Boolean(active && liveSongSelect.value);
  for (const id of ["move-song-up", "move-song-down", "remove-set-song"]) document.querySelector(`#${id}`).disabled = !hasSelection;
  for (const id of ["previous-song", "next-song"]) document.querySelector(`#${id}`).disabled = !active?.song_ids.length;
  document.querySelector("#new-setlist").disabled = false;
  document.querySelector("#add-open-song").disabled = !activeSongId || !active;
  liveStatus.textContent = data.song
    ? `Now playing: ${data.song.title} · ${connectedCount} musician screen${connectedCount === 1 ? "" : "s"} connected`
    : active ? `${active.name} · ${active.song_ids.length} songs · ${connectedCount} screens connected · choose a song` : `Create a set to control the musician screens · ${connectedCount} screens connected`;
}

async function refreshLiveState() {
  try {
    const data = await requestJson("/api/live");
    renderLiveState(data);
    applySlaveLighting(data.lighting_mode || "auto", false, data.lighting_palette);
  } catch (error) {
    liveStatus.textContent = `Live controls unavailable: ${error.message}`;
  }
}

async function sendLiveAction(action, values = {}) {
  try {
    const result = await requestJson("/api/live", { method: "POST", body: JSON.stringify({ action, ...values }) });
    renderLiveState(result);
  } catch (error) {
    liveStatus.textContent = error.message;
  }
}

async function importSongFile(file) {
  if (!file) return;
  if (saveStatus.textContent === "Unsaved changes" && !window.confirm("Discard the current unsaved edits and open this import draft?")) {
    songFileInput.value = "";
    return;
  }
  const extension = file.name.split(".").pop().toLowerCase();
  const isMidi = ["mid", "midi"].includes(extension);
  const isChordPro = ["pro", "chopro", "cho", "txt"].includes(extension);
  if (!isMidi && !isChordPro) {
    setSaveStatus("Supported imports: MIDI (.mid, .midi) and ChordPro (.pro, .chopro, .cho, .txt).", "error");
    songFileInput.value = "";
    return;
  }
  if (file.size > (isMidi ? 16 * 1024 * 1024 : 256 * 1024)) {
    setSaveStatus(isMidi ? "MIDI files must be 16 MB or smaller." : "ChordPro files must be 256 KB or smaller.", "error");
    songFileInput.value = "";
    return;
  }
  setSaveStatus("Reading import…");
  try {
    let text;
    let summary = "";
    midiImportDetails.hidden = true;
    if (isMidi) {
      const url = `/api/import-midi?filename=${encodeURIComponent(file.name)}`;
      const response = await fetch(url, { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: file });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || `Import failed (${response.status}).`);
      text = result.text;
      const info = result.info;
      const chordText = info.embedded_chords
        ? `${info.embedded_chords} embedded chord markers`
        : `${info.estimated_chords} estimated measure chords`;
      summary = `Readable MIDI draft: ${info.tempo_bpm} BPM, ${info.time_signature}, ${info.tracks.length} tracks, ${info.note_events.toLocaleString()} note events. ${chordText}. ${info.lyrics} Review and edit before saving.`;
      midiImportSummary.textContent = `${info.tempo_bpm} BPM · ${info.time_signature} · ${info.ticks_per_beat} ticks per beat · ${info.note_events.toLocaleString()} note events · ${info.lyrics}`;
      midiTrackDetails.replaceChildren();
      for (const track of info.tracks) {
        const item = document.createElement("li");
        item.textContent = `${track.name}: ${track.note_events.toLocaleString()} notes`;
        midiTrackDetails.append(item);
      }
      midiNoteDetails.textContent = info.note_preview.length
        ? `Sample note events (track · beat · pitch): ${info.note_preview.slice(0, 24).map((note) => `${note.track} · ${note.beat} · ${note.pitch}`).join("; ")}`
        : "No pitched note events were found.";
      midiImportDetails.hidden = false;
      midiImportDetails.open = false;
    } else {
      text = (await file.text()).replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
      if (!text.trim()) throw new Error("The selected file is empty.");
      if (!parseMetadata(text).title) {
        const title = file.name.replace(/\.[^.]+$/, "").replace(/[{}\r\n]/g, " ").trim() || "Imported song";
        text = `{title: ${title}}\n${text}`;
      }
      summary = "ChordPro draft loaded. Review it, then save it to the library.";
      midiImportDetails.hidden = true;
    }
    activeSongId = null;
    isNewSong = true;
    chordproInput.value = text;
    const metadata = parseMetadata(text);
    workspaceTitle.textContent = metadata.title || "Imported song draft";
    validationMessage.textContent = "Review the imported draft before saving. Existing songs are never replaced automatically.";
    setEditorEnabled(true);
    renderSongList();
    renderPreview(text);
    rememberDraft();
    setSaveStatus(summary);
  } catch (error) {
    setSaveStatus(`Could not import file: ${error.message}`, "error");
  } finally {
    songFileInput.value = "";
  }
}

searchInput.addEventListener("input", renderSongList);
pickerSearchInput.addEventListener("input", () => {
  pickerLetter = "";
  renderSongPicker();
});
pickerSort.addEventListener("change", () => {
  pickerLetter = "";
  renderSongPicker();
});
browseSongsButton.addEventListener("click", openSongPicker);
importSongButton.addEventListener("click", () => songFileInput.click());
songFileInput.addEventListener("change", () => importSongFile(songFileInput.files?.[0]));
document.querySelector("#close-song-picker").addEventListener("click", () => songPickerDialog.close());
newSongButton.addEventListener("click", startNewSong);
document.querySelector("#new-setlist").addEventListener("click", async () => {
  const name = window.prompt("Name this set list:");
  if (!name?.trim()) return;
  try {
    renderLiveState(await requestJson("/api/setlists", { method: "POST", body: JSON.stringify({ name }) }));
  } catch (error) { liveStatus.textContent = error.message; }
});
activeSetlistSelect.addEventListener("change", () => sendLiveAction("activate-setlist", { setlist_id: activeSetlistSelect.value }));
liveSongSelect.addEventListener("change", () => sendLiveAction("select-song", { song_id: liveSongSelect.value }));
addOpenSongButton.addEventListener("click", () => sendLiveAction("add-song", { song_id: activeSongId }));
document.querySelector("#previous-song").addEventListener("click", () => sendLiveAction("previous"));
document.querySelector("#next-song").addEventListener("click", () => sendLiveAction("next"));
document.querySelector("#move-song-up").addEventListener("click", () => sendLiveAction("move-up", { song_id: liveSongSelect.value }));
document.querySelector("#move-song-down").addEventListener("click", () => sendLiveAction("move-down", { song_id: liveSongSelect.value }));
document.querySelector("#remove-set-song").addEventListener("click", () => sendLiveAction("remove-song", { song_id: liveSongSelect.value }));
previewButton.addEventListener("click", () => {
  renderPreview(chordproInput.value);
  validationMessage.textContent = validateForSave(chordproInput.value);
  slavePreviewDialog.showModal();
});
document.querySelector("#close-slave-preview").addEventListener("click", () => slavePreviewDialog.close());
slaveLightingMode.addEventListener("change", () => applySlaveLighting(slaveLightingMode.value, true));
document.querySelector("#open-changelog").addEventListener("click", openChangelog);
document.querySelector("#slave-open-changelog").addEventListener("click", openChangelog);
document.querySelector("#close-changelog").addEventListener("click", () => changelogDialog.close());
saveButton.addEventListener("click", saveSong);
chordproInput.addEventListener("input", () => {
  if (isNewSong || activeSongId) {
    setSaveStatus("Unsaved changes");
    rememberDraft();
  }
  if (slavePreviewDialog.open) renderPreview(chordproInput.value);
});

refreshSongs(true);
refreshLiveState();
setInterval(refreshLiveState, 3000);
loadChangelog();
try {
  applySlaveLighting(localStorage.getItem("rpcs.slaveLightingMode") || "auto");
} catch (error) {
  applySlaveLighting("auto");
}
