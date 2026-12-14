"""Q-AGENT orchestrator: Plan -> Generate -> Inspect -> (Analyze -> Refine -> Simulate -> Validate)* -> Explain.

The loop is driven by a "brain" (Gemini or OpenAI via llm.py, or the rule-based fallback) that
sees the real metrics of every strategy tried so far and chooses the next action. Every step is
recorded as an AgentEvent so the frontend can replay the trace.

Mode reporting (AgentRun.mode / llm_usage):
  live      an LLM made EVERY brain step (parse, every decision, explanation) and none was overridden
  fallback  no LLM, or at least one step was done by the rules (LLM failure, timeout, or an invalid
            LLM decision replaced by the guard). llm_usage says exactly which.

Deadline: the whole run (LLM calls and tool calls included) is bounded by options.deadline_s or the
deadline_s argument. Each tool/LLM call only gets the time that is left; when time runs out the
agent stops, returns the best validated result so far with status "partial" (or "failed").

Returns the shared AgentRun schema from backend/schemas/models.py.
"""

import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from typing import Any, Optional

from backend.agent import fallback
from backend.agent.decisions import Decision, ParsedTask, rank_key
from backend.agent.llm import PROVIDER_LABEL, LLMUnavailable, get_brain, redact
from backend.quantum.convert import circuit_to_data, data_to_circuit
from backend.schemas.models import (
    AgentEvent,
    AgentRun,
    AgentRunRequest,
    CircuitData,
    CircuitSpec,
    NoiseConfig,
    StrategyResult,
)
from backend.tools.allowlist import STRATEGIES
from backend.tools.registry import ToolRegistry, build_default_registry

STRATEGY_NAMES = {
    "S0": "Baseline transpile",
    "S1": "Qiskit optimizer (levels 1-3)",
    "S2": "Placement search",
    "S3": "GHZ tree synthesis",
}
MAX_DECISIONS = 6          # hard cap on loop iterations
DEFAULT_DEADLINE_S = 60.0  # whole-run budget, tools and LLM calls included
LLM_CALL_MAX_S = 25.0      # one LLM call never gets more than this

_BRAIN_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="qagent-llm")


class _Run:
    """Mutable state of one agent run."""

    def __init__(self, req: AgentRunRequest, brain: Any, registry: ToolRegistry, deadline_s: float):
        self.req = req
        self.opts = req.options
        self.brain = brain
        self.provider = getattr(brain, "name", None) if brain is not None else None
        self.noise = NoiseConfig(p_cx=self.opts.p_cx, p_1q=self.opts.p_1q, p_readout=self.opts.p_readout)
        self.registry = registry
        self.events: list[AgentEvent] = []
        self.circuits: dict[str, CircuitData] = {}
        self.strategies: list[StrategyResult] = []
        self.failed: list[dict] = []
        self.fault_pending = self.opts.inject_fault
        self.usage = {"llm_steps": 0, "rule_steps": 0, "overridden": [], "failures": []}
        self.deadline_s = deadline_s
        self.t0 = time.monotonic()
        self.t_end = self.t0 + deadline_s
        self.deadline_hit = False

    @property
    def label(self) -> str:
        return PROVIDER_LABEL.get(self.provider or "", self.provider or "LLM")

    # -- time ---------------------------------------------------------------
    def remaining(self) -> float:
        return self.t_end - time.monotonic()

    def time_left(self) -> bool:
        return self.remaining() > 0

    # -- trace -------------------------------------------------------------
    def emit(self, stage, summary, tool=None, args=None, why="", status="ok", duration_ms=0):
        self.events.append(AgentEvent(
            i=len(self.events), stage=stage, tool=tool, args=args or {},
            summary=summary, why=why, status=status, duration_ms=duration_ms,
        ))

    def tool(self, stage: str, name: str, display_args: dict, **args) -> dict:
        res = self.registry.call(name, timeout_s=self.remaining(), **args)
        if res["status"] == "success":
            return res
        if res.get("timed_out"):
            self.deadline_hit = True
        self.emit(stage, f"{name} failed: {res['error']}", tool=name, args=display_args,
                  status="error", duration_ms=res["duration_ms"])
        return res

    # -- brain with automatic fallback ---------------------------------------
    def think(self, what: str, live_fn, rule_fn):
        """Ask the LLM (bounded by the deadline); on any failure switch the rest of the run to rules."""
        if self.brain is not None:
            t0 = time.perf_counter()
            budget = min(LLM_CALL_MAX_S, self.remaining())
            try:
                if budget <= 0:
                    raise LLMUnavailable("no time left in the run deadline")
                future = _BRAIN_POOL.submit(live_fn)
                try:
                    out = future.result(timeout=budget)
                except FutureTimeout:
                    raise LLMUnavailable(f"{self.label} call exceeded {budget:.1f}s (run deadline)") from None
                self.usage["llm_steps"] += 1
                return out, self.provider
            except LLMUnavailable as exc:
                msg = redact(str(exc))[:300]
                self.usage["failures"].append({"step": what, "error": msg})
                self.brain = None
                self.emit("recover", f"{self.label} unavailable during {what}; switched to the rule-based planner.",
                          why=msg, status="retry", duration_ms=_ms(t0))
        self.usage["rule_steps"] += 1
        return rule_fn(), "rules"

    def mode(self) -> str:
        used_llm = self.provider is not None and self.usage["llm_steps"] > 0
        return "live" if used_llm and self.usage["rule_steps"] == 0 else "fallback"


def run_agent(
    request: AgentRunRequest,
    brain: Any = "auto",
    registry: Optional[ToolRegistry] = None,
    deadline_s: float = DEFAULT_DEADLINE_S,
) -> AgentRun:
    """Run the full agent loop. brain="auto" uses the configured LLM if options.use_llm is true."""
    if request.options.deadline_s is not None:
        deadline_s = request.options.deadline_s
    if brain == "auto":
        brain = get_brain(timeout_s=min(LLM_CALL_MAX_S, deadline_s)) if request.options.use_llm else None
    elif not request.options.use_llm:
        brain = None
    run = _Run(request, brain, registry or build_default_registry(), deadline_s)
    try:
        return _execute(run)
    except Exception as exc:  # last-resort guard: never crash the API
        run.emit("recover", f"Unexpected agent error: {type(exc).__name__}: {redact(str(exc))}", status="error")
        return _finish(run, status="failed", spec=None, winner=None,
                       explanation=f"The agent stopped because of an internal error: {redact(str(exc))}")


def _execute(run: _Run) -> AgentRun:
    req, hw = run.req, run.req.hardware

    # 1. PLAN ------------------------------------------------------------------
    t0 = time.perf_counter()
    parsed, who = run.think("planning",
                            lambda: run.brain.parse(req.prompt),
                            lambda: fallback.parse_prompt(req.prompt))
    parsed = _sanity_check(parsed, req.prompt)
    run.emit("plan", f"Understood: {parsed.task.upper()}, {parsed.n_qubits} qubits, objective {parsed.objective}"
             if not parsed.needs_clarification else "Request needs clarification",
             args={"interpreted_by": who, **parsed.model_dump()},
             why=f"Prompt parsed by {PROVIDER_LABEL.get(who, 'rule-based parser')}.",
             duration_ms=_ms(t0))
    if parsed.needs_clarification:
        return _finish(run, "failed", None, None, parsed.clarification_question)
    if parsed.n_qubits > hw.n_qubits:
        msg = f"A {parsed.n_qubits}-qubit circuit does not fit on '{hw.name}' ({hw.n_qubits} qubits). Choose larger hardware."
        run.emit("plan", msg, status="error")
        return _finish(run, "failed", None, None, msg)

    spec = CircuitSpec(task=parsed.task, n_qubits=parsed.n_qubits, objective=parsed.objective)

    # 2. GENERATE ----------------------------------------------------------------
    res = run.tool("generate", "create_circuit", spec.model_dump(), spec=spec)
    if res["status"] != "success":
        return _finish(run, "failed", spec, None, "Could not build the logical circuit.")
    original: CircuitData = res["data"]
    run.circuits[original.id] = original
    run.emit("generate", f"Built logical {spec.task.upper()} circuit: {original.metrics.cx} CX, depth {original.metrics.depth}",
             tool="create_circuit", args=spec.model_dump(), duration_ms=res["duration_ms"])

    # 3. INSPECT -----------------------------------------------------------------
    res = run.tool("inspect", "inspect_circuit", {"circuit": original.id, "hardware": hw.name}, circuit=original, hardware=hw)
    if res["status"] != "success":
        return _finish(run, "failed", spec, None, "Could not inspect the circuit against the hardware.")
    issues = res["data"].issues
    run.emit("inspect",
             f"{len(issues)} two-qubit gate(s) not on the {hw.name} coupling map" if issues
             else f"All two-qubit gates already fit the {hw.name} coupling map",
             tool="inspect_circuit", args={"circuit": original.id, "hardware": hw.name},
             why="; ".join(i.message for i in issues[:4]), duration_ms=res["duration_ms"])

    # 4. ANALYZE -> REFINE loop ---------------------------------------------------------
    decision: Optional[Decision] = None
    for _ in range(MAX_DECISIONS):
        if not run.time_left() or run.deadline_hit:
            run.deadline_hit = True
            decision = None
            break
        obs = _observation(run, spec, original, len(issues))
        t0 = time.perf_counter()
        decision, who = run.think("analysis",
                                  lambda: run.brain.decide(obs),
                                  lambda: fallback.decide(obs))
        decision, rejected = _guard(decision, obs)
        if rejected:
            # the rules replaced an LLM (or rule) decision: this step was NOT made by the LLM
            if who != "rules":
                run.usage["llm_steps"] -= 1
                run.usage["rule_steps"] += 1
                run.usage["overridden"].append({"step": "analysis", "reason": rejected})
            run.emit("recover", f"Rejected an invalid {PROVIDER_LABEL.get(who, who)} decision: {rejected}. "
                                f"Using the rule-based choice instead.", status="retry")
            who = "rules"
        run.emit("analyze",
                 f"Next: try {decision.strategy}" if decision.action == "try_strategy"
                 else f"Finish with {decision.winner or 'no valid result'}",
                 args={"decided_by": who, **decision.model_dump(exclude_none=True)},
                 why=decision.why, duration_ms=_ms(t0))
        if decision.action == "finish":
            break
        _try_strategy(run, decision.strategy, original)

    if run.deadline_hit or not run.time_left():
        run.deadline_hit = True
        run.emit("analyze", f"Run deadline of {run.deadline_s:.0f}s reached; stopping with the best validated result so far.",
                 status="retry")

    # 5. PICK WINNER -------------------------------------------------------------
    valid = [_row(s) for s in run.strategies if s.validation and s.validation.passed]
    winner_id = decision.winner if decision and decision.action == "finish" else None
    if winner_id is None and valid:
        winner_id = min(valid, key=rank_key(spec.objective))["id"]
    winner = next((s for s in run.strategies if s.id == winner_id), None)
    if winner is None:
        reason = ("The run deadline was reached before any strategy passed validation."
                  if run.deadline_hit else "No routing strategy produced a circuit that passed validation.")
        return _finish(run, "failed", spec, None, reason)

    # 6. IDEAL SIMULATION of the winner (skipped if out of time) ------------------------
    wc = run.circuits[winner.circuit_id]
    sim_ideal = None
    if run.time_left():
        res = run.tool("simulate", "simulate_circuit", {"circuit": wc.id, "shots": run.opts.shots, "noisy": False},
                       circuit=wc, shots=run.opts.shots)
        sim_ideal = res["data"] if res["status"] == "success" else None
        if sim_ideal:
            top = sorted(sim_ideal.counts.items(), key=lambda kv: -kv[1])[:2]
            run.emit("simulate", f"Ideal simulation of {winner.id}: " + ", ".join(f"|{k}> x{v}" for k, v in top),
                     tool="simulate_circuit", args={"circuit": wc.id, "shots": run.opts.shots, "noisy": False},
                     duration_ms=res["duration_ms"])

    # 7. EXPLAIN -------------------------------------------------------------------
    facts = _facts(run, spec, original, winner, len(issues))
    t0 = time.perf_counter()
    if run.time_left():
        text, who = run.think("explanation", lambda: run.brain.explain(facts), lambda: fallback.explain(facts))
    else:
        run.usage["rule_steps"] += 1
        text, who = fallback.explain(facts), "rules"
    run.emit("explain", f"Explanation written by {PROVIDER_LABEL.get(who, 'template')}",
             args={"written_by": who}, duration_ms=_ms(t0))

    status = "success" if sim_ideal is not None and not run.deadline_hit else "partial"
    return _finish(run, status, spec, winner.id, text, sim_ideal=sim_ideal, validation=winner.validation)


# ------------------------------------------------------------------------------------
def _try_strategy(run: _Run, sid: str, original: CircuitData) -> None:
    hw, opts, nz = run.req.hardware, run.opts, run.noise
    res = run.tool("refine", "transpile_for_hardware", {"circuit": original.id, "hardware": hw.name, "strategy": sid},
                   circuit=original, hardware=hw, strategy=sid)
    if res["status"] != "success":
        if res.get("timed_out"):
            return
        run.failed.append({"id": sid, "error": res["error"]})
        run.emit("recover", f"{sid} could not be applied; the agent will choose another strategy.",
                 why=res["error"][:300], status="retry")
        return
    circ: CircuitData = res["data"]
    m = circ.metrics
    run.emit("refine", f"{sid} ({STRATEGY_NAMES[sid]}): {m.cx} CX, {m.swaps} SWAP, CX-eq {m.cx_equivalent}, depth {m.depth}",
             tool="transpile_for_hardware", args={"circuit": original.id, "hardware": hw.name, "strategy": sid},
             why=circ.method or "", duration_ms=res["duration_ms"])

    if run.fault_pending:
        circ = _inject_fault(circ)
        run.fault_pending = False
        run.emit("refine", f"FAULT INJECTED (demo switch): one CX gate removed from the {sid} output.",
                 args={"inject_fault": True}, status="error",
                 why="Simulates a buggy optimizer pass. The agent is not told; validation must catch it.")

    run.circuits[circ.id] = circ

    sim_args = {"circuit": circ.id, "shots": opts.shots, "p_cx": nz.p_cx, "p_1q": nz.p_1q, "p_readout": nz.p_readout}
    res = run.tool("simulate", "simulate_circuit", sim_args, circuit=circ, shots=opts.shots, noise=nz)
    sim = res["data"] if res["status"] == "success" else None
    if sim:
        run.emit("simulate", f"Noisy simulation of {sid}: simulated fidelity {sim.fidelity_to_ideal:.3f} "
                             f"(p_cx={nz.p_cx}, p_1q={nz.p_1q}, p_readout={nz.p_readout})",
                 tool="simulate_circuit", args=sim_args, why=sim.fidelity_source or "", duration_ms=res["duration_ms"])

    res = run.tool("validate", "validate_equivalence", {"original": original.id, "optimized": circ.id},
                   original=original, optimized=circ)
    val = res["data"] if res["status"] == "success" else None
    if val is not None:
        strength = ("unitary-equivalent" if val.unitary_equivalent
                    else "state-equivalent from |0..0> only" if val.passed else "")
        run.emit("validate", f"{sid} {'PASSED' if val.passed else 'FAILED'} validation" + (f" ({strength})" if strength else ""),
                 tool="validate_equivalence", args={"original": original.id, "optimized": circ.id},
                 why=(val.proven or val.not_proven or [""])[0], status="ok" if val.passed else "error",
                 duration_ms=res["duration_ms"])
        if not val.passed:
            run.emit("recover", f"{sid} output is not equivalent to the original circuit; discarded. "
                                f"The agent will not pick it as the winner.", status="retry")

    run.strategies.append(StrategyResult(
        id=sid, name=STRATEGY_NAMES[sid], circuit_id=circ.id,
        metrics=circ.metrics.model_copy(update={"fidelity": sim.fidelity_to_ideal if sim else None}),
        sim_noisy=sim, validation=val,
    ))


def _inject_fault(circ: CircuitData) -> CircuitData:
    qc = data_to_circuit(circ)
    cx_positions = [i for i, inst in enumerate(qc.data) if inst.operation.name == "cx"]
    if cx_positions:
        del qc.data[cx_positions[-1]]
    out = circuit_to_data(qc, circ.id, layout=circ.layout, rewritten=True)
    return out.model_copy(update={"final_layout": circ.final_layout, "method": (circ.method or "") + " + INJECTED FAULT"})


def _row(s: StrategyResult) -> dict:
    m = s.metrics
    return {
        "id": s.id, "cx": m.cx, "swaps": m.swaps, "cx_equivalent": m.cx_equivalent, "depth": m.depth,
        "fidelity": round(m.fidelity, 4) if m.fidelity is not None else None,
        "valid": bool(s.validation and s.validation.passed),
        "unitary_equivalent": s.validation.unitary_equivalent if s.validation else None,
        "validation_note": _validation_note(s),
    }


def _validation_note(s: StrategyResult) -> str:
    """Plain reason for the LLM, so it doesn't confuse 'broken' with 'state-preparation only'."""
    v = s.validation
    if v is None:
        return "not validated"
    if not v.passed:
        return "REJECTED: its output state differs from the original circuit, so the circuit is wrong"
    if v.unitary_equivalent is False:
        return "valid: prepares the same state from |0..0> (not the same unitary on other inputs, which is fine here)"
    if v.unitary_equivalent:
        return "valid: same operation as the original on every input"
    return "valid: same state from |0..0> (full unitary check skipped for size)"


def _observation(run: _Run, spec: CircuitSpec, original: CircuitData, n_issues: int) -> dict:
    hw = run.req.hardware
    tried = [_row(s) for s in run.strategies]
    done = {r["id"] for r in tried} | {f["id"] for f in run.failed}
    remaining = [s for s in STRATEGIES if s not in done]
    if spec.task not in ("ghz", "bell"):
        remaining = [s for s in remaining if s != "S3"]
    return {
        "task": spec.task, "n_qubits": spec.n_qubits, "objective": spec.objective,
        "hardware": {"name": hw.name, "n_qubits": hw.n_qubits, "edges": [list(e) for e in hw.edges]},
        "noise": run.noise.model_dump(), "fidelity_note": "fidelity values are simulated, not hardware",
        "original": {"cx": original.metrics.cx, "depth": original.metrics.depth, "issues": n_issues},
        "tried": tried, "failed": run.failed, "remaining": remaining,
        "seconds_left": round(max(0.0, run.remaining()), 1),
    }


def _guard(decision: Decision, obs: dict) -> tuple[Decision, str]:
    """Reject brain decisions that break the rules; replace them with the rule-based choice."""
    problem = ""
    valid_ids = {r["id"] for r in obs["tried"] if r["valid"]}
    if decision.action == "try_strategy":
        if decision.strategy not in obs["remaining"]:
            problem = f"strategy {decision.strategy!r} is not in remaining {obs['remaining']}"
    else:
        if decision.winner is None and valid_ids:
            problem = "finished without a winner although valid strategies exist"
        elif decision.winner is not None and decision.winner not in valid_ids:
            problem = f"winner {decision.winner!r} has not passed validation"
        elif not obs["tried"] and obs["remaining"]:
            problem = "finished before trying any strategy"
    if problem:
        return fallback.decide(obs), problem
    return decision, ""


def _sanity_check(parsed: ParsedTask, prompt: str) -> ParsedTask:
    """Cross-check the LLM parse: if the prompt states a qubit count the rules can read, it must agree."""
    rules = fallback.parse_prompt(prompt)
    if parsed.needs_clarification and not rules.needs_clarification:
        return rules  # the prompt clearly states task and size; don't block on the LLM
    if parsed.task == "bell" and parsed.n_qubits != 2:
        parsed = parsed.model_copy(update={"n_qubits": 2})
    if not rules.needs_clarification and parsed.needs_clarification is False and rules.n_qubits != parsed.n_qubits:
        parsed = parsed.model_copy(update={"n_qubits": rules.n_qubits})
    if not parsed.needs_clarification and not 2 <= parsed.n_qubits <= 10:
        parsed = parsed.model_copy(update={
            "needs_clarification": True,
            "clarification_question": "How many qubits (2-10) should the circuit have?"})
    if parsed.task == "unsupported" and not parsed.needs_clarification:
        parsed = parsed.model_copy(update={
            "needs_clarification": True,
            "clarification_question": "Q-AGENT currently builds GHZ and Bell states. Which one do you want?"})
    return parsed


def _facts(run, spec, original, winner, n_issues) -> dict:
    rows = {s.id: _row(s) for s in run.strategies}
    v = winner.validation
    return {
        "task": spec.task, "n_qubits": spec.n_qubits, "objective": spec.objective,
        "hardware": run.req.hardware.name, "issues": n_issues,
        "p_cx": run.noise.p_cx, "noise": run.noise.model_dump(), "fidelity_is_simulated": True,
        "original": {"cx": original.metrics.cx, "depth": original.metrics.depth},
        "baseline": rows.get("S0"), "winner": rows[winner.id],
        "all_strategies": list(rows.values()), "failed_strategies": run.failed,
        "fault_injected": run.opts.inject_fault,
        "validation": {"level": v.level, "state_equivalent": v.state_equivalent,
                       "unitary_equivalent": v.unitary_equivalent} if v else None,
    }


def _finish(run, status, spec, winner, explanation, sim_ideal=None, validation=None) -> AgentRun:
    return AgentRun(
        run_id=uuid.uuid4().hex[:12], status=status, mode=run.mode(), spec=spec,
        hardware=run.req.hardware, events=run.events, circuits=run.circuits,
        strategies=run.strategies,
        winner_id=winner,  # strategy id ("S0".."S3"); its circuit is strategies[i].circuit_id
        sim_ideal=sim_ideal, validation=validation, final_explanation=explanation,
        llm_provider=run.provider, llm_usage=run.usage, deadline_s=run.deadline_s,
        elapsed_ms=int((time.monotonic() - run.t0) * 1000),
    )


def _ms(t0: float) -> int:
    return int((time.perf_counter() - t0) * 1000)
