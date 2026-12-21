// The host supplies the elapsed clock and beat phase. Each display scrolls
// using its own pixel speed, so different font sizes and screen sizes work.
const TimedScroll = (() => {
  const controllers = new Map();
  const t = text => window.RPCS?.t(text) || text;
  const validSpeed = value => Number.isFinite(value) && value >= 0.01 && value <= 5;
  let masterModeActive = "";
  let enterTimer = null;
  let enterReset = false;
  let navigationBusy = false;
  const icons = {Start: "▶", Stop: "■", Pause: "Ⅱ", Resume: "▶", Reset: "↺"};

  function button(label, key, primary = false) {
    const element = document.createElement("button");
    element.type = "button";
    element.className = "button " + (primary ? "button-primary" : "button-quiet");
    const icon = document.createElement("span");
    icon.className = "transport-icon";
    icon.setAttribute("aria-hidden", "true");
    icon.textContent = icons[label];
    const caption = document.createElement("span");
    caption.dataset.i18n = label;
    caption.textContent = t(label);
    const shortcut = document.createElement("kbd");
    shortcut.dataset.i18n = key;
    shortcut.textContent = t(key);
    element.append(icon, caption, shortcut);
    return element;
  }

  function create(chart, mode) {
    const remote = mode === "remote";
    const bar = document.querySelector('[data-autoscroll="' + mode + '"]');
    bar.classList.add("scroll-transport");
    bar.innerHTML = '<div class="bpm-block"><span class="beat-dot" aria-hidden="true"></span><div><span class="scroll-label">Tempo</span><div class="bpm-value"><span class="bpm-number" data-i18n-protected>—</span><span>BPM</span></div></div></div><div class="scroll-timer"><span class="scroll-label">Elapsed</span><output data-i18n-protected>0:00</output></div>';
    const bpm = bar.querySelector(".bpm-number");
    const countdown = document.createElement("div");
    countdown.className = "count-in-overlay";
    countdown.hidden = true;
    countdown.innerHTML = '<div class="count-in-number" aria-label="Count-in"></div>';
    chart.before(countdown);
    let input = null;
    if (!remote) {
      input = document.createElement("input");
      input.className = "bpm-number";
      input.type = "number";
      input.min = "1";
      input.max = "999";
      input.step = "any";
      input.setAttribute("aria-label", "Tempo (BPM)");
      input.title = "Edit song tempo (BPM)";
      bpm.replaceWith(input);
      input.addEventListener("change", () => {
        if (input.reportValidity() && input.value) send(controller, "tempo", {bpm: Number(input.value)});
        else input.value = controller.state?.bpm ?? "";
      });
      input.addEventListener("keydown", event => {
        if (event.key === "Enter") input.blur();
      });
    }
    const controller = {
      chart, mode, remote, bar, input, bpm: input || bpm,
      countdown, countNumber: countdown.querySelector(".count-in-number"),
      dot: bar.querySelector(".beat-dot"), clock: bar.querySelector("output"),
      state: null, received: 0, lastFrame: 0, position: 0, lastWritten: 0,
      busy: false, endSent: false, prefs: {enabled: true, speed: "", pulse: "follow"},
      offline: false,
    };
    if (!remote) {
      const actions = document.createElement("div");
      actions.className = "scroll-actions";
      controller.start = button("Start", "Enter", true);
      controller.pause = button("Pause", "Space");
      controller.reset = button("Reset", "Hold Enter");
      controller.status = document.createElement("span");
      controller.status.className = "scroll-status";
      controller.status.setAttribute("role", "status");
      controller.start.onclick = () => toggleStart(controller);
      controller.pause.onclick = () => togglePause(controller);
      controller.reset.onclick = () => send(controller, "reset");
      actions.append(controller.start, controller.pause, controller.reset);
      const actionHost = document.querySelector(`[data-scroll-actions="${mode}"]`) || bar;
      actionHost.append(actions, controller.status);
    }
    controllers.set(chart, controller);
    updateControls(controller);
    return controller;
  }

  function caption(element, label) {
    const span = element.querySelector("[data-i18n]");
    if (span.dataset.i18n !== label) {
      span.dataset.i18n = label;
      span.textContent = t(label);
      element.querySelector(".transport-icon").textContent = icons[label];
    }
  }

  function updateControls(controller) {
    const {state, remote, bar, input} = controller;
    if (remote) {
      bar.hidden = !state;
      controller.chart.classList.toggle("remote-performance-chart", Boolean(state));
      controller.bpm.textContent = state?.bpm ?? "—";
    } else {
      const ready = Boolean(state) && !controller.busy;
      input.disabled = !ready;
      if (document.activeElement !== input) input.value = state?.bpm ?? "";
      controller.start.disabled = !ready;
      controller.pause.disabled = !ready || state.status === "stopped";
      controller.reset.disabled = !ready;
      caption(controller.start, state?.status === "stopped" ? "Start" : state ? "Stop" : "Start");
      caption(controller.pause, ["paused", "count_paused"].includes(state?.status) ? "Resume" : "Pause");
    }
  }

  function follow(chart, snapshot, songId) {
    const controller = controllers.get(chart);
    if (!controller) return;
    const state = snapshot && snapshot.song_id === songId ? snapshot : null;
    const old = controller.state;
    if (state && old && state.clock_id === old.clock_id &&
        (state.revision < old.revision || state.sampled_at < old.sampled_at)) return;
    if (state && (!old || state.reset_id !== old.reset_id)) {
      // On reconnect, a new reset/song really does start at the top. An
      // unchanged clock never jumps the reader to a calculated position.
      chart.scrollTop = 0;
      controller.position = controller.lastWritten = 0;
      controller.endSent = false;
    }
    if (state?.status !== "running" || old?.status !== "running") controller.endSent = false;
    controller.state = state;
    controller.offline = false;
    controller.received = performance.now();
    if (!state) controller.clock.textContent = "0:00";
    updateControls(controller);
  }

  async function send(controller, command, values = {}) {
    if (!controller?.state || controller.busy) return;
    const {mode, song_id} = controller.state;
    controller.busy = true;
    controller.status.textContent = "";
    updateControls(controller);
    try {
      controller.request = control("transport", {mode, song_id, command, ...values});
      const result = await controller.request;
      if (masterModeActive === mode && controller.chart.dataset.songId === song_id) {
        follow(controller.chart, result.transport, song_id);
      }
      if (command === "tempo") {
        if (activeSongId === song_id) {
          if (saveStatus.dataset.message === "Unsaved changes") Stage.applySourceTempo(values.bpm);
          else await openSong(song_id);
        }
        await refreshLiveState();
      }
    } catch (error) {
      controller.status.textContent = error.message;
      if (command === "tempo") controller.input.value = controller.state?.bpm ?? "";
    } finally {
      controller.busy = false;
      controller.request = null;
      updateControls(controller);
    }
  }

  function toggleStart(controller) {
    if (controller?.state) send(controller, controller.state.status === "stopped" ? "start" : "stop");
  }

  function togglePause(controller) {
    if (["running", "counting"].includes(controller?.state?.status)) send(controller, "pause");
    else if (["paused", "count_paused"].includes(controller?.state?.status)) send(controller, "resume");
  }

  function countInCue(state, since) {
    const remaining = state.status === "counting" ? Math.max(0, state.count_remaining - since)
      : state.status === "count_paused" ? state.count_remaining : 0;
    const prepare = state.status === "counting" ? Math.max(0, (state.prepare_remaining || 0) - since)
      : state.status === "count_paused" ? state.prepare_remaining || 0 : 0;
    const beatsLeft = Math.max(0, Math.ceil((remaining - prepare) * state.bpm / 60 - 1e-8));
    const number = beatsLeft && state.count_direction === "ascending" ? Math.max(1, state.count_in - beatsLeft + 1) : beatsLeft;
    return {remaining, prepare, cue: prepare > 0 ? t("Get ready") + " · " + Math.ceil(prepare) + "s" : String(number)};
  }

  function frame(now) {
    for (const controller of controllers.values()) {
      const {state, chart, prefs, remote} = controller;
      const dt = Math.min(0.1, Math.max(0, (now - controller.lastFrame) / 1000));
      controller.lastFrame = now;
      const visible = remote ? !controller.bar.hidden : masterModeActive === controller.mode;
      if (!state || !visible || controller.offline) {
        controller.dot.classList.remove("beat-on");
        controller.countdown.hidden = true;
        continue;
      }
      const since = Math.max(0, (now - controller.received) / 1000);
      const {remaining, prepare, cue} = countInCue(state, since);
      controller.countdown.hidden = remaining === 0;
      controller.countNumber.classList.toggle("preparation", prepare > 0);
      if (remaining > 0 && controller.countNumber.textContent !== cue) controller.countNumber.textContent = cue;
      const running = state.status === "running" || (state.status === "counting" && remaining === 0);
      const runningTime = state.status === "running" ? since : state.status === "counting" ? Math.max(0, since - state.count_remaining) : 0;
      const elapsed = Math.floor(state.elapsed + runningTime);
      const clock = Math.floor(elapsed / 60) + ":" + String(elapsed % 60).padStart(2, "0");
      if (controller.clock.textContent !== clock) controller.clock.textContent = clock;
      const pulse = remote && prefs.pulse !== "follow" ? prefs.pulse === "on" : state.pulse;
      controller.dot.hidden = !pulse;
      const phase = (state.beat_phase + since * state.bpm / 60) % 1;
      controller.dot.classList.toggle("beat-on", pulse && prepare === 0 && phase < 0.18);
      if (!running || (remote && !prefs.enabled) || document.hidden) continue;

      // Preserve manual scroll/section jumps and subpixel progress.
      if (Math.abs(chart.scrollTop - controller.lastWritten) > 1) controller.position = chart.scrollTop;
      const base = remote && validSpeed(Number(prefs.speed)) ? Number(prefs.speed) : state.base_speed;
      const end = Math.max(0, chart.scrollHeight - chart.clientHeight);
      controller.position = Math.min(end, controller.position + state.bpm * base * dt);
      chart.scrollTop = controller.position;
      controller.lastWritten = chart.scrollTop;
      if (controller.position >= end && !remote && !controller.endSent && !controller.busy) {
        controller.endSent = true;
        send(controller, "stop");
      }
    }
    requestAnimationFrame(frame);
  }

  function activeController() {
    return [...controllers.values()].find(c => c.mode === masterModeActive);
  }

  function cancelEnter() {
    clearTimeout(enterTimer);
    enterTimer = null;
    enterReset = false;
  }

  function blocked(event) {
    return event.defaultPrevented || event.isComposing || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey ||
      document.hidden || Boolean(document.querySelector("dialog[open], [role=menu]:not([hidden])")) ||
      Boolean(event.target.closest("input,textarea,select,[contenteditable=true],[role=textbox]"));
  }

  async function navigate(step) {
    const controller = activeController();
    if (!controller || navigationBusy || !controller.chart.dataset.songId) return;
    navigationBusy = true;
    try {
      await control("pedal", {mode: controller.mode, step, song_id: controller.chart.dataset.songId, setlist_id: liveState?.active_setlist_id});
      await refreshLiveState();
    } catch (error) {
      controller.status.textContent = error.message;
    } finally {
      navigationBusy = false;
    }
  }

  function setupMaster(liveChart, rehearsalChart) {
    create(liveChart, "live");
    create(rehearsalChart, "rehearsal");
    document.addEventListener("keydown", event => {
      const controller = activeController();
      if (!controller || blocked(event)) return;
      if (!["Enter", " ", "Escape", "ArrowUp", "ArrowDown"].includes(event.key)) return;
      if (event.key === "Escape" && masterModeActive !== "live") return;
      event.preventDefault();
      if (event.repeat) return;
      if (event.key === "Escape") exitLive.click();
      else if (event.key === " ") togglePause(controller);
      else if (event.key === "ArrowUp" || event.key === "ArrowDown") navigate(event.key === "ArrowUp" ? -1 : 1);
      else if (enterTimer === null) {
        enterReset = false;
        enterTimer = setTimeout(() => {
          enterReset = true;
          if (controller === activeController() && !document.querySelector("dialog[open]")) send(controller, "reset");
        }, 650);
      }
    }, true);
    document.addEventListener("keyup", event => {
      if (event.key !== "Enter" || enterTimer === null) return;
      event.preventDefault();
      const controller = activeController();
      const reset = enterReset;
      cancelEnter();
      if (!reset && controller && !document.querySelector("dialog[open]")) toggleStart(controller);
    }, true);
    window.addEventListener("blur", cancelEnter);
    document.addEventListener("visibilitychange", cancelEnter);
  }

  function modeChanged(mode) {
    const previous = activeController();
    if (previous?.state && mode !== masterModeActive) {
      const {mode: oldMode, song_id} = previous.state;
      if (previous.busy) {
        previous.request?.catch(() => {}).then(() => {
          if (masterModeActive !== oldMode) return control("transport", {mode: oldMode, song_id, command: "stop"});
        }).catch(() => {});
      } else if (previous.state.status !== "stopped") send(previous, "stop");
    }
    cancelEnter();
    masterModeActive = mode;
    if (previous && mode !== previous.mode) follow(previous.chart, null, "");
  }

  function setupRemote(chart, preferencesKey, requestTransport = async () => {
    const response = await fetch("/api/transport", {cache: "no-store"});
    if (!response.ok) throw new Error("Transport unavailable");
    return response.json();
  }) {
    const controller = create(chart, "remote");
    const settings = document.querySelector("[data-scroll-preferences]");
    settings.innerHTML = '<label><span>Follow autoscroll</span><input type="checkbox" data-scroll-enabled checked></label><label>Base scroll speed<input type="number" min="0.01" max="5" step="0.01" placeholder="Follow master" data-scroll-speed></label><label>BPM indicator<select data-scroll-pulse><option value="follow">Follow master</option><option value="on">On</option><option value="off">Off</option></select></label>';
    const enabled = settings.querySelector("[data-scroll-enabled]");
    const speed = settings.querySelector("[data-scroll-speed]");
    const pulse = settings.querySelector("[data-scroll-pulse]");
    let key = "";
    function load() {
      const next = typeof preferencesKey === "function" ? preferencesKey() : preferencesKey;
      if (key === next) return;
      key = next;
      let saved = {};
      try { saved = JSON.parse(localStorage.getItem(key) || "{}"); } catch { /* Defaults remain available offline. */ }
      controller.prefs = {enabled: saved.enabled !== false, speed: validSpeed(Number(saved.speed)) ? String(saved.speed) : "", pulse: ["on", "off"].includes(saved.pulse) ? saved.pulse : "follow"};
      enabled.checked = controller.prefs.enabled;
      speed.value = controller.prefs.speed;
      pulse.value = controller.prefs.pulse;
    }
    settings.addEventListener("change", () => {
      if (!speed.reportValidity()) return;
      controller.prefs = {enabled: enabled.checked, speed: speed.value, pulse: pulse.value};
      try { localStorage.setItem(key, JSON.stringify(controller.prefs)); } catch { /* Current settings remain active. */ }
      controller.position = controller.lastWritten = chart.scrollTop;
    });
    load();
    let polling = false;
    // Transport commands travel over a small, fast request independently of
    // the larger chart/notes refresh. A lost connection freezes movement.
    setInterval(async () => {
      if (polling || controller.offline || !controller.state || document.hidden) return;
      polling = true;
      const currentSong = controller.state.song_id;
      try {
        const data = await requestTransport();
        if (controller.state?.song_id !== currentSong) return;
        if (data.transport?.song_id === currentSong) follow(chart, data.transport, currentSong);
        else controller.offline = true; // Wait for the next full chart update.
      } catch {
        controller.offline = true;
      } finally {
        polling = false;
      }
    }, 350);
    return {
      follow(data) { load(); follow(chart, data.transport, data.song?.id); },
      offline() {
        controller.offline = true;
        // Leave the cached chart and its manual reading position available.
        controller.dot.classList.remove("beat-on");
      },
    };
  }

  requestAnimationFrame(frame);
  return {setupMaster, modeChanged, follow, setupRemote, countInCue};
})();
