import React from "react";

// 8 mouth shapes (visemeId 0..7) as SVG path "d" values. A styled, abstract
// face — NOT a photo of a real person.
const MOUTHS = {
  0: "M 86 150 Q 110 156 134 150",                 // rest / closed
  1: "M 84 146 Q 110 172 136 146 Q 110 160 84 146",// open-ish (a/e/n/d)
  2: "M 96 148 Q 110 168 124 148 Q 110 158 96 148",// rounded (i/o)
  3: "M 100 150 a 10 9 0 1 0 20 0 a 10 9 0 1 0 -20 0", // tight round (u/w)
  4: "M 86 150 L 134 150",                          // closed lips (m/b/p)
  5: "M 88 146 Q 110 154 132 146 L 130 152 Q 110 150 90 152 Z", // lip-teeth (f/v)
  6: "M 88 148 Q 110 164 132 148 Q 110 156 88 148", // tongue/sibilant
  7: "M 90 147 Q 110 170 130 147 Q 110 162 90 147", // misc
};

function DepthMeter({ layer }) {
  // Three concentric rings; fill as the allowed disclosure layer rises (1..3).
  const rings = [1, 2, 3];
  return (
    <div className="depth" role="img"
         aria-label={`Disclosure depth: layer ${layer} of 3`}>
      <svg viewBox="0 0 120 120" width="120" height="120">
        {rings.map((r, i) => {
          const radius = 26 + i * 16;
          const filled = layer >= r;
          return (
            <circle key={r} cx="60" cy="60" r={radius}
              className={`ring ${filled ? "ring-on" : "ring-off"} ring-${r}`}
              style={{ transitionDelay: `${i * 90}ms` }} />
          );
        })}
        <text x="60" y="66" className="depth-num">{layer}</text>
      </svg>
      <span className="depth-label">disclosure depth</span>
    </div>
  );
}

export default function Avatar({ viseme, speaking, layer, persona }) {
  const mouth = MOUTHS[viseme] ?? MOUTHS[0];
  return (
    <aside className="avatar-pane">
      <div className={`avatar-card ${speaking ? "is-speaking" : ""}`}>
        <div className="avatar-stage">
          <svg viewBox="0 0 220 240" className="face" aria-hidden="true">
            <defs>
              <radialGradient id="skin" cx="50%" cy="40%" r="70%">
                <stop offset="0%" stopColor="#F6E7DC" />
                <stop offset="100%" stopColor="#E9CDBB" />
              </radialGradient>
            </defs>
            {/* hair / head silhouette */}
            <ellipse cx="110" cy="120" rx="86" ry="98" fill="#2A2620" />
            <ellipse cx="110" cy="120" rx="74" ry="86" fill="url(#skin)" />
            {/* eyes */}
            <g className="eyes">
              <ellipse cx="86" cy="108" rx="7" ry="8" fill="#2A2620" />
              <ellipse cx="134" cy="108" rx="7" ry="8" fill="#2A2620" />
              <path d="M 74 96 Q 86 90 98 96" className="brow" />
              <path d="M 122 96 Q 134 90 146 96" className="brow" />
            </g>
            {/* nose */}
            <path d="M 110 116 L 105 134 Q 110 138 116 134" className="nose" />
            {/* mouth (viseme-driven) */}
            <path d={mouth} className="mouth" />
          </svg>
          <span className={`speaking-dot ${speaking ? "on" : ""}`} aria-hidden="true">
            <i></i><i></i><i></i>
          </span>
        </div>
        <div className="persona-id">
          <h2>{persona?.display_name || "…"}</h2>
          <p>{persona?.role}{persona?.demographics ? ` · ${persona.demographics}` : ""}</p>
          {persona?.persona_title && <span className="tag">{persona.persona_title}</span>}
        </div>
        <DepthMeter layer={layer} />
      </div>
    </aside>
  );
}
