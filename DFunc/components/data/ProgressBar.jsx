import React from "react";

const TONES = { accent: "var(--nk-red-500)", navy: "var(--nk-navy-600)", normal: "var(--nk-green-500)", watch: "var(--nk-amber-500)", critical: "var(--nk-red-500)" };

export function ProgressBar({ value = 0, max = 100, tone = "navy", label, showValue = true, height = 8, style, ...rest }) {
  const pct = Math.max(0, Math.min(100, (value / max) * 100));
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 6, ...style }} {...rest}>
      {(label || showValue) && (
        <div style={{ display: "flex", justifyContent: "space-between", fontSize: "var(--nk-text-xs)", color: "var(--nk-text-secondary)" }}>
          <span>{label}</span>
          {showValue && <span style={{ fontFamily: "var(--nk-font-mono)" }}>{pct.toFixed(0)}%</span>}
        </div>
      )}
      <div role="progressbar" aria-valuenow={value} aria-valuemax={max} style={{ height, background: "var(--nk-surface-sunken)", borderRadius: "var(--nk-radius-xs)", overflow: "hidden" }}>
        <div style={{ width: pct + "%", height: "100%", background: TONES[tone], transition: "width var(--nk-duration-base) var(--nk-ease-standard)" }} />
      </div>
    </div>
  );
}
