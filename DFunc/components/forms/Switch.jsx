import React from "react";

export function Switch({ checked, onChange, label, disabled, style, ...rest }) {
  const on = !!checked;
  return (
    <label style={{ display: "inline-flex", alignItems: "center", gap: "var(--nk-space-4)", cursor: disabled ? "not-allowed" : "pointer", opacity: disabled ? 0.5 : 1, ...style }}>
      <span
        role="switch" aria-checked={on} tabIndex={disabled ? -1 : 0}
        onClick={() => !disabled && onChange && onChange(!on)}
        onKeyDown={(e) => { if ((e.key === " " || e.key === "Enter") && !disabled) { e.preventDefault(); onChange && onChange(!on); } }}
        style={{
          width: 38, height: 21, flexShrink: 0,
          background: on ? "var(--nk-red-500)" : "var(--nk-grey-300)",
          borderRadius: "var(--nk-radius-pill)",
          position: "relative",
          transition: "background-color var(--nk-duration-fast) var(--nk-ease-standard)"
        }}
        {...rest}
      >
        <span style={{
          position: "absolute", top: 3, left: on ? 20 : 3,
          width: 15, height: 15, background: "#fff", borderRadius: "50%",
          boxShadow: "var(--nk-shadow-sm)",
          transition: "left var(--nk-duration-fast) var(--nk-ease-standard)"
        }} />
      </span>
      {label && <span style={{ fontFamily: "var(--nk-font-body)", fontSize: "var(--nk-text-sm)" }}>{label}</span>}
    </label>
  );
}
