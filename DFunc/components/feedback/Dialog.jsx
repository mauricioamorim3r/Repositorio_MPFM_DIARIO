import React from "react";

export function Dialog({ open = true, title, description, actions, onClose, width = 520, style, children, ...rest }) {
  if (!open) return null;
  return (
    <div
      onClick={onClose}
      style={{ position: "fixed", inset: 0, background: "color-mix(in srgb, var(--nk-navy-900) 55%, transparent)", display: "grid", placeItems: "center", padding: "var(--nk-space-7)", zIndex: 100 }}
    >
      <div
        role="dialog" aria-modal="true" aria-label={typeof title === "string" ? title : undefined}
        onClick={(e) => e.stopPropagation()}
        style={{
          width: "100%", maxWidth: width,
          background: "var(--nk-surface-raised)",
          border: "1px solid var(--nk-border-default)",
          borderTop: "var(--nk-border-width-strong) solid var(--nk-red-500)",
          borderRadius: "var(--nk-radius-md)",
          boxShadow: "var(--nk-shadow-overlay)",
          ...style
        }}
        {...rest}
      >
        <header style={{ padding: "var(--nk-space-6) var(--nk-space-7) var(--nk-space-4)" }}>
          {title && <h2 style={{ font: "var(--nk-type-h3)", color: "var(--nk-text-primary)" }}>{title}</h2>}
          {description && <p style={{ margin: "6px 0 0", fontSize: "var(--nk-text-sm)", color: "var(--nk-text-secondary)" }}>{description}</p>}
        </header>
        {children && <div style={{ padding: "0 var(--nk-space-7) var(--nk-space-6)", fontSize: "var(--nk-text-sm)" }}>{children}</div>}
        {actions && (
          <footer style={{ display: "flex", justifyContent: "flex-end", gap: "var(--nk-space-4)", padding: "var(--nk-space-5) var(--nk-space-7)", borderTop: "1px solid var(--nk-border-subtle)", background: "var(--nk-surface-sunken)" }}>
            {actions}
          </footer>
        )}
      </div>
    </div>
  );
}
