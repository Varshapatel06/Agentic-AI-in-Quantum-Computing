"""Record the demo trace served by GET /api/traces/demo (REPLAY mode).

    python -m backend.server.make_demo_trace            # rule-based brain (no key needed)
    python -m backend.server.make_demo_trace --llm      # use the configured LLM (records a LIVE run)

The file holds a REAL run of the engine; the API marks it mode="replay" when serving it,
with original_mode = the mode it was recorded in.
"""
import argparse
from pathlib import Path

from dotenv import load_dotenv

from backend.agent.agent import run_agent
from backend.agent.hardware import hardware_from_name
from backend.schemas.models import AgentRunRequest, RunOptions

OUT = Path(__file__).with_name("demo_trace.json")

if __name__ == "__main__":
    load_dotenv()
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", action="store_true")
    a = ap.parse_args()
    run = run_agent(AgentRunRequest(
        prompt="Create a 5-qubit GHZ state with the lowest possible depth",
        hardware=hardware_from_name("linear", 5),
        options=RunOptions(inject_fault=True, use_llm=a.llm, deadline_s=120),
    ))
    OUT.write_text(run.model_dump_json(indent=1))
    print(f"wrote {OUT} status={run.status} mode={run.mode} winner={run.winner_id} events={len(run.events)}")
