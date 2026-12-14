// Step-by-step replay of the agent's execution trace (AgentRun.events).
import { useEffect, useRef } from "react";
import { providerName } from "../run.js";

const STAGE_ICON = {
  plan: "◎", generate: "⊕", inspect: "⌬", analyze: "◇", refine: "⇄",
  simulate: "▦", validate: "✓", explain: "✎", recover: "↻",
};

function argText(args) {
  const keep = Object.entries(args || {}).filter(([k, v]) => v !== null && v !== "" && k !== "why");
  if (!keep.length) return "";
  return keep.map(([k, v]) => `${k}=${typeof v === "object" ? JSON.stringify(v) : v}`).join(", ");
}

export default function TracePanel({ events, shown, playing, onPlay, onPause, onStep, onAll, onRestart, modeInfo }) {
  const listRef = useRef(null);
  useEffect(() => {
    const el = listRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [shown]);
  const done = shown >= events.length;

  return (
    <section className="glass panel-in trace">
      <div className="trace-head">
        <h2 className="ph"><span className="ph-ico">⟲</span> Agent trace <span className="muted small">· {shown}/{events.length} steps</span></h2>
        <div className="trace-ctl">
          {playing
            ? <button className="chip" onClick={onPause}>❚❚ Pause</button>
            : <button className="chip" onClick={done ? onRestart : onPlay}>{done ? "↺ Replay" : "▶ Play"}</button>}
          <button className="chip" onClick={onStep} disabled={done}>Step ›</button>
          <button className="chip" onClick={onAll} disabled={done}>Show all »</button>
        </div>
      </div>
      <p className="muted small trace-note">
        Every row is a real step the agent ran on the server, replayed here one step at a time. {modeInfo.desc}.
      </p>
      <ol className="trace-list" ref={listRef}>
        {events.slice(0, shown).map((e) => (
          <li key={e.i} className={`tr ${e.status} st-${e.stage}`}>
            <span className="tr-ico">{STAGE_ICON[e.stage] || "•"}</span>
            <div className="tr-body">
              <div className="tr-top">
                <span className="tr-stage">{e.stage}</span>
                <span className="tr-sum">{e.summary}</span>
                {e.duration_ms > 0 && <span className="tr-ms">{e.duration_ms} ms</span>}
              </div>
              {e.tool && <code className="tr-call">{e.tool}({argText(e.args)})</code>}
              {!e.tool && (e.args?.decided_by || e.args?.interpreted_by || e.args?.written_by) && (() => {
                const who = e.args.decided_by || e.args.interpreted_by || e.args.written_by;
                const p = providerName(who);
                return <code className={`tr-call by ${p ? "llm" : "rules"}`}>{e.args.decided_by ? "decided" : e.args.interpreted_by ? "parsed" : "written"} by: {p || "rules"}</code>;
              })()}
              {e.why && <div className="tr-why"><span>why</span> {e.why}</div>}
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
