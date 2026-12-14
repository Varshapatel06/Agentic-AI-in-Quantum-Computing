// Measurement histogram: ideal vs noisy (chosen circuit). Bitstrings are Qiskit order: q0 is rightmost.
import { useState } from "react";

export default function SimulationPanel({ ideal, noisy, pcx, noise }) {
  const extra = noise ? [noise.p_1q ? `1q ${noise.p_1q}` : "", noise.p_readout ? `readout ${noise.p_readout}` : ""].filter(Boolean).join(", ") : "";
  const [tab, setTab] = useState(noisy ? "noisy" : "ideal");
  const sim = tab === "noisy" && noisy ? noisy : ideal;
  const counts = sim?.counts || {};
  let entries = Object.entries(counts);
  const total = sim?.shots || entries.reduce((s, [, c]) => s + c, 0) || 1;
  const LIMIT = 6;
  const many = entries.length > LIMIT;
  const rest = many ? entries.sort((a, b) => b[1] - a[1]).slice(LIMIT).reduce((s, [, c]) => s + c, 0) : 0;
  entries = many ? entries.slice(0, LIMIT) : entries.sort(([a], [b]) => a.localeCompare(b));
  if (rest) entries.push(["others", rest]);
  const max = Math.max(1, ...entries.map(([, c]) => c));

  return (
    <section className="glass panel-in">
      <h2 className="ph"><span className="ph-ico">▦</span> Simulation <span className="muted small">· {total} shots</span></h2>
      <div className="seg-group sim-tabs">
        <button className={`seg ${tab === "ideal" ? "on" : ""}`} onClick={() => setTab("ideal")} disabled={!ideal}>Ideal</button>
        <button className={`seg ${tab === "noisy" ? "on" : ""}`} onClick={() => setTab("noisy")} disabled={!noisy}>Noisy · simulated (p = {pcx}{extra ? `, ${extra}` : ""})</button>
      </div>
      {entries.length === 0 ? (
        <p className="muted">No measurement counts returned.</p>
      ) : (
        <div className="hist">
          {entries.map(([state, c], i) => (
            <div key={state} className="hcol" title={`${state}: ${c}`}>
              <span className="hval">{((c / total) * 100).toFixed(1)}%</span>
              <div className="hbar" style={{ "--h": `${(c / max) * 150}px`, animationDelay: `${i * 70}ms` }} />
              <code className="hlbl">{state === "others" ? "other" : `|${state}⟩`}</code>
            </div>
          ))}
        </div>
      )}
      <p className="muted small">
        {tab === "ideal"
          ? "Ideal GHZ: only all-zeros and all-ones, about 50/50. Measuring collapses all qubits together."
          : `With noise, other bitstrings leak in. Simulated fidelity to ideal: ${sim?.fidelity_to_ideal != null ? sim.fidelity_to_ideal.toFixed(3) : "—"} (noise model, not hardware).`}
        {many && ` "other" = ${Object.keys(counts).length - LIMIT} rarer error outcomes combined.`}
      </p>
    </section>
  );
}
