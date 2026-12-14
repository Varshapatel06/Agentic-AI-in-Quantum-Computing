"""Request/response bodies for the step-by-step circuit endpoints (M3).

The agent endpoint uses the shared AgentRunRequest / AgentRun from backend/schemas/models.py.
"""

from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator

from backend.schemas.models import (
    CircuitData,
    CircuitSpec,
    HardwareConfig,
    InspectResult,
    Metrics,
    NoiseConfig,
    SimResult,
    ValidationResult,
)

StrategyId = Literal["S0", "S1", "S2", "S3"]


def _check_edges(hw: HardwareConfig) -> HardwareConfig:
    for u, v in hw.edges:
        if not (0 <= u < hw.n_qubits and 0 <= v < hw.n_qubits) or u == v:
            raise ValueError(f"edge ({u},{v}) is invalid for {hw.n_qubits}-qubit hardware")
    return hw


class GenerateRequest(CircuitSpec):
    """Same fields as CircuitSpec: task, n_qubits, objective."""


class AnalyzeRequest(BaseModel):
    circuit: CircuitData
    hardware: HardwareConfig

    @model_validator(mode="after")
    def _edges(self):
        _check_edges(self.hardware)
        return self


class OptimizeRequest(BaseModel):
    circuit: CircuitData
    hardware: HardwareConfig
    strategies: list[StrategyId] = Field(default_factory=lambda: ["S0", "S1", "S2", "S3"], min_length=1, max_length=4)
    validate_results: bool = Field(True, alias="validate")

    model_config = {"populate_by_name": True}

    @model_validator(mode="after")
    def _edges(self):
        _check_edges(self.hardware)
        return self


class StrategyOutcome(BaseModel):
    id: StrategyId
    ok: bool
    circuit: Optional[CircuitData] = None
    metrics: Optional[Metrics] = None
    validation: Optional[ValidationResult] = None
    error: Optional[str] = None
    duration_ms: int = 0


class OptimizeResponse(BaseModel):
    hardware: HardwareConfig
    original_metrics: Metrics
    results: list[StrategyOutcome]
    best: Optional[StrategyId] = None          # lowest CX-equivalent among valid results (ties: depth)


class SimulateRequest(BaseModel):
    circuit: CircuitData
    shots: int = Field(2048, ge=100, le=20000)
    noise: Optional[NoiseConfig] = None         # omit for an ideal simulation


class SimulateResponse(BaseModel):
    result: SimResult


class AnalyzeResponse(InspectResult):
    pass


class RunSummary(BaseModel):
    run_id: str
    status: str
    mode: str
    prompt: str
    hardware: str
    winner_id: Optional[str] = None
    created_at: float
    elapsed_ms: Optional[int] = None
