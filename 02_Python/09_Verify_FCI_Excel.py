"""Verify delivered workbook against the user's MySQL CSV exports; no database changes."""
import csv, json, shutil, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
from decimal import Decimal
SCRIPT_DIR=Path(__file__).resolve().parent
ROOT=SCRIPT_DIR.parent if SCRIPT_DIR.name.lower()=="02_python" else SCRIPT_DIR
NAME='FCI_Supply_Chain_Operational_Intelligence.xlsx'
MANIFEST=json.loads(r''' {"vw_procurement_summary": {"sheet": "Procurement", "header_row": 5, "rows": 12, "columns": ["marketing_season", "commodity", "period_status", "source_rows", "reported_rows", "missing_rows", "zero_rows", "reported_procurement_lmt"]}, "vw_procurement_rankings": {"sheet": "Sourcing Rankings", "header_row": 5, "rows": 173, "columns": ["marketing_season", "commodity", "source_geography", "procurement_lmt", "period_status", "procurement_rank"]}, "vw_warehouse_state": {"sheet": "Warehousing", "header_row": 5, "rows": 36, "columns": ["state_ut", "report_month", "capacity_tonnes", "stocks_held_tonnes", "capacity_minus_stock_tonnes", "reported_utilization_pct", "calculated_utilization_pct", "utilization_review_flag", "zero_capacity_flag"]}, "vw_warehouse_summary": {"sheet": "Warehousing", "header_row": 45, "rows": 1, "columns": ["report_month", "capacity_lmt", "stock_lmt", "weighted_utilization_pct", "review_rows"]}, "vw_regional_stock_snapshot": {"sheet": "Regional Inventory", "header_row": 5, "rows": 4, "columns": ["as_of_date", "commodity", "stock_lmt", "estimated_lmt", "non_estimated_lmt"]}, "vw_movement_summary": {"sheet": "Transportation", "header_row": 5, "rows": 2, "columns": ["report_month", "commodity", "movement_tonnes"]}, "vw_distribution_state": {"sheet": "Distribution", "header_row": 5, "rows": 36, "columns": ["state_ut", "report_month", "commodity", "allocation_tonnes", "offtake_tonnes", "allocation_minus_offtake_tonnes", "offtake_to_allocation_pct", "offtake_above_allocation_flag", "zero_allocation_flag"]}, "vw_distribution_summary": {"sheet": "Distribution", "header_row": 45, "rows": 1, "columns": ["report_month", "commodity", "allocation_tonnes", "offtake_tonnes", "net_gap_tonnes", "offtake_ratio_pct", "review_rows"]}, "vw_economic_cost_trend": {"sheet": "Economic Costs", "header_row": 5, "rows": 10, "columns": ["financial_year", "commodity", "economic_cost_inr_per_quintal", "pool_cost_inr_per_quintal", "procurement_incidental_inr_per_quintal", "distribution_cost_inr_per_quintal", "previous_year_change"]}, "vw_monthly_inventory": {"sheet": "Inventory Trends", "header_row": 5, "rows": 111, "columns": ["as_of_date", "commodity", "stock_lmt", "stock_tonnes", "mom_change_lmt", "mom_change_pct", "yoy_change_lmt", "yoy_change_pct"]}, "vw_buffer_adequacy": {"sheet": "Buffer Stock Risk", "header_row": 5, "rows": 26, "columns": ["as_of_date", "commodity", "stock_lmt", "norm_lmt", "surplus_lmt", "stock_to_norm_pct", "adequacy_status"]}, "vw_buffer_summary": {"sheet": "Buffer Stock Risk", "header_row": 35, "rows": 2, "columns": ["commodity", "observations", "above_norm", "at_norm", "below_norm", "minimum_ratio"]}, "vw_national_storage_history": {"sheet": "Historical Storage", "header_row": 5, "rows": 7, "columns": ["year", "capacity_lmt", "stocks_held_lmt", "reported_utilization_pct", "calculated_utilization_pct"]}, "vw_quality_summary": {"sheet": "Data Quality", "header_row": 5, "rows": 6, "columns": ["observation", "row_count"]}} ''')
TEXT={'marketing_season','commodity','period_status','source_geography','state_ut','report_month','as_of_date','financial_year','adequacy_status','observation'}
NS={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def canonical(k,v):
    if v is None or v=='': return ('blank','')
    if k in TEXT: return ('text',str(v))
    return ('num',str(Decimal(str(v)).quantize(Decimal('0.000001')).normalize()))
def col(i):
    s=''; i+=1
    while i: i,r=divmod(i-1,26); s=chr(65+r)+s
    return s
def main():
    audit=json.loads((ROOT/'06_Reports/08_sql_bi_audit.json').read_text(encoding='utf-8'))
    require(audit['status'] in ('MYSQL_SQL_BI_PASS','OFFLINE_SQL_LOGIC_PASS') and audit['reconciliation_checks_pass']==39,'SQL validation not passed')
    target=ROOT/'04_Excel'/NAME; source=ROOT/NAME if (ROOT/NAME).exists() else target
    require(source.exists(),'Place the downloaded workbook in 04_Excel or the project root')
    counts={}; cells_checked=0
    with zipfile.ZipFile(source) as z:
        require(z.testzip() is None,'Corrupted workbook')
        book=ET.fromstring(z.read('xl/workbook.xml')); sheets=book.findall('x:sheets/x:sheet',NS)
        names={s.attrib['name']:i+1 for i,s in enumerate(sheets)}
        require(len(names)==14,'Expected 14 worksheets')
        shared=[]
        if 'xl/sharedStrings.xml' in z.namelist():
            shared=[''.join(t.text or '' for t in si.findall('.//x:t',NS)) for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('x:si',NS)]
        def cells(sheet):
            doc=ET.fromstring(z.read(f'xl/worksheets/sheet{names[sheet]}.xml'))
            out={}
            for c in doc.findall('.//x:c',NS):
                v=c.find('x:v',NS); text=v.text if v is not None else None
                if c.get('t')=='s' and text is not None: text=shared[int(text)]
                if c.get('t')=='inlineStr': text=''.join(t.text or '' for t in c.findall('.//x:t',NS))
                out[c.attrib['r']]=text
            return out
        for view,meta in MANIFEST.items():
            data=cells(meta['sheet']); start=meta['header_row']; headers=meta['columns']; n=meta['rows']
            with (ROOT/'06_Reports/SQL_BI'/(view+'.csv')).open(encoding='utf-8-sig',newline='') as f:
                rd=csv.DictReader(f); require(rd.fieldnames==headers,'CSV headers differ '+view); local=list(rd)
            require(len(local)==n==audit['view_rows'][view],'Row count differs '+view)
            require([data.get(f'{col(i)}{start}') for i in range(len(headers))]==headers,'Excel headers differ '+view)
            expected=sorted(tuple(canonical(k,r[k]) for k in headers) for r in local)
            actual=sorted(tuple(canonical(k,data.get(f'{col(i)}{j}')) for i,k in enumerate(headers)) for j in range(start+1,start+n+1))
            require(actual==expected,'Excel data differs from SQL export: '+view)
            counts[view]=n; cells_checked+=n*len(headers)
        ex=cells('Executive Summary')
        def records(name):
            with (ROOT/'06_Reports/SQL_BI'/(name+'.csv')).open(encoding='utf-8-sig',newline='') as f:
                return list(csv.DictReader(f))
        wh=records('vw_warehouse_summary')[0]
        dist=records('vw_distribution_summary')[0]
        expected_values={5:wh['capacity_lmt'],6:wh['stock_lmt'],7:wh['weighted_utilization_pct'],8:sum(Decimal(r['movement_tonnes']) for r in records('vw_movement_summary')),9:dist['allocation_tonnes'],10:dist['offtake_tonnes'],11:dist['offtake_ratio_pct'],12:dist['net_gap_tonnes'],13:sum(Decimal(r['above_norm']) for r in records('vw_buffer_summary'))}
        for row,expected in expected_values.items():
            require(abs(Decimal(ex[f'B{row}'])-Decimal(expected))<=Decimal('0.0001'),'Cached KPI differs B'+str(row))
    target.parent.mkdir(exist_ok=True)
    if source!=target: shutil.copy2(source,target)
    result={'status':'EXCEL_REPORT_VERIFICATION_PASS','worksheets':14,'sql_views_reconciled':len(counts),'sql_rows_reconciled':sum(counts.values()),'data_cells_reconciled':cells_checked,'executive_kpis_verified':9,'workbook':str(target.relative_to(ROOT)),'source_sql_status':audit['status'],'database_changes_made':False}
    (ROOT/'06_Reports/09_excel_verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8'); print(json.dumps(result,indent=2))
if __name__=='__main__':main()
