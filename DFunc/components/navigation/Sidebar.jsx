import React from "react";

export function Sidebar({ groups = [], activeId, onSelect, footer, width = 232, style, ...rest }) {
  return (
    <aside style={{
      width, flexShrink: 0,
      background: "var(--nk-surface-card)",
      borderRight: "1px solid var(--nk-border-default)",
      display: "flex", flexDirection: "column",
      ...style
    }} {...rest}>
      <div style={{ flex: 1, padding: "var(--nk-space-6) 0" }}>
        {groups.map((g, gi) => (
          <div key={gi} style={{ marginBottom: "var(--nk-space-7)" }}>
            {g.label && (
              <div style={{ font: "var(--nk-type-label)", letterSpacing: "var(--nk-tracking-label)", textTransform: "uppercase", color: "var(--nk-text-muted)", padding: "0 var(--nk-space-6) var(--nk-space-4)" }}>{g.label}</div>
            )}
            {g.items.map((it) => {
              const active = it.id === activeId;
              return (
                <button key={it.id} onClick={() => onSelect && onSelect(it.id)} style={{
                  display: "flex", alignItems: "center", justifyContent: "space-between", gap: "var(--nk-space-4)",
                  width: "100%", height: 34, padding: "0 var(--nk-space-6)",
                  background: active ? "var(--nk-surface-accent)" : "transparent",
                  borderLeft: "3px solid " + (active ? "var(--nk-red-500)" : "transparent"),
                  borderTop: 0, borderRight: 0, borderBottom: 0,
                  cursor: "pointer", textAlign: "left",
                  fontFamily: "var(--nk-font-body)", fontSize: "var(--nk-text-sm)",
                  fontWeight: active ? "var(--nk-weight-semibold)" : "var(--nk-weight-regular)",
                  color: active ? "var(--nk-text-primary)" : "var(--nk-text-secondary)",
                  transition: "var(--nk-transition-control)"
                }}>
                  <span>{it.label}</span>
                  {it.meta}
                </button>
              );
            })}
          </div>
        ))}
      </div>
      {footer && <div style={{ padding: "var(--nk-space-5) var(--nk-space-6)", borderTop: "1px solid var(--nk-border-subtle)" }}>{footer}</div>}
    </aside>
  );
}
