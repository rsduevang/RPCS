// Kept in memory for the lifetime of the screen. Notes are never copied here.
window.ChartCache = function (select, render) {
  let charts = new Map();
  let current = null;
  let nextDownload = 0;
  let revision = -1;
  let offline = false;
  select.addEventListener("change", () => {
    const song = charts.get(select.value);
    if (offline && song) render(song);
  });
  return {
    shouldRefresh: () => Date.now() >= nextDownload,
    revision: () => revision,
    online(data) {
      offline = false;
      select.parentElement.hidden = true;
      current = data.song || null;
      if (Array.isArray(data.cached_charts)) {
        charts = new Map(data.cached_charts.map(song => [song.id, song]));
        nextDownload = Date.now() + 8000;
        revision = data.revision;
      }
      if (current) charts.set(current.id, current);
    },
    offline() {
      if (offline) return;
      offline = true;
      nextDownload = 0;
      const songs = [...charts.values()];
      select.replaceChildren(...songs.map(song => {
        const option = new Option(song.title, song.id);
        option.dataset.i18nProtected = "";
        return option;
      }));
      select.value = current?.id || songs[0]?.id || "";
      select.parentElement.hidden = songs.length === 0;
    },
    clear() {
      charts.clear();
      current = null;
      nextDownload = 0;
      revision = -1;
      select.parentElement.hidden = true;
    },
  };
};
