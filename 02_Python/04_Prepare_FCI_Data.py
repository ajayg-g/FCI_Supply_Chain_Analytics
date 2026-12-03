"""DA-02 Step 4: deterministic preparation, Python 3.10+, stdlib only.
Keep source fields unchanged. Derived metrics are not new observed records.
"""
from pathlib import Path
from decimal import Decimal as D, ROUND_HALF_UP
from datetime import date
from collections import Counter
import csv, json, hashlib, io, subprocess, sys

ROOT=Path(__file__).resolve().parent
if ROOT.name.lower()=="02_python": ROOT=ROOT.parent
RAW=ROOT/'01_Data'/'Source_Extracts'
OUT=ROOT/'01_Data'/'Processed'
REPORT=ROOT/'06_Reports'
SPECIAL={'NEF','NEF (Tripura)','Stock in Transit','Wheat lying in mandies'}

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def fmt(v): return '' if v is None else format(v,'f')
def num(v): return D(v) if v!='' else None
def ratio(a,b): return (a/b*100).quantize(D('.0001'), rounding=ROUND_HALF_UP) if a is not None and b not in (None,0) else None
def diff(a,b): return a-b if a is not None and b is not None else None
def require(ok,msg):
    if not ok: raise ValueError(msg)
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
def write(p,rows):
    require(bool(rows),f'Empty output: {p.name}')
    fields=list(rows[0]); require(all(set(r)==set(fields) for r in rows),f'Inconsistent schema: {p.name}')
    buf=io.StringIO(newline=''); w=csv.DictWriter(buf,fieldnames=fields,lineterminator='\n'); w.writeheader(); w.writerows(rows)
    p.parent.mkdir(parents=True,exist_ok=True); temp=p.with_suffix(p.suffix+'.tmp'); temp.write_bytes(buf.getvalue().encode('utf-8')); temp.replace(p)
def month_shift(s,n):
    d=date.fromisoformat(s); i=d.year*12+d.month-1+n; y,m=divmod(i,12); return f'{y:04d}-{m+1:02d}-01'
def main():
    # Re-run authoritative local structural audit before preparing outputs.
    subprocess.run([sys.executable,str(Path(__file__).resolve().parent/'03_Audit_FCI_Data.py')],check=True,stdout=subprocess.PIPE,text=True)
    manifests=[json.loads((REPORT/n).read_text(encoding='utf-8')) for n in ('source_validation.json','02_history_expansion_audit.json')]
    meta={}
    for m in manifests:
        require(not set(meta)&set(m['tables']),'Duplicate manifest names'); meta.update(m['tables'])
    source={t:read(RAW/(t+'.csv')) for t in meta}
    require(len(source)==10 and sum(map(len,source.values()))==796,'Unexpected source scope; revalidate expanded sources first')
    hashes={t:sha(RAW/(t+'.csv')) for t in meta}
    require(all(hashes[t]==meta[t]['sha256'] for t in meta),'Source checksum mismatch')
    hist={(r['as_of_date'],r['commodity']):D(r['stock_lmt']) for r in source['national_opening_stock_history']}
    norms={(int(r['quarter_start_month']),r['commodity']):D(r['norm_lmt']) for r in source['central_pool_stocking_norms']}
    prepared={}; summary=[]
    for t,rows in source.items():
        out=[]; m=meta[t]
        for original in rows:
            r=dict(original); key=[r[k] for k in m['key']]; rid=hashlib.sha256(json.dumps([t,key],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
            r.update(record_id=rid,source_table=t,source_url=m['source_url'],source_page=str(m.get('source_page',m.get('printed_page',''))),source_sha256=hashes[t])
            g=r.get('state_ut',r.get('source_geography'))
            if g is not None:
                r.update(geography_type='non_state_source_bucket' if g in SPECIAL else 'state_ut',state_ut_join_key='' if g in SPECIAL else g,country='India')
            else: r.update(geography_type='national',state_ut_join_key='',country='India')
            # Preserve original field and add exact standardized quantity.
            for col in original:
                if col.endswith('_lmt'): r[col[:-4]+'_tonnes']=fmt(None if num(original[col]) is None else num(original[col])*D(100000))
                elif col.endswith('_thousand_tonnes'): r[col.replace('_thousand_tonnes','_tonnes')]=fmt(D(original[col])*1000)
            if 'report_month' in r:
                r.update(report_year=r['report_month'][:4],report_month_number=str(int(r['report_month'][5:7])),report_quarter=str((int(r['report_month'][5:7])-1)//3+1))
            if 'as_of_date' in r:
                d=date.fromisoformat(r['as_of_date']); r.update(snapshot_year=str(d.year),snapshot_month=str(d.month),snapshot_quarter=str((d.month-1)//3+1))
            if t=='procurement_seasons':
                v=num(r['procurement_lmt']); r.update(quantity_status='source_blank' if v is None else 'reported_zero' if v==0 else 'reported_nonzero',partial_season_flag='1' if r['period_status']=='as_of_2025-12-31' else '0',season_start_year=r['marketing_season'][:4],season_end_year=str(int(r['marketing_season'][:4])+1))
            if 'observation_type' in r: r['official_estimate_flag']='1' if r['observation_type']=='estimated_in_transit' else '0'
            if 'capacity_lmt' in r:
                a,b,c=map(D,(r['capacity_lmt'],r['stocks_held_lmt'],r['reported_utilization_pct'])); v=ratio(b,a)
                # Signed difference, not proof of physically available warehouse space.
                r.update(capacity_minus_stock_tonnes=fmt((a-b)*100000),calculated_utilization_pct=fmt(v),utilization_difference_pp=fmt(diff(v,c)),utilization_review_flag='1' if a and abs(b/a*100-c)>1 else '0',zero_capacity_flag='1' if not a else '0')
            if t=='nfsa_wheat_offtake_dec_2025':
                a,b=map(D,(r['allocation_thousand_tonnes'],r['offtake_thousand_tonnes'])); r.update(allocation_minus_offtake_tonnes=fmt((a-b)*1000),offtake_to_allocation_pct=fmt(ratio(b,a)),offtake_above_allocation_flag='1' if b>a else '0',zero_allocation_flag='1' if a==0 else '0')
            if t=='economic_cost_history':
                a,b,c,d=map(D,(r['pool_cost_inr_per_quintal'],r['procurement_incidental_inr_per_quintal'],r['distribution_cost_inr_per_quintal'],r['economic_cost_inr_per_quintal'])); r.update(economic_cost_inr_per_tonne=fmt(d*10),component_sum_minus_reported_inr_per_quintal=fmt(a+b+c-d),pool_cost_share_pct=fmt(ratio(a,d)),procurement_incidental_share_pct=fmt(ratio(b,d)),distribution_cost_share_pct=fmt(ratio(c,d)))
            if t=='national_opening_stock_history':
                s,c=r['as_of_date'],r['commodity']; v=D(r['stock_lmt']); prev=hist.get((month_shift(s,-1),c)); yr=hist.get((month_shift(s,-12),c)); md=diff(v,prev); yd=diff(v,yr)
                r.update(mom_change_lmt=fmt(md),mom_change_pct=fmt(ratio(md,prev)),yoy_change_lmt=fmt(yd),yoy_change_pct=fmt(ratio(yd,yr)))
            if t=='central_pool_stocking_norms': r['record_type']='policy_threshold'
            out.append(r)
        require(len({r['record_id'] for r in out})==len(out),f'Duplicate output ID {t}')
        require(all(all(a[k]==b[k] for k in a) for a,b in zip(rows,out)),f'Original field changed: {t}')
        prepared[t]=out
    # Only exact quarter opening dates, no interpolation, no off-quarter norm comparison.
    derived=[]
    norm_rows={(int(r['quarter_start_month']),r['commodity']):r for r in prepared['central_pool_stocking_norms']}
    for r in prepared['national_opening_stock_history']:
        d=date.fromisoformat(r['as_of_date']); c=r['commodity']; k=(d.month,c)
        if d.day!=1 or k not in norms: continue
        norm=norms[k]; nr=norm_rows[k]; require(r['as_of_date'][:7]>=nr['effective_from_month'],'Norm not effective')
        v=D(r['stock_lmt']); derived.append(dict(as_of_date=r['as_of_date'],commodity=c,stock_lmt=fmt(v),norm_lmt=fmt(norm),stock_minus_norm_lmt=fmt(v-norm),stock_to_norm_pct=fmt(ratio(v,norm)),adequacy_status='above_norm' if v>norm else 'at_norm' if v==norm else 'below_norm',stock_record_id=r['record_id'],norm_record_id=nr['record_id'],comparison_basis='national published quarter opening stock versus published norm; scope comparison, not actual shipment or safety stock'))
    require(len(derived)==26,'Unexpected quarterly coverage')
    require(sum(len(x) for x in prepared.values())==796,'Row count changed')
    p=prepared['procurement_seasons']; require(Counter(r['quantity_status'] for r in p)=={'source_blank':127,'reported_zero':25,'reported_nonzero':148},'Procurement status mismatch')
    require(sum(r['partial_season_flag']=='1' for r in p)==75,'Partial flag mismatch')
    require(sum(r['official_estimate_flag']=='1' for t in ('central_pool_stock','central_pool_stock_sep_2026') for r in prepared[t])==8,'Estimate flag mismatch')
    wh=[r for t in ('storage_nov_2025','rbi_fci_march_national') for r in prepared[t]]; off=prepared['nfsa_wheat_offtake_dec_2025']
    require(sum(r['utilization_review_flag']=='1' for r in wh)==4 and sum(r['calculated_utilization_pct']=='' for r in wh)==1,'Warehouse flags mismatch')
    require(sum(r['offtake_above_allocation_flag']=='1' for r in off)==8 and sum(r['offtake_to_allocation_pct']=='' for r in off)==10,'Offtake flags mismatch')
    for t,rows in prepared.items():
        dest=OUT/(t+'.csv'); write(dest,rows); require(read(dest)==rows,'CSV round trip mismatch '+t)
        summary.append(dict(table=t,source_rows=len(source[t]),processed_rows=len(rows),source_columns=len(source[t][0]),processed_columns=len(rows[0]),sha256=sha(dest),source_fields_preserved='true'))
    dest=OUT/'derived_quarterly_stock_adequacy.csv'; write(dest,derived); require(read(dest)==derived,'Derived CSV mismatch')
    require(all(sha(RAW/(t+'.csv'))==h for t,h in hashes.items()),'Raw source changed')
    write(REPORT/'04_prepared_table_manifest.csv',summary)
    result={'status':'DATA_PREPARATION_PASS','source_tables':len(source),'processed_source_tables':len(prepared),'source_rows':796,'processed_source_rows':sum(map(len,prepared.values())),'derived_analysis_tables':1,'derived_quarterly_rows':len(derived),'source_fields_changed':0,'source_rows_deleted':0,'procurement_nulls_preserved':127,'procurement_explicit_zeros_preserved':25,'partial_season_rows':75,'official_estimate_rows':8,'warehouse_review_rows':4,'offtake_review_rows':8,'undefined_utilization_ratios':1,'undefined_offtake_ratios':10,'source_unchanged':True,'derived_table_sha256':sha(dest),'limitations':['Source CSV blanks become SQL NULL at loading, not zero.','Signed capacity minus stock is arithmetic, not confirmed usable space.','Offtake ratio is not delivery or service level.','Do not sum stock snapshots across dates or add national to regional totals.','Quarterly comparisons use published national opening stock and published norms only; no February-August 2026 imputation.','Source extracts are transcriptions; not original PDF byte verification.']}
    (REPORT/'04_data_preparation_audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8'); print(json.dumps(result,indent=2))
if __name__=='__main__': main()
