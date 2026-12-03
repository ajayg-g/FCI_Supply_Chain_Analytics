"""DA-02: typed MySQL 8 warehouse. Run --dry-run to validate without connecting.
Never modifies other schemas or overwrites an existing target. DDL is nontransactional.
"""
import csv, json, hashlib, argparse, getpass, re
from pathlib import Path
from datetime import date
from decimal import Decimal
from collections import Counter
ROOT=Path(__file__).resolve().parent
if ROOT.name.lower()=="02_python": ROOT=ROOT.parent
DB='da02_india_fci_intelligence'
DATA=ROOT/'01_Data'/'Processed'; REPORT=ROOT/'06_Reports'
MAP={'procurement_seasons':('fact_procurement',300),'storage_nov_2025':('fact_warehouse_storage',36),'central_pool_stock':('fact_regional_stock',120),'central_pool_stock_sep_2026':('fact_regional_stock',120),'movement_nov_2025':('fact_foodgrain_movement',48),'nfsa_wheat_offtake_dec_2025':('fact_wheat_distribution',36),'economic_cost_history':('fact_economic_cost',10),'rbi_fci_march_national':('fact_national_storage_history',7),'national_opening_stock_history':('fact_monthly_inventory',111),'central_pool_stocking_norms':('ref_stocking_norms',8),'derived_quarterly_stock_adequacy':('fact_quarterly_stock_adequacy',26)}
DERIVED='fact_quarterly_stock_adequacy'
def require(ok,msg):
    if not ok: raise ValueError(msg)
def q(s):
    require(re.fullmatch(r'[a-z][a-z0-9_]*',s) is not None,'Invalid identifier '+s); return '`'+s+'`'
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def typ(c):
    if c.endswith('_record_id') or c in ('record_id','source_sha256'): return 'CHAR(64)'
    if c=='as_of_date': return 'DATE'
    if c.endswith('_flag') or c in ('day_of_month','quarter_start_month','report_month_number','report_quarter','snapshot_month','snapshot_quarter'): return 'TINYINT UNSIGNED'
    if c=='year' or (c.endswith('_year') and c!='financial_year'): return 'SMALLINT UNSIGNED'
    if c.endswith(('_lmt','_tonnes','_pct','_pp','_quintal','_tonne')): return 'DECIMAL(24,6)'
    if c=='source_url': return 'VARCHAR(2048)'
    if c=='comparison_basis': return 'VARCHAR(512)'
    return 'VARCHAR(160)'
def cast(c,v):
    if v=='': return None
    t=typ(c)
    if t=='DATE': return date.fromisoformat(v)
    if t.startswith(('TINYINT','SMALLINT')): return int(v)
    if t.startswith('DECIMAL'):
        d=Decimal(v); require(d.is_finite() and d==d.quantize(Decimal('0.000001')) and abs(d)<10**18,'Decimal precision loss '+c); return d
    require(len(v)<=int(re.search(r'\((\d+)\)',t)[1]),'Text too long '+c); return v

def prepare():
    prep=json.loads((REPORT/'04_data_preparation_audit.json').read_text(encoding='utf-8')); eda=json.loads((REPORT/'05_eda_audit.json').read_text(encoding='utf-8'))
    require(prep['status']=='DATA_PREPARATION_PASS' and eda['status']=='EDA_PASS','Run prior stages first')
    hashes={r['table']:r['sha256'] for r in read(REPORT/'04_prepared_table_manifest.csv')}; hashes['derived_quarterly_stock_adequacy']=prep['derived_table_sha256']; require(set(hashes)==set(MAP),'Unexpected source manifest')
    tables={}; dims={'dim_commodity':{},'dim_geography':{},'dim_period':{},'dim_source':{}}
    def add_dim(t,key,attrs):
        ident=hashlib.sha256(json.dumps(key,ensure_ascii=False,separators=(',',':')).encode()).hexdigest(); row={'dimension_id':ident,**attrs}; require(ident not in dims[t] or dims[t][ident]==row,'Conflicting dimension '+t); dims[t][ident]=row; return ident
    for src,(t,n) in MAP.items():
        p=DATA/(src+'.csv'); require(sha(p)==hashes[src],'Checksum mismatch '+src); rows=read(p); require(len(rows)==n,'Row count mismatch '+src)
        for raw in rows:
            r={c:cast(c,v) for c,v in raw.items()}; c=r.get('commodity'); g=r.get('geography_type','national'); name=r.get('state_ut') or r.get('source_geography') or 'India';
            r['commodity_id']=add_dim('dim_commodity',c,{'commodity':c}) if c else None
            r['geography_id']=add_dim('dim_geography',[g,name],{'geography_type':g,'geography_name':name})
            period=next(((k,str(r[k])) for k in ('as_of_date','report_month','marketing_season','financial_year','year') if r.get(k) is not None),None)
            if period is None: period=('policy_quarter',str(r['quarter_start_month'])+' / '+str(r['effective_from_month']))
            r['period_id']=add_dim('dim_period',period,{'period_type':period[0],'period_label':period[1]})
            if t!=DERIVED:
                r['source_id']=add_dim('dim_source',src,{'source_table':src,'source_url':r['source_url'],'source_page':r['source_page'],'source_sha256':r['source_sha256']})
            else: r['record_id']=hashlib.sha256((str(r['as_of_date'])+'|'+c).encode()).hexdigest()
            tables.setdefault(t,[]).append(r)
    tables={**{k:list(v.values()) for k,v in dims.items()},**tables}
    require(sum(len(v) for k,v in tables.items() if not k.startswith('dim_'))==822,'Fact count mismatch')
    ddl=[]; fks=[]
    for t,rows in tables.items():
        cols=list(rows[0]); require(all(set(r)==set(cols) for r in rows),'Column mismatch '+t); pk='dimension_id' if t.startswith('dim_') else 'record_id'; require(len({r[pk] for r in rows})==len(rows),'Duplicate PK '+t)
        defs=[]
        for c in cols:
            ct='CHAR(64)' if c.endswith('_id') else typ(c); nullable=any(r[c] is None for r in rows); defs.append(q(c)+' '+ct+(' NULL' if nullable else ' NOT NULL'))
        defs.append('PRIMARY KEY ('+q(pk)+')')
        if not t.startswith('dim_'):
            for c,dt in [('commodity_id','dim_commodity'),('geography_id','dim_geography'),('period_id','dim_period'),('source_id','dim_source'),('stock_record_id','fact_monthly_inventory'),('norm_record_id','ref_stocking_norms')]:
                if c in cols:
                    target='dimension_id' if dt.startswith('dim_') else 'record_id'; allowed={r[target] for r in tables[dt]}; require(all(r[c] is None or r[c] in allowed for r in rows),'Orphan '+t+'.'+c); defs.append('FOREIGN KEY ('+q(c)+') REFERENCES '+q(dt)+' ('+q(target)+')'); fks.append((t,c,dt,target))
        ddl.append('CREATE TABLE '+q(t)+' (\n  '+',\n  '.join(defs)+'\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin')
    require(Counter(r['quantity_status'] for r in tables['fact_procurement'])=={'source_blank':127,'reported_zero':25,'reported_nonzero':148},'Procurement status mismatch')
    return tables,ddl,fks,hashes

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--dry-run',action='store_true'); args=parser.parse_args(); tables,ddl,fks,hashes=prepare(); counts={t:len(r) for t,r in tables.items()}
    result={'status':'MYSQL_SCHEMA_PREFLIGHT_PASS','target_database':DB,'analytical_rows':822,'table_counts':counts,'foreign_keys':len(fks),'processed_checksums_pass':len(hashes)}
    sql_dir=ROOT/'03_SQL'; sql_dir.mkdir(exist_ok=True); (sql_dir/'07_warehouse_schema.sql').write_text('CREATE DATABASE '+q(DB)+' CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;\nUSE '+q(DB)+';\n'+';\n\n'.join(ddl)+';\n',encoding='utf-8')
    if args.dry_run: print(json.dumps(result,indent=2)); return
    import mysql.connector
    host=input('MySQL host [127.0.0.1]: ').strip() or '127.0.0.1'; port=int(input('MySQL port [3306]: ').strip() or '3306'); user=input('MySQL username [root]: ').strip() or 'root'; password=getpass.getpass('MySQL password (hidden): ')
    conn=mysql.connector.connect(host=host,port=port,user=user,password=password,connection_timeout=10,autocommit=False); del password
    cur=conn.cursor(); created=False
    try:
        cur.execute('SELECT SCHEMA_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=%s',(DB,)); require(cur.fetchone() is None,'Target already exists; stopping without changes. Do not drop it blindly.')
        cur.execute('CREATE DATABASE '+q(DB)+' CHARACTER SET utf8mb4 COLLATE utf8mb4_bin'); created=True; cur.execute('USE '+q(DB))
        for stmt in ddl: cur.execute(stmt)
        conn.start_transaction()
        for t,rows in tables.items():
            cols=list(rows[0]); cur.executemany('INSERT INTO '+q(t)+' ('+','.join(map(q,cols))+') VALUES ('+','.join(['%s']*len(cols))+')',[tuple(r[c] for c in cols) for r in rows])
        for t,rows in tables.items():
            cols=list(rows[0]); pk='dimension_id' if t.startswith('dim_') else 'record_id'; cur.execute('SELECT '+','.join(map(q,cols))+' FROM '+q(t)); actual={r[cols.index(pk)]:r for r in cur.fetchall()}; expected={r[pk]:tuple(r[c] for c in cols) for r in rows}; require(actual==expected,'Full value reconciliation failed '+t)
        cur.execute('SELECT COUNT(*) FROM fact_procurement WHERE procurement_lmt IS NULL'); require(cur.fetchone()[0]==127,'NULL count mismatch')
        cur.execute('SELECT COUNT(*) FROM fact_procurement WHERE procurement_lmt=0'); require(cur.fetchone()[0]==25,'Zero count mismatch')
        require(all(sha(DATA/(t+'.csv'))==h for t,h in hashes.items()),'Processed files changed'); conn.commit(); result.update(status='MYSQL_WAREHOUSE_LOAD_PASS',reconciled_tables=len(tables),procurement_nulls=127,procurement_zeros=25,processed_unchanged=True)
        (REPORT/'07_mysql_load_audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8'); print(json.dumps(result,indent=2))
    except Exception:
        conn.rollback()
        if created: print('Target schema was created. MySQL DDL persists after rollback; inspect target before retrying. No automatic DROP performed.')
        raise
    finally: cur.close(); conn.close()
if __name__=='__main__': main()
