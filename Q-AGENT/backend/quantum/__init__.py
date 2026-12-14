"""Public interface for the Q-AGENT quantum engine."""

from backend.quantum.builders import create_circuit
from backend.quantum.convert import QuantumEngineError
from backend.quantum.inspection import inspect_circuit
from backend.quantum.routing import transpile_for_hardware
from backend.quantum.simulate import simulate_circuit
from backend.quantum.validate import validate_equivalence
from backend.schemas.models import CircuitData, Metrics


def compare_circuits(circuits: list[CircuitData]) -> list[Metrics]:
    """Return the Metrics object for each circuit in order."""
    return [circuit.metrics for circuit in circuits]


__all__ = [
    "QuantumEngineError",
    "compare_circuits",
    "create_circuit",
    "inspect_circuit",
    "simulate_circuit",
    "transpile_for_hardware",
    "validate_equivalence",
]
