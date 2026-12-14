import { useState } from "react";
import { Typewriter } from "../fx/Typewriter.jsx";
import { HARDWARE, couplingMap, layout } from "../topology.js";
import { hardwareSize, qubitsInPrompt } from "../api.js";

// Quick-start prompts. Keep these to tasks the quantum engine supports (GHZ 2-10 qubits, Bell).
const EXAMPLES = [
  { label: "3-qubit GHZ", text: "Create a 3-qubit GHZ state optimized for linear hardware connectivity" },
  { label: "4-qubit GHZ", text: "Create a 4-qubit GHZ state and reduce CNOT count" },
  { label: "5-qubit GHZ · depth", text: "Create a 5-qubit GHZ state with the lowest possible depth" },
  { label: "Bell pair · fidelity", text: "Prepare a Bell pair with the best fidelity" },
];

const HINTS = [
  "Create a 4-qubit GHZ state for a linear device…",
  "Prepare a Bell pair and simulate it…",
  "5-qubit GHZ, keep the depth low…",
];

const SHOT_PRESETS = [256, 1024, 4096, 8192];
const SIZES = ["auto", 2, 3, 4, 5, 6, 7, 8];

function MiniTopo({ hw }) {
  const n = hw === "grid" ? 6 : 5, w = 92, h = 52;
  const pts = layout(hw, n, w, h, 9);
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="mini-topo">
      {couplingMap(hw, n).map(([a, b], i) => (
        <line key={i} x1={pts[a].x} y1={pts[a].y} x2={pts[b].x} y2={pts[b].y} />
      ))}
      {pts.map((p, i) => <circle key={i} cx={p.x} cy={p.y} r={4.2} />)}
    </svg>
  );
}

function Toggle({ on, onChange, disabled, label, hint }) {
  return (
    <label className={`toggle ${on ? "on" : ""} ${disabled ? "dis" : ""}`}>
      <input type="checkbox" checked={on} onChange={(e) => onChange(e.target.checked)} disabled={disabled} />
      <span className="knob" />
      <span className="t-text"><b>{label}</b><span className="muted small">{hint}</span></span>
    </label>
  );
}

export default function InputPanel({ form, set, onRun, loading }) {
  const { prompt, hardware, shots, pcx, injectFault, useLlm, hwSize } = form;
  const [focus, setFocus] = useState(false);
  const [adv, setAdv] = useState(false);
  const onKey = (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && !loading && prompt.trim().length >= 3) onRun(); };
  const shotsOk = Number.isInteger(shots) && shots >= 100 && shots <= 20000;
  const asked = qubitsInPrompt(prompt);
  const n = hardwareSize(form);
  const tooSmall = asked && asked > n;

  return (
    <section className="glass input-panel">
      <div className="prompt-wrap">
        <span className="prompt-icon">⟩_</span>
        <textarea
          rows={3}
          value={prompt}
          maxLength={500}
          onChange={(e) => set("prompt", e.target.value)}
          onFocus={() => setFocus(true)}
          onBlur={() => setFocus(false)}
          onKeyDown={onKey}
          aria-label="Describe your quantum task"
        />
        {!prompt && !focus && <div className="fake-placeholder"><Typewriter phrases={HINTS} /></div>}
      </div>

      <div className="examples">
        <span className="muted small">Try:</span>
        {EXAMPLES.map((ex) => (
          <button key={ex.label} className="chip" onClick={() => set("prompt", ex.text)} disabled={loading}>{ex.label}</button>
        ))}
      </div>

      <div className="opt-label">Chip wiring <span className="muted small">(which qubits can talk directly)</span></div>
      <div className="hw-picker">
        {HARDWARE.map((h) => (
          <button key={h.id} className={`hw-card ${hardware === h.id ? "on" : ""}`} onClick={() => set("hardware", h.id)} disabled={loading} title={h.desc}>
            <MiniTopo hw={h.id} />
            <span className="hw-name">{h.label}</span>
            <span className="hw-desc">{h.desc}</span>
          </button>
        ))}
      </div>
      {tooSmall && <p className="warn small">Your prompt asks for {asked} qubits, but the chip only has {n}. Increase the chip size under Advanced settings.</p>}

      <div className="lab-controls">
        <div className="field">
          <span>Noise strength · <b className="accent">{(pcx * 100).toFixed(1)}% per CNOT</b></span>
          <input type="range" min={0} max={0.1} step={0.005} value={pcx} disabled={loading}
                 onChange={(e) => set("pcx", Number(e.target.value))} aria-label="CNOT noise probability" />
          <p className="muted small hint">
            {pcx === 0 ? "No noise: every strategy reaches fidelity 1.0, so they only differ in cost." : "Higher noise makes every extra SWAP hurt more. A SWAP costs 3 CNOTs."}
          </p>
        </div>
        <div className="toggles stack">
          <Toggle on={useLlm} onChange={(v) => set("useLlm", v)} disabled={loading}
                  label="AI planner" hint={useLlm ? "An LLM (Gemini) reads your request and picks every next step. Falls back to rules if it's unavailable." : "Off: a rule-based planner picks the steps."} />
          <Toggle on={injectFault} onChange={(v) => set("injectFault", v)} disabled={loading}
                  label="Break a circuit on purpose" hint="Removes one gate from the first optimized circuit. Watch validation catch it and the agent recover." />
        </div>
      </div>

      <button className="adv-toggle" onClick={() => setAdv(!adv)} aria-expanded={adv}>
        <span className={`chev ${adv ? "open" : ""}`}>▸</span> Advanced settings
        <span className="muted small"> chip size {n} qubits, {shots} shots</span>
      </button>
      <div className={`adv ${adv ? "open" : ""}`}><div className="adv-inner">
      <div className="size-row">
        <span className="muted small">Chip size</span>
        <div className="seg-group">
          {SIZES.map((s) => (
            <button key={s} className={`seg ${hwSize === s ? "on" : ""}`} onClick={() => set("hwSize", s)} disabled={loading}>
              {s === "auto" ? `auto (${n})` : s}
            </button>
          ))}
        </div>
      </div>
        <div className="field">
          <span>Shots <span className="muted small">(how many times the circuit is measured)</span></span>
          <div className="shots-row">
            {SHOT_PRESETS.map((s) => (
              <button key={s} className={`seg ${shots === s ? "on" : ""}`} onClick={() => set("shots", s)} disabled={loading}>{s}</button>
            ))}
            <input type="number" min={100} max={20000} value={shots} className={shotsOk ? "" : "bad"}
                   onChange={(e) => set("shots", Math.round(Number(e.target.value)))} aria-label="Custom shots" />
          </div>
          {!shotsOk && <p className="warn small">Shots must be 100 – 20000.</p>}
        </div>
      </div></div>

      <div className="controls">
        <p className="muted small kbd-hint">Ctrl + Enter to run</p>
        <button className="btn-run" onClick={onRun} disabled={loading || prompt.trim().length < 3 || !shotsOk}>
          <span>{loading ? "Agent working…" : "Run the agent"}</span>
          <i className="shine" />
        </button>
      </div>
    </section>
  );
}
