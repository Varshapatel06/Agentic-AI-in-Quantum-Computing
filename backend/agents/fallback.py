
import re

from .planner import create_execution_plan


def build_fallback_response(prompt, hardware, shots):
    # Detect the number of qubits
    match = re.search(r"(\d+)[ -]qubit", prompt.lower())

    if not match:
        return {
            "status": "needs_clarification",
            "question": "How many qubits should the circuit contain?",
            "mode": "offline_fallback"
        }

    num_qubits = int(match.group(1))

    if not 1 <= num_qubits <= 20:
        return {
            "status": "error",
            "error": "The supported qubit range is 1 to 20."
        }

    # Identify the requested task
    prompt_lower = prompt.lower()

    if "optim" in prompt_lower:
        task_type = "optimize"
    elif "analy" in prompt_lower or "inspect" in prompt_lower:
        task_type = "analyze"
    else:
        task_type = "create"

    # Detect gates using complete words
    
    # Detect gates while preserving their order
    words = re.findall(r"\b[a-z]+\b", prompt_lower)

    if "ghz" in words:
        gates = ["H", "CX", "CX"]

    elif "bell" in words:
        gates = ["H", "CX"]

    else:
        gates = []

        gate_mapping = {
            "h": "H",
            "x": "X",
            "y": "Y",
            "z": "Z",
            "cx": "CX",
            "cnot": "CX"
        }

        for word in words:
            if word in gate_mapping:
                gate = gate_mapping[word]

                if gate not in gates:
                    gates.append(gate)


    if "ghz" in words:
        gates = ["H", "CX", "CX"]

    elif "bell" in words:
        gates = ["H", "CX"]

    else:
        gates = []

        gate_mapping = {
            "h": "H",
            "x": "X",
            "y": "Y",
            "z": "Z",
            "cx": "CX",
            "cnot": "CX"
        }

        for word in words:
            if word in gate_mapping:
                gates.append(gate_mapping[word])

    # Build structured circuit specification
    spec = {
        "task_type": task_type,
        "num_qubits": num_qubits,
        "gates": gates,
        "hardware": hardware,
        "optimization_goal": "reduce gate overhead",
        "shots": shots,
        "needs_clarification": False,
        "clarification_question": ""
    }

    # Generate execution plan
    plan = create_execution_plan(spec)

    return {
        "status": "planned",
        "mode": "offline_fallback",
        "interpreted_task": prompt,
        "specification": spec,
        "execution_plan": plan,
        "quantum_results": {},
        "explanation": (
            "Offline rule-based interpretation completed. "
            "No quantum circuit was executed."
        )
    }
