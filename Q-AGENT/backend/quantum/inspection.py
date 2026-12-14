"""Hardware coupling-map inspection for quantum circuits."""

from backend.quantum.convert import QuantumEngineError, compute_metrics, data_to_circuit
from backend.schemas.models import CircuitData, HardwareConfig, InspectResult, Issue


def inspect_circuit(circuit: CircuitData, hardware: HardwareConfig) -> InspectResult:
    """Check whether all 2-qubit gates in circuit lie on hardware.edges."""
    if circuit.n_qubits > hardware.n_qubits:
        raise QuantumEngineError(
            f"Circuit has {circuit.n_qubits} qubits, exceeding hardware '{hardware.name}' "
            f"capacity of {hardware.n_qubits} qubits"
        )

    allowed_edges = {tuple(sorted((u, v))) for u, v in hardware.edges}
    issues: list[Issue] = []

    for i, gate in enumerate(circuit.gates):
        if len(gate.qubits) == 2:
            q0, q1 = gate.qubits
            if tuple(sorted((q0, q1))) not in allowed_edges:
                issues.append(
                    Issue(
                        kind="not_on_coupling_map",
                        message=f"{gate.name.upper()}({q0},{q1}) is not on the coupling map",
                        gate_index=i,
                    )
                )

    metrics = compute_metrics(data_to_circuit(circuit))
    return InspectResult(metrics=metrics, issues=issues)
