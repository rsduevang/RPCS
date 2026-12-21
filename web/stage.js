// Shared by the leader, browser participants and dedicated screens.
const Stage = (() => {
  const fields = {
    count_in: "Count-in", tempo: "Tempo (BPM)", tuning: "Tuning",
    capo: "Capo", starts: "Who starts", ending: "Ending", beatbuddy: "BeatBuddy folder/song"
  };
  const t = label => window.RPCS?.t(label) || label;
  const cuePattern = /^\s*\{\s*(?:(tempo|capo|tuning)\s*:\s*|meta\s*:\s*rpcs_(count_in|starts|ending|beatbuddy)\s+)([^{}]*)\}\s*$/i;

  function readCues(text) {
    const values = {};
    for (const line of text.split(/\r?\n/)) {
      const match = cuePattern.exec(line);
      if (match) values[(match[1] || match[2]).toLowerCase()] = match[3].trim();
    }
    return values;
  }

  function writeCues(text, values) {
    const before = readCues(text);
    const changed = Object.keys(fields).filter(key => (before[key] || "") !== (values[key] || ""));
    if (!changed.length) return text;
    const lines = text.split("\n").filter(line => {
      const match = cuePattern.exec(line);
      return !match || !changed.includes((match[1] || match[2]).toLowerCase());
    });
    let pos = 0;
    while (pos < lines.length && /^\s*\{\s*(title|t|artist|subtitle|st|key)\s*:/i.test(lines[pos])) pos++;
    const tags = changed.filter(key => values[key]).map(key =>
      ["tempo", "capo", "tuning"].includes(key)
        ? "{" + key + ": " + values[key] + "}"
        : "{meta: rpcs_" + key + " " + values[key] + "}");
    lines.splice(pos, 0, ...tags);
    return lines.join("\n");
  }

  function renderCues(chart, text) {
    const values = readCues(text);
    const bar = document.createElement("div");
    bar.className = "performance-cues";
    for (const [key, name] of Object.entries(fields)) {
      if (!values[key]) continue;
      const chip = document.createElement("span");
      const label = document.createElement("b");
      label.dataset.i18n = name;
      label.textContent = t(name);
      const value = document.createElement("span");
      value.className = "rehearsal-note-text";
      value.textContent = values[key];
      chip.append(label, value);
      bar.append(chip);
    }
    if (bar.childElementCount) chart.append(bar);
  }

  function setupCueEditor() {
    const dialog = document.querySelector("#cue-dialog");
    const form = document.querySelector("#cue-form");
    for (const [key, name] of Object.entries(fields)) {
      const label = document.createElement("label");
      const input = document.createElement("input");
      input.name = key;
      input.maxLength = 100;
      input.pattern = "[^\\{\\}]*";
      if (key === "tempo") {
        input.type = "number";
        input.min = "1";
        input.max = "999";
        input.step = "any";
      }
      if (key === "beatbuddy") {
        input.placeholder = "1/1";
        input.pattern = "[0-9]{1,5}/[0-9]{1,3}";
        input.addEventListener("input", () => {
          const [folder, song] = input.value.split("/").map(Number);
          input.setCustomValidity(!input.value || (folder >= 1 && folder <= 16384 && song >= 1 && song <= 128) ? "" : t("Enter BeatBuddy folder 1–16384 and song 1–128."));
        });
      }
      label.append(name, input);
      document.querySelector("#cue-fields").append(label);
    }
    document.querySelector("#edit-cues").onclick = () => {
      const cues = readCues(chordproInput.value);
      for (const input of form.querySelectorAll("input")) { input.value = cues[input.name] || ""; input.setCustomValidity(""); }
      dialog.showModal();
    };
    document.querySelector("#cancel-cues").onclick = () => dialog.close();
    form.onsubmit = event => {
      event.preventDefault();
      const values = Object.fromEntries([...new FormData(form)].map(([k, v]) => [k, v.trim()]));
      const next = writeCues(chordproInput.value, values);
      if (next !== chordproInput.value) {
        chordproInput.value = next;
        chordproInput.dispatchEvent(new Event("input"));
      }
      dialog.close();
    };
    const tempo = document.querySelector("#source-tempo");
    tempo.addEventListener("change", () => {
      if (!tempo.reportValidity()) {
        tempo.value = readCues(chordproInput.value).tempo || "";
        return;
      }
      applySourceTempo(tempo.value);
    });
    tempo.addEventListener("keydown", event => {
      if (event.key === "Enter") tempo.blur();
    });
  }

  function updateSourceTempo(text) {
    const input = document.querySelector("#source-tempo");
    const value = readCues(text).tempo || "";
    if (document.activeElement !== input && input.value !== value) input.value = value;
  }

  function applySourceTempo(tempo) {
    const cues = readCues(chordproInput.value);
    const next = writeCues(chordproInput.value, {...cues, tempo: String(tempo)});
    if (next !== chordproInput.value) {
      chordproInput.value = next;
      chordproInput.dispatchEvent(new Event("input"));
    }
  }

  const bars = new Map();
  function updateSections(chart) {
    const bar = bars.get(chart);
    if (!bar) return;
    const select = bar.querySelector("select");
    const headings = [...chart.querySelectorAll(".chart-section-label")];
    const sameSong = bar.dataset.song === chart.dataset.songId;
    const previous = sameSong ? select.selectedIndex : 0;
    bar.dataset.song = chart.dataset.songId;
    select.replaceChildren(new Option(t("Top of song"), "0"));
    headings.forEach((heading, i) => {
      const option = new Option("", String(i + 1));
      setLocalizedSectionLabel(option, heading.dataset.noteLocation);
      select.append(option);
    });
    select.selectedIndex = Math.max(0, Math.min(previous, headings.length));
    select.disabled = bar.querySelector(".stage-go").disabled = !chart.dataset.songId;
    bar.querySelector("output").textContent = "";
    if (!sameSong) chart.scrollTop = 0;
  }

  function follow(chart, data) {
    const jump = data.jump;
    const song = data.song?.id || "";
    const changed = chart.dataset.stageSong !== song;
    chart.dataset.stageSong = song;
    if (changed) {
      chart.scrollTop = 0;
      delete chart.dataset.lastJump;
      if (!bars.has(chart) && song && chart.getBoundingClientRect().top < 0) window.scrollTo(0, 0);
    }
    if (!jump || jump.song_id !== song || data.mode !== jump.mode) {
      chart.querySelector(".stage-target")?.classList.remove("stage-target");
      return;
    }
    const target = jump.index ? chart.querySelectorAll(".chart-section-label")[jump.index - 1] : chart.querySelector(".chart-title");
    if (!target) return;
    if (chart.dataset.lastJump === jump.id) {
      target.classList.add("stage-target");
      return;
    }
    chart.querySelector(".stage-target")?.classList.remove("stage-target");
    chart.dataset.lastJump = jump.id;
    target.classList.add("stage-target");
    const toolbar = document.querySelector(".screen-toolbar") || bars.get(chart);
    target.style.scrollMarginTop = ((toolbar?.offsetHeight || 0) + 12) + "px";
    target.scrollIntoView({block:"start", behavior:"instant"});
  }

  let armed = null;
  let busy = false;
  function arm(bar) {
    armed = bar;
    for (const panel of bars.values()) {
      const toggle = panel.querySelector(".stage-arm");
      toggle.setAttribute("aria-pressed", String(panel === armed));
      toggle.textContent = t(panel === armed ? "Pedal on" : "Pedal off");
    }
  }

  function pedalStep(event, keys, last, now) {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || event.isComposing ||
        event.defaultPrevented || !keys.includes(event.key)) return 0;
    if (event.target.closest("input, textarea, select, [contenteditable=true], [role=textbox]")) return 0;
    event.preventDefault();
    if (event.repeat || now - last < 650) return 0;
    return event.key === keys[0] ? -1 : event.key === keys[1] ? 1 : 0;
  }

  function setupMaster() {
    setupCueEditor();
    for (const bar of document.querySelectorAll("[data-stage]")) {
      const mode = bar.dataset.stage;
      const chart = mode === "live" ? liveFocusChart : rehearsalMasterChart;
      bars.set(chart, bar);
      bar.innerHTML = '<select aria-label="Song section"></select><button type="button" class="button button-quiet stage-go">Jump to section</button><button type="button" class="button button-quiet stage-arm"></button><output role="status"></output>';
      const select = bar.querySelector("select");
      const status = bar.querySelector("output");
      const go = bar.querySelector(".stage-go");
      updateSections(chart);
      go.onclick = async () => {
        if (busy) return;
        const song_id = chart.dataset.songId;
        busy = true;
        status.textContent = "";
        try {
          const result = await control("jump", {mode, song_id, index: Number(select.value)});
          if (chart.dataset.songId === song_id && masterMode === mode) {
            follow(chart, {mode, song:{id:song_id}, jump:result.jump});
          }
        } catch (error) { status.textContent = error.message; }
        finally { busy = false; }
      };
      bar.querySelector(".stage-arm").onclick = () => arm(armed === bar ? null : bar);
    }
    arm(null);
    const mapping = document.querySelector("#pedal-keys");
    try {
      const saved = localStorage.getItem("rpcs.pedalKeys");
      if ([...mapping.options].some(o => o.value === saved)) mapping.value = saved;
    } catch { /* Local storage is optional. */ }
    mapping.onchange = () => {
      arm(null);
      try { localStorage.setItem("rpcs.pedalKeys", mapping.value); } catch { /* Session only. */ }
    };
    let last = -Infinity;
    document.addEventListener("keydown", async event => {
      if (!armed || armed.dataset.stage !== masterMode || document.hidden ||
          document.querySelector("dialog[open], [role=menu]:not([hidden])")) return;
      const keys = mapping.value.split(",");
      const now = performance.now();
      const step = pedalStep(event, keys, last, now);
      if (!step) return;
      if (busy) return;
      const mode = armed.dataset.stage;
      const chart = mode === "live" ? liveFocusChart : rehearsalMasterChart;
      const status = armed.querySelector("output");
      if (!chart.dataset.songId) return;
      last = now;
      busy = true;
      status.textContent = "";
      try {
        await control("pedal", {mode, step, song_id: chart.dataset.songId, setlist_id:liveState?.active_setlist_id});
        if (mode === "rehearsal") await refreshRehearsalMaster();
        else await refreshLiveState();
      } catch (error) { status.textContent = error.message; }
      finally { busy = false; }
    });
  }
  return {renderCues, updateSourceTempo, applySourceTempo, updateSections, follow, setupMaster, disarm: () => arm(null)};
})();
