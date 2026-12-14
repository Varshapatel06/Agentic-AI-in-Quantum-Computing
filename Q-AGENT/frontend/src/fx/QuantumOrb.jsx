// Hero visual: glowing core with three spinning orbits (pure SVG + CSS animation).
export default function QuantumOrb({ size = 340 }) {
  return (
    <div className="orb" style={{ width: size, height: size }}>
      <div className="orb-halo" />
      <svg viewBox="-110 -110 220 220" className="orb-svg">
        <defs>
          <radialGradient id="core" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#fff" />
            <stop offset="35%" stopColor="#67e8f9" />
            <stop offset="100%" stopColor="#7c3aed" stopOpacity="0" />
          </radialGradient>
          <filter id="glow"><feGaussianBlur stdDeviation="2.5" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
        </defs>
        <circle r="34" fill="url(#core)" className="orb-core" />
        {[["#22d3ee", 0, "o1"], ["#a855f7", 60, "o2"], ["#ec4899", 120, "o3"]].map(([c, rot, cls]) => (
          <g key={cls} transform={`rotate(${rot})`}>
            <ellipse rx="96" ry="32" fill="none" stroke={c} strokeOpacity=".55" strokeWidth="1.6" filter="url(#glow)" />
            <g className={`electron ${cls}`}>
              <circle r="5" fill={c} filter="url(#glow)">
                <animateMotion dur={cls === "o1" ? "3.2s" : cls === "o2" ? "4.1s" : "5s"} repeatCount="indefinite"
                  path="M 96 0 A 96 32 0 1 1 -96 0 A 96 32 0 1 1 96 0" />
              </circle>
            </g>
          </g>
        ))}
        <text y="5" textAnchor="middle" className="orb-ket">|ψ⟩</text>
      </svg>
    </div>
  );
}

// Small spinning orbit used as the loading spinner.
export function QLoader() {
  return (
    <svg viewBox="-30 -30 60 60" className="qloader" aria-label="loading">
      <circle r="5" fill="#67e8f9" />
      {[0, 60, 120].map((r, i) => (
        <g key={r} transform={`rotate(${r})`}>
          <ellipse rx="24" ry="8" fill="none" stroke={["#22d3ee", "#a855f7", "#ec4899"][i]} strokeWidth="1.4" opacity=".7" />
          <circle r="2.6" fill={["#22d3ee", "#a855f7", "#ec4899"][i]}>
            <animateMotion dur={`${1 + i * 0.3}s`} repeatCount="indefinite" path="M 24 0 A 24 8 0 1 1 -24 0 A 24 8 0 1 1 24 0" />
          </circle>
        </g>
      ))}
    </svg>
  );
}
