"""Tool registry: the only way the agent reaches the quantum engine.

Every call is allowlist-checked, timed, and wrapped into a uniform
{"status", "data" | "error", "duration_ms"} result, so the agent never has to
care whether M1's function returned a Pydantic object or raised.
"""

import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from typing import Any, Callable, Optional

from backend.tools.allowlist import ALLOWED_TOOLS, ToolNotAllowed, validate_call

# Tools run in worker threads so a call can be abandoned when the run's deadline passes.
# Python cannot kill a thread: an abandoned Qiskit call finishes in the background and its
# result is discarded. The agent run itself returns on time.
_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="qagent-tool")


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Callable[..., Any]] = {}

    def register(self, name: str, function: Callable[..., Any]) -> None:
        if name not in ALLOWED_TOOLS:
            raise ToolNotAllowed(f"Tool not permitted: {name!r}")
        if not callable(function):
            raise ValueError("Registered tool must be callable")
        self._tools[name] = function

    def available_tools(self) -> list[str]:
        return sorted(self._tools)

    def call(self, name: str, timeout_s: Optional[float] = None, **args: Any) -> dict[str, Any]:
        """Run one tool. Never raises for tool failures; returns status=error instead.

        timeout_s: give up after this many seconds (result has "timed_out": True).
        """
        start = time.perf_counter()
        try:
            validate_call(name, args)
            if name not in self._tools:
                raise ToolNotAllowed(f"Tool not registered: {name!r}")
            if timeout_s is None:
                data = self._tools[name](**args)
            else:
                if timeout_s <= 0:
                    return {"status": "error", "error": f"TimeoutError: no time left in the run deadline for {name}",
                            "duration_ms": 0, "timed_out": True}
                future = _POOL.submit(self._tools[name], **args)
                try:
                    data = future.result(timeout=timeout_s)
                except FutureTimeout:
                    future.cancel()
                    return {"status": "error", "error": f"TimeoutError: {name} exceeded the remaining {timeout_s:.1f}s of the run deadline",
                            "duration_ms": _ms(start), "timed_out": True}
            return {"status": "success", "data": data, "duration_ms": _ms(start)}
        except Exception as exc:  # the agent decides how to recover
            return {
                "status": "error",
                "error": f"{type(exc).__name__}: {exc}",
                "duration_ms": _ms(start),
            }


def _ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)


def build_default_registry() -> ToolRegistry:
    """Registry wired to Member 1's real Qiskit engine."""
    from backend.quantum import (
        create_circuit,
        inspect_circuit,
        simulate_circuit,
        transpile_for_hardware,
        validate_equivalence,
    )

    registry = ToolRegistry()
    registry.register("create_circuit", create_circuit)
    registry.register("inspect_circuit", inspect_circuit)
    registry.register("transpile_for_hardware", transpile_for_hardware)
    registry.register("simulate_circuit", simulate_circuit)
    registry.register("validate_equivalence", validate_equivalence)
    return registry
