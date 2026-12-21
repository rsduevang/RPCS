(() => {
  const field = name => document.querySelector("#bb-" + name);
  const t = text => RPCS.t(text);
  const send = async (action, values = {}) => {
    const response = await fetch("/api/beatbuddy", {method: "POST", headers: {"Content-Type": "application/json", "X-RPCS-MIDI": "1"}, body: JSON.stringify({action, ...values})});
    const result = await response.json();
    if (!response.ok) throw new Error(t(result.error));
    return result;
  };
  let busy = false;
  let polling = false;
  let configured = false;
  let latest = null;
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem("rpcs.beatbuddy.config") || "{}"); } catch { /* Defaults */ }
  const mode = saved.kind === "bluetooth" ? "bluetooth" : "wired";
  field("kind").value = mode;
  field("channel").value = saved.channel || 1;
  field("model").value = saved.model || "original";
  field("auto").checked = saved.auto === true;
  if (saved.output) field("output").append(new Option(saved.output, saved.output));
  if (saved.input) field("input").append(new Option(saved.input, saved.input));
  field("output").value = saved.output || "";
  field("input").value = saved.input || "";
  const actionLabels = {select: "Select song", start: "Start drums", stop: "Stop drums", fill: "Fill", transition: "Next part", retry: "Retry command", test: "Test connection"};
  const panels = [...document.querySelectorAll("[data-beatbuddy]")].map(panel => {
    const status = document.createElement("output");
    status.setAttribute("role", "status");
    panel.append(status);
    const buttons = {};
    for (const action of ["select", "start", "stop", "fill", "transition", "retry"]) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "button button-quiet";
      button.textContent = t(actionLabels[action]);
      button.dataset.i18n = actionLabels[action];
      button.onclick = () => execute(action, {}, status);
      panel.append(button);
      buttons[action] = button;
    }
    return {panel, status, buttons};
  });
  function showKind() {
    field("input-field").hidden = field("kind").value === "bluetooth";
  }
  field("kind").onchange = () => {
    field("output").replaceChildren();
    field("input").replaceChildren(new Option(t("None"), ""));
    showKind();
  };
  showKind();
  function show(result) {
    latest = result;
    const connection = result.connected ? "MIDI connected" : "MIDI is disabled.";
    const parts = [t(connection)];
    if (result.mapping) parts.push("BeatBuddy " + result.mapping.join("/"));
    if (result.last) parts.push(t(actionLabels[result.last.action] || result.last.action) + " · " + t(result.last.confirmed ? "Pedal confirmed" : result.last.sent ? "Sent · awaiting feedback" : "Send failed"));
    if (result.feedback) parts.push(t(result.feedback.message));
    if (result.error) parts.push(t(result.error));
    field("setup-status").textContent = parts.join(" · ");
    field("test").disabled = !result.connected || busy;
    field("disconnect").disabled = !result.connected || busy;
    for (const {panel, status, buttons} of panels) {
      panel.hidden = !configured && !result.connected && !result.error;
      status.textContent = parts.join(" · ");
      for (const [action, button] of Object.entries(buttons)) button.disabled = busy || !result.connected || (action === "select" && !result.mapping) || (action === "retry" && !result.last);
    }
  }
  async function execute(action, values = {}, status = field("setup-status")) {
    if (busy) return;
    busy = true;
    let errorMessage = "";
    try { show(await send(action, values)); }
    catch (error) {
      errorMessage = error.message;
      try { show(await send("status")); } catch { /* Display original error. */ }
    } finally {
      busy = false;
      if (latest) show(latest);
      if (errorMessage) status.textContent = errorMessage;
    }
  }
  field("discover").onclick = async () => {
    if (busy) return;
    busy = field("discover").disabled = true;
    field("setup-status").textContent = t("Looking for MIDI devices…");
    try {
      const kind = field("kind").value;
      const result = await send("discover", {kind});
      for (const [key, list] of [["output", result.outputs], ["input", result.inputs]]) {
        const picker = field(key);
        const previous = picker.value || saved[key];
        picker.replaceChildren(...(key === "input" ? [new Option(t("None"), "")] : []), ...list.map(device => new Option(device.name, device.id)));
        if ([...picker.options].some(option => option.value === previous)) picker.value = previous;
      }
      field("setup-status").textContent = t(result.outputs.length ? "Choose a MIDI output." : "No MIDI devices found.");
    } catch (error) { field("setup-status").textContent = error.message; }
    finally { busy = field("discover").disabled = false; }
  };
  field("connect").onclick = async () => {
    const config = {kind: field("kind").value, output: field("output").value, input: field("input").value, channel: Number(field("channel").value), model: field("model").value, auto: field("auto").checked};
    configured = true;
    saved = config;
    try { localStorage.setItem("rpcs.beatbuddy.config", JSON.stringify(config)); } catch { /* Optional local preferences */ }
    await execute("connect", config);
  };
  field("disconnect").onclick = async () => { configured = false; await execute("disconnect"); };
  field("test").onclick = () => execute("test");
  async function poll() {
    if (busy || polling) return;
    polling = true;
    try {
      const performing = document.body.classList.contains("master-mode-live") || document.body.classList.contains("master-mode-rehearsal");
      const result = await send(performing ? "sync" : "status");
      if (!busy) show(result);
    } catch (error) { if (configured) field("setup-status").textContent = error.message; }
    finally { polling = false; }
  }
  poll();
  setInterval(poll, 1800);
})();
