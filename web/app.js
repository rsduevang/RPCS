const searchInput = document.querySelector("#search");
const songList = document.querySelector("#song-list");
const songCount = document.querySelector("#song-count");
const libraryMessage = document.querySelector("#library-message");
const chordproInput = document.querySelector("#chordpro");
const preview = document.querySelector("#chart-preview");
const previewButton = document.querySelector("#preview-song");
const newSongButton = document.querySelector("#new-song");
const saveButton = document.querySelector("#save-song");
const saveStatus = document.querySelector("#save-status");
const validationMessage = document.querySelector("#validation-message");
const workspaceTitle = document.querySelector("#workspace-title");
const metaChips = document.querySelector("#song-meta");

let songs = [];
let activeSongId = null;
let isNewSong = false;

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
  libraryMessage.hidden = filtered.length > 0;
  if (!filtered.length) {
    libraryMessage.textContent = songs.length ? "No songs match that search." : "No songs yet. Add your first ChordPro chart.";
  }

  for (const song of filtered) {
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

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || `Request failed (${response.status}).`);
  return result;
}

async function refreshSongs() {
  try {
    const result = await requestJson("/api/songs");
    songs = result.songs;
    renderSongList();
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
  chordproInput.focus();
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
    workspaceTitle.textContent = result.title;
    validationMessage.textContent = "";
    setSaveStatus("Saved");
    renderSongList();
    renderPreview(result.text);
  } catch (error) {
    setSaveStatus(error.message, "error");
  } finally {
    saveButton.disabled = false;
  }
}

searchInput.addEventListener("input", renderSongList);
newSongButton.addEventListener("click", startNewSong);
previewButton.addEventListener("click", () => {
  renderPreview(chordproInput.value);
  validationMessage.textContent = validateForSave(chordproInput.value);
});
saveButton.addEventListener("click", saveSong);
chordproInput.addEventListener("input", () => {
  if (isNewSong || activeSongId) setSaveStatus("Unsaved changes");
});

refreshSongs();
