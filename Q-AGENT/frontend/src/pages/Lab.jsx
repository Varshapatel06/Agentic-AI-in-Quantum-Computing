// The main tool: prompt -> backend agent -> replay of the real trace -> result panels.
import { useEffect, useRef, useState } from "react";
import { runAgent } from "../api.js";
import { viewOf, swapPairs, STRATEGY_INFO } from "../run.js";
import InputPanel from "../components/InputPanel.jsx";
import AgentLoop from "../components/AgentLoop.jsx";
import ReasoningPanel from "../components/ReasoningPanel.jsx";
import RoutingPlayer from "../components/RoutingPlayer.jsx";
import ReductionChart from "../components/ReductionChart.jsx";
import TracePanel from "../components/TracePanel.jsx";
import StrategyTable from "../components/StrategyTable.jsx";
import CircuitPanel from "../components/CircuitPanel.jsx";
import HardwarePanel from "../components/HardwarePanel.jsx";
import MetricsPanel from "../components/MetricsPanel.jsx";
import SimulationPanel from "../components/SimulationPanel.jsx";
import ValidationPanel from "../components/ValidationPanel.jsx";
import RawResponse from "../components/RawResponse.jsx";
import { QLoader } from "../fx/QuantumOrb.jsx";

const STEP_MS = 900;
const TIMEOUT_MS = 90_000;

export const DEFAULT_FORM = {
  prompt: "", hardware: "linear", hwSize: "auto", shots: 2048, pcx: 0.02, injectFault: false, useLlm: true,
};

export default function Lab({ addRun, openRun, clearOpenRun, online }) {
  const [form, setForm] = useState(DEFAULT_FORM);
  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [run, setRun] = useState(null);
  const [shown, setShown] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [selected, setSelected] = useState(null);
  const [runKey, setRunKey] = useState(0);
  const [fromHistory, setFromHistory] = useState(false);
  const traceRef = useRef(null);
  const [beginner, setBeginnerState] = useState(() => { try { return localStorage.getItem("qagent.beginner") !== "0"; } catch { return true; } });
  const setBeginner = (v) => { setBeginnerState(v); try { localStorage.setItem("qagent.beginner", v ? "1" : "0"); } catch { /* ignore */ } };

  const view = viewOf(run, fromHistory);
  const total = view?.events.length ?? 0;
  const traceDone = view && shown >= total;

  // reopened from History
  useEffect(() => {
    if (!openRun) return;
    setForm({ ...DEFAULT_FORM, ...(openRun.form || {}) });
    show(openRun.result, false); setFromHistory(true);
    clearOpenRun();
  }, [openRun]);

  // replay the real events one by one
  useEffect(() => {
    if (!playing || !view) return;
    if (shown >= total) { setPlaying(false); return; }
    const t = setTimeout(() => setShown((s) => s + 1), STEP_MS);
    return () => clearTimeout(t);
  }, [playing, shown, total]);

  function show(result, animate) {
    setRun(result); setError(null); setRunKey((k) => k + 1);
    setSelected(result?.winner_id ?? null);
    setShown(animate ? 1 : result.events.length);
    setPlaying(animate);
    setTimeout(() => traceRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 120);
  }

  async function onRun() {
    setLoading(true); setFromHistory(false); setError(null); setRun(null); setShown(0); setPlaying(false);
    const ctl = new AbortController();
    const timer = setTimeout(() => ctl.abort(), TIMEOUT_MS);
    try {
      const data = await runAgent(form, { signal: ctl.signal });
      show(data, true);
      addRun({ id: Date.now(), time: new Date().toLocaleString(), prompt: form.prompt, hardware: form.hardware, form, result: data });
    } catch (e) {
      setError(e.message);
    } finally {
      clearTimeout(timer);
      setLoading(false);
    }
  }

  const sel = view?.strategies.find((s) => s.id === selected) || view?.winner;
  const selCircuit = sel ? view.circuitOf(sel) : null;
  const selLabel = sel ? `${sel.id} · ${STRATEGY_INFO[sel.id].name}${sel.id === view.winner?.id ? " (chosen)" : ""}` : "Optimized";

  return (
    <>
      <div className="page-head">
        <div>
          <h1 className="page-title">Engineer a circuit</h1>
          <p className="muted lab-sub">Describe a circuit in plain English. The agent builds it, adapts it to the chip you pick, and shows every decision it makes.</p>
        </div>
        <label className={`toggle mini ${beginner ? "on" : ""}`}>
          <input type="checkbox" checked={beginner} onChange={(e) => setBeginner(e.target.checked)} />
          <span className="knob" />
          <span className="t-text"><b>Beginner explanations</b></span>
        </label>
      </div>

      <InputPanel form={form} set={set} onRun={onRun} loading={loading} />

      {loading && (
        <div className="lab-live">
          <AgentLoop running tips={beginner} title="Agent at work" />
          <ReasoningPanel running />
        </div>
      )}

      {error && !loading && (
        <div className="glass error-box">
          <div className="err-icon">⚠</div>
          <div>
            <b>Run failed</b>
            <p>{error}</p>
            {online === false && (
              <p className="muted small">The backend isn't responding. Start the FastAPI server (default http://localhost:8000), then run again.</p>
            )}
          </div>
        </div>
      )}

      {view && !loading && (
        <div key={runKey} className="results">
          <div className="understood glass panel-in" ref={traceRef}>
            <span className={`mode-badge ${view.mode.cls}`} title={view.mode.desc}>{view.mode.label}</span>
            <span className="u-label mode-desc">{view.mode.desc}</span>
            {view.spec && <>
              <span className="u-chip">{view.spec.task.toUpperCase()}</span>
              <span className="u-chip">{view.spec.n_qubits} qubits</span>
              <span className="u-chip">{view.hardware.name}</span>
              <span className="u-chip">goal: {view.spec.objective.replace("_", " ")}</span>
            </>}
            <span className={`u-chip st-${view.status}`}>{view.status}</span>
          </div>

          <div className="lab-live">
            <AgentLoop events={view.events} shown={shown} tips={beginner}
              controls={(
                <div className="trace-ctl">
                  {playing
                    ? <button className="chip" onClick={() => setPlaying(false)}>❚❚ Pause</button>
                    : <button className="chip" onClick={() => (traceDone ? (setShown(1), setPlaying(true)) : setPlaying(true))}>{traceDone ? "↺ Replay" : "▶ Play"}</button>}
                  <button className="chip" onClick={() => { setPlaying(false); setShown((s) => Math.min(total, s + 1)); }} disabled={traceDone}>Step ›</button>
                  <button className="chip" onClick={() => { setPlaying(false); setShown(total); }} disabled={traceDone}>Skip to result »</button>
                </div>
              )} />
            <ReasoningPanel events={view.events} shown={shown} />
          </div>

          {traceDone && view.status === "failed" && (() => {
            const question = view.explanation.trim().endsWith("?");
            return (
              <div className={`glass status-box panel-in ${question ? "ask" : "failed"}`}>
                <div className="sb-icon">{question ? "?" : "✕"}</div>
                <div>
                  <span className="sb-tag">{question ? "NEEDS INPUT" : "FAILED"}</span>
                  <b>{question ? "The agent needs more information" : "The run failed: no circuit was accepted"}</b>
                  <p>{view.explanation}</p>
                </div>
              </div>
            );
          })()}
          {traceDone && view.status === "partial" && (
            <div className="glass status-box partial panel-in">
              <div className="sb-icon">◐</div>
              <div>
                <span className="sb-tag">PARTIAL</span>
                <b>Partial result: the run hit its time limit</b>
                <p>Showing the best strategy that passed validation before the deadline. Some strategies were not tried
                  {view.simIdeal ? "" : " and the ideal simulation was skipped"}.</p>
              </div>
            </div>
          )}

          {traceDone && view.strategies.length > 0 && <>
            <RoutingPlayer key={run.run_id} hardware={view.hardware} tips={beginner}
              initial={(view.strategies.find((x) => x.metrics.swaps > 0 && x.validation?.passed) || view.winner || view.strategies[0]).id}
              options={view.strategies.map((x) => ({
                id: x.id, circuit: view.circuitOf(x),
                label: `${x.id}${x.id === view.winner?.id ? " ✓" : ""}${x.validation?.passed === false ? " ✕" : ""}`,
                note: `${STRATEGY_INFO[x.id].name}${x.validation?.passed === false ? " (rejected by validation)" : x.id === view.winner?.id ? " (chosen)" : ""}`,
              }))} />
            <ReductionChart original={view.original} strategies={view.strategies} winnerId={view.winner?.id} />
            <StrategyTable strategies={view.strategies} winnerId={view.winner?.id} selected={sel?.id}
                           onSelect={setSelected} original={view.original} failed={view.failedStrategies} pcx={view.pcx} />
            <CircuitPanel original={view.original} optimized={selCircuit} optimizedLabel={selLabel} />
            <div className="two-col">
              <HardwarePanel hardware={view.hardware} swapPairs={swapPairs(selCircuit)} swapCount={sel?.metrics.swaps}
                             layoutMap={selCircuit?.layout} />
              <MetricsPanel original={view.original?.metrics} optimized={sel?.metrics} label={sel?.id} />
            </div>
            {view.winner && (
              <div className="two-col">
                <SimulationPanel ideal={view.simIdeal} noisy={view.simNoisy} pcx={view.pcx} noise={view.noise} />
                <ValidationPanel validation={view.validation} explanation={view.explanation} fidelity={view.winner.metrics.fidelity} />
              </div>
            )}
          </>}

          {traceDone && (
            <details className="glass log-details">
              <summary>Full step log <span className="muted small">({view.events.length} steps, with tool calls and timings)</span></summary>
              <TracePanel
                events={view.events} shown={shown} playing={playing} modeInfo={view.mode}
                onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)}
                onStep={() => { setPlaying(false); setShown((s) => Math.min(total, s + 1)); }}
                onAll={() => { setPlaying(false); setShown(total); }}
                onRestart={() => { setShown(1); setPlaying(true); }}
              />
            </details>
          )}
          {traceDone && <RawResponse data={run} />}
        </div>
      )}

      {!view && !loading && !error && (
        <AgentLoop tips={beginner} title="What the agent will do"
          note="Pick an example above (or type your own) and press Run. The agent will move around this loop: plan, build, then analyze, refine and simulate until no strategy can do better." />
      )}
    </>
  );
}
