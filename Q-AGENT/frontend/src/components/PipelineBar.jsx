// The agent loop, lit up from the REAL events returned by the backend (no timer guessing).
// While the request is running we only show an "in progress" shimmer, because the backend
// answers once at the end; then the trace is replayed event by event.
import { STAGES, stageColumn } from "../run.js";

export function eventColumns(events) {
  let last = 0;
  return events.map((e) => {
    const c = stageColumn(e.stage);
    if (c >= 0) last = c;
    return c >= 0 ? c : last; // "recover" belongs to the step it recovers from
  });
}

export default function PipelineBar({ events = [], shown = 0, loading }) {
  const cols = eventColumns(events).slice(0, shown);
  const seen = events.slice(0, shown);
  const current = cols.length ? cols[cols.length - 1] : -1;
  const finished = !loading && shown > 0 && shown === events.length;

  return (
    <div className={`pipeline ${loading ? "running" : ""}`}>
      <div className="pipe-track">
        <div className="pipe-fill" style={{ width: loading ? "0%" : `${(Math.max(0, current) / (STAGES.length - 1)) * 100}%` }} />
      </div>
      {STAGES.map((s, i) => {
        const mine = seen.filter((_, j) => cols[j] === i);
        const hadError = mine.some((e) => e.status === "error");
        const recovered = mine.some((e) => e.stage === "recover" || e.status === "retry");
        const state = loading ? "wait" : mine.length === 0 ? "" : i === current && !finished ? "now" : "done";
        const loops = s.k === "Refine" ? mine.filter((e) => e.stage === "refine" && e.tool).length : 0;
        return (
          <div key={s.k} className={`pstep ${state} ${hadError ? "err" : ""}`}>
            <span className="pdot">{state === "done" && !hadError ? "✓" : s.i}</span>
            <span className="plabel">{s.k}{loops > 1 && <em className="loops">×{loops}</em>}</span>
            {hadError && <span className="pflag" title={recovered ? "error detected, agent recovered" : "error"}>{recovered ? "↻" : "!"}</span>}
          </div>
        );
      })}
    </div>
  );
}
