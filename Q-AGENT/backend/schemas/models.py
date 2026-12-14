from typing import Literal, Optional, Any
from pydantic import BaseModel, Field

class HardwareConfig(BaseModel):
    name: str                                   # "line-3"
    n_qubits: int = Field(ge=2, le=10)
    edges: list[tuple[int, int]]                # [(0,1),(1,2)]

class NoiseConfig(BaseModel):
    """Simulated noise model. Fidelities computed with it are SIMULATED, never hardware measurements."""
    p_cx: float = Field(0.02, ge=0.0, le=0.3)       # 2-qubit depolarizing prob. per CX (SWAP = 3 CX)
    p_1q: float = Field(0.0, ge=0.0, le=0.1)        # 1-qubit depolarizing prob. per single-qubit gate
    p_readout: float = Field(0.0, ge=0.0, le=0.2)   # symmetric bit-flip prob. per measured qubit

class RunOptions(BaseModel):
    shots: int = Field(2048, ge=100, le=20000)
    p_cx: float = Field(0.02, ge=0.0, le=0.3)   # noise on CX
    p_1q: float = Field(0.0, ge=0.0, le=0.1)    # optional 1-qubit gate noise (see NoiseConfig)
    p_readout: float = Field(0.0, ge=0.0, le=0.2)  # optional readout noise (see NoiseConfig)
    deadline_s: Optional[float] = Field(None, ge=1.0, le=600.0)  # overall run deadline incl. tools
    inject_fault: bool = False                  # self-heal demo
    use_llm: bool = True                        # False = rule-based planner

class AgentRunRequest(BaseModel):
    prompt: str = Field(min_length=3, max_length=500)
    hardware: HardwareConfig
    options: RunOptions = RunOptions()

class CircuitSpec(BaseModel):                   # M2 banata hai, M1 leta hai
    task: Literal["ghz", "bell", "custom"]
    n_qubits: int = Field(ge=2, le=10)
    objective: Literal["min_cnot", "min_depth", "max_fidelity"] = "min_cnot"

class Gate(BaseModel):
    name: str                                   # "h", "cx", "swap"
    qubits: list[int]
    params: list[float] = []
    origin: Literal["original", "swap_inserted", "rewritten"] = "original"

class Metrics(BaseModel):
    depth: int
    cx: int                                     # sirf cx gates
    swaps: int                                  # swap gates (decompose NAHI karna)
    cx_equivalent: int                          # cx + 3*swaps
    total_gates: int
    fidelity: Optional[float] = None            # noisy vs ideal, 0..1

class CircuitData(BaseModel):
    id: str                                     # "c_orig", "c_S0", "c_S3"
    n_qubits: int
    gates: list[Gate]
    qasm: str
    layout: dict[int, int] = {}                 # logical -> physical at circuit START (initial layout)
    final_layout: dict[int, int] = {}           # logical -> physical at circuit END (after routing SWAPs)
    method: Optional[str] = None                # how it was produced, e.g. "S2 heuristic: ..."
    metrics: Metrics

class Issue(BaseModel):
    kind: Literal["not_on_coupling_map", "high_depth", "high_cx"]
    message: str
    gate_index: Optional[int] = None

class InspectResult(BaseModel):
    metrics: Metrics
    issues: list[Issue]

class SimResult(BaseModel):
    counts: dict[str, int]                      # Qiskit bitstrings, q0 = rightmost
    shots: int
    noisy: bool
    fidelity_to_ideal: Optional[float] = None   # SIMULATED (see fidelity_source), not hardware
    noise: Optional[NoiseConfig] = None
    fidelity_source: Optional[str] = None

class ValidationCheck(BaseModel):
    level: Literal["exact_unitary", "exact_statevector"]
    ran: bool                                   # False if skipped (e.g. too many qubits)
    passed: Optional[bool] = None
    detail: str = ""
    layout_source: str = ""                     # where the logical->physical mapping came from

class ValidationResult(BaseModel):
    # level = strongest check that PASSED: exact_unitary (all 2^n inputs) > exact_statevector (|0..0> only)
    level: Literal["exact_unitary", "exact_statevector", "sampled"]
    passed: bool                                # state-preparation equivalence from |0..0> (what Q-AGENT needs)
    proven: list[str]
    not_proven: list[str]
    unitary_equivalent: Optional[bool] = None   # None = not checked
    state_equivalent: Optional[bool] = None
    initial_layout: dict[int, int] = {}
    final_layout: dict[int, int] = {}
    checks: list[ValidationCheck] = []

class StrategyResult(BaseModel):
    id: Literal["S0", "S1", "S2", "S3"]
    name: str
    circuit_id: str
    metrics: Metrics
    sim_noisy: Optional[SimResult] = None
    validation: Optional[ValidationResult] = None

class AgentEvent(BaseModel):
    i: int
    stage: Literal["plan", "generate", "inspect", "simulate", "analyze",
                   "refine", "validate", "explain", "recover"]
    tool: Optional[str] = None
    args: dict[str, Any] = {}
    summary: str
    why: str = ""
    status: Literal["ok", "error", "retry"] = "ok"
    duration_ms: int = 0

class AgentRun(BaseModel):                      # /api/agent/run ka response
    run_id: str
    status: Literal["success", "partial", "failed"]
    mode: Literal["live", "fallback", "replay"] = "live"
    spec: Optional[CircuitSpec] = None
    hardware: HardwareConfig
    events: list[AgentEvent]
    circuits: dict[str, CircuitData]
    strategies: list[StrategyResult]
    winner_id: Optional[str] = None
    sim_ideal: Optional[SimResult] = None
    validation: Optional[ValidationResult] = None
    final_explanation: str = ""
    llm_provider: Optional[str] = None          # "gemini" | "openai" | None (no LLM configured/used)
    llm_usage: dict[str, Any] = {}              # {"llm_steps", "rule_steps", "overridden": [...], "failures": [...]}
    deadline_s: Optional[float] = None
    elapsed_ms: Optional[int] = None
    original_mode: Optional[str] = None        # set when mode="replay": the mode of the run being replayed

class ErrorBody(BaseModel):
    code: str                                   # "INVALID_REQUEST", "TOOL_FAILED", "LLM_UNAVAILABLE", "TIMEOUT"
    message: str
    details: Optional[dict[str, Any]] = None
    retryable: bool = False

class ErrorResponse(BaseModel):
    error: ErrorBody