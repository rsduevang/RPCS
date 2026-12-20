const chart = document.querySelector("#screen-chart");
const connectionStatus = document.querySelector("#connection-status");
const versionBadge = document.querySelector("#app-version");
const changelogDialog = document.querySelector("#changelog-dialog");
const changelogEntries = document.querySelector("#changelog-entries");
const changelogVersion = document.querySelector("#changelog-version");
let renderedSongId = null;
let currentSongText = "";
let currentSong = null;
let currentNotes = [];
let lastNotesKey = "";
let lastRenderedMemberId = "";
let masterPalette = "stage-dark";
let screenPreferences = { chordDisplay: "follow", format: "stacked", lighting: "follow", memberId: "", fontSize: "", lineSpacing: "" };
let rehearsalToken = "";
let editingPrivateNoteId = "";
let lastPrivateNotesKey = "";
const offlineCharts = ChartCache(document.querySelector("#offline-charts"), song => {
  currentSong = song;
  currentSongText = RPCSChartDisplay.source(song);
  currentNotes = [];
  renderedSongId = null;
  renderCurrentSong(false);
});

const screenId = decodeURIComponent(location.pathname.split("/").filter(Boolean).slice(1).join("/") || "Local screen");
const timedScroll = TimedScroll.setupRemote(chart, `rpcs.screen.${screenId}.scroll`);
document.querySelector("#screen-identity").textContent = screenId;
const preferenceKey = `rpcs.screen.${screenId}.preferences`;
const privateNoteSessionKey = `rpcs.screen.${screenId}.private-note-session`;
try {
  const saved = JSON.parse(localStorage.getItem(preferenceKey) || "null");
  if (["follow", ...RPCSChartDisplay.valid].includes(saved?.chordDisplay)) screenPreferences.chordDisplay = saved.chordDisplay;
  if (["stacked", "inline"].includes(saved?.format)) screenPreferences.format = saved.format;
  if (["follow", "stage-dark", "bright-room"].includes(saved?.lighting)) screenPreferences.lighting = saved.lighting;
  if (typeof saved?.memberId === "string") screenPreferences.memberId = saved.memberId;
  if (["", "16", "18", "20", "24", "28", "32"].includes(String(saved?.fontSize ?? ""))) screenPreferences.fontSize = String(saved?.fontSize ?? "");
  if (["", "0", "4", "8", "10", "14", "18", "24"].includes(String(saved?.lineSpacing ?? ""))) screenPreferences.lineSpacing = String(saved?.lineSpacing ?? "");
} catch { /* Use stage-friendly defaults when browser storage is unavailable. */ }
document.querySelector("#screen-format").value = screenPreferences.format;
document.querySelector("#screen-chord-display").value = screenPreferences.chordDisplay;
document.querySelector("#screen-lighting").value = screenPreferences.lighting;
document.querySelector("#screen-member-profile").value = screenPreferences.memberId;
document.querySelector("#screen-font-size").value = screenPreferences.fontSize || "";
document.querySelector("#screen-line-spacing").value = screenPreferences.lineSpacing || "";

let bandMembers = [];
async function loadBandProfiles() {
  try {
    const response = await fetch("/api/settings", { cache: "no-store" });
    if (!response.ok) return;
    const band = await response.json();
    bandMembers = Array.isArray(band.members) ? band.members : [];
    window.RPCS?.setLanguage(band.language);
    const select = document.querySelector("#screen-member-profile");
    select.replaceChildren();
    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = bandMembers.length ? "Choose a band member" : "Set up members on the master";
    select.append(placeholder);
    for (const member of bandMembers) {
      const option = document.createElement("option");
      option.value = member.id;
      option.textContent = `${member.name} · ${member.instrument}${member.sings ? " · vocals" : ""}`;
      select.append(option);
    }
    select.value = bandMembers.some((member) => member.id === screenPreferences.memberId) ? screenPreferences.memberId : "";
    if (select.value !== screenPreferences.memberId) screenPreferences.memberId = select.value;
    applyScreenIdentity();
  } catch { /* The display remains usable if profile loading is temporarily unavailable. */ }
}

function applyScreenIdentity() {
  const member = bandMembers.find((entry) => entry.id === screenPreferences.memberId);
  document.querySelector("#screen-identity").textContent = member ? `${member.name} · ${member.instrument}${member.sings ? " · vocals" : ""}` : screenId;
}

function saveScreenPreferences() {
  const previousMemberId = screenPreferences.memberId;
  const previousFormat = screenPreferences.format;
  const previousChordDisplay = screenPreferences.chordDisplay;
  screenPreferences = {
    chordDisplay: document.querySelector("#screen-chord-display").value,
    format: document.querySelector("#screen-format").value,
    lighting: document.querySelector("#screen-lighting").value,
    memberId: document.querySelector("#screen-member-profile").value,
    fontSize: document.querySelector("#screen-font-size").value,
    lineSpacing: document.querySelector("#screen-line-spacing").value,
  };
  try { localStorage.setItem(preferenceKey, JSON.stringify(screenPreferences)); } catch { /* Keep current in-memory choices. */ }
  if (previousMemberId !== screenPreferences.memberId) {
    offlineCharts.clear();
    currentNotes = [];
    lastNotesKey = "";
    lastPrivateNotesKey = "";
    editingPrivateNoteId = "";
    rehearsalToken = "";
    try { localStorage.removeItem(privateNoteSessionKey); } catch { /* Local recovery is optional. */ }
    document.querySelector("#private-notes-join").disabled = !screenPreferences.memberId;
    document.querySelector("#private-notes-status").textContent = screenPreferences.memberId
      ? "Enter the current rehearsal PIN to manage private notes."
      : "Choose your musician profile in Display settings first.";
  }
  applyScreenPreferences();
  applyScreenIdentity();
  if (currentSongText && (previousFormat !== screenPreferences.format || previousChordDisplay !== screenPreferences.chordDisplay || previousMemberId !== screenPreferences.memberId)) {
    renderCurrentSong(true);
  }
  if (previousMemberId !== screenPreferences.memberId) pollMaster();
}

function applyScreenPreferences() {
  const palette = screenPreferences.lighting === "follow" ? masterPalette : screenPreferences.lighting;
  document.documentElement.dataset.lighting = palette;
  chart.dataset.lighting = palette;
  if (screenPreferences.fontSize) chart.style.setProperty("--screen-font-size", `${screenPreferences.fontSize}px`);
  else chart.style.removeProperty("--screen-font-size");
  if (screenPreferences.lineSpacing) chart.style.setProperty("--screen-line-spacing", `${screenPreferences.lineSpacing}px`);
  else chart.style.removeProperty("--screen-line-spacing");
}

function parseMetadata(text) {
  const result = { title: "", artist: "", key: "" };
  for (const line of text.split(/\r?\n/)) {
    const match = line.match(/^\s*\{\s*(title|t|artist|key)\s*:\s*([^}]*)\}\s*$/i);
    if (match) {
      const field = match[1].toLowerCase() === "t" ? "title" : match[1].toLowerCase();
      if (!result[field]) result[field] = match[2].trim();
    }
  }
  return result;
}

function setLocalizedSectionLabel(element, section) {
  const match = String(section).match(/^(.*?)(?:\s+(\d+))?$/);
  const label = match?.[1] || String(section);
  const count = match?.[2] || "";
  element.dataset.sectionLabel = label;
  if (count) element.dataset.sectionCount = count;
  element.textContent = `${window.RPCS?.t(label) || label}${count ? ` ${count}` : ""}`;
}

function addChordPair(line, chord, lyric, format) {
  const pair = document.createElement("span");
  pair.className = format === "inline" ? "chart-pair inline" : "chart-pair";
  const chordNode = document.createElement("span");
  chordNode.className = "chart-chord";
  chordNode.textContent = format === "inline" && chord ? `${chord} ` : chord;
  const lyricNode = document.createElement("span");
  lyricNode.className = "chart-lyric";
  lyricNode.textContent = lyric || "\u00a0";
  pair.append(chordNode, lyricNode);
  line.append(pair);
}

function lyricLine(raw, chorus, format) {
  const line = document.createElement("div");
  line.className = chorus ? "chart-line chorus" : "chart-line";
  const pattern = /\[([^\]]+)\]/g;
  let cursor = 0;
  let activeChord = "";
  let match;
  while ((match = pattern.exec(raw))) {
    const lyric = raw.slice(cursor, match.index);
    if (lyric || activeChord) addChordPair(line, activeChord, lyric, format);
    activeChord = match[1].trim();
    cursor = pattern.lastIndex;
  }
  const tail = raw.slice(cursor);
  if (tail || activeChord || cursor === 0) addChordPair(line, activeChord, tail, format);
  return line;
}

function renderCurrentSong(preserve) {
  const display = RPCSChartDisplay.convert(currentSongText, RPCSChartDisplay.format(currentSong, screenPreferences.chordDisplay));
  const redraw = () => {
    renderChart(display.text, screenPreferences.format, currentNotes);
    RPCSChartDisplay.addWarning(chart, display.warning);
  };
  if (preserve) RPCSChartDisplay.preservePosition(chart, redraw);
  else redraw();
}

function renderChart(text, format = "stacked", notes = []) {
  const metadata = parseMetadata(text);
  chart.replaceChildren();
  if (metadata.title) {
    const title = document.createElement("h1");
    title.className = "chart-title";
    title.textContent = metadata.title;
    chart.append(title);
  }
  if (metadata.artist) {
    const artist = document.createElement("p");
    artist.className = "chart-artist";
    artist.textContent = metadata.artist;
    chart.append(artist);
  }
  if (metadata.key) {
    const key = document.createElement("p");
    key.className = "chart-key";
    key.textContent = `Key ${metadata.key}`;
    chart.append(key);
  }
  Stage.renderCues(chart, text);
  const topNotes = notes.filter((note) => !note.location || note.location === "Whole song");
  const lineNotes = new Map();
  for (const note of notes) {
    if (topNotes.includes(note)) continue;
    const bucket = lineNotes.get(note.location) || [];
    bucket.push(note);
    lineNotes.set(note.location, bucket);
  }
  const appendNotes = (entries, heading = "", parent = chart) => {
    if (!entries.length) return;
    const group = document.createElement("aside");
    group.className = "screen-note-group";
    if (heading) {
      const label = document.createElement("strong");
      label.className = "screen-note-heading";
      label.textContent = heading;
      group.append(label);
    }
    for (const note of entries) {
      const item = document.createElement("div");
      item.className = "screen-note";
      const author = document.createElement("span");
      author.className = "screen-note-author";
      author.textContent = note.created_by === "band-leader" ? "Band leader" : "Your private note";
      const body = document.createElement("span");
      body.className = "screen-note-text";
      body.textContent = note.note || "";
      item.append(author, body);
      group.append(item);
    }
    parent.append(group);
  };
  appendNotes(topNotes, "Whole song");
  let chorus = false;
  let chorusBlock = null;
  let section = "";
  let lastSection = "";
  let sectionLine = 0;
  let verseNumber = 0;
  let genericLine = 0;
  const sectionCounts = new Map();
  for (const raw of text.split(/\r?\n/)) {
    const directive = raw.trim().match(/^\{\s*([^}:]+)\s*(?::\s*([^}]*))?\s*\}$/);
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
          const gap = document.createElement("div");
          gap.className = "chart-section-gap";
          gap.dataset.noteLocation = `Between ${previousSection} and ${section}`;
          appendNotes(lineNotes.get(gap.dataset.noteLocation) || [], "", gap);
          chart.append(gap);
        }
        lastSection = section;
        sectionLine = 0;
        const label = document.createElement("div");
        label.className = "chart-section-label";
        label.dataset.noteLocation = section;
        setLocalizedSectionLabel(label, section);
        chart.append(label);
        chorusBlock = document.createElement("div");
        chorusBlock.className = "chart-chorus";
        chart.append(chorusBlock);
        appendNotes(lineNotes.get(section) || [], "", chorusBlock);
      } else if (["eoc", "end_of_chorus"].includes(name)) { lastSection = section || lastSection; chorus = false; section = ""; chorusBlock = null; }
      else if (name.startsWith("start_of_")) {
        const previousSection = section || lastSection;
        chorus = false;
        chorusBlock = null;
        const rawSection = name.slice(9).replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
        if (rawSection.toLowerCase() === "verse") {
          verseNumber += 1;
          section = `Verse ${verseNumber}`;
        } else {
          const count = (sectionCounts.get(rawSection) || 0) + 1;
          sectionCounts.set(rawSection, count);
          section = count > 1 ? `${rawSection} ${count}` : rawSection;
        }
        if (previousSection && previousSection !== section) {
          const gap = document.createElement("div");
          gap.className = "chart-section-gap";
          gap.dataset.noteLocation = `Between ${previousSection} and ${section}`;
          appendNotes(lineNotes.get(gap.dataset.noteLocation) || [], "", gap);
          chart.append(gap);
        }
        lastSection = section;
        sectionLine = 0;
        const label = document.createElement("div");
        label.className = "chart-section-label";
        label.dataset.noteLocation = section;
        setLocalizedSectionLabel(label, section);
        chart.append(label);
        appendNotes(lineNotes.get(section) || []);
      } else if (["c", "comment", "highlight"].includes(name) && value && !value.startsWith("MIDI notes")) {
        const comment = document.createElement("div");
        comment.className = "chart-comment";
        comment.textContent = value;
        chart.append(comment);
      }
      continue;
    }
    if (/^\s*\{[^}]*\}\s*$/.test(raw)) continue;
    let location = "";
    if (raw.trim()) {
      if (section) sectionLine += 1;
      else genericLine += 1;
      location = section ? `${section} · line ${sectionLine}` : `Line ${genericLine}`;
      appendNotes(lineNotes.get(location) || [], "", chorusBlock || chart);
    }
    const renderedLine = lyricLine(raw, chorus, format);
    if (location) renderedLine.dataset.noteLocation = location;
    (chorusBlock || chart).append(renderedLine);
  }
  const placed = new Set(Array.from(chart.querySelectorAll("[data-note-location]"), node => node.dataset.noteLocation));
  for (const [location, entries] of lineNotes) {
    if (!placed.has(location)) appendNotes(entries, location);
  }
}

async function rehearsalRequest(action, values = {}) {
  const response = await fetch("/api/rehearsal", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action, token: rehearsalToken, ...values }),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status}).`);
  return data;
}

function memberNoteToken() {
  if (rehearsalToken) return rehearsalToken;
  try {
    const saved = JSON.parse(localStorage.getItem(privateNoteSessionKey) || "null");
    if (saved?.memberId === screenPreferences.memberId && typeof saved.token === "string") return saved.token;
  } catch { /* Private note visibility falls back to public notes only. */ }
  return "";
}

function locationsIn(text) {
  const locations = ["Whole song"];
  let section = "";
  let lastSection = "";
  let sectionLine = 0;
  let verse = 0;
  let genericLine = 0;
  const counts = new Map();
  for (const raw of text.split(/\r?\n/)) {
    const directive = raw.trim().match(/^\{\s*([^}:]+)\s*(?::\s*([^}]*))?\s*\}$/);
    if (directive) {
      const name = directive[1].trim().toLowerCase();
      if (["eoc", "end_of_chorus"].includes(name)) { lastSection = section || lastSection; section = ""; }
      else if (["soc", "start_of_chorus"].includes(name)) {
        const previousSection = section || lastSection;
        const label = "Chorus";
        const count = (counts.get(label) || 0) + 1;
        counts.set(label, count);
        section = count > 1 ? `${label} ${count}` : label;
        if (previousSection && previousSection !== section) locations.push(`Between ${previousSection} and ${section}`);
        lastSection = section;
        sectionLine = 0;
      } else if (name.startsWith("start_of_")) {
        const previousSection = section || lastSection;
        const label = name.slice(9).replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
        if (label.toLowerCase() === "verse") {
          verse += 1;
          section = `Verse ${verse}`;
        } else {
          const count = (counts.get(label) || 0) + 1;
          counts.set(label, count);
          section = count > 1 ? `${label} ${count}` : label;
        }
        if (previousSection && previousSection !== section) locations.push(`Between ${previousSection} and ${section}`);
        lastSection = section;
        sectionLine = 0;
      }
      continue;
    }
    if (!raw.trim() || /^\s*\{[^}]*\}\s*$/.test(raw)) continue;
    if (section) sectionLine += 1;
    else genericLine += 1;
    locations.push(section ? `${section} · line ${sectionLine}` : `Line ${genericLine}`);
  }
  return locations;
}

function renderPrivateNotes(notes, participantId) {
  const list = document.querySelector("#private-note-list");
  list.replaceChildren();
  const ownNotes = notes.filter((note) => note.participant_id === participantId && note.created_by !== "band-leader");
  if (!ownNotes.length) {
    const empty = document.createElement("p");
    empty.textContent = "No private notes for this song yet.";
    list.append(empty);
    return;
  }
  for (const note of ownNotes) {
    const item = document.createElement("article");
    item.className = "private-note-item";
    const detail = document.createElement("strong");
    detail.textContent = note.location || "Whole song";
    const body = document.createElement("p");
    body.textContent = note.note || "";
    const edit = document.createElement("button");
    edit.type = "button";
    edit.textContent = "Edit";
    edit.addEventListener("click", () => {
      editingPrivateNoteId = note.id;
      document.querySelector("#private-note-text").value = note.note || "";
      document.querySelector("#private-note-location").value = note.location || "Whole song";
      document.querySelector("#private-note-form button[type=submit]").textContent = "Update private note";
      document.querySelector("#cancel-private-note-edit").hidden = false;
    });
    const remove = document.createElement("button");
    remove.type = "button";
    remove.textContent = "Delete";
    remove.addEventListener("click", async () => {
      remove.disabled = true;
      try {
        await rehearsalRequest("delete", { note_id: note.id });
        if (editingPrivateNoteId === note.id) {
          editingPrivateNoteId = "";
          document.querySelector("#private-note-text").value = "";
          document.querySelector("#private-note-form button[type=submit]").textContent = "Save private note";
          document.querySelector("#cancel-private-note-edit").hidden = true;
        }
        await refreshPrivateNotes();
        document.querySelector("#private-notes-status").textContent = "Private note deleted.";
      } catch (error) {
        document.querySelector("#private-notes-status").textContent = error.message;
        remove.disabled = false;
      }
    });
    item.append(detail, body, edit, remove);
    list.append(item);
  }
}

async function refreshPrivateNotes() {
  if (!rehearsalToken) return;
  const data = await rehearsalRequest("state");
  const notes = data.notes || [];
  const key = JSON.stringify([data.song?.id || "", data.participant.id, notes.map((note) => [note.id, note.location, note.note, note.created_by])]);
  if (key === lastPrivateNotesKey) return;
  lastPrivateNotesKey = key;
  document.querySelector("#private-notes-song").textContent = data.song
    ? `Rehearsal song: ${data.song.title}. Notes save immediately and are private to your member profile.`
    : "The leader has not selected a rehearsal song yet.";
  const locationSelect = document.querySelector("#private-note-location");
  const selectedLocation = locationSelect.value;
  locationSelect.replaceChildren();
  for (const location of locationsIn(data.song?.text || "")) {
    const option = document.createElement("option");
    option.value = location;
    option.textContent = location;
    locationSelect.append(option);
  }
  if ([...locationSelect.options].some((option) => option.value === selectedLocation)) locationSelect.value = selectedLocation;
  renderPrivateNotes(notes, data.participant.id);
  document.querySelector("#private-note-form").hidden = !data.song;
  document.querySelector("#private-notes-status").textContent = "Connected. Your notes are saved automatically and need no approval.";
}

document.querySelector("#open-private-notes").addEventListener("click", async () => {
  const dialog = document.querySelector("#private-notes-dialog");
  dialog.showModal();
  lastPrivateNotesKey = "";
  document.querySelector("#private-notes-status").textContent = screenPreferences.memberId
    ? "Enter the current rehearsal PIN to manage private notes."
    : "Choose your musician profile in Display settings first.";
  document.querySelector("#private-notes-join").disabled = !screenPreferences.memberId;
  if (!rehearsalToken) {
    try {
      const saved = JSON.parse(localStorage.getItem(privateNoteSessionKey) || "null");
      rehearsalToken = saved?.memberId === screenPreferences.memberId && typeof saved.token === "string" ? saved.token : "";
    } catch { rehearsalToken = ""; }
  }
  if (rehearsalToken) {
    try {
      await refreshPrivateNotes();
      document.querySelector("#private-notes-join").textContent = "Reconnect to rehearsal";
    } catch {
      rehearsalToken = "";
      try { localStorage.removeItem(privateNoteSessionKey); } catch { /* Local recovery is optional. */ }
    }
  }
});

document.querySelector("#close-private-notes").addEventListener("click", () => document.querySelector("#private-notes-dialog").close());
document.querySelector("#private-notes-join").addEventListener("click", async () => {
  const status = document.querySelector("#private-notes-status");
  if (!screenPreferences.memberId) { status.textContent = "Choose your musician profile in Display settings first."; return; }
  status.textContent = "Connecting…";
  try {
    const response = await fetch("/api/rehearsal", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "join", member_id: screenPreferences.memberId, pin: document.querySelector("#private-notes-pin").value.trim() }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not join rehearsal.");
    rehearsalToken = data.token;
    try { localStorage.setItem(privateNoteSessionKey, JSON.stringify({ memberId: screenPreferences.memberId, token: rehearsalToken })); } catch { /* Keep this session in memory. */ }
    document.querySelector("#private-notes-join").textContent = "Reconnect to rehearsal";
    await refreshPrivateNotes();
  } catch (error) { status.textContent = error.message; }
});

document.querySelector("#private-note-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const status = document.querySelector("#private-notes-status");
  const values = { note: document.querySelector("#private-note-text").value, location: document.querySelector("#private-note-location").value };
  try {
    await rehearsalRequest(editingPrivateNoteId ? "edit" : "submit", editingPrivateNoteId ? { ...values, note_id: editingPrivateNoteId } : values);
    editingPrivateNoteId = "";
    document.querySelector("#private-note-text").value = "";
    document.querySelector("#private-note-form button[type=submit]").textContent = "Save private note";
    document.querySelector("#cancel-private-note-edit").hidden = true;
    await refreshPrivateNotes();
  } catch (error) { status.textContent = error.message; }
});

document.querySelector("#cancel-private-note-edit").addEventListener("click", () => {
  editingPrivateNoteId = "";
  document.querySelector("#private-note-text").value = "";
  document.querySelector("#private-note-form button[type=submit]").textContent = "Save private note";
  document.querySelector("#cancel-private-note-edit").hidden = true;
});

let deviceKey = "";
try {
  const name = "rpcs.device." + screenId;
  deviceKey = localStorage.getItem(name) || Array.from(crypto.getRandomValues(new Uint8Array(32)), byte => byte.toString(16).padStart(2, "0")).join("");
  localStorage.setItem(name, deviceKey);
} catch { /* Without browser storage only the PIN session is available. */ }
let pairedId = "";
let pollPending = false;
async function pollMaster() {
  if (pollPending) return;
  pollPending = true;
  try {
    const response = await fetch(`/api/live?screen_id=${encodeURIComponent(screenId)}&member_id=${encodeURIComponent(screenPreferences.memberId)}&cache=${offlineCharts.shouldRefresh() ? "1" : "0"}&cache_revision=${offlineCharts.revision()}`, {
      cache: "no-store",
      signal: AbortSignal.timeout?.(3500),
      headers: {"X-RPCS-Session": memberNoteToken(), "X-RPCS-Device": deviceKey},
    });
    if (!response.ok) throw new Error("Master is unavailable");
    const data = await response.json();
    offlineCharts.online(data);
    window.RPCS?.setLanguage(data.language);
    document.querySelector("#screen-band-name").textContent = data.band_name || "Band setup";
    connectionStatus.dataset.state = "online";
    const paired = data.pairing?.member;
    const profile = document.querySelector("#screen-member-profile");
    profile.disabled = Boolean(paired);
    if (pairedId !== (paired?.id || "")) {
      pairedId = paired?.id || "";
      screenPreferences.memberId = pairedId;
      profile.value = pairedId;
      rehearsalToken = "";
      renderedSongId = null;
      applyScreenIdentity();
    }
    if (paired) document.querySelector("#screen-identity").textContent = paired.name + " · " + paired.instrument;
    connectionStatus.textContent = [data.mode, paired ? "Paired" : data.pairing?.code].filter(Boolean).join(" · ");
    versionBadge.textContent = `v${data.version || "0.1.0-dev"}`;
    masterPalette = data.lighting_palette || "stage-dark";
    applyScreenPreferences();
    if (rehearsalToken && document.querySelector("#private-notes-dialog").open) {
      try { await refreshPrivateNotes(); } catch {
        rehearsalToken = "";
        try { localStorage.removeItem(privateNoteSessionKey); } catch { /* Local recovery is optional. */ }
        document.querySelector("#private-notes-status").textContent = "Rehearsal ended. Enter the new PIN to manage notes again.";
      }
    }
    const memberChanged = lastRenderedMemberId !== screenPreferences.memberId;
    const notes = Array.isArray(data.notes) ? data.notes : [];
    const notesKey = JSON.stringify(notes.map((note) => [note.id, note.location, note.note, note.created_by, note.visibility]));
    const songId = data.song?.id || "";
    if (memberChanged || songId !== renderedSongId || notesKey !== lastNotesKey || currentSongText !== RPCSChartDisplay.source(data.song) || currentSong?.display_format !== data.song?.display_format) {
      const sameSong = songId === renderedSongId;
      renderedSongId = songId;
      lastNotesKey = notesKey;
      lastRenderedMemberId = screenPreferences.memberId;
      currentNotes = notes;
      if (data.song) {
        currentSong = data.song;
        currentSongText = RPCSChartDisplay.source(data.song);
        renderCurrentSong(sameSong);
      }
      else {
        currentSongText = "";
        currentSong = null;
        currentNotes = [];
        chart.replaceChildren();
        const empty = document.createElement("div");
        empty.className = "empty-preview";
        empty.textContent = "Waiting for the master to select a song…";
        chart.append(empty);
      }
    }
    Stage.follow(chart, data);
    timedScroll.follow(data);
  } catch {
    timedScroll.offline();
    offlineCharts.offline();
    connectionStatus.dataset.state = "offline";
    connectionStatus.textContent = "Reconnecting…";
  } finally {
    pollPending = false;
  }
}

async function loadChangelog() {
  changelogEntries.textContent = "Loading…";
  try {
    const response = await fetch("/api/changelog", { cache: "no-store" });
    const data = await response.json();
    changelogVersion.textContent = `Installed version: v${data.version}`;
    versionBadge.textContent = `v${data.version}`;
    changelogEntries.replaceChildren();
    for (const entry of data.entries || []) {
      const section = document.createElement("section");
      section.dataset.i18nProtected = "";
      const heading = document.createElement("h3");
      heading.textContent = entry.heading;
      section.append(heading);
      for (const group of entry.sections || []) {
        const label = document.createElement("h4");
        label.textContent = group.heading;
        section.append(label);
        const list = document.createElement("ul");
        for (const change of group.changes || []) {
          const item = document.createElement("li");
          item.textContent = change;
          list.append(item);
        }
        section.append(list);
      }
      changelogEntries.append(section);
    }
  } catch {
    changelogEntries.textContent = "Could not load the local changelog.";
  }
}

document.querySelector("#open-changelog").addEventListener("click", () => {
  changelogDialog.showModal();
  loadChangelog();
});
document.querySelector("#close-changelog").addEventListener("click", () => changelogDialog.close());
document.querySelector("#open-settings").addEventListener("click", () => document.querySelector("#settings-dialog").showModal());
document.querySelector("#close-settings").addEventListener("click", () => document.querySelector("#settings-dialog").close());
document.querySelector("#screen-format").addEventListener("change", saveScreenPreferences);
document.querySelector("#screen-chord-display").addEventListener("change", saveScreenPreferences);
document.querySelector("#screen-lighting").addEventListener("change", saveScreenPreferences);
document.querySelector("#screen-member-profile").addEventListener("change", saveScreenPreferences);
document.querySelector("#screen-font-size").addEventListener("change", saveScreenPreferences);
document.querySelector("#screen-line-spacing").addEventListener("change", saveScreenPreferences);
applyScreenPreferences();
loadBandProfiles();
pollMaster();
loadChangelog();
setInterval(pollMaster, 1000);
