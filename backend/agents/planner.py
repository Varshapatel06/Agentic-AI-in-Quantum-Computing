
def create_execution_plan(spec):
    task_type = spec["task_type"]

    if task_type == "create":
        return [
            {
                "id": "create",
                "tool": "create_circuit",
                "args": {
                    "specification": spec
                }
            }
        ]

    if task_type == "analyze":
        return [
            {
                "id": "create",
                "tool": "create_circuit",
                "args": {
                    "specification": spec
                }
            },
            {
                "id": "inspect",
                "tool": "inspect_circuit",
                "depends_on": ["create"],
                "args": {
                    "circuit_from": "create"
                }
            }
        ]

    if task_type == "optimize":
        return [
            {
                "id": "create",
                "tool": "create_circuit",
                "args": {
                    "specification": spec
                }
            },
            {
                "id": "inspect",
                "tool": "inspect_circuit",
                "depends_on": ["create"],
                "args": {
                    "circuit_from": "create"
                }
            },
            {
                "id": "optimize",
                "tool": "transpile_for_hardware",
                "depends_on": ["create"],
                "args": {
                    "circuit_from": "create",
                    "hardware": spec["hardware"]
                }
            },
            {
                "id": "simulate",
                "tool": "simulate_circuit",
                "depends_on": ["optimize"],
                "args": {
                    "circuit_from": "optimize",
                    "shots": spec["shots"]
                }
            },
            {
                "id": "validate",
                "tool": "validate_circuit",
                "depends_on": ["optimize"],
                "args": {
                    "circuit_from": "optimize",
                    "target": spec["hardware"]
                }
            },
            {
                "id": "compare",
                "tool": "compare_circuits",
                "depends_on": ["create", "optimize"],
                "args": {
                    "original_from": "create",
                    "optimized_from": "optimize"
                }
            }
        ]

    raise ValueError(
        f"Unsupported task type: {task_type}"
    )
