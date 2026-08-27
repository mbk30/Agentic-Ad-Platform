import React from "react";

/**
 * A small horizontal magnitude comparison -- physical vs. digital spend
 * (or any two/three-way split). Categorical hues assigned in the
 * palette's fixed order (slot 1 blue, slot 2 orange), never cycled or
 * reassigned by rank; bars capped at 24px, 4px rounded end, growing from
 * a shared zero baseline; value labeled at the tip per the mark specs.
 *
 * segments: [{ label, value, colorClass }]
 */
export default function MixBar({ segments, formatValue }) {
  const max = Math.max(...segments.map((s) => s.value), 1);
  return (
    <div className="mix-bar">
      {segments.map((s) => (
        <div className="mix-bar-row" key={s.label}>
          <div className="mix-bar-label">
            <span className={`legend-swatch ${s.colorClass}`} />
            {s.label}
          </div>
          <div className="mix-bar-track">
            <div className="mix-bar-fill" style={{ width: `${(s.value / max) * 100}%` }} data-color={s.colorClass} />
          </div>
          <div className="mix-bar-value">{formatValue(s.value)}</div>
        </div>
      ))}
    </div>
  );
}
