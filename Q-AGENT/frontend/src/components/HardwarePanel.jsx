// Chip connectivity from AgentRun.hardware (the exact edges the engine used).
// Links where the chosen circuit has a SWAP glow amber.
import { layout, HARDWARE } from "../topology.js";
import { hwKind } from "../run.js";

const same = (e, p) => (e[0] === p[0] && e[1] === p[1]) || (e[0] === p[1] && e[1] === p[0]);

export default function HardwarePanel({ hardware, swapPairs = [], swapCount, layoutMap = {} }) {
  const kind = hwKind(hardware?.name);
  const n = hardware?.n_qubits || 0;
  const edges = hardware?.edges || [];
  const flat = kind === "linear";
  const width = flat ? Math.max(260, 92 + (n - 1) * 96) : 320;
  const height = flat ? 120 : kind === "grid" ? 60 + Math.ceil(n / Math.ceil(Math.sqrt(n))) * 70 : 260;
  const pts = layout(kind, n, width, height, 46);
  const label = HARDWARE.find((h) => h.id === kind)?.label ?? kind;
  const logicalOn = Object.fromEntries(Object.entries(layoutMap).map(([l, p]) => [Number(p), Number(l)]));

  return (
    <section className="glass panel-in">
      <h2 className="ph"><span className="ph-ico">⌬</span> Hardware · <span className="accent">{label}</span> <span className="muted small">· {n} qubits</span></h2>
      {n === 0 ? (
        <p className="muted">No topology returned.</p>
      ) : (
        <svg viewBox={`0 0 ${width} ${height}`} className="hw-svg">
          <defs>
            <radialGradient id="node" cx="35%" cy="35%"><stop offset="0%" stopColor="#a5f3fc" /><stop offset="100%" stopColor="#4f46e5" /></radialGradient>
            <filter id="nglow" x="-80%" y="-80%" width="260%" height="260%"><feGaussianBlur stdDeviation="5" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
          </defs>
          {edges.map((e, i) => {
            const a = pts[e[0]], b = pts[e[1]];
            if (!a || !b) return null;
            const hot = swapPairs.some((p) => same(e, p));
            return (
              <g key={i}>
                <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} className={hot ? "edge hot" : "edge"} />
                {(hot || edges.length <= 12) && (
                  <circle r="3.5" className={hot ? "signal hot" : "signal"}>
                    <animateMotion dur={`${1.6 + (i % 5) * 0.25}s`} repeatCount="indefinite" path={`M ${a.x} ${a.y} L ${b.x} ${b.y}`} />
                  </circle>
                )}
              </g>
            );
          })}
          {pts.map((p, q) => (
            <g key={q} className="node-g" style={{ animationDelay: `${q * 100}ms` }}>
              <circle cx={p.x} cy={p.y} r={26} className="node-ring" />
              <circle cx={p.x} cy={p.y} r={20} fill="url(#node)" filter="url(#nglow)" />
              <text x={p.x} y={p.y + 5} className="nlabel">Q{q}</text>
              {logicalOn[q] != null && <text x={p.x} y={p.y + 42} className="nlogical">holds q{logicalOn[q]}</text>}
            </g>
          ))}
        </svg>
      )}
      <div className="hw-foot">
        <div className="swap-count"><b>{swapCount ?? "—"}</b><span>SWAPs inserted</span></div>
        <p className="muted small">
          Lines = physical qubits that can run a CNOT directly. A CNOT between unconnected qubits needs SWAPs first.
          {swapPairs.length > 0 && <> <span className="amber">Amber</span> = link where routing added a SWAP.</>}
        </p>
      </div>
    </section>
  );
}
