// S0-S3 side by side, from AgentRun.strategies. Click a row to draw that circuit.
import { STRATEGY_INFO } from "../run.js";

const ORDER = ["S0", "S1", "S2", "S3"];

export default function StrategyTable({ strategies, winnerId, selected, onSelect, original, failed = [], pcx }) {
  const byId = Object.fromEntries(strategies.map((s) => [s.id, s]));
  const tried = strategies.map((s) => s.metrics.cx_equivalent);
  const best = tried.length ? Math.min(...tried) : null;

  return (
    <section className="glass panel-in">
      <h2 className="ph"><span className="ph-ico">⚖</span> Strategy comparison</h2>
      <div className="table-wrap">
        <table className="strat">
          <thead>
            <tr>
              <th>Strategy</th><th title="CNOT gates">CX</th><th title="SWAP gates inserted by routing">SWAP</th>
              <th title="CX + 3 × SWAP: the real two-qubit cost">CX-eq</th><th>Depth</th>
              <th title={`SIMULATED fidelity to the ideal output under the noise model (p_cx = ${pcx}); not a hardware measurement`}>Sim. fidelity</th>
              <th title="State: same output from |0…0⟩. Unitary: same operation on every input (≤6 logical qubits).">Valid</th>
            </tr>
          </thead>
          <tbody>
            {original && (
              <tr className="ref">
                <td><b>Logical</b><span className="muted small">ignores hardware</span></td>
                <td>{original.metrics.cx}</td><td>0</td><td>{original.metrics.cx_equivalent}</td><td>{original.metrics.depth}</td>
                <td>—</td><td>—</td>
              </tr>
            )}
            {ORDER.map((id) => {
              const s = byId[id];
              const info = STRATEGY_INFO[id];
              if (!s) {
                const f = failed.find((x) => x.id === id);
                return (
                  <tr key={id} className="untried">
                    <td><b>{id}</b> {info.name}<span className="muted small">{info.desc}</span></td>
                    <td colSpan={6} className="muted small">
                      {f ? `Could not be applied: ${f.why}` : "Not run: the agent decided it could not improve the result."}
                    </td>
                  </tr>
                );
              }
              const m = s.metrics;
              const ok = s.validation?.passed;
              return (
                <tr key={id}
                    className={`${id === winnerId ? "win" : ""} ${id === selected ? "sel" : ""} ${ok === false ? "bad" : ""}`}
                    onClick={() => onSelect(id)} title="Click to show this circuit">
                  <td><b>{id}</b> {info.name}{id === winnerId && <span className="win-tag">chosen</span>}
                    <span className="muted small">{info.desc}</span></td>
                  <td>{m.cx}</td>
                  <td className={m.swaps ? "amber" : ""}>{m.swaps}</td>
                  <td className={m.cx_equivalent === best ? "better" : ""}><b>{m.cx_equivalent}</b></td>
                  <td>{m.depth}</td>
                  <td>
                    {m.fidelity != null ? (
                      <div className="fid"><span>{m.fidelity.toFixed(3)}</span><i style={{ "--w": `${m.fidelity * 100}%` }} /></div>
                    ) : "—"}
                  </td>
                  <td className={ok ? "better" : "worse"}>
                    {ok ? "✔" : ok === false ? "✕ rejected" : "?"}
                    {ok && <span className="muted small vlevel">{s.validation?.unitary_equivalent ? "unitary" : s.validation?.unitary_equivalent === false ? "state only" : "state"}</span>}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="muted small">CX-eq = CX + 3 × SWAP (a SWAP is built from 3 CNOTs). Lower is better. A circuit that fails validation is never chosen.
        Fidelity is simulated with a noise model, not measured on hardware.</p>
    </section>
  );
}
