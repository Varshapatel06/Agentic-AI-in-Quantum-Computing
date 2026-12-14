"""Ideal and noisy quantum circuit simulation via Qiskit Aer.

All fidelities here are SIMULATED: Hellinger fidelity between the noisy sampled distribution
and the EXACT ideal distribution (from the statevector), under the configured NoiseConfig.
They are not measurements on quantum hardware.

Noise model (NoiseConfig):
  p_cx      2-qubit depolarizing error on every CX; a SWAP gets 1-(1-p_cx)^3 (it is 3 CXs)
  p_1q      1-qubit depolarizing error on every single-qubit gate
  p_readout symmetric bit-flip on every measured qubit
"""

from typing import Optional

from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector, hellinger_fidelity
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, ReadoutError, depolarizing_error

from backend.quantum.convert import QuantumEngineError, data_to_circuit
from backend.schemas.models import CircuitData, NoiseConfig, SimResult

_SIM_SEED = 7
_ONE_QUBIT_GATES = ["id", "x", "y", "z", "h", "s", "sdg", "t", "tdg", "sx", "sxdg", "rx", "ry", "rz", "p", "u"]


def _active_qubits(circuit: CircuitData) -> list[int]:
    used = sorted({q for gate in circuit.gates for q in gate.qubits})
    return used or list(range(circuit.n_qubits))


def _with_active_measurements(circuit: CircuitData) -> QuantumCircuit:
    """Build a QuantumCircuit with measurements only on qubits touched by gates."""
    base = data_to_circuit(circuit)
    used_qubits = _active_qubits(circuit)
    qc = QuantumCircuit(circuit.n_qubits, len(used_qubits))
    qc.compose(base, inplace=True)
    # Map sorted qubits to ascending classical bits so qubit 0 stays rightmost in bitstrings.
    for clbit, qubit in enumerate(used_qubits):
        qc.measure(qubit, clbit)
    return qc


def build_noise_model(noise: NoiseConfig) -> NoiseModel:
    model = NoiseModel()
    if noise.p_cx > 0:
        model.add_all_qubit_quantum_error(depolarizing_error(noise.p_cx, 2), ["cx"])
        p_swap = 1.0 - (1.0 - noise.p_cx) ** 3  # a SWAP is 3 CNOTs
        model.add_all_qubit_quantum_error(depolarizing_error(p_swap, 2), ["swap"])
    if noise.p_1q > 0:
        model.add_all_qubit_quantum_error(depolarizing_error(noise.p_1q, 1), _ONE_QUBIT_GATES)
    if noise.p_readout > 0:
        p = noise.p_readout
        model.add_all_qubit_readout_error(ReadoutError([[1 - p, p], [p, 1 - p]]))
    return model


def exact_ideal_distribution(circuit: CircuitData) -> dict[str, float]:
    """Exact measurement probabilities on the active qubits (same bit order as the counts)."""
    sv = Statevector.from_instruction(data_to_circuit(circuit))
    probs = sv.probabilities_dict(qargs=_active_qubits(circuit))
    return {k: float(v) for k, v in probs.items() if v > 1e-12}


def simulate_circuit(
    circuit: CircuitData,
    shots: int = 2048,
    p_cx: Optional[float] = None,
    noise: Optional[NoiseConfig] = None,
) -> SimResult:
    """Simulate ideally (no p_cx, no noise) or with the given noise.

    `p_cx` alone is kept for backward compatibility and means NoiseConfig(p_cx=p_cx).
    """
    if shots < 1:
        raise QuantumEngineError(f"shots must be >= 1, got {shots}")
    if noise is None and p_cx is not None:
        if not 0.0 <= p_cx <= 1.0:
            raise QuantumEngineError(f"p_cx must be in [0.0, 1.0], got {p_cx}")
        noise = NoiseConfig.model_construct(p_cx=float(p_cx), p_1q=0.0, p_readout=0.0)

    qc = _with_active_measurements(circuit)
    if noise is None:
        counts = AerSimulator(seed_simulator=_SIM_SEED).run(qc, shots=shots).result().get_counts()
        return SimResult(counts=dict(counts), shots=shots, noisy=False, fidelity_to_ideal=None)

    noisy_sim = AerSimulator(noise_model=build_noise_model(noise), seed_simulator=_SIM_SEED)
    noisy_counts = noisy_sim.run(qc, shots=shots).result().get_counts()
    fidelity = float(hellinger_fidelity(dict(noisy_counts), exact_ideal_distribution(circuit)))
    return SimResult(
        counts=dict(noisy_counts), shots=shots, noisy=True, fidelity_to_ideal=fidelity, noise=noise,
        fidelity_source=(
            f"SIMULATED: Hellinger fidelity of {shots} noisy shots vs the exact ideal distribution, "
            f"noise model p_cx={noise.p_cx}, p_1q={noise.p_1q}, p_readout={noise.p_readout} "
            f"(depolarizing + readout). Not measured on quantum hardware."
        ),
    )
