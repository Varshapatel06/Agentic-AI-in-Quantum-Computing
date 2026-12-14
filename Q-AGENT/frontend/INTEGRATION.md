# Frontend ↔ backend integration (M4)

Run:
```
npm install
cp .env.example .env          # BACKEND_URL=http://localhost:8000
npm run dev                   # http://localhost:5173 (backend: uvicorn backend.api:app --port 8000)
```

What changed:
* `api.js` sends the shared **AgentRunRequest** `{prompt, hardware:{name,n_qubits,edges}, options:{shots,p_cx,inject_fault,use_llm}}`.
  Edges come from `topology.js`, so the engine routes on exactly the graph that is drawn.
  Success, partial **and failed** runs are shown (failed runs carry the trace + clarification question).
* `run.js` turns an **AgentRun** into view data (logical circuit, winner, strategies, mode, noise used).
* **Pipeline + Agent trace** are driven by `AgentRun.events`. The 450 ms fake timer is gone. While the request
  runs, the bar only shimmers; when the answer arrives the real events replay step by step
  (Play / Pause / Step / Show all / Replay). Steps with an error show an amber ↻ marker.
* **Strategy comparison** table: S0-S3 with CX, SWAP, CX-eq, depth, fidelity, validation. Untried strategies say
  why; a rejected (fault-injected) circuit is struck through. Click a row to draw that circuit, its hardware
  mapping and its metrics.
* **Mode badge**: LIVE (Gemini), FALLBACK (rules), REPLAY (opened from History, not re-executed).
* **Controls**: noise slider p_cx 0-0.1, inject-fault toggle, Gemini on/off toggle, hardware size (auto from prompt),
  Star topology added. Opt-level / objective / seed were removed because the backend never used them
  (objective now comes from the prompt: "depth", "fidelity").
* Simulation panel: Ideal / Noisy tabs. Validation panel lists what was proven and what was not.

## Review fixes (v2)
* Mode badge names the provider: `LIVE · Gemini` / `LIVE · OpenAI`; FALLBACK says why (no LLM, LLM failed, or N invalid decisions replaced).
* Trace shows who made each step: "parsed / decided / written by: Gemini | OpenAI | rules".
* Status boxes: FAILED (red), PARTIAL (amber, deadline hit), NEEDS INPUT (cyan, clarification question). History uses the same colours.
* Validation panel shows both levels: "Same state from |0…0⟩" and "Same operation on every input (unitary)",
  with the limitation spelled out (S3 = same state only; unitary check only for ≤6 logical qubits; no hardware noise claims).
* Fidelity is labelled "simulated" everywhere; noisy tab shows the full noise config (p_cx, p_1q, readout).
* S2 description mentions the heuristic for chips above 6 qubits; S3 says GHZ/Bell, same state not same unitary.
