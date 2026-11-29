from __future__ import annotations

from datetime import datetime


class EventosChangeLogCatalogRepository:
    """Catálogo leve dos arquivos 'Operator Change Log' (troca de Meter Factor/Densidade)
    encontrados em 3.1.8_EVENTOS_FCS320. Armazena somente metadado do arquivo
    (poço/sistema, TAG, mês, data do relatório, nome/caminho do arquivo).
    """

    def __init__(self, db_conn):
        self._db_conn = db_conn

    def upsert_entry(self, payload: dict) -> int:
        now = datetime.now().isoformat(timespec="seconds")
        values = {
            "well_operator_name": str(payload.get("well_operator_name") or "").strip(),
            "tag_instrument": str(payload.get("tag_instrument") or "").strip(),
            "month_ref": str(payload.get("month_ref") or "").strip(),
            "report_date": str(payload.get("report_date") or "").strip(),
            "filename": str(payload.get("filename") or "").strip(),
            "file_path": str(payload.get("file_path") or "").strip(),
            "source_folder": str(payload.get("source_folder") or "").strip(),
        }
        if not values["well_operator_name"] or not values["tag_instrument"] or not values["filename"]:
            raise ValueError("well_operator_name, tag_instrument e filename são obrigatórios")

        conn = self._db_conn()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO eventos_change_log_catalog(
                well_operator_name, tag_instrument, month_ref, report_date,
                filename, file_path, source_folder, discovered_at, updated_at
            ) VALUES (?,?,?,?,?,?,?,?,?)
            ON CONFLICT(well_operator_name, tag_instrument, filename) DO UPDATE SET
                month_ref=excluded.month_ref,
                report_date=excluded.report_date,
                file_path=excluded.file_path,
                source_folder=excluded.source_folder,
                updated_at=excluded.updated_at
            """,
            (
                values["well_operator_name"],
                values["tag_instrument"],
                values["month_ref"],
                values["report_date"],
                values["filename"],
                values["file_path"],
                values["source_folder"],
                now,
                now,
            ),
        )
        record_id = cur.lastrowid
        if not record_id:
            row = cur.execute(
                "SELECT id FROM eventos_change_log_catalog WHERE well_operator_name=? AND tag_instrument=? AND filename=?",
                (values["well_operator_name"], values["tag_instrument"], values["filename"]),
            ).fetchone()
            record_id = int(row[0]) if row else 0
        conn.commit()
        conn.close()
        return int(record_id)

    def list_entries(self, month: str = "") -> list[dict]:
        conn = self._db_conn()
        sql = "SELECT * FROM eventos_change_log_catalog"
        params: list[object] = []
        if month:
            sql += " WHERE month_ref=?"
            params.append(month)
        sql += " ORDER BY month_ref DESC, well_operator_name, tag_instrument"
        rows = [dict(row) for row in conn.execute(sql, params).fetchall()]
        conn.close()
        return rows

    def summary(self) -> dict:
        conn = self._db_conn()
        total = conn.execute("SELECT COUNT(*) FROM eventos_change_log_catalog").fetchone()[0] or 0
        by_month = [
            dict(row)
            for row in conn.execute(
                """
                SELECT month_ref, COUNT(*) AS entries, COUNT(DISTINCT well_operator_name) AS wells
                FROM eventos_change_log_catalog
                GROUP BY month_ref
                ORDER BY month_ref
                """
            ).fetchall()
        ]
        conn.close()
        return {"total": int(total), "by_month": by_month}
