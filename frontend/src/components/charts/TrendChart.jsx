import React, { useMemo, useState } from "react";

/**
 * A live-value-vs-baseline trend line, hand-rolled in SVG (no charting
 * library available to install in this environment) but built to the
 * dataviz skill's mark specs: 2px round-joined line, hairline recessive
 * gridlines, an 8px end marker with a direct label, a legend (two
 * series -> legend is mandatory, not optional), and a hover
 * crosshair+tooltip -- a line chart ships interactive by default, not
 * as an extra.
 *
 * points: [{ ts, value, baseline }] oldest -> newest.
 */
export default function TrendChart({ points, formatValue, height = 220 }) {
  const [hoverIdx, setHoverIdx] = useState(null);
  const width = 640;
  const padding = { top: 16, right: 16, bottom: 28, left: 52 };
  const innerW = width - padding.left - padding.right;
  const innerH = height - padding.top - padding.bottom;

  const { xOf, yOf, ticks, maxV } = useMemo(() => {
    if (!points.length) return { xOf: () => 0, yOf: () => 0, ticks: [], maxV: 1 };
    const values = points.flatMap((p) => [p.value, p.baseline]).filter((v) => v != null);
    const rawMax = Math.max(...values, 1);
    const niceMax = niceNumber(rawMax * 1.15);
    const xOf = (i) => padding.left + (points.length === 1 ? innerW / 2 : (i / (points.length - 1)) * innerW);
    const yOf = (v) => padding.top + innerH - (v / niceMax) * innerH;
    const stepCount = 4;
    const ticks = Array.from({ length: stepCount + 1 }, (_, i) => Math.round((niceMax / stepCount) * i));
    return { xOf, yOf, ticks, maxV: niceMax };
  }, [points]);

  if (!points.length) {
    return <div className="chart-empty">Not enough history yet — check back in a few seconds.</div>;
  }

  const linePath = points.map((p, i) => `${i === 0 ? "M" : "L"} ${xOf(i)} ${yOf(p.value)}`).join(" ");
  const baselineY = yOf(points[0].baseline);
  const last = points[points.length - 1];
  const hover = hoverIdx != null ? points[hoverIdx] : null;

  function onMove(e) {
    const rect = e.currentTarget.getBoundingClientRect();
    const xFrac = (e.clientX - rect.left - padding.left) / innerW;
    const idx = Math.round(xFrac * (points.length - 1));
    setHoverIdx(Math.min(points.length - 1, Math.max(0, idx)));
  }

  return (
    <div className="trend-chart">
      <div className="chart-legend">
        <span className="legend-item"><span className="legend-swatch series" /> Live</span>
        <span className="legend-item"><span className="legend-swatch baseline" /> Baseline</span>
      </div>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="chart-svg"
        onMouseMove={onMove}
        onMouseLeave={() => setHoverIdx(null)}
      >
        {ticks.map((t, i) => (
          <g key={i}>
            <line x1={padding.left} x2={width - padding.right} y1={yOf(t)} y2={yOf(t)} className="chart-gridline" />
            <text x={padding.left - 8} y={yOf(t)} className="chart-axis-label" textAnchor="end" dominantBaseline="middle">
              {formatValue(t)}
            </text>
          </g>
        ))}

        <line x1={padding.left} x2={width - padding.right} y1={baselineY} y2={baselineY} className="chart-baseline-line" />

        <path d={linePath} className="chart-line" fill="none" />

        <circle cx={xOf(points.length - 1)} cy={yOf(last.value)} r={4} className="chart-end-marker" />
        <text x={xOf(points.length - 1) - 8} y={yOf(last.value) - 10} textAnchor="end" className="chart-direct-label">
          {formatValue(last.value)}
        </text>

        {hover && (
          <>
            <line x1={xOf(hoverIdx)} x2={xOf(hoverIdx)} y1={padding.top} y2={height - padding.bottom} className="chart-crosshair" />
            <circle cx={xOf(hoverIdx)} cy={yOf(hover.value)} r={4} className="chart-hover-dot" />
          </>
        )}
      </svg>
      {hover && (
        <div
          className="chart-tooltip"
          style={{
            left: `${(xOf(hoverIdx) / width) * 100}%`,
            top: `${(yOf(hover.value) / height) * 100}%`,
          }}
        >
          <div className="chart-tooltip-value">{formatValue(hover.value)}</div>
          <div className="chart-tooltip-ts">{hover.ts} UTC</div>
        </div>
      )}
    </div>
  );
}

function niceNumber(n) {
  if (n <= 0) return 1;
  const exp = Math.floor(Math.log10(n));
  const frac = n / 10 ** exp;
  const niceFrac = frac <= 1 ? 1 : frac <= 2 ? 2 : frac <= 5 ? 5 : 10;
  return niceFrac * 10 ** exp;
}
