import React from "react";

export function Table({ columns = [], rows = [], dense = false, zebra = false, caption, style, ...rest }) {
  const pad = dense ? "6px 10px" : "10px 12px";
  return (
    <div style={{ overflowX: "auto", ...style }} {...rest}>
      <table style={{ width: "100%", borderCollapse: "collapse", fontFamily: "var(--nk-font-body)", fontSize: "var(--nk-text-sm)" }}>
        {caption && <caption style={{ textAlign: "left", padding: "0 0 var(--nk-space-4)", color: "var(--nk-text-muted)", fontSize: "var(--nk-text-xs)" }}>{caption}</caption>}
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c.key} scope="col" style={{
                textAlign: c.align || "left", padding: pad,
                font: "var(--nk-type-label)", letterSpacing: "var(--nk-tracking-label)", textTransform: "uppercase",
                color: "var(--nk-text-secondary)",
                borderBottom: "var(--nk-border-width-strong) solid var(--nk-rule-strong)",
                whiteSpace: "nowrap"
              }}>{c.header}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={r.id ?? i} style={{ background: zebra && i % 2 ? "var(--nk-surface-sunken)" : "transparent" }}>
              {columns.map((c) => (
                <td key={c.key} style={{
                  textAlign: c.align || "left", padding: pad,
                  borderBottom: "1px solid var(--nk-border-subtle)",
                  color: "var(--nk-text-primary)",
                  fontFamily: c.numeric ? "var(--nk-font-mono)" : "inherit",
                  fontVariantNumeric: c.numeric ? "tabular-nums" : "normal",
                  whiteSpace: c.wrap ? "normal" : "nowrap"
                }}>
                  {c.render ? c.render(r) : r[c.key]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
