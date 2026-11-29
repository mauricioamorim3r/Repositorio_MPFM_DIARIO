import React from "react";

export function KpiCard({ label, value, unit, delta, deltaTone = "neutral", footnote, accent = false, style, ...rest }) {
  const tones = { up: "var(--nk-status-normal-fg)", down: "var(--nk-status-critical-fg)", neutral: "var(--nk-text-muted)" };
  return (
    <div style={{
      background: "var(--nk-surface-card)",
      border: "1px solid var(--nk-border-subtle)",
      borderLeft: accent ? "var(--nk-border-width-strong) solid var(--nk-red-500)" : "1px solid var(--nk-border-subtle)",
      borderRadius: "var(--nk-radius-md)",
      padding: "var(--nk-space-5) var(--nk-space-6)",
      display: "flex", flexDirection: "column", gap: 6,
      ...style
    }} {...rest}>
      <div style={{ font: "var(--nk-type-label)", letterSpacing: "var(--nk-tracking-label)", textTransform: "uppercase", color: "var(--nk-text-secondary)" }}>{label}</div>
      <div style={{ display: "flex", alignItems: "baseline", gap: 6, whiteSpace: "nowrap" }}>
        <span style={{ fontFamily: "var(--nk-font-mono)", fontVariantNumeric: "tabular-nums", fontSize: "var(--nk-text-3xl)", fontWeight: "var(--nk-weight-medium)", color: "var(--nk-text-primary)", letterSpacing: "-0.02em" }}>{value}</span>
        {unit && <span style={{ fontFamily: "var(--nk-font-mono)", fontSize: "var(--nk-text-sm)", color: "var(--nk-text-muted)" }}>{unit}</span>}
      </div>
      {(delta || footnote) && (
        <div style={{ display: "flex", gap: "var(--nk-space-4)", alignItems: "center", fontSize: "var(--nk-text-xs)" }}>
          {delta && <span style={{ color: tones[deltaTone], fontFamily: "var(--nk-font-mono)", fontWeight: 500 }}>{delta}</span>}
          {footnote && <span style={{ color: "var(--nk-text-muted)" }}>{footnote}</span>}
        </div>
      )}
    </div>
  );
}
