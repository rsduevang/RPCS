const chart = document.querySelector("#screen-chart");
const connectionStatus = document.querySelector("#connection-status");
const versionBadge = document.querySelector("#app-version");
const changelogDialog = document.querySelector("#changelog-dialog");
const changelogEntries = document.querySelector("#changelog-entries");
const changelogVersion = document.querySelector("#changelog-version");
let lastRevision = -1;
let currentSongText = "";
let currentNotes = [];
let lastNotesKey = "";
let lastRenderedMemberId = "";
let masterPalette = "stage-dark";
let screenPreferences = { format: "stacked", lighting: "follow", memberId: "", fontSize: "", lineSpacing: "" };

const screenId = decodeURIComponent(location.pathname.split("/").filter(Boolean).slice(1).join("/") || "Local screen");
document.querySelector("#screen-identity").textContent = screenId;
const preferenceKey = `rpcs.screen.${screenId}.preferences`;
try {
  const saved = JSON.parse(localStorage.getItem(preferenceKey) || "null");
  if (["stacked", "inline"].includes(saved?.format)) screenPreferences.format = saved.format;
  if (["follow", "stage-dark", "bright-room"].includes(saved?.lighting)) screenPreferences.lighting = saved.lighting;
  if (typeof saved?.memberId === "string") screenPreferences.memberId = saved.memberId;
  if (["", "16", "18", "20", "24", "28", "32"].includes(String(saved?.fontSize ?? ""))) screenPreferences.fontSize = String(saved?.fontSize ?? "");
  if (["", "0", "4", "8", "10", "14", "18", "24"].includes(String(saved?.lineSpacing ?? ""))) screenPreferences.lineSpacing = String(saved?.lineSpacing ?? "");
} catch { /* Use stage-friendly defaults when browser storage is unavailable. */ }
document.querySelector("#screen-format").value = screenPreferences.format;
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
  screenPreferences = {
    format: document.querySelector("#screen-format").value,
    lighting: document.querySelector("#screen-lighting").value,
    memberId: document.querySelector("#screen-member-profile").value,
    fontSize: document.querySelector("#screen-font-size").value,
    lineSpacing: document.querySelector("#screen-line-spacing").value,
  };
  try { localStorage.setItem(preferenceKey, JSON.stringify(screenPreferences)); } catch { /* Keep current in-memory choices. */ }
  if (previousMemberId !== screenPreferences.memberId) {
    currentNotes = [];
    lastNotesKey = "";
  }
  applyScreenPreferences();
  applyScreenIdentity();
  if (currentSongText) renderChart(currentSongText, screenPreferences.format, currentNotes);
  if (previousMemberId !== screenPreferences.memberId) pollMaster();
}

function applyScreenPreferences() {
  const palette = screenPreferences.lighting === "follow" ? masterPalette : screenPreferences.lighting;
  chart.dataset.lighting = palette;
  if (screenPreferences.fontSize) chart.style.setProperty("--screen-font-size", `${screenPreferences.fontSize}px`);
  else chart.style.removeProperty("--screen-font-size");
  if (screenPreferences.lineSpacing) chart.style.setProperty("--screen-line-spacing", `${screenPreferences.lineSpacing}px`);
  else chart.style.removeProperty("--screen-line-spacing");
}

function parseMetadata(text) {
  const result = { title: "", artist: "" };
  for (const line of text.split(/\r?\n/)) {
    const match = line.match(/^\s*\{\s*(title|t|artist)\s*:\s*([^}]*)\}\s*$/i);
    if (match) {
      const field = match[1].toLowerCase() === "t" ? "title" : match[1].toLowerCase();
      if (!result[field]) result[field] = match[2].trim();
    }
  }
  return result;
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
  const topNotes = notes.filter((note) => note.created_by === "band-leader" || !note.location || note.location === "Whole song");
  const lineNotes = new Map();
  for (const note of notes) {
    if (topNotes.includes(note)) continue;
    const bucket = lineNotes.get(note.location) || [];
    bucket.push(note);
    lineNotes.set(note.location, bucket);
  }
  const appendNotes = (entries, heading = "") => {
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
    chart.append(group);
  };
  appendNotes(topNotes, "Whole song & band leader notes");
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
        label.textContent = "Chorus";
        chart.append(label);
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
        chart.append(label);
      } else if (["c", "comment"].includes(name) && value && !value.startsWith("MIDI notes")) {
        const comment = document.createElement("div");
        comment.className = "chart-comment";
        comment.textContent = value;
        chart.append(comment);
      }
      continue;
    }
    if (/^\s*\{[^}]*\}\s*$/.test(raw)) continue;
    if (raw.trim()) {
      if (section) sectionLine += 1;
      else genericLine += 1;
      const location = section ? `${section} · line ${sectionLine}` : `Line ${genericLine}`;
      appendNotes(lineNotes.get(location) || []);
    }
    chart.append(lyricLine(raw, chorus, format));
  }
}

async function pollMaster() {
  try {
    const response = await fetch(`/api/live?screen_id=${encodeURIComponent(screenId)}&member_id=${encodeURIComponent(screenPreferences.memberId)}`, { cache: "no-store" });
    if (!response.ok) throw new Error("Master is unavailable");
    const data = await response.json();
    window.RPCS?.setLanguage(data.language);
    document.querySelector("#screen-band-name").textContent = data.band_name || "Band setup";
    connectionStatus.dataset.state = "online";
    connectionStatus.textContent = "Connected to master";
    versionBadge.textContent = `v${data.version || "0.1.0-dev"}`;
    masterPalette = data.lighting_palette || "stage-dark";
    applyScreenPreferences();
    const memberChanged = lastRenderedMemberId !== screenPreferences.memberId;
    const notes = Array.isArray(data.notes) ? data.notes : [];
    const notesKey = JSON.stringify(notes.map((note) => [note.id, note.location, note.note, note.created_by, note.visibility]));
    if (memberChanged || data.revision !== lastRevision || notesKey !== lastNotesKey) {
      lastRevision = data.revision;
      lastNotesKey = notesKey;
      lastRenderedMemberId = screenPreferences.memberId;
      currentNotes = notes;
      if (data.song) {
        currentSongText = data.song.text;
        renderChart(currentSongText, screenPreferences.format, currentNotes);
      }
      else {
        currentSongText = "";
        currentNotes = [];
        chart.replaceChildren();
        const empty = document.createElement("div");
        empty.className = "empty-preview";
        empty.textContent = "Waiting for the master to select a song…";
        chart.append(empty);
      }
    }
  } catch {
    connectionStatus.dataset.state = "offline";
    connectionStatus.textContent = "Reconnecting…";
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
document.querySelector("#screen-lighting").addEventListener("change", saveScreenPreferences);
document.querySelector("#screen-member-profile").addEventListener("change", saveScreenPreferences);
document.querySelector("#screen-font-size").addEventListener("change", saveScreenPreferences);
document.querySelector("#screen-line-spacing").addEventListener("change", saveScreenPreferences);
applyScreenPreferences();
loadBandProfiles();
pollMaster();
loadChangelog();
setInterval(pollMaster, 1000);
