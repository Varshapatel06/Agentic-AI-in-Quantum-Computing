// Five short interactive lessons, in order, then the glossary.
import { useMemo, useState } from "react";
import { Reveal } from "../fx/Reveal.jsx";
import { HARDWARE, couplingMap, layout } from "../topology.js";
import RoutingPlayer from "../components/RoutingPlayer.jsx";
import Term from "../components/Term.jsx";
import demo from "../demo/demoRun.json";

const TOPICS = [
  { t: "Qubit", i: "◉", s: "The basic unit of quantum information.",
    d: "A classical bit is 0 or 1. A qubit can be in a superposition of |0⟩ and |1⟩; measuring it gives 0 or 1 with some probability." },
  { t: "Hadamard (H)", i: "H", s: "Puts a qubit into an equal superposition.",
    d: "Applied to |0⟩ it gives a 50/50 mix of |0⟩ and |1⟩. It's usually the first gate in Bell and GHZ circuits." },
  { t: "CNOT (CX)", i: "⊕", s: "Flips the target qubit if the control is 1.",
    d: "CNOT creates entanglement. It's also one of the most error-prone gates on real hardware, which is why we count it." },
  { t: "SWAP", i: "⇄", s: "Exchanges the states of two qubits.",
    d: "If two qubits that must interact aren't neighbours on the chip, the router inserts SWAPs to bring them together. One SWAP is built from three CNOTs." },
  { t: "Bell state", i: "∞", s: "The simplest entangled state of 2 qubits.",
    d: "H on q0, then CNOT q0→q1. Measuring gives 00 or 11, never 01 or 10." },
  { t: "GHZ state", i: "◈", s: "Entanglement extended to 3+ qubits.",
    d: "A 3-qubit GHZ state measures as 000 or 111, roughly half the time each. Any other outcome means something went wrong." },
  { t: "Coupling map", i: "⌬", s: "Which physical qubits can talk directly.",
    d: "On a linear map q0—q1—q2, q0 and q2 are not connected, so a CNOT between them can't run directly." },
  { t: "Transpilation", i: "⚙", s: "Rewriting a circuit so the hardware can run it.",
    d: "Qiskit's transpiler converts to the chip's basis gates, maps logical qubits to physical ones, routes (adds SWAPs) and optimizes." },
  { t: "Depth", i: "≡", s: "Number of time-steps (layers) in a circuit.",
    d: "Gates on different qubits can run in parallel. Lower depth means less time for noise to build up." },
  { t: "Fidelity", i: "≈", s: "How close a noisy result is to the ideal one.",
    d: "1.0 means identical. In Q-AGENT it comes from a simulated noise model, not from real hardware." },
  { t: "Validation", i: "✓", s: "Proving the optimized circuit still works.",
    d: "Q-AGENT compares the circuits exactly: the output state from |00…0⟩, and for small circuits the full operation on every input." },
];

/* ---------- 1. entanglement ---------- */
function MeasureLesson() {
  const [mode, setMode] = useState("ghz");
  const [tally, setTally] = useState({});
  const [last, setLast] = useState(null);
  const sample = () => {
    if (mode === "ghz") return Math.random() < 0.5 ? "000" : "111";
    return [0, 1, 2].map(() => (Math.random() < 0.5 ? "0" : "1")).join("");
  };
  const measure = (times) => {
    const t = { ...tally };
    let r;
    for (let i = 0; i < times; i++) { r = sample(); t[r] = (t[r] || 0) + 1; }
    setTally(t); setLast(r);
  };
  const switchMode = (m) => { setMode(m); setTally({}); setLast(null); };
  const total = Object.values(tally).reduce((a, b) => a + b, 0);
  const keys = ["000", "001", "010", "011", "100", "101", "110", "111"];
  return (
    <div className="lesson-demo">
      <div className="seg-group">
        <button className={`seg ${mode === "ghz" ? "on" : ""}`} onClick={() => switchMode("ghz")}>Entangled (GHZ)</button>
        <button className={`seg ${mode === "ind" ? "on" : ""}`} onClick={() => switchMode("ind")}>Not entangled (H on each)</button>
      </div>
      <div className="ld-row">
        <button className="btn-run sm" onClick={() => measure(1)}><span>Measure once</span></button>
        <button className="btn-ghost sm" onClick={() => measure(100)}>Measure 100×</button>
        <button className="chip" onClick={() => { setTally({}); setLast(null); }}>Reset</button>
        {last && <span className="ld-last" key={total}>Got <code>|{last}⟩</code></span>}
      </div>
      <div className="hist">
        {keys.map((k) => (
          <div key={k} className="hcol">
            <span className="hval">{total ? `${Math.round(((tally[k] || 0) / total) * 100)}%` : ""}</span>
            <div className="hbar" style={{ "--h": `${total ? ((tally[k] || 0) / total) * 130 : 0}px` }} />
            <code className="hlbl">|{k}⟩</code>
          </div>
        ))}
      </div>
      <p className="muted small">
        {mode === "ghz"
          ? "Entangled: the three qubits always agree, all 0s or all 1s. Any other result on real hardware is an error."
          : "Independent qubits: all 8 combinations show up about equally. Each qubit is random on its own."}
        {" "}(This lesson samples the ideal probabilities in your browser.)
      </p>
    </div>
  );
}

/* ---------- 2. wiring ---------- */
function bfs(edges, n, a) {
  const adj = Array.from({ length: n }, () => []);
  edges.forEach(([u, v]) => { adj[u].push(v); adj[v].push(u); });
  const d = Array(n).fill(Infinity); d[a] = 0; const q = [a];
  while (q.length) { const x = q.shift(); for (const y of adj[x]) if (d[y] === Infinity) { d[y] = d[x] + 1; q.push(y); } }
  return d;
}
function WiringLesson() {
  const [hw, setHw] = useState("linear");
  const [pick, setPick] = useState([]);
  const n = hw === "grid" ? 6 : 5;
  const edges = couplingMap(hw, n);
  const W = 360, H = hw === "linear" ? 90 : 200;
  const pts = layout(hw, n, W, H, 34);
  const click = (q) => setPick((p) => (p.length === 2 || p.includes(q) ? [q] : [...p, q]));
  const dist = pick.length === 2 ? bfs(edges, n, pick[0])[pick[1]] : null;
  return (
    <div className="lesson-demo">
      <div className="seg-group">
        {HARDWARE.map((h) => (
          <button key={h.id} className={`seg ${hw === h.id ? "on" : ""}`} onClick={() => { setHw(h.id); setPick([]); }}>{h.label}</button>
        ))}
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="wire-svg">
        {edges.map(([u, v], i) => <line key={i} x1={pts[u].x} y1={pts[u].y} x2={pts[v].x} y2={pts[v].y} className="edge" />)}
        {pick.length === 2 && dist > 1 && (
          <line x1={pts[pick[0]].x} y1={pts[pick[0]].y} x2={pts[pick[1]].x} y2={pts[pick[1]].y} className="want-link" />
        )}
        {pts.map((p, q) => (
          <g key={q} className="wire-node" onClick={() => click(q)} role="button" tabIndex={0}
             onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && click(q)} aria-label={`Qubit Q${q}`}>
            <circle cx={p.x} cy={p.y} r="20" className={`rp-socket ${pick.includes(q) ? "hot" : ""}`} />
            <text x={p.x} y={p.y + 5} className="nlabel">Q{q}</text>
          </g>
        ))}
      </svg>
      <p className={`wire-msg ${dist === 1 ? "good" : dist > 1 ? "bad" : ""}`}>
        {pick.length < 2 ? "Click two qubits to see whether a CNOT can run between them."
          : dist === 1 ? `Q${pick[0]} and Q${pick[1]} are wired together: a CNOT runs directly.`
          : `Q${pick[0]} and Q${pick[1]} are ${dist} steps apart: the router needs at least ${dist - 1} SWAP${dist > 2 ? "s" : ""} (${3 * (dist - 1)} extra CNOTs) before that CNOT can run.`}
      </p>
    </div>
  );
}

/* ---------- 4. noise ---------- */
function NoiseLesson() {
  const [p, setP] = useState(0.02);
  const S0 = demo.strategies.find((s) => s.id === "S0").metrics;
  const W = demo.strategies.find((s) => s.id === demo.winner_id).metrics;
  const rows = [["Plain transpile", S0.cx + 3 * S0.swaps], ["Agent's choice", W.cx + 3 * W.swaps]];
  return (
    <div className="lesson-demo">
      <label className="field">
        <span>Error chance per CNOT: <b className="accent">{(p * 100).toFixed(1)}%</b></span>
        <input type="range" min={0} max={0.05} step={0.0025} value={p} onChange={(e) => setP(Number(e.target.value))} />
      </label>
      <div className="noise-rows">
        {rows.map(([l, k]) => {
          const ok = Math.pow(1 - p, k);
          return (
            <div key={l} className="noise-row">
              <span className="nr-l">{l}<small>{k} CNOT-equivalents</small></span>
              <div className="nr-track"><div className="nr-fill" style={{ width: `${ok * 100}%` }} /></div>
              <b>{(ok * 100).toFixed(0)}%</b>
            </div>
          );
        })}
      </div>
      <p className="muted small">
        Rough rule of thumb: if each CNOT fails with chance p, a circuit with k CNOT-equivalents runs without any
        two-qubit error about (1 − p)<sup>k</sup> of the time. The Lab uses a full simulated noise model instead.
      </p>
    </div>
  );
}

const LESSONS = [
  { t: "Entanglement in one click", body: <>A <Term k="ghz">GHZ state</Term> links several qubits so that measuring them always gives matching results. Compare it with qubits that are just random on their own.</>, demo: <MeasureLesson /> },
  { t: "Chips are wired, not fully connected", body: <>A <Term k="cnot">CNOT</Term> can only run between qubits that are wired together. The wiring is called the <Term k="coupling">coupling map</Term>, and it differs from chip to chip.</>, demo: <WiringLesson /> },
  { t: "SWAPs move qubits around", body: <>When two qubits that must interact aren't neighbours, the <Term k="transpile">transpiler</Term> inserts SWAP gates to move one next to the other. Step through a real routed circuit and watch the labels move.</>,
    demo: <RoutingPlayer hardware={demo.hardware} title="Routing a 5-qubit GHZ circuit"
      options={[{ id: "S0", label: "Plain transpile", circuit: demo.circuits.c_S0, note: "3 SWAPs" },
                { id: "S3", label: "Agent's choice", circuit: demo.circuits.c_S3, note: "no SWAPs" }]} /> },
  { t: "Every extra CNOT costs accuracy", body: <>Each SWAP is three more CNOTs, and every CNOT can introduce an error. That's why fewer SWAPs usually means higher <Term k="fidelity">fidelity</Term>.</>, demo: <NoiseLesson /> },
  { t: "How the agent decides", body: (
      <>
        The agent loops: it tries a routing strategy, simulates it, checks it with <Term k="validation">validation</Term>, and reads the numbers.
        Then it decides whether another strategy could do better. With the AI planner on, an LLM makes those decisions;
        a guard rejects any choice that breaks the rules (for example, picking a circuit that failed validation),
        and the run is then labelled FALLBACK instead of LIVE. In the Lab you can break a circuit on purpose and watch it recover.
      </>), demo: null },
];

export default function Learn({ go }) {
  const [open, setOpen] = useState(null);
  const [q, setQ] = useState("");
  const shown = useMemo(() => TOPICS.filter((x) => (x.t + x.s + x.d).toLowerCase().includes(q.toLowerCase())), [q]);

  return (
    <>
      <div className="page-head">
        <div>
          <h1 className="page-title">Learn the basics</h1>
          <p className="muted lab-sub">Five short, hands-on lessons. Everything you need to follow what the agent does.</p>
        </div>
      </div>

      <div className="lessons">
        {LESSONS.map((l, i) => (
          <Reveal key={l.t} className="glass lesson">
            <div className="lesson-head">
              <span className="lesson-num">{i + 1}</span>
              <h2>{l.t}</h2>
            </div>
            <p className="lesson-body">{l.body}</p>
            {l.demo}
          </Reveal>
        ))}
      </div>

      <div className="page-head glossary-head">
        <h2 className="sec-title left">Glossary</h2>
        <input className="search" placeholder="Search terms" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      <div className="learn-grid">
        {shown.map((x) => (
          <button key={x.t} className={`lcard ${open === x.t ? "open" : ""}`} onClick={() => setOpen(open === x.t ? null : x.t)}>
            <span className="lcard-icon">{x.i}</span>
            <h3>{x.t}</h3>
            <p className="muted">{x.s}</p>
            <div className="lcard-more"><p>{x.d}</p></div>
            <span className="lcard-hint">{open === x.t ? "less −" : "more +"}</span>
          </button>
        ))}
        {shown.length === 0 && <p className="muted">No terms match "{q}".</p>}
      </div>
      <Reveal className="cta glass">
        <h2>See it on a real run</h2>
        <button className="btn-run" onClick={() => go("lab")}><span>Open the Lab</span><i className="shine" /></button>
      </Reveal>
    </>
  );
}
