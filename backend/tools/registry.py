
from .allowlist import ALLOWED_TOOLS


class ToolRegistry:
    def __init__(self):
        self._tools = {}

    def register(self, name, function):
        if name not in ALLOWED_TOOLS:
            raise ValueError(f"Tool not permitted: {name}")

        if not callable(function):
            raise ValueError("Registered tool must be callable.")

        self._tools[name] = function

    def get(self, name):
        if name not in self._tools:
            raise KeyError(f"Tool not registered: {name}")

        return self._tools[name]

    def available_tools(self):
        return list(self._tools.keys())
