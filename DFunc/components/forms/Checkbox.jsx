import React from "react";

export function Checkbox({ label, description, checked, defaultChecked, onChange, disabled, id, style, ...rest }) {
  return (
    <label htmlFor={id} style={{ display: "flex", gap: "var(--nk-space-4)", alignItems: "flex-start", cursor: disabled ? "not-allowed" : "pointer", opacity: disabled ? 0.5 : 1, ...style }}>
      <input
        id={id} type="checkbox" checked={checked} defaultChecked={defaultChecked}
        onChange={onChange} disabled={disabled}
        style={{ width: 16, height: 16, marginTop: 2, accentColor: "var(--nk-red-500)", flexShrink: 0 }}
        {...rest}
      />
      <span>
        <span style={{ display: "block", fontFamily: "var(--nk-font-body)", fontSize: "var(--nk-text-sm)", color: "var(--nk-text-primary)" }}>{label}</span>
        {description && <span style={{ display: "block", fontSize: "var(--nk-text-xs)", color: "var(--nk-text-muted)", marginTop: 2 }}>{description}</span>}
      </span>
    </label>
  );
}
