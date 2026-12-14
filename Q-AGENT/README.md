---
title: Q-AGENT
emoji: ⚛️
colorFrom: indigo
colorTo: purple
sdk: docker
app_port: 7860
---

# Q-AGENT: an AI agent that fits quantum circuits to real chips

Describe a circuit in plain English. The agent (Gemini, or a rule-based planner) builds it with Qiskit,
tries routing strategies for the chosen chip wiring, simulates and validates each one, and keeps the
cheapest circuit that still works, explaining every decision.

* Run locally: see README_M3.md (backend) and frontend/INTEGRATION.md (frontend)
* Engine + agent: README_M2.md, CHANGES_V2.md
* Tests: `pytest -q`; live LLM: `python check_llm.py`
