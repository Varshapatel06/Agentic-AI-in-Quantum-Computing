// All backend communication. Contract = backend/schemas/models.py (shared by M1/M2/M3):
//   request : POST /api/agent/run  AgentRunRequest
//             { prompt, hardware: { name, n_qubits, edges }, options: { shots, p_cx, inject_fault, use_llm } }
//   response: AgentRun { run_id, status, mode, spec, hardware, events[], circuits{}, strategies[],
//                        winner_id, sim_ideal, validation, final_explanation }
// The browser builds the hardware edges itself (topology.js), so the backend gets exactly what is drawn.
import { couplingMap } from "./topology.js";

const WORDS = { two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10 };

// Qubit count the prompt asks for (used to size the hardware when hwSize is "auto").
export function qubitsInPrompt(prompt) {
  const t = prompt.toLowerCase();
  if (/\bbell\b|\bepr\b/.test(t)) return 2;
  const d = t.match(/(\d+)\s*-?\s*qubits?\b/);
  if (d) return Number(d[1]);
  const w = t.match(new RegExp(`\\b(${Object.keys(WORDS).join("|")})\\s*-?\\s*qubits?\\b`));
  return w ? WORDS[w[1]] : null;
}

export function hardwareSize(form) {
  if (form.hwSize !== "auto") return Number(form.hwSize);
  const n = qubitsInPrompt(form.prompt);
  return Math.min(10, Math.max(2, n || 3));
}

export function buildRequest(form) {
  const n = hardwareSize(form);
  return {
    prompt: form.prompt.trim(),
    hardware: { name: `${form.hardware}-${n}`, n_qubits: n, edges: couplingMap(form.hardware, n) },
    options: {
      shots: form.shots,
      p_cx: form.pcx,
      inject_fault: form.injectFault,
      use_llm: form.useLlm,
    },
  };
}

function errorText(data, status) {
  if (data?.error?.message) return `${data.error.code ?? "ERROR"}: ${data.error.message}`;   // ErrorResponse
  const d = data?.detail;                                                                     // FastAPI validation
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x) => `${(x.loc || []).slice(1).join(".")}: ${x.msg}`).join("; ");
  return `HTTP ${status}`;
}

// Resolves with the AgentRun for success, partial AND failed runs (failed runs still carry a trace).
// Rejects only when there is no AgentRun at all (network down, 4xx/5xx).
export async function runAgent(form, { signal } = {}) {
  let res;
  try {
    res = await fetch("/api/agent/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(buildRequest(form)),
      signal,
    });
  } catch (e) {
    if (e.name === "AbortError") throw new Error("The run took too long and was cancelled.");
    throw new Error("Can't reach the quantum engine. Is the backend running?");
  }

  const text = await res.text();
  let data;
  try {
    data = JSON.parse(text);
  } catch {
    throw new Error(res.status >= 500
      ? "Backend is not running (or crashed). Start the FastAPI server and try again."
      : `Backend returned HTTP ${res.status} with a non-JSON body.`);
  }
  if (!res.ok) throw new Error(errorText(data, res.status));
  if (!data || !Array.isArray(data.events)) throw new Error("Backend answered, but not with an AgentRun.");
  return data;
}

export async function checkHealth() {
  try {
    const res = await fetch("/api/health");
    return res.ok;
  } catch {
    return false;
  }
}
