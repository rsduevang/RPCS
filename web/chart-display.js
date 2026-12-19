/* Chord display is a view-only transformation shared by all browser screens. */
(() => {
  const pitch = {C:0, "C#":1, Db:1, D:2, "D#":3, Eb:3, E:4, Fb:4, "E#":5, F:5, "F#":6, Gb:6, G:7, "G#":8, Ab:8, A:9, "A#":10, Bb:10, B:11, Cb:11, "B#":0};
  const letters = "CDEFGAB";
  const scale = [0,2,4,5,7,9,11];
  const chordPattern = /^([A-G][#b]?)((?:maj|min|dim|aug|sus|add|omit|no|alt|dom|m|M|Δ|ø|°|[0-9+#b()\-]|\/\d+)*)?(?:\/([A-G][#b]?))?$/;
  const valid = ["chords", "bass", "nashville", "chords-nashville", "bass-nashville"];
  const warningText = "Nashville numbers need a valid song key and recognizable chords. Unconverted chords are shown as written.";
  function normalize(value) { return value.replaceAll("♯", "#").replaceAll("♭", "b"); }
  function keyReference(value) {
    const match = normalize(value).replace(/\s+/g,"").match(/^([A-G][#b]?)(m|min|minor|major|maj)?$/);
    if (!match) return null;
    const minor = ["m","min","minor"].includes(match[2]);
    return {letter: (letters.indexOf(match[1][0]) + (minor ? 2 : 0)) % 7, pitch: (pitch[match[1]] + (minor ? 3 : 0)) % 12};
  }
  function degree(note, key) {
    const index = (letters.indexOf(note[0]) - key.letter + 7) % 7;
    const delta = ((pitch[note] - key.pitch - scale[index] + 30) % 12) - 6;
    return (delta > 0 ? "#".repeat(delta) : "b".repeat(-delta)) + (index + 1);
  }
  function convert(text, mode) {
    if (!text || mode === "chords" || !valid.includes(mode)) return {text, warning: ""};
    const showNumbers = mode.includes("nashville");
    let key = null;
    let warning = "";
    let inTab = false;
    const converted = text.split(/\r?\n/).map(line => {
      const match = line.match(/^\s*\{\s*key\s*:\s*([^}]*)\}\s*$/i);
      if (match) { key = keyReference(match[1]); return line; }
      if (/^\s*\{\s*(?:start_of_tab|sot)\s*\}/i.test(line)) inTab = true;
      if (/^\s*\{\s*(?:end_of_tab|eot)\s*\}/i.test(line)) inTab = false;
      if (inTab || /^\s*[{#]/.test(line)) return line;
      return line.replace(/\[([^\]\n]+)\]/g, (original, symbol) => {
        if (/^N\.?C\.?$/i.test(symbol.trim())) return original;
        const chord = normalize(symbol.trim()).match(chordPattern);
        if (!chord || (showNumbers && !key)) {
          if (showNumbers) warning = warningText;
          return original;
        }
        const [, root, quality = "", bass] = chord;
        const rootLabel = bass || root + (/^m(?!aj)/.test(quality) ? "m" : "");
        if (mode === "bass") return "[" + rootLabel + "]";
        const numbers = degree(root, key) + quality + (bass ? "/" + degree(bass, key) : "");
        const prefix = mode === "chords-nashville" ? normalize(symbol.trim()) + " · " : mode === "bass-nashville" ? rootLabel + " · " : "";
        return "[" + prefix + numbers + "]";
      });
    }).join("\n");
    return {text: converted, warning};
  }
  function source(song) { return song?.display_source ?? song?.text ?? ""; }
  function format(song, override = "follow") {
    return valid.includes(override) ? override : (valid.includes(song?.display_format) ? song.display_format : "chords");
  }
  function addWarning(target, warning) {
    if (!warning) return;
    const message = document.createElement("p");
    message.className = "chart-comment";
    message.setAttribute("role", "status");
    message.dataset.i18n = warning;
    message.textContent = window.RPCS?.t(warning) || warning;
    target.prepend(message);
  }
  function preservePosition(target, action) {
    const top = target.scrollTop, left = target.scrollLeft, page = window.scrollY;
    action();
    target.scrollTop = top;
    target.scrollLeft = left;
    window.scrollTo(window.scrollX, page);
  }
  window.RPCSChartDisplay = {convert, source, format, addWarning, preservePosition, valid};
})();

