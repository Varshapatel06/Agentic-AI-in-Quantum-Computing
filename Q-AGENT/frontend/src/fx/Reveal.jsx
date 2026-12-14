import { useEffect, useRef, useState } from "react";

// True once the element has scrolled into view.
export function useInView(threshold = 0.15) {
  const ref = useRef(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el || seen) return;
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setSeen(true); io.disconnect(); } }, { threshold });
    io.observe(el);
    return () => io.disconnect();
  }, [seen, threshold]);
  return [ref, seen];
}

// Fades + slides children in when scrolled into view.
export function Reveal({ children, delay = 0, as: Tag = "div", className = "", from = "up" }) {
  const [ref, seen] = useInView();
  return (
    <Tag ref={ref} className={`reveal from-${from} ${seen ? "in" : ""} ${className}`} style={{ transitionDelay: `${delay}ms` }}>
      {children}
    </Tag>
  );
}

// Animates a number from 0 to `value` when it scrolls into view.
// immediate = start right away instead of waiting to scroll into view
export function CountUp({ value, duration = 900, decimals = 0, immediate = false }) {
  const [ref, seenView] = useInView();
  const seen = immediate || seenView;
  const [v, setV] = useState(0);
  useEffect(() => {
    if (!seen || typeof value !== "number") return;
    let raf; const start = performance.now();
    const step = (t) => {
      const k = Math.min(1, (t - start) / duration);
      setV(k >= 1 ? value : value * (1 - Math.pow(1 - k, 3)));
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [seen, value, duration]);
  if (typeof value !== "number") return <span ref={ref}>{value ?? "—"}</span>;
  return <span ref={ref}>{v.toFixed(decimals)}</span>;
}
