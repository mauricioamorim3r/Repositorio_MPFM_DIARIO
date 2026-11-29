import React from "react";

export function Select({ size = "md", invalid = false, style, disabled, children, ...rest }) {
  const [focus, setFocus] = React.useState(false);
  const h = size === "sm" ? "var(--nk-control-height-sm)" : size === "lg" ? "var(--nk-control-height-lg)" : "var(--nk-control-height-md)";
  return (
    <div style={{ position: "relative", ...style }}>
      <select
        disabled={disabled}
        onFocus={() => setFocus(true)}
        onBlur={() => setFocus(false)}
        style={{
          width: "100%", height: h, padding: "0 30px 0 10px",
          appearance: "none",
          background: disabled ? "var(--nk-surface-sunken)" : "var(--nk-surface-card)",
          color: "var(--nk-text-primary)",
          border: "1px solid " + (invalid ? "var(--nk-red-500)" : focus ? "var(--nk-border-focus)" : "var(--nk-border-default)"),
          borderRadius: "var(--nk-radius-md)",
          boxShadow: focus ? "var(--nk-focus-ring)" : "none",
          fontFamily: "var(--nk-font-body)", fontSize: "var(--nk-text-sm)",
          transition: "var(--nk-transition-control)",
          opacity: disabled ? 0.6 : 1
        }}
        {...rest}
      >
        {children}
      </select>
      <span aria-hidden="true" style={{
        position: "absolute", right: 11, top: "50%", width: 7, height: 7,
        borderRight: "1.5px solid var(--nk-text-muted)", borderBottom: "1.5px solid var(--nk-text-muted)",
        transform: "translateY(-70%) rotate(45deg)", pointerEvents: "none"
      }} />
    </div>
  );
}
