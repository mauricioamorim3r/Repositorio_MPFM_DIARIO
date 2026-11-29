"""Gera PROPOSTA_REORGANIZACAO_HTML.html a partir do DOCX e do estilo do relatório."""
import re
import html as htmlmod
from pathlib import Path
import docx

HERE = Path(__file__).parent
DOCX_PATH = HERE / "html exscutivo.docx"
OUT_PATH = HERE / "PROPOSTA_REORGANIZACAO_HTML.html"

doc = docx.Document(DOCX_PATH)

# ── 1. Lê blocos em ordem (parágrafos + tabelas) ───────────────────────────
blocks = []
for child in doc.element.body:
    tag = child.tag.split("}")[-1]
    if tag == "p":
        p = docx.text.paragraph.Paragraph(child, doc)
        text = p.text.strip()
        if text:
            blocks.append({"type": "para", "style": p.style.name, "text": text})
    elif tag == "tbl":
        tbl = docx.table.Table(child, doc)
        rows = []
        for row in tbl.rows:
            rows.append([c.text.strip() for c in row.cells])
        blocks.append({"type": "table", "rows": rows})

# ── 2. Coleta seções para a nav ────────────────────────────────────────────
def make_id(text):
    sid = text.lower().replace(" ", "-")
    sid = re.sub(r"[^a-z0-9\-]", "", sid)
    return sid[:50]

sections = []
for b in blocks:
    if b["type"] == "para" and b["style"] == "Heading 1":
        sections.append({"id": make_id(b["text"]), "title": b["text"]})

# ── 3. Converte blocos para HTML ───────────────────────────────────────────
def esc(s):
    return htmlmod.escape(str(s))

lines = []
list_open = False
section_open = False

def close_list():
    global list_open
    if list_open:
        lines.append("</ul>")
        list_open = False

def open_list():
    global list_open
    if not list_open:
        lines.append('<ul class="doc-list">')
        list_open = True

def close_section():
    global section_open
    if section_open:
        lines.append("</section>")
        section_open = False

# skip intro Heading 1 (handled separately in intro-box)
first_h1_skipped = False

for b in blocks:
    if b["type"] == "para":
        s, t = b["style"], esc(b["text"])
        if s == "Heading 1":
            close_list()
            close_section()
            if not first_h1_skipped:
                first_h1_skipped = True
                continue
            sid = make_id(b["text"])
            lines.append(f'<section class="doc-section" id="{sid}">')
            lines.append(f'<h2 class="section-title">{t}</h2>')
            section_open = True
        elif s == "Heading 2":
            close_list()
            lines.append(f'<h3 class="sub-title">{t}</h3>')
        elif s == "Heading 3":
            close_list()
            lines.append(f'<h4 class="sub-sub-title">{t}</h4>')
        elif s == "List Paragraph":
            open_list()
            lines.append(f"<li>{t}</li>")
        else:
            close_list()
            lines.append(f"<p>{t}</p>")
    elif b["type"] == "table":
        close_list()
        raw = b["rows"][0][0] if b["rows"] and b["rows"][0] else ""
        cleaned = []
        for ln in raw.split("\n"):
            ln = ln.strip()
            ln = re.sub(r"^\d+\s{1,6}", "", ln)
            if ln:
                cleaned.append(ln)
        content = "\n".join(cleaned)
        lines.append(f'<pre class="mockup-box">{esc(content)}</pre>')

close_list()
close_section()

content_html = "\n".join(lines)

# ── 4. Nav HTML ────────────────────────────────────────────────────────────
nav_html = "\n".join(
    f'  <a class="tab-button" href="#{s["id"]}">{esc(s["title"])}</a>'
    for s in sections
)

# ── 5. Monta o HTML completo ───────────────────────────────────────────────
HTML = f"""<!doctype html>
<html lang="pt-br">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Proposta de Reorganização — Relatório HTML Multifásico</title>
<style>
:root{{
  --navy:#071e41;--teal:#007d8a;--cyan:#11a8b7;
  --ink:#102238;--muted:#627287;--line:#d9e1e8;--bg:#f5f8fb;--card:#ffffff;
  --green:#1b8e47;--amber:#e98a00;--red:#d73535;--blue:#1565c0;
  --shadow:0 8px 22px rgba(16,34,56,.07);
}}
*{{box-sizing:border-box;}}
html{{scroll-behavior:smooth;}}
body{{margin:0;font-family:Inter,"Segoe UI",Arial,sans-serif;background:var(--bg);color:var(--ink);font-size:14px;line-height:1.65;}}

/* header */
header{{position:fixed;inset:0 0 auto 0;z-index:30;
  background:linear-gradient(110deg,#062b59 0%,#0b477d 55%,#12639a 100%);
  color:#fff;min-height:72px;padding:12px 28px;
  display:flex;align-items:center;justify-content:space-between;
  border-bottom:3px solid var(--cyan);box-shadow:0 3px 12px rgba(16,34,56,.16);}}
header h1{{font-size:18px;font-weight:800;letter-spacing:-.03em;margin:2px 0 3px;}}
header .meta{{color:#dbeafe;font-size:11px;line-height:1.4;}}
.eyebrow{{color:#bfdbfe;font-size:10px;letter-spacing:.12em;text-transform:uppercase;font-weight:700;}}
.brand-row{{display:flex;gap:14px;align-items:center;min-width:0;}}
.brand-mark{{width:46px;height:46px;flex:0 0 46px;display:grid;place-items:center;
  border:1px solid rgba(255,255,255,.3);border-radius:8px;background:#f4f8fc;}}
.header-badge{{margin-left:auto;background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.22);
  border-radius:6px;padding:5px 12px;color:#e0f2fe;font-size:11px;white-space:nowrap;}}

/* sidebar */
.tab-nav{{position:fixed;left:0;top:72px;width:224px;height:calc(100vh - 72px);
  background:#fff;border-right:1px solid var(--line);
  display:flex;flex-direction:column;gap:3px;padding:16px 10px;overflow-y:auto;z-index:20;}}
.tab-button{{display:block;border:0;background:transparent;color:#53667a;font-weight:600;
  font-size:12px;border-radius:7px;padding:8px 11px;cursor:pointer;
  white-space:normal;text-align:left;text-decoration:none;line-height:1.35;
  transition:background .15s,color .15s;}}
.tab-button:hover{{color:var(--navy);background:#f0f5fa;}}
.tab-button.active{{color:#fff;background:var(--blue);box-shadow:0 5px 12px rgba(21,101,192,.18);}}
.nav-label{{font-size:10px;text-transform:uppercase;letter-spacing:.1em;color:var(--muted);
  font-weight:700;padding:10px 11px 4px;margin-top:6px;}}

/* main */
main{{margin-left:224px;padding:calc(72px + 24px) 32px 56px;max-width:900px;}}

/* sections */
.doc-section{{background:var(--card);border:1px solid var(--line);border-radius:10px;
  padding:24px 28px;margin-bottom:20px;box-shadow:var(--shadow);scroll-margin-top:88px;}}
.section-title{{font-size:19px;font-weight:800;color:var(--navy);letter-spacing:-.02em;
  border-left:4px solid var(--teal);padding-left:12px;margin:0 0 18px;}}
.sub-title{{font-size:15px;font-weight:700;color:var(--navy);margin:22px 0 10px;
  border-left:3px solid var(--cyan);padding-left:9px;}}
.sub-sub-title{{font-size:13px;font-weight:700;color:var(--teal);margin:16px 0 8px;
  text-transform:uppercase;letter-spacing:.04em;}}
p{{margin:0 0 12px;color:#2e3f50;line-height:1.7;}}
.doc-list{{margin:6px 0 14px 0;padding-left:22px;color:#2e3f50;}}
.doc-list li{{margin-bottom:6px;line-height:1.55;}}

/* mockup boxes */
.mockup-box{{
  background:#f8fafc;border:1px solid var(--line);border-left:4px solid var(--teal);
  border-radius:8px;padding:14px 18px;margin:12px 0 18px;
  font-family:Consolas,"Courier New",monospace;font-size:12px;
  line-height:1.6;color:#334155;white-space:pre-wrap;overflow-x:auto;}}

/* intro box */
.intro-box{{background:#eef6ff;border:1px solid #bfdbfe;border-left:4px solid var(--blue);border-radius:10px;
  padding:22px 26px;margin-bottom:24px;box-shadow:var(--shadow);}}
.intro-box h2{{font-size:16px;font-weight:700;color:var(--blue);margin:0 0 10px;}}
.intro-box p{{color:#344b66;}}
.flow-items{{display:flex;flex-direction:column;gap:7px;margin-top:14px;}}
.flow-item{{display:flex;align-items:flex-start;gap:11px;padding:9px 13px;
  background:#fff;border:1px solid #dbeafe;border-radius:7px;color:#1e3a52;}}
.flow-num{{flex:0 0 22px;height:22px;border-radius:50%;background:var(--blue);
  color:#fff;font-size:11px;font-weight:800;display:grid;place-items:center;}}

@media(max-width:860px){{
  .tab-nav{{display:none;}}
  main{{margin-left:0;padding-left:16px;padding-right:16px;}}
}}
</style>
</head>
<body>

<header>
  <div class="brand-row">
    <div class="brand-mark">
      <svg viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect width="32" height="32" rx="4" fill="#0b3a4a"/>
        <text x="16" y="22" text-anchor="middle" font-size="14" font-weight="800" fill="#7cbac1" font-family="sans-serif">EQ</text>
      </svg>
    </div>
    <div>
      <div class="eyebrow">Monitoramento Multifásico · MPFM</div>
      <h1>Proposta de Reorganização do Relatório HTML</h1>
      <div class="meta">Versão simplificada — painel técnico de exceção e decisão</div>
    </div>
  </div>
  <div class="header-badge">Documento de referência · 2026</div>
</header>

<nav class="tab-nav">
  <span class="nav-label">Sumário</span>
{nav_html}
</nav>

<main>

<div class="intro-box">
  <h2>Objetivo da proposta</h2>
  <p>Transformar a página em um painel técnico de exceção e decisão, em vez de apresentar simultaneamente todos os dados disponíveis. A proposta utiliza somente elementos já existentes, sem exigir novas fontes.</p>
  <p>O relatório deve responder, nessa ordem:</p>
  <div class="flow-items">
    <div class="flow-item"><span class="flow-num">1</span><span>Qual período e escopo estou analisando?</span></div>
    <div class="flow-item"><span class="flow-num">2</span><span>Os dados são confiáveis e suficientemente completos?</span></div>
    <div class="flow-item"><span class="flow-num">3</span><span>Quanto foi medido?</span></div>
    <div class="flow-item"><span class="flow-num">4</span><span>Há desvios que exigem atenção?</span></div>
    <div class="flow-item"><span class="flow-num">5</span><span>Quais pontos explicam o resultado?</span></div>
    <div class="flow-item"><span class="flow-num">6</span><span>Onde consulto a evidência detalhada?</span></div>
  </div>
</div>

{content_html}

</main>

<script>
(function(){{
  const btns = document.querySelectorAll('.tab-button[href^="#"]');
  const ids = Array.from(btns).map(b => b.getAttribute('href').slice(1));
  const secs = ids.map(id => document.getElementById(id)).filter(Boolean);
  const obs = new IntersectionObserver(entries => {{
    entries.forEach(e => {{
      if(e.isIntersecting){{
        btns.forEach(b => b.classList.remove('active'));
        const btn = document.querySelector(`.tab-button[href="#${{e.target.id}}"]`);
        if(btn){{ btn.classList.add('active'); btn.scrollIntoView({{block:'nearest'}}); }}
      }}
    }});
  }}, {{rootMargin:"-72px 0px -60% 0px", threshold:0}});
  secs.forEach(s => obs.observe(s));
}})();
</script>

</body>
</html>"""

OUT_PATH.write_text(HTML, encoding="utf-8")
print(f"Gerado: {OUT_PATH}  ({OUT_PATH.stat().st_size // 1024} KB)")
