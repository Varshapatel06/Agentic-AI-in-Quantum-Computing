// The agentic loop, drawn as a real loop: Plan → Generate → (Analyze → Refine → Simulate)* → Result.
// Driven by AgentRun.events: a token travels to the stage of each event as the trace replays.
import { providerName } from "../run.js";

export const LOOP_STAGES = {
  Plan: { x: 70, y: 150, icon: "◎" },
  Generate: { x: 185, y: 150, icon: "⊕" },
  Analyze: { x: 305, y: 150, icon: "◇" },
  Refine: { x: 452, y: 66, icon: "⇄" },
  Simulate: { x: 452, y: 234, icon: "▦" },
  Result: { x: 305, y: 272, icon: "✓" },
};
const C = { x: 400, y: 150, r: 98 };

export const STAGE_TIPS = {
  Plan: "The agent reads your sentence and works out what circuit you want: its type, how many qubits, and the goal (fewer CNOTs, low depth or high fidelity).",
  Generate: "It builds the ideal circuit, then checks it against the chip's wiring to find two-qubit gates between qubits that aren't connected.",
  Analyze: "It reads the real measured numbers (SWAPs, depth, simulated fidelity, validation) and decides what to try next, or that it's done.",
  Refine: "It rewrites the circuit for the chip with one routing strategy, inserting SWAP gates wherever two qubits that must interact aren't neighbours.",
  Simulate: "It runs the new circuit on a noisy simulator to measure how close its output is to the ideal one.",
  Result: "It keeps the best circuit that passed validation, simulates it once more without noise, and explains the choice.",
};

// Which loop stage an event belongs to.
export function stageOfEvents(events) {
  let last = "Plan";
  return events.map((e) => {
    let s;
    if (e.stage === "plan") s = "Plan";
    else if (e.stage === "generate" || e.stage === "inspect") s = "Generate";
    else if (e.stage === "analyze" || e.stage === "validate") s = "Analyze";
    else if (e.stage === "refine") s = "Refine";
    else if (e.stage === "simulate") s = e.args?.noisy === false ? "Result" : "Simulate";
    else if (e.stage === "explain") s = "Result";
    else s = last; // recover: stays where the problem was found
    last = s;
    return s;
  });
}

const pt = (deg) => ({ x: C.x + C.r * Math.cos((deg * Math.PI) / 180), y: C.y + C.r * Math.sin((deg * Math.PI) / 180) });
const arc = (a, b) => { const p = pt(a), q = pt(b); return `M ${p.x} ${p.y} A ${C.r} ${C.r} 0 0 1 ${q.x} ${q.y}`; };

export default function AgentLoop({ events = [], shown = 0, running = false, tips = true, controls = null, title = "Agent loop", note = null }) {
  const stages = stageOfEvents(events).slice(0, shown);
  const seen = events.slice(0, shown);
  const current = stages[stages.length - 1] || null;
  const cur = seen[seen.length - 1];
  const visited = new Set(stages);
  const rounds = seen.filter((e) => e.stage === "refine" && e.tool).length;
  const curStrategy = [...seen].reverse().find((e) => e.stage === "refine" && e.args?.strategy)?.args.strategy;
  const errStage = cur && (cur.status === "error") ? current : null;
  const retryStage = cur && (cur.status === "retry") ? current : null;
  const tok = current ? LOOP_STAGES[current] : LOOP_STAGES.Plan;
  const who = cur && providerName(cur.args?.decided_by || cur.args?.interpreted_by || cur.args?.written_by);

  return (
    <section className={`glass panel-in agent-loop ${running ? "running" : ""}`}>
      <div className="trace-head">
        <h2 className="ph"><span className="ph-ico">⟳</span> {title}</h2>
        {controls}
      </div>
      <svg viewBox="20 0 560 330" className="loop-svg" role="img"
           aria-label={`Agent loop. Current stage: ${current || (running ? "running" : "idle")}`}>
        <defs>
          <marker id="lp-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M 0 0 L 10 5 L 0 10 z" className="lp-arrowhead" />
          </marker>
          <filter id="lp-glow" x="-80%" y="-80%" width="260%" height="260%"><feGaussianBlur stdDeviation="5" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
        </defs>

        {/* the loop ring + its label */}
        <circle cx={C.x} cy={C.y} r={C.r + 26} className="lp-ring-bg" />
        <path d={arc(196, 284)} className={`lp-path ${visited.has("Refine") ? "on" : ""}`} markerEnd="url(#lp-arrow)" />
        <path d={arc(310, 410)} className={`lp-path ${visited.has("Simulate") ? "on" : ""}`} markerEnd="url(#lp-arrow)" />
        <path d={arc(76, 164)} className={`lp-path ${rounds > 0 && visited.has("Simulate") ? "on" : ""}`} markerEnd="url(#lp-arrow)" />
        {/* entry + exit */}
        <line x1="96" y1="150" x2="157" y2="150" className={`lp-path ${visited.has("Generate") ? "on" : ""}`} markerEnd="url(#lp-arrow)" />
        <line x1="211" y1="150" x2="277" y2="150" className={`lp-path ${visited.has("Analyze") ? "on" : ""}`} markerEnd="url(#lp-arrow)" />
        <line x1="305" y1="177" x2="305" y2="242" className={`lp-path exit ${visited.has("Result") ? "on" : ""}`} markerEnd="url(#lp-arrow)" />
        <text x="272" y="215" className="lp-small">done</text>

        <text x={C.x} y={C.y - 6} className="lp-center-big">{rounds ? `Round ${rounds}` : running ? "…" : "Loop"}</text>
        <text x={C.x} y={C.y + 16} className="lp-center-small">{curStrategy ? `trying ${curStrategy}` : "repeats until no better"}</text>
        {!curStrategy && <text x={C.x} y={C.y + 32} className="lp-center-small">strategy is left</text>}

        {Object.entries(LOOP_STAGES).map(([name, s]) => {
          const cls = [
            "lp-node",
            visited.has(name) ? "done" : "",
            current === name ? "now" : "",
            errStage === name ? "err" : "",
            retryStage === name ? "retry" : "",
          ].join(" ");
          return (
            <g key={name} className={cls}>
              <circle cx={s.x} cy={s.y} r="25" className="lp-disc" />
              <text x={s.x} y={s.y + 6} className="lp-icon">{s.icon}</text>
              <text x={name === "Result" ? s.x + 38 : s.x} y={name === "Refine" || name === "Analyze" ? s.y - 34 : name === "Result" ? s.y + 5 : s.y + 44}
                    className={`lp-label ${name === "Result" ? "left" : ""}`}>{name}</text>
            </g>
          );
        })}

        {/* travelling token */}
        {(current || running) && (
          <g className="lp-token" style={{ transform: `translate(${tok.x}px, ${tok.y}px)` }}>
            <circle r="31" className="lp-token-ring" filter="url(#lp-glow)" />
          </g>
        )}
      </svg>

      <div className="loop-caption" aria-live="polite">
        {running && !current && <p className="muted">The agent is working on the server. Each step appears here when it finishes.</p>}
        {current && (
          <>
            <div className="lc-now">
              <b>{current}</b>
              {who && <span className="lc-who">{who}</span>}
              <span>{cur?.summary}</span>
            </div>
            {tips && <p className="lc-tip">{STAGE_TIPS[current]}</p>}
          </>
        )}
        {!running && !current && <p className="muted">{note || "Run the agent to watch it move around this loop."}</p>}
      </div>
    </section>
  );
}
