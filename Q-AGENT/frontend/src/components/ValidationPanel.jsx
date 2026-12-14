// Validation result with its two levels spelled out, plus the agent explanation.
import { useState } from "react";
import { TypeOnce } from "../fx/Typewriter.jsx";

function Check({ label, hint, state, note }) {
  const icon = state === "pass" ? "✔" : state === "fail" ? "✕" : state === "warn" ? "≠" : "–";
  return (
    <div className={`vcheck ${state}`}>
      <span className="vicon">{icon}</span>
      <div><b>{label}</b><span className="muted small">{hint}</span>{note && <span className="small vnote">{note}</span>}</div>
    </div>
  );
}

export default function ValidationPanel({ validation, explanation, fidelity }) {
  const passed = validation?.passed;
  const unitary = validation?.unitary_equivalent;
  const lines = Array.isArray(explanation) ? explanation : explanation ? [String(explanation)] : [];
  const [shown, setShown] = useState(1);
  const [details, setDetails] = useState(false);
  const state = passed === true ? "pass" : passed === false ? "fail" : "unknown";
  const title = passed === false ? "Validation failed" : unitary ? "Same operation as the original"
    : passed ? "Same state as the original" : "Not reported";
  const uCheck = validation?.checks?.find((c) => c.level === "exact_unitary");

  return (
    <section className="glass panel-in">
      <h2 className="ph"><span className="ph-ico">✓</span> Validation & Explanation</h2>
      <div className="val-row">
        <div className={`val-ring ${state}`}>
          <svg viewBox="0 0 100 100">
            <circle cx="50" cy="50" r="42" className="ring-bg" />
            <circle cx="50" cy="50" r="42" className="ring-fg" />
          </svg>
          <span className="val-icon">{state === "pass" ? "✔" : state === "fail" ? "✕" : "?"}</span>
        </div>
        <div>
          <div className={`val-title ${state}`}>{title}</div>
          {fidelity != null && <div className="muted small">Simulated noisy fidelity: {fidelity.toFixed(3)} (noise model, not hardware)</div>}
        </div>
      </div>

      {validation && (
        <div className="vchecks">
          <Check label="Same state from |0…0⟩" hint="Output state compared exactly, using the recorded qubit layout"
                 state={validation.state_equivalent ? "pass" : "fail"} />
          <Check label="Same operation on every input (unitary)" hint="All 2ⁿ basis inputs compared"
                 state={unitary ? "pass" : unitary === false ? (passed ? "warn" : "fail") : "skip"}
                 note={unitary === false && passed ? "Not unitary-equivalent: it only prepares the same state. Fine for GHZ/Bell preparation, not as a general replacement."
                   : unitary == null ? (uCheck?.ran === false ? "Skipped: only checked for ≤6 logical qubits." : "Not checked.") : null} />
          <p className="muted small vlimit">Checks are exact simulations of the two circuits. They prove nothing about real-hardware noise.</p>
          <button className="adv-toggle small" onClick={() => setDetails(!details)}>{details ? "▾" : "▸"} Proof details</button>
          {details && (
            <ul className="proof">
              {(validation.proven || []).map((t, i) => <li key={"p" + i} className="ok">✔ {t}</li>)}
              {(validation.not_proven || []).map((t, i) => <li key={"n" + i} className="np">○ {t}</li>)}
            </ul>
          )}
        </div>
      )}
      {lines.length > 0 && (
        <div className="terminal">
          <div className="term-bar"><i /><i /><i /><span>agent.explain()</span></div>
          {lines.slice(0, shown).map((l, i) => (
            <p key={i}><span className="term-prompt">›</span> <TypeOnce text={l} delay={i === 0 ? 500 : 120} onDone={() => setShown((s) => Math.max(s, i + 2))} /></p>
          ))}
        </div>
      )}
    </section>
  );
}
