"""Conversion helpers between Qiskit QuantumCircuit and Pydantic CircuitData."""

from typing import Optional

from qiskit import QuantumCircuit
import qiskit.qasm2

from backend.schemas.models import CircuitData, Gate, Metrics


class QuantumEngineError(Exception):
    """Raised when a quantum engine operation fails validation or execution."""


_IGNORED_OPS = frozenset({"barrier", "measure"})

_SUPPORTED_GATES = frozenset(
    {
        "id",
        "x",
        "y",
        "z",
        "h",
        "s",
        "sdg",
        "t",
        "tdg",
        "sx",
        "sxdg",
        "rx",
        "ry",
        "rz",
        "p",
        "u",
        "cx",
        "cy",
        "cz",
        "ch",
        "swap",
        "iswap",
        "ecr",
        "rxx",
        "ryy",
        "rzz",
        "crx",
        "cry",
        "crz",
        "cp",
        "ccx",
        "cswap",
    }
)


def compute_metrics(qc: QuantumCircuit) -> Metrics:
    """Compute circuit depth, gate counts, and CX-equivalent cost excluding barriers/measures."""
    depth = qc.depth(filter_function=lambda inst: inst.operation.name not in _IGNORED_OPS)
    cx = 0
    swaps = 0
    total_gates = 0

    for inst in qc.data:
        name = inst.operation.name
        if name in _IGNORED_OPS:
            continue
        total_gates += 1
        if name == "cx":
            cx += 1
        elif name == "swap":
            swaps += 1

    return Metrics(
        depth=depth,
        cx=cx,
        swaps=swaps,
        cx_equivalent=cx + 3 * swaps,
        total_gates=total_gates,
    )


def circuit_to_data(
    qc: QuantumCircuit,
    cid: str,
    layout: Optional[dict[int, int]] = None,
    rewritten: bool = False,
) -> CircuitData:
    """Serialize a Qiskit QuantumCircuit into a CircuitData schema object."""
    gates: list[Gate] = []
    for inst in qc.data:
        name = inst.operation.name
        if name in _IGNORED_OPS:
            continue

        qubits = [qc.find_bit(q).index for q in inst.qubits]
        params = [float(p) for p in inst.operation.params]

        if name == "swap":
            origin = "swap_inserted"
        elif rewritten:
            origin = "rewritten"
        else:
            origin = "original"

        gates.append(Gate(name=name, qubits=qubits, params=params, origin=origin))

    layout_dict = {int(k): int(v) for k, v in layout.items()} if layout is not None else {}

    return CircuitData(
        id=cid,
        n_qubits=qc.num_qubits,
        gates=gates,
        qasm=qiskit.qasm2.dumps(qc),
        layout=layout_dict,
        metrics=compute_metrics(qc),
    )


def data_to_circuit(data: CircuitData, n_qubits: Optional[int] = None) -> QuantumCircuit:
    """Reconstruct a Qiskit QuantumCircuit from CircuitData.gates."""
    num_qubits = n_qubits if n_qubits is not None else data.n_qubits
    if num_qubits < 1:
        raise QuantumEngineError(f"Circuit must have at least 1 qubit, got {num_qubits}")

    qc = QuantumCircuit(num_qubits)
    for gate in data.gates:
        if gate.name not in _SUPPORTED_GATES:
            raise QuantumEngineError(f"Unsupported gate '{gate.name}' in circuit '{data.id}'")
        if any(q < 0 or q >= num_qubits for q in gate.qubits):
            raise QuantumEngineError(
                f"Gate {gate.name}{gate.qubits} references qubit out of range [0, {num_qubits - 1}]"
            )
        try:
            getattr(qc, gate.name)(*gate.params, *gate.qubits)
        except Exception as exc:
            raise QuantumEngineError(
                f"Failed to apply gate {gate.name}{gate.qubits} with params {gate.params}: {exc}"
            ) from exc

    return qc
