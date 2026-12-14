// Before/after metrics with animated numbers and comparison bars. Lower = better for all four.
import { CountUp } from "../fx/Reveal.jsx";

const ROWS = [
  ["cx_equivalent", "CX-equivalent cost"],
  ["cx", "CNOT count"],
  ["swaps", "SWAPs"],
  ["depth", "Depth"],
  ["total_gates", "Total gates"],
];

function verdict(b, a) {
  if (typeof b !== "number" || typeof a !== "number") return { cls: "", text: "—" };
  if (a < b) return { cls: "better", text: `▼ ${b - a}` };
  if (a > b) return { cls: "worse", text: `▲ ${a - b}` };
  return { cls: "same", text: "=" };
}

export default function MetricsPanel({ original, optimized, label = "optimized" }) {
  return (
    <section className="glass panel-in">
      <h2 className="ph"><span className="ph-ico">▤</span> Logical vs {label}</h2>
      <div className="legend-row"><span><i className="sw orig" />original</span><span><i className="sw opt" />{label}</span></div>
      <div className="metric-list">
        {ROWS.map(([key, label], idx) => {
          const b = original?.[key], a = optimized?.[key];
          const max = Math.max(1, Number(b) || 0, Number(a) || 0);
          const v = verdict(b, a);
          return (
            <div className="metric" key={key} style={{ animationDelay: `${idx * 90}ms` }}>
              <div className="m-top">
                <span className="m-label">{label}</span>
                <span className="m-nums"><CountUp value={b} immediate /> <span className="arrow">→</span> <b><CountUp value={a} immediate /></b></span>
                <span className={`m-verdict ${v.cls}`}>{v.text}</span>
              </div>
              <div className="m-bars">
                <div className="mbar orig" style={{ "--w": `${((Number(b) || 0) / max) * 100}%` }} />
                <div className="mbar opt" style={{ "--w": `${((Number(a) || 0) / max) * 100}%` }} />
              </div>
            </div>
          );
        })}
      </div>
      <p className="muted small">▼ fewer · = unchanged · ▲ more. The logical circuit ignores the hardware, so routing usually adds cost; the goal is to add as little as possible.</p>
    </section>
  );
}
