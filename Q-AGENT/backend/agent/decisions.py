"""Structured outputs shared by the Gemini brain and the rule-based brain."""

from typing import Literal, Optional

from pydantic import BaseModel, Field


class ParsedTask(BaseModel):
    """What the user asked for, in terms M1's create_circuit understands."""

    task: Literal["ghz", "bell", "unsupported"]
    n_qubits: int = Field(ge=0, le=10, description="0 if the user did not say")
    objective: Literal["min_cnot", "min_depth", "max_fidelity"] = "min_cnot"
    needs_clarification: bool = False
    clarification_question: str = ""


class Decision(BaseModel):
    """One step of the agent loop: run another strategy, or stop and pick a winner."""

    action: Literal["try_strategy", "finish"]
    strategy: Optional[Literal["S0", "S1", "S2", "S3"]] = None
    winner: Optional[Literal["S0", "S1", "S2", "S3"]] = None
    why: str = Field(description="One or two sentences citing the observed numbers")


STRATEGY_INFO = {
    "S0": "baseline: Qiskit level-0 transpile with trivial layout and basic SWAP routing",
    "S1": "Qiskit preset optimization levels 1-3, keep the cheapest",
    "S2": "initial-placement search: exhaustive on hardware <= 6 qubits, heuristic (Sabre seeds + BFS-greedy) above",
    "S3": ("GHZ-family only (any n >= 2, including the Bell pair = 2-qubit GHZ): re-synthesize the state as a "
           "spanning tree of the hardware graph, no SWAPs; state-equivalent from |0..0>, not unitary-equivalent"),
}


def rank_key(objective: str):
    """Sort key for valid strategy results (lower is better)."""

    def key(row: dict):
        fid = row.get("fidelity") or 0.0
        if objective == "min_depth":
            return (row["depth"], row["cx_equivalent"], -fid)
        if objective == "max_fidelity":
            return (-fid, row["cx_equivalent"], row["depth"])
        return (row["cx_equivalent"], row["depth"], -fid)

    return key
