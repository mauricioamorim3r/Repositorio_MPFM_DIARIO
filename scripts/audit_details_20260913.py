import json
import sqlite3
from pathlib import Path

root=Path(__file__).resolve().parents[1]
conn=sqlite3.connect((root/'data/mpfm_local.db').as_uri()+'?mode=ro',uri=True)
conn.row_factory=sqlite3.Row
conn.execute('PRAGMA query_only=ON')
queries={
 'duplicate_examples':"SELECT day_ref,hour_ref,bank,tag,instrument,metric_name,COUNT(*) n,MIN(metric_value) minimum,MAX(metric_value) maximum,GROUP_CONCAT(DISTINCT run_id) runs FROM measurements_curated WHERE row_kind IN ('daily','hourly') AND is_official=1 GROUP BY day_ref,hour_ref,bank,tag,instrument,metric_name HAVING COUNT(*)>1 LIMIT 10",
 'sep_hour_ranges':"SELECT row_kind,MIN(hour_ref) min_hour,MAX(hour_ref) max_hour,COUNT(DISTINCT hour_ref) hours FROM measurements_curated WHERE row_kind LIKE 'sep%' GROUP BY row_kind",
 'last_run_notes':"SELECT id,notes_json FROM processing_runs ORDER BY id DESC LIMIT 1",
 'latest_issues':"SELECT run_id,issue_type,severity,day_ref,details FROM validation_issues ORDER BY id DESC LIMIT 12",
 'monthly_plan':"EXPLAIN QUERY PLAN SELECT bank,tag,SUM(metric_value) FROM measurements_active WHERE day_ref BETWEEN '2026-09-01' AND '2026-09-30' AND row_kind='daily' AND is_official=1 GROUP BY bank,tag",
 'active_view':"SELECT sql FROM sqlite_master WHERE name='measurements_active'",
 'unclosed_runs':"SELECT id,started_at,files_count,source_type,status FROM processing_runs WHERE status='running'",
}
out={}
for key,sql in queries.items():
    out[key]=[dict(r) for r in conn.execute(sql)]
conn.close()
(root/'docs/auditoria_20260913/database_details.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=True,indent=2))
