
from backend.agents.planner import create_execution_plan
from backend.agents.agent import execute_plan


# Mock Quantum Engine functions

def create_circuit(specification):
    print("1. Creating circuit")

    return {
        "status": "success",
        "data": "original_circuit",
        "error": None
    }


def inspect_circuit(circuit):
    print("2. Inspecting:", circuit)

    return {
        "status": "success",
        "data": {"qubits": 3, "depth": 3},
        "error": None
    }


def transpile_for_hardware(circuit, hardware):
    print("3. Optimizing:", circuit, "for", hardware)

    return {
        "status": "success",
        "data": "optimized_circuit",
        "error": None
    }


def simulate_circuit(circuit, shots):
    print("4. Simulating:", circuit, "with", shots, "shots")

    return {
        "status": "success",
        "data": {"000": 500, "111": 524},
        "error": None
    }


def validate_circuit(circuit, target):
    print("5. Validating:", circuit, "for", target)

    return {
        "status": "success",
        "data": {"valid": True},
        "error": None
    }


def compare_circuits(original, optimized):
    print("6. Comparing:", original, "and", optimized)

    return {
        "status": "success",
        "data": {"comparison": "completed"},
        "error": None
    }


# Register mock functions

quantum_tools = {
    "create_circuit": create_circuit,
    "inspect_circuit": inspect_circuit,
    "transpile_for_hardware": transpile_for_hardware,
    "simulate_circuit": simulate_circuit,
    "validate_circuit": validate_circuit,
    "compare_circuits": compare_circuits
}


# Generate execution plan

specification = {
    "task_type": "optimize",
    "hardware": "linear",
    "shots": 1024
}

plan = create_execution_plan(specification)


# Execute the plan

results = execute_plan(plan, quantum_tools)


# Display results

print("\nExecution completed successfully!")

for step, result in results.items():
    print(step, ":", result)

print("\nTesting failure handling...")


def failing_transpile(circuit, hardware):
    return {
        "status": "error",
        "data": None,
        "error": "Hardware topology not supported"
    }


failure_tools = quantum_tools.copy()

failure_tools["transpile_for_hardware"] = failing_transpile

try:
    execute_plan(plan, failure_tools)
except RuntimeError as error:
    print("Failure handled correctly:", error)

print("\nTesting missing tool handling...")

try:
    execute_plan(plan, {})
except KeyError as error:
    print("Missing tool handled correctly:", error)


print("\nTesting malformed tool response...")

def malformed_create(specification):
    return "This is not a valid tool response"


malformed_tools = quantum_tools.copy()
malformed_tools["create_circuit"] = malformed_create

try:
    execute_plan(plan, malformed_tools)
except ValueError as error:
    print("Malformed response handled correctly:", error)
