(() => {
  const block = document.createElement("details");
  block.className = "presence";
  const label = document.createElement("summary");
  const list = document.createElement("div");
  list.dataset.i18nProtected = "";
  block.append(label, list);
  document.querySelector(".topbar-actions, .screen-toolbar").prepend(block);
  const style = document.createElement("style");
  style.textContent = `
    .presence { position:relative; font: 12px system-ui; color: var(--blue); }
    .presence summary { cursor:pointer; white-space:nowrap; list-style:none; padding:6px; }
    .presence div { position:absolute; z-index:100; top:100%; left:0; width:max-content; max-width:min(240px, 70vw); overflow-wrap:anywhere; padding:12px; background:#242424; color:#eee; border:1px solid #444; border-radius:8px; white-space:pre-line; line-height:1.7; }
    .screen-toolbar { flex-wrap:wrap; }
    @media(max-width:780px){.presence div{position:fixed;left:12px;top:80px}}
  `;
  document.head.append(style);
  block.onmouseenter = () => { if (matchMedia("(hover: hover)").matches) block.open = true; };
  block.onmouseleave = () => block.open = false;
  block.onfocusin = event => { if (event.target.matches(":focus-visible")) block.open = true; };
  block.onfocusout = () => block.open = false;
  block.onkeydown = event => { if (event.key === "Escape") block.open = false; };
  async function refresh() {
    try {
      const response = await fetch("/api/presence", {cache:"no-store"});
      const {roster} = await response.json();
      const da = document.documentElement.lang === "da";
      label.textContent = (da ? "Tilsluttet: " : "Connected: ") + roster.length;
      list.textContent = roster.join("\n") || (da ? "Ingen tilsluttet" : "No musicians connected");
    } catch { label.textContent = "Offline"; }
  }
  refresh();
  setInterval(refresh, 3000);
})();
