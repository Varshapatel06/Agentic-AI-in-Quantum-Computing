// Two-qubit cost per strategy: CNOTs + 3 × SWAPs, as animated stacked bars.
import { useEffect, useState } from "react";
import { STRATEGY_INFO } from "../run.js";
import Term from "./Term.jsx";

export default function ReductionChart({ original, strategies, winnerId, title = "How much the agent cut the cost" }) {
  const [grown, setGrown] = useState(false);
  useEffect(() => { const t = setTimeout(() => setGrown(true), 120); return () => clearTimeout(t); }, []);
  if (!strategies?.length) return null;

  const rows = [
    ...(original ? [{ id: "Logical", name: "ideal, ignores wiring", cx: original.metrics.cx, swaps: 0, ref: true }] : []),
    ...strategies.map((s) => ({ id: s.id, name: STRATEGY_INFO[s.id]?.name, cx: s.metrics.cx, swaps: s.metrics.swaps,
      bad: s.validation?.passed === false, win: s.id === winnerId })),
  ];
  const max = Math.max(1, ...rows.map((r) => r.cx + 3 * r.swaps));
  const real = rows.filter((r) => !r.ref && !r.bad);
  const winner = rows.find((r) => r.win);
  const base = rows.find((r) => r.id === "S0" && !r.bad) || real.reduce((a, b) => (a && a.cx + 3 * a.swaps >= b.cx + 3 * b.swaps ? a : b), null);
  const cost = (r) => r.cx + 3 * r.swaps;
  const saved = base && winner && cost(base) > cost(winner) ? Math.round((1 - cost(winner) / cost(base)) * 100) : 0;

  return (
    <section className="glass panel-in reduction">
      <h2 className="ph"><span className="ph-ico">▼</span> {title}</h2>
      {winner && base && (
        <p className="rd-headline">
          {saved > 0
            ? <>Two-qubit cost <b className="amber">{cost(base)}</b> → <b className="better">{cost(winner)}</b> <span className="rd-pct">−{saved}%</span> with {winner.id}</>
            : <>{winner.id} is the best valid option: cost <b className="better">{cost(winner)}</b></>}
        </p>
      )}
      <div className="rd-rows">
        {rows.map((r) => (
          <div key={r.id} className={`rd-row ${r.ref ? "ref" : ""} ${r.bad ? "bad" : ""} ${r.win ? "win" : ""}`}>
            <div className="rd-label"><b>{r.id}</b><span>{r.name}</span></div>
            <div className="rd-track">
              <div className="rd-cx" style={{ width: grown ? `${(r.cx / max) * 100}%` : 0 }} />
              <div className="rd-sw" style={{ width: grown ? `${((3 * r.swaps) / max) * 100}%` : 0 }} />
            </div>
            <div className="rd-val">
              {cost(r)}
              {r.win && <span className="win-tag">chosen</span>}
              {r.bad && <span className="rd-bad">rejected</span>}
            </div>
          </div>
        ))}
      </div>
      <div className="legend-row">
        <span><i className="sw rd-key-cx" />CNOTs</span>
        <span><i className="sw rd-key-sw" />SWAPs × 3 (each <Term k="swap">SWAP</Term> is built from 3 CNOTs)</span>
      </div>
    </section>
  );
}
