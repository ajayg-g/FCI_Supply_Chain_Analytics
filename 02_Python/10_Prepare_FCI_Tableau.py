"""Prepare Tableau-ready extracts from reconciled SQL exports; no DB changes."""
import argparse, csv, hashlib, json, shutil, tempfile
from pathlib import Path
from decimal import Decimal
from datetime import date
ROOT=Path(__file__).resolve().parent
if ROOT.name.lower()=='02_python': ROOT=ROOT.parent
REPORT=ROOT/'06_Reports'; SRC=REPORT/'SQL_BI'; OUT=ROOT/'05_Tableau'
EXPECTED={'vw_procurement_summary':12,'vw_procurement_rankings':173,'vw_warehouse_summary':1,'vw_warehouse_state':36,'vw_regional_stock_snapshot':4,'vw_movement_summary':2,'vw_distribution_summary':1,'vw_distribution_state':36,'vw_economic_cost_trend':10,'vw_monthly_inventory':111,'vw_buffer_adequacy':26,'vw_buffer_summary':2,'vw_national_storage_history':7,'vw_quality_summary':6}
TEXT={'marketing_season','commodity','period_status','source_geography','state_ut','report_month','financial_year','adequacy_status','observation'}
GRAIN=['season × commodity × period status','season × commodity × source geography','report month','state/UT × report month','snapshot date × commodity','report month × commodity','report month × commodity','state/UT × report month × commodity','financial year × commodity','opening date × commodity','quarter opening date × commodity','commodity','year','observation']
KEYS=[['marketing_season','commodity','period_status'],['marketing_season','commodity','source_geography'],['report_month'],['state_ut','report_month'],['as_of_date','commodity'],['report_month','commodity'],['report_month','commodity'],['state_ut','report_month','commodity'],['financial_year','commodity'],['as_of_date','commodity'],['as_of_date','commodity'],['commodity'],['year'],['observation']]
def req(ok,msg):
    if not ok: raise RuntimeError(msg)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p): return json.loads(p.read_text(encoding='utf-8'))
def writecsv(p,fields,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)
def main(offline=False):
    audit=load(REPORT/'08_sql_bi_audit.json'); excel=load(REPORT/'09_excel_verification.json')
    expected_status='OFFLINE_SQL_LOGIC_PASS' if offline else 'MYSQL_SQL_BI_PASS'
    req(audit['status']==expected_status and audit['reconciliation_checks_pass']==39 and audit['view_rows']==EXPECTED,'SQL audit mismatch')
    req(excel['status']=='EXCEL_REPORT_VERIFICATION_PASS' and excel['sql_rows_reconciled']==427 and excel['source_sql_status']==expected_status,'Excel reconciliation mismatch')
    hashes={n:sha(SRC/(n+'.csv')) for n in EXPECTED}; fields=[]; manifest=[]; blanks=0; OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        stage=Path(tmp); (stage/'Data').mkdir()
        for (n,count),grain,keys in zip(EXPECTED.items(),GRAIN,KEYS):
            p=SRC/(n+'.csv')
            with p.open(encoding='utf-8-sig',newline='') as f:
                rd=csv.DictReader(f); cols=rd.fieldnames; rows=list(rd)
            req(len(rows)==count and cols and set(keys)<=set(cols),n+' shape mismatch')
            req(len({tuple(r[k] for k in keys) for r in rows})==count,n+' duplicate grain')
            for c in cols:
                typ='Date' if c=='as_of_date' else 'String' if c in TEXT else 'Number (decimal)'
                nulls=0
                for r in rows:
                    v=r[c]; req(v is not None,n+' malformed row')
                    if v=='': nulls+=1; continue
                    if typ=='Date': date.fromisoformat(v)
                    elif typ=='Number (decimal)': req(Decimal(v).is_finite(),n+' nonfinite number')
                blanks+=nulls
                rule='Do not sum' if typ!='Number (decimal)' or c.endswith(('_pct','_quintal')) or c in {'year','procurement_rank','minimum_ratio','previous_year_change'} or 'stock' in c or 'norm' in c or 'change' in c else 'Sum only within matching period and nonoverlapping grain'
                fields.append(dict(data_source=n,field=c,tableau_type=typ,blank_cells=nulls,aggregation_guidance=rule))
            dest=stage/'Data'/(n+'.csv'); shutil.copyfile(p,dest); req(sha(dest)==hashes[n],n+' copy mismatch')
            manifest.append(dict(data_source=n,rows=count,grain=grain,sha256=hashes[n]))
        writecsv(stage/'field_dictionary.csv',list(fields[0]),fields); writecsv(stage/'data_source_manifest.csv',list(manifest[0]),manifest)
        (stage/'README.md').write_text('''# FCI Tableau model\n\nConnect each required CSV as a separate data source. Do not physically join all views: their grains differ and joins can multiply values. Keep dates, seasons and financial years distinct. Use source-specific filters; synchronize only validated shared fields.\n\nDashboard plan: Executive Overview (warehouse, movement, distribution, buffer summaries); Procurement & Sourcing (summary, rankings); Warehousing & Logistics (warehouse state, movement, storage history); Inventory & Buffer Risk (monthly inventory, regional snapshot, buffer adequacy); Distribution & Economic Cost (distribution state, cost trend); Data Quality (quality summary).\n\nStock snapshots are not additive over dates. Unit costs and percentages are not additive. Weighted utilization and offtake ratios are SUM(numerator)/SUM(denominator)*100 at matching grain, never AVG of state percentages. LMT means 100,000 metric tonnes. Offtake is not delivery. Partial seasons are not full-season comparisons. Blank quantities are not zeros. Geographic labels are source-specific. No missing historical months are imputed.\n\nCSV extracts only: no Tableau workbook or live connector is generated by this script.\n''',encoding='utf-8')
        req(all(sha(SRC/(n+'.csv'))==h for n,h in hashes.items()),'Input changed')
        (OUT/'Data').mkdir(exist_ok=True)
        for p in (stage/'Data').iterdir(): shutil.copyfile(p,OUT/'Data'/p.name)
        for n in ('README.md','field_dictionary.csv','data_source_manifest.csv'): shutil.copyfile(stage/n,OUT/n)
    result={'status':'TABLEAU_DATA_PREPARATION_PASS','data_sources':len(EXPECTED),'rows':sum(EXPECTED.values()),'fields_documented':len(fields),'unique_grain_checks_pass':len(EXPECTED),'copy_checksum_checks_pass':len(EXPECTED),'blank_cells_preserved':blanks,'source_sql_status':expected_status,'database_changes_made':False,'tableau_workbook_created':False}
    (REPORT/'10_tableau_data_audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8'); print(json.dumps(result,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--offline-test',action='store_true'); main(p.parse_args().offline_test)
