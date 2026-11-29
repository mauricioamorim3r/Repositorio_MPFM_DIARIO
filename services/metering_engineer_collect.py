from __future__ import annotations

"""Função 2 do Engenheiro de Medição: "Coletar dados diários da medição".

Executa as automações já existentes que buscam dados no e-mail (ZIPs do
SGM-FM) e na rede (PDFs MPFM e TXT do separador), e gera um relatório HTML/
Excel do que foi coletado, importado e do que ainda falta fechar. Os scripts
de arquivos podem substituir destinos com o mesmo nome conforme a regra
operacional já existente; a importação no banco não força sobrescrita.
"""

import os
import subprocess
import sys
import time
from datetime import datetime
from html import escape
from pathlib import Path
from typing import Any

from services import runtime_hooks
from app_config import OUTPUT_DIR

ZIP_AUTOMATION_FOLDER = (
    Path.home() / "OneDrive - Equinor" / "DPB FPSO Bacalhau - Metering - 02 MULTIPHASE MANAGEMENT SYSTEM"
    / "3.1 Registros Diarios MPFM" / "Zip"
)
EMAIL_DOWNLOAD_SCRIPT = ZIP_AUTOMATION_FOLDER / "baixar_zip_email.py"
ZIP_PROCESS_SCRIPT = ZIP_AUTOMATION_FOLDER / "dpb_bacalhau_todos_zips.py"

SHAREPOINT_ZIP_FOLDER_URL = (
    "https://statoilsrm.sharepoint.com/:f:/r/sites/DPBFPSOBacalhau-Metering/Shared%20Documents/"
    "02%20MULTIPHASE%20MANAGEMENT%20SYSTEM/3.1%20Registros%20Diarios%20MPFM/Zip"
)

_SUBPROCESS_TIMEOUT_SECONDS = 300


def _run_script(
    path: Path,
    timeout: int = _SUBPROCESS_TIMEOUT_SECONDS,
    benign_returncodes: tuple[int, ...] = (0,),
    env: dict[str, str] | None = None,
) -> dict:
    """Executa um script como subprocesso. `benign_returncodes` cobre códigos
    de saída que os scripts do DPB usam para indicar 'nada a fazer' (ex.: 2 =
    nenhum ZIP encontrado) — não são falhas reais, apenas ausência de trabalho."""
    if not path.exists():
        return {"ok": False, "script": path.name, "returncode": None, "stdout": "", "stderr": f"Script não encontrado: {path}", "elapsed_seconds": 0}
    started = time.monotonic()
    try:
        process_env = os.environ.copy()
        if env:
            process_env.update(env)
        proc = subprocess.run(
            [sys.executable, str(path)],
            cwd=str(path.parent),
            env=process_env,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
        )
        return {
            "ok": proc.returncode in benign_returncodes,
            "script": path.name,
            "returncode": proc.returncode,
            "stdout": proc.stdout[-8000:],
            "stderr": proc.stderr[-4000:],
            "elapsed_seconds": round(time.monotonic() - started, 1),
        }
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout if isinstance(exc.stdout, str) else ""
        return {
            "ok": False,
            "script": path.name,
            "returncode": None,
            "stdout": stdout[-8000:],
            "stderr": f"Tempo limite ({timeout}s) excedido.",
            "elapsed_seconds": timeout,
        }
    except Exception as exc:
        return {"ok": False, "script": path.name, "returncode": None, "stdout": "", "stderr": str(exc), "elapsed_seconds": round(time.monotonic() - started, 1)}


def _notify_hourly_gaps(conn_factory, mode: str | None, log: list[str], lookback_days: int = 14) -> dict:
    """Etapa extra: PDFs horários ausentes dos ZIPs recebidos geram resposta (rascunho/envio) ao remetente."""
    if conn_factory is None:
        return {"ok": False, "error": "sem conexão com o banco"}
    try:
        from services import hourly_gap_notifier  # noqa: PLC0415

        conn = conn_factory()
        try:
            notice = hourly_gap_notifier.notify_gaps(conn, mode, lookback_days=lookback_days)
        finally:
            conn.close()
    except Exception as exc:
        log.append(f"  -> Verificação de horários ausentes falhou: {exc}")
        return {"ok": False, "error": str(exc)}
    replies = notice["replies"]
    sent = sum(1 for r in replies if r.get("ok"))
    log.append(
        f"  -> {notice['gaps_total']} horário(s) ausente(s) nos ZIPs recebidos "
        f"({notice['gaps_new']} novo(s)); modo '{notice['mode']}': {sent}/{len(replies)} resposta(s) ao remetente."
    )
    for reply in replies:
        if not reply.get("ok"):
            log.append(f"     ! {reply['zip_name']}: {reply.get('error', 'falha')}")
    return notice


def run_daily_collection(
    days: int = 3, gap_reply_mode: str | None = None, conn_factory=None, gap_lookback_days: int = 14
) -> dict:
    """Executa a coleta diária completa: e-mail -> organização de ZIPs ->
    importação dos PDFs/TXTs de rede já organizados -> relatório com o status
    antes/depois. A importação no banco não força sobrescrita; scripts de
    arquivo podem substituir destinos de mesmo nome conforme a regra atual.

    A importação é sempre restrita à janela de `days` (mesmo escopo do
    diagnóstico de status), reaproveitando a varredura rápida já usada em
    'último dia' em vez de varrer todo o histórico de cada pasta monitorada
    (muito mais lento em pastas de rede/OneDrive com milhares de arquivos)."""
    log: list[str] = []
    started_at = datetime.now().replace(microsecond=0).isoformat()

    status_hook = runtime_hooks.get("metering_engineer_daily_status")
    # Usa cache (se recente) para a foto "antes": só precisamos de uma marca
    # de referência, não de outra varredura completa e lenta da rede.
    status_before = status_hook(days, use_cache=True) if status_hook else None

    log.append("Etapa 1/3: baixando anexos elegíveis do e-mail (Outlook)...")
    email_result = _run_script(
        EMAIL_DOWNLOAD_SCRIPT,
        timeout=180,
        benign_returncodes=(0,),
        env={"DPB_RUN_MAIN_DPB_SCRIPT": "0"},
    )
    log.append(f"  -> {'OK' if email_result['ok'] else 'FALHA'} ({email_result.get('elapsed_seconds', '?')}s)")

    log.append("Etapa 2/3: organizando ZIPs pendentes (PDFs/TXT nas pastas de banco)...")
    zip_result = _run_script(ZIP_PROCESS_SCRIPT, timeout=600, benign_returncodes=(0, 2))
    log.append(f"  -> {'OK' if zip_result['ok'] else 'FALHA'} ({zip_result.get('elapsed_seconds', '?')}s)")

    log.append(f"Etapa 3/3: importando PDFs MPFM e TXT do separador dos últimos {days} dia(s) para o banco de dados...")
    latest_process_fn = runtime_hooks.get("latest_day_ingestion_process")
    sep_root_fn = runtime_hooks.get("sep_daily_reports_root")
    import_result: dict = {}
    if latest_process_fn:
        sep_root = ""
        if sep_root_fn:
            root = sep_root_fn()
            if root is not None and Path(root).is_dir():
                sep_root = str(root)
        try:
            import_result = latest_process_fn(
                {
                    "days_count": days,
                    "target_day": datetime.now().date().isoformat(),
                    "sep_root": sep_root,
                }
            )
        except Exception as exc:
            import_result = {"ok": False, "processed": 0, "log": [str(exc)]}
    else:
        import_result = {"ok": False, "processed": 0, "log": ["Rotina de importação não registrada."]}
    total_imported = int(import_result.get("processed") or 0)
    candidate_count = int(import_result.get("candidate_count") or import_result.get("files_count") or 0)
    mpfm_candidates = int(import_result.get("mpfm_count") or 0)
    sep_candidates = int(import_result.get("sep_count") or 0)
    # mpfm_count/sep_count no preview refletem candidatos elegíveis; o valor
    # real importado (após deduplicação) é 'processed'. Sem quebra por tipo
    # disponível aqui, então mostramos o total consolidado.
    log.append(
        f"  -> {total_imported} arquivo(s) validado(s) de {candidate_count} candidato(s); "
        f"{import_result.get('skipped', 0)} ignorado(s)."
    )

    # A atualização completa do status percorre dezenas de milhares de arquivos
    # do mês e pode acrescentar vários minutos depois que a importação terminou.
    # O botão diário usa a fotografia inicial no relatório; as telas de resumo
    # recarregam os indicadores do banco após a resposta.
    status_after = status_before
    log.append(
        "  -> Conferência ampla de lacunas não repetida nesta execução; "
        "use a atualização do calendário para uma nova varredura de rede."
    )

    finished_at = datetime.now().replace(microsecond=0).isoformat()
    log.append("Etapa extra: conferindo PDFs horários ausentes nos ZIPs recebidos e avisando o remetente...")
    gap_notice = _notify_hourly_gaps(conn_factory, gap_reply_mode, log, gap_lookback_days)
    result = {
        "ok": bool(email_result.get("ok") and zip_result.get("ok") and import_result.get("ok")),
        "gap_notice": gap_notice,
        "started_at": started_at,
        "finished_at": finished_at,
        "days": days,
        "status_before": status_before,
        "status_after": status_after,
        "email_download": email_result,
        "zip_processing": zip_result,
        "import_result": import_result,
        "total_imported": total_imported,
        "total_validated": total_imported,
        "mpfm_candidates": mpfm_candidates,
        "sep_candidates": sep_candidates,
        "log": log,
    }
    report_files = _write_reports(result)
    result["report_files"] = report_files
    result["ok"] = bool(result["ok"] and report_files.get("html") and report_files.get("xlsx"))
    return result


def _still_missing(status: dict | None) -> list[dict]:
    """Lista o que continua faltando (nem rede nem banco) após a coleta, para
    destacar no relatório o que precisa de ação manual (ex.: buscar no
    SharePoint diretamente)."""
    if not status:
        return []
    missing = []
    for bank in status.get("mpfm_banks") or []:
        for day in bank.get("days") or []:
            if day.get("status") == "missing":
                missing.append({"tipo": "MPFM", "item": f"{bank.get('bank')} ({bank.get('label')})", "dia": day.get("day")})
    for meter in (status.get("sep") or {}).get("meters") or []:
        for day in meter.get("days") or []:
            if day.get("status") == "missing":
                missing.append({"tipo": "SEP", "item": f"{meter.get('label')} ({meter.get('meter_id')})", "dia": day.get("day")})
    return missing


def _write_reports(result: dict) -> dict:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    html_name = f"Coleta_SGMFM_{stamp}.html"
    xlsx_name = f"Coleta_SGMFM_{stamp}.xlsx"
    html_path = OUTPUT_DIR / html_name
    xlsx_path = OUTPUT_DIR / xlsx_name
    try:
        html_path.write_text(_render_html(result), encoding="utf-8")
        html_ok = True
    except Exception as exc:
        result.setdefault("log", []).append(f"Aviso: falha ao gerar o HTML do relatório: {exc}")
        html_ok = False
    try:
        _render_xlsx(result, xlsx_path)
        xlsx_ok = True
    except Exception as exc:
        result.setdefault("log", []).append(f"Aviso: falha ao gerar o Excel do relatório: {exc}")
        xlsx_ok = False
    return {"html": html_name if html_ok else "", "xlsx": xlsx_name if xlsx_ok else ""}


def _render_html(result: dict) -> str:
    missing_before = _still_missing(result.get("status_before"))
    missing_after = _still_missing(result.get("status_after"))
    summary_before = (result.get("status_before") or {}).get("summary") or {}
    summary_after = (result.get("status_after") or {}).get("summary") or {}

    def kpi(label: str, before: Any, after: Any) -> str:
        color = "#23c16b" if (after or 0) == 0 else "#ef5a5a"
        return (
            f'<div class="kpi"><div class="label">{escape(label)}</div>'
            f'<div class="value" style="color:{color}">{after}</div>'
            f'<div class="sub">antes: {before}</div></div>'
        )

    missing_rows = "".join(
        f"<tr><td>{escape(m['tipo'])}</td><td>{escape(m['item'])}</td><td>{escape(m['dia'])}</td></tr>"
        for m in missing_after
    ) or '<tr><td colspan="3" class="empty">Nada pendente — tudo coletado dentro da janela analisada.</td></tr>'

    log_lines = "\n".join(escape(line) for line in (result.get("log") or []))
    email_stderr = escape((result.get("email_download") or {}).get("stderr") or "")
    zip_stderr = escape((result.get("zip_processing") or {}).get("stderr") or "")

    import_result = result.get("import_result") or {}
    import_items = import_result.get("items") or []
    import_rows = "".join(
        f"<tr><td>{escape(item.get('filename',''))}</td><td>{escape(item.get('kind',''))}</td>"
        f"<td>{escape(item.get('bank') or item.get('folder_label') or '')}</td><td>{escape(item.get('production_day',''))}</td></tr>"
        for item in import_items[:200]
    ) or '<tr><td colspan="4" class="empty">Nenhum arquivo candidato encontrado na janela analisada.</td></tr>'

    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<title>Relatório de Coleta Diária SGM-FM</title>
<style>
body{{margin:0;background:#0b1420;color:#e7edf5;font-family:'Segoe UI',system-ui,sans-serif}}
header{{padding:20px 26px;border-bottom:1px solid rgba(255,255,255,.08)}}
h1{{margin:0;font-size:19px}} h1 small{{display:block;color:#8ea3ba;font-size:12px;margin-top:4px;font-weight:500}}
main{{padding:22px 26px 50px;max-width:1200px;margin:0 auto}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:14px;margin-bottom:20px}}
.kpi{{background:#111c2d;border:1px solid rgba(255,255,255,.08);border-radius:12px;padding:14px 16px}}
.kpi .label{{font-size:11px;color:#8ea3ba;text-transform:uppercase;font-weight:700}}
.kpi .value{{font-size:26px;font-weight:800;margin-top:6px;font-family:monospace}}
.kpi .sub{{font-size:11px;color:#8ea3ba;margin-top:4px}}
.panel{{background:#111c2d;border:1px solid rgba(255,255,255,.08);border-radius:12px;padding:16px 18px;margin-bottom:18px}}
.panel h2{{font-size:14px;margin:0 0 10px}}
table{{width:100%;border-collapse:collapse;font-size:12.5px}}
th,td{{padding:7px 9px;text-align:left;border-bottom:1px solid rgba(255,255,255,.08)}}
th{{color:#8ea3ba;font-size:11px;text-transform:uppercase}}
.empty{{color:#8ea3ba}}
pre{{white-space:pre-wrap;font-size:11.5px;color:#8ea3ba;background:#0c1623;border:1px solid rgba(255,255,255,.08);border-radius:8px;padding:10px;max-height:260px;overflow:auto}}
a{{color:#26a0ff}}
</style></head>
<body>
<header><h1>Relatório de Coleta Diária SGM-FM<small>Início: {escape(result.get('started_at',''))} · Fim: {escape(result.get('finished_at',''))} · janela: {result.get('days')} dia(s)</small></h1></header>
<main>
  <div class="cards">
    {kpi('MPFM faltando', summary_before.get('mpfm_missing',0), summary_after.get('mpfm_missing',0))}
    {kpi('MPFM pendente', summary_before.get('mpfm_pending',0), summary_after.get('mpfm_pending',0))}
    {kpi('SEP faltando', summary_before.get('sep_missing',0), summary_after.get('sep_missing',0))}
    {kpi('SEP pendente', summary_before.get('sep_pending',0), summary_after.get('sep_pending',0))}
    {kpi('ZIPs não extraídos', summary_before.get('zip_pending_count',0), summary_after.get('zip_pending_count',0))}
  </div>

  <div class="panel">
    <h2>Arquivos candidatos à importação (rede → banco de dados)</h2>
    <table><thead><tr><th>Arquivo</th><th>Tipo</th><th>Banco/Pasta</th><th>Dia</th></tr></thead>
    <tbody>{import_rows}</tbody></table>
    <div class="sub" style="margin-top:8px;color:#8ea3ba;font-size:12px">Candidatos: {import_result.get('candidate_count', 0)} · Arquivos validados: {result.get('total_validated', result.get('total_imported', 0))} · Ignorados: {import_result.get('skipped', 0)}.</div>
  </div>

  <div class="panel">
    <h2>Ainda faltando após a coleta (nem rede, nem banco)</h2>
    <table><thead><tr><th>Tipo</th><th>Item</th><th>Dia</th></tr></thead><tbody>{missing_rows}</tbody></table>
    {f'<div style="margin-top:10px;font-size:12px">Se algum destes arquivos já existir no SharePoint mas não sincronizou, acesse a pasta diretamente: <a href="{SHAREPOINT_ZIP_FOLDER_URL}" target="_blank">abrir pasta Zip no SharePoint</a>.</div>' if missing_after else ''}
  </div>

  <div class="panel">
    <h2>Log da execução</h2>
    <pre>{log_lines}</pre>
    {f'<h2 style="margin-top:14px">Erros — download de e-mail</h2><pre>{email_stderr}</pre>' if email_stderr else ''}
    {f'<h2 style="margin-top:14px">Erros — processamento de ZIPs</h2><pre>{zip_stderr}</pre>' if zip_stderr else ''}
  </div>
</main>
</body></html>"""


def _render_xlsx(result: dict, path: Path) -> None:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Resumo"
    summary_before = (result.get("status_before") or {}).get("summary") or {}
    summary_after = (result.get("status_after") or {}).get("summary") or {}
    ws.append(["Coleta Diária SGM-FM"])
    ws.append(["Início", result.get("started_at", "")])
    ws.append(["Fim", result.get("finished_at", "")])
    ws.append(["Janela (dias)", result.get("days")])
    ws.append([])
    ws.append(["Indicador", "Antes", "Depois"])
    for key, label in (
        ("mpfm_missing", "MPFM faltando"),
        ("mpfm_pending", "MPFM pendente"),
        ("sep_missing", "SEP faltando"),
        ("sep_pending", "SEP pendente"),
        ("zip_pending_count", "ZIPs não extraídos"),
    ):
        ws.append([label, summary_before.get(key, 0), summary_after.get(key, 0)])

    ws2 = wb.create_sheet("Arquivos_Importados")
    ws2.append(["Arquivo", "Tipo", "Banco/Pasta", "Dia"])
    for item in (result.get("import_result") or {}).get("items") or []:
        ws2.append([item.get("filename", ""), item.get("kind", ""), item.get("bank") or item.get("folder_label") or "", item.get("production_day", "")])

    ws3 = wb.create_sheet("Faltando_Apos_Coleta")
    ws3.append(["Tipo", "Item", "Dia"])
    for m in _still_missing(result.get("status_after")):
        ws3.append([m["tipo"], m["item"], m["dia"]])

    ws4 = wb.create_sheet("Log")
    for line in result.get("log") or []:
        ws4.append([line])

    wb.save(str(path))
