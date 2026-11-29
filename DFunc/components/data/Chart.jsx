import React from "react";

const SERIES = ["var(--nk-chart-1)", "var(--nk-chart-2)", "var(--nk-chart-3)", "var(--nk-chart-4)", "var(--nk-chart-5)"];

/* Axis labels follow the magnitude of the range: percentages and ratios would
   all round to the same integer. */
function defaultTickFormat(v, range) {
  var digits = range >= 10 ? 0 : range >= 1 ? 1 : 2;
  return v.toFixed(digits).replace(".", ",");
}

/** Minimal SVG plot: line, area or bars. No dependencies. */
export function Chart({ type = "line", series = [], labels = [], height = 180, yTicks = 4, showGrid = true, unit, tickFormat, style, ...rest }) {
  const w = 600, h = height, padL = 44, padR = 8, padT = 10, padB = 24;
  const all = series.flatMap((s) => s.data);
  /* No floor of 1 on the top of the axis: sub-unit series (percentages,
     ratios) would otherwise occupy a fraction of the plot. */
  const hi = all.length ? Math.max(...all) : 1;
  const lo = all.length ? Math.min(...all) : 0;
  /* Bars read from zero; lines and areas frame the data with 10% headroom so a
     flat series high above zero does not collapse into a solid block. */
  const pad = (hi - lo) * 0.1 || Math.abs(hi) * 0.1 || 1;
  const max = type === "bar" ? hi : hi + pad;
  const min = type === "bar" ? Math.min(0, lo) : lo - pad;
  const x = (i, n) => padL + (i * (w - padL - padR)) / Math.max(1, n - 1);
  const y = (v) => padT + (1 - (v - min) / (max - min || 1)) * (h - padT - padB);
  const ticks = Array.from({ length: yTicks + 1 }, (_, i) => min + ((max - min) * i) / yTicks);

  return (
    <figure style={{ margin: 0, ...style }} {...rest}>
      <svg viewBox={`0 0 ${w} ${h}`} width="100%" height={h} role="img" preserveAspectRatio="none">
        {showGrid && ticks.map((t, i) => (
          <g key={i}>
            <line x1={padL} x2={w - padR} y1={y(t)} y2={y(t)} stroke="var(--nk-border-subtle)" strokeWidth="1" />
            <text x={padL - 8} y={y(t) + 4} textAnchor="end" fontSize="10" fontFamily="var(--nk-font-mono)" fill="var(--nk-text-muted)">{(tickFormat || defaultTickFormat)(t, max - min)}</text>
          </g>
        ))}
        <line x1={padL} x2={w - padR} y1={h - padB} y2={h - padB} stroke="var(--nk-rule-strong)" strokeWidth="2" />
        {series.map((s, si) => {
          const color = s.color || SERIES[si % SERIES.length];
          const n = s.data.length;
          if (type === "bar") {
            const bw = (w - padL - padR) / (n * series.length + n);
            return s.data.map((v, i) => (
              <rect key={i} x={padL + i * ((w - padL - padR) / n) + si * bw + bw * 0.3} y={y(v)} width={bw} height={h - padB - y(v)} fill={color} />
            ));
          }
          const d = s.data.map((v, i) => `${i ? "L" : "M"}${x(i, n)},${y(v)}`).join(" ");
          return (
            <g key={si}>
              {type === "area" && <path d={`${d} L${x(n - 1, n)},${h - padB} L${padL},${h - padB} Z`} fill={color} opacity="0.12" />}
              <path d={d} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
            </g>
          );
        })}
        {labels.map((l, i) => (
          <text key={i} x={x(i, labels.length)} y={h - 8} textAnchor="middle" fontSize="10" fontFamily="var(--nk-font-body)" fill="var(--nk-text-muted)">{l}</text>
        ))}
      </svg>
      <figcaption style={{ display: "flex", gap: "var(--nk-space-5)", flexWrap: "wrap", marginTop: "var(--nk-space-3)", fontSize: "var(--nk-text-xs)", color: "var(--nk-text-secondary)" }}>
        {series.map((s, si) => (
          <span key={si} style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
            <span style={{ width: 10, height: 3, background: s.color || SERIES[si % SERIES.length] }} />
            {s.name}
          </span>
        ))}
        {unit && <span style={{ marginLeft: "auto", fontFamily: "var(--nk-font-mono)" }}>{unit}</span>}
      </figcaption>
    </figure>
  );
}
