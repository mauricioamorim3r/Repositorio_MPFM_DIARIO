"""
services/ai_tools/write_tools.py
─────────────────────────────────────────────────────────────────────────────
Ferramentas de escrita (insert/update) que a IA pode executar diretamente em
uma conversa, sem depender do fluxo de proposta + aprovação humana usado em
`ai_action_requests`.

Regras de segurança (não contornar):
- Nunca existe, aqui ou em qualquer lugar, uma ferramenta de EXCLUSÃO. Remover
  um registro continua exigindo uma ai_action_request aprovada manualmente.
- Cada ferramenta é restrita e tipada (parâmetros explícitos), nunca SQL livre
  vindo do modelo.
- Toda execução grava uma linha em `ai_write_audit_log` com argumentos e
  valores antes/depois, para rastreabilidade total.
- Cada ferramenta reaproveita, sempre que existente, a função/repositório já
  usado pela própria tela da aplicação (mesma validação, mesmas regras).
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from typing import Any, Callable


def _row_to_dict(row: Any) -> dict:
    if row is None:
        return {}
    if isinstance(row, sqlite3.Row):
        return {key: row[key] for key in row.keys()}
    if isinstance(row, dict):
        return dict(row)
    return {}


def _log_write(
    db_conn: Callable[[], Any],
    *,
    conversation_id: int | None,
    message_id: int | None,
    tool_name: str,
    action: str,
    target_table: str,
    target_id: Any,
    arguments: dict,
    before: dict,
    after: dict,
    result_summary: str,
) -> None:
    conn = db_conn()
    now = datetime.now().isoformat(timespec="seconds")
    conn.execute(
        """
        INSERT INTO ai_write_audit_log(
            conversation_id, message_id, tool_name, action, target_table, target_id,
            arguments_json, before_json, after_json, result_summary, created_at
        ) VALUES(?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            conversation_id,
            message_id,
            tool_name,
            action,
            target_table,
            str(target_id or ""),
            json.dumps(arguments, ensure_ascii=False, default=str),
            json.dumps(before, ensure_ascii=False, default=str),
            json.dumps(after, ensure_ascii=False, default=str),
            result_summary,
            now,
        ),
    )
    conn.commit()
    conn.close()


def create_or_update_deadline(
    db_conn: Callable[[], Any],
    *,
    conversation_id: int | None = None,
    message_id: int | None = None,
    **fields: Any,
) -> dict:
    """Cria ou atualiza um prazo em deadline_items (reaproveita CardsRepository.upsert_deadline).

    Atualização é sempre parcial do ponto de vista de quem chama a ferramenta:
    campos não informados preservam o valor já existente no registro (mescla
    com o estado atual antes de delegar ao upsert, que por sua vez sobrescreve
    o registro inteiro)."""
    from repositories.cards import CardsRepository

    repo = CardsRepository(db_conn)
    item_id = fields.get("id")
    before: dict = {}
    payload = dict(fields)
    if item_id:
        conn = db_conn()
        row = conn.execute("SELECT * FROM deadline_items WHERE id=?", (item_id,)).fetchone()
        conn.close()
        before = _row_to_dict(row)
        if not before:
            raise ValueError(f"Prazo id={item_id} não encontrado; não é possível atualizar.")
        payload = {**before, **fields}

    new_id = repo.upsert_deadline(payload)
    conn = db_conn()
    after_row = conn.execute("SELECT * FROM deadline_items WHERE id=?", (new_id,)).fetchone()
    conn.close()
    after = _row_to_dict(after_row)

    _log_write(
        db_conn,
        conversation_id=conversation_id,
        message_id=message_id,
        tool_name="create_or_update_deadline",
        action="update" if item_id else "insert",
        target_table="deadline_items",
        target_id=new_id,
        arguments=fields,
        before=before,
        after=after,
        result_summary=f"Prazo '{after.get('subject', '')}' salvo (id={new_id}).",
    )
    return {"id": new_id, "subject": after.get("subject", ""), "due_date": after.get("due_date", ""), "status": "ok"}


def create_or_update_monitoring_annotation(
    db_conn: Callable[[], Any],
    *,
    conversation_id: int | None = None,
    message_id: int | None = None,
    **fields: Any,
) -> dict:
    """Cria ou atualiza uma anotação diária de monitoramento MPFM (mpfm_monitoring_daily).

    Atualização é parcial do ponto de vista de quem chama: campos não
    informados preservam o valor já existente (mescla com o registro atual
    antes de delegar ao upsert)."""
    from services.ops.monitoring_service import upsert_monitoring_annotation

    production_date = str(fields.get("production_date") or "").strip()
    bank = str(fields.get("bank") or "").strip().upper()
    tag = str(fields.get("tag") or "").strip()
    meter_type = str(fields.get("meter_type") or "").strip()

    conn = db_conn()
    existing = conn.execute(
        "SELECT * FROM mpfm_monitoring_daily WHERE production_date=? AND bank=? AND tag=? AND meter_type=?",
        (production_date, bank, tag, meter_type),
    ).fetchone()
    conn.close()
    before = _row_to_dict(existing)
    payload = {**before, **fields} if before else dict(fields)

    item_id = upsert_monitoring_annotation(db_conn, payload)
    conn = db_conn()
    after_row = conn.execute("SELECT * FROM mpfm_monitoring_daily WHERE id=?", (item_id,)).fetchone()
    conn.close()
    after = _row_to_dict(after_row)

    _log_write(
        db_conn,
        conversation_id=conversation_id,
        message_id=message_id,
        tool_name="create_or_update_monitoring_annotation",
        action="update" if before else "insert",
        target_table="mpfm_monitoring_daily",
        target_id=item_id,
        arguments=fields,
        before=before,
        after=after,
        result_summary=f"Anotação de monitoramento {bank}/{tag} ({meter_type}) em {production_date} salva (id={item_id}).",
    )
    return {"id": item_id, "status": "ok"}


def update_alarm_status(
    db_conn: Callable[[], Any],
    *,
    conversation_id: int | None = None,
    message_id: int | None = None,
    alarm_id: int,
    status_code: str,
    notes: str = "",
) -> dict:
    """Altera o status de um alarme já existente (repositories.alarme.AlarmRepository.set_alarm_status)."""
    from repositories.alarme import AlarmRepository

    repo = AlarmRepository(db_conn)
    conn = db_conn()
    before_row = conn.execute("SELECT * FROM alarm_records WHERE id=?", (alarm_id,)).fetchone()
    conn.close()
    if not before_row:
        raise ValueError(f"Alarme id={alarm_id} não encontrado.")
    before = _row_to_dict(before_row)

    repo.set_alarm_status(int(alarm_id), str(status_code), notes=notes, acknowledged_by="IA (Assistente)")

    conn = db_conn()
    after_row = conn.execute("SELECT * FROM alarm_records WHERE id=?", (alarm_id,)).fetchone()
    conn.close()
    after = _row_to_dict(after_row)

    _log_write(
        db_conn,
        conversation_id=conversation_id,
        message_id=message_id,
        tool_name="update_alarm_status",
        action="update",
        target_table="alarm_records",
        target_id=alarm_id,
        arguments={"alarm_id": alarm_id, "status_code": status_code, "notes": notes},
        before=before,
        after=after,
        result_summary=f"Alarme id={alarm_id} alterado de status '{before.get('status_code', '')}' para '{status_code}'.",
    )
    return {"id": alarm_id, "status_code": status_code, "status": "ok"}


def add_alarm_action(
    db_conn: Callable[[], Any],
    *,
    conversation_id: int | None = None,
    message_id: int | None = None,
    alarm_id: int,
    description: str,
    action_type: str = "corrective",
    owner: str = "",
    priority_code: str = "",
    status_code: str = "open",
    due_date: str = "",
) -> dict:
    """Registra uma ação corretiva/preventiva para um alarme (repositories.alarme.AlarmRepository.add_action)."""
    from repositories.alarme import AlarmRepository

    repo = AlarmRepository(db_conn)
    conn = db_conn()
    alarm_row = conn.execute("SELECT id FROM alarm_records WHERE id=?", (alarm_id,)).fetchone()
    conn.close()
    if not alarm_row:
        raise ValueError(f"Alarme id={alarm_id} não encontrado.")

    payload = {
        "description": description,
        "action_type": action_type,
        "owner": owner,
        "priority_code": priority_code,
        "status_code": status_code,
        "due_date": due_date,
    }
    action_id = repo.add_action(int(alarm_id), payload)

    _log_write(
        db_conn,
        conversation_id=conversation_id,
        message_id=message_id,
        tool_name="add_alarm_action",
        action="insert",
        target_table="alarm_actions",
        target_id=action_id,
        arguments={"alarm_id": alarm_id, **payload},
        before={},
        after={**payload, "id": action_id},
        result_summary=f"Ação registrada para alarme id={alarm_id}: {description[:80]}",
    )
    return {"id": action_id, "alarm_id": alarm_id, "status": "ok"}


def run_daily_data_collection(
    db_conn: Callable[[], Any],
    *,
    conversation_id: int | None = None,
    message_id: int | None = None,
    days: int = 3,
) -> dict:
    """Executa a coleta diária de dados do SGM-FM (Função 2 do Engenheiro de
    Medição): baixa e-mails elegíveis (Outlook, incluindo o fallback
    SharePoint/Power Automate), organiza ZIPs e importa PDFs/TXT novos
    encontrados na rede para o banco. Somente aditivo: nunca exclui nem
    sobrescreve arquivos existentes."""
    from services.metering_engineer_collect import run_daily_collection

    days = max(1, min(31, int(days or 3)))

    def _run_and_log() -> dict:
        result = run_daily_collection(days, gap_reply_mode="off")
        before_summary = (result.get("status_before") or {}).get("summary") or {}
        after_summary = (result.get("status_after") or {}).get("summary") or {}
        _log_write(
            db_conn,
            conversation_id=conversation_id,
            message_id=message_id,
            tool_name="run_daily_data_collection",
            action="run",
            target_table="processing_runs",
            target_id=None,
            arguments={"days": days},
            before=before_summary,
            after=after_summary,
            result_summary=(
                f"Coleta executada: {result.get('total_imported', 0)} arquivo(s) importado(s) (MPFM + SEP). "
                f"Relatórios gerados: {result.get('report_files', {})}."
            ),
        )
        return result

    # A coleta roda scripts externos (e-mail, organização de ZIPs) e varre
    # pastas de rede; pode levar vários minutos. Roda em thread separada com
    # prazo curto para a resposta do chat, mas a coleta continua até o fim
    # (e é registrada no log de auditoria) mesmo que o tempo limite estoure.
    import concurrent.futures

    pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    future = pool.submit(_run_and_log)
    try:
        result = future.result(timeout=90)
    except concurrent.futures.TimeoutError:
        return {
            "status": "running_in_background",
            "message": (
                "A coleta está demorando mais que o esperado (a varredura de rede/e-mail pode levar vários "
                "minutos). Ela continua rodando em segundo plano e será registrada no histórico de auditoria "
                "quando terminar; consulte a tela 'Status Diário SGM-FM' em alguns minutos para ver o resultado "
                "e baixar o relatório gerado."
            ),
        }
    finally:
        pool.shutdown(wait=False)

    return {
        "status": "ok",
        "total_imported": result.get("total_imported", 0),
        "summary_before": (result.get("status_before") or {}).get("summary") or {},
        "summary_after": (result.get("status_after") or {}).get("summary") or {},
        "report_files": result.get("report_files", {}),
        "log": result.get("log", []),
    }


def build_mpfm_calibration_workbook(
    db_conn: Callable[[], Any],
    *,
    conversation_id: int | None = None,
    message_id: int | None = None,
    bank: str,
    tag: str,
    start_datetime: str,
) -> dict:
    """Gera uma nova planilha de calibração MPFM (cópia do modelo) preenchida
    com os dados horários de MPFM e separador para a janela de 24h iniciando
    em `start_datetime` (Função 3 do Engenheiro de Medição). Nunca sobrescreve
    o modelo nem arquivos já gerados; sempre cria um arquivo novo."""
    from datetime import datetime

    from services.mpfm_calibration import build_calibration_workbook

    start_dt = datetime.fromisoformat(start_datetime)
    result = build_calibration_workbook(db_conn, bank, tag, start_dt)

    _log_write(
        db_conn,
        conversation_id=conversation_id,
        message_id=message_id,
        tool_name="build_mpfm_calibration_workbook",
        action="create_file",
        target_table="calibration_files",
        target_id=None,
        arguments={"bank": bank, "tag": tag, "start_datetime": start_datetime},
        before={},
        after={"file_path": result.get("file_path"), "mpfm_hours_found": result.get("mpfm_hours_found")},
        result_summary=f"Planilha de calibração gerada para {tag} ({bank}): {result.get('file_path')}",
    )
    return {
        "status": "ok",
        "file_path": result.get("file_path"),
        "meter": result.get("meter"),
        "window_start": result.get("window_start"),
        "window_end": result.get("window_end"),
        "mpfm_hours_found": result.get("mpfm_hours_found"),
        "warnings": result.get("warnings", []),
    }


def build_desempenho_workbook_tool(
    db_conn: Callable[[], Any],
    *,
    conversation_id: int | None = None,
    message_id: int | None = None,
    bank: str,
    tag: str,
    start_datetime: str,
) -> dict:
    """Gera uma nova planilha de Avaliação de Desempenho/Monitoramento (cópia
    do modelo) preenchida com os dados horários de MPFM e separador para a
    janela de 24h iniciando em `start_datetime` (Função 4 do Engenheiro de
    Medição). Usa os mesmos dados de origem da calibração (Função 3). Nunca
    sobrescreve o modelo nem arquivos já gerados; sempre cria um arquivo novo."""
    from datetime import datetime

    from services.mpfm_desempenho import build_desempenho_workbook

    start_dt = datetime.fromisoformat(start_datetime)
    result = build_desempenho_workbook(db_conn, bank, tag, start_dt)

    _log_write(
        db_conn,
        conversation_id=conversation_id,
        message_id=message_id,
        tool_name="build_desempenho_workbook_tool",
        action="create_file",
        target_table="desempenho_files",
        target_id=None,
        arguments={"bank": bank, "tag": tag, "start_datetime": start_datetime},
        before={},
        after={"file_path": result.get("file_path"), "mpfm_hours_found": result.get("mpfm_hours_found")},
        result_summary=f"Planilha de Avaliação de Desempenho gerada para {tag} ({bank}): {result.get('file_path')}",
    )
    return {
        "status": "ok",
        "file_path": result.get("file_path"),
        "meter": result.get("meter"),
        "window_start": result.get("window_start"),
        "window_end": result.get("window_end"),
        "mpfm_hours_found": result.get("mpfm_hours_found"),
        "warnings": result.get("warnings", []),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Registro de ferramentas expostas ao modelo (function calling)
# ─────────────────────────────────────────────────────────────────────────────

TOOL_REGISTRY: dict[str, Callable[..., dict]] = {
    "create_or_update_deadline": create_or_update_deadline,
    "create_or_update_monitoring_annotation": create_or_update_monitoring_annotation,
    "update_alarm_status": update_alarm_status,
    "add_alarm_action": add_alarm_action,
    "run_daily_data_collection": run_daily_data_collection,
    "build_mpfm_calibration_workbook": build_mpfm_calibration_workbook,
    "build_desempenho_workbook_tool": build_desempenho_workbook_tool,
}


def tool_declarations() -> list[dict]:
    """Descreve as ferramentas em JSON Schema simples (consumido pelo provider de IA)."""
    return [
        {
            "name": "create_or_update_deadline",
            "description": (
                "Cria um novo prazo/contador ou atualiza um já existente (tela Prazos & Contadores). "
                "Informe 'id' apenas para atualizar um prazo já existente; omita para criar um novo."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer", "description": "ID do prazo a atualizar; omitir para criar um novo."},
                    "subject": {"type": "string", "description": "Assunto/título do prazo."},
                    "category": {"type": "string", "description": "Categoria (ex.: Verificação, Relatório, Matriz normativa RANP 44)."},
                    "start_date": {"type": "string", "description": "Data de início, formato YYYY-MM-DD."},
                    "due_date": {"type": "string", "description": "Data limite, formato YYYY-MM-DD."},
                    "periodicity": {"type": "string", "description": "custom|daily|weekly|monthly|quarterly|semiannual|annual."},
                    "periodicity_days": {"type": "integer", "description": "Dias, quando periodicity=custom."},
                    "norm_ref": {"type": "string", "description": "Referência normativa/regulatória."},
                    "risk_level": {"type": "string", "description": "Nível de risco (ex.: Baixo, Médio, Alto)."},
                    "responsible_area": {"type": "string"},
                    "evidence_required": {"type": "string"},
                    "recommended_action": {"type": "string"},
                    "completion_date": {"type": "string", "description": "Preencher apenas se o prazo já foi concluído (YYYY-MM-DD)."},
                    "notes": {"type": "string"},
                },
                "required": ["subject"],
            },
        },
        {
            "name": "create_or_update_monitoring_annotation",
            "description": (
                "Cria ou atualiza a anotação operacional diária de um medidor na tela Monitoramento MPFM "
                "(mpfm_monitoring_daily). A chave única é production_date+bank+tag+meter_type; se já existir "
                "uma anotação para essa combinação, ela é atualizada em vez de duplicada."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "production_date": {"type": "string", "description": "Data (YYYY-MM-DD)."},
                    "bank": {"type": "string", "description": "Banco (ex.: B03, B05)."},
                    "tag": {"type": "string", "description": "TAG do medidor."},
                    "meter_type": {"type": "string", "description": "Subsea ou Topside."},
                    "instrument": {"type": "string"},
                    "loop": {"type": "string"},
                    "event_occurred": {"type": "string"},
                    "event_type": {"type": "string"},
                    "event_status": {"type": "string"},
                    "sensor_redundancy_ptdp": {"type": "string"},
                    "integrity_communication": {"type": "string"},
                    "new_pvt_result": {"type": "string"},
                    "new_k_factor_implemented": {"type": "string"},
                    "operation_mode": {"type": "string"},
                    "aligned_separator_test": {"type": "string"},
                    "observations": {"type": "string"},
                },
                "required": ["production_date", "bank", "tag", "meter_type"],
            },
        },
        {
            "name": "update_alarm_status",
            "description": "Altera o status de um alarme FCS320 já existente (tela Alarmes MPFM). Nunca exclui o alarme.",
            "parameters": {
                "type": "object",
                "properties": {
                    "alarm_id": {"type": "integer", "description": "ID do alarme (alarm_records.id)."},
                    "status_code": {"type": "string", "description": "Novo status (ex.: open, in_progress, monitoring, closed)."},
                    "notes": {"type": "string", "description": "Observação sobre a mudança de status."},
                },
                "required": ["alarm_id", "status_code"],
            },
        },
        {
            "name": "add_alarm_action",
            "description": "Registra uma ação corretiva/preventiva para um alarme FCS320 já existente (não exclui nada).",
            "parameters": {
                "type": "object",
                "properties": {
                    "alarm_id": {"type": "integer"},
                    "description": {"type": "string", "description": "Descrição da ação."},
                    "action_type": {"type": "string", "description": "corrective|preventive|investigative (padrão corrective)."},
                    "owner": {"type": "string"},
                    "priority_code": {"type": "string"},
                    "status_code": {"type": "string", "description": "Status da ação (padrão open)."},
                    "due_date": {"type": "string", "description": "YYYY-MM-DD."},
                },
                "required": ["alarm_id", "description"],
            },
        },
        {
            "name": "run_daily_data_collection",
            "description": (
                "Executa a coleta diária de dados do SGM-FM (Função 2 do Engenheiro de Medição): baixa "
                "anexos elegíveis do e-mail (Outlook, incluindo o fallback SharePoint/Power Automate), "
                "organiza os ZIPs e importa PDFs MPFM e TXT do separador novos encontrados na rede para o "
                "banco de dados. Só usar quando o usuário pedir explicitamente para 'coletar', 'buscar' ou "
                "'atualizar os dados de hoje/do dia'. Pode demorar alguns minutos. Nunca exclui nem "
                "sobrescreve arquivos existentes; gera relatório HTML/Excel com o resultado."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "days": {"type": "integer", "description": "Janela de dias a considerar (padrão 3)."},
                },
                "required": [],
            },
        },
        {
            "name": "build_mpfm_calibration_workbook",
            "description": (
                "Gera uma nova planilha de calibração MPFM (Função 3 do Engenheiro de Medição), preenchendo "
                "os dados horários de MPFM e separador (já processados no banco) para uma janela de 24h. "
                "Só usar quando o usuário pedir explicitamente para 'gerar', 'montar' ou 'preencher' a "
                "planilha/calibração de um medidor específico, informando o medidor e a data/hora de início. "
                "Sempre cria um arquivo novo (nunca sobrescreve o modelo ou arquivos já gerados)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "bank": {"type": "string", "description": "Código do banco (ex.: B03, B05, B08, B10, B13, B15)."},
                    "tag": {"type": "string", "description": "TAG do medidor (ex.: PE_EO105, Riser_P5, PW-104DA)."},
                    "start_datetime": {"type": "string", "description": "Início da janela de 24h, formato ISO (YYYY-MM-DDTHH:MM)."},
                },
                "required": ["bank", "tag", "start_datetime"],
            },
        },
        {
            "name": "build_desempenho_workbook_tool",
            "description": (
                "Gera uma nova planilha de Avaliação de Desempenho/Monitoramento (Função 4 do Engenheiro de "
                "Medição), preenchendo os dados horários de MPFM e separador (já processados no banco) para "
                "uma janela de 24h. Usa os mesmos dados de origem da calibração (Função 3), só que preenche "
                "as abas 'MPFM', 'separador oleo', 'separador gas' e 'separador agua' do modelo de Avaliação "
                "de Desempenho. Só usar quando o usuário pedir explicitamente para 'gerar', 'montar' ou "
                "'preencher' a planilha de desempenho/monitoramento de um medidor específico, informando o "
                "medidor e a data/hora de início. Sempre cria um arquivo novo (nunca sobrescreve o modelo ou "
                "arquivos já gerados)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "bank": {"type": "string", "description": "Código do banco (ex.: B03, B05, B08, B10, B13, B15)."},
                    "tag": {"type": "string", "description": "TAG do medidor (ex.: PE_EO105, Riser_P5, PW-104DA)."},
                    "start_datetime": {"type": "string", "description": "Início da janela de 24h, formato ISO (YYYY-MM-DDTHH:MM)."},
                },
                "required": ["bank", "tag", "start_datetime"],
            },
        },
    ]
