
import os

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from .planner import create_execution_plan
from .fallback import build_fallback_response
from ..tools.allowlist import validate_plan
from ..tools.registry import ToolRegistry


# Load environment variables from .env
load_dotenv()


# Structured output expected from Gemini
class CircuitSpec(BaseModel):
    task_type: str = Field(
        description="create, optimize, analyze, or unknown"
    )
    num_qubits: int = Field(ge=1, le=20)
    gates: list[str]
    hardware: str
    optimization_goal: str
    shots: int = Field(ge=1, le=1000000)
    needs_clarification: bool
    clarification_question: str



SYSTEM_PROMPT = """
You are Q-AGENT, an intelligent quantum circuit engineering agent.

Convert the user's request into a structured circuit specification.

Rules:
1. Identify the number of qubits from the user's request.
2. Identify the requested quantum gates.
3. Identify the task type:
   - create: create a new circuit.
   - analyze: inspect or analyze a circuit.
   - optimize: optimize an existing or requested circuit.
4. If the user asks to optimize, task_type MUST be "optimize".
5. Use the supplied hardware topology. Do not ask the user to repeat it.
6. Use the supplied shot count.
7. If no optimization metric is specified, use
   "minimize circuit depth and gate count".
8. Do not request clarification for a missing optimization metric.
9. Only request clarification when essential information is missing.
10. If the number of qubits is missing, set num_qubits=1
    and needs_clarification=true.
11. Never invent quantum execution results.
12. Use an empty clarification_question when no clarification is needed.
"""



# --------------------------------------------------
# GEMINI REQUEST INTERPRETATION
# --------------------------------------------------

def interpret_request(prompt, hardware, shots):

    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL")

    # Use offline fallback if Gemini is not configured
    if not api_key or not model:
        return None

    client = genai.Client(api_key=api_key)

    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_schema=CircuitSpec,
            temperature=0
        )
    )

    if not response.text:
        raise ValueError(
            "Gemini did not return a circuit specification."
        )

    # Validate Gemini's structured JSON output
    spec = CircuitSpec.model_validate_json(response.text)

    # Apply user-selected settings
    if hardware:
        spec.hardware = hardware

    if shots:
        spec.shots = shots

    return spec


# --------------------------------------------------
# ARGUMENT RESOLUTION
# --------------------------------------------------

def resolve_arguments(args, results):

    resolved = {}

    for key, value in args.items():

        if key == "circuit_from":
            source = results[value]
            resolved["circuit"] = source["data"]

        elif key == "original_from":
            source = results[value]
            resolved["original"] = source["data"]

        elif key == "optimized_from":
            source = results[value]
            resolved["optimized"] = source["data"]

        else:
            resolved[key] = value

    return resolved


# --------------------------------------------------
# SAFE TOOL EXECUTION
# --------------------------------------------------

def execute_plan(plan, quantum_tools):

    # Validate the complete plan before execution
    validate_plan(plan)

    registry = ToolRegistry()

    # Register available Quantum Engine tools
    for name, function in quantum_tools.items():
        registry.register(name, function)

    results = {}

    for step in plan:

        step_id = step["id"]
        tool_name = step["tool"]

        # Check dependencies
        dependencies = step.get("depends_on", [])

        for dependency in dependencies:
            if dependency not in results:
                raise RuntimeError(
                    f"Dependency not completed: {dependency}"
                )

        # Retrieve the registered tool
        function = registry.get(tool_name)

        # Resolve references to earlier results
        resolved_args = resolve_arguments(
            step["args"],
            results
        )

        # Execute the tool
        result = function(**resolved_args)

        # Validate tool response
        if not isinstance(result, dict):
            raise ValueError(
                f"{tool_name} returned an invalid response."
            )

        if result.get("status") != "success":
            raise RuntimeError(
                result.get("error") or f"{tool_name} failed."
            )

        # Save successful result
        results[step_id] = result

    return results


# --------------------------------------------------
# MAIN AGENT
# --------------------------------------------------

def run_agent(
    prompt,
    hardware="linear",
    shots=1024,
    quantum_tools=None
):

    if not prompt or not prompt.strip():
        return {
            "status": "error",
            "error": "Please provide a quantum circuit request."
        }

    try:

        # Step 1: Interpret request using Gemini
        spec = interpret_request(
            prompt,
            hardware,
            shots
        )

        # ------------------------------------------
        # OFFLINE FALLBACK MODE
        # ------------------------------------------

        if spec is None:

            fallback_response = build_fallback_response(
                prompt,
                hardware,
                shots
            )

            if fallback_response["status"] != "planned":
                return fallback_response

            # Execute if Quantum Engine tools are available
            if quantum_tools:

                results = execute_plan(
                    fallback_response["execution_plan"],
                    quantum_tools
                )

                fallback_response["status"] = "executed"
                fallback_response["quantum_results"] = results

                fallback_response["explanation"] = (
                    "Offline rule-based interpretation completed "
                    "and the execution plan was successfully executed."
                )

            return fallback_response

        # ------------------------------------------
        # GEMINI AI MODE
        # ------------------------------------------

        if spec.needs_clarification:

            return {
                "status": "needs_clarification",
                "specification": spec.model_dump(),
                "question": spec.clarification_question
            }

        # Generate execution plan
        plan = create_execution_plan(
            spec.model_dump()
        )

        # Validate plan before execution
        validate_plan(plan)

        # Execute when Quantum Engine tools are available
        if quantum_tools:

            results = execute_plan(
                plan,
                quantum_tools
            )

            status = "executed"

        else:

            results = {}
            status = "planned"

        return {
            "status": status,
            "interpreted_task": prompt,
            "specification": spec.model_dump(),
            "execution_plan": plan,
            "quantum_results": results,
            "explanation": (
                "The request was interpreted using Gemini and "
                "a safe execution plan was generated. Actual "
                "execution results are included only when "
                "returned by the Quantum Engine."
            )
        }

    except Exception as error:

        return {
            "status": "error",
            "error": str(error),
            "recovery": (
                "Check the Gemini API configuration, request, "
                "tool registration, and Quantum Engine integration."
            )
        }
