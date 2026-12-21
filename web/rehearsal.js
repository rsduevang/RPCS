const joinPanel = document.querySelector("#join-panel");
const joinForm = document.querySelector("#join-form");
const joinMessage = document.querySelector("#join-message");
const joinMember = document.querySelector("#join-member");
const sessionPanel = document.querySelector("#session-panel");
const connection = document.querySelector("#rehearsal-connection");
const chart = document.querySelector("#rehearsal-chart");
const noteForm = document.querySelector("#note-form");
const noteText = document.querySelector("#note-text");
const noteLocation = document.querySelector("#note-location");
const noteMessage = document.querySelector("#note-message");
const myNotes = document.querySelector("#my-notes");
const submitNoteButton = document.querySelector("#submit-note");
const cancelNoteEditButton = document.querySelector("#cancel-note-edit");
let liveMode = false;
const noteEntry = document.querySelector(".note-entry");
const personalMode = location.pathname === "/personal-session";
const personalHost = new URLSearchParams(location.search).get("host") || "";
const sessionStorageKey = personalMode ? "rpcs.personalSession." + personalHost : "rpcs.rehearsalSession";
let localProfile = null;
let sharedSongId = "";
let token = "";
let currentChartText = "";
let currentChartSong = null;
let currentChartNotes = [];
let currentNotesKey = "";
const offlineCharts = ChartCache(document.querySelector("#offline-charts"), song => {
  currentChartSong = song;
  currentChartText = RPCSChartDisplay.source(song);
  currentChartNotes = [];
  currentNotesKey = null;
  renderCurrentChart(false);
});
let bandMembers = [];
let editingNoteId = "";
let currentMemberId = "";
let masterPalette = "stage-dark";
const memberLighting = document.querySelector("#member-lighting");
const memberChordDisplay = document.querySelector("#member-chord-display");
let qrPin = new URLSearchParams(location.search).get("pin") || "";
if (personalMode) {
  try { qrPin = new URL(personalHost).searchParams.get("pin") || ""; } catch { /* Show the join error. */ }
  document.querySelector("#personal-back").hidden = false;
  document.querySelector("#personal-session-tools").hidden = false;
}
const timedScroll = TimedScroll.setupRemote(chart, () => `rpcs.member.${localProfile?.id || currentMemberId}.scroll`, personalMode ? () => request("transport") : undefined);

if (/^\d{6}$/.test(qrPin)) joinForm.elements.pin.value = qrPin;

async function loadBandMembers() {
  const previous = joinMember.value;
  try {
    let band;
    if (personalMode) {
      band = await request("settings");
      localProfile = band.local_profile?.member;
      if (!localProfile) throw new Error("Set up My profile before joining from your own library.");
    } else {
      const response = await fetch("/api/settings", { cache: "no-store" });
      if (!response.ok) throw new Error("Could not load band members.");
      band = await response.json();
      window.RPCS?.setLanguage(band.language);
    }
    document.querySelector("#rehearsal-band-name").textContent = band.name || window.RPCS?.t("Band rehearsal") || "Band rehearsal";
    bandMembers = Array.isArray(band.members) ? band.members : [];
    joinMember.replaceChildren();
    if (!bandMembers.length) {
      const option = document.createElement("option");
      option.value = "";
      option.textContent = "No members set up — ask the master";
      joinMember.append(option);
      joinMember.disabled = true;
      joinForm.querySelector("button[type=submit]").disabled = true;
      joinMessage.textContent = "The master needs to add band members in Settings before anyone can join.";
      return;
    }
    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = "Select your band profile";
    placeholder.disabled = true;
    placeholder.selected = true;
    joinMember.append(placeholder);
    for (const member of bandMembers) {
      const option = document.createElement("option");
      option.value = member.id;
      option.textContent = `${member.name} · ${member.instrument}${member.sings ? " · vocals" : ""}`;
      joinMember.append(option);
    }
    if (bandMembers.some((member) => member.id === previous)) joinMember.value = previous;
    else if (localProfile) {
      const exact = bandMembers.find(member => member.id === localProfile.id);
      const matching = bandMembers.filter(member => member.name.toLocaleLowerCase() === localProfile.name.toLocaleLowerCase() && member.instrument.toLocaleLowerCase() === localProfile.instrument.toLocaleLowerCase());
      if (exact || matching.length === 1) joinMember.value = (exact || matching[0]).id;
    }
    joinMember.disabled = false;
    joinForm.querySelector("button[type=submit]").disabled = false;
    if (!previous) joinMessage.textContent = qrPin
      ? "PIN added from the QR code. Choose your band profile and join."
      : "Choose your name and part, then enter the rehearsal PIN.";
  } catch (error) {
    joinMember.replaceChildren();
    const option = document.createElement("option");
    option.value = "";
    option.textContent = "Could not load members — retrying…";
    joinMember.append(option);
    joinMember.disabled = true;
    joinForm.querySelector("button[type=submit]").disabled = true;
    joinMessage.textContent = error.message;
  }
}

async function request(action, values = {}) {
  const response = await fetch(personalMode ? "/api/personal/session" : "/api/rehearsal", {
    method: "POST",
    signal: action === "state" ? AbortSignal.timeout?.(4500) : undefined,
    headers: { "Content-Type": "application/json", ...(personalMode ? {"X-RPCS-Personal": "1"} : {}) },
    body: JSON.stringify({ action, ...values, ...(personalMode ? {link: personalHost} : {}) }),
  });
  const data = await response.json();
  if (!response.ok) throw Object.assign(new Error(data.error || "Disconnected"), {status: response.status});
  return data;
}

function showJoin(message = "") {
  timedScroll.offline();
  joinPanel.hidden = false;
  sessionPanel.hidden = true;
  joinMessage.textContent = message;
  connection.textContent = "Not joined";
  connection.dataset.state = "offline";
}

function showSession(participant) {
  joinPanel.hidden = true;
  sessionPanel.hidden = false;
  document.querySelector("#participant-label").textContent = `${participant.name} · ${participant.instrument}`;
  if (participant.id !== currentMemberId) loadMemberDisplayPreferences(participant.id);
  connection.textContent = "Connected";
  connection.dataset.state = "online";
}

function loadMemberDisplayPreferences(memberId) {
  currentMemberId = memberId;
  let preferences = {};
  try { preferences = JSON.parse(localStorage.getItem(`rpcs.memberDisplay.${localProfile?.id || memberId}`) || "{}"); } catch { /* Use defaults if stored settings are unavailable. */ }
  const fontSize = ["16", "18", "20", "24", "28", "32"].includes(String(preferences.fontSize || "")) ? String(preferences.fontSize) : "";
  const lineSpacing = ["0", "4", "8", "10", "14", "18", "24"].includes(String(preferences.lineSpacing ?? "")) ? String(preferences.lineSpacing) : "";
  document.querySelector("#member-font-size").value = fontSize;
  document.querySelector("#member-line-spacing").value = lineSpacing;
  memberLighting.value = ["stage-dark", "bright-room"].includes(preferences.lighting) ? preferences.lighting : "follow";
  const format = preferences.chordDisplay || localProfile?.display || "follow";
  memberChordDisplay.value = ["follow", ...RPCSChartDisplay.valid].includes(format) ? format : "follow";
  applyMemberDisplayPreferences(fontSize, lineSpacing);
}

function applyMemberDisplayPreferences(fontSize = document.querySelector("#member-font-size").value, lineSpacing = document.querySelector("#member-line-spacing").value) {
  const palette = memberLighting.value === "follow" ? masterPalette : memberLighting.value;
  document.documentElement.dataset.lighting = palette;
  chart.dataset.lighting = palette;
  if (fontSize) chart.style.setProperty("--screen-font-size", `${fontSize}px`);
  else chart.style.removeProperty("--screen-font-size");
  if (lineSpacing) chart.style.setProperty("--screen-line-spacing", `${lineSpacing}px`);
  else chart.style.removeProperty("--screen-line-spacing");
}

for (const selector of ["#member-font-size", "#member-line-spacing", "#member-lighting", "#member-chord-display"]) {
  document.querySelector(selector).addEventListener("change", () => {
    if (!currentMemberId) return;
    const preferences = {
      fontSize: document.querySelector("#member-font-size").value,
      lineSpacing: document.querySelector("#member-line-spacing").value,
      lighting: memberLighting.value,
      chordDisplay: memberChordDisplay.value,
    };
    try { localStorage.setItem(`rpcs.memberDisplay.${localProfile?.id || currentMemberId}`, JSON.stringify(preferences)); } catch { /* Current settings remain active until this page is closed. */ }
    applyMemberDisplayPreferences(preferences.fontSize, preferences.lineSpacing);
    if (selector === "#member-chord-display") renderCurrentChart(true);
  });
}

function addChordPair(line, chord, lyric) {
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

function renderLyric(raw, chorus) {
  const line = document.createElement("div");
  line.className = chorus ? "chart-line chorus" : "chart-line";
  const pattern = /\[([^\]]+)\]/g;
  let cursor = 0;
  let chord = "";
  let match;
  while ((match = pattern.exec(raw))) {
    const lyric = raw.slice(cursor, match.index);
    if (lyric || chord) addChordPair(line, chord, lyric);
    chord = match[1].trim();
    cursor = pattern.lastIndex;
  }
  const tail = raw.slice(cursor);
  if (tail || chord || cursor === 0) addChordPair(line, chord, tail);
  return line;
}

function renderCurrentChart(preserve) {
  const display = RPCSChartDisplay.convert(currentChartText, RPCSChartDisplay.format(currentChartSong, memberChordDisplay.value));
  const previousLocation = noteLocation.value;
  const redraw = () => {
    renderChart(display.text, currentChartNotes);
    RPCSChartDisplay.addWarning(chart, display.warning);
    if ([...noteLocation.options].some(option => option.value === previousLocation)) noteLocation.value = previousLocation;
  };
  if (preserve) RPCSChartDisplay.preservePosition(chart, redraw);
  else redraw();
}

function renderChart(text, notes = []) {
  chart.replaceChildren();
  noteLocation.replaceChildren();
  const wholeSong = document.createElement("option");
  wholeSong.value = "Whole song";
  wholeSong.textContent = "Whole song";
  noteLocation.append(wholeSong);
  if (!text) {
    const empty = document.createElement("div");
    empty.className = "empty-preview";
    empty.textContent = "Waiting for the master to select a song…";
    chart.append(empty);
    return;
  }
  const metadata = {};
  for (const raw of text.split(/\r?\n/)) {
    const match = raw.match(/^\s*\{\s*(title|t|artist)\s*:\s*([^}]*)\}\s*$/i);
    if (match) metadata[(match[1].toLowerCase() === "t" ? "title" : match[1].toLowerCase())] ||= match[2].trim();
  }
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
  Stage.renderCues(chart, text);
  const topNotes = notes.filter((note) => !note.location || note.location === "Whole song");
  const lineNotes = new Map();
  for (const note of notes) {
    if (topNotes.includes(note)) continue;
    const bucket = lineNotes.get(note.location) || [];
    bucket.push(note);
    lineNotes.set(note.location, bucket);
  }
  function appendNoteGroup(parent, entries, headingText = "") {
    if (!entries.length) return;
    const group = document.createElement("aside");
    group.className = "chart-rehearsal-notes";
    if (headingText) {
      const heading = document.createElement("strong");
      heading.className = "chart-rehearsal-notes-heading";
      heading.textContent = headingText;
      group.append(heading);
    }
    for (const note of entries) {
      const item = document.createElement("div");
      item.className = "chart-rehearsal-note";
      const author = document.createElement("span");
      author.className = "chart-rehearsal-note-author";
      author.textContent = note.created_by === "band-leader" ? `Band leader · ${note.name || note.instrument || "Member"}` : `${note.name || "Your note"} · ${note.location || "Whole song"}`;
      const body = document.createElement("span");
      body.className = "chart-rehearsal-note-text";
      body.textContent = note.note || "";
      item.append(author, body);
      group.append(item);
    }
    parent.append(group);
  }
  appendNoteGroup(chart, topNotes, "Whole song");
  let previousSection = "";
  function appendHeading(label, section) {
    if (previousSection) {
      const gap = `Between ${previousSection} and ${section}`;
      appendNoteGroup(chart, lineNotes.get(gap) || []);
      lineNotes.delete(gap);
    }
    chart.append(label);
    appendNoteGroup(chart, lineNotes.get(section) || []);
    lineNotes.delete(section);
    previousSection = section;
  }
  let chorus = false;
  let section = "";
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
        chorus = true;
        const count = (sectionCounts.get("Chorus") || 0) + 1;
        sectionCounts.set("Chorus", count);
        section = count > 1 ? `Chorus ${count}` : "Chorus";
        sectionLine = 0;
        const label = document.createElement("div");
        label.className = "chart-section-label";
        label.textContent = section;
        appendHeading(label, section);
      } else if (["eoc", "end_of_chorus"].includes(name)) { chorus = false; section = ""; }
      else if (name.startsWith("start_of_")) {
        const rawSection = name.slice(9).replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
        if (rawSection.toLowerCase() === "verse") {
          verseNumber += 1;
          section = `Verse ${verseNumber}`;
        } else {
          const count = (sectionCounts.get(rawSection) || 0) + 1;
          sectionCounts.set(rawSection, count);
          section = count > 1 ? `${rawSection} ${count}` : rawSection;
        }
        sectionLine = 0;
        const label = document.createElement("div");
        label.className = "chart-section-label";
        label.textContent = section;
        appendHeading(label, section);
      } else if (["c", "comment", "highlight"].includes(name) && value) {
        const comment = document.createElement("div");
        comment.className = "chart-comment";
        comment.textContent = value;
        chart.append(comment);
      }
      continue;
    }
    if (!raw.trim()) { chart.append(renderLyric(raw, chorus)); continue; }
    if (section) sectionLine += 1;
    else genericLine += 1;
    const location = section ? `${section} · line ${sectionLine}` : `Line ${genericLine}`;
    appendNoteGroup(chart, lineNotes.get(location) || []);
    lineNotes.delete(location);
    const option = document.createElement("option");
    option.value = location;
    option.textContent = location;
    noteLocation.append(option);
    const line = renderLyric(raw, chorus);
    line.classList.add("note-anchorable-line");
    line.dataset.noteLocation = location;
    const addNote = document.createElement("button");
    addNote.type = "button";
    addNote.className = "line-note-button";
    addNote.dataset.noteLocation = location;
    addNote.textContent = "+ Note";
    addNote.setAttribute("aria-label", `Add a note at ${location}`);
    line.append(addNote);
    chart.append(line);
  }
  for (const [location, entries] of lineNotes) appendNoteGroup(chart, entries, location);
}

function renderNotes(notes) {
  myNotes.replaceChildren();
  for (const note of [...notes].reverse()) {
    const card = document.createElement("article");
    card.className = "my-note-card";
    const song = document.createElement("strong");
    song.textContent = note.song_title || note.song_id;
    const location = document.createElement("span");
    location.className = "my-note-location";
    location.textContent = note.location || "Whole song";
    const text = document.createElement("p");
    text.textContent = note.note;
    const status = document.createElement("span");
    status.className = "my-note-status";
    status.textContent = "Saved to your private notes";
    const edit = document.createElement("button");
    edit.type = "button";
    edit.className = "note-edit-button";
    edit.textContent = "Edit note";
    edit.addEventListener("click", () => {
      editingNoteId = note.id;
      noteText.value = note.note || "";
      const locationValue = note.location || "Whole song";
      if (![...noteLocation.options].some((option) => option.value === locationValue)) {
        const option = document.createElement("option");
        option.value = locationValue;
        option.textContent = locationValue;
        noteLocation.append(option);
      }
      noteLocation.value = locationValue;
      submitNoteButton.textContent = "Update note";
      cancelNoteEditButton.hidden = false;
      noteMessage.textContent = "Editing your private note. Changes are saved and displayed immediately.";
      noteText.focus();
      document.querySelector("#note-heading").scrollIntoView({ behavior: "smooth", block: "center" });
    });
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "note-edit-button note-delete-button";
    remove.textContent = "Delete note";
    remove.addEventListener("click", async () => {
      if (!window.confirm(window.RPCS.t(`Delete your note for ${note.song_title || window.RPCS.t("this song")}?`))) return;
      remove.disabled = true;
      try {
        await request("delete", { token, note_id: note.id });
        if (editingNoteId === note.id) {
          editingNoteId = "";
          noteText.value = "";
          submitNoteButton.textContent = "Save private note";
          cancelNoteEditButton.hidden = true;
        }
        noteMessage.textContent = "Note deleted.";
        await refreshSession();
      } catch (error) { noteMessage.textContent = error.message; remove.disabled = false; }
    });
    card.append(song, location, text, status, edit, remove);
    myNotes.append(card);
  }
}

chart.addEventListener("click", (event) => {
  const button = event.target.closest(".line-note-button");
  if (!button) return;
  noteLocation.value = button.dataset.noteLocation;
  noteText.focus();
  document.querySelector("#note-heading").scrollIntoView({ behavior: "smooth", block: "center" });
});

let refreshPending = false;
async function refreshSession() {
  if (!token || refreshPending) return;
  refreshPending = true;
  try {
    const requestedToken = token;
    const data = await request("state", { token, cache: offlineCharts.shouldRefresh(), cache_revision: offlineCharts.revision() });
    if (token !== requestedToken) return;
    offlineCharts.online(data);
    if (personalMode) localProfile = data.local_profile || localProfile;
    window.RPCS?.setLanguage(data.language);
    masterPalette = data.lighting_palette || "stage-dark";
    liveMode = data.mode !== "rehearsal";
    document.body.classList.toggle("live-join-page", liveMode);
    noteEntry.hidden = liveMode;
    sharedSongId = data.song?.id;
    document.querySelector("#personal-review-song").disabled = !data.library_song;
    const modeTitle = data.mode[0].toUpperCase() + data.mode.slice(1);
    document.querySelector(".screen-identity").textContent = window.RPCS?.t(modeTitle) || modeTitle;
    showSession(data.participant);
    applyMemberDisplayPreferences();
    const notes = (data.notes || []).filter((note) => note.song_id === data.song?.id);
    const notesKey = JSON.stringify(notes.map((note) => [note.id, note.location, note.note, note.created_by, note.visibility]));
    if (RPCSChartDisplay.source(data.song) !== currentChartText || notesKey !== currentNotesKey ||
        currentChartSong?.id !== data.song?.id || currentChartSong?.display_format !== data.song?.display_format) {
      const sameSong = currentChartSong?.id === data.song?.id;
      currentChartSong = data.song || null;
      currentChartText = RPCSChartDisplay.source(data.song);
      currentChartNotes = notes;
      currentNotesKey = notesKey;
      renderCurrentChart(sameSong);
    }
    Stage.follow(chart, data);
    timedScroll.follow(data);
    document.querySelector("#song-status").textContent = data.song
      ? `${modeTitle}: ${data.song.title}${data.song.key ? ` · Key ${data.song.key}` : ""}`
      : "Waiting for the master to select a song…";
    renderNotes(notes.filter((note) => note.participant_id === data.participant.id && note.created_by !== "band-leader" && !note.local_only));
  } catch (error) {
    timedScroll.offline();
    if (error.status !== 401) {
      offlineCharts.offline();
      connection.textContent = "Reconnecting…";
      connection.dataset.state = "offline";
      return;
    }
    offlineCharts.clear();
    token = "";
    try { localStorage.removeItem(sessionStorageKey); } catch { /* Local recovery is optional. */ }
    showJoin(error.message);
  } finally {
    refreshPending = false;
  }
}

joinForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const submit = joinForm.querySelector("button[type=submit]");
  const values = Object.fromEntries(new FormData(joinForm));
  values.pin = values.pin.trim();
  submit.disabled = true;
  joinMessage.textContent = "Joining…";
  try {
    const data = await request("join", values);
    if (personalMode) localProfile = data.local_profile || localProfile;
    token = data.token;
    try { localStorage.setItem(sessionStorageKey, token); } catch { /* Session remains in memory. */ }
    showSession(data.participant);
    currentChartSong = data.song || null;
    currentChartText = RPCSChartDisplay.source(data.song);
    currentChartNotes = (data.notes || []).filter((note) => note.song_id === data.song?.id);
    currentNotesKey = "";
    renderCurrentChart(false);
    await refreshSession();
  } catch (error) {
    joinMessage.textContent = error.message;
  } finally { submit.disabled = false; }
});

noteForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const submit = noteForm.querySelector("button[type=submit]");
  submit.disabled = true;
  noteMessage.textContent = "Saving note…";
  try {
    if (editingNoteId) {
      await request("edit", { token, note_id: editingNoteId, note: noteText.value, location: noteLocation.value });
      editingNoteId = "";
      submitNoteButton.textContent = "Save private note";
      cancelNoteEditButton.hidden = true;
      noteMessage.textContent = "Private note updated and shown on your chart.";
    } else {
      await request("submit", { token, song_id: sharedSongId, note: noteText.value, location: noteLocation.value });
      noteMessage.textContent = "Private note saved and shown on your chart.";
    }
    noteText.value = "";
    await refreshSession();
    document.querySelector("#my-notes").scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (error) { noteMessage.textContent = error.message; }
  finally { submit.disabled = false; }
});

cancelNoteEditButton.addEventListener("click", () => {
  editingNoteId = "";
  noteText.value = "";
  submitNoteButton.textContent = "Save private note";
  cancelNoteEditButton.hidden = true;
  noteMessage.textContent = "Edit cancelled.";
});

document.querySelector("#leave-session").addEventListener("click", () => {
  offlineCharts.clear();
  if (token) request("leave", { token }).catch(() => {});
  token = "";
  try { localStorage.removeItem(sessionStorageKey); } catch { /* Ignore unavailable storage. */ }
  currentChartText = "";
  currentChartSong = null;
  currentChartNotes = [];
  currentNotesKey = "";
  showJoin("You left the rehearsal session.");
});
document.querySelector("#personal-review-song").onclick = async () => {
  const button = document.querySelector("#personal-review-song");
  const status = document.querySelector("#personal-review-status");
  button.disabled = true;
  try {
    const data = await request("review", {token, song_id: sharedSongId});
    sessionStorage.setItem("rpcs.personalReview", JSON.stringify(data.archive));
    await request("leave", {token});
    localStorage.removeItem(sessionStorageKey);
    location.href = "/?personal-review=1";
  } catch (error) { status.textContent = error.message; button.disabled = false; }
};
document.querySelector("#personal-back").onclick = async event => {
  event.preventDefault();
  if (token) {
    try { await request("leave", {token}); } catch { /* Return even when the host is offline. */ }
    localStorage.removeItem(sessionStorageKey);
  }
  location.href = "/";
};

try { token = localStorage.getItem(sessionStorageKey) || ""; } catch { token = ""; }
loadBandMembers();
if (token) refreshSession();
else showJoin();
setInterval(refreshSession, 2500);
setInterval(() => { if (!token && !joinPanel.hidden) loadBandMembers(); }, 10000);
