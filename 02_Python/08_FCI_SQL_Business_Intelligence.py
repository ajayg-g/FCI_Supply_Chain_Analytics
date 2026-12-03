"""DA02 SQL views and independent reconciliation. Only writes new views in DA02.
Run --offline-test to test query logic on reconstructed warehouse in SQLite (not MySQL).
"""
import argparse,csv,json,getpass,sqlite3,importlib.util
from pathlib import Path
from decimal import Decimal
ROOT=Path(__file__).resolve().parent
if ROOT.name.lower()=="02_python": ROOT=ROOT.parent
DB='da02_india_fci_intelligence'
VIEWS={
'vw_procurement_summary': '''SELECT marketing_season, commodity, period_status, COUNT(*) AS source_rows, COUNT(procurement_lmt) AS reported_rows, SUM(CASE WHEN procurement_lmt IS NULL THEN 1 ELSE 0 END) AS missing_rows, SUM(CASE WHEN procurement_lmt=0 THEN 1 ELSE 0 END) AS zero_rows, SUM(procurement_lmt) AS reported_procurement_lmt FROM fact_procurement GROUP BY marketing_season, commodity, period_status''',
'vw_procurement_rankings': '''SELECT marketing_season, commodity, source_geography, procurement_lmt, period_status, DENSE_RANK() OVER (PARTITION BY marketing_season, commodity ORDER BY procurement_lmt DESC) AS procurement_rank FROM fact_procurement WHERE procurement_lmt IS NOT NULL''',
'vw_warehouse_summary': '''SELECT report_month, SUM(capacity_lmt) AS capacity_lmt, SUM(stocks_held_lmt) AS stock_lmt, ROUND(100.0*SUM(stocks_held_lmt)/NULLIF(SUM(capacity_lmt),0),4) AS weighted_utilization_pct, SUM(utilization_review_flag) AS review_rows FROM fact_warehouse_storage GROUP BY report_month''',
'vw_warehouse_state': '''SELECT state_ut, report_month, capacity_tonnes, stocks_held_tonnes, capacity_minus_stock_tonnes, reported_utilization_pct, calculated_utilization_pct, utilization_review_flag, zero_capacity_flag FROM fact_warehouse_storage''',
'vw_regional_stock_snapshot': '''SELECT as_of_date, commodity, SUM(stock_lmt) AS stock_lmt, SUM(CASE WHEN official_estimate_flag=1 THEN stock_lmt ELSE 0 END) AS estimated_lmt, SUM(CASE WHEN official_estimate_flag=0 THEN stock_lmt ELSE 0 END) AS non_estimated_lmt FROM fact_regional_stock GROUP BY as_of_date, commodity''',
'vw_movement_summary': '''SELECT report_month, commodity, SUM(movement_tonnes) AS movement_tonnes FROM fact_foodgrain_movement GROUP BY report_month, commodity''',
'vw_distribution_summary': '''SELECT report_month, commodity, SUM(allocation_tonnes) AS allocation_tonnes, SUM(offtake_tonnes) AS offtake_tonnes, SUM(allocation_tonnes)-SUM(offtake_tonnes) AS net_gap_tonnes, ROUND(100.0*SUM(offtake_tonnes)/NULLIF(SUM(allocation_tonnes),0),4) AS offtake_ratio_pct, SUM(offtake_above_allocation_flag) AS review_rows FROM fact_wheat_distribution GROUP BY report_month, commodity''',
'vw_distribution_state': '''SELECT state_ut, report_month, commodity, allocation_tonnes, offtake_tonnes, allocation_minus_offtake_tonnes, offtake_to_allocation_pct, offtake_above_allocation_flag, zero_allocation_flag FROM fact_wheat_distribution''',
'vw_economic_cost_trend': '''SELECT financial_year, commodity, economic_cost_inr_per_quintal, pool_cost_inr_per_quintal, procurement_incidental_inr_per_quintal, distribution_cost_inr_per_quintal, economic_cost_inr_per_quintal-LAG(economic_cost_inr_per_quintal) OVER (PARTITION BY commodity ORDER BY financial_year) AS previous_year_change FROM fact_economic_cost''',
'vw_monthly_inventory': '''SELECT as_of_date, commodity, stock_lmt, stock_tonnes, mom_change_lmt, mom_change_pct, yoy_change_lmt, yoy_change_pct FROM fact_monthly_inventory''',
'vw_buffer_adequacy': '''SELECT as_of_date, commodity, stock_lmt, norm_lmt, stock_lmt-norm_lmt AS surplus_lmt, ROUND(100.0*stock_lmt/NULLIF(norm_lmt,0),4) AS stock_to_norm_pct, adequacy_status FROM fact_quarterly_stock_adequacy''',
'vw_buffer_summary': '''SELECT commodity, COUNT(*) AS observations, SUM(CASE WHEN stock_lmt>norm_lmt THEN 1 ELSE 0 END) AS above_norm, SUM(CASE WHEN stock_lmt=norm_lmt THEN 1 ELSE 0 END) AS at_norm, SUM(CASE WHEN stock_lmt<norm_lmt THEN 1 ELSE 0 END) AS below_norm, MIN(stock_to_norm_pct) AS minimum_ratio FROM vw_buffer_adequacy GROUP BY commodity''',
'vw_national_storage_history': '''SELECT year, capacity_lmt, stocks_held_lmt, reported_utilization_pct, calculated_utilization_pct FROM fact_national_storage_history''',
'vw_quality_summary': '''SELECT 'procurement_missing' AS observation, COUNT(*) AS row_count FROM fact_procurement WHERE procurement_lmt IS NULL UNION ALL SELECT 'procurement_zero', COUNT(*) FROM fact_procurement WHERE procurement_lmt=0 UNION ALL SELECT 'partial_season', COUNT(*) FROM fact_procurement WHERE partial_season_flag=1 UNION ALL SELECT 'estimated_stock', COUNT(*) FROM fact_regional_stock WHERE official_estimate_flag=1 UNION ALL SELECT 'warehouse_review', COUNT(*) FROM fact_warehouse_storage WHERE utilization_review_flag=1 UNION ALL SELECT 'offtake_review', COUNT(*) FROM fact_wheat_distribution WHERE offtake_above_allocation_flag=1'''
}
def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def run(offline):
    spec=importlib.util.spec_from_file_location('warehouse',Path(__file__).resolve().parent/'07_Build_FCI_MySQL.py'); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    tables,ddl,fks,hashes=mod.prepare(); eda=json.loads((ROOT/'06_Reports/05_eda_audit.json').read_text())
    if offline:
        con=sqlite3.connect(':memory:'); cur=con.cursor()
        for t,rows in tables.items():
            cols=list(rows[0]); cur.execute('CREATE TABLE '+t+' ('+','.join('"'+c+'"' for c in cols)+')'); cur.executemany('INSERT INTO '+t+' VALUES ('+','.join('?' for c in cols)+')',[tuple(float(v) if isinstance(v,Decimal) else v for v in r.values()) for r in rows])
    else:
        import mysql.connector
        host=input('MySQL host [127.0.0.1]: ').strip() or '127.0.0.1'; port=int(input('MySQL port [3306]: ').strip() or '3306'); user=input('MySQL username [root]: ').strip() or 'root'
        con=mysql.connector.connect(host=host,port=port,user=user,password=getpass.getpass('MySQL password (hidden): '),database=DB,connection_timeout=10); cur=con.cursor()
    checks=[]
    def eq(label,actual,expected,tol='0'):
        require(abs(Decimal(str(actual))-Decimal(str(expected)))<=Decimal(tol),f'{label}: {actual} != {expected}'); checks.append(label)
    def query(sql): cur.execute(sql); return cur.fetchall()
    try:
        for t,rows in tables.items(): eq(t+' row count',query('SELECT COUNT(*) FROM '+t)[0][0],len(rows))
        # Existing views are reused only if equivalent results; never replace them.
        for name,sql in VIEWS.items():
            if not offline:
                existing=query("SELECT TABLE_TYPE FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='"+name+"'")
                require(not existing or existing[0][0]=='VIEW','Name collision '+name)
                if existing: continue
            cur.execute('CREATE VIEW '+name+' AS '+sql)
        a=query('SELECT capacity_lmt,stock_lmt,weighted_utilization_pct FROM vw_warehouse_summary')[0]
        for v,k in zip(a,['warehouse_capacity_lmt','warehouse_stock_lmt','warehouse_weighted_utilization_pct']): eq(k,v,eda[k],'0.0001')
        eq('movement',query('SELECT SUM(movement_tonnes) FROM vw_movement_summary')[0][0],eda['movement_total_tonnes'])
        a=query('SELECT allocation_tonnes,offtake_tonnes,offtake_ratio_pct FROM vw_distribution_summary')[0]
        for v,k in zip(a,['wheat_allocation_tonnes','wheat_offtake_tonnes','wheat_offtake_to_allocation_pct']): eq(k,v,eda[k],'0.0001')
        eq('procurement blanks',query('SELECT SUM(missing_rows) FROM vw_procurement_summary')[0][0],127); eq('procurement zeros',query('SELECT SUM(zero_rows) FROM vw_procurement_summary')[0][0],25)
        expected={r['commodity']:r for r in eda['quarterly_adequacy']}
        for c,n,a,b,d,m in query('SELECT * FROM vw_buffer_summary'):
            for label,v,k in [('observations',n,'quarter_opening_observations'),('above',a,'above_norm'),('at',b,'at_norm'),('below',d,'below_norm'),('minimum',m,'minimum_stock_to_norm_pct')]: eq(c+' '+label,v,expected[c][k],'0.0001')
        for name,n in [('procurement_missing',127),('procurement_zero',25),('partial_season',75),('estimated_stock',8),('warehouse_review',4),('offtake_review',8)]: eq(name,dict(query('SELECT * FROM vw_quality_summary'))[name],n)
        out=ROOT/'06_Reports'/'SQL_BI'; out.mkdir(parents=True,exist_ok=True)
        counts={}
        for name,sql in VIEWS.items():
            rows=query('SELECT * FROM '+name); cols=[d[0] for d in cur.description]
            # Check persistent view against direct query, including duplicate multiplicity.
            direct=query(sql); require(sorted(map(str,rows))==sorted(map(str,direct)),'View mismatch '+name)
            counts[name]=len(rows)
            with (out/(name+'.csv')).open('w',newline='',encoding='utf-8-sig') as f: w=csv.writer(f); w.writerow(cols); w.writerows(rows)
        require(all(mod.sha(mod.DATA/(t+'.csv'))==h for t,h in hashes.items()),'Processed files changed')
        sql_dir=ROOT/'03_SQL'; sql_dir.mkdir(exist_ok=True)
        (sql_dir/'08_business_views.sql').write_text('USE `'+DB+'`;\n\n'+';\n\n'.join('CREATE VIEW '+n+' AS '+s for n,s in VIEWS.items())+';\n',encoding='utf-8')
        (sql_dir/'08_business_queries.sql').write_text('USE `'+DB+'`;\n\n'+';\n\n'.join('SELECT * FROM '+n for n in VIEWS)+';\n',encoding='utf-8')
        result={'status':'OFFLINE_SQL_LOGIC_PASS' if offline else 'MYSQL_SQL_BI_PASS','views':len(VIEWS),'reconciliation_checks_pass':len(checks),'view_rows':counts,'processed_unchanged':True,'limitations':['Stock snapshots are not additive over time.','Offtake is not delivery performance.','Reported procurement sums exclude missing quantities.','Economic costs are unit costs, not total spending.']}
        (ROOT/'06_Reports'/'08_sql_bi_audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8'); print(json.dumps(result,indent=2))
    finally: cur.close(); con.close()
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--offline-test',action='store_true'); run(p.parse_args().offline_test)
