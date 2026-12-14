// A word with a plain-English definition that appears on hover or keyboard focus.
import { useId } from "react";

export const GLOSSARY = {
  qubit: "A quantum bit. Measuring it gives 0 or 1, but before that it can be in a superposition of both.",
  cnot: "CNOT (CX): flips the second qubit when the first is 1. It creates entanglement, and on real chips it is one of the noisiest gates.",
  swap: "SWAP: exchanges the states of two neighbouring qubits. Hardware builds it from 3 CNOTs, so every SWAP adds noise.",
  cxeq: "CX-equivalent cost: CNOTs + 3 × SWAPs. It counts all two-qubit work, the main source of errors.",
  ghz: "GHZ state: several qubits entangled so that measuring gives all 0s or all 1s, about half the time each.",
  coupling: "Coupling map: which physical qubits on the chip are wired together. A CNOT can only run between wired neighbours.",
  depth: "Depth: how many time-steps the circuit takes. Gates on different qubits can run at the same time.",
  fidelity: "Fidelity: how close the noisy output is to the ideal one (1.0 = identical). Here it comes from a simulated noise model, not real hardware.",
  validation: "Validation: an exact check that the rewritten circuit still does what the original did.",
  transpile: "Transpiling: rewriting a circuit so a specific chip can run it (placing qubits, adding SWAPs, simplifying).",
};

export default function Term({ k, children }) {
  const id = useId();
  const def = GLOSSARY[k];
  if (!def) return children;
  return (
    <span className="term" tabIndex={0} aria-describedby={id}>
      {children}
      <span role="tooltip" id={id} className="term-tip">{def}</span>
    </span>
  );
}
