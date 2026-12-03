"""Read-only FCI cross-platform reconciliation. Writes one JSON audit; no data edits.
Run from 02_Python. --offline-preflight skips live MySQL and Hyper queries and is NOT final verification.
"""
import argparse, csv, getpass, hashlib, json, tempfile, zipfile
from collections import Counter
from datetime import datetime, date
from decimal import Decimal
from pathlib import Path
import xml.etree.ElementTree as ET
ROOT = Path(__file__).resolve().parent
if ROOT.name.lower() == '02_python': ROOT = ROOT.parent
TABLEAU = 'FCI_Supply_Chain_Intelligence_Insights_Repaired.twbx'
EXCEL = 'FCI_Supply_Chain_Operational_Intelligence.xlsx'
DB = 'da02_india_fci_intelligence'
TEXT = {'marketing_season','commodity','period_status','source_geography','state_ut','report_month','as_of_date','financial_year','adequacy_status','observation'}
NS={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
MANIFEST = {'vw_procurement_summary': {'sheet': 'Procurement', 'header_row': 5, 'rows': 12, 'columns': ['marketing_season', 'commodity', 'period_status', 'source_rows', 'reported_rows', 'missing_rows', 'zero_rows', 'reported_procurement_lmt']}, 'vw_procurement_rankings': {'sheet': 'Sourcing Rankings', 'header_row': 5, 'rows': 173, 'columns': ['marketing_season', 'commodity', 'source_geography', 'procurement_lmt', 'period_status', 'procurement_rank']}, 'vw_warehouse_state': {'sheet': 'Warehousing', 'header_row': 5, 'rows': 36, 'columns': ['state_ut', 'report_month', 'capacity_tonnes', 'stocks_held_tonnes', 'capacity_minus_stock_tonnes', 'reported_utilization_pct', 'calculated_utilization_pct', 'utilization_review_flag', 'zero_capacity_flag']}, 'vw_warehouse_summary': {'sheet': 'Warehousing', 'header_row': 45, 'rows': 1, 'columns': ['report_month', 'capacity_lmt', 'stock_lmt', 'weighted_utilization_pct', 'review_rows']}, 'vw_regional_stock_snapshot': {'sheet': 'Regional Inventory', 'header_row': 5, 'rows': 4, 'columns': ['as_of_date', 'commodity', 'stock_lmt', 'estimated_lmt', 'non_estimated_lmt']}, 'vw_movement_summary': {'sheet': 'Transportation', 'header_row': 5, 'rows': 2, 'columns': ['report_month', 'commodity', 'movement_tonnes']}, 'vw_distribution_state': {'sheet': 'Distribution', 'header_row': 5, 'rows': 36, 'columns': ['state_ut', 'report_month', 'commodity', 'allocation_tonnes', 'offtake_tonnes', 'allocation_minus_offtake_tonnes', 'offtake_to_allocation_pct', 'offtake_above_allocation_flag', 'zero_allocation_flag']}, 'vw_distribution_summary': {'sheet': 'Distribution', 'header_row': 45, 'rows': 1, 'columns': ['report_month', 'commodity', 'allocation_tonnes', 'offtake_tonnes', 'net_gap_tonnes', 'offtake_ratio_pct', 'review_rows']}, 'vw_economic_cost_trend': {'sheet': 'Economic Costs', 'header_row': 5, 'rows': 10, 'columns': ['financial_year', 'commodity', 'economic_cost_inr_per_quintal', 'pool_cost_inr_per_quintal', 'procurement_incidental_inr_per_quintal', 'distribution_cost_inr_per_quintal', 'previous_year_change']}, 'vw_monthly_inventory': {'sheet': 'Inventory Trends', 'header_row': 5, 'rows': 111, 'columns': ['as_of_date', 'commodity', 'stock_lmt', 'stock_tonnes', 'mom_change_lmt', 'mom_change_pct', 'yoy_change_lmt', 'yoy_change_pct']}, 'vw_buffer_adequacy': {'sheet': 'Buffer Stock Risk', 'header_row': 5, 'rows': 26, 'columns': ['as_of_date', 'commodity', 'stock_lmt', 'norm_lmt', 'surplus_lmt', 'stock_to_norm_pct', 'adequacy_status']}, 'vw_buffer_summary': {'sheet': 'Buffer Stock Risk', 'header_row': 35, 'rows': 2, 'columns': ['commodity', 'observations', 'above_norm', 'at_norm', 'below_norm', 'minimum_ratio']}, 'vw_national_storage_history': {'sheet': 'Historical Storage', 'header_row': 5, 'rows': 7, 'columns': ['year', 'capacity_lmt', 'stocks_held_lmt', 'reported_utilization_pct', 'calculated_utilization_pct']}, 'vw_quality_summary': {'sheet': 'Data Quality', 'header_row': 5, 'rows': 6, 'columns': ['observation', 'row_count']}}
EXPECTED = {k:v['rows'] for k,v in MANIFEST.items()}

def require(ok, message):
    if not ok: raise RuntimeError(message)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def csvread(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.reader(f); return next(reader),list(reader)
def norm(col,v):
    if v is None or v=='': return ('null','')
    if col in TEXT:
        if isinstance(v,datetime): v=v.date()
        if col=='as_of_date': return ('text',str(v)[:10])
        return ('text',str(v))
    n=Decimal(str(v)); require(n.is_finite(),f'Nonfinite number in {col}')
    return ('num',n.quantize(Decimal('0.000001')))
def rows_as_counter(headers,rows):
    out=Counter()
    for row in rows:
        require(len(row)==len(headers),'Unexpected row width')
        out[tuple(norm(c,v) for c,v in zip(headers,row))]+=1
    return out
def compare(name,headers,expected,actual):
    a,b=rows_as_counter(headers,expected),rows_as_counter(headers,actual)
    require(a==b,f'{name}: row values differ; missing={sum((a-b).values())}, extra={sum((b-a).values())}')
def colname(i):
    s=''; i+=1
    while i: i,r=divmod(i-1,26); s=chr(65+r)+s
    return s

def check_excel(path, data):
    import posixpath
    with zipfile.ZipFile(path) as z:
        require(z.testzip() is None,'Excel archive corrupt')
        book=ET.fromstring(z.read('xl/workbook.xml'))
        relationships=ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
        targets={x.get('Id'):x.get('Target') for x in relationships}
        names={s.get('name'):targets[s.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')] for s in book.findall('x:sheets/x:sheet',NS)}
        require(len(names)==14,'Expected 14 Excel worksheets')
        shared=[]
        if 'xl/sharedStrings.xml' in z.namelist():
            shared=[''.join(t.text or '' for t in s.findall('.//x:t',NS)) for s in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('x:si',NS)]
        def cells(sheet):
            target=names[sheet]; target=target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join('xl',target))
            doc=ET.fromstring(z.read(target)); out={}
            for c in doc.findall('.//x:c',NS):
                v=c.findtext('x:v',namespaces=NS)
                if c.get('t')=='s' and v is not None: v=shared[int(v)]
                if c.get('t')=='inlineStr': v=''.join(t.text or '' for t in c.findall('.//x:t',NS))
                out[c.get('r')]=v
            return out
        checked=0
        for n,m in MANIFEST.items():
            headers,rows=data[n]; values=cells(m['sheet']); start=m['header_row']
            require([values.get(f'{colname(i)}{start}') for i in range(len(headers))]==headers,n+' Excel header mismatch')
            actual=[[values.get(f'{colname(i)}{j}') for i in range(len(headers))] for j in range(start+1,start+1+len(rows))]
            compare(n+' Excel',headers,rows,actual); checked+=len(rows)*len(headers)
        ex=cells('Executive Summary')
        # Compute expected executive values from the reconciled view exports.
        def records(name):
            h, rows = data[name]
            return [dict(zip(h, row)) for row in rows]
        wh=records('vw_warehouse_summary')[0]
        dist=records('vw_distribution_summary')[0]
        expected={5:wh['capacity_lmt'],6:wh['stock_lmt'],7:wh['weighted_utilization_pct'],8:sum(Decimal(r['movement_tonnes']) for r in records('vw_movement_summary')),9:dist['allocation_tonnes'],10:dist['offtake_tonnes'],11:dist['offtake_ratio_pct'],12:dist['net_gap_tonnes'],13:sum(Decimal(r['above_norm']) for r in records('vw_buffer_summary'))}
        for r,v in expected.items(): require(abs(Decimal(ex[f'B{r}'])-Decimal(v))<=Decimal('0.0001'),f'Executive cached KPI B{r} mismatch')
    return checked,len(expected)

def main(offline=False):
    reports=ROOT/'06_Reports'; tableau=ROOT/'05_Tableau'; sql=reports/'SQL_BI'
    path=tableau/TABLEAU; excel=ROOT/'04_Excel'/EXCEL
    audit=json.loads((reports/'08_sql_bi_audit.json').read_text(encoding='utf-8'))
    allowed={'MYSQL_SQL_BI_PASS','OFFLINE_SQL_LOGIC_PASS'} if offline else {'MYSQL_SQL_BI_PASS'}
    require(audit['status'] in allowed and audit['view_rows']==EXPECTED and audit['reconciliation_checks_pass']==39,'Previous SQL audit not passed')
    manifest={r['data_source']:r for r in csv.DictReader((tableau/'data_source_manifest.csv').open(encoding='utf-8-sig',newline=''))}
    require(set(manifest)==set(EXPECTED),'Unexpected Tableau manifest')
    files=[path,excel]; data={}; blanks=0
    for n,count in EXPECTED.items():
        p=sql/(n+'.csv'); q=tableau/'Data'/(n+'.csv'); files.extend((p,q))
        headers,rows=csvread(p); require(headers==MANIFEST[n]['columns'] and len(rows)==count,n+' SQL shape mismatch')
        require(sha(p)==sha(q)==manifest[n]['sha256'] and int(manifest[n]['rows'])==count,n+' CSV hash mismatch')
        blanks+=sum(v=='' for row in rows for v in row); data[n]=(headers,rows)
    before={p:sha(p) for p in files}
    cells,kpis=check_excel(excel,data)
    hyper_count=hyper_rows=live_count=live_rows=0
    with zipfile.ZipFile(path) as z:
        require(z.testzip() is None,'Tableau archive corrupt')
        twbs=[n for n in z.namelist() if n.lower().endswith('.twb')]; require(len(twbs)==1,'Expected a single workbook')
        root=ET.fromstring(z.read(twbs[0])); sources=root.findall('./datasources/datasource')
        require(len(sources)==14,'Expected 14 Tableau data sources')
        require(len(root.findall('./worksheets/worksheet'))==26 and len(root.findall('./dashboards/dashboard'))==6,'Workbook count mismatch')
        require(len(list(root.iter('customized-tooltip')))==22,'Expected 22 custom tooltip definitions')
        require(len(list(root.iter('reference-line')))==2,'Expected 2 reference lines')
        mappings={}
        for ds in sources:
            ext=ds.find('extract'); require(ext is not None and ext.get('enabled')=='true','Extract not enabled')
            con=ext.find('connection'); require(con is not None and con.get('class')=='hyper','Missing Hyper connection')
            arc=con.get('dbname'); require(arc in z.namelist(),'Missing packaged extract: '+str(arc))
            name=Path(arc).stem; require(name not in mappings,'Duplicate extract name'); mappings[name]=arc
        require(set(mappings)==set(EXPECTED),'Unexpected extract names')
        require(set(mappings.values())=={n for n in z.namelist() if n.endswith('.hyper')},'Unexpected extra extracts')
        if not offline:
            from tableauhyperapi import HyperProcess, Connection, Telemetry, CreateMode
            with tempfile.TemporaryDirectory() as tmp, HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as hp:
                for n,arc in mappings.items():
                    p=Path(tmp)/(n+'.hyper'); p.write_bytes(z.read(arc))
                    headers,rows=data[n]
                    query='SELECT '+', '.join('"'+c.replace('"','""')+'"' for c in headers)+' FROM "Extract"."Extract"'
                    with Connection(hp.endpoint,str(p),CreateMode.NONE) as hc: actual=hc.execute_list_query(query)
                    compare(n+' Hyper',headers,rows,actual); hyper_count+=1; hyper_rows+=len(actual)
    if not offline:
        import mysql.connector
        host=input('MySQL host [127.0.0.1]: ').strip() or '127.0.0.1'
        port=int(input('MySQL port [3306]: ').strip() or '3306')
        user=input('MySQL username [root]: ').strip() or 'root'
        conn=mysql.connector.connect(host=host,port=port,user=user,password=getpass.getpass('MySQL password (hidden): '),database=DB,connection_timeout=10)
        cur=conn.cursor()
        try:
            conn.start_transaction(readonly=True)
            for n,(headers,rows) in data.items():
                cur.execute('SELECT '+', '.join('`'+c+'`' for c in headers)+' FROM `'+n+'`')
                require([d[0] for d in cur.description]==headers,n+' MySQL headers mismatch')
                actual=cur.fetchall(); compare(n+' live MySQL',headers,rows,actual); live_count+=1; live_rows+=len(actual)
        finally:
            conn.rollback(); cur.close(); conn.close()
    require(all(sha(p)==h for p,h in before.items()),'Input file modified')
    result={'status':'OFFLINE_PREFLIGHT_PASS_NOT_FINAL' if offline else 'CROSS_PLATFORM_DATA_RECONCILIATION_PASS','sql_csv_views':len(data),'sql_csv_rows':sum(len(r) for h,r in data.values()),'live_mysql_views_verified':live_count,'live_mysql_rows_verified':live_rows,'excel_cells_verified':cells,'excel_cached_kpis_verified':kpis,'tableau_extracts_verified':hyper_count,'tableau_extract_rows_verified':hyper_rows,'tableau_dashboards_defined':6,'tableau_worksheets_defined':26,'custom_tooltip_definitions':22,'reference_line_definitions':2,'blank_csv_cells':blanks,'numeric_comparison_decimal_places':6,'input_files_unchanged':True,'database_changes_made':False,'tableau_interaction_tested':False,'workbook_sha256':sha(path)}
    if not offline:
        (reports/'24_cross_platform_audit.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--offline-preflight',action='store_true'); main(p.parse_args().offline_preflight)
