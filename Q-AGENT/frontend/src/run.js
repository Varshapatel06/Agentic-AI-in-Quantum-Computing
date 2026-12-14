// Turns a backend AgentRun into what the panels draw. Pure functions, no React.

export const STRATEGY_INFO = {
  S0: { name: "Baseline", desc: "Plain transpile: trivial layout, basic SWAP routing" },
  S1: { name: "Qiskit optimizer", desc: "Qiskit levels 1-3, cheapest kept" },
  S2: { name: "Placement search", desc: "Every placement on ≤6-qubit chips; Sabre + BFS-greedy heuristic on bigger ones" },
  S3: { name: "GHZ tree", desc: "Rebuilds a GHZ/Bell state along the hardware edges (same state, not same unitary)" },
};

export const PROVIDER_LABEL = { gemini: "Gemini", openai: "OpenAI" };
export const providerName = (p) => PROVIDER_LABEL[p] || (p && p !== "rules" ? p : null);

export const MODE_INFO = {
  live: { label: "LIVE", cls: "live", desc: "An LLM planned the task and chose every next step" },
  fallback: { label: "FALLBACK", cls: "fallback", desc: "Rule-based planner chose the steps; all quantum results are real Qiskit runs" },
  replay: { label: "REPLAY", cls: "replay", desc: "Previously recorded run, not executed now" },
};

// Badge + sentence for a run, naming the real provider and why a run fell back.
export function modeOf(run, fromHistory = false) {
  const prov = providerName(run.llm_provider);
  const u = run.llm_usage || {};
  const base = MODE_INFO[run.mode] || MODE_INFO.fallback;
  if (fromHistory || run.mode === "replay") {
    const orig = run.original_mode || (fromHistory ? run.mode : null);
    return { ...MODE_INFO.replay, label: "REPLAY",
             desc: `Stored ${orig ? orig.toUpperCase() + " " : ""}run${prov ? ` (${prov})` : ""}, shown again, not re-executed` };
  }
  if (run.mode === "live") {
    return { ...base, label: prov ? `LIVE · ${prov}` : "LIVE",
             desc: `${prov || "An LLM"} planned the task, chose every next step and wrote the explanation` };
  }
  if (prov && (u.llm_steps || u.failures?.length || u.overridden?.length)) {
    const why = u.failures?.length ? `${prov} became unavailable (${u.failures[0].step})`
      : u.overridden?.length ? `${u.overridden.length} ${prov} decision(s) were invalid and replaced by rules` : "";
    return { ...base, desc: `${prov} made ${u.llm_steps || 0} step(s), rules made ${u.rule_steps || 0}${why ? ": " + why : ""}. Quantum results are real.` };
  }
  return { ...base, desc: run.llm_provider === null && run.llm_usage ? "No LLM configured: rule-based planner chose the steps; all quantum results are real Qiskit runs" : base.desc };
}

// Pipeline columns, in loop order. "analyze" and "refine" share one column.
export const STAGES = [
  { k: "Plan", i: "◎", stages: ["plan"] },
  { k: "Generate", i: "⊕", stages: ["generate"] },
  { k: "Inspect", i: "⌬", stages: ["inspect"] },
  { k: "Refine", i: "⇄", stages: ["analyze", "refine"] },
  { k: "Simulate", i: "▦", stages: ["simulate"] },
  { k: "Validate", i: "✓", stages: ["validate"] },
  { k: "Explain", i: "✎", stages: ["explain"] },
];

export const stageColumn = (stage) => STAGES.findIndex((s) => s.stages.includes(stage));

// Topology kind from a hardware name like "linear-5"
export const hwKind = (name = "") => String(name).split("-")[0] || "linear";

export function swapPairs(circuit) {
  return (circuit?.gates || []).filter((g) => g.name === "swap").map((g) => g.qubits);
}

export function viewOf(run, fromHistory = false) {
  if (!run || !Array.isArray(run.events)) return null;
  const strategies = run.strategies || [];
  const winner = strategies.find((s) => s.id === run.winner_id) || null;
  const circuit = (s) => (s ? run.circuits?.[s.circuit_id] : null);
  return {
    run,
    mode: modeOf(run, fromHistory),
    pcx: run.events.find((e) => e.stage === "simulate" && e.args?.p_cx != null)?.args.p_cx ?? 0,
    noise: winner?.sim_noisy?.noise || null,
    status: run.status,
    spec: run.spec,
    hardware: run.hardware,
    events: run.events,
    strategies,
    winner,
    original: run.circuits?.c_orig || null,
    optimized: circuit(winner),
    circuitOf: circuit,
    simIdeal: run.sim_ideal,
    simNoisy: winner?.sim_noisy || null,
    validation: run.validation || winner?.validation || null,
    explanation: run.final_explanation || "",
    failedStrategies: run.events
      .filter((e) => e.stage === "recover" && /could not be applied/.test(e.summary))
      .map((e) => ({ id: e.summary.slice(0, 2), why: e.why })),
  };
}

// Old History entries were saved in the pre-integration format.
export const isAgentRun = (r) => !!r && Array.isArray(r.events) && "strategies" in r;
