"""LLM brains: parse the prompt, decide each next step, write the explanation.

Providers
* Gemini  (google-genai):  GEMINI_API_KEY + GEMINI_MODEL
* OpenAI  (openai):        OPENAI_API_KEY + OPENAI_MODEL
Choose with LLM_PROVIDER=gemini|openai|auto (default auto: Gemini if configured, else OpenAI).

The LLM only returns structured JSON (validated with Pydantic). It never calls tools itself and
never produces numbers: the agent runs the tools and feeds the LLM the real results.
API keys are never logged: every error message passes through redact().
"""

import json
import os
import re
import time
from typing import Any, Optional, Type, TypeVar

from pydantic import BaseModel, ValidationError

from backend.agent.decisions import STRATEGY_INFO, Decision, ParsedTask

T = TypeVar("T", bound=BaseModel)

PROVIDER_LABEL = {"gemini": "Gemini", "openai": "OpenAI"}


class LLMUnavailable(RuntimeError):
    """The LLM could not give a usable answer (no key, network, quota, timeout, bad JSON)."""


_KEY_PATTERNS = [
    (re.compile(r"AIza[0-9A-Za-z_\-]{20,}"), "[REDACTED]"),                       # Google API keys
    (re.compile(r"sk-[A-Za-z0-9_\-]{16,}"), "[REDACTED]"),                         # OpenAI keys
    (re.compile(r"(?i)((?:key|api_key|apikey|token)=)[^&\s\"']+"), r"\1[REDACTED]"),  # ?key=... in URLs
    (re.compile(r"(?i)(authorization:\s*bearer\s+)\S+"), r"\1[REDACTED]"),
]


def redact(text: str) -> str:
    """Remove anything that looks like an API key, including the configured keys themselves."""
    text = str(text)
    for env in ("GEMINI_API_KEY", "OPENAI_API_KEY"):
        val = os.getenv(env)
        if val and len(val) >= 8:
            text = text.replace(val, "[REDACTED]")
    for pat, repl in _KEY_PATTERNS:
        text = pat.sub(repl, text)
    return text


PARSE_PROMPT = """You are the planning step of Q-AGENT, an agent that engineers quantum circuits.
Turn the user's request into a task spec.
- task: "ghz" for GHZ / Greenberger-Horne-Zeilinger / multi-qubit entangled cat states,
  "bell" for a Bell pair / EPR pair, "unsupported" for anything else.
- n_qubits: the number the user asked for (Bell is always 2). Use 0 if they did not say.
- objective: "min_depth" if they mention depth, "max_fidelity" if they mention fidelity or noise,
  otherwise "min_cnot".
- needs_clarification: true only if task is unsupported or n_qubits is missing or outside 2..10;
  then write one short clarification_question. Otherwise leave it empty.
The hardware is chosen separately in the UI; never ask about hardware or shots."""

DECIDE_PROMPT = """You are the decision step of Q-AGENT. You are given the real measured results of
the routing strategies tried so far on a quantum circuit. Decide the next action.

Strategies:
""" + "\n".join(f"- {k}: {v}" for k, v in STRATEGY_INFO.items()) + """

Rules:
- action "try_strategy": pick exactly one strategy from "remaining". Try one that could plausibly
  beat the best result so far; don't try strategies that cannot help.
- action "finish": pick "winner" from the tried strategies whose "valid" is true, best for the
  objective (min_cnot -> lowest cx_equivalent, min_depth -> lowest depth,
  max_fidelity -> highest fidelity). Finish when further strategies cannot help.
- A strategy with valid=false produced a wrong circuit and must never be the winner; its
  "validation_note" says why. unitary_equivalent=false with valid=true is NOT a problem: the
  task is state preparation, so only the output state from |0..0> must match.
- When you mention a rejected strategy, give the reason from its validation_note.
- Fidelity values are from a simulated noise model, not hardware.
- "why" must cite the actual numbers you were given. Never invent numbers."""

EXPLAIN_PROMPT = """You are Q-AGENT explaining a finished run to a beginner learning quantum computing.
Write 4-6 plain sentences: what circuit was built, why the hardware connectivity forced extra
SWAP gates, which strategy won and by how much, and what the fidelity number means.
Use ONLY the numbers in the facts JSON. Say that fidelity comes from a SIMULATED noise model
(not real hardware). Describe validation exactly as the facts say: "unitary-equivalent" only if
facts.validation.unitary_equivalent is true; otherwise say it was checked as a state-preparation
circuit from |0...0>. No markdown."""


class _BaseBrain:
    name = "llm"

    def __init__(self, attempts: int = 2) -> None:
        self.attempts = attempts
        self.calls = 0

    # -- public API used by the agent ------------------------------------
    def parse(self, prompt: str) -> ParsedTask:
        return self._ask(PARSE_PROMPT, f"User request: {prompt}", ParsedTask)

    def decide(self, obs: dict) -> Decision:
        return self._ask(DECIDE_PROMPT, json.dumps(obs, indent=1), Decision)

    def explain(self, facts: dict) -> str:
        text = self._raw(EXPLAIN_PROMPT, json.dumps(facts, indent=1), schema=None).strip()
        if not text:
            raise LLMUnavailable(f"{self.label} returned an empty explanation")
        return text

    @property
    def label(self) -> str:
        return PROVIDER_LABEL.get(self.name, self.name)

    # -- internals --------------------------------------------------------
    def _ask(self, system: str, contents: str, schema: Type[T]) -> T:
        text = self._raw(system, contents, schema)
        try:
            return schema.model_validate_json(_strip_fences(text))
        except ValidationError as exc:
            raise LLMUnavailable(f"{self.label} returned JSON that does not match {schema.__name__}: {exc}") from exc

    def _raw(self, system: str, contents: str, schema: Optional[type]) -> str:
        last_error: Exception | None = None
        for attempt in range(self.attempts):
            try:
                self.calls += 1
                text = self._call_once(system, contents, schema)
                if not text:
                    raise LLMUnavailable(f"{self.label} returned an empty response")
                return text
            except Exception as exc:  # network, quota, safety block, empty text
                last_error = exc
                if attempt + 1 < self.attempts:
                    time.sleep(0.5 * (attempt + 1))
        raise LLMUnavailable(redact(f"{self.label} call failed after {self.attempts} attempt(s): {last_error}"))

    def _call_once(self, system: str, contents: str, schema: Optional[type]) -> str:
        raise NotImplementedError


def _strip_fences(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    return t


class GeminiBrain(_BaseBrain):
    name = "gemini"

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None, client: Any = None,
                 timeout_s: float = 20.0, attempts: int = 2) -> None:
        super().__init__(attempts)
        self.model = model or os.getenv("GEMINI_MODEL")
        if client is not None:
            self._client, self._types = client, None
            return
        api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not api_key or not self.model:
            raise LLMUnavailable("GEMINI_API_KEY / GEMINI_MODEL not set")
        from google import genai
        from google.genai import types

        self._types = types
        self._client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=int(timeout_s * 1000)))

    def _call_once(self, system, contents, schema):
        if self._types is not None:
            kwargs = dict(system_instruction=system, temperature=0)
            if schema is not None:
                kwargs.update(response_mime_type="application/json", response_schema=schema)
            config = self._types.GenerateContentConfig(**kwargs)
        else:  # injected test client
            config = {"system_instruction": system, "schema": schema}
        response = self._client.models.generate_content(model=self.model, contents=contents, config=config)
        return getattr(response, "text", None)


class OpenAIBrain(_BaseBrain):
    """OpenAI Chat Completions in JSON mode; the JSON Schema is given in the system message and the
    reply is validated with Pydantic (works on models without strict structured-output support)."""

    name = "openai"

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None, client: Any = None,
                 timeout_s: float = 20.0, attempts: int = 2) -> None:
        super().__init__(attempts)
        self.model = model or os.getenv("OPENAI_MODEL")
        if client is not None:
            self._client = client
            return
        api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not api_key or not self.model:
            raise LLMUnavailable("OPENAI_API_KEY / OPENAI_MODEL not set")
        from openai import OpenAI

        self._client = OpenAI(api_key=api_key, timeout=timeout_s, max_retries=0)

    def _call_once(self, system, contents, schema):
        if schema is not None:
            system = (system + "\n\nReply with ONE JSON object (no prose) that validates against this JSON Schema:\n"
                      + json.dumps(schema.model_json_schema()))
        kwargs: dict[str, Any] = dict(model=self.model,
                                      messages=[{"role": "system", "content": system},
                                                {"role": "user", "content": contents}])
        if schema is not None:
            kwargs["response_format"] = {"type": "json_object"}
        response = self._client.chat.completions.create(**kwargs)
        return response.choices[0].message.content


def configured_provider() -> Optional[str]:
    """Which provider get_brain() would use, without creating a client."""
    choice = (os.getenv("LLM_PROVIDER") or "auto").strip().lower()
    has = {
        "gemini": bool(os.getenv("GEMINI_API_KEY") and os.getenv("GEMINI_MODEL")),
        "openai": bool(os.getenv("OPENAI_API_KEY") and os.getenv("OPENAI_MODEL")),
    }
    if choice in has:
        return choice if has[choice] else None
    return "gemini" if has["gemini"] else "openai" if has["openai"] else None


def get_brain(timeout_s: float = 20.0) -> Optional[_BaseBrain]:
    """Configured LLM brain, or None (agent then runs in fallback mode)."""
    provider = configured_provider()
    try:
        if provider == "gemini":
            return GeminiBrain(timeout_s=timeout_s)
        if provider == "openai":
            return OpenAIBrain(timeout_s=timeout_s)
    except (LLMUnavailable, ImportError):
        return None
    return None
