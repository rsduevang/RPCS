const chart = document.querySelector("#screen-chart");
const connectionStatus = document.querySelector("#connection-status");
const versionBadge = document.querySelector("#app-version");
const changelogDialog = document.querySelector("#changelog-dialog");
const changelogEntries = document.querySelector("#changelog-entries");
const changelogVersion = document.querySelector("#changelog-version");
let lastRevision = -1;
let currentSongText = "";
let masterPalette = "stage-dark";
let screenPreferences = { format: "stacked", lighting: "follow" };

const screenId = decodeURIComponent(location.pathname.split("/").filter(Boolean).slice(1).join("/") || "Local screen");
document.querySelector("#screen-identity").textContent = screenId;
const preferenceKey = `rpcs.screen.${screenId}.preferences`;
try {
  const saved = JSON.parse(localStorage.getItem(preferenceKey) || "null");
  if (["stacked", "inline"].includes(saved?.format)) screenPreferences.format = saved.format;
  if (["follow", "stage-dark", "bright-room"].includes(saved?.lighting)) screenPreferences.lighting = saved.lighting;
} catch { /* Use stage-friendly defaults when browser storage is unavailable. */ }
document.querySelector("#screen-format").value = screenPreferences.format;
document.querySelector("#screen-lighting").value = screenPreferences.lighting;

function saveScreenPreferences() {
  screenPreferences = {
    format: document.querySelector("#screen-format").value,
    lighting: document.querySelector("#screen-lighting").value,
  };
  try { localStorage.setItem(preferenceKey, JSON.stringify(screenPreferences)); } catch { /* Keep current in-memory choices. */ }
  applyScreenPreferences();
  if (currentSongText) renderChart(currentSongText, screenPreferences.format);
}

function applyScreenPreferences() {
  const palette = screenPreferences.lighting === "follow" ? masterPalette : screenPreferences.lighting;
  chart.dataset.lighting = palette;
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

function renderChart(text, format = "stacked") {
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
  let chorus = false;
  for (const raw of text.split(/\r?\n/)) {
    const directive = raw.trim().match(/^\{\s*([^}:]+)\s*(?::\s*([^}]*))?\s*\}$/);
    if (directive) {
      const name = directive[1].trim().toLowerCase();
      const value = (directive[2] || "").trim();
      if (["soc", "start_of_chorus"].includes(name)) {
        chorus = true;
        const label = document.createElement("div");
        label.className = "chart-section-label";
        label.textContent = "Chorus";
        chart.append(label);
      } else if (["eoc", "end_of_chorus"].includes(name)) chorus = false;
      else if (name.startsWith("start_of_")) {
        const label = document.createElement("div");
        label.className = "chart-section-label";
        label.textContent = name.slice(9).replaceAll("_", " ");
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
    chart.append(lyricLine(raw, chorus, format));
  }
}

async function pollMaster() {
  try {
    const response = await fetch(`/api/live?screen_id=${encodeURIComponent(screenId)}`, { cache: "no-store" });
    if (!response.ok) throw new Error("Master is unavailable");
    const data = await response.json();
    connectionStatus.dataset.state = "online";
    connectionStatus.textContent = "Connected to master";
    versionBadge.textContent = `v${data.version || "0.1.0-dev"}`;
    masterPalette = data.lighting_palette || "stage-dark";
    applyScreenPreferences();
    if (data.revision !== lastRevision) {
      lastRevision = data.revision;
      if (data.song) {
        currentSongText = data.song.text;
        renderChart(currentSongText, screenPreferences.format);
      }
      else {
        currentSongText = "";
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
applyScreenPreferences();
pollMaster();
loadChangelog();
setInterval(pollMaster, 1000);
