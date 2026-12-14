"""Circuit equivalence validation with EXPLICIT logical->physical layouts.

Two levels, reported separately in ValidationResult.checks:

* exact_statevector (always run): the optimized circuit, started from |0..0>, must produce the
  same state as the original, with logical qubit i read from physical qubit final_layout[i]
  and every unused (ancilla) physical qubit back in |0>. Equal up to global phase.
  This is what a state-preparation circuit (GHZ, Bell) must satisfy, so it decides `passed`.

* exact_unitary (small circuits only): the same comparison for ALL 2^n computational-basis
  inputs, prepared on the initial_layout positions, with one common global phase. This proves
  the two circuits implement the same operation on the logical subspace. S3 (tree
  re-synthesis) is expected to FAIL this level: it prepares the same GHZ state from |0..0>
  but acts differently on other inputs. That is reported, not hidden.

Layouts: CircuitData.layout is the initial logical->physical map and CircuitData.final_layout
the map at the end of the circuit (both filled by routing.py from Qiskit). The transpiler's
final layout is authoritative: at optimization levels 2-3 Qiskit can remove SWAP gates and record
the permutation in the layout instead (ElidePermutations), so following the SWAP gates alone is
NOT enough. SWAP tracking is used only when no final layout was recorded. If the reported layout
fails but the SWAP-tracked one passes, that is reported as a layout bookkeeping error.

The old permutation-search check is kept only as a diagnostic: when the explicit-layout check
fails it tells you whether the circuits would match under some *other* qubit relabeling.
"""

import itertools

import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector

from backend.quantum.convert import QuantumEngineError, data_to_circuit
from backend.schemas.models import CircuitData, ValidationCheck, ValidationResult

UNITARY_MAX_LOGICAL = 6      # 2^6 = 64 basis inputs
UNITARY_MAX_WIDTH = 12       # statevectors of up to 2^12 amplitudes
PERMUTATION_DIAG_MAX = 7     # 7! = 5040 relabelings for the diagnostic
_TOL = 1e-8


# ------------------------------------------------------------------ layouts
def track_final_layout(circuit: CircuitData, initial: dict[int, int]) -> dict[int, int]:
    """Follow the circuit's explicit SWAP gates to find where each logical qubit ends."""
    pos = dict(initial)
    where = {p: l for l, p in pos.items()}
    for gate in circuit.gates:
        if gate.name == "swap":
            a, b = gate.qubits
            la, lb = where.pop(a, None), where.pop(b, None)
            if la is not None:
                pos[la] = b
                where[b] = la
            if lb is not None:
                pos[lb] = a
                where[a] = lb
    return pos


def resolve_layouts(original: CircuitData, optimized: CircuitData) -> tuple[dict, dict, dict, str]:
    """Return (initial, final, tracked, source) logical->physical maps for `optimized`.

    final = transpiler-reported final layout if present, else the SWAP-tracked one.
    """
    n = original.n_qubits
    initial = {int(k): int(v) for k, v in optimized.layout.items()} or {i: i for i in range(n)}
    if sorted(initial) != list(range(n)):
        raise QuantumEngineError(f"initial layout {initial} does not cover logical qubits 0..{n - 1}")
    if len(set(initial.values())) != n or max(initial.values()) >= optimized.n_qubits:
        raise QuantumEngineError(f"initial layout {initial} is not a valid placement on {optimized.n_qubits} qubits")

    tracked = track_final_layout(optimized, initial)
    if optimized.final_layout:
        reported = {int(k): int(v) for k, v in optimized.final_layout.items()}
        if reported == tracked:
            return initial, reported, tracked, "reported by the transpiler (agrees with the SWAP gates)"
        return initial, reported, tracked, ("reported by the transpiler; it differs from following the SWAP gates "
                                            "because the transpiler absorbed a qubit permutation into the layout")
    source = "initial layout from the circuit" if optimized.layout else "identity (no layout recorded)"
    return initial, tracked, tracked, f"{source}; final positions tracked through the SWAP gates"


# ------------------------------------------------------------------ helpers
def _embed(vec: np.ndarray, mapping: dict[int, int], n: int, width: int) -> np.ndarray:
    """Place an n-qubit state on `width` physical qubits (logical i -> mapping[i]), others |0>."""
    out = np.zeros(2 ** width, dtype=complex)
    for k in range(2 ** n):
        if vec[k] == 0:
            continue
        phys = 0
        for i in range(n):
            if (k >> i) & 1:
                phys |= 1 << mapping[i]
        out[phys] = vec[k]
    return out


def _basis_input(bits: int, mapping: dict[int, int], n: int, width: int) -> Statevector:
    data = np.zeros(2 ** width, dtype=complex)
    phys = 0
    for i in range(n):
        if (bits >> i) & 1:
            phys |= 1 << mapping[i]
    data[phys] = 1.0
    return Statevector(data)


def _compact_to_n_qubits(circuit: CircuitData, target_n: int) -> QuantumCircuit | None:
    """Restrict a potentially wider hardware circuit to target_n active qubits (diagnostic only)."""
    if circuit.n_qubits == target_n:
        return data_to_circuit(circuit, n_qubits=target_n)
    if circuit.n_qubits < target_n:
        return None
    used = sorted({q for gate in circuit.gates for q in gate.qubits})
    if len(used) > target_n:
        return None
    padding = [q for q in range(circuit.n_qubits) if q not in used]
    active = used + padding[: target_n - len(used)]
    remap = {phys: idx for idx, phys in enumerate(active)}
    remapped_gates = [gate.model_copy(update={"qubits": [remap[q] for q in gate.qubits]}) for gate in circuit.gates]
    remapped = circuit.model_copy(update={"n_qubits": target_n, "gates": remapped_gates})
    return data_to_circuit(remapped, n_qubits=target_n)


def _matches_under_some_permutation(original: CircuitData, optimized: CircuitData):
    """Previous check, kept as a diagnostic: does ANY relabeling make the |0..0> outputs match?"""
    n = original.n_qubits
    if n > PERMUTATION_DIAG_MAX:
        return None
    qc_opt = _compact_to_n_qubits(optimized, n)
    if qc_opt is None:
        return None
    sv_orig = Statevector.from_instruction(data_to_circuit(original))
    tensor = Statevector.from_instruction(qc_opt).data.reshape([2] * n)
    for perm in itertools.permutations(range(n)):
        axes = [n - 1 - perm[n - 1 - i] for i in range(n)]
        if sv_orig.equiv(Statevector(np.transpose(tensor, axes).reshape(-1))):
            return perm
    return None


# ------------------------------------------------------------------ main entry
def validate_equivalence(original: CircuitData, optimized: CircuitData) -> ValidationResult:
    """Validate `optimized` (hardware circuit) against `original` (logical circuit). See module doc."""
    n, width = original.n_qubits, optimized.n_qubits
    if width < n:
        return ValidationResult(level="exact_statevector", passed=False, proven=[], not_proven=[
            f"Optimized circuit has {width} qubits, fewer than the {n}-qubit original."], state_equivalent=False)

    try:
        initial, final, tracked, layout_source = resolve_layouts(original, optimized)
    except QuantumEngineError as exc:
        return ValidationResult(level="exact_statevector", passed=False, proven=[], not_proven=[str(exc)],
                                state_equivalent=False,
                                checks=[ValidationCheck(level="exact_statevector", ran=True, passed=False, detail=str(exc))])

    qc_orig = data_to_circuit(original)
    qc_opt = data_to_circuit(optimized)
    layout_txt = f"initial layout {initial}, final layout {final}"
    proven: list[str] = []
    not_proven: list[str] = []

    # ---- level 1: state preparation from |0..0> with explicit layout -------------------
    out0 = Statevector.from_instruction(qc_opt).data
    sv_orig0 = Statevector.from_instruction(qc_orig).data

    def _state_matches(mapping):
        return abs(abs(np.vdot(_embed(sv_orig0, mapping, n, width), out0)) - 1.0) < 1e-7

    state_ok = _state_matches(final)
    if not state_ok and tracked != final and _state_matches(tracked):
        detail = (f"Layout bookkeeping error: the output matches when qubits are followed through the SWAP gates "
                  f"({tracked}) but NOT under the recorded final layout {final}.")
        return ValidationResult(level="exact_statevector", passed=False, proven=[], not_proven=[f"[state] {detail}"],
                                state_equivalent=False, initial_layout=initial, final_layout=final,
                                checks=[ValidationCheck(level="exact_statevector", ran=True, passed=False, detail=detail,
                                                        layout_source=layout_source)])
    if state_ok:
        detail = f"From |{'0' * n}>, the optimized circuit prepares the original output state (up to global phase) with {layout_txt}; unused qubits return to |0>."
        proven.append(f"[state] {detail}")
    else:
        perm = _matches_under_some_permutation(original, optimized)
        detail = (f"From |{'0' * n}>, the output does NOT match the original under the explicit {layout_txt}."
                  + (f" It would match under the different relabeling {perm}, so the layout bookkeeping is wrong." if perm
                     else " No qubit relabeling makes it match either: the circuit is wrong."))
        not_proven.append(f"[state] {detail}")
    state_check = ValidationCheck(level="exact_statevector", ran=True, passed=state_ok, detail=detail,
                                  layout_source=layout_source)

    # ---- level 2: full unitary on the logical subspace (small circuits) ------------------
    if n <= UNITARY_MAX_LOGICAL and width <= UNITARY_MAX_WIDTH:
        dim = 2 ** n
        overlaps, outs, exps = [], [], []
        for bits in range(dim):
            out = _basis_input(bits, initial, n, width).evolve(qc_opt).data
            exp = _embed(Statevector.from_int(bits, dim).evolve(qc_orig).data, final, n, width)
            outs.append(out)
            exps.append(exp)
            overlaps.append(np.vdot(exp, out))
        total = sum(overlaps)
        unitary_ok = abs(abs(total) / dim - 1.0) < _TOL
        phase = total / abs(total) if abs(total) > 1e-12 else 1.0
        bad = sum(1 for o, e in zip(outs, exps) if np.linalg.norm(o - phase * e) > 1e-6)
        if unitary_ok:
            udetail = (f"All {dim} computational-basis inputs (placed on the initial layout) give the original's outputs "
                       f"(read on the final layout) with one common global phase: the circuits implement the same "
                       f"{n}-qubit operation.")
            proven.append(f"[unitary] {udetail}")
        else:
            udetail = (f"NOT unitary-equivalent: {bad} of {dim} basis inputs give a different result. "
                       + ("Equivalent only as a state-preparation circuit from |0...0>, which is how Q-AGENT uses it."
                          if state_ok else "The circuit is also wrong from |0...0>."))
            not_proven.append(f"[unitary] {udetail}")
        unitary_check = ValidationCheck(level="exact_unitary", ran=True, passed=unitary_ok, detail=udetail,
                                        layout_source=layout_source)
    else:
        unitary_ok = None
        udetail = (f"Unitary check skipped: limited to <= {UNITARY_MAX_LOGICAL} logical and <= {UNITARY_MAX_WIDTH} "
                   f"physical qubits (got {n} and {width}). Only the |0...0> input was checked.")
        not_proven.append(f"[unitary] {udetail}")
        unitary_check = ValidationCheck(level="exact_unitary", ran=False, passed=None, detail=udetail,
                                        layout_source=layout_source)

    level = "exact_unitary" if unitary_ok else "exact_statevector"
    return ValidationResult(
        level=level, passed=bool(state_ok), proven=proven, not_proven=not_proven,
        unitary_equivalent=unitary_ok, state_equivalent=bool(state_ok),
        initial_layout=initial, final_layout=final, checks=[state_check, unitary_check],
    )
