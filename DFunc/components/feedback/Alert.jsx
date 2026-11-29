import React from "react";

const TONES = {
  info:     { bg: "var(--nk-status-info-bg)", fg: "var(--nk-status-info-fg)" },
  normal:   { bg: "var(--nk-status-normal-bg)", fg: "var(--nk-status-normal-fg)" },
  watch:    { bg: "var(--nk-status-watch-bg)", fg: "var(--nk-status-watch-fg)" },
  critical: { bg: "var(--nk-status-critical-bg)", fg: "var(--nk-status-critical-fg)" }
};

export function Alert({ tone = "info", title, action, onDismiss, style, children, ...rest }) {
  const t = TONES[tone];
  return (
    <div role={tone === "critical" ? "alert" : "status"} style={{
      display: "flex", gap: "var(--nk-space-5)", alignItems: "flex-start",
      background: t.bg,
      borderLeft: "var(--nk-border-width-strong) solid " + t.fg,
      borderRadius: "var(--nk-radius-md)",
      padding: "var(--nk-space-5)",
      ...style
    }} {...rest}>
      <div style={{ flex: 1, minWidth: 0 }}>
        {title && <div style={{ fontFamily: "var(--nk-font-display)", fontWeight: "var(--nk-weight-semibold)", fontSize: "var(--nk-text-sm)", color: t.fg, marginBottom: 4 }}>{title}</div>}
        <div style={{ fontFamily: "var(--nk-font-body)", fontSize: "var(--nk-text-sm)", color: "var(--nk-text-primary)", lineHeight: "var(--nk-leading-normal)" }}>{children}</div>
      </div>
      {action}
      {onDismiss && (
        <button onClick={onDismiss} aria-label="Fechar" style={{ background: "none", border: 0, cursor: "pointer", color: "var(--nk-text-muted)", fontSize: 16, lineHeight: 1, padding: 2 }}>×</button>
      )}
    </div>
  );
}
