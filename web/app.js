// The desktop bridge owns F11. Browsers retain their built-in shortcuts.
window.addEventListener("keydown", event => {
  const toggle = window.pywebview?.api?.toggle_rpc_fullscreen;
  if (!toggle || event.defaultPrevented) return;
  if (event.key === "F11") {
    event.preventDefault();
    if (!event.repeat) toggle(false);
  } else if (event.key === "Escape" && !document.querySelector("dialog[open], [role=menu]:not([hidden])")) {
    toggle(true);
  }
});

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
const sourceTransposeStatus = document.querySelector("#source-transpose-status");
const sourceTransposeButtons = [...document.querySelectorAll("[data-source-transpose]")];
const sectionTagMenu = document.querySelector("#section-tag-menu");
const midiImportDetails = document.querySelector("#midi-import-details");
const midiImportSummary = document.querySelector("#midi-import-summary");
const midiTrackDetails = document.querySelector("#midi-track-details");
const midiNoteDetails = document.querySelector("#midi-note-details");
const activeSetlistSelect = document.querySelector("#active-setlist");
const rehearsalToggle = document.querySelector("#rehearsal-toggle");
const rehearsalMasterStatus = document.querySelector("#rehearsal-master-status");
const rehearsalInvite = document.querySelector("#rehearsal-invite");
const rehearsalSongControls = document.querySelector("#rehearsal-song-controls");
const rehearsalSongSelect = document.querySelector("#rehearsal-song-select");
const rehearsalJoinUrl = document.querySelector("#rehearsal-join-url");
const rehearsalPin = document.querySelector("#rehearsal-pin");
const rehearsalQr = document.querySelector("#rehearsal-qr");
const rehearsalRoster = document.querySelector("#rehearsal-roster");
const rehearsalKept = document.querySelector("#rehearsal-kept");
const rehearsalKeptCount = document.querySelector("#rehearsal-kept-count");
const liveFocusTitle = document.querySelector("#live-focus-title");
const liveFocusMeta = document.querySelector("#live-focus-meta");
const liveFocusChart = document.querySelector("#live-focus-chart");
const rehearsalMasterChart = document.querySelector("#rehearsal-master-chart");
const rehearsalChartTitle = document.querySelector("#rehearsal-chart-title");
const rehearsalNoteMenu = document.querySelector("#rehearsal-note-menu");
const leaderNoteDialog = document.querySelector("#leader-note-dialog");
const leaderNoteLocationInput = document.querySelector("#leader-note-location");
const leaderNoteTextInput = document.querySelector("#leader-note-text");
const openLeaderNoteButton = document.querySelector("#open-leader-note");
const previewAddNote = document.querySelector("#preview-add-note");
// Both workspaces use the same menu and form, even when Rehearsal is hidden.
document.body.append(rehearsalNoteMenu, leaderNoteDialog);
let chartNotes = [];
const bandNameLabel = document.querySelector("#band-name");
const bandMembersList = document.querySelector("#band-members");
const settingsView = document.querySelector("#settings-view");
const defaultLighting = document.querySelector("#default-lighting");
const leaderNoteMember = document.querySelector("#leader-note-member");
let masterMode = "live";
let lastPreparationMode = "songs";
const exitLive = document.querySelector("#exit-live");
const liveView = document.querySelector("#live-view");
const rehearsalView = document.querySelector("#rehearsal-view");
const songsView = document.querySelector("#songs-view");
const setlistsView = document.querySelector("#setlists-view");
const manageSetlistSelect = document.querySelector("#manage-setlist-select");
const managedSetlistSongs = document.querySelector("#managed-setlist-songs");
const songTargetSetlist = document.querySelector("#song-target-setlist");
const rehearsalTargetSetlist = document.querySelector("#rehearsal-target-setlist");
const liveSongSelect = document.querySelector("#live-song-select");
const liveStatus = document.querySelector("#live-status");
const addOpenSongButton = document.querySelector("#add-open-song");
const preview = document.querySelector("#chart-preview");
const previewButton = document.querySelector("#preview-song");
const slaveLightingMode = document.querySelector("#slave-lighting-mode");
const lightingStatus = document.querySelector("#lighting-status");
const newSongButton = document.querySelector("#new-song");
const saveButton = document.querySelector("#save-song");
const deleteSongButton = document.querySelector("#delete-song");
const saveStatus = document.querySelector("#save-status");
const WORKSPACE_STORAGE_KEY = "rpcs.masterWorkspace";
const validationMessage = document.querySelector("#validation-message");
const workspaceTitle = document.querySelector("#editor-song-title");
const metaChips = document.querySelector("#song-meta");

let songs = [];
let activeSongId = null;
let isNewSong = false;
let pickerLetter = "";
let pickerPurpose = "editor";
let requestSetId = "";
let pickerRequestPending = false;
let requestFeedbackTimer;
let lastLiveChartKey = "";
let lastRehearsalChartKey = "";
let lastRehearsalRevision = -1;
let returnToRehearsalAfterSave = false;
let bandSettings = { name: "", members: [] };
let personalProfile = null;
const personalRequest = (action, values) => requestJson("/api/personal/" + action, {
  method: "POST", body: JSON.stringify(values), headers: {"X-RPCS-Personal": "1"}
});

function masterChartDisplay() {
  return personalProfile?.display && personalProfile.display !== "follow" ? personalProfile.display : bandSettings.master_display || "chords";
}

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

function setLocalizedSectionLabel(element, section) {
  const match = String(section).match(/^(.*?)(?:\s+(\d+))?$/);
  const label = match?.[1] || String(section);
  const count = match?.[2] || "";
  element.dataset.sectionLabel = label;
  if (count) element.dataset.sectionCount = count;
  element.textContent = `${window.RPCS?.t(label) || label}${count ? ` ${count}` : ""}`;
}

const SOURCE_PITCH_VALUES = { C: 0, "B#": 0, "C#": 1, Db: 1, D: 2, "D#": 3, Eb: 3, E: 4, Fb: 4, "E#": 5, F: 5, "F#": 6, Gb: 6, G: 7, "G#": 8, Ab: 8, A: 9, "A#": 10, Bb: 10, B: 11, Cb: 11 };
const SOURCE_SHARP_PITCHES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
const SOURCE_FLAT_PITCHES = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"];
const FLAT_KEYS = new Set(["F", "Bb", "Eb", "Ab", "Db", "Gb", "Cb", "Dm", "Gm", "Cm", "Fm", "Bbm", "Ebm", "Abm"]);

function transposeSourceChord(token, semitones, preferFlats) {
  const match = token.trim().match(/^([A-G])([#b♯♭]?)([^/]*(?:\/\d+[^/]*)*)(?:\/([A-G])([#b♯♭]?))?$/i);
  if (!match) return token;
  if (![" major", " minor"].includes(match[3]) && !/^(?:maj|min|dim|aug|sus|add|omit|no|alt|dom|m|M|Δ|ø|°|[0-9+#b()\-]|\/\d+)*$/.test(match[3])) return token;
  const pitches = preferFlats ? SOURCE_FLAT_PITCHES : SOURCE_SHARP_PITCHES;
  const transposeNote = (letter, accidental = "") => {
    const note = `${letter.toUpperCase()}${accidental}`;
    const value = SOURCE_PITCH_VALUES[note.replaceAll("♯", "#").replaceAll("♭", "b")];
    return value === undefined ? note : pitches[(value + semitones + 120) % 12];
  };
  return `${transposeNote(match[1], match[2])}${match[3]}${match[4] ? `/${transposeNote(match[4], match[5])}` : ""}`;
}

function transposeSourceText(text, semitones) {
  const key = (parseMetadata(text).key || "").replace(" major", "").replace(" minor", "m");
  const preferFlats = FLAT_KEYS.has(key) || key.includes("b") || /\[[A-G]b[^\]]*\]/.test(text);
  const transpose = (value) => transposeSourceChord(value, semitones, preferFlats);
  return text
    .replace(/(\{\s*key\s*:\s*)([^}]*)(\})/gi, (_match, before, value, after) => `${before}${transpose(value.trim())}${after}`)
    .replace(/\[([^\]]+)\]/g, (_match, value) => `[${transpose(value)}]`);
}

function setSaveStatus(message, kind = "") {
  saveStatus.textContent = message;
  saveStatus.dataset.kind = kind;
  saveStatus.dataset.message = message;
}

function showSongTitle(title, fallback) {
  if (masterMode !== "songs") return;
  workspaceTitle.toggleAttribute("data-i18n-protected", Boolean(title));
  workspaceTitle.textContent = title || fallback;
}

const prepTabs = document.querySelectorAll(".prep-tabs button");
for (const tab of prepTabs) {
  tab.onclick = () => {
    setMasterMode(tab.dataset.mode);
    if (masterMode === "live") {
      refreshLiveState();
      document.querySelector("#live-queue-list [aria-current=true]")?.focus({preventScroll: true});
    }
  };
}
exitLive.onclick = () => {
  setMasterMode(lastPreparationMode);
  document.querySelector(".prep-tabs [aria-current]")?.focus();
};

function setMasterMode(mode) {
  Stage.disarm();
  const modes = ["live", "rehearsal", "songs", "setlists", "settings", "connect"];
  const selected = modes.includes(mode) ? mode : "live";
  TimedScroll.modeChanged(selected);
  document.body.classList.remove(...modes.map(name => "master-mode-" + name));
  document.body.classList.add(`master-mode-${selected}`);
  masterMode = selected;
  const presence = document.querySelector(".presence");
  const version = document.querySelector("#app-version");
  if (selected === "live") {
    const info = document.querySelector(".live-session-info");
    if (presence) info.append(presence);
    info.append(version);
  } else {
    const actions = document.querySelector(".topbar-actions");
    actions.prepend(version);
    if (presence) actions.prepend(presence);
  }
  if (selected !== "live") lastPreparationMode = selected;
  exitLive.hidden = selected !== "live";
  for (const tab of prepTabs) {
    if (tab.dataset.mode === selected) tab.setAttribute("aria-current", "page");
    else tab.removeAttribute("aria-current");
  }
  liveView.hidden = selected !== "live";
  rehearsalView.hidden = selected !== "rehearsal";
  songsView.hidden = selected !== "songs";
  setlistsView.hidden = selected !== "setlists";
  document.querySelector("#connect-view").hidden = selected !== "connect";
  settingsView.hidden = selected !== "settings";
  if (selected === "songs") {
    showSongTitle(parseMetadata(chordproInput.value).title, "Choose a song or create one");
  } else {
    workspaceTitle.removeAttribute("data-i18n-protected");
    workspaceTitle.textContent = selected[0].toUpperCase() + selected.slice(1);
  }
  try { localStorage.setItem("rpcs.lastPreparationMode", lastPreparationMode); } catch { /* Session state is enough. */ }
  try { localStorage.setItem("rpcs.masterMode", selected); } catch { /* Keep the current mode for this page session. */ }
  publishView();
  if (selected === "songs" && chordproInput.value) renderPreview(chordproInput.value);
  maybeShowUpdate();
}

function setEditorEnabled(enabled) {
  chordproInput.disabled = !enabled;
  if (!enabled) sectionTagMenu.hidden = true;
  previewButton.disabled = !enabled;
  document.querySelector("#edit-cues").disabled = !enabled;
  document.querySelector("#source-tempo").disabled = !enabled;
  saveButton.disabled = !enabled;
  deleteSongButton.disabled = !enabled || isNewSong || !activeSongId;
  sourceTransposeButtons.forEach((button) => { button.disabled = !enabled; });
}

let sectionTagSelection = null;

function showSectionTagMenu(event) {
  if (chordproInput.disabled) return;
  event.preventDefault();
  sectionTagSelection = { start: chordproInput.selectionStart, end: chordproInput.selectionEnd };
  sectionTagMenu.hidden = false;
  document.querySelector("#repeat-tags").disabled = chordproInput.selectionStart === chordproInput.selectionEnd;
  const menuWidth = sectionTagMenu.offsetWidth;
  const menuHeight = sectionTagMenu.offsetHeight;
  sectionTagMenu.style.left = `${Math.max(8, Math.min(event.clientX, window.innerWidth - menuWidth - 8))}px`;
  sectionTagMenu.style.top = `${Math.max(8, Math.min(event.clientY, window.innerHeight - menuHeight - 8))}px`;
  sectionTagMenu.querySelector("[role=menuitem]")?.focus();
}

function addSectionTagsToSelection(sectionName, selector = "") {
  const source = chordproInput.value;
  const selectionStart = sectionTagSelection?.start ?? chordproInput.selectionStart;
  const selectionEnd = sectionTagSelection?.end ?? chordproInput.selectionEnd;
  sectionTagMenu.hidden = true;
  sectionTagSelection = null;
  if (selectionStart === selectionEnd) {
    const safeName = sectionName.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
    if (safeName) insertDirectiveBlock("{start_of_" + safeName + selector + "}\n\n{end_of_" + safeName + "}", selectionStart);
    return;
  }

  const selectedLastChar = Math.max(selectionStart, selectionEnd - 1);
  const blockStart = source.lastIndexOf("\n", selectionStart - 1) + 1;
  const nextNewline = source.indexOf("\n", selectedLastChar);
  const blockEnd = nextNewline < 0 ? source.length : nextNewline;
  const selectedLines = source.slice(blockStart, blockEnd);
  const safeSectionName = sectionName.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
  if (!selectedLines.trim() || !safeSectionName) return;
  const replacement = `{start_of_${safeSectionName}${selector}}\n${selectedLines}\n{end_of_${safeSectionName}}`;
  chordproInput.setRangeText(replacement, blockStart, blockEnd, "select");
  chordproInput.dispatchEvent(new Event("input", { bubbles: true }));
  chordproInput.focus();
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
  title.dataset.i18nProtected = "";
  title.textContent = song.title;
  const meta = document.createElement("span");
  meta.className = "picker-song-meta";
  meta.textContent = [song.artist, song.key ? `Key ${song.key}` : ""].filter(Boolean).join(" · ");
  button.append(title, meta);
  button.addEventListener("click", async () => {
    if (pickerPurpose === "live") {
      if (pickerRequestPending) return;
      pickerRequestPending = true;
      const errorBox = document.querySelector("#picker-request-error");
      errorBox.hidden = true;
      try {
        const data = await requestJson("/api/live", {
          method: "POST",
          body: JSON.stringify({ action: "add-request", song_id: song.id, setlist_id: requestSetId }),
        });
        renderLiveState(data);
        songPickerDialog.close();
        const feedback = document.querySelector("#live-request-status");
        feedback.textContent = "Request queued.";
        clearTimeout(requestFeedbackTimer);
        requestFeedbackTimer = setTimeout(() => { feedback.textContent = ""; }, 4000);
      } catch (error) {
        errorBox.textContent = error.message;
        errorBox.hidden = false;
      } finally {
        pickerRequestPending = false;
      }
      return;
    }
    songPickerDialog.close();
    if (pickerPurpose === "rehearsal") {
      try {
        await requestJson("/api/rehearsal", { method: "POST", body: JSON.stringify({ action: "add-song", song_id: song.id }) });
        await refreshRehearsalMaster();
      } catch (error) { rehearsalMasterStatus.textContent = error.message; }
    } else if (pickerPurpose === "manage-setlist") {
      await updateSetlist("add-song", { setlist_id: manageSetlistSelect.value, song_id: song.id });
    } else openSong(song.id);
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

function openSongPicker(purpose = "editor") {
  pickerPurpose = purpose;
  const request = purpose === "live";
  requestSetId = request ? liveState?.active_setlist_id : "";
  songPickerDialog.classList.toggle("request-picker", request);
  const heading = document.querySelector("#song-picker-title");
  heading.textContent = request ? "Add request" : "Browse songs";
  document.querySelector("#picker-request-error").hidden = true;
  pickerSearchInput.value = request ? "" : searchInput.value;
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
  if (response.status === 404 && url === "/api/import-lyrics") {
    throw new Error("This server has not loaded LRCLIB import. Save your changes, restart RPCS on the master computer, then reload this page.");
  }
  const contentType = response.headers.get("content-type") || "";
  if (!contentType.toLowerCase().includes("application/json")) {
    const body = await response.text();
    if (options.method === "DELETE" && (response.status === 405 || response.status === 501 || /<!doctype html|<html/i.test(body))) {
      throw new Error("This RPCS server has not loaded song deletion yet. Stop it with Ctrl+C, then restart it with `py -3 app.py` and try again.");
    }
    throw new Error(`RPCS returned a non-JSON response (HTTP ${response.status}). Restart the local server and try again.`);
  }
  let result;
  try { result = await response.json(); }
  catch { throw new Error(`RPCS returned invalid JSON (HTTP ${response.status}). Restart the local server and try again.`); }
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
    showSongTitle(song.title, "Editing song");
    validationMessage.textContent = "";
    setSaveStatus("Saved song");
    setEditorEnabled(true);
    renderSongList();
    addOpenSongButton.disabled = false;
    rememberSavedSong(song.id, song.text);
    renderPreview(song.text);
  } catch (error) {
    setSaveStatus(error.message, "error");
  }
}

function startNewSong() {
  activeSongId = null;
  isNewSong = true;
  chordproInput.value = "{title: New Song}\n{artist: }\n{key: C}\n\n[C]Add lyrics with [G]chords in brackets.\n";
  showSongTitle("", "New song");
  validationMessage.textContent = "";
  setSaveStatus("Unsaved changes");
  setEditorEnabled(true);
  renderSongList();
  renderPreview(chordproInput.value);
  rememberDraft();
  chordproInput.focus();
}

function rememberSavedSong(songId, text = chordproInput.value) {
  try {
    localStorage.setItem(WORKSPACE_STORAGE_KEY, JSON.stringify({ type: "song", id: songId, text }));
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
  if (saved.type === "song") {
    if (songs.some((song) => song.id === saved.id)) {
      openSong(saved.id);
      return;
    }
    // Keep the last chart visible if the library changed or its ID is unavailable.
    if (typeof saved.text === "string" && saved.text.length <= 256 * 1024) {
      saved = { type: "draft", text: saved.text, songId: null };
    }
  }
  if (saved.type === "draft" && typeof saved.text === "string" && saved.text.length <= 256 * 1024) {
    activeSongId = typeof saved.songId === "string" && songs.some((song) => song.id === saved.songId) ? saved.songId : null;
    isNewSong = !activeSongId;
    chordproInput.value = saved.text;
    const metadata = parseMetadata(saved.text);
    showSongTitle(metadata.title, activeSongId ? "Editing song" : "Unsaved song draft");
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

function addSectionGap(target, previous, next) {
  const gap = document.createElement("div");
  gap.className = "chart-section-gap";
  gap.dataset.noteLocation = `Between ${previous} and ${next}`;
  if (target === rehearsalMasterChart || (target === preview && activeSongId)) {
    // Include source spacer lines in the target without editing the ChordPro.
    const area = document.createElement("div");
    area.className = "gap-note-area";
    while (target.lastElementChild?.matches(".chart-line:not([data-note-location])")) {
      area.prepend(target.lastElementChild);
    }
    const button = document.createElement("button");
    button.type = "button";
    button.className = "gap-note-button";
    button.dataset.i18n = "＋ Add note";
    button.textContent = "＋ Add note";
    button.addEventListener("click", () => openLeaderNoteDialog(target, gap.dataset.noteLocation));
    area.append(button);
    gap.append(area);
  }
  target.append(gap);
}

function renderChartInto(target, text, emptyMessage) {
  const metadata = parseMetadata(text);
  target.replaceChildren();

  if (!text.trim()) {
    const empty = document.createElement("div");
    empty.className = "empty-preview";
    empty.textContent = emptyMessage;
    target.append(empty);
    return metadata;
  }

  if (metadata.title) {
    const title = document.createElement("h4");
    title.className = "chart-title";
    title.textContent = metadata.title;
    target.append(title);
  }
  if (metadata.artist) {
    const artist = document.createElement("p");
    artist.className = "chart-artist";
    artist.textContent = metadata.artist;
    target.append(artist);
  }

  Stage.renderCues(target, text);
  let chorus = false;
  let chorusBlock = null;
  let section = "";
  let lastSection = "";
  let sectionLine = 0;
  let verseNumber = 0;
  let genericLine = 0;
  const sectionCounts = new Map();
  for (const rawLine of text.split(/\r?\n/)) {
    const directive = rawLine.trim().match(/^\{\s*([^}:]+)\s*(?::\s*([^}]*))?\s*\}$/);
    if (directive) {
      const name = directive[1].trim().toLowerCase();
      const value = (directive[2] || "").trim();
      if (["soc", "start_of_chorus"].includes(name)) {
        const previousSection = section || lastSection;
        chorus = true;
        const count = (sectionCounts.get("Chorus") || 0) + 1;
        sectionCounts.set("Chorus", count);
        section = count > 1 ? `Chorus ${count}` : "Chorus";
        if (previousSection && previousSection !== section) {
          addSectionGap(target, previousSection, section);
        }
        lastSection = section;
        sectionLine = 0;
        const label = document.createElement("div");
        label.className = "chart-section-label";
        label.dataset.noteLocation = section;
        setLocalizedSectionLabel(label, section);
        target.append(label);
        chorusBlock = document.createElement("div");
        chorusBlock.className = "chart-chorus";
        target.append(chorusBlock);
      } else if (["eoc", "end_of_chorus"].includes(name)) {
        lastSection = section || lastSection;
        chorus = false;
        section = "";
        chorusBlock = null;
      } else if (name.startsWith("start_of_") && name !== "start_of_chorus") {
        const previousSection = section || lastSection;
        const label = document.createElement("div");
        label.className = "chart-section-label";
        const sectionName = name.slice("start_of_".length).replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
        if (sectionName.toLowerCase() === "verse") {
          verseNumber += 1;
          section = `Verse ${verseNumber}`;
        } else {
          const count = (sectionCounts.get(sectionName) || 0) + 1;
          sectionCounts.set(sectionName, count);
          section = count > 1 ? `${sectionName} ${count}` : sectionName;
        }
        if (previousSection && previousSection !== section) {
          addSectionGap(target, previousSection, section);
        }
        lastSection = section;
        sectionLine = 0;
        chorus = false;
        chorusBlock = null;
        label.dataset.noteLocation = section;
        setLocalizedSectionLabel(label, section);
        target.append(label);
      } else if (["c", "comment", "highlight"].includes(name) && value) {
        const comment = document.createElement("div");
        comment.className = "chart-comment";
        comment.textContent = value;
        target.append(comment);
      }
      continue;
    }
    if (/^\s*\{[^}]*\}\s*$/.test(rawLine)) continue;
    let location = "";
    if (rawLine.trim()) {
      if (section) sectionLine += 1;
      else genericLine += 1;
      location = section ? `${section} · line ${sectionLine}` : `Line ${genericLine}`;
    }
    const line = renderLyricLine(rawLine, chorus);
    if (location) line.dataset.noteLocation = location;
    (chorusBlock || target).append(line);
  }
  return metadata;
}

function updatePreviewNoteControls() {
  previewAddNote.disabled = !activeSongId;
  const hint = document.querySelector("#preview-note-hint");
  hint.dataset.i18n = !activeSongId ? "Save the song before adding notes."
    : "Right-click a line, heading or gap to add a note.";
  hint.textContent = window.RPCS?.t(hint.dataset.i18n) || hint.dataset.i18n;
}

function showChartNotes(target, songId) {
  target.querySelectorAll(".chart-leader-note").forEach(node => node.remove());
  if (!songId) return;
  const anchors = new Map(Array.from(target.querySelectorAll("[data-note-location]"),
    node => [node.dataset.noteLocation, node]));
  for (const note of chartNotes) {
    if (note.song_id !== songId) continue;
    const shared = note.visibility === "public" || note.participant_id === "all";
    if (!shared && (personalProfile ? note.participant_id !== personalProfile.id : target !== preview || note.created_by !== "band-leader")) continue;
    const item = document.createElement("aside");
    item.className = "chart-leader-note rehearsal-note-text";
    item.dataset.private = String(!shared);
    item.textContent = (shared ? (window.RPCS?.t("All members") || "All members") : note.name) + " · " + note.note;
    const anchor = anchors.get(note.location);
    if (anchor?.matches(".chart-section-gap")) anchor.append(item);
    else if (anchor?.matches(".chart-section-label")) anchor.after(item);
    else if (anchor) anchor.before(item);
    else {
      if (note.location && note.location !== "Whole song") item.prepend(note.location + " · ");
      const first = target.querySelector(":scope > :not(.chart-title, .chart-artist, .chart-leader-note)");
      target.insertBefore(item, first);
    }
  }
}

function renderPreview(text) {
  Stage.updateSourceTempo(text);
  publishView();
  const display = RPCSChartDisplay.convert(text, masterChartDisplay());
  const metadata = renderChartInto(preview, display.text, "Add ChordPro text to preview the chart.");
  RPCSChartDisplay.addWarning(preview, display.warning);
  updatePreviewNoteControls();
  showChartNotes(preview, activeSongId);
  metaChips.replaceChildren();
  for (const value of [metadata.artist, metadata.key ? `Key ${metadata.key}` : ""]) {
    if (!value) continue;
    const chip = document.createElement("span");
    chip.className = "meta-chip";
    chip.textContent = value;
    metaChips.append(chip);
  }
  syncSlavePreview();
}

function renderMasterChart(target, song, emptyMessage, previousKey) {
  const text = song?.text || "";
  const key = JSON.stringify([song?.id || "", masterChartDisplay(), personalProfile?.id, text]);
  if (key !== previousKey) {
    const display = RPCSChartDisplay.convert(text, masterChartDisplay());
    const render = () => {
      renderChartInto(target, display.text, emptyMessage);
      RPCSChartDisplay.addWarning(target, display.warning);
    };
    if (target.dataset.songId === (song?.id || "")) RPCSChartDisplay.preservePosition(target, render);
    else render();
    target.dataset.songId = song?.id || "";
    Stage.updateSections(target);
    showChartNotes(target, song?.id);
  }
  return key;
}

function updateLiveChart(song, mode) {
  const title = song?.title || "Waiting for a song";
  liveFocusTitle.textContent = title;
  liveFocusTitle.title = title;
  const metadata = [song?.artist, song?.key ? `Key ${song.key}` : ""].filter(Boolean).join(" · ");
  liveFocusMeta.textContent = metadata;
  liveFocusMeta.title = metadata;
  const position = liveState?.set_position;
  const next = liveState?.next_song?.title || "End of set";
  const context = document.querySelector("#live-set-context");
  const setContext = position?.total
    ? `Set ${position.current || "—"} of ${position.total} · Next: ${next}`
    : "No active set list";
  context.textContent = setContext;
  context.title = setContext;
  lastLiveChartKey = renderMasterChart(liveFocusChart, song, "Select a song from the set list.", lastLiveChartKey);
  renderTransposeControls("live", song, mode === "live");
}

function updateRehearsalChart(song, mode, revision) {
  if (revision < lastRehearsalRevision) return false;
  lastRehearsalRevision = revision;
  rehearsalChartTitle.textContent = song ? `${song.title}${song.key ? ` · Key ${song.key}` : ""}` : "";
  lastRehearsalChartKey = renderMasterChart(rehearsalMasterChart, song, "Choose or add a song to the rehearsal.", lastRehearsalChartKey);
  renderTransposeControls("rehearsal", song, mode === "rehearsal");
  return true;
}

function updateTransposeButtons(panel) {
  const semitones = Number(panel.dataset.semitones) || 0;
  const disabled = !panel.dataset.songId || panel.dataset.ready !== "true" || panel.dataset.busy === "true";
  panel.querySelector('[data-transpose-direction="down"]').disabled = disabled || semitones <= -11;
  panel.querySelector('[data-transpose-direction="up"]').disabled = disabled || semitones >= 11;
  panel.querySelector('[data-transpose-direction="reset"]').disabled = disabled || semitones === 0;
}

function renderTransposeControls(mode, song, ready) {
  const panel = document.querySelector(`[data-transpose-panel="${mode}"]`);
  const semitones = Number(song?.transpose_semitones) || 0;
  if (panel.dataset.songId !== (song?.id || "")) panel.querySelector("[data-transpose-status]").textContent = "";
  panel.dataset.songId = song?.id || "";
  panel.dataset.semitones = String(semitones);
  panel.dataset.ready = String(ready);
  let label = song ? (song.key ? `Key ${song.key}` : "No key listed") : "No song selected";
  if (semitones) label += ` · ${semitones > 0 ? "+" : ""}${semitones} ${Math.abs(semitones) === 1 ? "semitone" : "semitones"}`;
  panel.querySelector("[data-transpose-label]").textContent = label;
  updateTransposeButtons(panel);
}

document.querySelector("#preview-role").addEventListener("change", syncSlavePreview);
document.querySelector("#preview-display").addEventListener("change", syncSlavePreview);
function syncSlavePreview() {
  if (!slavePreviewDialog.open) return;
  const selected = document.querySelector("#preview-role").value;
  const member = selected.startsWith("member:") ? bandSettings.members.find(item => item.id === selected.slice(7)) : null;
  const role = bandSettings.roles?.find(item => item.name === (member?.instrument || selected));
  const override = document.querySelector("#preview-display").value;
  const mode = [override, member?.display, role?.display, bandSettings.musician_display, "chords"]
    .find(value => RPCSChartDisplay.valid.includes(value));
  let text = chordproInput.value;
  if (role?.offset) text = transposeSourceText(text, role.offset);
  const display = RPCSChartDisplay.convert(text, mode);
  RPCSChartDisplay.preservePosition(slaveChartPreview, () => {
    renderChartInto(slaveChartPreview, display.text, "");
    RPCSChartDisplay.addWarning(slaveChartPreview, display.warning);
    showChartNotes(slaveChartPreview, activeSongId);
  });
  slaveChartPreview.querySelectorAll('[data-private="true"], .gap-note-button').forEach(node => node.remove());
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
    section.dataset.i18nProtected = "";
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
  document.documentElement.dataset.lighting = palette;
  slaveLightingMode.value = selectedMode;
  if (!defaultLighting.dataset.dirty) defaultLighting.value = selectedMode;
  slaveChartPreview.dataset.lighting = palette;
  preview.dataset.lighting = palette;
  liveFocusChart.dataset.lighting = palette;
  rehearsalMasterChart.dataset.lighting = palette;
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
    rememberSavedSong(result.id, result.text);
    showSongTitle(result.title, "Editing song");
    validationMessage.textContent = "";
    setSaveStatus("Saved");
    sourceTransposeStatus.textContent = "";
    setEditorEnabled(true);
    renderSongList();
    addOpenSongButton.disabled = false;
    renderPreview(result.text);
    if (returnToRehearsalAfterSave) {
      returnToRehearsalAfterSave = false;
      setMasterMode("rehearsal");
    }
  } catch (error) {
    setSaveStatus(error.message, "error");
  } finally {
    saveButton.disabled = false;
  }
}

async function deleteSong() {
  if (!activeSongId || isNewSong) return;
  const song = songs.find((entry) => entry.id === activeSongId);
  const title = song?.title || workspaceTitle.textContent || "this song";
  const hasUnsavedChanges = saveStatus.dataset.message === "Unsaved changes";
  const unsavedWarning = hasUnsavedChanges ? " Unsaved edits in the editor will also be lost." : "";
  if (!window.confirm(window.RPCS.t(`Delete “${title}” from the song library? It will also be removed from set lists and the rehearsal list, and its attached notes will be deleted.${unsavedWarning} This cannot be undone.`))) return;
  deleteSongButton.disabled = true;
  setSaveStatus("Deleting…");
  try {
    await requestJson(`/api/songs/${encodeURIComponent(activeSongId)}`, { method: "DELETE" });
    try { localStorage.removeItem(WORKSPACE_STORAGE_KEY); } catch { /* The deleted song will be ignored on restore. */ }
    activeSongId = null;
    isNewSong = false;
    chordproInput.value = "";
    showSongTitle("", "Choose a song or create one");
    validationMessage.textContent = "";
    addOpenSongButton.disabled = true;
    setEditorEnabled(false);
    setSaveStatus("Song deleted");
    renderPreview("");
    await refreshSongs();
    await refreshRehearsalMaster();
  } catch (error) {
    setSaveStatus(error.message, "error");
    deleteSongButton.disabled = false;
  }
}

let liveState = null;
let liveActivationPending = false;

function renderSongOrder(select, ids, currentId, upId, downId, removeId) {
  const index = ids.indexOf(currentId);
  select.replaceChildren(...ids.map((id, i) => {
    const title = songs.find(song => song.id === id)?.title || id;
    const option = new Option(`${i + 1}/${ids.length} · ${title}`, id);
    option.dataset.i18nProtected = "";
    return option;
  }));
  select.selectedIndex = index;
  document.getElementById(upId).disabled = index <= 0;
  document.getElementById(downId).disabled = index < 0 || index === ids.length - 1;
  document.getElementById(removeId).disabled = index < 0;
}

function renderLiveQueue(ids, currentId) {
  const list = document.querySelector("#live-queue-list");
  const entries = ids.map(id => [id, songs.find(song => song.id === id)?.title || id]);
  const key = JSON.stringify([entries, currentId]);
  if (list.dataset.queueKey === key) return;
  list.dataset.queueKey = key;
  const songChanged = list.dataset.currentSong !== (currentId || "");
  list.dataset.currentSong = currentId || "";
  const focused = list.contains(document.activeElement) ? document.activeElement.dataset.songId : "";
  const rows = entries.map(([id, title], index) => {
    const row = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.songId = id;
    if (id === currentId) button.setAttribute("aria-current", "true");
    const order = document.createElement("span");
    order.className = "live-queue-index";
    order.textContent = String(index + 1);
    const text = document.createElement("span");
    text.className = "song-title";
    text.textContent = title;
    button.append(order, text);
    button.onclick = () => { if (id !== liveState?.current_song_id) sendLiveAction("select-song", { song_id: id }); };
    row.append(button);
    return row;
  });
  if (!rows.length) {
    const empty = document.createElement("li");
    empty.className = "live-queue-empty";
    empty.textContent = "No songs in this set.";
    rows.push(empty);
  }
  list.replaceChildren(...rows);
  if (focused) [...list.querySelectorAll("button")].find(button => button.dataset.songId === focused)?.focus({ preventScroll: true });
  if (songChanged) {
    const current = list.querySelector('[aria-current="true"]');
    if (current) {
      const bounds = list.getBoundingClientRect();
      const row = current.getBoundingClientRect();
      if (row.bottom > bounds.bottom) list.scrollTop += row.bottom - bounds.bottom;
      else if (row.top < bounds.top) list.scrollTop += row.top - bounds.top;
    }
  }
}

function renderLiveState(data) {
  if (liveState && data.revision < liveState.revision) return;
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
  for (const select of [manageSetlistSelect, songTargetSetlist, rehearsalTargetSetlist]) {
    const previous = select.value;
    select.replaceChildren();
    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = setlists.length ? "Choose a set list" : "No set lists yet";
    select.append(placeholder);
    for (const setlist of setlists) {
      const option = document.createElement("option");
      option.value = setlist.id;
      option.textContent = `${setlist.name} (${setlist.song_ids.length})`;
      select.append(option);
    }
    select.value = setlists.some((setlist) => setlist.id === previous) ? previous : data.active_setlist_id || "";
  }
  const active = setlists.find((setlist) => setlist.id === data.active_setlist_id);
  renderSongOrder(liveSongSelect, active?.song_ids || [], data.current_song_id,
    "move-song-up", "move-song-down", "remove-set-song");
  renderLiveQueue(active?.song_ids || [], data.current_song_id);
  updateLiveChart(data.gig_song, data.mode);
  if (data.mode === "rehearsal") {
    if (updateRehearsalChart(data.song, data.mode, data.revision) && masterMode === "rehearsal") {
      TimedScroll.follow(rehearsalMasterChart, data.transport, data.song?.id);
    }
  }
  if (masterMode === "live") TimedScroll.follow(liveFocusChart, data.mode === "live" ? data.transport : null, data.gig_song?.id);
  for (const id of ["previous-song", "next-song"]) document.querySelector(`#${id}`).disabled = !active?.song_ids.length;
  document.querySelector("#new-setlist").disabled = false;
  addOpenSongButton.disabled = !active;
  document.querySelector("#song-add-to-setlist").disabled = !activeSongId || !songTargetSetlist.value;
  document.querySelector("#rehearsal-add-to-setlist").disabled = !rehearsalSongSelect.value || !rehearsalTargetSetlist.value;
  renderSetlistManager();
  liveStatus.textContent = active ? "" : "Create a set list in Setlists.";
}

function renderSetlistManager() {
  if (!liveState) return;
  const setlist = liveState.setlists.find((entry) => entry.id === manageSetlistSelect.value);
  managedSetlistSongs.replaceChildren();
  const hasSetlist = Boolean(setlist);
  for (const id of ["rename-setlist", "delete-setlist", "activate-managed-setlist", "add-managed-song"]) {
    document.querySelector(`#${id}`).disabled = !hasSetlist || (id === "activate-managed-setlist" && setlist?.id === liveState.active_setlist_id);
  }
  if (!setlist) {
    document.querySelector("#setlist-manager-status").textContent = "Create a set list or choose one from the menu.";
    return;
  }
  document.querySelector("#setlist-manager-status").textContent = `${setlist.name} · ${setlist.song_ids.length} song${setlist.song_ids.length === 1 ? "" : "s"}${setlist.id === liveState.active_setlist_id ? " · Active in Live" : ""}`;
  if (!setlist.song_ids.length) {
    const empty = document.createElement("li");
    empty.className = "managed-setlist-empty";
    empty.textContent = "No songs yet. Add songs from the library.";
    managedSetlistSongs.append(empty);
  }
  for (const [index, songId] of setlist.song_ids.entries()) {
    const song = songs.find((entry) => entry.id === songId);
    const item = document.createElement("li");
    item.className = "managed-setlist-item";
    const position = document.createElement("span");
    position.className = "managed-setlist-position";
    position.textContent = String(index + 1);
    const title = document.createElement("span");
    title.className = "managed-setlist-title";
    title.textContent = song?.title || songId;
    const meta = document.createElement("span");
    meta.className = "managed-setlist-meta";
    meta.textContent = song?.artist || "";
    item.append(position, title, meta);
    for (const [label, action, disabled] of [["↑", "move-up", index === 0], ["↓", "move-down", index === setlist.song_ids.length - 1]]) {
      const move = document.createElement("button");
      move.type = "button";
      move.className = "button button-quiet managed-setlist-move";
      move.textContent = label;
      move.disabled = disabled;
      move.setAttribute("aria-label", `${action === "move-up" ? "Move" : "Move"} ${title.textContent} ${action === "move-up" ? "up" : "down"}`);
      move.addEventListener("click", () => updateSetlist(action, { setlist_id: setlist.id, song_id: songId }));
      item.append(move);
    }
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "button button-quiet managed-setlist-remove";
    remove.textContent = "Remove";
    remove.addEventListener("click", () => updateSetlist("remove-song", { setlist_id: setlist.id, song_id: songId }));
    item.append(remove);
    managedSetlistSongs.append(item);
  }
}

async function updateSetlist(action, values = {}) {
  const selectedBefore = values.setlist_id || manageSetlistSelect.value;
  try {
    const data = await requestJson("/api/setlists", { method: "POST", body: JSON.stringify({ action, ...values }) });
    renderLiveState(data);
    const selectedAfter = action === "create" ? data.active_setlist_id : selectedBefore;
    if (data.setlists.some((entry) => entry.id === selectedAfter)) manageSetlistSelect.value = selectedAfter;
    renderSetlistManager();
  } catch (error) {
    document.querySelector("#setlist-manager-status").textContent = error.message;
    rehearsalMasterStatus.textContent = error.message;
  }
}

async function refreshLiveState() {
  try {
    let data = await requestJson("/api/live");
    const activeSetlist = data.setlists?.find((setlist) => setlist.id === data.active_setlist_id);
    if (document.body.classList.contains("master-mode-live") && !data.current_song_id && activeSetlist?.song_ids?.length && !liveActivationPending) {
      liveActivationPending = true;
      try {
        data = await requestJson("/api/live", { method: "POST", body: JSON.stringify({ action: "activate-setlist", setlist_id: activeSetlist.id }) });
      } finally {
        liveActivationPending = false;
      }
    }
    renderLiveState(data);
    applySlaveLighting(data.lighting_mode || "auto", false, data.lighting_palette);
    refreshRehearsalMaster();
    publishView();
  } catch (error) {
    liveStatus.textContent = `Live controls unavailable: ${error.message}`;
  }
}

function renderRehearsalNotes(container, notes) {
  container.replaceChildren();
  if (!notes.length) {
    const empty = document.createElement("p");
    empty.className = "rehearsal-empty";
    empty.textContent = "No member notes have been added yet.";
    container.append(empty);
    return;
  }
  for (const note of [...notes].reverse()) {
    const card = document.createElement("article");
    card.className = "rehearsal-note-card";
    const heading = document.createElement("strong");
    heading.textContent = note.visibility === "public"
      ? "Public note · All members"
      : note.created_by === "band-leader" ? `Leader note · ${note.name} · Private` : `${note.name} · ${note.instrument} · Private`;
    const song = document.createElement("span");
    song.className = "rehearsal-note-song";
    song.textContent = note.song_title || note.song_id;
    const location = document.createElement("span");
    location.className = "rehearsal-note-location";
    location.textContent = note.location || "Whole song";
    card.append(heading, song, location);
    const text = document.createElement("p");
    text.className = "rehearsal-note-text";
    text.textContent = note.note || "";
    card.append(text);
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "button button-quiet rehearsal-note-delete";
    remove.textContent = "Delete note";
    remove.addEventListener("click", async () => {
      if (!window.confirm(window.RPCS.t(`Delete this note for ${note.song_title || window.RPCS.t("this song")}?`))) return;
      remove.disabled = true;
      try {
        await requestJson("/api/rehearsal", { method: "POST", body: JSON.stringify({ action: "leader-delete", note_id: note.id }) });
        await refreshRehearsalMaster();
      } catch (error) { rehearsalMasterStatus.textContent = error.message; remove.disabled = false; }
    });
    card.append(remove);
    container.append(card);
  }
}

function memberId() {
  return `member-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

const roleList = document.querySelector("#role-list");
function roleValues() {
  return Array.from(roleList.children, row => ({
    id: row.dataset.id,
    name: row.querySelector(".role-name").value.trim(),
    display: row.querySelector(".role-display").value,
    offset: Number(row.querySelector(".role-offset").value),
  }));
}

function fillRoles(select, selected = select.value) {
  const roles = roleValues();
  select.replaceChildren(new Option("Choose a role", ""), ...roles.map(role => new Option(role.name, role.id)));
  select.value = roles.some(role => role.id === selected) ? selected : "";
}

function refreshRoles() {
  bandMembersList.querySelectorAll(".member-instrument").forEach(select => fillRoles(select));
}

function addRole(role) {
  const row = document.querySelector("#role-template").content.firstElementChild.cloneNode(true);
  row.dataset.id = memberId();
  const name = row.querySelector(".role-name");
  name.value = role.name;
  row.querySelector(".role-display").value = role.display || "follow";
  row.querySelector(".role-offset").value = role.offset || 0;
  name.addEventListener("input", refreshRoles);
  row.querySelector("button").addEventListener("click", () => {
    if ([...bandMembersList.querySelectorAll(".member-instrument")].some(select => select.value === row.dataset.id)) {
      document.querySelector("#band-settings-status").textContent = "Reassign members before removing this role.";
      return;
    }
    row.remove();
    refreshRoles();
  });
  roleList.append(row);
  return name;
}

document.querySelector("#add-role").addEventListener("click", () => {
  addRole({name: ""}).focus();
  refreshRoles();
});

function renderRoles() {
  const rolePreview = document.querySelector("#preview-role");
  const selected = rolePreview.value;
  rolePreview.replaceChildren(new Option("Band default", ""),
    ...(bandSettings.roles || []).map(role => new Option(role.name, role.name)),
    ...bandSettings.members.map(member => new Option(member.name + " · " + member.instrument, "member:" + member.id)));
  if ([...rolePreview.options].some(option => option.value === selected)) rolePreview.value = selected;
  roleList.replaceChildren();
  const roles = [...(bandSettings.roles || [])];
  for (const {instrument} of bandSettings.members) {
    if (!roles.some(role => role.name.toLowerCase() === instrument.toLowerCase())) roles.push({name: instrument});
  }
  roles.forEach(addRole);
}

function renderBandMembers(members) {
  bandMembersList.replaceChildren();
  if (!members.length) {
    const empty = document.createElement("p");
    empty.className = "settings-empty";
    empty.textContent = "Add the musicians who should be able to join rehearsal.";
    bandMembersList.append(empty);
  }
  for (const member of members) {
    const row = document.createElement("div");
    row.className = "band-member-row";
    row.dataset.memberId = member.id;
    const nameLabel = document.createElement("label");
    nameLabel.textContent = "Name";
    const name = document.createElement("input");
    name.className = "member-name";
    name.maxLength = 60;
    name.value = member.name || "";
    name.required = true;
    nameLabel.append(name);
    const roleLabel = document.createElement("label");
    roleLabel.textContent = "Instrument / role";
    const role = document.createElement("select");
    role.className = "member-instrument";
    fillRoles(role, member.roleId || roleValues().find(item => item.name.toLowerCase() === member.instrument?.toLowerCase())?.id || "");
    role.required = true;
    roleLabel.append(role);
    const displayLabel = document.createElement("label");
    displayLabel.textContent = "Chord display";
    const display = document.createElement("select");
    display.className = "member-chord-display";
    display.replaceChildren(new Option("Follow role or band default", "follow"),
      new Option("Full chords", "chords"), new Option("Root note", "bass"), new Option("Nashville numbers", "nashville"), new Option("Full chords + Nashville numbers", "chords-nashville"), new Option("Root notes + Nashville numbers", "bass-nashville"));
    display.value = member.display || "follow";
    displayLabel.append(display);
    const singsLabel = document.createElement("label");
    singsLabel.className = "member-sings";
    const sings = document.createElement("input");
    sings.type = "checkbox";
    sings.className = "member-sings-checkbox";
    sings.checked = Boolean(member.sings);
    const singsText = document.createElement("span");
    singsText.textContent = "Also sings";
    singsLabel.append(sings, singsText);
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "button button-quiet member-remove";
    remove.textContent = "Remove";
    remove.addEventListener("click", () => { row.remove(); });
    row.append(nameLabel, roleLabel, displayLabel, singsLabel, remove);
    bandMembersList.append(row);
  }
}

async function loadBandSettings() {
  try {
    bandSettings = await requestJson("/api/settings");
    personalProfile = (await requestJson("/api/personal/profile")).member;
    bandSettings.name ||= "";
    bandSettings.members ||= [];
    bandSettings.language ||= "en";
    document.querySelector("#band-language").value = bandSettings.language;
    document.querySelector("#master-chord-display").value = bandSettings.master_display || "chords";
    document.querySelector("#musician-chord-display").value = bandSettings.musician_display || "chords";
    document.querySelector("#base-scroll-speed").value = bandSettings.scroll_speed ?? 0.2;
    document.querySelector("#bpm-pulse-enabled").checked = bandSettings.bpm_pulse !== false;
    document.querySelector("#count-direction").value = bandSettings.count_direction || "ascending";
    document.querySelector("#count-delay").value = bandSettings.count_delay ?? 0;
    if (chordproInput.value) renderPreview(chordproInput.value);
    window.RPCS?.setLanguage(bandSettings.language);
    bandNameLabel.textContent = bandSettings.name || window.RPCS?.t("Band setup") || "Band setup";
    document.querySelector("#master-band-name").textContent = bandSettings.name || window.RPCS?.t("Band setup") || "Band setup";
    document.querySelector("#band-name-input").value = bandSettings.name;
    renderRoles();
    renderBandMembers(bandSettings.members);
    renderLeaderNoteMembers();
    renderPersonalProfile();
    return bandSettings;
  } catch (error) {
    document.querySelector("#band-settings-status").textContent = error.message;
    return bandSettings;
  }
}

async function saveBandSettings(event) {
  event.preventDefault();
  const rows = [...bandMembersList.querySelectorAll(".band-member-row")];
  const roles = roleValues();
  const members = [];
  for (const row of rows) {
    const name = row.querySelector(".member-name").value.trim();
    const instrument = roles.find(role => role.id === row.querySelector(".member-instrument").value)?.name;
    if (!name && !instrument) continue;
    if (!name || !instrument) {
      document.querySelector("#band-settings-status").textContent = "Enter both a name and an instrument or role for each member.";
      return;
    }
    members.push({ id: row.dataset.memberId, name, instrument, sings: row.querySelector(".member-sings-checkbox").checked, display: row.querySelector(".member-chord-display").value });
  }
  if (members.length > 40) {
    document.querySelector("#band-settings-status").textContent = "Add no more than 40 members.";
    return;
  }
  const button = document.querySelector("#save-band-settings");
  button.disabled = true;
  try {
    const lighting = defaultLighting.dataset.dirty ? defaultLighting.value : undefined;
    bandSettings = await requestJson("/api/settings", { method: "POST", body: JSON.stringify({ name: document.querySelector("#band-name-input").value.trim(), language: document.querySelector("#band-language").value, members, roles, lighting, master_display: document.querySelector("#master-chord-display").value, musician_display: document.querySelector("#musician-chord-display").value, scroll_speed: Number(document.querySelector("#base-scroll-speed").value), bpm_pulse: document.querySelector("#bpm-pulse-enabled").checked, count_direction: document.querySelector("#count-direction").value, count_delay: Number(document.querySelector("#count-delay").value) }) });
    if (!bandSettings.roles) throw new Error("Restart the RPCS master to enable Roles, then save again.");
    delete defaultLighting.dataset.dirty;
    refreshLiveState();
    if (chordproInput.value) renderPreview(chordproInput.value);
    renderRoles();
    window.RPCS?.setLanguage(bandSettings.language);
    bandNameLabel.textContent = bandSettings.name || window.RPCS?.t("Band setup") || "Band setup";
    document.querySelector("#master-band-name").textContent = bandSettings.name || window.RPCS?.t("Band setup") || "Band setup";
    renderBandMembers(bandSettings.members);
    renderLeaderNoteMembers();
    document.querySelector("#band-settings-status").textContent = "Band settings saved on this master.";
    await refreshRehearsalMaster();
  } catch (error) {
    document.querySelector("#band-settings-status").textContent = error.message;
  } finally { button.disabled = false; }
}

function renderLeaderNoteMembers() {
  updatePreviewNoteControls();
  if (!leaderNoteMember) return;
  const selected = leaderNoteMember.value;
  leaderNoteMember.replaceChildren();
  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = "Choose a member";
  if (bandSettings.members?.length) leaderNoteMember.append(placeholder);
  for (const member of bandSettings.members || []) {
    const option = document.createElement("option");
    option.value = member.id;
    option.textContent = `${member.name} · ${member.instrument}`;
    leaderNoteMember.append(option);
  }
  leaderNoteMember.append(new Option("All members", "all"));
  if (bandSettings.members?.some((member) => member.id === selected)) leaderNoteMember.value = selected;
}

async function refreshRehearsalMaster() {
  try {
    const data = await requestJson("/api/rehearsal/master");
    if (data.revision < lastRehearsalRevision) return;
    rehearsalToggle.dataset.enabled = String(data.active);
    rehearsalToggle.textContent = data.active ? "Stop joining" : "Enable joining";
    renderDevices(data.devices || []);
    rehearsalToggle.classList.toggle("button-danger", data.active);
    rehearsalInvite.hidden = !data.active;
    rehearsalSongControls.hidden = false;
    renderSongOrder(rehearsalSongSelect, data.song_ids || [], data.current_song_id,
      "rehearsal-move-up", "rehearsal-move-down", "rehearsal-remove-song");
    if (JSON.stringify(chartNotes) !== JSON.stringify(data.kept)) {
      chartNotes = data.kept;
      showChartNotes(preview, activeSongId);
      syncSlavePreview();
      for (const target of [liveFocusChart, rehearsalMasterChart]) showChartNotes(target, target.dataset.songId);
    }
    updateRehearsalChart(data.song, data.mode, data.revision);
    if (masterMode === "rehearsal") TimedScroll.follow(rehearsalMasterChart, data.transport, data.song?.id);
    const hasRehearsalSong = Boolean(rehearsalSongSelect.value);
    openLeaderNoteButton.disabled = !hasRehearsalSong;
    if (data.active) {
      rehearsalJoinUrl.href = data.join_url;
      rehearsalJoinUrl.textContent = data.join_url;
      rehearsalPin.textContent = data.pin || "------";
      if (rehearsalQr.dataset.pin !== data.pin) {
        rehearsalQr.dataset.pin = data.pin;
        rehearsalQr.src = "/api/rehearsal/qr.svg?session=" + encodeURIComponent(data.pin);
      }
    }
    rehearsalMasterStatus.textContent = "Use Connect to invite musicians.";
    rehearsalRoster.textContent = (liveState?.connected_screens || []).join(" · ");
    rehearsalKeptCount.textContent = String(data.kept.length);
    if (!rehearsalKept.contains(document.activeElement)) renderRehearsalNotes(rehearsalKept, data.kept);
  } catch (error) {
    rehearsalMasterStatus.textContent = `Rehearsal controls unavailable: ${error.message}`;
  }
}

async function toggleRehearsal() {
  rehearsalToggle.disabled = true;
  try {
    const data = await requestJson("/api/rehearsal", { method: "POST", body: JSON.stringify({ action: rehearsalToggle.dataset.enabled === "true" ? "stop" : "start" }) });
    await refreshRehearsalMaster();
  } catch (error) {
    document.querySelector("#connect-status").textContent = error.message;
  } finally { rehearsalToggle.disabled = false; }
}

async function sendLiveAction(action, values = {}) {
  try {
    const result = await requestJson("/api/live", { method: "POST", body: JSON.stringify({ action, ...values }) });
    renderLiveState(result);
  } catch (error) {
    liveStatus.textContent = error.message;
  }
}

for (const panel of document.querySelectorAll("[data-transpose-panel]")) {
  panel.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-transpose-direction]");
    if (!button || button.disabled) return;
    const mode = panel.dataset.transposePanel;
    const song_id = panel.dataset.songId;
    if (mode !== masterMode || !song_id) return;
    panel.dataset.busy = "true";
    panel.querySelector("[data-transpose-status]").textContent = "";
    updateTransposeButtons(panel);
    try {
      const result = await requestJson("/api/live", {method:"POST", body:JSON.stringify({
        action:"transpose", direction:button.dataset.transposeDirection, mode, song_id,
      })});
      renderLiveState(result);
    } catch (error) {
      panel.querySelector("[data-transpose-status]").textContent = error.message;
    } finally {
      delete panel.dataset.busy;
      updateTransposeButtons(panel);
    }
  });
}

function isOnSongChordLine(line) {
  const tokens = [...line.matchAll(/\S+/g)];
  if (!tokens.length) return false;
  const chordPattern = /^(?:[A-G](?:#|b)?(?:m|maj|min|dim|aug|sus|add|alt|no|M|°|ø|o|[0-9+#b()-])*(?:\/[A-G](?:#|b)?)?|N\.C\.)$/;
  return tokens.every((token) => chordPattern.test(token[0]));
}

function insertOnSongChords(chordLine, lyricLine) {
  const tokens = [...chordLine.matchAll(/\S+/g)];
  const insertions = tokens.map((token) => ({
    offset: Math.min(token.index, lyricLine.length),
    chord: token[0],
  }));
  let result = "";
  let cursor = 0;
  for (const insertion of insertions) {
    result += lyricLine.slice(cursor, insertion.offset) + `[${insertion.chord}]`;
    cursor = insertion.offset;
  }
  return result + lyricLine.slice(cursor);
}

function onsongToChordPro(source) {
  const lines = source.replace(/\r\n?/g, "\n").split("\n");
  const output = [];
  const metadataTags = {
    title: "title", artist: "artist", key: "key", capo: "capo", tempo: "tempo",
    time: "time", duration: "duration", copyright: "copyright", ccli: "ccli",
    number: "songnumber", book: "book", keywords: "keywords", flow: "flow",
    restrictions: "restrictions",
  };
  const metaLine = /^\s*([A-Za-z][A-Za-z0-9 _-]*)\s*:\s*(.*?)\s*$/;
  const sectionLine = /^\s*([A-Za-z][A-Za-z0-9 _/-]*?)\s*:\s*$/;
  const isHeader = (line) => /^\s*\{[^}]+\}\s*$/.test(line) || metaLine.test(line) || sectionLine.test(line);
  const nonblank = lines.map((line, index) => line.trim() ? index : -1).filter((index) => index >= 0);
  let consumedTitle = false;
  let consumedArtist = false;
  if (nonblank.length && !/^\s*\{/.test(lines[nonblank[0]]) && !metaLine.test(lines[nonblank[0]]) && !sectionLine.test(lines[nonblank[0]])) {
    output.push(`{title: ${lines[nonblank[0]].trim()}}`);
    consumedTitle = true;
    const second = nonblank.find((index) => index > nonblank[0]);
    if (second !== undefined && !metaLine.test(lines[second]) && !sectionLine.test(lines[second]) && !isOnSongChordLine(lines[second])) {
      output.push(`{artist: ${lines[second].trim()}}`);
      consumedArtist = true;
    }
  }
  const ignoredHeaderLines = new Set();
  const ignoredChordSpacingLines = new Set();
  if (consumedTitle) ignoredHeaderLines.add(nonblank[0]);
  if (consumedArtist) ignoredHeaderLines.add(nonblank.find((index) => index > nonblank[0]));

  // OnSong also allows a chord-only line directly above lyrics. Turn those into
  // inline chord markers, using the chord column as the lyric character offset.
  for (let index = 0; index < lines.length; index += 1) {
    if (!isOnSongChordLine(lines[index])) continue;
    let lyricIndex = index + 1;
    while (lyricIndex < lines.length && !lines[lyricIndex].trim()) lyricIndex += 1;
    if (lyricIndex >= lines.length || isHeader(lines[lyricIndex]) || isOnSongChordLine(lines[lyricIndex])) continue;
    for (let spacerIndex = index + 1; spacerIndex < lyricIndex; spacerIndex += 1) {
      ignoredChordSpacingLines.add(spacerIndex);
    }
    lines[lyricIndex] = insertOnSongChords(lines[index], lines[lyricIndex]);
    lines[index] = "";
  }

  for (let index = 0; index < lines.length; index += 1) {
    const raw = lines[index];
    if (ignoredHeaderLines.has(index)) continue;
    if (ignoredChordSpacingLines.has(index)) continue;
    if (!raw.trim()) {
      if (output.length && output.at(-1) !== "") output.push("");
      continue;
    }
    const meta = raw.match(metaLine);
    if (meta && (meta[2].trim() || metadataTags[meta[1].trim().toLowerCase()])) {
      const key = meta[1].trim().toLowerCase().replace(/\s+/g, " ");
      const value = meta[2].trim();
      if (metadataTags[key]) output.push(`{${metadataTags[key]}: ${value}}`);
      else output.push(`{comment: ${meta[1].trim()}: ${value}}`);
      continue;
    }
    const section = raw.match(sectionLine);
    if (section) {
      const label = section[1].trim();
      const sectionName = label.toLowerCase().replace(/\s+\d+$/, "").replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
      output.push(`{start_of_${sectionName || "section"}}`);
      continue;
    }
    if (/^\s*\([^)]*\)\s*$/.test(raw)) {
      output.push(`{comment: ${raw.trim().slice(1, -1)}}`);
      continue;
    }
    output.push(raw);
  }
  return output.join("\n").replace(/\r\n?/g, "\n").replace(/^\n+|\n+$/g, "");
}

function normalizeOnSongSpacing(text) {
  const lines = text.replace(/\r\n?/g, "\n").split("\n");
  const output = [];
  const isSectionLabel = (line) => {
    const value = line.trim().replace(/^\{comment:\s*/i, "").replace(/\}\s*$/, "").trim();
    return /^(omk|mellemspil|intro|outro|interlude|instrumental|solo|bridge|chorus|verse|coda)\b[\s.:-]*$/i.test(value);
  };

  for (let index = 0; index < lines.length;) {
    if (lines[index].trim()) {
      output.push(lines[index]);
      index += 1;
      continue;
    }
    let end = index + 1;
    while (end < lines.length && !lines[end].trim()) end += 1;
    const blankCount = end - index;
    const previous = output.at(-1) || "";
    const next = lines[end] || "";
    // OnSong exports often put an empty row between every lyric line. Remove
    // those single-row gaps, while retaining stanza breaks and labeled sections.
    if (output.length && end < lines.length && (blankCount > 1 || isSectionLabel(previous) || isSectionLabel(next))) {
      if (output.at(-1) !== "") output.push("");
    }
    index = end;
  }
  return output.join("\n").replace(/^\n+|\n+$/g, "");
}

function normalizeImportedChordPro(text) {
  const lines = text.replace(/\r\n?/g, "\n").split("\n");
  const output = [];
  let inHeader = true;
  const blank = () => { if (output.length && output.at(-1) !== "") output.push(""); };
  for (const line of lines) {
    if (!line.trim()) {
      blank();
      continue;
    }
    const directive = line.trim().match(/^\{\s*([^}:]+)\s*(?::\s*([^}]*))?\s*\}$/);
    const name = directive?.[1].trim().toLowerCase() || "";
    const startsSection = name.startsWith("start_of_") || ["soc", "start_of_chorus"].includes(name);
    const endsSection = name.startsWith("end_of_") || ["eoc", "end_of_chorus"].includes(name);
    const isHeader = inHeader && directive && !startsSection && !endsSection;
    if (startsSection) blank();
    else if (!isHeader && inHeader) blank();
    output.push(line);
    if (!isHeader) inHeader = false;
    if (endsSection) blank();
  }
  return output.join("\n").replace(/^\n+|\n+$/g, "");
}

async function decodeImportFile(file) {
  const extension = file.name.includes(".") ? file.name.split(".").pop().toLowerCase() : "";
  const bytes = new Uint8Array(await file.slice(0, 2048).arrayBuffer());
  const isMidi = ["mid", "midi"].includes(extension) || String.fromCharCode(...bytes.slice(0, 4)) === "MThd";
  const encoding = bytes[0] === 255 && bytes[1] === 254 ? "utf-16le" : bytes[0] === 254 && bytes[1] === 255 ? "utf-16be" : "utf-8";
  const sample = new TextDecoder(encoding).decode(bytes).trimStart();
  const isPdf = extension === "pdf" || sample.startsWith("%PDF-");
  const isMusicXml = extension === "musicxml" || /<score-(?:partwise|timewise)\b/i.test(sample);
  const isXml = !isMusicXml && (["xml", "ost"].includes(extension) || /^<\?xml\b|^<song\b/i.test(sample));
  const isOnSong = extension === "onsong";
  if (!isMidi && !isPdf && !isMusicXml && !isXml && !isOnSong && !["pro", "chopro", "cho", "txt", "chordpro", "crd", ""].includes(extension)) {
    throw new Error(RPCS.t("Unsupported song file format."));
  }
  const largeFile = isMidi || isPdf || isMusicXml;
  if (file.size > (largeFile ? 16 * 1024 * 1024 : 256 * 1024)) {
    throw new Error(RPCS.t(largeFile ? "Choose a chord chart file up to 16 MB." : "ChordPro files must be 256 KB or smaller."));
  }
  let text;
  let info;
  let warnings = [];
  let summary = "ChordPro draft loaded. Review it, then save it to the library.";
  if (isMidi || isPdf || isMusicXml || isXml) {
    const route = isPdf ? "import-moises-pdf" : isMusicXml ? "import-musicxml" : isMidi ? "import-midi" : "import-opensong";
    const response = await fetch("/api/" + route + "?filename=" + encodeURIComponent(file.name), {
      method: "POST", headers: {"Content-Type": "application/octet-stream"}, body: file
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    text = result.text;
    info = result.info;
    warnings = result.warnings || [];
    summary = isPdf ? "Moises PDF draft. Review before saving." : isMusicXml ? "MusicXML chart draft. Review before saving." : isMidi ? "MIDI chart draft. Review and edit before saving." : "OpenSong chart draft. Review before saving.";
  } else {
    text = new TextDecoder(encoding).decode(await file.arrayBuffer()).replace(/\r\n?/g, "\n");
    if (!text.trim() || text.includes("\u0000")) throw new Error(RPCS.t("The selected file is empty or invalid."));
    if (isOnSong) {
      text = normalizeOnSongSpacing(onsongToChordPro(text));
      summary = "OnSong song converted to a ChordPro draft. Review the chart, then save it to the library.";
    }
    if (!parseMetadata(text).title) {
      const title = file.name.replace(/\.[^.]+$/, "").replace(/[{}\r\n]/g, " ").trim() || "Imported song";
      text = "{title: " + title + "}\n" + text;
    }
  }
  return {text: normalizeImportedChordPro(text), info, warnings, summary};
}

function showMidiImportDetails(info) {
  midiImportDetails.hidden = !info;
  if (!info) return;
  midiImportSummary.textContent = [info.tempo_bpm + " BPM", info.time_signature, info.ticks_per_beat + " ticks per beat", info.note_events.toLocaleString() + " note events", RPCS.t(info.lyrics)].join(" · ");
  midiTrackDetails.replaceChildren();
  for (const track of info.tracks) {
    const item = document.createElement("li");
    item.textContent = track.name + ": " + track.note_events.toLocaleString() + " notes";
    midiTrackDetails.append(item);
  }
  midiNoteDetails.textContent = info.note_preview.length
    ? "Sample note events (track · beat · pitch): " + info.note_preview.slice(0, 24).map(note => note.track + " · " + note.beat + " · " + note.pitch).join("; ")
    : "No pitched note events were found.";
  midiImportDetails.open = false;
}

async function importSongFile(file) {
  if (!file) return;
  if (saveStatus.dataset.message === "Unsaved changes" && !confirm(RPCS.t("Discard the current unsaved edits and open this import draft?"))) return;
  setSaveStatus("Reading import…");
  try {
    const draft = await decodeImportFile(file);
    showMidiImportDetails(draft.info);
    openImportDraft(draft.text, draft.summary);
    if (draft.warnings.length) validationMessage.textContent = draft.warnings.map(RPCS.t).join(" ");
  } catch (error) {
    setSaveStatus("Could not import file: " + error.message, "error");
  }
}

function openImportDraft(text, summary) {
  activeSongId = null;
  isNewSong = true;
  chordproInput.value = text;
  showSongTitle(parseMetadata(text).title, "Imported song draft");
  validationMessage.textContent = "Review the imported draft before saving. Existing songs are never replaced automatically.";
  setEditorEnabled(true);
  renderSongList();
  renderPreview(text);
  rememberDraft();
  setSaveStatus(summary);
}

const lyricsDialog = document.querySelector("#lyrics-dialog");
const lyricsForm = document.querySelector("#lyrics-search");
const lyricsStatus = document.querySelector("#lyrics-status");
const lyricsReview = document.querySelector("#lyrics-review");
const lyricsResults = document.querySelector("#lyrics-results");
const lyricsPreview = document.querySelector("#lyrics-preview");
let lyricsRows = [];
let lyricsRequest;
function resetLyricsResults() {
  lyricsRequest?.abort();
  lyricsReview.hidden = true;
  lyricsStatus.textContent = "";
  lyricsRows = [];
  lyricsResults.replaceChildren();
  lyricsPreview.value = "";
}
const importMenu = document.querySelector("#import-menu");
function startSingleImport() {
  importMenu.close();
  returnToRehearsalAfterSave = masterMode === "rehearsal";
  if (returnToRehearsalAfterSave) setMasterMode("songs");
}
function searchLyrics(title, artist, midi, signal) {
  return requestJson("/api/import-lyrics", {
    method: "POST", signal,
    headers: {"Content-Type": "application/json", "X-RPCS-Home": "search"},
    body: JSON.stringify({title, artist, midi})
  });
}
document.querySelector("#songs-lyrics").onclick = () => {
  document.querySelector("#lrclib-menu").close();
  startSingleImport();
  const text = chordproInput.value;
  const metadata = parseMetadata(text);
  const midi = /\{comment: MIDI draft/i.test(text) && /\[[^\]\n]+\]/.test(text);
  document.querySelector("#lyrics-midi-option").hidden = !midi;
  lyricsForm.elements.combine.checked = midi;
  lyricsForm.elements.title.value = midi ? metadata.title.replace(/[-_]+/g, " ") : "";
  lyricsForm.elements.artist.value = midi ? metadata.artist || "" : "";
  lyricsDialog.showModal();
  lyricsForm.elements.title.select();
};
document.querySelector("#lyrics-close").onclick = () => lyricsDialog.close();
lyricsDialog.addEventListener("close", resetLyricsResults);
lyricsForm.addEventListener("input", resetLyricsResults);
lyricsResults.onchange = () => {
  const row = lyricsRows[lyricsResults.selectedIndex];
  if (!row) return;
  document.querySelector("#lyrics-credit").textContent = row.credit;
  lyricsPreview.value = normalizeImportedChordPro(row.text);
  lyricsPreview.scrollTop = 0;
};
lyricsForm.onsubmit = async event => {
  event.preventDefault();
  resetLyricsResults();
  const controller = lyricsRequest = new AbortController();
  const {title, artist, combine} = lyricsForm.elements;
  if (!title.value.trim() && !artist.value.trim()) {
    lyricsStatus.textContent = "Enter a song title, an artist, or both.";
    title.focus();
    return;
  }
  lyricsStatus.textContent = "Searching LRCLIB…";
  try {
    const data = await searchLyrics(title.value, artist.value, combine.checked ? chordproInput.value : "", controller.signal);
    if (controller.signal.aborted) return;
    lyricsRows = data.results;
    lyricsStatus.textContent = lyricsRows.length ? "" : "No lyrics found. Try a different title or artist.";
    for (const row of lyricsRows) lyricsResults.append(new Option(row.title + " · " + row.artist));
    lyricsReview.hidden = !lyricsRows.length;
    lyricsResults.onchange();
  } catch (error) {
    if (!controller.signal.aborted) lyricsStatus.textContent = error.message;
  }
};
document.querySelector("#lyrics-apply").onclick = () => {
  if (!lyricsPreview.value) return;
  if (chordproInput.value && !window.confirm(window.RPCS.t("Replace the editor contents with this draft? Unsaved edits will be lost."))) return;
  midiImportDetails.hidden = true;
  openImportDraft(lyricsPreview.value, "LRCLIB draft · Review before saving.");
  lyricsDialog.close();
  chordproInput.focus();
};

function parseSongList(source) {
  const lines = [];
  for (const raw of source.split(/\r\n?|\n/)) {
    const line = raw.trim();
    if (!line) continue;
    const previous = lines.at(-1);
    if (previous && /\([^)]*$/.test(previous) && !/^\d+[.)]\s*/.test(line)) {
      lines[lines.length - 1] += " " + line;
    } else {
      lines.push(line.replace(/^(?:\d+[.)]|[•*-])\s+/, ""));
    }
  }
  return lines.map(line => {
    const suffix = line.match(/\s+[-–—]\s*([A-Ga-g])([#b♯♭]?)(m?)\s*(?:\((.*)\))?$/);
    const title = (suffix ? line.slice(0, suffix.index) : line).trim();
    const key = suffix ? suffix[1].toUpperCase() + suffix[2].replace("♭","b").replace("♯","#") + suffix[3] : "";
    return {title, key, note: suffix?.[4]?.trim() || ""};
  });
}

function listDraft(item, recording) {
  const lines = recording.text.split("\n");
  const tags = [];
  if (item.key) tags.push("{key: " + item.key + "}");
  if (item.note) tags.push("{comment: " + item.note.replace(/[{}]/g, "") + "}");
  // LRCLIB drafts start with title and artist directives.
  lines.splice(2, 0, ...tags);
  return normalizeImportedChordPro(lines.join("\n"));
}

function setupListImport() {
  const ui = id => document.getElementById("batch-" + id);
  const dialog = ui("dialog");
  const select = ui("songs");
  const recordings = ui("recordings");
  const draft = ui("draft");
  const t = text => window.RPCS.t(text);
  let items = [];
  let worker = null;
  let saving = false;
  const current = () => items[select.selectedIndex];

  function progress() {
    const selected = select.selectedIndex;
    const complete = items.filter(item => item.done).length;
    const saved = items.filter(item => item.saved).length;
    ui("status").textContent = complete + " / " + items.length + " " + t("searched") + " · " + saved + " " + t("saved");
    select.replaceChildren(...items.map((item, index) => {
      const status = item.saved ? "✓" : item.rows.length ? item.rows.length + " " + t("matches") : item.done ? "!" : "…";
      return new Option((index + 1) + ". " + item.title + (item.key ? " · " + item.key : "") + "  —  " + status, index);
    }));
    select.selectedIndex = Math.max(0, selected);
    ui("stop").hidden = !worker;
    ui("resume").hidden = !!worker || complete === items.length;
    ui("resume").disabled = saving;
    ui("retry").disabled = !!worker || saving || !!current()?.saved;
    ui("edit").disabled = saving;
  }

  function showItem() {
    const item = current();
    if (!item) return;
    ui("query").value = item.query;
    ui("query").disabled = saving || !!item.saved;
    ui("message").textContent = item.saved ? t("Saved") : item.error || (item.done ? "" : t("Waiting for search"));
    ui("review").hidden = !item.rows.length;
    recordings.replaceChildren(...item.rows.map(row => new Option(row.title + " · " + row.artist + " · " + row.credit)));
    recordings.selectedIndex = item.index;
    draft.value = item.rows[item.index]?.draft || "";
    draft.readOnly = recordings.disabled = saving || !!item.saved;
    ui("save").disabled = saving || !!item.saved || !item.rows.length;
    ui("retry").disabled = !!worker || saving || !!item.saved;
    ui("next").disabled = saving || items.length < 2;
    select.disabled = saving;
  }

  function stop() {
    worker?.abort();
    worker = null;
    if (items.length) progress();
  }

  async function fetchItems(queue) {
    const controller = worker = new AbortController();
    progress();
    showItem();
    for (const item of queue) {
      if (controller.signal.aborted) return;
      try {
        const {results} = await searchLyrics(item.query, "", "", controller.signal);
        if (controller.signal.aborted) return;
        item.rows = results.map(row => ({...row, draft: listDraft(item, row)}));
        item.index = 0;
        item.error = results.length ? "" : t("No lyrics found. Try a different title or artist.");
      } catch (error) {
        if (controller.signal.aborted) return;
        item.error = error.message;
      }
      item.done = true;
      progress();
      if (item === current()) showItem();
      if (item !== queue.at(-1)) await new Promise(resolve => setTimeout(resolve, 600));
    }
    if (worker === controller) stop();
  }

  document.querySelector("#songs-list-import").onclick = () => {
    document.querySelector("#lrclib-menu").close();
    importMenu.close();
    dialog.showModal();
    if (items.length) { progress(); showItem(); }
    else ui("input").focus();
  };
  dialog.addEventListener("close", stop);
  dialog.addEventListener("cancel", event => { if (saving) event.preventDefault(); });
  ui("close").onclick = () => dialog.close();
  ui("stop").onclick = stop;
  ui("resume").onclick = () => fetchItems(items.filter(item => !item.done));
  ui("edit").onclick = () => {
    if (items.some(item => item.edited && !item.saved) && !confirm(t("Discard unsaved list edits?"))) return;
    stop();
    items = [];
    select.replaceChildren();
    ui("queue").hidden = true;
    ui("entry").hidden = false;
    ui("status").textContent = "";
  };
  ui("fetch").onclick = () => {
    const entries = parseSongList(ui("input").value);
    if (!entries.length || entries.some(row => !row.title || row.title.length > 160)) {
      ui("status").textContent = "Enter one title per line, up to 160 characters each.";
      return;
    }
    items = entries.map(row => ({...row, query: row.title, rows: [], index: 0}));
    ui("entry").hidden = true;
    ui("queue").hidden = false;
    fetchItems(items);
  };
  select.onchange = showItem;
  ui("query").oninput = () => { current().query = ui("query").value; };
  ui("retry").onclick = () => {
    const item = current();
    if (!item.query.trim()) { ui("query").focus(); return; }
    if (item.edited && !confirm(t("Discard unsaved list edits?"))) return;
    Object.assign(item, {rows: [], edited: false, error: "", done: false});
    fetchItems([item]);
  };
  recordings.onchange = () => {
    current().index = recordings.selectedIndex;
    draft.value = current().rows[current().index].draft;
  };
  draft.oninput = () => {
    const item = current();
    item.rows[item.index].draft = draft.value;
    item.edited = true;
  };
  ui("next").onclick = () => {
    select.selectedIndex = (select.selectedIndex + 1) % items.length;
    showItem();
  };
  ui("save").onclick = async () => {
    const item = current();
    const text = draft.value;
    item.error = validateForSave(text);
    if (item.error) { showItem(); return; }
    saving = ui("close").disabled = true;
    progress();
    showItem();
    try {
      await requestJson("/api/songs", {method:"POST", body:JSON.stringify({text})});
      item.saved = true;
      await refreshSongs();
      if (select.selectedIndex < items.length - 1) select.selectedIndex++;
    } catch (error) {
      item.error = error.message;
    } finally {
      saving = ui("close").disabled = false;
      progress();
      showItem();
    }
  };
}
setupListImport();

searchInput.addEventListener("input", renderSongList);
pickerSearchInput.addEventListener("input", () => {
  pickerLetter = "";
  renderSongPicker();
});
pickerSort.addEventListener("change", () => {
  pickerLetter = "";
  renderSongPicker();
});
browseSongsButton.addEventListener("click", () => openSongPicker());
document.querySelector("#songs-browse").addEventListener("click", () => openSongPicker());
document.querySelector("#songs-import").onclick = () => importMenu.showModal();
document.querySelector("#import-cancel").onclick = () => importMenu.close();
document.querySelector("#songs-new").addEventListener("click", startNewSong);
importSongButton.onclick = () => songFileInput.click();
document.querySelector("#import-lrclib").onclick = () => {
  importMenu.close();
  document.querySelector("#lrclib-menu").showModal();
};
document.querySelector("#lrclib-cancel").onclick = () => {
  document.querySelector("#lrclib-menu").close();
  importMenu.showModal();
};
document.querySelector("#import-demo").onclick = () => {
  importMenu.close();
  document.querySelector("#demo-dialog").showModal();
};
document.querySelector("#demo-cancel").onclick = () => {
  document.querySelector("#demo-dialog").close();
  importMenu.showModal();
};
document.querySelector("#demo-open").onclick = async function () {
  const status = document.querySelector("#demo-import-status");
  this.disabled = true;
  status.textContent = "";
  try {
    const song = await requestJson("/api/demo-song");
    if (chordproInput.value && !window.confirm(window.RPCS.t("Replace the editor contents with this draft? Unsaved edits will be lost."))) return;
    document.querySelector("#demo-dialog").close();
    startSingleImport();
    openImportDraft(song.text, "Demo song opened as a draft.");
  } catch (error) {
    status.textContent = error.message;
  } finally {
    this.disabled = false;
  }
};
songFileInput.addEventListener("change", () => {
  const selected = [...songFileInput.files];
  songFileInput.value = "";
  if (selected.length === 1) {
    startSingleImport();
    importSongFile(selected[0]);
  } else if (selected.length > 1) {
    startSingleImport();
    openFileBatch(selected);
  }
});
document.querySelector("#close-song-picker").addEventListener("click", () => songPickerDialog.close());
newSongButton.addEventListener("click", startNewSong);
document.querySelector("#new-setlist").addEventListener("click", async () => {
  const name = window.prompt(window.RPCS.t("Name this set list:"));
  if (!name?.trim()) return;
  try {
    renderLiveState(await requestJson("/api/setlists", { method: "POST", body: JSON.stringify({ name }) }));
  } catch (error) { liveStatus.textContent = error.message; }
});
document.querySelector("#create-setlist").addEventListener("click", async () => {
  const name = window.prompt(window.RPCS.t("Name this set list:"));
  if (!name?.trim()) return;
  await updateSetlist("create", { name: name.trim() });
});
manageSetlistSelect.addEventListener("change", () => { renderSetlistManager(); publishView(); });
document.querySelector("#rename-setlist").addEventListener("click", async () => {
  const selected = liveState?.setlists.find((entry) => entry.id === manageSetlistSelect.value);
  if (!selected) return;
  const name = window.prompt(window.RPCS.t("Rename this set list:"), selected.name);
  if (!name?.trim()) return;
  await updateSetlist("rename", { setlist_id: selected.id, name: name.trim() });
});
document.querySelector("#delete-setlist").addEventListener("click", async () => {
  const selected = liveState?.setlists.find((entry) => entry.id === manageSetlistSelect.value);
  if (!selected || !window.confirm(window.RPCS.t(`Delete the set list “${selected.name}”?`))) return;
  await updateSetlist("delete", { setlist_id: selected.id });
});
document.querySelector("#activate-managed-setlist").addEventListener("click", () => updateSetlist("activate", { setlist_id: manageSetlistSelect.value }));
document.querySelector("#add-managed-song").addEventListener("click", () => openSongPicker("manage-setlist"));
songTargetSetlist.addEventListener("change", () => {
  document.querySelector("#song-add-to-setlist").disabled = !activeSongId || !songTargetSetlist.value;
});
document.querySelector("#song-add-to-setlist").addEventListener("click", async () => {
  if (!activeSongId || !songTargetSetlist.value) return;
  await updateSetlist("add-song", { setlist_id: songTargetSetlist.value, song_id: activeSongId });
  setSaveStatus("Song added to the selected set list.");
});
rehearsalTargetSetlist.addEventListener("change", () => {
  document.querySelector("#rehearsal-add-to-setlist").disabled = !rehearsalSongSelect.value || !rehearsalTargetSetlist.value;
});
document.querySelector("#rehearsal-add-to-setlist").addEventListener("click", () => {
  if (!rehearsalSongSelect.value || !rehearsalTargetSetlist.value) return;
  updateSetlist("add-song", { setlist_id: rehearsalTargetSetlist.value, song_id: rehearsalSongSelect.value });
});
rehearsalToggle.addEventListener("click", toggleRehearsal);
function showSettingsPanel(id) {
  if (id !== "updates") document.querySelector("#update-token").value = "";
  for (const button of settingsView.querySelectorAll("[data-panel]")) {
    const selected = button.dataset.panel === id;
    button.setAttribute("aria-pressed", String(selected));
    document.getElementById(button.dataset.panel).hidden = !selected;
  }
  settingsView.querySelector(".settings-actions").hidden = ["updates", "profile"].includes(id);
}
for (const button of settingsView.querySelectorAll("[data-panel]")) {
  button.addEventListener("click", () => showSettingsPanel(button.dataset.panel));
}
showSettingsPanel("defaults");
const profileField = name => document.querySelector("#personal-" + name);
function fillPersonalProfile(member) {
  profileField("name").value = member?.name || "";
  profileField("band").value = bandSettings.name || "";
  profileField("role").value = member?.instrument || "";
  profileField("vocals").checked = !!member?.sings;
  profileField("display").value = member?.display || "follow";
}
function renderPersonalProfile() {
  const picker = profileField("member");
  picker.replaceChildren(new Option(RPCS.t("Create a musician profile"), ""), ...bandSettings.members.map(person => new Option(person.name + " · " + person.instrument, person.id)));
  picker.value = personalProfile?.id || "";
  fillPersonalProfile(personalProfile);
  profileField("profile-status").textContent = personalProfile ? personalProfile.name + " · " + personalProfile.instrument : RPCS.t("Band leader workspace is active.");
  profileField("clear").disabled = !personalProfile;
  const label = document.querySelector("#master-band-name");
  if (personalProfile) label.textContent = [bandSettings.name, personalProfile.name, personalProfile.instrument].filter(Boolean).join(" · ");
}
profileField("member").onchange = () => fillPersonalProfile(bandSettings.members.find(person => person.id === profileField("member").value));
async function savePersonalProfile(action) {
  const save = profileField("save");
  save.disabled = true;
  try {
    await personalRequest("profile", {action, member_id: profileField("member").value, name: profileField("name").value, band: profileField("band").value, instrument: profileField("role").value, sings: profileField("vocals").checked, display: profileField("display").value});
    await loadBandSettings();
    await refreshLiveState();
    if (chordproInput.value) renderPreview(chordproInput.value);
  } catch (error) { profileField("profile-status").textContent = RPCS.t(error.message); }
  finally { save.disabled = false; }
}
profileField("save").onclick = () => savePersonalProfile("save");
profileField("clear").onclick = () => savePersonalProfile("clear");
profileField("join").onclick = () => {
  const link = profileField("join-link").value.trim();
  try {
    const url = new URL(link);
    if (url.protocol !== "http:" || url.username || url.password) throw new Error();
    if (!personalProfile) {
      profileField("join-status").textContent = RPCS.t("Set up My profile before joining from your own library.");
      return;
    }
    if (saveStatus.dataset.message === "Unsaved changes" && !confirm(RPCS.t("Leave the editor and join another session?"))) return;
    location.href = "/personal-session?host=" + encodeURIComponent(link);
  } catch { profileField("join-status").textContent = RPCS.t("Enter a local RPCS link with an IP address and port."); }
};
defaultLighting.addEventListener("change", () => { defaultLighting.dataset.dirty = "true"; });
settingsView.addEventListener("invalid", event => {
  const first = settingsView.querySelector(":invalid:not(form)");
  if (event.target === first) showSettingsPanel(first.closest("#band-settings-form > section").id);
}, true);
document.querySelector("#band-settings-form").addEventListener("submit", saveBandSettings);

function setupBandTransfer() {
  const field = id => document.querySelector("#transfer-" + id);
  const t = text => window.RPCS?.t(text) || text;
  const status = field("status");
  const previewArea = field("preview");
  const apply = field("apply");
  const file = field("file");
  const labels = { songs: "Songs", setlists: "Setlists", notes: "Notes", settings: "Settings" };
  const kinds = { backup: "Full backup", home: "Home copy for one musician", changes: "Changes only" };
  const actions = { conflict: "Conflict", add: "Add", update: "Update", delete: "Delete" };
  let review = null;
  let busy = false;
  const send = (path, values) => requestJson("/api/transfer/" + path, {
    method: "POST",
    body: JSON.stringify(values),
    headers: { "X-RPCS-Transfer": "1" },
  });
  async function readArchive(selectedFile) {
    if (!selectedFile) throw new Error(t("Choose an RPCS archive."));
    if (selectedFile.size > 48 * 1024 * 1024) throw new Error(t("The archive is too large."));
    try { return JSON.parse(await selectedFile.text()); }
    catch { throw new Error(t("The archive is incomplete or invalid.")); }
  }
  async function downloadArchive(archive) {
    if (window.pywebview?.api?.save_archive) {
      const result = await window.pywebview.api.save_archive(archive);
      if (result.error) throw new Error(t(result.error));
      return result.saved ? t("Archive saved.") + " " + result.name : t("Archive save cancelled.");
    }
    const url = URL.createObjectURL(new Blob([JSON.stringify(archive)], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `rpcs-${archive.kind}-${archive.created.replace(/[:+]/g, "-")}.rpcs`;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
    return t("Archive download requested.");
  }
  function showFields() {
    const kind = field("kind").value;
    field("home-field").hidden = kind !== "home";
    field("baseline-field").hidden = kind !== "changes";
    const members = field("member");
    const selected = members.value;
    members.replaceChildren(new Option(t("Choose a musician"), ""), ...bandSettings.members.map(person => new Option(person.name, person.id)));
    if ([...members.options].some(option => option.value === selected)) members.value = selected;
    profileField("share-songs").replaceChildren(...songs.map(song => new Option(song.title, song.id)));
    profileField("share-sets").replaceChildren(...(liveState?.setlists || []).map(set => new Option(set.name, set.id)));
  }
  document.querySelector('[data-panel="updates"]').addEventListener("click", showFields);
  field("kind").addEventListener("change", showFields);

  const exportStatus = field("export-status");
  field("export").addEventListener("click", async () => {
    if (busy) return;
    const includePrivate = field("private").checked;
    if (includePrivate && !confirm(t("This archive will contain private musician notes. Export it?"))) return;
    busy = field("export").disabled = true;
    exportStatus.textContent = t("Preparing archive…");
    try {
      const kind = field("kind").value;
      const baseline = kind === "changes" ? await readArchive(field("baseline").files[0]) : null;
      const memberId = kind === "home" ? field("member").value : "";
      const { archive } = await send("export", { kind, member_id: memberId, include_private: includePrivate, baseline });
      exportStatus.textContent = await downloadArchive(archive);
    } catch (error) {
      exportStatus.textContent = t(error.message);
    } finally {
      busy = field("export").disabled = false;
    }
  });

  function renderReview(result) {
    previewArea.replaceChildren();
    const summary = document.createElement("p");
    const date = new Date(result.created);
    const formatted = Number.isFinite(date.valueOf()) ? date.toLocaleString(document.documentElement.lang) : result.created;
    summary.textContent = [t(kinds[result.kind]), formatted, ...Object.entries(result.counts).map(
      ([group, count]) => `${t(labels[group])} ${count}`)].join(" · ");
    previewArea.append(summary);
    const restore = result.kind !== "changes";
    if (restore) {
      const warning = document.createElement("p");
      warning.textContent = "Restoring replaces this computer's band library and signs out connected musician screens.";
      previewArea.append(warning);
    }
    for (const row of result.rows) {
      const details = document.createElement("details");
      const heading = document.createElement("summary");
      const name = row.incoming?.name || row.local?.name || row.incoming?.song_title || row.local?.song_title || row.key;
      heading.textContent = `${t(actions[row.status])} · ${t(labels[row.group])} · ${name}`;
      details.append(heading);
      if (!restore) {
        const label = document.createElement("label");
        const choice = document.createElement("input");
        choice.type = "checkbox";
        choice.value = `${row.group}/${row.key}`;
        choice.checked = !["conflict", "delete"].includes(row.status);
        label.append(choice, document.createTextNode(" Apply this change"));
        details.append(label);
        if (row.status === "conflict") details.open = true;
      }
      for (const [label, value] of [["On this computer", row.local], ["In the archive", row.incoming]]) {
        const title = document.createElement("strong");
        title.textContent = label;
        const contents = document.createElement("pre");
        contents.dataset.i18nProtected = "";
        contents.textContent = value == null ? "—" : typeof value === "string" ? value : JSON.stringify(value, null, 2);
        details.append(title, contents);
      }
      previewArea.append(details);
    }
    if (!result.rows.length) {
      const empty = document.createElement("p");
      empty.textContent = "No differences found.";
      previewArea.append(empty);
    }
    apply.hidden = !restore && !result.rows.length;
  }
  async function reviewArchive(archive) {
    const result = await send("preview", { archive });
    review = { archive, result };
    renderReview(result);
    return result;
  }
  let linkToken = "";
  async function shareSongs(share) {
    const shareStatus = profileField("share-status");
    const includePrivate = profileField("share-private").checked;
    if (includePrivate && !confirm(t("Include your private notes in the material you share?"))) return;
    const chosen = name => [...profileField(name).selectedOptions].map(option => option.value);
    try {
      const result = await personalRequest("export", { song_ids: chosen("share-songs"), setlist_ids: chosen("share-sets"), include_private: includePrivate, share });
      if (share) {
        if (linkToken) await personalRequest("cancel", {token: linkToken});
        linkToken = result.token;
        profileField("share-url").value = result.link;
        profileField("share-link-field").hidden = false;
        profileField("share-cancel").hidden = false;
        shareStatus.textContent = t("Copy this link to the recipient on the same Wi-Fi.");
      } else shareStatus.textContent = await downloadArchive(result.archive);
    } catch (error) { shareStatus.textContent = t(error.message); }
  }
  profileField("share-file").onclick = () => shareSongs(false);
  profileField("share-link").onclick = () => shareSongs(true);
  profileField("share-cancel").onclick = async () => {
    try {
      await personalRequest("cancel", {token: linkToken});
      linkToken = "";
      profileField("share-url").value = "";
      profileField("share-link-field").hidden = true;
      profileField("share-cancel").hidden = true;
      profileField("share-status").textContent = t("Sharing cancelled.");
    } catch (error) { profileField("share-status").textContent = t(error.message); }
  };
  profileField("receive").onclick = async () => {
    try {
      const result = await personalRequest("receive", {link: profileField("receive-url").value});
      await reviewArchive(result.archive);
      previewArea.scrollIntoView({block: "nearest"});
    } catch (error) { status.textContent = t(error.message); }
  };
  if (new URLSearchParams(location.search).has("personal-review")) {
    setTimeout(async () => {
      try {
        const archive = JSON.parse(sessionStorage.getItem("rpcs.personalReview") || "null");
        if (!archive) return;
        setMasterMode("settings");
        showSettingsPanel("updates");
        await reviewArchive(archive);
        sessionStorage.removeItem("rpcs.personalReview");
        history.replaceState(null, "", "/");
      } catch (error) { status.textContent = t(error.message); }
    }, 1000);
  }
  file.addEventListener("change", async () => {
    const selectedFile = file.files[0];
    review = null;
    apply.hidden = true;
    previewArea.replaceChildren();
    status.textContent = "";
    if (!selectedFile) return;
    try {
      const archive = await readArchive(selectedFile);
      const result = await send("preview", { archive });
      if (file.files[0] !== selectedFile) return;
      review = { archive, result };
      renderReview(result);
    } catch (error) {
      if (file.files[0] === selectedFile) status.textContent = error.message;
    }
  });
  apply.addEventListener("click", async () => {
    if (busy || !review) return;
    const { archive, result } = review;
    const restore = result.kind !== "changes";
    if (restore && !confirm(t("Replace this computer’s band library with the archive?"))) return;
    const selected = [...previewArea.querySelectorAll('input[type="checkbox"]:checked')].map(entry => entry.value);
    busy = true;
    apply.disabled = true;
    try {
      await send("apply", { archive, stamp: result.stamp, selected, confirmed: restore });
      review = null;
      file.value = "";
      previewArea.replaceChildren();
      apply.hidden = true;
      status.textContent = "Archive applied.";
      await Promise.all([loadBandSettings(), refreshSongs(), refreshRehearsalMaster()]);
    } catch (error) {
      status.textContent = error.message;
    } finally {
      busy = false;
      apply.disabled = false;
    }
  });

  const remoteStatus = field("remote-status");
  let remoteBusy = false;
  for (const action of ["list", "download", "upload"]) {
    field(`remote-${action}`).addEventListener("click", async () => {
      if (remoteBusy) return;
      remoteBusy = true;
      remoteStatus.textContent = "";
      try {
        const repository = field("repository").value.trim();
        const token = field("token").value.trim();
        const name = field("remote-file").value;
        const archive = action === "upload" ? await readArchive(file.files[0]) : undefined;
        if (archive && !confirm(t("Upload this archive to the private repository? Everyone with access can read it."))) return;
        const result = await send("private", { action, repository, token, name, archive });
        if (action === "list") {
          field("remote-file").replaceChildren(...result.files.map(item => new Option(item, item)));
          remoteStatus.textContent = result.files.length ? "Remote archives loaded." : "No remote archives found.";
        } else if (action === "download") {
          remoteStatus.textContent = await downloadArchive(result.archive);
        } else {
          remoteStatus.textContent = "Archive uploaded to the private repository.";
        }
      } catch (error) {
        remoteStatus.textContent = error.message;
      } finally {
        remoteBusy = false;
      }
    });
  }
  document.querySelector("#private-transfer").addEventListener("toggle", event => {
    if (!event.currentTarget.open) field("token").value = "";
  });
}
setupBandTransfer();
let checkedReleaseTag = "";
let pendingRelease = null;
let nativeInstall = false;
let updateChecking = false;
let updateBusy = false;
let autoPrompt = false;
const releaseInstaller = document.querySelector("#open-update-installer");
const updateToken = document.querySelector("#update-token");
const privateUpdateCheck = document.querySelector("#private-update-check");
const localMaster = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
const updateDialog = document.querySelector("#update-dialog");
const updateStatus = document.querySelector("#update-status");
const updateDialogStatus = document.querySelector("#update-dialog-status");
const updateApprove = document.querySelector("#update-approve");
const updateProgress = document.querySelector("#update-progress");
const autoCheck = document.querySelector("#auto-update-check");
const updateIndicator = document.querySelector("#update-available-indicator");
const installUpdate = document.querySelector("#install-update");
const sourceDownload = document.querySelector("#download-update");
const checkUpdateButton = document.querySelector("#check-updates");
const updateHeaders = {"X-RPCS-Update": "1"};
privateUpdateCheck.hidden = !localMaster;
document.querySelector("#auto-update-setting").hidden = !localMaster;
privateUpdateCheck.addEventListener("toggle", () => { if (!privateUpdateCheck.open) updateToken.value = ""; });

function canInstallUpdate(release) {
  return nativeInstall && Boolean(release?.installer_url && release.installer_digest);
}

function safeToPromptUpdate() {
  return !["live", "rehearsal"].includes(masterMode) && !document.querySelector("dialog[open]") &&
    !document.activeElement?.matches("input,textarea,select,[contenteditable=true]");
}

function showUpdateDialog() {
  if (!pendingRelease || updateDialog.open || !safeToPromptUpdate()) return;
  autoPrompt = false;
  const release = pendingRelease;
  document.querySelector("#update-dialog-version").textContent = "v" + release.current_version.replace(/^v/, "") + " → " + release.latest_version;
  document.querySelector("#update-release-notes").textContent = document.documentElement.lang === "da" && release.release_notes_da
    ? release.release_notes_da : release.release_notes || RPCS.t("No release notes available.");
  updateApprove.textContent = canInstallUpdate(release) ? "Update now" : release.installer_url ? "Open installer download" : "Download source archive";
  updateDialogStatus.textContent = canInstallUpdate(release)
    ? "RPCS will download and verify the installer, then restart to apply the update."
    : "This installation uses the manual update path.";
  updateProgress.hidden = true;
  updateDialog.showModal();
}

function maybeShowUpdate() {
  if (autoPrompt && autoCheck.checked && pendingRelease && safeToPromptUpdate()) showUpdateDialog();
}

async function checkApplicationUpdate(automatic = false) {
  if (updateChecking || updateBusy) return;
  updateChecking = true;
  checkUpdateButton.disabled = true;
  sourceDownload.hidden = true;
  installUpdate.hidden = true;
  releaseInstaller.hidden = true;
  checkedReleaseTag = "";
  pendingRelease = null;
  updateIndicator.hidden = true;
  updateStatus.textContent = "Checking GitHub for updates…";
  try {
    const token = automatic ? "" : updateToken.value.trim();
    const release = await requestJson("/api/update/check", token ? {
      method: "POST",
      headers: updateHeaders,
      body: JSON.stringify({ token }),
    } : undefined);
    checkedReleaseTag = release.latest_version;
    document.querySelector("#open-releases").href = release.release_url;
    if (release.update_available) {
      pendingRelease = release;
      autoPrompt = !automatic || autoCheck.checked;
      updateIndicator.hidden = false;
      updateStatus.textContent = `Update available: ${release.release_name} (${release.latest_version}). Current version: ${release.current_version}.`;
      if (release.installer_url) {
        releaseInstaller.href = release.installer_url;
        releaseInstaller.hidden = false;
        installUpdate.hidden = !canInstallUpdate(release);
        updateToken.value = "";
      } else {
        sourceDownload.hidden = false;
      }
      if (automatic) maybeShowUpdate();
      else showUpdateDialog();
    } else {
      updateToken.value = "";
      updateStatus.textContent = "No update is available. You have the latest release.";
    }
  } catch (error) {
    updateStatus.textContent = automatic ? "Automatic update check unavailable. Try again when online." : error.message;
  } finally { updateChecking = false; checkUpdateButton.disabled = false; }
}

async function downloadSourceUpdate() {
  sourceDownload.disabled = true;
  updateStatus.textContent = "Downloading the latest release from GitHub…";
  try {
    const token = updateToken.value.trim();
    const result = await requestJson("/api/update/download", {
      method: "POST",
      headers: updateHeaders,
      body: JSON.stringify({ tag: checkedReleaseTag, token }),
    });
    updateStatus.textContent = `Latest release downloaded to ${result.file}. Copy this archive to USB or unpack it on the master after stopping RPCS.`;
    sourceDownload.hidden = true;
  } catch (error) { updateStatus.textContent = error.message; }
  finally { updateToken.value = ""; sourceDownload.disabled = false; }
}

checkUpdateButton.addEventListener("click", () => checkApplicationUpdate());
sourceDownload.addEventListener("click", downloadSourceUpdate);
installUpdate.addEventListener("click", showUpdateDialog);
updateIndicator.addEventListener("click", showUpdateDialog);
document.querySelector("#update-later").onclick = () => updateDialog.close();
updateDialog.addEventListener("cancel", event => {
  if (updateBusy) event.preventDefault();
});
document.querySelector("#update-cancel").onclick = async () => {
  document.querySelector("#update-cancel").disabled = true;
  updateDialogStatus.textContent = "Cancelling download…";
  await window.pywebview.api.cancel_update();
};

updateApprove.onclick = async () => {
  if (!pendingRelease || updateBusy || ["live", "rehearsal"].includes(masterMode)) return;
  if (saveStatus.dataset.message === "Unsaved changes") {
    updateDialogStatus.textContent = "Save your open song before installing the update.";
    return;
  }
  if (!canInstallUpdate(pendingRelease)) {
    if (pendingRelease.installer_url) releaseInstaller.click();
    else {
      updateDialog.close();
      setMasterMode("settings");
      showSettingsPanel("updates");
      await downloadSourceUpdate();
    }
    updateDialog.close();
    return;
  }
  const api = window.pywebview.api;
  updateBusy = true;
  updateApprove.disabled = true;
  const later = document.querySelector("#update-later");
  const cancel = document.querySelector("#update-cancel");
  later.disabled = true;
  cancel.hidden = false;
  cancel.disabled = false;
  updateProgress.hidden = false;
  updateProgress.value = 0;
  updateDialogStatus.textContent = "Downloading and verifying the update…";
  let interval = setInterval(async () => {
    try { updateProgress.value = await api.update_progress(); } catch { /* The download reports its final result. */ }
  }, 250);
  try {
    const prepared = await api.prepare_update(pendingRelease.latest_version);
    if (prepared.error) throw new Error(prepared.error);
    clearInterval(interval);
    updateProgress.value = 100;
    cancel.hidden = true;
    updateDialogStatus.textContent = "Starting the installer. RPCS will restart when it finishes.";
    const launched = await api.launch_update();
    if (launched.error) throw new Error(launched.error);
    interval = null;
    // The native helper closes this window and relaunches the installed app.
  } catch (error) {
    updateDialogStatus.textContent = error.message;
    updateBusy = false;
    updateApprove.disabled = false;
    later.disabled = false;
    cancel.hidden = true;
    updateProgress.hidden = true;
  } finally { if (interval !== null) clearInterval(interval); }
};

autoCheck.addEventListener("change", async () => {
  autoCheck.disabled = true;
  try {
    await requestJson("/api/update/preferences", {method:"POST", headers:updateHeaders, body:JSON.stringify({automatic:autoCheck.checked})});
    if (!autoCheck.checked) autoPrompt = false;
  } catch (error) {
    autoCheck.checked = !autoCheck.checked;
    updateStatus.textContent = error.message;
  } finally { autoCheck.disabled = false; }
});

let updaterStarted = false;
async function startupUpdateCheck() {
  if (updaterStarted || !localMaster) return;
  updaterStarted = true;
  try {
    if (window.pywebview?.api?.update_support) {
      const support = await window.pywebview.api.update_support();
      nativeInstall = support.automatic_install;
      if (support.result === "success") document.querySelector("#update-last-result").textContent = "Update installed successfully.";
      else if (support.result === "failed") document.querySelector("#update-last-result").textContent = "The last update did not finish. You can try again.";
    }
    const preferences = await requestJson("/api/update/preferences", {headers:updateHeaders});
    autoCheck.checked = preferences.automatic;
    if (autoCheck.checked) await checkApplicationUpdate(true);
  } catch { /* Startup and offline use must never depend on the update service. */ }
}
window.addEventListener("pywebviewready", () => {
  if (updaterStarted && window.pywebview?.api?.update_support) {
    window.pywebview.api.update_support().then(support => {
      nativeInstall = support.automatic_install;
      if (support.result === "success") document.querySelector("#update-last-result").textContent = "Update installed successfully.";
      else if (support.result === "failed") document.querySelector("#update-last-result").textContent = "The last update did not finish. You can try again.";
      installUpdate.hidden = !canInstallUpdate(pendingRelease);
      if (updateDialog.open && !updateBusy && canInstallUpdate(pendingRelease)) {
        updateApprove.textContent = "Update now";
        updateDialogStatus.textContent = "RPCS will download and verify the installer, then restart to apply the update.";
      }
    });
  } else startupUpdateCheck();
});
document.addEventListener("focusout", () => setTimeout(maybeShowUpdate, 0));
setTimeout(startupUpdateCheck, 1200);
function openLeaderNoteDialog(target, location = "Whole song") {
  const songId = target === preview ? activeSongId : target.dataset.songId;
  if (!songId) return;
  leaderNoteDialog.dataset.songId = songId;
  document.querySelector("#leader-note-form").reset();
  if (personalProfile) leaderNoteMember.value = personalProfile.id;
  document.querySelector("#leader-note-status").textContent = "";
  const options = Array.from(target.querySelectorAll("[data-note-location]"), node => new Option(node.dataset.noteLocation, node.dataset.noteLocation));
  document.querySelector("#chart-locations").replaceChildren(new Option("Whole song", "Whole song"), ...options);
  rehearsalNoteMenu.hidden = true;
  leaderNoteLocationInput.value = location || "Whole song";
  if (!leaderNoteDialog.open) leaderNoteDialog.showModal();
  leaderNoteTextInput.focus();
}

openLeaderNoteButton.addEventListener("click", () => openLeaderNoteDialog(rehearsalMasterChart));
previewAddNote.addEventListener("click", () => openLeaderNoteDialog(preview));
document.querySelector("#close-leader-note").addEventListener("click", () => leaderNoteDialog.close());
for (const target of [preview, rehearsalMasterChart]) target.addEventListener("contextmenu", (event) => {
  const anchor = event.target.closest("[data-note-location]");
  if (target === preview ? previewAddNote.disabled : openLeaderNoteButton.disabled) return;
  const firstAnchor = target.querySelector("[data-note-location]");
  if (!anchor && firstAnchor && event.clientY >= firstAnchor.getBoundingClientRect().top) return;
  event.preventDefault();
  rehearsalNoteMenu.dataset.chart = target.id;
  rehearsalNoteMenu.dataset.location = anchor?.dataset.noteLocation || "Whole song";
  rehearsalNoteMenu.hidden = false;
  const left = Math.max(8, Math.min(event.clientX, window.innerWidth - rehearsalNoteMenu.offsetWidth - 8));
  const top = Math.max(8, Math.min(event.clientY, window.innerHeight - rehearsalNoteMenu.offsetHeight - 8));
  rehearsalNoteMenu.style.left = `${left}px`;
  rehearsalNoteMenu.style.top = `${top}px`;
});
document.querySelector("#add-note-at-location").addEventListener("click", () => {
  openLeaderNoteDialog(document.getElementById(rehearsalNoteMenu.dataset.chart), rehearsalNoteMenu.dataset.location);
});
document.querySelector("#leader-note-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const status = document.querySelector("#leader-note-status");
  const submit = event.currentTarget.querySelector("button[type=submit]");
  const songId = leaderNoteDialog.dataset.songId;
  if (!songId) {
    status.textContent = "Add or select a rehearsal song first.";
    return;
  }
  submit.disabled = true;
  status.textContent = "Saving note…";
  try {
    await requestJson("/api/rehearsal", { method: "POST", body: JSON.stringify({
      action: "leader-add",
      member_id: leaderNoteMember.value,
      song_id: songId,
      location: leaderNoteLocationInput.value,
      note: leaderNoteTextInput.value,
    }) });
    leaderNoteTextInput.value = "";
    status.textContent = leaderNoteMember.value === "all" ? "Saved to every member’s notes for this song." : "Saved to that member’s notes for this song.";
    leaderNoteDialog.close();
    await refreshRehearsalMaster();
  } catch (error) { status.textContent = error.message; }
  finally { submit.disabled = false; }
});
document.querySelector("#add-band-member").addEventListener("click", () => {
  const current = [...bandMembersList.querySelectorAll(".band-member-row")].map((row) => ({
    id: row.dataset.memberId,
    name: row.querySelector(".member-name").value,
    roleId: row.querySelector(".member-instrument").value,
    display: row.querySelector(".member-chord-display").value,
    sings: row.querySelector(".member-sings-checkbox").checked,
  }));
  current.push({ id: memberId(), name: "", instrument: "", sings: false });
  renderBandMembers(current);
  bandMembersList.lastElementChild?.querySelector(".member-name")?.focus();
});
document.querySelector("#rehearsal-create-song").addEventListener("click", () => {
  returnToRehearsalAfterSave = true;
  setMasterMode("songs");
  startNewSong();
});
document.querySelector("#rehearsal-import-song").onclick = () => importMenu.showModal();
document.querySelector("#edit-rehearsal-song").addEventListener("click", () => {
  const songId = rehearsalSongSelect.value;
  if (!songId) return;
  setMasterMode("songs");
  openSong(songId);
});
document.querySelector("#rehearsal-add-song").addEventListener("click", () => openSongPicker("rehearsal"));
rehearsalSongSelect.addEventListener("change", async () => {
  try {
    await requestJson("/api/rehearsal", { method: "POST", body: JSON.stringify({ action: "select-song", song_id: rehearsalSongSelect.value }) });
    await refreshRehearsalMaster();
    refreshLiveState();
  } catch (error) { rehearsalMasterStatus.textContent = error.message; }
});
for (const [id, action] of [["rehearsal-move-up", "move-up"], ["rehearsal-move-down", "move-down"], ["rehearsal-remove-song", "remove-song"]]) {
  document.querySelector(`#${id}`).addEventListener("click", async () => {
    try {
      await requestJson("/api/rehearsal", { method: "POST", body: JSON.stringify({ action, song_id: rehearsalSongSelect.value }) });
      await refreshRehearsalMaster();
      refreshLiveState();
    } catch (error) { rehearsalMasterStatus.textContent = error.message; }
  });
}
document.querySelector("#copy-rehearsal-url").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(rehearsalJoinUrl.href);
    document.querySelector("#connect-status").textContent = "Rehearsal join link copied. Share it with musicians on the same Wi-Fi.";
  } catch {
    document.querySelector("#connect-status").textContent = `Share this rehearsal link: ${rehearsalJoinUrl.href}`;
  }
});
activeSetlistSelect.addEventListener("change", () => sendLiveAction("activate-setlist", { setlist_id: activeSetlistSelect.value }));
liveSongSelect.addEventListener("change", () => sendLiveAction("select-song", { song_id: liveSongSelect.value }));
addOpenSongButton.addEventListener("click", () => openSongPicker("live"));
document.querySelector("#previous-song").addEventListener("click", () => sendLiveAction("previous"));
document.querySelector("#next-song").addEventListener("click", () => sendLiveAction("next"));
document.querySelector("#move-song-up").addEventListener("click", () => sendLiveAction("move-up", { song_id: liveSongSelect.value }));
document.querySelector("#move-song-down").addEventListener("click", () => sendLiveAction("move-down", { song_id: liveSongSelect.value }));
document.querySelector("#remove-set-song").addEventListener("click", () => sendLiveAction("remove-song", { song_id: liveSongSelect.value }));
previewButton.addEventListener("click", () => {
  renderPreview(chordproInput.value);
  validationMessage.textContent = validateForSave(chordproInput.value);
  slavePreviewDialog.showModal();
  syncSlavePreview();
});
document.querySelector("#close-slave-preview").addEventListener("click", () => slavePreviewDialog.close());
slaveLightingMode.addEventListener("change", () => applySlaveLighting(slaveLightingMode.value, true));
document.querySelector("#open-changelog").addEventListener("click", openChangelog);
document.querySelector("#slave-open-changelog").addEventListener("click", openChangelog);
document.querySelector("#close-changelog").addEventListener("click", () => changelogDialog.close());
saveButton.addEventListener("click", saveSong);
deleteSongButton.addEventListener("click", deleteSong);
sourceTransposeButtons.forEach((button) => {
  button.addEventListener("click", () => {
    const semitones = Number(button.dataset.sourceTranspose);
    if (!Number.isInteger(semitones) || !semitones || chordproInput.disabled) return;
    chordproInput.value = transposeSourceText(chordproInput.value, semitones);
    chordproInput.dispatchEvent(new Event("input", { bubbles: true }));
    renderPreview(chordproInput.value);
    const message = semitones > 0
      ? "Source transposed up by one semitone. Review the draft, then save the song."
      : "Source transposed down by one semitone. Review the draft, then save the song.";
    sourceTransposeStatus.textContent = window.RPCS?.t(message) || message;
    validationMessage.textContent = validateForSave(chordproInput.value);
  });
});
chordproInput.addEventListener("contextmenu", showSectionTagMenu);
sectionTagMenu.querySelectorAll("[data-section-tag]").forEach((button) => {
  button.addEventListener("click", () => addSectionTagsToSelection(button.dataset.sectionTag));
});
document.addEventListener("pointerdown", (event) => {
  if (!sectionTagMenu.hidden && !sectionTagMenu.contains(event.target)) sectionTagMenu.hidden = true;
  if (!rehearsalNoteMenu.hidden && !rehearsalNoteMenu.contains(event.target)) rehearsalNoteMenu.hidden = true;
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !sectionTagMenu.hidden) {
    sectionTagMenu.hidden = true;
    chordproInput.focus();
  }
  if (event.key === "Escape" && !rehearsalNoteMenu.hidden) rehearsalNoteMenu.hidden = true;
});
chordproInput.addEventListener("input", () => {
  sourceTransposeStatus.textContent = "";
  if (isNewSong || activeSongId) {
    setSaveStatus("Unsaved changes");
    rememberDraft();
  }
  renderPreview(chordproInput.value);
});

function control(action, fields) {
  return requestJson("/api/control", {method: "POST", body: JSON.stringify({action, ...fields})});
}

let published = "";
let publishing = false;
async function publishView() {
  const mode = masterMode;
  if (publishing || !["songs", "setlists", "rehearsal", "live"].includes(mode)) return;
  const selection = mode === "songs" ? activeSongId || "" : mode === "setlists" ? manageSetlistSelect.value : "";
  const key = JSON.stringify([mode, selection]);
  if (key === published) return;
  publishing = true;
  try {
    await control("follow", {mode, selection});
    published = key;
    publishing = false;
    publishView();
    if (mode === "live" || mode === "rehearsal") refreshLiveState();
  } catch (error) {
    publishing = false;
    liveStatus.textContent = error.message;
  }
}

let deviceKey = "";
function renderDevices(devices) {
  const list = document.querySelector("#devices");
  const key = JSON.stringify([devices, bandSettings.members]);
  if (key === deviceKey || list.contains(document.activeElement)) return;
  deviceKey = key;
  list.replaceChildren();
  if (!devices.length) list.textContent = "Waiting for screens…";
  for (const device of devices) {
    const row = document.createElement("div");
    row.className = "device-row";
    const code = document.createElement("strong");
    code.textContent = device.id.slice(0, 6).toUpperCase() + (device.online ? " •" : " (offline)");
    const name = document.createElement("input");
    name.value = device.name;
    name.maxLength = 48;
    name.setAttribute("aria-label", "Screen name");
    const select = document.createElement("select");
    select.append(new Option("Choose a member", ""));
    for (const m of bandSettings.members) select.append(new Option(m.name + " · " + m.instrument, m.id));
    select.value = device.member || "";
    row.append(code, name, select);
    for (const action of device.member ? ["assign", "revoke"] : ["assign"]) {
      const button = document.createElement("button");
      button.className = "button button-quiet";
      button.textContent = action === "assign" ? "Assign" : "Revoke";
      button.onclick = async () => {
        try {
          await control(action, {id:device.id, name:name.value, member:select.value});
          button.blur();
          deviceKey = "";
          await refreshRehearsalMaster();
        } catch (error) { document.querySelector("#connect-status").textContent = error.message; }
      };
      row.append(button);
    }
    list.append(row);
  }
}

const repeatDialog = document.querySelector("#repeat-dialog");
const repeatKind = document.querySelector("#repeat-kind");
const repeatSource = document.querySelector("#repeat-source");
const applyRepeat = document.querySelector("#apply-repeat");
for (const button of sectionTagMenu.querySelectorAll("[data-section-tag]")) {
  repeatKind.append(new Option(button.textContent, button.dataset.sectionTag.replaceAll("-", "_")));
}
let originalSource = "";
let phrase = "";
function previewRepeatedTags() {
  const kind = repeatKind.value;
  const section = !["comment", "highlight"].includes(kind);
  let count = 0;
  let depth = 0;
  const result = originalSource.split("\n").map(line => {
    const trimmed = line.trim();
    if (/^\{(?:start_of_|soc\})/i.test(trimmed)) depth++;
    if (/^\{(?:end_of_|eoc\})/i.test(trimmed)) depth = Math.max(0, depth - 1);
    if (!phrase || /^[{#]/.test(trimmed)) return line;
    const lyric = line.replace(/\[[^\]]+\]/g, "");
    const words = phrase.replace(/\[[^\]]+\]/g, "").trim();
    if (section) {
      if (depth || (trimmed !== phrase && (!words || lyric.trim() !== words))) return line;
      count++;
      return "{start_of_" + kind + "}\n" + line + "\n{end_of_" + kind + "}";
    }
    if (trimmed === phrase && !/[\[\]{}]/.test(phrase)) {
      count++;
      return "{" + kind + ": " + phrase + "}";
    }
    // A standalone directive cannot replace a fragment of a lyric line.
    // Annotate the matching line and retain its chord positions and words.
    if (!words || /[{}\[\]]/.test(words) || !lyric.includes(words)) return line;
    const matches = lyric.split(words).length - 1;
    count += matches;
    return ("{" + kind + ": " + words + "}\n").repeat(matches) + line;
  }).join("\n");
  repeatSource.value = result;
  document.querySelector("#repeat-count").textContent = count + (section ? " matching untagged lines" : " matches") + " · Review before applying.";
  applyRepeat.disabled = !count || new Blob([result]).size > 256 * 1024;
}
document.querySelector("#repeat-tags").onclick = () => {
  if (!sectionTagSelection) return;
  originalSource = chordproInput.value;
  phrase = originalSource.slice(sectionTagSelection.start, sectionTagSelection.end).trim();
  sectionTagMenu.hidden = true;
  sectionTagSelection = null;
  previewRepeatedTags();
  repeatDialog.showModal();
};
repeatKind.onchange = previewRepeatedTags;
document.querySelector("#cancel-repeat").onclick = () => repeatDialog.close();
applyRepeat.onclick = () => {
  if (originalSource === chordproInput.value) {
    chordproInput.value = repeatSource.value;
    chordproInput.dispatchEvent(new Event("input"));
  }
  repeatDialog.close();
};

TimedScroll.setupMaster(liveFocusChart, rehearsalMasterChart);
Stage.setupMaster();
let savedMode = "live";
try {
  savedMode = localStorage.getItem("rpcs.masterMode") || "live";
  const previous = localStorage.getItem("rpcs.lastPreparationMode");
  if (["songs", "setlists", "rehearsal", "settings", "connect"].includes(previous)) lastPreparationMode = previous;
} catch { /* Start in Live if browser storage is unavailable. */ }
setMasterMode(savedMode);
loadBandSettings();
refreshSongs(true);
refreshLiveState();
setInterval(refreshLiveState, 3000);
loadChangelog();
try {
  applySlaveLighting(localStorage.getItem("rpcs.slaveLightingMode") || "auto");
} catch (error) {
  applySlaveLighting("auto");
}

function setupWebChart() {
  const dialog = document.querySelector("#web-chart");
  const form = dialog.querySelector("#web-form");
  const message = dialog.querySelector("#web-message");
  const fields = form.elements;
  const search = dialog.querySelector("#chordie-search");
  const results = dialog.querySelector("#chordie-results");
  const ug = dialog.querySelector("#open-ultimate-guitar");
  function updateUltimateGuitarLink() {
    const query = [search.elements.title.value, search.elements.artist.value].filter(Boolean).join(" ");
    ug.href = query ? "https://www.ultimate-guitar.com/search.php?" + new URLSearchParams({search_type: "title", value: query}) : "https://www.ultimate-guitar.com/";
  }
  search.addEventListener("input", updateUltimateGuitarLink);
  dialog.querySelector("#web-paste").onclick = () => {
    dialog.close();
    openPasteSong({title: search.elements.title.value, artist: search.elements.artist.value, source: fields.url.value, text: fields.text.value});
  };
  let taps = [];
  let pending;
  function reset() {
    pending?.abort();
    taps = [];
    form.reset();
    search.reset();
    updateUltimateGuitarLink();
    results.replaceChildren();
    fields.url.disabled = fields.text.disabled = false;
    message.textContent = "";
  }
  document.querySelector("#import-web").onclick = () => {
    importMenu.close();
    reset();
    dialog.showModal();
  };
  dialog.querySelector("#web-close").onclick = () => dialog.close();
  dialog.onclose = () => pending?.abort();
  dialog.querySelector("#tap-bpm").onclick = () => {
    const now = performance.now();
    if (now - taps.at(-1) > 3000) taps = [];
    taps = [...taps.slice(-7), now];
    if (taps.length > 1) fields.tempo.value = Math.round(60000 * (taps.length - 1) / (now - taps[0]));
    message.textContent = taps.length === 1 ? "Tap again on the beat." : "Check the tapped tempo before saving.";
  };
  fields.url.oninput = () => { fields.text.disabled = Boolean(fields.url.value); };
  fields.text.oninput = () => { fields.url.disabled = Boolean(fields.text.value.trim()); };
  async function searchChordie(payload) {
    pending?.abort();
    const controller = pending = new AbortController();
    message.textContent = "Loading chart data…";
    results.replaceChildren();
    try {
      const result = await requestJson("/api/chordie-search", {
        method: "POST", headers: {"X-RPCS-Home": "search"}, signal: controller.signal,
        body: JSON.stringify(payload)
      });
      if (!dialog.open || controller.signal.aborted) return;
      message.textContent = result.matches.length ? "" : "No matching charts. Try a direct link or paste the chart.";
      for (const match of result.matches) {
        const row = document.createElement("div");
        row.className = "chordie-result";
        const select = document.createElement("button");
        select.className = "button button-quiet";
        select.textContent = [match.title, match.artist, match.format?.split(" · ").map(value => RPCS.t(value)).join(" · ")].filter(Boolean).join(" · ");
        select.setAttribute("data-i18n-protected", "");
        select.onclick = () => {
          if (fields.text.value.trim() && !confirm(RPCS.t("Replace pasted text?"))) return;
          fields.text.value = "";
          fields.url.disabled = false;
          fields.url.value = match.url;
          fields.url.oninput();
          fields.url.focus();
        };
        row.append(select);
        if (match.versions) {
          const versions = document.createElement("button");
          versions.className = "button button-quiet";
          versions.textContent = "Versions";
          versions.onclick = () => searchChordie({versions: match.versions});
          row.append(versions);
        }
        results.append(row);
      }
    } catch (error) {
      if (!controller.signal.aborted) message.textContent = error.message;
    }
  }
  search.onsubmit = event => {
    event.preventDefault();
    searchChordie(Object.fromEntries(new FormData(search)));
  };
  async function submit(event) {
    event.preventDefault();
    pending?.abort();
    const controller = pending = new AbortController();
    message.textContent = "Loading chart data…";
    try {
      const payload = Object.fromEntries(new FormData(form));
      const result = await requestJson(payload.text?.trim() ? "/api/paste-chart" : "/api/web-chart", {
        method:"POST", headers:{"X-RPCS-Home":"search"}, signal:controller.signal, body:JSON.stringify(payload)
      });
      if (!dialog.open || controller.signal.aborted) return;
      message.textContent = "";
      if (chordproInput.value && !window.confirm(RPCS.t("Replace the editor contents with this draft? Unsaved edits will be lost."))) return;
      dialog.close();
      startSingleImport();
      openImportDraft(normalizeImportedChordPro(result.text), result.warnings?.length ? result.warnings.map(item => RPCS.t(item)).join(" ") : "Web chart draft. Review the source and tempo before saving.");
    } catch (error) {
      if (!controller.signal.aborted) message.textContent = error.message;
    }
  }
  form.onsubmit = submit;
}
setupWebChart();

function setupFileBatchImport() {
  const ui = name => document.querySelector("#opensong-" + name);
  const dialog = ui("dialog");
  const source = ui("source");
  const queue = ui("queue");
  const status = ui("status");
  const previewArea = ui("preview");
  let items = [];
  let loading = false;
  let saving = false;
  const current = () => items[queue.selectedIndex];

  function updateQueue() {
    const index = Math.max(queue.selectedIndex, 0);
    queue.replaceChildren(...items.map((item, position) =>
      new Option((item.saved ? "✓ " : "") + (item.title || item.file.name), position)
    ));
    queue.selectedIndex = Math.min(index, items.length - 1);
  }

  function showPreview() {
    const item = current();
    source.value = item?.text || "";
    source.disabled = !item || item.text === undefined || loading || saving || !!item.saved;
    ui("save").disabled = source.disabled;
    ui("next").disabled = saving || loading || items.length < 2;
    queue.disabled = saving;
    previewArea.dataset.lighting = document.documentElement.dataset.lighting;
    renderChartInto(previewArea, source.value, "Choose a song file to preview.");
    status.textContent = item?.error || (item?.saved ? RPCS.t("Saved") : (item?.warnings || []).map(RPCS.t).join(" "));
  }

  async function loadCurrent() {
    const item = current();
    if (!item || item.text !== undefined || item.error) {
      loading = false;
      showPreview();
      return;
    }
    loading = true;
    showPreview();
    status.textContent = "Reading import…";
    try {
      const draft = await decodeImportFile(item.file);
      item.text = draft.text;
      item.warnings = draft.warnings;
      item.title = parseMetadata(item.text).title || item.file.name;
    } catch (error) {
      item.error = error.message;
    } finally {
      if (current() === item) {
        loading = false;
        updateQueue();
        showPreview();
      }
    }
  }

  ui("close").onclick = () => { if (!saving) dialog.close(); };
  dialog.addEventListener("cancel", event => { if (saving) event.preventDefault(); });
  queue.onchange = loadCurrent;
  ui("next").onclick = () => {
    queue.selectedIndex = (queue.selectedIndex + 1) % items.length;
    loadCurrent();
  };
  source.oninput = () => {
    const item = current();
    if (!item || item.saved) return;
    item.text = source.value;
    item.title = parseMetadata(source.value).title || item.file.name;
    item.edited = true;
    item.error = "";
    status.textContent = (item.warnings || []).map(RPCS.t).join(" ");
    renderChartInto(previewArea, item.text, "Choose a song file to preview.");
  };
  ui("save").onclick = async () => {
    const item = current();
    if (!item || saving || loading || item.saved) return;
    item.error = validateForSave(source.value);
    if (item.error) { showPreview(); return; }
    saving = ui("close").disabled = true;
    showPreview();
    try {
      const result = await requestJson("/api/songs", {method: "POST", body: JSON.stringify({text: item.text})});
      item.saved = true;
      item.title = result.title;
      await refreshSongs();
    } catch (error) {
      item.error = error.message;
    } finally {
      saving = ui("close").disabled = false;
      updateQueue();
      showPreview();
    }
  };
  return selected => {
    if (items.some(item => item.edited && !item.saved) && !confirm(RPCS.t("Discard unsaved import edits?"))) return;
    items = selected.map(file => ({file}));
    ui("review").hidden = false;
    queue.selectedIndex = -1;
    updateQueue();
    dialog.showModal();
    loadCurrent();
  };
}
const openFileBatch = setupFileBatchImport();

function setupPasteSong() {
  const dialog = document.querySelector("#paste-dialog");
  const form = document.querySelector("#paste-form");
  const source = document.querySelector("#paste-source");
  const previewArea = document.querySelector("#paste-preview");
  const status = document.querySelector("#paste-status");
  const review = document.querySelector("#paste-review");
  const button = form.querySelector("button");
  let pending;
  let warnings = [];
  function render() {
    previewArea.dataset.lighting = document.documentElement.dataset.lighting;
    renderChartInto(previewArea, source.value, "Add ChordPro text to preview the chart.");
  }
  function open(values = {}) {
    importMenu.close();
    form.reset();
    for (const [field, value] of Object.entries(values)) {
      if (form.elements.namedItem(field)) form.elements[field].value = value || "";
    }
    source.value = "";
    warnings = [];
    review.hidden = true;
    status.textContent = "";
    dialog.showModal();
    form.elements.text.focus();
  }
  document.querySelector("#import-paste").onclick = () => open();
  document.querySelector("#paste-close").onclick = () => dialog.close();
  dialog.onclose = () => pending?.abort();
  form.onsubmit = async event => {
    event.preventDefault();
    pending?.abort();
    const controller = pending = new AbortController();
    button.disabled = true;
    review.hidden = true;
    status.textContent = "Reading import…";
    try {
      const result = await requestJson("/api/paste-chart", {method:"POST", signal:controller.signal, body:JSON.stringify(Object.fromEntries(new FormData(form)))});
      if (controller.signal.aborted) return;
      source.value = normalizeImportedChordPro(result.text);
      warnings = result.warnings || [];
      status.textContent = warnings.length ? warnings.map(item => RPCS.t(item)).join(" ") : "Chart converted. Review before saving.";
      review.hidden = false;
      render();
    } catch (error) {
      if (!controller.signal.aborted) status.textContent = RPCS.t(error.message);
    } finally {
      if (pending === controller) button.disabled = false;
    }
  };
  source.oninput = render;
  document.querySelector("#paste-apply").onclick = () => {
    if (!source.value.trim()) return;
    if (chordproInput.value && !confirm(RPCS.t("Replace the editor contents with this draft? Unsaved edits will be lost."))) return;
    dialog.close();
    startSingleImport();
    showMidiImportDetails(null);
    openImportDraft(source.value, warnings.length ? warnings.map(item => RPCS.t(item)).join(" ") : "Chart converted. Review before saving.");
  };
  return open;
}
const openPasteSong = setupPasteSong();


const directiveGroups = [
  ["Preamble", [["new_song", "", "ns"]]],
  ["Metadata", [
    ["title", "Song title", "t"], ["sorttitle", "Song title"], ["subtitle", "Subtitle", "st"],
    ["artist", "Artist"], ["sortartist", "Artist"], ["composer", "Composer"], ["lyricist", "Lyricist"],
    ["copyright", "Copyright"], ["album", "Album"], ["year", "2026"], ["key", "C"], ["time", "4/4"],
    ["tempo", "120"], ["duration", "3:30"], ["capo", "2"], ["tag", "Tag"], ["meta", "name value"]
  ]],
  ["Comments and images", [
    ["comment", "Comment", "c"], ["highlight", "Comment"], ["comment_italic", "Comment", "ci"],
    ["comment_box", "Comment", "cb"], ["image", 'src="image.png" scale="50%"']
  ]],
  ["Sections and environments", [
    ["start_of_chorus", "", "soc"], ["end_of_chorus", "", "eoc"], ["chorus", ""],
    ["start_of_verse", "", "sov"], ["end_of_verse", "", "eov"],
    ["start_of_bridge", "", "sob"], ["end_of_bridge", "", "eob"],
    ["start_of_tab", "", "sot"], ["end_of_tab", "", "eot"],
    ["start_of_grid", "", "sog"], ["end_of_grid", "", "eog"],
    ["start_of_abc", ""], ["end_of_abc", ""], ["start_of_ly", ""], ["end_of_ly", ""],
    ["start_of_svg", ""], ["end_of_svg", ""], ["start_of_textblock", ""], ["end_of_textblock", ""]
  ]],
  ["Chords and transposition", [
    ["define", "C base-fret 1 frets x 3 2 0 1 0"], ["chord", "Am"], ["transpose", "2"]
  ]],
  ["Fonts, sizes and colours", [
    ...["chord", "chorus", "footer", "grid", "tab", "label", "toc", "text", "title"].flatMap(kind => [
      [kind + "font", "Arial", kind === "chord" ? "cf" : kind === "text" ? "tf" : ""],
      [kind + "size", "14", kind === "chord" ? "cs" : kind === "text" ? "ts" : ""],
      [kind + "colour", "#000000"]
    ])
  ]],
  ["Layout and legacy", [
    ["new_page", "", "np"], ["new_physical_page", "", "npp"], ["column_break", "", "colb"],
    ["pagetype", "type"], ["diagrams", "off"], ["grid", "", "g"], ["no_grid", "", "ng"],
    ["titles", "center"], ["columns", "2", "col"]
  ]]
];

function insertDirectiveBlock(block, caret, selectValue = "") {
  const text = chordproInput.value;
  const lineStart = caret === 0 ? 0 : text.lastIndexOf("\n", caret - 1) + 1;
  chordproInput.setRangeText(block + "\n", lineStart, lineStart, "end");
  const offset = selectValue ? block.indexOf(selectValue) : block.indexOf("\n\n") + 1;
  if (selectValue && offset >= 0) chordproInput.setSelectionRange(lineStart + offset, lineStart + offset + selectValue.length);
  else if (offset > 0) chordproInput.setSelectionRange(lineStart + offset, lineStart + offset);
  chordproInput.focus();
  chordproInput.dispatchEvent(new Event("input", {bubbles:true}));
}

function setupDirectivePicker() {
  const dialog = document.querySelector("#directive-dialog");
  const search = document.querySelector("#directive-search");
  const list = document.querySelector("#directive-list");
  let selection = null;

  function open() {
    if (chordproInput.disabled) return;
    selection = sectionTagSelection || {start: chordproInput.selectionStart, end: chordproInput.selectionEnd};
    sectionTagSelection = null;
    sectionTagMenu.hidden = true;
    search.value = "";
    render();
    dialog.showModal();
    search.focus();
  }

  function apply(name, example) {
    const saved = selection;
    if (!saved) return;
    dialog.close();
    if (name.startsWith("start_of_")) {
      sectionTagSelection = saved;
      const [sectionName, ...selector] = name.slice(9).split("-");
      addSectionTagsToSelection(sectionName, selector.length ? "-" + selector.join("-") : "");
      return;
    }
    const value = chordproInput.value;
    const selected = value.slice(saved.start, saved.end).trim();
    const lineStart = saved.start === 0 ? 0 : value.lastIndexOf("\n", saved.start - 1) + 1;
    const nextNewline = value.indexOf("\n", saved.end);
    const lineEnd = nextNewline < 0 ? value.length : nextNewline;
    const textTag = /^(?:title|sorttitle|subtitle|artist|sortartist|composer|lyricist|copyright|album|comment|highlight|comment_italic|comment_box|tag)$/;
    if (example && selected && !/[{}\r\n]/.test(selected) && textTag.test(name) && selected === value.slice(lineStart, lineEnd).trim()) {
      chordproInput.setRangeText("{" + name + ": " + selected + "}", lineStart, lineEnd, "end");
      chordproInput.focus();
      chordproInput.dispatchEvent(new Event("input", {bubbles:true}));
      return;
    }
    insertDirectiveBlock("{" + name + (example ? ": " + example : "") + "}", saved.start, example);
  }
  function render() {
    const query = search.value.trim().toLowerCase();
    list.replaceChildren();
    for (const [group, entries] of directiveGroups) {
      const filtered = entries.filter(([name, value, alias]) => [name, alias, group].filter(Boolean).join(" ").toLowerCase().includes(query));
      if (!filtered.length) continue;
      const title = document.createElement("h3");
      title.textContent = group;
      list.append(title);
      const grid = document.createElement("div");
      grid.className = "directive-grid";
      for (const [name, example, alias] of filtered) {
        const button = document.createElement("button");
        button.className = "button button-quiet";
        button.type = "button";
        button.dataset.i18nProtected = "";
        button.textContent = name + (alias ? " (" + alias + ")" : "");
        button.onclick = () => apply(name, example);
        grid.append(button);
      }
      list.append(grid);
    }
    if (!list.childElementCount) list.textContent = "No matching tags.";
  }
  document.querySelector("#all-directives").onclick = open;
  document.querySelector("#source-directives").onclick = () => { sectionTagSelection = null; open(); };
  document.querySelector("#directive-close").onclick = () => dialog.close();
  search.oninput = render;
  document.querySelector("#directive-custom").onsubmit = event => {
    event.preventDefault();
    const name = event.target.elements.name.value.trim().toLowerCase();
    if (/^[a-z][a-z0-9_]*(?:-[a-z0-9_]+!?)?$/.test(name)) apply(name, "value");
  };
}
setupDirectivePicker();
