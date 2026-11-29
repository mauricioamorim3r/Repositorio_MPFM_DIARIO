"""Snapshot de auditoria; abre a base exclusivamente em modo read-only."""
import json
import sqlite3
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs' / 'auditoria_20260913'
OUT.mkdir(exist_ok=True)
conn = sqlite3.connect((ROOT / 'data/mpfm_local.db').as_uri() + '?mode=ro', uri=True)
conn.row_factory = sqlite3.Row
conn.execute('PRAGMA query_only=ON')
result = {}

def query(name, sql):
    start = time.monotonic()
    deadline = start + 90
    conn.set_progress_handler(lambda: int(time.monotonic() > deadline), 100000)
    try:
        result[name] = {'rows': [dict(r) for r in conn.execute(sql)], 'seconds': round(time.monotonic()-start, 3)}
    except Exception as exc:
        result[name] = {'error': str(exc)}
    print(name, json.dumps(result[name], ensure_ascii=True)[:3500], flush=True)
    (OUT / 'database_snapshot.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')

query('quick_check', 'PRAGMA quick_check')
query('tables', "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
for table in ['processing_runs','files_imported','source_files_raw','measurements_raw','measurements_curated','parsing_events_raw','validation_issues','sep_source_files']:
    query('count_'+table, f'SELECT COUNT(*) AS n FROM {table}')
query('runs_status', 'SELECT status, COUNT(*) n, MIN(started_at) oldest, MAX(started_at) newest FROM processing_runs GROUP BY status')
query('latest_runs', 'SELECT id, started_at, finished_at, files_count, status FROM processing_runs ORDER BY id DESC LIMIT 12')
query('measurements_by_kind', 'SELECT row_kind,COUNT(*) n,MIN(day_ref) first_day,MAX(day_ref) last_day,SUM(CASE WHEN is_official=1 THEN 1 ELSE 0 END) official FROM measurements_curated GROUP BY row_kind')
query('issues', 'SELECT issue_type,severity,COUNT(*) n FROM validation_issues GROUP BY issue_type,severity ORDER BY n DESC LIMIT 25')
query('source_links', "SELECT row_kind,COUNT(*) n,SUM(CASE WHEN source_record_id IS NOT NULL THEN 1 ELSE 0 END) linked,SUM(CASE WHEN source_file=instrument THEN 1 ELSE 0 END) source_is_instrument FROM measurements_curated GROUP BY row_kind")
query('mpfm_duplicate_metrics', "SELECT COUNT(*) groups_count,COALESCE(SUM(n-1),0) extra_rows FROM (SELECT COUNT(*) n FROM measurements_curated WHERE row_kind IN ('daily','hourly') AND is_official=1 GROUP BY day_ref,hour_ref,bank,tag,instrument,metric_name HAVING COUNT(*)>1)")
query('bad_hours', "SELECT row_kind,hour_ref,COUNT(*) n FROM measurements_curated WHERE (row_kind='hourly' AND (hour_ref IS NULL OR hour_ref<0 OR hour_ref>23)) GROUP BY row_kind,hour_ref")
query('unknown_banks', "SELECT bank,COUNT(*) n FROM measurements_curated WHERE row_kind IN ('daily','hourly') AND bank NOT IN ('B03','B05','B08','B10','B13','B15','SEP') GROUP BY bank")
query('fk_check', 'PRAGMA foreign_key_check')
query('storage', "SELECT name,COUNT(*) pages,SUM(pgsize) bytes FROM dbstat GROUP BY name ORDER BY bytes DESC LIMIT 12")
query('free_pages', 'PRAGMA freelist_count')
query('sample_raw_paths', 'SELECT original_path FROM source_files_raw ORDER BY id DESC LIMIT 100')
paths = result.get('sample_raw_paths',{}).get('rows',[])
result['sample_raw_paths_existing'] = {'sample':len(paths),'exists':sum(Path(r['original_path']).exists() for r in paths if r['original_path'])}
result.pop('sample_raw_paths', None)
(OUT / 'database_snapshot.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
conn.close()
