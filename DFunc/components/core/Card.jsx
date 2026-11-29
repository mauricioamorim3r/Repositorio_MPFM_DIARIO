import React from "react";

const ELEV = { none: "var(--nk-shadow-none)", sm: "var(--nk-shadow-sm)", md: "var(--nk-shadow-md)", lg: "var(--nk-shadow-lg)" };

export function Card({ kicker, title, action, elevation = "sm", accentEdge = false, padding = "var(--nk-space-7)", style, children, ...rest }) {
  return (
    <section
      style={{
        background: "var(--nk-surface-card)",
        border: "1px solid var(--nk-border-subtle)",
        borderTop: accentEdge ? "var(--nk-border-width-strong) solid var(--nk-red-500)" : undefined,
        borderRadius: "var(--nk-radius-md)",
        boxShadow: ELEV[elevation],
        padding,
        ...style
      }}
      {...rest}
    >
      {(kicker || title || action) && (
        <header style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: "var(--nk-space-5)", marginBottom: "var(--nk-space-5)" }}>
          <div>
            {kicker && (
              <div style={{ font: "var(--nk-type-label)", letterSpacing: "var(--nk-tracking-label)", textTransform: "uppercase", color: "var(--nk-text-secondary)", marginBottom: 6 }}>
                {kicker}
              </div>
            )}
            {title && <h3 style={{ font: "var(--nk-type-h3)", color: "var(--nk-text-primary)" }}>{title}</h3>}
          </div>
          {action}
        </header>
      )}
      {children}
    </section>
  );
}
