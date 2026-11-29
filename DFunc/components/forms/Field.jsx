import React from "react";

export function Field({ label, hint, error, required = false, htmlFor, style, children, ...rest }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 6, ...style }} {...rest}>
      {label && (
        <label htmlFor={htmlFor} style={{ font: "var(--nk-type-label)", color: "var(--nk-text-secondary)", letterSpacing: "0.04em", textTransform: "uppercase" }}>
          {label}
          {required && <span style={{ color: "var(--nk-red-500)", marginLeft: 4 }}>*</span>}
        </label>
      )}
      {children}
      {(error || hint) && (
        <div style={{ fontFamily: "var(--nk-font-body)", fontSize: "var(--nk-text-xs)", color: error ? "var(--nk-text-danger)" : "var(--nk-text-muted)" }}>
          {error || hint}
        </div>
      )}
    </div>
  );
}
