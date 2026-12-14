"""Q-AGENT FastAPI application (Member 3).

Endpoints (all JSON; every error uses ErrorResponse {error:{code,message,details,retryable}}):

  GET  /api/health                 engine + LLM status (never shows keys)
  POST /api/agent/run              AgentRunRequest -> AgentRun   (full agent loop; used by the React app)
  GET  /api/runs                   recent runs (summaries)
  GET  /api/runs/{run_id}          a stored run, returned as REPLAY (not re-executed)
  GET  /api/traces/demo            pre-recorded demo run, mode=REPLAY (works with no LLM, instantly)
  GET  /api/hardware/presets       linear / ring / star / full / grid HardwareConfigs for n qubits
  POST /api/circuit/generate       CircuitSpec -> CircuitData
  POST /api/circuit/analyze        {circuit, hardware} -> InspectResult (coupling-map issues + metrics)
  POST /api/circuit/optimize       {circuit, hardware, strategies, validate} -> per-strategy results + best
  POST /api/circuit/simulate       {circuit, shots, noise?} -> SimResult (noisy fidelity is SIMULATED)

Settings (environment variables):
  CORS_ORIGINS          comma-separated allowed origins (default "*")
  MAX_CONCURRENT_RUNS   agent runs at once (default 2); extra requests wait up to QUEUE_WAIT_S, then 503 BUSY
  QUEUE_WAIT_S          default 10
  DEFAULT_DEADLINE_S    agent deadline when the request sets none (default 60)
  RUN_GRACE_S           extra seconds the server waits past the agent deadline before 504 (default 15)
  TOOL_TIMEOUT_S        timeout for the /api/circuit/* endpoints (default 45)
  STATIC_DIR            folder with the built React app (index.html) to serve at "/" (default ./static)
  RUNS_DIR              if set, run history is saved there as JSON and survives restarts (default: memory only)
  MAX_STORED_RUNS       runs kept for /api/runs (default 50)
"""

import asyncio
import json
import logging
import os
import time
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from backend.agent.agent import run_agent
from backend.agent.hardware import hardware_from_name
from backend.agent.llm import configured_provider
from backend.quantum import create_circuit, inspect_circuit, simulate_circuit, transpile_for_hardware, validate_equivalence
from backend.schemas.models import AgentRun, AgentRunRequest, CircuitData, ErrorResponse, HardwareConfig, InspectResult, SimResult
from backend.server.errors import ApiError, install_handlers
from backend.server.requests import (
    AnalyzeRequest,
    GenerateRequest,
    OptimizeRequest,
    OptimizeResponse,
    RunSummary,
    SimulateRequest,
    StrategyOutcome,
)
from backend.server.store import RunStore

VERSION = "1.0.0"
MAX_GATES = 2000
DEMO_TRACE = Path(__file__).with_name("demo_trace.json")
log = logging.getLogger("qagent.api")

ERRORS = {r: {"model": ErrorResponse} for r in (400, 404, 422, 500, 503, 504)}


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


def _check_size(*circuits: CircuitData) -> None:
    for c in circuits:
        if len(c.gates) > MAX_GATES:
            raise ApiError(422, "INVALID_REQUEST", f"circuit {c.id!r} has {len(c.gates)} gates; the limit is {MAX_GATES}")


def create_app() -> FastAPI:
    app = FastAPI(title="Q-AGENT API", version=VERSION,
                  description="Agentic quantum-circuit engineering: Qiskit engine (M1) + agent (M2) over HTTP (M3).")
    install_handlers(app)

    origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST", "OPTIONS"],
                       allow_headers=["*"], allow_credentials=False)

    max_runs = max(1, int(_env_float("MAX_CONCURRENT_RUNS", 2)))
    queue_wait = _env_float("QUEUE_WAIT_S", 10)
    default_deadline = _env_float("DEFAULT_DEADLINE_S", 60)
    grace = _env_float("RUN_GRACE_S", 15)
    tool_timeout = _env_float("TOOL_TIMEOUT_S", 45)
    slots = asyncio.Semaphore(max_runs)
    store = RunStore(max_runs=max(1, int(_env_float("MAX_STORED_RUNS", 50))), persist_dir=os.getenv("RUNS_DIR") or None)
    started = time.time()
    app.state.store = store

    async def bounded(fn, *args, timeout: float, what: str):
        try:
            return await asyncio.wait_for(run_in_threadpool(fn, *args), timeout=timeout)
        except asyncio.TimeoutError:
            raise ApiError(504, "TIMEOUT", f"{what} took longer than {timeout:.0f}s", retryable=True) from None

    # ------------------------------------------------------------------ meta
    @app.get("/api/health")
    def health():
        import qiskit
        import qiskit_aer

        provider = configured_provider()
        return {
            "status": "ok", "version": VERSION, "uptime_s": int(time.time() - started),
            "engine": {"qiskit": qiskit.__version__, "qiskit_aer": qiskit_aer.__version__},
            "llm_configured": provider is not None, "llm_provider": provider,
            "runs_stored": len(store), "runs_persistent": store.persistent,
            "limits": {"max_concurrent_runs": max_runs, "default_deadline_s": default_deadline,
                       "max_qubits": 10, "max_shots": 20000},
        }

    @app.get("/api/hardware/presets")
    def presets(n_qubits: int = Query(5, ge=2, le=10)) -> list[HardwareConfig]:
        out = [hardware_from_name(k, n_qubits) for k in ("linear", "ring", "star", "full")]
        cols = int(n_qubits ** 0.5 + 0.999)
        grid = [(i, i + 1) for i in range(n_qubits - 1) if (i + 1) % cols] + \
               [(i, i + cols) for i in range(n_qubits - cols)]
        out.append(HardwareConfig(name=f"grid-{n_qubits}", n_qubits=n_qubits, edges=grid))
        return out

    # ------------------------------------------------------------------ agent
    @app.post("/api/agent/run", response_model=AgentRun, responses=ERRORS)
    async def agent_run(req: AgentRunRequest) -> AgentRun:
        for u, v in req.hardware.edges:
            if not (0 <= u < req.hardware.n_qubits and 0 <= v < req.hardware.n_qubits) or u == v:
                raise ApiError(422, "INVALID_REQUEST", f"hardware edge ({u},{v}) is invalid for {req.hardware.n_qubits} qubits")
        try:
            await asyncio.wait_for(slots.acquire(), timeout=queue_wait)
        except asyncio.TimeoutError:
            raise ApiError(503, "BUSY", f"{max_runs} agent run(s) already in progress; try again shortly",
                           retryable=True) from None
        try:
            deadline = req.options.deadline_s or default_deadline
            if req.options.deadline_s is None:
                req = req.model_copy(update={"options": req.options.model_copy(update={"deadline_s": deadline})})
            run = await bounded(run_agent, req, timeout=deadline + grace, what="Agent run")
        finally:
            slots.release()
        store.save(req, run)
        log.info("run %s status=%s mode=%s winner=%s %sms", run.run_id, run.status, run.mode, run.winner_id, run.elapsed_ms)
        return run

    @app.get("/api/runs", response_model=list[RunSummary])
    def list_runs():
        return store.list()

    @app.get("/api/runs/{run_id}", response_model=AgentRun, responses=ERRORS)
    def get_run(run_id: str):
        run = store.get(run_id)
        if run is None:
            where = f"saved in {store.persist_dir}" if store.persistent else "kept in memory and lost on restart"
            raise ApiError(404, "NOT_FOUND", f"No stored run {run_id!r} (latest {store.max_runs} runs are {where})")
        return run

    @app.get("/api/traces/demo", response_model=AgentRun, responses=ERRORS)
    def demo_trace():
        if not DEMO_TRACE.exists():
            raise ApiError(404, "NOT_FOUND", "demo_trace.json missing; run `python -m backend.server.make_demo_trace`")
        run = AgentRun.model_validate(json.loads(DEMO_TRACE.read_text()))
        return run.model_copy(update={"mode": "replay", "original_mode": run.original_mode or run.mode})

    # ------------------------------------------------------------------ step-by-step circuit tools
    @app.post("/api/circuit/generate", response_model=CircuitData, responses=ERRORS)
    async def generate(req: GenerateRequest):
        return await bounded(create_circuit, req, timeout=tool_timeout, what="generate")

    @app.post("/api/circuit/analyze", response_model=InspectResult, responses=ERRORS)
    async def analyze(req: AnalyzeRequest):
        _check_size(req.circuit)
        return await bounded(inspect_circuit, req.circuit, req.hardware, timeout=tool_timeout, what="analyze")

    @app.post("/api/circuit/optimize", response_model=OptimizeResponse, responses=ERRORS)
    async def optimize(req: OptimizeRequest):
        _check_size(req.circuit)
        if req.circuit.n_qubits > req.hardware.n_qubits:
            raise ApiError(400, "TOOL_FAILED", f"circuit has {req.circuit.n_qubits} qubits; hardware has {req.hardware.n_qubits}")

        def work() -> OptimizeResponse:
            results = []
            for sid in dict.fromkeys(req.strategies):  # unique, order kept
                t0 = time.perf_counter()
                try:
                    c = transpile_for_hardware(req.circuit, req.hardware, sid)
                    val = validate_equivalence(req.circuit, c) if req.validate_results else None
                    results.append(StrategyOutcome(id=sid, ok=val.passed if val else True, circuit=c, metrics=c.metrics,
                                                   validation=val, duration_ms=_ms(t0)))
                except Exception as exc:  # one bad strategy must not sink the others
                    results.append(StrategyOutcome(id=sid, ok=False, error=f"{type(exc).__name__}: {exc}",
                                                   duration_ms=_ms(t0)))
            good = [r for r in results if r.ok and r.metrics]
            best = min(good, key=lambda r: (r.metrics.cx_equivalent, r.metrics.depth)).id if good else None
            return OptimizeResponse(hardware=req.hardware, original_metrics=req.circuit.metrics, results=results, best=best)

        return await bounded(work, timeout=tool_timeout, what="optimize")

    @app.post("/api/circuit/simulate", response_model=SimResult, responses=ERRORS)
    async def simulate(req: SimulateRequest):
        _check_size(req.circuit)
        return await bounded(lambda: simulate_circuit(req.circuit, req.shots, noise=req.noise),
                             timeout=tool_timeout, what="simulate")

    # ------------------------------------------------------------------ built React app (optional)
    static_dir = Path(os.getenv("STATIC_DIR", "static"))
    if (static_dir / "index.html").exists():
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="frontend")
        log.info("serving frontend from %s", static_dir.resolve())

    return app


def _ms(t0: float) -> int:
    return int((time.perf_counter() - t0) * 1000)
