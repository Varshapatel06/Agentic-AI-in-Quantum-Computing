// Past runs, saved in this browser only.
const KEY = "qagent.history";

export function loadHistory() {
  try { return JSON.parse(localStorage.getItem(KEY) || "[]"); } catch { return []; }
}

export function saveHistory(h) {
  try { localStorage.setItem(KEY, JSON.stringify(h.slice(0, 20))); } catch { /* storage full / blocked */ }
}
