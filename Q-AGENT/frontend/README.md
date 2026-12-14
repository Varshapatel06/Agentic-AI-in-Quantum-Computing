# Q-AGENT Frontend (Member 4)

React + Vite. Pages: **Home · Lab · Learn · History**. Shows real backend results only.

## Run
```
npm install
npm run dev
```
Open http://localhost:5173

## Connect to the backend
1. Start Member 3's FastAPI server (default `http://localhost:8000`).
2. That's it. The navbar dot turns green ("Engine online").

Backend on a different address? Copy `.env.example` to `.env`, set `BACKEND_URL=...`, restart `npm run dev`.

The dev server forwards `/api/*` to the backend, so **no CORS setup is needed**.

## API used
- `GET  /api/health` → any 200 response = online
- `POST /api/agent/run` with:
```json
{ "prompt": "...", "hardware": "linear", "shots": 1024,
  "optimization_level": 1, "objective": "minimize_cnot", "seed": 42 }
```
`prompt`, `hardware`, `shots` = agreed contract. The rest are **optional extras** (Pydantic ignores unknown fields by default, so they never break the backend):
| Field | Values | Suggested use in the engine |
|---|---|---|
| `hardware` | `linear`, `ring`, `grid`, `full` | build the coupling map |
| `optimization_level` | 0–3 | `transpile(..., optimization_level=...)` |
| `objective` | `minimize_cnot`, `minimize_depth`, `balanced` | choose/compare transpile results |
| `seed` | integer (omitted if empty) | `seed_transpiler=` and simulator seed |

## Response fields read (contract, guide section 8)
| Field | Where |
|---|---|
| `status` | must be `"success"`, otherwise shown as an error |
| `task.name`, `task.n_qubits`, `task.hardware` | "Understood" bar, hardware graph |
| `circuits.original/optimized.metrics.{total_gates, cnot_count, depth, swap_count}` | metrics panel |
| `circuits.original/optimized.diagram` | circuit panel (text, used if no `gates`) |
| `simulation.counts`, `simulation.shots` | histogram |
| `validation.passed`, `validation.method` | validation ring |
| `explanation` (list of strings) | typed explanation |

### Optional (makes it look much better, ask Member 1/3 to send)
- `circuits.*.gates`: `[{"name": "h", "qubits": [0]}, {"name": "cx", "qubits": [0, 1]}]` → animated SVG circuit
- `task.coupling_map`: `[[0,1],[1,2]]` → hardware graph (otherwise derived from `hardware`)
- `circuits.optimized.swap_pairs`: `[[0,1]]` → highlights SWAP links in amber
- `validation.fidelity`: number → shown under the method

Errors: FastAPI `{"detail": "..."}` or `{"status": "error", "message": "..."}` are shown in the red error box.

Qiskit gate list → `gates` (for Member 1):
```python
gates = [{"name": inst.operation.name,
          "qubits": [qc.find_bit(q).index for q in inst.qubits]}
         for inst in qc.data]
```
