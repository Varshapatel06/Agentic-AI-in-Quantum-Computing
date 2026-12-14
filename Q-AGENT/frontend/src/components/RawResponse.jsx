// Collapsible raw JSON: handy for debugging the integration with the backend.
import { useState } from "react";

export default function RawResponse({ data }) {
  const [open, setOpen] = useState(false);
  const [copied, setCopied] = useState(false);
  const json = JSON.stringify(data, null, 2);
  const copy = async () => {
    try { await navigator.clipboard.writeText(json); setCopied(true); setTimeout(() => setCopied(false), 1200); } catch { /* ignore */ }
  };
  return (
    <section className="glass raw">
      <button className="raw-toggle" onClick={() => setOpen(!open)}>{open ? "▾" : "▸"} Raw response JSON</button>
      {open && (
        <>
          <button className="chip copy" onClick={copy}>{copied ? "Copied ✓" : "Copy"}</button>
          <pre className="diagram">{json}</pre>
        </>
      )}
    </section>
  );
}
