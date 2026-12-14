"""Logical quantum circuit builders."""

from qiskit import QuantumCircuit

from backend.quantum.convert import QuantumEngineError, circuit_to_data
from backend.schemas.models import CircuitData, CircuitSpec


def create_circuit(spec: CircuitSpec) -> CircuitData:
    """Create a logical quantum circuit from a CircuitSpec."""
    n = spec.n_qubits
    if n < 2:
        raise QuantumEngineError(f"Circuit must have at least 2 qubits, got {n}")

    qc = QuantumCircuit(n)
    if spec.task == "ghz":
        # Intentional star pattern from qubit 0; non-adjacent targets expose routing bottlenecks.
        qc.h(0)
        for target in range(1, n):
            qc.cx(0, target)
    elif spec.task == "bell":
        qc.h(0)
        qc.cx(0, 1)
    else:
        raise QuantumEngineError(f"Unsupported circuit task: '{spec.task}'")

    return circuit_to_data(qc, "c_orig")
