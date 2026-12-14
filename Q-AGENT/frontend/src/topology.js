// Hardware topologies: which qubits are connected, and where to draw them.
// Used for the hardware picker previews and as a fallback when the backend sends no coupling_map.

export const HARDWARE = [
  { id: "linear", label: "Linear", desc: "A chain: each qubit has 2 neighbours" },
  { id: "ring", label: "Ring", desc: "A chain with its ends joined" },
  { id: "star", label: "Star", desc: "One hub wired to all others" },
  { id: "grid", label: "Grid", desc: "A 2D lattice, up to 4 neighbours" },
  { id: "full", label: "All-to-all", desc: "Every pair wired: no SWAPs needed" },
];

const gridCols = (n) => Math.ceil(Math.sqrt(n));

export function couplingMap(hw, n) {
  const e = [];
  if (n < 2) return e;
  if (hw === "linear" || hw === "ring") {
    for (let i = 0; i < n - 1; i++) e.push([i, i + 1]);
    if (hw === "ring" && n > 2) e.push([n - 1, 0]);
  } else if (hw === "star") {
    for (let i = 1; i < n; i++) e.push([0, i]);
  } else if (hw === "grid") {
    const c = gridCols(n);
    for (let i = 0; i < n; i++) {
      if ((i + 1) % c !== 0 && i + 1 < n) e.push([i, i + 1]);
      if (i + c < n) e.push([i, i + c]);
    }
  } else if (hw === "full") {
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) e.push([i, j]);
  }
  return e;
}

// Positions inside a w × h box.
export function layout(hw, n, w, h, pad = 30) {
  if (n <= 0) return [];
  if (hw === "star") {
    const r = Math.min(w, h) / 2 - pad;
    return Array.from({ length: n }, (_, i) => i === 0 ? { x: w / 2, y: h / 2 } : (() => {
      const a = -Math.PI / 2 + ((i - 1) / (n - 1)) * Math.PI * 2;
      return { x: w / 2 + r * Math.cos(a), y: h / 2 + r * Math.sin(a) };
    })());
  }
  if (hw === "ring" || hw === "full") {
    const r = Math.min(w, h) / 2 - pad;
    return Array.from({ length: n }, (_, i) => {
      const a = -Math.PI / 2 + (i / n) * Math.PI * 2;
      return { x: w / 2 + r * Math.cos(a), y: h / 2 + r * Math.sin(a) };
    });
  }
  if (hw === "grid") {
    const c = gridCols(n), rows = Math.ceil(n / c);
    const gx = c > 1 ? (w - 2 * pad) / (c - 1) : 0, gy = rows > 1 ? (h - 2 * pad) / (rows - 1) : 0;
    return Array.from({ length: n }, (_, i) => ({
      x: c > 1 ? pad + (i % c) * gx : w / 2,
      y: rows > 1 ? pad + Math.floor(i / c) * gy : h / 2,
    }));
  }
  // linear (and unknown types)
  const gx = n > 1 ? (w - 2 * pad) / (n - 1) : 0;
  return Array.from({ length: n }, (_, i) => ({ x: n > 1 ? pad + i * gx : w / 2, y: h / 2 }));
}
