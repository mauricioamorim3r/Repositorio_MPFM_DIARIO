import React from "react";

const TONES = {
  neutral:  { bg: "var(--nk-status-offline-bg)", fg: "var(--nk-status-offline-fg)" },
  normal:   { bg: "var(--nk-status-normal-bg)",  fg: "var(--nk-status-normal-fg)" },
  watch:    { bg: "var(--nk-status-watch-bg)",   fg: "var(--nk-status-watch-fg)" },
  critical: { bg: "var(--nk-status-critical-bg)",fg: "var(--nk-status-critical-fg)" },
  info:     { bg: "var(--nk-status-info-bg)",    fg: "var(--nk-status-info-fg)" },
  accent:   { bg: "var(--nk-red-50)",            fg: "var(--nk-red-600)" }
};

export function Badge({ tone = "neutral", dot = false, uppercase = true, style, children, ...rest }) {
  const t = TONES[tone] || TONES.neutral;
  return (
    <span
      style={{
        display: "inline-flex", alignItems: "center", gap: 6,
        padding: "3px 8px",
        background: t.bg, color: t.fg,
        borderRadius: "var(--nk-radius-sm)",
        fontFamily: "var(--nk-font-body)",
        fontSize: "var(--nk-text-2xs)",
        fontWeight: "var(--nk-weight-semibold)",
        letterSpacing: uppercase ? "0.06em" : "0",
        textTransform: uppercase ? "uppercase" : "none",
        whiteSpace: "nowrap",
        ...style
      }}
      {...rest}
    >
      {dot && <span style={{ width: 6, height: 6, borderRadius: "50%", background: "currentColor" }} />}
      {children}
    </span>
  );
}
