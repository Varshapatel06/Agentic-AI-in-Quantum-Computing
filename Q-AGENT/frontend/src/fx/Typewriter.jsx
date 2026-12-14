import { useEffect, useState } from "react";

// Types each phrase, pauses, deletes it, moves to the next. Loops forever.
export function Typewriter({ phrases, speed = 55, pause = 1600, className = "" }) {
  const [i, setI] = useState(0);
  const [n, setN] = useState(0);
  const [del, setDel] = useState(false);

  useEffect(() => {
    const full = phrases[i % phrases.length];
    let t;
    if (!del && n < full.length) t = setTimeout(() => setN(n + 1), speed);
    else if (!del && n === full.length) t = setTimeout(() => setDel(true), pause);
    else if (del && n > 0) t = setTimeout(() => setN(n - 1), speed / 2.2);
    else { setDel(false); setI(i + 1); }
    return () => clearTimeout(t);
  }, [n, del, i, phrases, speed, pause]);

  return (
    <span className={className}>
      {phrases[i % phrases.length].slice(0, n)}
      <span className="caret">|</span>
    </span>
  );
}

// Types the text once (used for agent explanations).
export function TypeOnce({ text, speed = 14, delay = 0, onDone }) {
  const [n, setN] = useState(0);
  const [started, setStarted] = useState(delay === 0);

  useEffect(() => {
    if (started) return;
    const t = setTimeout(() => setStarted(true), delay);
    return () => clearTimeout(t);
  }, [delay, started]);

  useEffect(() => {
    if (!started) return;
    if (n >= text.length) { onDone?.(); return; }
    const t = setTimeout(() => setN(n + 1), speed);
    return () => clearTimeout(t);
  }, [n, started, text, speed]);

  return (
    <span>
      {text.slice(0, n)}
      {started && n < text.length && <span className="caret">▍</span>}
    </span>
  );
}
