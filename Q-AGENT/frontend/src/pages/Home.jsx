import { useEffect, useState } from "react";
import QuantumOrb from "../fx/QuantumOrb.jsx";
import { Typewriter } from "../fx/Typewriter.jsx";
import { Reveal, CountUp, useInView } from "../fx/Reveal.jsx";
import AgentLoop from "../components/AgentLoop.jsx";
import RoutingPlayer from "../components/RoutingPlayer.jsx";
import ReductionChart from "../components/ReductionChart.jsx";
import Term from "../components/Term.jsx";
import demo from "../demo/demoRun.json";

// A real run recorded from the engine: 5-qubit GHZ on a 5-qubit linear chip.
const S0 = demo.strategies.find((s) => s.id === "S0");
const WIN = demo.strategies.find((s) => s.id === demo.winner_id);
const cost = (m) => m.cx + 3 * m.swaps;

function LoopDemo() {
  const [ref, seen] = useInView(0.3);
  const [shown, setShown] = useState(0);
  const N = demo.events.length;
  useEffect(() => {
    if (!seen) return;
    const t = setTimeout(() => setShown((s) => (s >= N ? 0 : s + 1)), shown >= N ? 3500 : 1300);
    return () => clearTimeout(t);
  }, [seen, shown, N]);
  return (
    <div ref={ref}>
      <AgentLoop events={demo.events} shown={shown} tips title="The agent loop, replaying a real run"
                 note="Scroll here to start the replay." />
    </div>
  );
}

export default function Home({ go }) {
  return (
    <>
      <section className="hero">
        <div className="bg-word" aria-hidden="true">QUANTUM</div>
        <div className="hero-left">
          <Reveal delay={100}><h1 className="title glitch" data-text="Q-AGENT">Q-AGENT</h1></Reveal>
          <Reveal delay={200}>
            <p className="hero-type">
              <Typewriter phrases={[
                "Describe a circuit in plain English.",
                "Watch an AI agent fit it to a real chip.",
                "See every SWAP it adds, and why.",
                "Every number measured, never typed.",
              ]} />
            </p>
          </Reveal>
          <Reveal delay={300}>
            <p className="hero-text">
              Quantum chips can't connect every qubit to every other one. Q-AGENT is an AI agent that turns your
              request into a circuit, tries different ways to fit it onto the chip, measures each one, and keeps the
              cheapest version that still works.
            </p>
          </Reveal>
          <Reveal delay={400}>
            <div className="hero-btns">
              <button className="btn-run" onClick={() => go("lab")}><span>Try the agent</span><i className="shine" /></button>
              <button className="btn-ghost" onClick={() => go("learn")}>Learn the basics</button>
            </div>
          </Reveal>
        </div>
        <Reveal delay={200} from="scale" className="hero-right"><QuantumOrb /></Reveal>
      </section>

      <section className="stats">
        {[
          [S0.metrics.swaps, WIN.metrics.swaps, 0, "SWAP gates needed", "swap"],
          [cost(S0.metrics), cost(WIN.metrics), 0, "two-qubit cost (CNOT-equivalents)", "cxeq"],
          [S0.metrics.fidelity, WIN.metrics.fidelity, 2, "simulated fidelity", "fidelity"],
        ].map(([a, b, d, l, t], i) => (
          <Reveal key={l} delay={i * 120} className="stat">
            <div className="stat-num"><span className="stat-from"><CountUp value={a} decimals={d} /></span> → <CountUp value={b} decimals={d} /></div>
            <div className="stat-lbl"><Term k={t}>{l}</Term></div>
          </Reveal>
        ))}
        <p className="stats-note muted small">
          From a real run: a 5-qubit GHZ state on a 5-qubit chain. Left = plain transpile, right = the agent's choice.
          Noise is simulated (2% per CNOT).
        </p>
      </section>

      <section className="section">
        <Reveal><h2 className="sec-title">How the agent works</h2></Reveal>
        <p className="lead center">
          It doesn't follow a fixed script. After every attempt it reads the measured numbers and decides
          whether another strategy could do better, so it moves around a loop until it's done.
        </p>
        <LoopDemo />
      </section>

      <section className="section">
        <Reveal><h2 className="sec-title">Why chips need SWAP gates</h2></Reveal>
        <p className="lead center">
          A <Term k="ghz">GHZ</Term> circuit wants qubit q0 to do a <Term k="cnot">CNOT</Term> with every other qubit.
          On a chain-shaped chip, q0 only touches its neighbour, so the transpiler inserts <b className="amber">SWAPs</b> to
          move states along the chain. Step through it yourself:
        </p>
        <RoutingPlayer hardware={demo.hardware} title="A plain transpile, gate by gate"
          options={[{ id: "S0", label: "Plain transpile", circuit: demo.circuits[S0.circuit_id], note: "3 SWAPs inserted" },
                    { id: WIN.id, label: "Agent's choice", circuit: demo.circuits[WIN.circuit_id], note: "rebuilt along the chain, no SWAPs" }]} />
        <ReductionChart original={demo.circuits.c_orig} strategies={demo.strategies} winnerId={demo.winner_id}
                        title="Same state, much cheaper circuit" />
      </section>

      <Reveal className="cta glass">
        <h2>Try it with your own request</h2>
        <p className="muted">Pick a chip, add noise, or break a circuit on purpose and watch the agent recover.</p>
        <button className="btn-run" onClick={() => go("lab")}><span>Open the Lab</span><i className="shine" /></button>
      </Reveal>
    </>
  );
}
