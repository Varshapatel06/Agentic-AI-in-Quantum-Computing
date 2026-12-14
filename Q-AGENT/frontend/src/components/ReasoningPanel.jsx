// The agent's decisions as a conversation: what it chose and why, in its own words.
import { useEffect, useRef } from "react";
import { providerName } from "../run.js";

function itemsOf(events) {
  const out = [];
  for (const e of events) {
    const by = e.args?.decided_by || e.args?.interpreted_by || e.args?.written_by;
    if (by) {
      const p = providerName(by);
      out.push({ i: e.i, kind: p ? "llm" : "rules", who: p || "Rule-based planner", title: e.summary, text: e.why });
    } else if (e.stage === "recover") {
      out.push({ i: e.i, kind: "alert", who: "Agent noticed", title: e.summary, text: e.why });
    } else if (e.stage === "validate" && e.status === "error") {
      out.push({ i: e.i, kind: "alert", who: "Validation", title: e.summary, text: "" });
    }
  }
  return out;
}

export default function ReasoningPanel({ events = [], shown = 0, running = false }) {
  const items = itemsOf(events.slice(0, shown));
  const ref = useRef(null);
  useEffect(() => { const el = ref.current; if (el) el.scrollTop = el.scrollHeight; }, [items.length]);

  return (
    <section className="glass panel-in reasoning">
      <h2 className="ph"><span className="ph-ico">✦</span> Agent's reasoning</h2>
      <div className="rs-list" ref={ref}>
        {items.length === 0 && (
          <p className="muted small">{running ? "Waiting for the agent's first decision…" : "The agent's decisions and reasons appear here as the run replays."}</p>
        )}
        {items.map((it) => (
          <div key={it.i} className={`rs-item ${it.kind}`}>
            <span className="rs-avatar" aria-hidden="true">{it.kind === "llm" ? it.who[0] : it.kind === "alert" ? "!" : "R"}</span>
            <div className="rs-bubble">
              <div className="rs-who">{it.who}</div>
              <div className="rs-title">{it.title}</div>
              {it.text && <div className="rs-text">{it.text}</div>}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
