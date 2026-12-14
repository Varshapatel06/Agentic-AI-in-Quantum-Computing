"""Strict allowlist for the tools the agent may call.

The LLM never names Python functions directly: it can only pick an *action*
(e.g. try strategy S3). The agent turns that into one of the calls below, and
every call is checked here before it runs. Unknown tools, unknown argument
names and out-of-range values are rejected.
"""

from typing import Any

STRATEGIES = ("S0", "S1", "S2", "S3")

# tool name -> (required args, optional args)
TOOL_ARGS: dict[str, tuple[set[str], set[str]]] = {
    "create_circuit": ({"spec"}, set()),
    "inspect_circuit": ({"circuit", "hardware"}, set()),
    "transpile_for_hardware": ({"circuit", "hardware", "strategy"}, set()),
    "simulate_circuit": ({"circuit"}, {"shots", "p_cx", "noise"}),
    "validate_equivalence": ({"original", "optimized"}, set()),
}

ALLOWED_TOOLS = frozenset(TOOL_ARGS)


class ToolNotAllowed(ValueError):
    """Raised when a tool call fails the allowlist check."""


def validate_call(tool: str, args: dict[str, Any]) -> None:
    """Raise ToolNotAllowed unless this exact call is permitted."""
    if tool not in TOOL_ARGS:
        raise ToolNotAllowed(f"Tool not permitted: {tool!r}")
    if not isinstance(args, dict):
        raise ToolNotAllowed("Tool arguments must be a dictionary")

    required, optional = TOOL_ARGS[tool]
    missing = required - args.keys()
    if missing:
        raise ToolNotAllowed(f"{tool}: missing argument(s) {sorted(missing)}")
    unknown = args.keys() - required - optional
    if unknown:
        raise ToolNotAllowed(f"{tool}: unknown argument(s) {sorted(unknown)}")

    if tool == "transpile_for_hardware" and args["strategy"] not in STRATEGIES:
        raise ToolNotAllowed(f"Unknown strategy {args['strategy']!r}; allowed: {STRATEGIES}")
    if tool == "simulate_circuit":
        shots = args.get("shots", 2048)
        if not isinstance(shots, int) or not 100 <= shots <= 20000:
            raise ToolNotAllowed(f"shots must be an int in 100..20000, got {shots!r}")
        p_cx = args.get("p_cx")
        if p_cx is not None and not 0.0 <= float(p_cx) <= 0.3:
            raise ToolNotAllowed(f"p_cx must be in 0..0.3, got {p_cx!r}")
