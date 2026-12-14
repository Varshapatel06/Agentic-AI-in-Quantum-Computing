// Original vs optimized circuit.
// If the backend sends circuits.*.gates = [{ name, qubits: [..] }], it is drawn as an animated SVG.
// Otherwise circuits.*.diagram (Qiskit text drawing) is shown.

const COLOR = {
  h: "#22d3ee", x: "#f43f5e", y: "#f97316", z: "#a855f7", s: "#6366f1", t: "#6366f1", sdg: "#6366f1", tdg: "#6366f1",
  rx: "#f59e0b", ry: "#f59e0b", rz: "#f59e0b", u: "#14b8a6", sx: "#14b8a6",
  cx: "#34d399", cz: "#34d399", swap: "#fbbf24", measure: "#94a3b8",
};
const SKIP = new Set(["barrier", "delay"]);

export function CircuitSVG({ gates, nQubits, highlightSwaps, active = -1 }) {
  const list = gates.map((g, idx) => ({ ...g, _idx: idx })).filter((g) => !SKIP.has(String(g.name).toLowerCase()));
  const colW = 54, rowH = 52, left = 48, top = 30;
  const width = left + (list.length + 1) * colW;
  const height = top + (nQubits - 1) * rowH + 30;
  const y = (q) => top + q * rowH;
  const x = (i) => left + (i + 1) * colW - colW / 2;

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="circuit-svg" style={{ minWidth: Math.min(width, 560) }}>
      <defs>
        <filter id="gglow" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="3" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
        </filter>
      </defs>
      {Array.from({ length: nQubits }, (_, q) => (
        <g key={q}>
          <text x={6} y={y(q) + 5} className="qlabel">q{q}</text>
          <line x1={left - 8} x2={width - 8} y1={y(q)} y2={y(q)} className="wire" style={{ animationDelay: `${q * 80}ms` }} />
        </g>
      ))}
      {list.map((g, i) => {
        const name = String(g.name).toLowerCase();
        const c = COLOR[name] || "#64748b";
        const cx = x(i);
        const qs = g.qubits || [];
        const delay = { animationDelay: `${250 + i * 110}ms` };
        const act = g._idx === active ? " active" : g._idx > active && active >= 0 ? " later" : "";

        if (qs.length === 1) {
          if (name === "measure") {
            return (
              <g key={i} className={"gate" + act} style={delay}>
                <rect x={cx - 16} y={y(qs[0]) - 16} width={32} height={32} rx={6} fill="#0f172a" stroke={c} strokeWidth="1.5" />
                <path d={`M ${cx - 9} ${y(qs[0]) + 6} A 9 9 0 0 1 ${cx + 9} ${y(qs[0]) + 6}`} fill="none" stroke={c} strokeWidth="1.5" />
                <line x1={cx} y1={y(qs[0]) + 6} x2={cx + 7} y2={y(qs[0]) - 8} stroke={c} strokeWidth="1.5" />
              </g>
            );
          }
          return (
            <g key={i} className={"gate" + act} style={delay} filter="url(#gglow)">
              <rect x={cx - 16} y={y(qs[0]) - 16} width={32} height={32} rx={7} fill={c} fillOpacity=".18" stroke={c} strokeWidth="1.6" />
              <text x={cx} y={y(qs[0]) + 5} className="glabel" fill={c}>{name.toUpperCase().slice(0, 3)}</text>
            </g>
          );
        }

        const lo = Math.min(...qs), hi = Math.max(...qs);
        if (name === "swap") {
          const mark = (q) => (
            <g key={q}>
              <line x1={cx - 8} y1={y(q) - 8} x2={cx + 8} y2={y(q) + 8} stroke={c} strokeWidth={3} strokeLinecap="round" />
              <line x1={cx - 8} y1={y(q) + 8} x2={cx + 8} y2={y(q) - 8} stroke={c} strokeWidth={3} strokeLinecap="round" />
            </g>
          );
          return (
            <g key={i} className={`gate ${highlightSwaps ? "swap-glow" : ""}${act}`} style={delay} filter="url(#gglow)">
              <line x1={cx} x2={cx} y1={y(lo)} y2={y(hi)} stroke={c} strokeWidth={2} />
              {qs.map(mark)}
            </g>
          );
        }
        // controlled gates: all but last qubit are controls
        const target = qs[qs.length - 1];
        const controls = qs.slice(0, -1);
        return (
          <g key={i} className={"gate" + act} style={delay} filter="url(#gglow)">
            <line x1={cx} x2={cx} y1={y(lo)} y2={y(hi)} stroke={c} strokeWidth={2} />
            {controls.map((q) => <circle key={q} cx={cx} cy={y(q)} r={6} fill={c} />)}
            {name === "cz" ? (
              <circle cx={cx} cy={y(target)} r={6} fill={c} />
            ) : name === "cx" || name === "ccx" ? (
              <g>
                <circle cx={cx} cy={y(target)} r={13} fill="#05060f" stroke={c} strokeWidth={2} />
                <line x1={cx - 13} x2={cx + 13} y1={y(target)} y2={y(target)} stroke={c} strokeWidth={2} />
                <line x1={cx} x2={cx} y1={y(target) - 13} y2={y(target) + 13} stroke={c} strokeWidth={2} />
              </g>
            ) : (
              <g>
                <rect x={cx - 16} y={y(target) - 16} width={32} height={32} rx={7} fill="#05060f" stroke={c} strokeWidth="1.6" />
                <text x={cx} y={y(target) + 5} className="glabel" fill={c}>{name.toUpperCase().slice(0, 3)}</text>
              </g>
            )}
          </g>
        );
      })}
    </svg>
  );
}

function OneCircuit({ title, tag, circuit, nQubits, highlightSwaps }) {
  if (!circuit) return null;
  const hasGates = Array.isArray(circuit.gates) && circuit.gates.length > 0;
  const n = nQubits || (hasGates ? Math.max(1, ...circuit.gates.flatMap((g) => (g.qubits || []).map((q) => q + 1))) : 1);
  return (
    <div className="circuit-box">
      <div className="box-head"><h3>{title}</h3><span className={`tag ${tag}`}>{tag}</span></div>
      <div className="circuit-scroll">
        {hasGates ? (
          <CircuitSVG gates={circuit.gates} nQubits={n} highlightSwaps={highlightSwaps} />
        ) : circuit.diagram ? (
          <pre className="diagram">{typeof circuit.diagram === "string" ? circuit.diagram : JSON.stringify(circuit.diagram, null, 2)}</pre>
        ) : (
          <p className="muted">No diagram returned.</p>
        )}
      </div>
    </div>
  );
}

export default function CircuitPanel({ original, optimized, optimizedLabel }) {
  return (
    <section className="glass panel-in">
      <h2 className="ph"><span className="ph-ico">⊕</span> Circuits</h2>
      <div className="two-col">
        <OneCircuit title="Logical (what you asked for)" tag="logical" circuit={original} nQubits={original?.n_qubits} />
        <OneCircuit title={optimizedLabel} tag="hardware" circuit={optimized} nQubits={optimized?.n_qubits} highlightSwaps />
      </div>
      <p className="muted small">On hardware, wire Qn is physical qubit n. <span className="amber">✕—✕</span> = SWAP inserted by routing.</p>
    </section>
  );
}
