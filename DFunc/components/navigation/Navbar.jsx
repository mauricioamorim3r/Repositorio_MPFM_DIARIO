import React from "react";

export function Navbar({ brand = "Nordkraft", logoSrc, logoHeight = 26, subtitle, items = [], activeId, onSelect, actions, style, ...rest }) {
  return (
    <header style={{
      display: "flex", alignItems: "stretch", gap: "var(--nk-space-8)",
      background: "var(--nk-surface-card)",
      borderBottom: "var(--nk-border-width-strong) solid var(--nk-rule-strong)",
      padding: "0 var(--nk-space-7)",
      height: 60,
      ...style
    }} {...rest}>
      <div style={{ display: "flex", alignItems: "center", gap: "var(--nk-space-4)" }}>
        {logoSrc
          ? <img src={logoSrc} alt={typeof brand === "string" ? brand : "Logo"} style={{ height: logoHeight, width: "auto", flexShrink: 0, display: "block" }} />
          : <>
              <span style={{ width: 10, height: 22, background: "var(--nk-red-500)", flexShrink: 0 }} />
              <span style={{ fontFamily: "var(--nk-font-display)", fontWeight: "var(--nk-weight-bold)", fontSize: "var(--nk-text-lg)", letterSpacing: "-0.02em", color: "var(--nk-text-primary)" }}>{brand}</span>
            </>}
        {subtitle && <span style={{ fontSize: "var(--nk-text-xs)", color: "var(--nk-text-muted)", borderLeft: "1px solid var(--nk-border-default)", paddingLeft: "var(--nk-space-4)" }}>{subtitle}</span>}
      </div>
      <nav style={{ display: "flex", alignItems: "stretch", gap: "var(--nk-space-6)", flex: 1 }}>
        {items.map((it) => {
          const active = it.id === activeId;
          return (
            <button key={it.id} onClick={() => onSelect && onSelect(it.id)} style={{
              background: "none", border: 0, cursor: "pointer",
              padding: "0 2px",
              fontFamily: "var(--nk-font-body)", fontSize: "var(--nk-text-sm)",
              fontWeight: active ? "var(--nk-weight-semibold)" : "var(--nk-weight-regular)",
              color: active ? "var(--nk-text-primary)" : "var(--nk-text-secondary)",
              borderBottom: "3px solid " + (active ? "var(--nk-red-500)" : "transparent"),
              transition: "var(--nk-transition-control)"
            }}>{it.label}</button>
          );
        })}
      </nav>
      <div style={{ display: "flex", alignItems: "center", gap: "var(--nk-space-4)" }}>{actions}</div>
    </header>
  );
}
