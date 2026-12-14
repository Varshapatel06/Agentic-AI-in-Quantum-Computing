
ALLOWED_TOOLS = {
    "create_circuit",
    "inspect_circuit",
    "transpile_for_hardware",
    "simulate_circuit",
    "validate_circuit",
    "compare_circuits"
}


def validate_plan(plan):
    if not isinstance(plan, list):
        raise ValueError("Execution plan must be a list.")

    completed_ids = set()

    for step in plan:

        if not isinstance(step, dict):
            raise ValueError("Invalid execution step.")

        # Check step ID
        step_id = step.get("id")

        if not isinstance(step_id, str) or not step_id.strip():
            raise ValueError("Every step must have a valid ID.")

        if step_id in completed_ids:
            raise ValueError(f"Duplicate step ID: {step_id}")

        # Check permitted tool
        tool_name = step.get("tool")

        if tool_name not in ALLOWED_TOOLS:
            raise ValueError(f"Tool not permitted: {tool_name}")

        # Check arguments
        args = step.get("args")

        if not isinstance(args, dict):
            raise ValueError("Tool arguments must be a dictionary.")

        # Check dependencies
        dependencies = step.get("depends_on", [])

        if not isinstance(dependencies, list):
            raise ValueError("Dependencies must be a list.")

        for dependency in dependencies:
            if dependency not in completed_ids:
                raise ValueError(
                    f"Invalid or unfinished dependency: {dependency}"
                )

        # Check references to previous tool results
        for key, value in args.items():

            if key in {
                "circuit_from",
                "original_from",
                "optimized_from"
            }:
                if value not in completed_ids:
                    raise ValueError(
                        f"Invalid result reference: {value}"
                    )

                if value not in dependencies:
                    raise ValueError(
                        f"Missing dependency for result reference: {value}"
                    )

        completed_ids.add(step_id)

    return True
