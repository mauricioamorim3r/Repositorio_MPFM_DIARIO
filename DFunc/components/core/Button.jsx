import React from "react";

const PAD = { sm: "0 10px", md: "0 14px", lg: "0 20px" };
const H = { sm: "var(--nk-control-height-sm)", md: "var(--nk-control-height-md)", lg: "var(--nk-control-height-lg)" };
const FS = { sm: "var(--nk-text-xs)", md: "var(--nk-text-sm)", lg: "var(--nk-text-md)" };

export function Button({
  variant = "primary",
  size = "md",
  block = false,
  disabled = false,
  iconLeft = null,
  iconRight = null,
  type = "button",
  style,
  children,
  ...rest
}) {
  const [hover, setHover] = React.useState(false);
  const [active, setActive] = React.useState(false);

  const skins = {
    primary: {
      background: active ? "var(--nk-action-primary-active)" : hover ? "var(--nk-action-primary-hover)" : "var(--nk-action-primary-bg)",
      color: "var(--nk-action-primary-fg)",
      border: "1px solid transparent"
    },
    accent: {
      background: active ? "var(--nk-action-accent-active)" : hover ? "var(--nk-action-accent-hover)" : "var(--nk-action-accent-bg)",
      color: "var(--nk-action-accent-fg)",
      border: "1px solid transparent"
    },
    secondary: {
      background: active ? "var(--nk-action-quiet-active)" : hover ? "var(--nk-action-quiet-hover)" : "var(--nk-surface-card)",
      color: "var(--nk-action-quiet-fg)",
      border: "1px solid " + (hover ? "var(--nk-border-strong)" : "var(--nk-border-default)")
    },
    ghost: {
      background: active ? "var(--nk-action-quiet-active)" : hover ? "var(--nk-action-quiet-hover)" : "transparent",
      color: "var(--nk-action-quiet-fg)",
      border: "1px solid transparent"
    },
    danger: {
      background: active ? "var(--nk-red-800)" : hover ? "var(--nk-red-700)" : "var(--nk-red-600)",
      color: "#fff",
      border: "1px solid transparent"
    }
  };

  return (
    <button
      type={type}
      disabled={disabled}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => { setHover(false); setActive(false); }}
      onMouseDown={() => setActive(true)}
      onMouseUp={() => setActive(false)}
      style={{
        display: block ? "flex" : "inline-flex",
        width: block ? "100%" : undefined,
        alignItems: "center",
        justifyContent: "center",
        gap: "var(--nk-space-3)",
        height: H[size],
        padding: PAD[size],
        borderRadius: "var(--nk-radius-md)",
        fontFamily: "var(--nk-font-body)",
        fontSize: FS[size],
        fontWeight: "var(--nk-weight-semibold)",
        letterSpacing: "0.01em",
        cursor: disabled ? "not-allowed" : "pointer",
        opacity: disabled ? 0.45 : 1,
        transition: "var(--nk-transition-control)",
        whiteSpace: "nowrap",
        ...skins[variant],
        ...style
      }}
      {...rest}
    >
      {iconLeft}
      {children}
      {iconRight}
    </button>
  );
}
