// Step through a routed circuit gate by gate. Qubit labels physically move along the chip
// when a SWAP happens, the current gate lights up, and a caption explains each step.
import { useEffect, useMemo, useState } from "react";
import { layout as topoLayout } from "../topology.js";
import { hwKind } from "../run.js";
import { CircuitSVG } from "./CircuitPanel.jsx";
import Term from "./Term.jsx";

const SPEEDS = [1600, 1000, 550];

// holders[k] = logical -> physical BEFORE gate k (k = 0..N)
function computeHolders(circuit) {
  const start = Object.keys(circuit.layout || {}).length
    ? Object.fromEntries(Object.entries(circuit.layout).map(([l, p]) => [Number(l), Number(p)]))
    : Object.fromEntries([...new Set(circuit.gates.flatMap((g) => g.qubits))].sort((a, b) => a - b).map((p) => [p, p]));
  const out = [start];
  let cur = { ...start };
  for (const g of circuit.gates) {
    if (g.name === "swap") {
      const [a, b] = g.qubits;
      const next = { ...cur };
      for (const [l, p] of Object.entries(cur)) {
        if (p === a) next[l] = b;
        else if (p === b) next[l] = a;
      }
      cur = next;
    }
    out.push(cur);
  }
  return out;
}

const physToLog = (h) => Object.fromEntries(Object.entries(h).map(([l, p]) => [p, Number(l)]));
const qn = (m, p) => (m[p] != null ? `q${m[p]}` : `Q${p}`);

function caption(circuit, holders, k, edges) {
  if (k === 0) return { kind: "start", text: "Each logical qubit (q0, q1…) starts on a physical qubit of the chip (Q0, Q1…). Press play or step forward." };
  const g = circuit.gates[k - 1];
  const before = physToLog(holders[k - 1]);
  const name = g.name.toLowerCase();
  if (g.qubits.length === 1) {
    const q = qn(before, g.qubits[0]);
    if (name === "h") return { kind: "h", text: `H on ${q}: puts it into an equal superposition of 0 and 1. This is where the GHZ state starts.` };
    return { kind: "1q", text: `${name.toUpperCase()} on ${q}: a single-qubit gate. It needs no wiring, so it always runs directly.` };
  }
  const [a, b] = g.qubits;
  const linked = edges.some(([u, v]) => (u === a && v === b) || (u === b && v === a));
  if (name === "swap") {
    const after = physToLog(holders[k]);
    let why = "";
    const next = circuit.gates.slice(k).find((x) => x.name === "cx");
    if (next) why = ` Next, ${qn(after, next.qubits[0])} and ${qn(after, next.qubits[1])} need a CNOT, and now they sit side by side.`;
    return { kind: "swap", text: `SWAP on Q${a}–Q${b}: ${qn(before, a)} and ${qn(before, b)} trade places. It costs 3 CNOTs, but it brings qubits that must interact next to each other.${why}` };
  }
  if (name === "cx") {
    return { kind: "cx", text: `CNOT ${qn(before, a)} → ${qn(before, b)}: ${linked ? `they sit on wired neighbours Q${a}–Q${b}, so it runs directly` : "they are not wired together"}. Each CNOT spreads the entanglement to one more qubit.` };
  }
  return { kind: "2q", text: `${name.toUpperCase()} between ${qn(before, a)} and ${qn(before, b)}.` };
}

export default function RoutingPlayer({ hardware, options, initial, tips = true, title = "Watch the routing, gate by gate" }) {
  const [sel, setSel] = useState(initial || options[0]?.id);
  const opt = options.find((o) => o.id === sel) || options[0];
  const circuit = opt?.circuit;
  const [k, setK] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  useEffect(() => { setK(0); setPlaying(false); }, [sel]);

  const holders = useMemo(() => (circuit ? computeHolders(circuit) : [{}]), [circuit]);
  const N = circuit?.gates.length || 0;
  useEffect(() => {
    if (!playing) return;
    if (k >= N) { setPlaying(false); return; }
    const t = setTimeout(() => setK((x) => x + 1), SPEEDS[speed]);
    return () => clearTimeout(t);
  }, [playing, k, N, speed]);

  if (!circuit) return null;
  const n = hardware.n_qubits;
  const kind = hwKind(hardware.name);
  const flat = kind === "linear";
  const W = flat ? Math.max(300, 90 + (n - 1) * 100) : 340;
  const H = flat ? 150 : 280;
  const pts = topoLayout(kind, n, W, H, 44);
  const cur = k > 0 ? circuit.gates[k - 1] : null;
  const done = circuit.gates.slice(0, k);
  const cx = done.filter((g) => g.name === "cx").length;
  const sw = done.filter((g) => g.name === "swap").length;
  const totalSw = circuit.gates.filter((g) => g.name === "swap").length;
  const cap = caption(circuit, holders, k, hardware.edges);
  const tokens = holders[k];
  const isEdge = (e, q) => q && q.length === 2 && ((e[0] === q[0] && e[1] === q[1]) || (e[0] === q[1] && e[1] === q[0]));

  return (
    <section className="glass panel-in routing-player">
      <div className="trace-head">
        <h2 className="ph"><span className="ph-ico">⇄</span> {title}</h2>
        {options.length > 1 && (
          <div className="seg-group">
            {options.map((o) => (
              <button key={o.id} className={`seg ${o.id === opt.id ? "on" : ""}`} onClick={() => setSel(o.id)}>{o.label}</button>
            ))}
          </div>
        )}
      </div>

      <div className="rp-body">
        <svg viewBox={`0 0 ${W} ${H}`} className="rp-chip" role="img" aria-label="Chip with qubits moving during routing">
          {hardware.edges.map((e, i) => {
            const a = pts[e[0]], b = pts[e[1]];
            if (!a || !b) return null;
            const hot = isEdge(e, cur?.qubits);
            return <line key={i} x1={a.x} y1={a.y} x2={b.x} y2={b.y}
                         className={`rp-edge ${hot ? (cur.name === "swap" ? "swap" : "cx") : ""}`} />;
          })}
          {pts.map((p, q) => (
            <g key={q}>
              <circle cx={p.x} cy={p.y} r="27" className={`rp-socket ${cur && cur.qubits.includes(q) ? "hot" : ""}`} />
              <text x={p.x} y={p.y + 46} className="rp-phys">Q{q}</text>
            </g>
          ))}
          {Object.entries(tokens).map(([l, p]) => (
            pts[p] && (
              <g key={l} className="rp-token" style={{ transform: `translate(${pts[p].x}px, ${pts[p].y}px)` }}>
                <circle r="20" className={`rp-tok-disc t${Number(l) % 5}`} />
                <text y="5" className="rp-tok-label">q{l}</text>
              </g>
            )
          ))}
        </svg>

        <div className="rp-side">
          <div className="rp-counters">
            <div><b>{cx}</b><span>CNOTs</span></div>
            <div className="sw"><b>{sw}<small>/{totalSw}</small></b><span>SWAPs</span></div>
            <div><b>{cx + 3 * sw}</b><span><Term k="cxeq">CX-equivalent</Term> cost</span></div>
          </div>
          <p className={`rp-caption ${cap.kind}`} aria-live="polite">{tips ? cap.text : cap.text.split(":")[0]}</p>
          <div className="rp-controls">
            <button className="chip" onClick={() => { setK(0); setPlaying(false); }} aria-label="Back to start">⏮</button>
            <button className="chip" onClick={() => { setPlaying(false); setK((x) => Math.max(0, x - 1)); }} disabled={k === 0} aria-label="Previous gate">◀</button>
            <button className="chip play" onClick={() => (k >= N ? (setK(0), setPlaying(true)) : setPlaying(!playing))}>
              {playing ? "❚❚ Pause" : k >= N ? "↺ Replay" : "▶ Play"}
            </button>
            <button className="chip" onClick={() => { setPlaying(false); setK((x) => Math.min(N, x + 1)); }} disabled={k >= N} aria-label="Next gate">▶</button>
            <select value={speed} onChange={(e) => setSpeed(Number(e.target.value))} aria-label="Speed" className="rp-speed">
              <option value={0}>Slow</option><option value={1}>Normal</option><option value={2}>Fast</option>
            </select>
          </div>
          <input type="range" min={0} max={N} value={k} onChange={(e) => { setPlaying(false); setK(Number(e.target.value)); }}
                 aria-label="Gate position" className="rp-scrub" />
          <div className="muted small">Gate {k} of {N}{opt.note ? ` · ${opt.note}` : ""}</div>
        </div>
      </div>

      <div className="circuit-scroll rp-circuit">
        <CircuitSVG gates={circuit.gates} nQubits={circuit.n_qubits} highlightSwaps active={k - 1} />
      </div>
    </section>
  );
}
