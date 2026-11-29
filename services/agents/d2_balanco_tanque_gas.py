"""
services/agents/d2_balanco_tanque_gas.py
─────────────────────────────────────────────────────────────────────────────
Agente D2 — Balanço de Tanque e Gás (nível N1: observa e alerta).

Mesma filosofia de B1/B3: vigia o `status` já calculado pelo pipeline de
importação do checklist diário em `painel_operador_tank_balance`,
`painel_operador_gas_balance` e `painel_operador_offspec_tank` — não
recalcula desvio de balanço de massa (o `delta_percent` e o `status`
já vêm prontos da planilha importada).

Nota de dado: nesta instância, a última carga é de ~06/07/2026 (tank) e
~02/07/2026 (gás) — quase 3 meses parado, mesmo padrão de staleness já
observado em B1/B2. O agente sinaliza isso explicitamente.

Pergunta que responde: "O balanço de massa fecha?"
"""

from __future__ import annotations

from datetime import datetime

from services.agents.agent_findings_service import record_finding, resolve_finding

STALE_AFTER_DAYS = 30
_TABLES = {
    "tank": ("painel_operador_tank_balance", "tank_date", "delta_percent"),
    "gas": ("painel_operador_gas_balance", "gas_date", "delta_percent"),
    "offspec": ("painel_operador_offspec_tank", "offspec_date", None),
}
_RECENT_WINDOW_ROWS = 30


def run(db_conn_factory) -> dict:
    conn = db_conn_factory()
    findings = []
    try:
        for kind, (table, date_col, delta_col) in _TABLES.items():
            newest = conn.execute(f"SELECT MAX({date_col}) FROM {table}").fetchone()[0]
            rows = conn.execute(
                f"""
                SELECT id, {date_col} AS ref_date, status
                {(', ' + delta_col + ' AS delta') if delta_col else ''}
                FROM {table}
                WHERE lower(COALESCE(status,'')) NOT IN ('ok','')
                ORDER BY {date_col} DESC
                LIMIT ?
                """,
                (_RECENT_WINDOW_ROWS,),
            ).fetchall()

            item_key = f"{kind}_attention"
            if rows:
                worst = rows[0]
                findings.append(
                    record_finding(
                        conn,
                        agent_code="D2",
                        item_key=item_key,
                        title=f"{kind}: {len(rows)} registro(s) fora de 'ok' nas últimas {_RECENT_WINDOW_ROWS} linhas",
                        summary=(
                            f"Tabela {table}. Mais recente com atenção: {worst['ref_date']}, status={worst['status']}"
                            + (f", delta={worst['delta']}%." if delta_col and "delta" in worst.keys() else ".")
                        ),
                        severity="warn",
                        payload={"table": table, "count": len(rows), "newest_flagged": dict(worst)},
                    )
                )
            else:
                resolve_finding(conn, agent_code="D2", item_key=item_key)

            if newest:
                try:
                    age_days = (datetime.now().date() - datetime.strptime(newest, "%Y-%m-%d").date()).days
                except ValueError:
                    age_days = None
                if age_days is not None and age_days > STALE_AFTER_DAYS:
                    findings.append(
                        record_finding(
                            conn,
                            agent_code="D2",
                            item_key=f"{kind}_stale",
                            title=f"Dados de {kind} desatualizados ({age_days} dias)",
                            summary=f"Última data em {table} é {newest}, {age_days} dias atrás.",
                            severity="info",
                            payload={"table": table, "newest_date": newest, "age_days": age_days},
                        )
                    )
                else:
                    resolve_finding(conn, agent_code="D2", item_key=f"{kind}_stale")
    finally:
        conn.close()

    return {"agent_code": "D2", "open_findings": len(findings), "findings": findings}
