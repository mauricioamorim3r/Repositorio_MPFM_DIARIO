/* Nordkraft Design System — component bundle.
   Load order in the consuming app:
     1. React + ReactDOM (UMD)
     2. @babel/standalone
     3. styles.css (link)
     4. this file, as <script type="text/babel" src="nordkraft-bundle.jsx"></script>
   Then use window.Nordkraft.Button, .Card, .Table, etc. */

window.Nordkraft = window.Nordkraft || {};

(function(){ 

const PAD = { sm: "0 10px", md: "0 14px", lg: "0 20px" };
const H = { sm: "var(--nk-control-height-sm)", md: "var(--nk-control-height-md)", lg: "var(--nk-control-height-lg)" };
const FS = { sm: "var(--nk-text-xs)", md: "var(--nk-text-sm)", lg: "var(--nk-text-md)" };

function Button({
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

window.Nordkraft.Button = Button; })();

(function(){ const Button = window.Nordkraft.Button;


const S = { sm: 28, md: 36, lg: 44 };

function IconButton({ size = "md", label, children, style, ...rest }) {
  return (
    <Button
      size={size}
      aria-label={label}
      title={label}
      style={{ width: S[size], padding: 0, ...style }}
      {...rest}
    >
      {children}
    </Button>
  );
}

window.Nordkraft.IconButton = IconButton; })();

(function(){ const Button = window.Nordkraft.Button; const IconButton = window.Nordkraft.IconButton;

const TONES = {
  neutral:  { bg: "var(--nk-status-offline-bg)", fg: "var(--nk-status-offline-fg)" },
  normal:   { bg: "var(--nk-status-normal-bg)",  fg: "var(--nk-status-normal-fg)" },
  watch:    { bg: "var(--nk-status-watch-bg)",   fg: "var(--nk-status-watch-fg)" },
  critical: { bg: "var(--nk-status-critical-bg)",fg: "var(--nk-status-critical-fg)" },
  info:     { bg: "var(--nk-status-info-bg)",    fg: "var(--nk-status-info-fg)" },
  accent:   { bg: "var(--nk-red-50)",            fg: "var(--nk-red-600)" }
};

function Badge({ tone = "neutral", dot = false, uppercase = true, style, children, ...rest }) {
  const t = TONES[tone] || TONES.neutral;
  return (
    <span
      style={{
        display: "inline-flex", alignItems: "center", gap: 6,
        padding: "3px 8px",
        background: t.bg, color: t.fg,
        borderRadius: "var(--nk-radius-sm)",
        fontFamily: "var(--nk-font-body)",
        fontSize: "var(--nk-text-2xs)",
        fontWeight: "var(--nk-weight-semibold)",
        letterSpacing: uppercase ? "0.06em" : "0",
        textTransform: uppercase ? "uppercase" : "none",
        whiteSpace: "nowrap",
        ...style
      }}
      {...rest}
    >
      {dot && <span style={{ width: 6, height: 6, borderRadius: "50%", background: "currentColor" }} />}
      {children}
    </span>
  );
}

window.Nordkraft.Badge = Badge; })();

(function(){ const Button = window.Nordkraft.Button; const IconButton = window.Nordkraft.IconButton; const Badge = window.Nordkraft.Badge;

const ELEV = { none: "var(--nk-shadow-none)", sm: "var(--nk-shadow-sm)", md: "var(--nk-shadow-md)", lg: "var(--nk-shadow-lg)" };

function Card({ kicker, title, action, elevation = "sm", accentEdge = false, padding = "var(--nk-space-7)", style, children, ...rest }) {
  return (
    <section
      style={{
        background: "var(--nk-surface-card)",
        border: "1px solid var(--nk-border-subtle)",
        borderTop: accentEdge ? "var(--nk-border-width-strong) solid var(--nk-red-500)" : undefined,
        borderRadius: "var(--nk-radius-md)",
        boxShadow: ELEV[elevation],
        padding,
        ...style
      }}
      {...rest}
    >
      {(kicker || title || action) && (
        <header style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: "var(--nk-space-5)", marginBottom: "var(--nk-space-5)" }}>
          <div>
            {kicker && (
              <div style={{ font: "var(--nk-type-label)", letterSpacing: "var(--nk-tracking-label)", textTransform: "uppercase", color: "var(--nk-text-secondary)", marginBottom: 6 }}>
                {kicker}
              </div>
            )}
            {title && <h3 style={{ font: "var(--nk-type-h3)", color: "var(--nk-text-primary)" }}>{title}</h3>}
          </div>
          {action}
        </header>
      )}
      {children}
    </section>
  );
}

window.Nordkraft.Card = Card; })();

(function(){ const Button = window.Nordkraft.Button; const IconButton = window.Nordkraft.IconButton; const Badge = window.Nordkraft.Badge; const Card = window.Nordkraft.Card;

function Field({ label, hint, error, required = false, htmlFor, style, children, ...rest }) {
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

window.Nordkraft.Field = Field; })();

(function(){ const Button = window.Nordkraft.Button; const IconButton = window.Nordkraft.IconButton; const Badge = window.Nordkraft.Badge; const Card = window.Nordkraft.Card; const Field = window.Nordkraft.Field;

function Input({ size = "md", invalid = false, prefix = null, suffix = null, mono = false, style, disabled, ...rest }) {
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

window.Nordkraft.Input = Input; })();

(function(){ const Button = window.Nordkraft.Button; const IconButton = window.Nordkraft.IconButton; const Badge = window.Nordkraft.Badge; const Card = window.Nordkraft.Card; const Field = window.Nordkraft.Field; const Input = window.Nordkraft.Input;

function Select({ size = "md", invalid = false, style, disabled, children, ...rest }) {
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

window.Nordkraft.Select = Select; })();

(function(){ const Button = window.Nordkraft.Button; const IconButton = window.Nordkraft.IconButton; const Badge = window.Nordkraft.Badge; const Card = window.Nordkraft.Card; const Field = window.Nordkraft.Field; const Input = window.Nordkraft.Input; const Select = window.Nordkraft.Select;

function Checkbox({ label, description, checked, defaultChecked, onChange, disabled, id, style, ...rest }) {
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

window.Nordkraft.Checkbox = Checkbox; })();

(function(){ const Button = window.Nordkraft.Button; const IconButton = window.Nordkraft.IconButton; const Badge = window.Nordkraft.Badge; const Card = window.Nordkraft.Card; const Field = window.Nordkraft.Field; const Input = window.Nordkraft.Input; const Select = window.Nordkraft.Select; const Checkbox = window.Nordkraft.Checkbox;

function Switch({ checked, onChange, label, disabled, style, ...rest }) {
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

window.Nordkraft.Switch = Switch; })();

(function(){ const Button = window.Nordkraft.Button; const IconButton = window.Nordkraft.IconButton; const Badge = window.Nordkraft.Badge; const Card = window.Nordkraft.Card; const Field = window.Nordkraft.Field; const Input = window.Nordkraft.Input; const Select = window.Nordkraft.Select; const Checkbox = window.Nordkraft.Checkbox; const Switch = window.Nordkraft.Switch;

function Table({ columns = [], rows = [], dense = false, zebra = false, caption, style, ...rest }) {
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

window.Nordkraft.Table = Table; })();

(function(){ const Button = window.Nordkraft.Button; const IconButton = window.Nordkraft.IconButton; const Badge = window.Nordkraft.Badge; const Card = window.Nordkraft.Card; const Field = window.Nordkraft.Field; const Input = window.Nordkraft.Input; const Select = window.Nordkraft.Select; const Checkbox = window.Nordkraft.Checkbox; const Switch = window.Nordkraft.Switch; const Table = window.Nordkraft.Table;

function KpiCard({ label, value, unit, delta, deltaTone = "neutral", footnote, accent = false, style, ...rest }) {
  const tones = { up: "var(--nk-status-normal-fg)", down: "var(--nk-status-critical-fg)", neutral: "var(--nk-text-muted)" };
  return (
    <div style={{
      background: "var(--nk-surface-card)",
      border: "1px solid var(--nk-border-subtle)",
      borderLeft: accent ? "var(--nk-border-width-strong) solid var(--nk-red-500)" : "1px solid var(--nk-border-subtle)",
      borderRadius: "var(--nk-radius-md)",
      padding: "var(--nk-space-5) var(--nk-space-6)",
      display: "flex", flexDirection: "column", gap: 6,
      ...style
    }} {...rest}>
      <div style={{ font: "var(--nk-type-label)", letterSpacing: "var(--nk-tracking-label)", textTransform: "uppercase", color: "var(--nk-text-secondary)" }}>{label}</div>
      <div style={{ display: "flex", alignItems: "baseline", gap: 6, whiteSpace: "nowrap" }}>
        <span style={{ fontFamily: "var(--nk-font-mono)", fontVariantNumeric: "tabular-nums", fontSize: "var(--nk-text-3xl)", fontWeight: "var(--nk-weight-medium)", color: "var(--nk-text-primary)", letterSpacing: "-0.02em" }}>{value}</span>
        {unit && <span style={{ fontFamily: "var(--nk-font-mono)", fontSize: "var(--nk-text-sm)", color: "var(--nk-text-muted)" }}>{unit}</span>}
      </div>
      {(delta || footnote) && (
        <div style={{ display: "flex", gap: "var(--nk-space-4)", alignItems: "center", fontSize: "var(--nk-text-xs)" }}>
          {delta && <span style={{ color: tones[deltaTone], fontFamily: "var(--nk-font-mono)", fontWeight: 500 }}>{delta}</span>}
          {footnote && <span style={{ color: "var(--nk-text-muted)" }}>{footnote}</span>}
        </div>
      )}
    </div>
  );
}

window.Nordkraft.KpiCard = KpiCard; })();

(function(){ const Button = window.Nordkraft.Button; const IconButton = window.Nordkraft.IconButton; const Badge = window.Nordkraft.Badge; const Card = window.Nordkraft.Card; const Field = window.Nordkraft.Field; const Input = window.Nordkraft.Input; const Select = window.Nordkraft.Select; const Checkbox = window.Nordkraft.Checkbox; const Switch = window.Nordkraft.Switch; const Table = window.Nordkraft.Table; const KpiCard = window.Nordkraft.KpiCard;

const TONES = { accent: "var(--nk-red-500)", navy: "var(--nk-navy-600)", normal: "var(--nk-green-500)", watch: "var(--nk-amber-500)", critical: "var(--nk-red-500)" };

function ProgressBar({ value = 0, max = 100, tone = "navy", label, showValue = true, height = 8, style, ...rest }) {
  const pct = Math.max(0, Math.min(100, (value / max) * 100));
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 6, ...style }} {...rest}>
      {(label || showValue) && (
        <div style={{ display: "flex", justifyContent: "space-between", fontSize: "var(--nk-text-xs)", color: "var(--nk-text-secondary)" }}>
          <span>{label}</span>
          {showValue && <span style={{ fontFamily: "var(--nk-font-mono)" }}>{pct.toFixed(0)}%</span>}
        </div>
      )}
      <div role="progressbar" aria-valuenow={value} aria-valuemax={max} style={{ height, background: "var(--nk-surface-sunken)", borderRadius: "var(--nk-radius-xs)", overflow: "hidden" }}>
        <div style={{ width: pct + "%", height: "100%", background: TONES[tone], transition: "width var(--nk-duration-base) var(--nk-ease-standard)" }} />
      </div>
    </div>
  );
}

window.Nordkraft.ProgressBar = ProgressBar; })();

(function(){ const Button = window.Nordkraft.Button; const IconButton = window.Nordkraft.IconButton; const Badge = window.Nordkraft.Badge; const Card = window.Nordkraft.Card; const Field = window.Nordkraft.Field; const Input = window.Nordkraft.Input; const Select = window.Nordkraft.Select; const Checkbox = window.Nordkraft.Checkbox; const Switch = window.Nordkraft.Switch; const Table = window.Nordkraft.Table; const KpiCard = window.Nordkraft.KpiCard; const ProgressBar = window.Nordkraft.ProgressBar;

const SERIES = ["var(--nk-chart-1)", "var(--nk-chart-2)", "var(--nk-chart-3)", "var(--nk-chart-4)", "var(--nk-chart-5)"];

/* Axis labels follow the magnitude of the range: percentages and ratios would
   all round to the same integer. */
function defaultTickFormat(v, range) {
  var digits = range >= 10 ? 0 : range >= 1 ? 1 : 2;
  return v.toFixed(digits).replace(".", ",");
}

/** Minimal SVG plot: line, area or bars. No dependencies. */
function Chart({ type = "line", series = [], labels = [], height = 180, yTicks = 4, showGrid = true, unit, tickFormat, style, ...rest }) {
  const w = 600, h = height, padL = 44, padR = 8, padT = 10, padB = 24;
  const all = series.flatMap((s) => s.data);
  /* No floor of 1 on the top of the axis: sub-unit series (percentages,
     ratios) would otherwise occupy a fraction of the plot. */
  const hi = all.length ? Math.max(...all) : 1;
  const lo = all.length ? Math.min(...all) : 0;
  /* Bars read from zero; lines and areas frame the data with 10% headroom so a
     flat series high above zero does not collapse into a solid block. */
  const pad = (hi - lo) * 0.1 || Math.abs(hi) * 0.1 || 1;
  const max = type === "bar" ? hi : hi + pad;
  const min = type === "bar" ? Math.min(0, lo) : lo - pad;
  const x = (i, n) => padL + (i * (w - padL - padR)) / Math.max(1, n - 1);
  const y = (v) => padT + (1 - (v - min) / (max - min || 1)) * (h - padT - padB);
  const ticks = Array.from({ length: yTicks + 1 }, (_, i) => min + ((max - min) * i) / yTicks);

  return (
    <figure style={{ margin: 0, ...style }} {...rest}>
      <svg viewBox={`0 0 ${w} ${h}`} width="100%" height={h} role="img" preserveAspectRatio="none">
        {showGrid && ticks.map((t, i) => (
          <g key={i}>
            <line x1={padL} x2={w - padR} y1={y(t)} y2={y(t)} stroke="var(--nk-border-subtle)" strokeWidth="1" />
            <text x={padL - 8} y={y(t) + 4} textAnchor="end" fontSize="10" fontFamily="var(--nk-font-mono)" fill="var(--nk-text-muted)">{(tickFormat || defaultTickFormat)(t, max - min)}</text>
          </g>
        ))}
        <line x1={padL} x2={w - padR} y1={h - padB} y2={h - padB} stroke="var(--nk-rule-strong)" strokeWidth="2" />
        {series.map((s, si) => {
          const color = s.color || SERIES[si % SERIES.length];
          const n = s.data.length;
          if (type === "bar") {
            const bw = (w - padL - padR) / (n * series.length + n);
            return s.data.map((v, i) => (
              <rect key={i} x={padL + i * ((w - padL - padR) / n) + si * bw + bw * 0.3} y={y(v)} width={bw} height={h - padB - y(v)} fill={color} />
            ));
          }
          const d = s.data.map((v, i) => `${i ? "L" : "M"}${x(i, n)},${y(v)}`).join(" ");
          return (
            <g key={si}>
              {type === "area" && <path d={`${d} L${x(n - 1, n)},${h - padB} L${padL},${h - padB} Z`} fill={color} opacity="0.12" />}
              <path d={d} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
            </g>
          );
        })}
        {labels.map((l, i) => (
          <text key={i} x={x(i, labels.length)} y={h - 8} textAnchor="middle" fontSize="10" fontFamily="var(--nk-font-body)" fill="var(--nk-text-muted)">{l}</text>
        ))}
      </svg>
      <figcaption style={{ display: "flex", gap: "var(--nk-space-5)", flexWrap: "wrap", marginTop: "var(--nk-space-3)", fontSize: "var(--nk-text-xs)", color: "var(--nk-text-secondary)" }}>
        {series.map((s, si) => (
          <span key={si} style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
            <span style={{ width: 10, height: 3, background: s.color || SERIES[si % SERIES.length] }} />
            {s.name}
          </span>
        ))}
        {unit && <span style={{ marginLeft: "auto", fontFamily: "var(--nk-font-mono)" }}>{unit}</span>}
      </figcaption>
    </figure>
  );
}

window.Nordkraft.Chart = Chart; })();

(function(){ const Button = window.Nordkraft.Button; const IconButton = window.Nordkraft.IconButton; const Badge = window.Nordkraft.Badge; const Card = window.Nordkraft.Card; const Field = window.Nordkraft.Field; const Input = window.Nordkraft.Input; const Select = window.Nordkraft.Select; const Checkbox = window.Nordkraft.Checkbox; const Switch = window.Nordkraft.Switch; const Table = window.Nordkraft.Table; const KpiCard = window.Nordkraft.KpiCard; const ProgressBar = window.Nordkraft.ProgressBar; const Chart = window.Nordkraft.Chart;

const TONES = {
  info:     { bg: "var(--nk-status-info-bg)", fg: "var(--nk-status-info-fg)" },
  normal:   { bg: "var(--nk-status-normal-bg)", fg: "var(--nk-status-normal-fg)" },
  watch:    { bg: "var(--nk-status-watch-bg)", fg: "var(--nk-status-watch-fg)" },
  critical: { bg: "var(--nk-status-critical-bg)", fg: "var(--nk-status-critical-fg)" }
};

function Alert({ tone = "info", title, action, onDismiss, style, children, ...rest }) {
  const t = TONES[tone];
  return (
    <div role={tone === "critical" ? "alert" : "status"} style={{
      display: "flex", gap: "var(--nk-space-5)", alignItems: "flex-start",
      background: t.bg,
      borderLeft: "var(--nk-border-width-strong) solid " + t.fg,
      borderRadius: "var(--nk-radius-md)",
      padding: "var(--nk-space-5)",
      ...style
    }} {...rest}>
      <div style={{ flex: 1, minWidth: 0 }}>
        {title && <div style={{ fontFamily: "var(--nk-font-display)", fontWeight: "var(--nk-weight-semibold)", fontSize: "var(--nk-text-sm)", color: t.fg, marginBottom: 4 }}>{title}</div>}
        <div style={{ fontFamily: "var(--nk-font-body)", fontSize: "var(--nk-text-sm)", color: "var(--nk-text-primary)", lineHeight: "var(--nk-leading-normal)" }}>{children}</div>
      </div>
      {action}
      {onDismiss && (
        <button onClick={onDismiss} aria-label="Fechar" style={{ background: "none", border: 0, cursor: "pointer", color: "var(--nk-text-muted)", fontSize: 16, lineHeight: 1, padding: 2 }}>×</button>
      )}
    </div>
  );
}

window.Nordkraft.Alert = Alert; })();

(function(){ const Button = window.Nordkraft.Button; const IconButton = window.Nordkraft.IconButton; const Badge = window.Nordkraft.Badge; const Card = window.Nordkraft.Card; const Field = window.Nordkraft.Field; const Input = window.Nordkraft.Input; const Select = window.Nordkraft.Select; const Checkbox = window.Nordkraft.Checkbox; const Switch = window.Nordkraft.Switch; const Table = window.Nordkraft.Table; const KpiCard = window.Nordkraft.KpiCard; const ProgressBar = window.Nordkraft.ProgressBar; const Chart = window.Nordkraft.Chart; const Alert = window.Nordkraft.Alert;

function Dialog({ open = true, title, description, actions, onClose, width = 520, style, children, ...rest }) {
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

window.Nordkraft.Dialog = Dialog; })();

(function(){ const Button = window.Nordkraft.Button; const IconButton = window.Nordkraft.IconButton; const Badge = window.Nordkraft.Badge; const Card = window.Nordkraft.Card; const Field = window.Nordkraft.Field; const Input = window.Nordkraft.Input; const Select = window.Nordkraft.Select; const Checkbox = window.Nordkraft.Checkbox; const Switch = window.Nordkraft.Switch; const Table = window.Nordkraft.Table; const KpiCard = window.Nordkraft.KpiCard; const ProgressBar = window.Nordkraft.ProgressBar; const Chart = window.Nordkraft.Chart; const Alert = window.Nordkraft.Alert; const Dialog = window.Nordkraft.Dialog;

function Navbar({ brand = "Nordkraft", logoSrc, logoHeight = 26, subtitle, items = [], activeId, onSelect, actions, style, ...rest }) {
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

window.Nordkraft.Navbar = Navbar; })();

(function(){ const Button = window.Nordkraft.Button; const IconButton = window.Nordkraft.IconButton; const Badge = window.Nordkraft.Badge; const Card = window.Nordkraft.Card; const Field = window.Nordkraft.Field; const Input = window.Nordkraft.Input; const Select = window.Nordkraft.Select; const Checkbox = window.Nordkraft.Checkbox; const Switch = window.Nordkraft.Switch; const Table = window.Nordkraft.Table; const KpiCard = window.Nordkraft.KpiCard; const ProgressBar = window.Nordkraft.ProgressBar; const Chart = window.Nordkraft.Chart; const Alert = window.Nordkraft.Alert; const Dialog = window.Nordkraft.Dialog; const Navbar = window.Nordkraft.Navbar;

function Tabs({ items = [], activeId, onSelect, variant = "underline", style, ...rest }) {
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

window.Nordkraft.Tabs = Tabs; })();

(function(){ const Button = window.Nordkraft.Button; const IconButton = window.Nordkraft.IconButton; const Badge = window.Nordkraft.Badge; const Card = window.Nordkraft.Card; const Field = window.Nordkraft.Field; const Input = window.Nordkraft.Input; const Select = window.Nordkraft.Select; const Checkbox = window.Nordkraft.Checkbox; const Switch = window.Nordkraft.Switch; const Table = window.Nordkraft.Table; const KpiCard = window.Nordkraft.KpiCard; const ProgressBar = window.Nordkraft.ProgressBar; const Chart = window.Nordkraft.Chart; const Alert = window.Nordkraft.Alert; const Dialog = window.Nordkraft.Dialog; const Navbar = window.Nordkraft.Navbar; const Tabs = window.Nordkraft.Tabs;

function Sidebar({ groups = [], activeId, onSelect, footer, width = 232, style, ...rest }) {
  return (
    <aside style={{
      width, flexShrink: 0,
      background: "var(--nk-surface-card)",
      borderRight: "1px solid var(--nk-border-default)",
      display: "flex", flexDirection: "column",
      ...style
    }} {...rest}>
      <div style={{ flex: 1, padding: "var(--nk-space-6) 0" }}>
        {groups.map((g, gi) => (
          <div key={gi} style={{ marginBottom: "var(--nk-space-7)" }}>
            {g.label && (
              <div style={{ font: "var(--nk-type-label)", letterSpacing: "var(--nk-tracking-label)", textTransform: "uppercase", color: "var(--nk-text-muted)", padding: "0 var(--nk-space-6) var(--nk-space-4)" }}>{g.label}</div>
            )}
            {g.items.map((it) => {
              const active = it.id === activeId;
              return (
                <button key={it.id} onClick={() => onSelect && onSelect(it.id)} style={{
                  display: "flex", alignItems: "center", justifyContent: "space-between", gap: "var(--nk-space-4)",
                  width: "100%", height: 34, padding: "0 var(--nk-space-6)",
                  background: active ? "var(--nk-surface-accent)" : "transparent",
                  borderLeft: "3px solid " + (active ? "var(--nk-red-500)" : "transparent"),
                  borderTop: 0, borderRight: 0, borderBottom: 0,
                  cursor: "pointer", textAlign: "left",
                  fontFamily: "var(--nk-font-body)", fontSize: "var(--nk-text-sm)",
                  fontWeight: active ? "var(--nk-weight-semibold)" : "var(--nk-weight-regular)",
                  color: active ? "var(--nk-text-primary)" : "var(--nk-text-secondary)",
                  transition: "var(--nk-transition-control)"
                }}>
                  <span>{it.label}</span>
                  {it.meta}
                </button>
              );
            })}
          </div>
        ))}
      </div>
      {footer && <div style={{ padding: "var(--nk-space-5) var(--nk-space-6)", borderTop: "1px solid var(--nk-border-subtle)" }}>{footer}</div>}
    </aside>
  );
}

window.Nordkraft.Sidebar = Sidebar; })();

