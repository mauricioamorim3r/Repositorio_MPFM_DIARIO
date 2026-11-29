import React from "react";

export function Tabs({ items = [], activeId, onSelect, variant = "underline", style, ...rest }) {
  return (
    <div role="tablist" style={{
      display: "flex", gap: variant === "segmented" ? 0 : "var(--nk-space-6)",
      borderBottom: variant === "underline" ? "1px solid var(--nk-border-default)" : "none",
      border: variant === "segmented" ? "1px solid var(--nk-border-default)" : undefined,
      borderRadius: variant === "segmented" ? "var(--nk-radius-md)" : 0,
      width: variant === "segmented" ? "fit-content" : undefined,
      overflow: "hidden",
      ...style
    }} {...rest}>
      {items.map((it, i) => {
        const active = it.id === activeId;
        const seg = variant === "segmented";
        return (
          <button key={it.id} role="tab" aria-selected={active} onClick={() => onSelect && onSelect(it.id)} style={{
            background: seg ? (active ? "var(--nk-action-primary-bg)" : "var(--nk-surface-card)") : "none",
            color: seg ? (active ? "var(--nk-action-primary-fg)" : "var(--nk-text-secondary)") : (active ? "var(--nk-text-primary)" : "var(--nk-text-secondary)"),
            border: 0,
            borderLeft: seg && i ? "1px solid var(--nk-border-default)" : 0,
            borderBottom: seg ? 0 : "2px solid " + (active ? "var(--nk-red-500)" : "transparent"),
            padding: seg ? "0 var(--nk-space-5)" : "0 0 10px",
            height: seg ? "var(--nk-control-height-md)" : undefined,
            cursor: "pointer",
            fontFamily: "var(--nk-font-body)", fontSize: "var(--nk-text-sm)",
            fontWeight: active ? "var(--nk-weight-semibold)" : "var(--nk-weight-regular)",
            transition: "var(--nk-transition-control)"
          }}>{it.label}</button>
        );
      })}
    </div>
  );
}
