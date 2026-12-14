"""Hardware routing and synthesis strategies (S0-S3).

S0  baseline: level-0 transpile, trivial layout, basic SWAP routing.
S1  Qiskit preset optimization levels 1-3, cheapest kept.
S2  initial-placement search:
      hardware <= 6 qubits -> EXHAUSTIVE: every placement of the logical qubits is routed;
      hardware  > 6 qubits -> HEURISTIC: SabreLayout with several seeds + BFS-greedy placements
                              (most-connected logical qubit on each possible hub), cheapest kept.
                              Not guaranteed optimal; CircuitData.method says which mode ran.
S3  GHZ-family tree synthesis. Works for any "star" GHZ circuit H(c); CX(c, t1..tk) on n >= 2
    qubits, which INCLUDES the Bell pair (= 2-qubit GHZ: H(0); CX(0,1)). It re-synthesizes the
    STATE as a spanning tree of the hardware graph, so the result is state-equivalent from |0..0>
    but not unitary-equivalent (validate.py reports both). Any other circuit is rejected.

Every result records CircuitData.layout (initial logical->physical) and final_layout (after SWAPs).
"""

from collections import deque
import itertools
import math

from qiskit import QuantumCircuit, transpile
from qiskit.transpiler import CouplingMap

from backend.quantum.convert import (
    QuantumEngineError,
    circuit_to_data,
    compute_metrics,
    data_to_circuit,
)
from backend.schemas.models import CircuitData, HardwareConfig

# Include "swap" so Qiskit preserves SWAP gates instead of decomposing them into 3 CNOTs.
_BASIS_GATES = [
    "id",
    "h",
    "x",
    "y",
    "z",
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
    "cz",
    "swap",
]
_SEED = 7


def _build_coupling_map(hardware: HardwareConfig) -> CouplingMap:
    """Create a bidirectional CouplingMap covering all qubits in hardware."""
    directed_edges: list[tuple[int, int]] = []
    for u, v in hardware.edges:
        directed_edges.append((u, v))
        directed_edges.append((v, u))

    cm = CouplingMap(directed_edges)
    for q in range(hardware.n_qubits):
        if q not in cm.physical_qubits:
            cm.add_physical_qubit(q)
    return cm


def _extract_layout(tqc: QuantumCircuit) -> dict[int, int]:
    """Extract logical -> physical qubit mapping from a transpiled Qiskit circuit."""
    if tqc.layout is None:
        return {i: i for i in range(tqc.num_qubits)}
    indices = tqc.layout.initial_index_layout(filter_ancillas=True)
    return {logical: int(physical) for logical, physical in enumerate(indices)}


def _extract_final_layout(tqc: QuantumCircuit) -> dict[int, int]:
    """Logical -> physical position at the END of the transpiled circuit (after routing SWAPs)."""
    if tqc.layout is None:
        return {i: i for i in range(tqc.num_qubits)}
    indices = tqc.layout.final_index_layout(filter_ancillas=True)
    return {logical: int(physical) for logical, physical in enumerate(indices)}


def _to_data(tqc: QuantumCircuit, cid: str, method: str) -> CircuitData:
    data = circuit_to_data(tqc, cid, layout=_extract_layout(tqc), rewritten=False)
    return data.model_copy(update={"final_layout": _extract_final_layout(tqc), "method": method})


S2_EXHAUSTIVE_MAX_QUBITS = 6
S2_SABRE_SEEDS = 8


def _bfs_order(adj: dict[int, list[int]], root: int) -> list[int]:
    seen, order, queue = {root}, [], deque([root])
    while queue:
        node = queue.popleft()
        order.append(node)
        for nb in adj[node]:
            if nb not in seen:
                seen.add(nb)
                queue.append(nb)
    return order


def _greedy_placements(qc: QuantumCircuit, hardware: HardwareConfig) -> list[list[int]]:
    """One placement per hardware root: logical qubits by interaction degree -> BFS order from root."""
    degree = [0] * qc.num_qubits
    for inst in qc.data:
        if len(inst.qubits) == 2:
            for q in inst.qubits:
                degree[qc.find_bit(q).index] += 1
    logical_order = sorted(range(qc.num_qubits), key=lambda q: (-degree[q], q))
    adj: dict[int, list[int]] = {q: [] for q in range(hardware.n_qubits)}
    for u, v in hardware.edges:
        adj[u].append(v)
        adj[v].append(u)
    for nbrs in adj.values():
        nbrs.sort(key=lambda x: (-len(adj[x]), x))
    placements = []
    for root in range(hardware.n_qubits):
        order = _bfs_order(adj, root)
        if len(order) < qc.num_qubits:
            continue  # root's connected component too small
        placement = [0] * qc.num_qubits
        for logical, physical in zip(logical_order, order):
            placement[logical] = physical
        placements.append(placement)
    return placements


def _cost_key(qc: QuantumCircuit) -> tuple[int, int]:
    """Tie-breaking optimization cost: minimize (cx_equivalent, depth)."""
    metrics = compute_metrics(qc)
    return (metrics.cx_equivalent, metrics.depth)


def _synthesize_ghz_tree(circuit: CircuitData, hardware: HardwareConfig) -> CircuitData:
    """Synthesize a hardware-native GHZ spanning tree minimizing tree depth (eccentricity).

    Accepts GHZ circuits of any size >= 2, including the Bell pair (2-qubit GHZ).
    """
    if len(circuit.gates) < 2 or circuit.gates[0].name != "h":
        raise QuantumEngineError("S3 requires a GHZ-style circuit whose first gate is H")

    ctrl = circuit.gates[0].qubits[0]
    targets: list[int] = []
    for gate in circuit.gates[1:]:
        if gate.name != "cx" or gate.qubits[0] != ctrl:
            raise QuantumEngineError(
                "S3 requires a GHZ-style circuit with all CX gates sharing the H qubit as control"
            )
        targets.append(gate.qubits[1])

    logical_order = [ctrl] + targets
    if len(set(logical_order)) != len(logical_order) or len(logical_order) != circuit.n_qubits:
        raise QuantumEngineError("S3 requires a star GHZ circuit spanning all circuit qubits")

    adj: dict[int, list[int]] = {q: [] for q in range(hardware.n_qubits)}
    for u, v in hardware.edges:
        if v not in adj[u]:
            adj[u].append(v)
        if u not in adj[v]:
            adj[v].append(u)
    for neighbors in adj.values():
        neighbors.sort()

    n = circuit.n_qubits
    best_depth: int | None = None
    best_order: list[tuple[int, int | None, int]] | None = None

    for root in range(hardware.n_qubits):
        visited = {root}
        queue: deque[tuple[int, int | None, int]] = deque([(root, None, 0)])
        order: list[tuple[int, int | None, int]] = []

        while queue and len(order) < n:
            node, parent, depth = queue.popleft()
            order.append((node, parent, depth))
            for nb in adj[node]:
                if nb not in visited:
                    visited.add(nb)
                    queue.append((nb, node, depth + 1))

        if len(order) < n:
            continue

        eccentricity = max(depth for _, _, depth in order)
        if best_depth is None or eccentricity < best_depth:
            best_depth = eccentricity
            best_order = order

    if best_order is None:
        raise QuantumEngineError(
            f"Hardware '{hardware.name}' has no connected component of size {n}"
        )

    qc = QuantumCircuit(hardware.n_qubits)
    root_qubit = best_order[0][0]
    qc.h(root_qubit)
    for child, parent, _ in best_order[1:]:
        qc.cx(parent, child)

    physical_order = [node for node, _, _ in best_order]
    layout = {logical: phys for logical, phys in zip(logical_order, physical_order)}
    kind = "Bell pair (2-qubit GHZ)" if n == 2 else f"{n}-qubit GHZ"
    data = circuit_to_data(qc, "c_S3", layout=layout, rewritten=True)
    return data.model_copy(update={
        "final_layout": dict(layout),  # tree synthesis inserts no SWAPs
        "method": f"S3 tree synthesis of a {kind} rooted at physical qubit {root_qubit} (tree depth {best_depth})",
    })


def transpile_for_hardware(
    circuit: CircuitData, hardware: HardwareConfig, strategy: str
) -> CircuitData:
    """Route/synthesize circuit onto hardware using strategy S0, S1, S2, or S3."""
    if circuit.n_qubits > hardware.n_qubits:
        raise QuantumEngineError(
            f"Circuit has {circuit.n_qubits} qubits, exceeding hardware '{hardware.name}' "
            f"capacity of {hardware.n_qubits} qubits"
        )

    if strategy == "S3":
        return _synthesize_ghz_tree(circuit, hardware)

    qc = data_to_circuit(circuit)
    cm = _build_coupling_map(hardware)

    if strategy == "S0":
        tqc = transpile(
            qc,
            coupling_map=cm,
            basis_gates=_BASIS_GATES,
            optimization_level=0,
            routing_method="basic",
            initial_layout=list(range(qc.num_qubits)),
            seed_transpiler=_SEED,
        )
        return _to_data(tqc, "c_S0", "S0 level-0 transpile, trivial layout, basic routing")

    if strategy == "S1":
        candidates = [
            transpile(
                qc,
                coupling_map=cm,
                basis_gates=_BASIS_GATES,
                optimization_level=level,
                seed_transpiler=_SEED,
            )
            for level in (1, 2, 3)
        ]
        levels = (1, 2, 3)
        idx = min(range(3), key=lambda i: _cost_key(candidates[i]))
        return _to_data(candidates[idx], "c_S1", f"S1 Qiskit optimization level {levels[idx]} (cheapest of levels 1-3)")

    if strategy == "S2":
        if hardware.n_qubits > S2_EXHAUSTIVE_MAX_QUBITS:
            return _s2_heuristic(qc, cm, hardware)
        candidates = [
            transpile(
                qc,
                coupling_map=cm,
                basis_gates=_BASIS_GATES,
                optimization_level=0,
                initial_layout=list(perm),
                seed_transpiler=_SEED,
            )
            for perm in itertools.permutations(range(hardware.n_qubits), qc.num_qubits)
        ]
        best = min(candidates, key=_cost_key)
        return _to_data(best, "c_S2", f"S2 exhaustive placement search ({len(candidates)} placements routed)")

    raise QuantumEngineError(f"Unknown transpilation strategy: '{strategy}'")


def _s2_heuristic(qc: QuantumCircuit, cm: CouplingMap, hardware: HardwareConfig) -> CircuitData:
    """Scalable S2 for hardware > 6 qubits: Sabre seeds + BFS-greedy placements, cheapest kept."""
    candidates: list[tuple[QuantumCircuit, str]] = []
    for seed in range(S2_SABRE_SEEDS):
        tqc = transpile(qc, coupling_map=cm, basis_gates=_BASIS_GATES, optimization_level=1,
                        layout_method="sabre", routing_method="sabre", seed_transpiler=seed)
        candidates.append((tqc, f"sabre seed {seed}"))
    for placement in _greedy_placements(qc, hardware):
        tqc = transpile(qc, coupling_map=cm, basis_gates=_BASIS_GATES, optimization_level=1,
                        initial_layout=placement, routing_method="sabre", seed_transpiler=_SEED)
        candidates.append((tqc, f"BFS-greedy placement {placement}"))
    best, how = min(candidates, key=lambda c: _cost_key(c[0]))
    exhaustive = math.perm(hardware.n_qubits, qc.num_qubits)
    return _to_data(best, "c_S2",
                    f"S2 heuristic placement ({len(candidates)} candidates vs {exhaustive} for exhaustive search; "
                    f"best: {how}). Not guaranteed optimal.")
