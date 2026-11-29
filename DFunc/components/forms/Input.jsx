import React from "react";

export function Input({ size = "md", invalid = false, prefix = null, suffix = null, mono = false, style, disabled, ...rest }) {
  const [focus, setFocus] = React.useState(false);
  const h = size === "sm" ? "var(--nk-control-height-sm)" : size === "lg" ? "var(--nk-control-height-lg)" : "var(--nk-control-height-md)";
  const border = invalid ? "var(--nk-red-500)" : focus ? "var(--nk-border-focus)" : "var(--nk-border-default)";
  return (
    <div style={{
      display: "flex", alignItems: "center", gap: "var(--nk-space-3)",
      height: h, padding: "0 10px",
      background: disabled ? "var(--nk-surface-sunken)" : "var(--nk-surface-card)",
      border: "1px solid " + border,
      borderRadius: "var(--nk-radius-md)",
      boxShadow: focus ? "var(--nk-focus-ring)" : "none",
      transition: "var(--nk-transition-control)",
      opacity: disabled ? 0.6 : 1,
      ...style
    }}>
      {prefix && <span style={{ color: "var(--nk-text-muted)", fontSize: "var(--nk-text-sm)" }}>{prefix}</span>}
      <input
        disabled={disabled}
        onFocus={() => setFocus(true)}
        onBlur={() => setFocus(false)}
        style={{
          flex: 1, minWidth: 0, border: 0, outline: "none", background: "transparent",
          color: "var(--nk-text-primary)",
          fontFamily: mono ? "var(--nk-font-mono)" : "var(--nk-font-body)",
          fontSize: "var(--nk-text-sm)",
          fontVariantNumeric: mono ? "tabular-nums" : "normal"
        }}
        {...rest}
      />
      {suffix && <span style={{ color: "var(--nk-text-muted)", fontFamily: "var(--nk-font-mono)", fontSize: "var(--nk-text-xs)" }}>{suffix}</span>}
    </div>
  );
}
