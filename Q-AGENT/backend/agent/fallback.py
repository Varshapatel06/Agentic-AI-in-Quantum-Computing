"""Rule-based brain, used when Gemini is off, unavailable, or gives an invalid answer.

It still makes decisions from the real engine outputs (it reads the metrics of
every strategy it has tried); it just uses fixed rules instead of an LLM.
"""

import re

from backend.agent.decisions import Decision, ParsedTask, rank_key

_NUMBER_WORDS = {
    "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}


def parse_prompt(prompt: str) -> ParsedTask:
    text = prompt.lower()

    if re.search(r"\bghz\b|greenberger", text):
        task = "ghz"
    elif re.search(r"\bbell\b|\bepr\b", text):
        task = "bell"
    else:
        return ParsedTask(
            task="unsupported", n_qubits=0, needs_clarification=True,
            clarification_question="Q-AGENT currently builds GHZ and Bell states. Which one do you want, and on how many qubits?",
        )

    n = 0
    m = re.search(r"(\d+)\s*-?\s*qubits?\b", text)
    if m:
        n = int(m.group(1))
    else:
        m = re.search(r"\b(" + "|".join(_NUMBER_WORDS) + r")\s*-?\s*qubits?\b", text)
        if m:
            n = _NUMBER_WORDS[m.group(1)]
    if task == "bell":
        n = 2  # a Bell pair is always 2 qubits

    if "depth" in text or "shallow" in text:
        objective = "min_depth"
    elif "fidelity" in text or "noise" in text or "accura" in text:
        objective = "max_fidelity"
    else:
        objective = "min_cnot"

    if n == 0:
        return ParsedTask(
            task=task, n_qubits=0, objective=objective, needs_clarification=True,
            clarification_question="How many qubits should the GHZ state have (2-10)?",
        )
    if not 2 <= n <= 10:
        return ParsedTask(
            task=task, n_qubits=0, objective=objective, needs_clarification=True,
            clarification_question=f"{n} qubits is outside the supported range. Pick 2-10 qubits.",
        )
    return ParsedTask(task=task, n_qubits=n, objective=objective)


def decide(obs: dict) -> Decision:
    """Pick the next action from what has been observed so far."""
    tried = {row["id"]: row for row in obs["tried"]}
    valid = [row for row in obs["tried"] if row["valid"]]
    remaining = obs["remaining"]
    ideal_cx = obs["original"]["cx"]

    if not obs["tried"] and "S0" in remaining:
        return Decision(action="try_strategy", strategy="S0",
                        why="Start with the S0 baseline to measure how much routing overhead the hardware adds.")

    best = min(valid, key=rank_key(obs["objective"])) if valid else None

    if best and best["swaps"] == 0 and best["cx_equivalent"] <= ideal_cx:
        return Decision(action="finish", winner=best["id"],
                        why=f"{best['id']} needs 0 SWAPs and {best['cx_equivalent']} CX-equivalents, the same as the "
                            f"logical circuit ({ideal_cx}); no strategy can beat zero routing overhead.")

    if obs["task"] == "ghz" and "S3" in remaining:
        overhead = tried.get("S0", {}).get("swaps", "some")
        return Decision(action="try_strategy", strategy="S3",
                        why=f"The baseline needed {overhead} SWAP(s). A GHZ state can be rebuilt as a tree along the "
                            f"hardware edges, which may remove SWAPs entirely.")
    if "S1" in remaining:
        return Decision(action="try_strategy", strategy="S1",
                        why="Routing overhead remains; try Qiskit's optimizing transpiler (levels 1-3).")
    if "S2" in remaining:
        how = "every initial qubit placement" if obs["hardware"]["n_qubits"] <= 6 else "heuristic initial placements (Sabre + BFS-greedy)"
        return Decision(action="try_strategy", strategy="S2",
                        why=f"Still not optimal; search {how}.")

    if best:
        return Decision(action="finish", winner=best["id"],
                        why=f"All useful strategies tried; {best['id']} is best for {obs['objective']} "
                            f"(CX-eq {best['cx_equivalent']}, depth {best['depth']}).")
    return Decision(action="finish", winner=None, why="No strategy produced a circuit that passed validation.")


def explain(facts: dict) -> str:
    w = facts["winner"]
    base = facts.get("baseline")
    parts = [
        f"Built a {facts['n_qubits']}-qubit {facts['task'].upper()} circuit for {facts['hardware']}.",
        f"The logical circuit had {facts['issues']} two-qubit gate(s) between qubits that are not connected on this hardware.",
    ]
    if base and not base["valid"]:
        parts.append(
            f"The baseline {base['id']} output failed validation (a fault was injected into it), so the agent discarded it. "
            f"The chosen {w['id']} uses {w['swaps']} SWAP(s) ({w['cx_equivalent']} CX-equivalents, depth {w['depth']})."
        )
    elif base and base["id"] != w["id"]:
        parts.append(
            f"The baseline {base['id']} needed {base['swaps']} SWAP(s) ({base['cx_equivalent']} CX-equivalents, depth {base['depth']}); "
            f"the chosen {w['id']} uses {w['swaps']} SWAP(s) ({w['cx_equivalent']} CX-equivalents, depth {w['depth']})."
        )
    else:
        parts.append(f"The chosen {w['id']} uses {w['swaps']} SWAP(s), {w['cx_equivalent']} CX-equivalents, depth {w['depth']}.")
    if w.get("fidelity") is not None:
        nz = facts.get("noise") or {"p_cx": facts.get("p_cx")}
        parts.append(f"Its SIMULATED fidelity to the ideal output is {w['fidelity']:.3f} "
                     f"(noise model p_cx={nz.get('p_cx')}, p_1q={nz.get('p_1q', 0)}, p_readout={nz.get('p_readout', 0)}; not real hardware).")
    v = facts.get("validation") or {}
    if v.get("unitary_equivalent"):
        parts.append("Validation proved it is unitary-equivalent to the logical circuit for all basis inputs.")
    elif v.get("unitary_equivalent") is False:
        parts.append("Validation proved it prepares the same state from |0...0>; it is not unitary-equivalent on other inputs, "
                     "which is fine for a state-preparation circuit.")
    else:
        parts.append("Validation checked the output state from |0...0> only (the circuit was too large for the full unitary check).")
    return " ".join(parts)
