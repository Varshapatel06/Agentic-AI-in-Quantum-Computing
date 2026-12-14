// Past runs saved in this browser. "Open" reloads a run in the Lab (shown as a stored result, not re-executed).
import { Reveal } from "../fx/Reveal.jsx";
import { isAgentRun, modeOf } from "../run.js";

export default function History({ history, clear, open }) {
  const runs = history.filter((h) => isAgentRun(h.result));
  return (
    <>
      <div className="page-head">
        <div>
          <h1 className="page-title">History</h1>
        </div>
        {history.length > 0 && <button className="btn-ghost" onClick={clear}>Clear all</button>}
      </div>
      {runs.length === 0 ? (
        <div className="empty glass"><p>No runs yet. Your results from the Lab will show up here.</p></div>
      ) : (
        <div className="hist-list">
          {runs.map((h, i) => {
            const r = h.result;
            const o = r.circuits?.c_orig?.metrics;
            const w = (r.strategies || []).find((s) => s.id === r.winner_id);
            const ok = w?.validation?.passed;
            const mode = modeOf(r);
            return (
              <Reveal key={h.id} delay={Math.min(i, 6) * 60} className="glass hrow">
                <div className={`hstatus ${r.status === "failed" ? "fail" : r.status === "partial" ? "partial" : ok ? "pass" : ""}`}
                     title={r.status}>{r.status === "failed" ? "✕" : r.status === "partial" ? "◐" : ok ? "✔" : "?"}</div>
                <div className="hmain">
                  <div className="hprompt" title={h.prompt}>{h.prompt}</div>
                  <div className="muted small">
                    {h.time} · <span className={`mode-badge sm ${mode.cls}`}>{mode.label}</span> · {r.spec ? `${r.spec.task.toUpperCase()} · ${r.spec.n_qubits} qubits · ` : ""}{r.hardware?.name}
                    {h.form?.injectFault ? " · fault injected" : ""}
                  </div>
                </div>
                <div className="hmetrics">
                  <span>Winner <b>{r.winner_id ?? "—"}</b></span>
                  <span>CX-eq <b>{o?.cx_equivalent ?? "—"}→{w?.metrics.cx_equivalent ?? "—"}</b></span>
                  <span>Fidelity <b>{w?.metrics.fidelity != null ? w.metrics.fidelity.toFixed(3) : "—"}</b></span>
                </div>
                <button className="chip" onClick={() => open(h)}>Open →</button>
              </Reveal>
            );
          })}
        </div>
      )}
    </>
  );
}
