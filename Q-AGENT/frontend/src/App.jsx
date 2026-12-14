// App shell: animated background, navbar, hash router (#/home, #/lab, #/learn, #/history).
import { useEffect, useState } from "react";
import { checkHealth } from "./api.js";
import { loadHistory, saveHistory } from "./history.js";
import Particles from "./fx/Particles.jsx";
import CursorGlow from "./fx/CursorGlow.jsx";
import Home from "./pages/Home.jsx";
import Lab from "./pages/Lab.jsx";
import Learn from "./pages/Learn.jsx";
import History from "./pages/History.jsx";

const PAGES = [["home", "Home"], ["lab", "Lab"], ["learn", "Learn"], ["history", "History"]];
const current = () => {
  const p = window.location.hash.replace("#/", "");
  return PAGES.some(([id]) => id === p) ? p : "home";
};

export default function App() {
  const [page, setPage] = useState(current());
  const [history, setHistoryState] = useState(loadHistory());
  const [openRun, setOpenRun] = useState(null);
  const [online, setOnline] = useState(null);

  useEffect(() => {
    const onHash = () => { setPage(current()); window.scrollTo({ top: 0 }); };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  // backend status dot: check now and every 10 s
  useEffect(() => {
    const ping = () => checkHealth().then(setOnline);
    ping();
    const t = setInterval(ping, 10000);
    return () => clearInterval(t);
  }, []);

  const setHistory = (h) => { setHistoryState(h); saveHistory(h); };
  const go = (id) => { window.location.hash = `#/${id}`; };

  return (
    <>
      <div className="bg-gradient" aria-hidden="true" />
      <Particles />
      <CursorGlow />

      <nav className="nav">
        <a className="brand" href="#/home">
          <span className="brand-dot" />Q-AGENT
        </a>
        <div className="links">
          {PAGES.map(([id, label]) => (
            <a key={id} href={`#/${id}`} className={page === id ? "active" : ""}>{label}</a>
          ))}
        </div>
        <span className={`status ${online ? "on" : online === false ? "off" : ""}`} title="Backend status">
          <i />{online ? "Engine online" : online === false ? "Engine offline" : "Checking…"}
        </span>
      </nav>

      <main key={page} className="app page-enter">
        {page === "home" && <Home go={go} />}
        {page === "lab" && <Lab online={online} addRun={(r) => setHistory([r, ...history])} openRun={openRun} clearOpenRun={() => setOpenRun(null)} />}
        {page === "learn" && <Learn go={go} />}
        {page === "history" && <History history={history} clear={() => setHistory([])} open={(h) => { setOpenRun(h); go("lab"); }} />}
      </main>

      <footer className="foot">Q-AGENT · an AI agent that fits quantum circuits to real chips · built with Qiskit and Gemini</footer>
    </>
  );
}
