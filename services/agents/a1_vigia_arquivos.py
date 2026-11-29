"""
services/agents/a1_vigia_arquivos.py
─────────────────────────────────────────────────────────────────────────────
Agente A1 — Vigia de Pastas e Arquivos (nível N1: observa e alerta).

Não varre pastas de rede diretamente (isso já é feito pelo monitor automático
existente em routes/system_routes.py). Em vez disso, confirma o resultado
desse processo consultando `source_files_raw`, que é a evidência de que um
arquivo Daily/Hourly de cada banco chegou e foi lido pela aplicação. Isso
evita duplicar o acesso a disco/rede e mantém A1 como uma camada de
verificação independente do pipeline de importação.

Pergunta que responde: "Chegou tudo que eu esperava hoje?"
"""

from __future__ import annotations

from datetime import datetime, timedelta

from services.agents.agent_findings_service import list_open_item_keys, record_finding, resolve_finding

EXPECTED_BANKS = ["B03", "B05", "B08", "B10", "B13", "B15"]
EXPECTED_TYPES = ["daily", "hourly"]


def _bank_file_counts(conn, day_ref: str) -> dict[str, dict[str, int]]:
    rows = conn.execute(
        """
        SELECT unit_code, detected_type, COUNT(*) AS n
        FROM source_files_raw
        WHERE content_date = ? AND unit_code IN ({})
        GROUP BY unit_code, detected_type
        """.format(",".join("?" * len(EXPECTED_BANKS))),
        [day_ref, *EXPECTED_BANKS],
    ).fetchall()
    out: dict[str, dict[str, int]] = {bank: {} for bank in EXPECTED_BANKS}
    for row in rows:
        out.setdefault(row["unit_code"], {})[row["detected_type"]] = row["n"]
    return out


def run(db_conn_factory, *, day_ref: str = "") -> dict:
    """Confere, para um dia de referência (padrão: ontem), se cada banco
    esperado registrou pelo menos 1 arquivo Daily e 1 arquivo Hourly em
    `source_files_raw`. Grava um achado por combinação banco/tipo ausente e
    resolve achados antigos que deixaram de se aplicar.

    `db_conn_factory` é uma função zero-arg que devolve uma conexão nova
    (mesmo padrão de `ctx["db_conn"]` usado em todo o app)."""
    target_day = day_ref or (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    conn = db_conn_factory()
    try:
        counts = _bank_file_counts(conn, target_day)

        findings = []
        for bank in EXPECTED_BANKS:
            for file_type in EXPECTED_TYPES:
                item_key = f"{target_day}|{bank}|{file_type}"
                n = counts.get(bank, {}).get(file_type, 0)
                if n == 0:
                    result = record_finding(
                        conn,
                        agent_code="A1",
                        item_key=item_key,
                        title=f"Arquivo {file_type} de {bank} não chegou em {target_day}",
                        summary=(
                            f"Nenhum arquivo do tipo '{file_type}' foi registrado em source_files_raw "
                            f"para o banco {bank} com content_date={target_day}."
                        ),
                        severity="warn",
                        payload={"day_ref": target_day, "bank": bank, "file_type": file_type, "count": n},
                    )
                    findings.append(result)
                else:
                    resolve_finding(conn, agent_code="A1", item_key=item_key)

        resolved_previous = []
        counts_by_day: dict[str, dict[str, dict[str, int]]] = {}
        for item_key in list_open_item_keys(conn, agent_code="A1"):
            parts = item_key.split("|")
            if len(parts) != 3 or parts[0] == target_day:
                continue
            day, bank, file_type = parts
            if day not in counts_by_day:
                counts_by_day[day] = _bank_file_counts(conn, day)
            if counts_by_day[day].get(bank, {}).get(file_type, 0) > 0:
                resolve_finding(conn, agent_code="A1", item_key=item_key)
                resolved_previous.append(item_key)

        return {
            "agent_code": "A1",
            "day_ref": target_day,
            "checked_banks": EXPECTED_BANKS,
            "open_findings": len(findings),
            "findings": findings,
            "resolved_previous": resolved_previous,
        }
    finally:
        conn.close()
