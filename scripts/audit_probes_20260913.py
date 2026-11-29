"""Reproducoes de defeitos em bancos temporarios, sem alterar a base operacional."""
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / 'docs/auditoria_20260913'
results = {}
with tempfile.TemporaryDirectory(prefix='mpfm_audit_probes_') as tmp:
    work = Path(tmp)
    os.environ.update(MPFM_DATA_DIR=str(work), MPFM_DB_PATH=str(work/'test.db'), MPFM_AUTH_ENABLED='false', MPFM_DAILY_BACKUP='false', MPFM_STARTUP_BACKUP='false')
    import server
    from repositories.importing.import_repository import ImportRepository
    from services.importing.import_validation_service import validate_pdf_import_rule
    repo = ImportRepository(server.db_conn, server._file_sha1, server._infer_metric_unit)
    row = {'Dia ref.':'2026-09-01','Bank':'B03','TAG':'Riser_P5','Instrumento':'13FT0367','MPFM corr Óleo (t)':10.0,'Fonte':'original.pdf'}
    repo.store_sheet_rows(1,'test.xlsx','DAILY_B03_01_09',[row,{**row,'TAG':'Riser_P6','Instrumento':'13FT0417'}])
    repo.store_sheet_rows(2,'test.xlsx','DAILY_B03_01_09',[{**row,'MPFM corr Óleo (t)':20.0}])
    conn=server.db_conn()
    results['partial_replacement']=[dict(r) for r in conn.execute('SELECT tag,source_file,metric_value FROM measurements_curated')]
    conn.close()

    record={'date_from':'2026-09-02','date_to':'2026-09-03','tags':{'Riser_P5':{'instrument':'13FT0367'}}}
    meta={'identity_key':'pdf|UNK|daily|2026-09-02 00:00:00|2026-09-03 00:00:00','report_start':'2026-09-02 00:00:00','report_end':'2026-09-03 00:00:00'}
    results['validator_unknown_bank_empty_metrics']=validate_pdf_import_rule(record,'UNK','daily',meta)

    import mpfm_engine
    text='FPSO South Topside Daily Report from 2026.09.02 06:00:00 to 2026.09.03 05:00:00 Riser P5 - 13FT0367 Production Previous Day '
    with patch.object(mpfm_engine,'flat_text',return_value=text):
        daily=mpfm_engine.parse_pdf('synthetic.pdf','daily')
    results['daily_23h_window_accepted']={'actual_duration_hours':23,'errors':validate_pdf_import_rule(daily,'B03','daily',meta),'parsed_dt_from':daily['dt_from'],'parsed_dt_to':daily['dt_to']}

    from services.recon.recon_query_service import build_sep_horas_full, build_mpfm_horas
    class HourRepo:
        def list_sep_detail_hour_rows(self, day):
            return [('sep_oleo_detail',h,'20FT0247','GSV_sm3',100.0+h) for h in range(1,25)]
        def list_mpfm_hour_rows(self,bank,tag,day):
            return [(h,'MPFM corr Óleo (t)',100.0+h) for h in range(24)]
    sep_hours={h.hora for h in build_sep_horas_full(HourRepo(),lambda *_: True,'B03','2026-09-02')}
    mpfm_hours={h.hora for h in build_mpfm_horas(HourRepo(),'B03','Riser_P5','2026-09-02')}
    results['recon_hour_join']={'sep_hours':sorted(sep_hours),'mpfm_hours':sorted(mpfm_hours),'matched_hours':len(sep_hours & mpfm_hours),'unmatched_sep':sorted(sep_hours-mpfm_hours),'unmatched_mpfm':sorted(mpfm_hours-sep_hours)}

    source=work/'B03_MPFM_Daily-test.pdf'
    source.write_bytes(b'audit synthetic input; parsing mocked')
    def staged(data, **kwargs):
        state=kwargs['state']
        state['processed'].append('B03_02_09')
        return {'area_rows':[],'sheet_records_for_db':[('DAILY_B03_02_09',[{**row,'Dia ref.':'2026-09-02'}])],'state':state}
    with patch.object(server,'_parse_pdf_cached',return_value=record), patch.object(server,'process_monthly_mpfm_inputs',side_effect=staged), patch.object(ImportRepository,'store_sheet_rows',side_effect=sqlite3.OperationalError('AUDIT: injected write failure')):
        first=server.process_file_list([(source,source.name)])
    state=json.loads((work/'state_2026_09.json').read_text(encoding='utf-8'))
    with patch.object(server,'_parse_pdf_cached',return_value=record):
        second=server.process_file_list([(source,source.name)])
    conn=server.db_conn()
    results['failed_write_then_retry']={'first_status':first['status'],'state_processed':state['processed'],'retry_status':second['status'],'retry_log':second['log'],'rows':conn.execute("SELECT COUNT(*) FROM measurements_curated WHERE day_ref='2026-09-02'").fetchone()[0]}
    conn.close()

    # Keep connection open so a committed record remains in WAL.
    wal=sqlite3.connect(work/'wal.db')
    wal.execute('CREATE TABLE audit_marker(value TEXT)')
    wal.commit()
    wal.execute('PRAGMA journal_mode=WAL')
    wal.execute('PRAGMA wal_autocheckpoint=0')
    wal.execute("INSERT INTO audit_marker VALUES('committed')")
    wal.commit()
    with patch.object(server,'DB_PATH',work/'wal.db'):
        backup=server._build_backup_zip()
    restore=work/'restored'
    restore.mkdir()
    with zipfile.ZipFile(backup) as z:
        (restore/'wal.db').write_bytes(z.read('wal.db'))
    restored=sqlite3.connect(restore/'wal.db')
    results['zip_backup_wal']={'live_rows':wal.execute('SELECT COUNT(*) FROM audit_marker').fetchone()[0],'backup_rows':restored.execute('SELECT COUNT(*) FROM audit_marker').fetchone()[0]}
    restored.close()
    wal.close()

OUT.mkdir(exist_ok=True)
(OUT/'probe_results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(results,ensure_ascii=True,indent=2))
