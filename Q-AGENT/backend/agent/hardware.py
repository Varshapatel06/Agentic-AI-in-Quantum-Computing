"""Named hardware presets -> HardwareConfig.

The frontend sends a name like "linear"; the engine needs edges. M3 can call
hardware_from_name() in its request adapter.
"""

from backend.schemas.models import HardwareConfig

PRESETS = ("linear", "ring", "star", "full")


def hardware_from_name(name: str, n_qubits: int) -> HardwareConfig:
    key = name.strip().lower()
    n = n_qubits
    if n < 2 or n > 10:
        raise ValueError(f"hardware size must be 2..10 qubits, got {n}")
    if key in ("linear", "line"):
        edges = [(i, i + 1) for i in range(n - 1)]
    elif key == "ring":
        edges = [(i, i + 1) for i in range(n - 1)] + ([(n - 1, 0)] if n > 2 else [])
    elif key == "star":
        edges = [(0, i) for i in range(1, n)]
    elif key in ("full", "all-to-all", "all_to_all"):
        edges = [(i, j) for i in range(n) for j in range(i + 1, n)]
    else:
        raise ValueError(f"Unknown hardware preset {name!r}; choose one of {PRESETS}")
    return HardwareConfig(name=f"{key}-{n}", n_qubits=n, edges=edges)
