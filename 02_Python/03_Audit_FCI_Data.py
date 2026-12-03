"""DA-02 Step 3: read-only source audit. Python 3.10+, standard library.
Run from DA_02_India_FCI_Intelligence. Source CSVs are never modified.
"""
from pathlib import Path
from decimal import Decimal as D
from collections import Counter
from datetime import date
import csv, json, hashlib, re

ROOT=Path(__file__).resolve().parent
if ROOT.name.lower()=="02_python": ROOT=ROOT.parent
RAW=ROOT/'01_Data'/'Source_Extracts'
REPORT=ROOT/'06_Reports'
NUMERIC={'capacity_lmt','stocks_held_lmt','reported_utilization_pct','procurement_lmt','stock_lmt','movement_thousand_tonnes','allocation_thousand_tonnes','offtake_thousand_tonnes','pool_cost_inr_per_quintal','procurement_incidental_inr_per_quintal','distribution_cost_inr_per_quintal','economic_cost_inr_per_quintal','norm_lmt','year','quarter_start_month','day_of_month'}
MONTHS={'report_month','effective_from_month'}
SEASONS={'marketing_season','financial_year'}
GEO={'state_ut','source_geography'}
SPECIAL={'NEF','NEF (Tripura)','Stock in Transit','Wheat lying in mandies'}
SCHEMAS={
'storage_nov_2025':'state_ut report_month capacity_lmt stocks_held_lmt reported_utilization_pct',
'procurement_seasons':'source_geography marketing_season commodity procurement_lmt period_status',
'central_pool_stock':'source_geography as_of_date agency commodity stock_lmt observation_type',
'central_pool_stock_sep_2026':'source_geography as_of_date agency commodity stock_lmt observation_type',
'movement_nov_2025':'source_geography report_month commodity movement_thousand_tonnes',
'nfsa_wheat_offtake_dec_2025':'state_ut report_month commodity allocation_thousand_tonnes offtake_thousand_tonnes',
'economic_cost_history':'financial_year commodity pool_cost_inr_per_quintal procurement_incidental_inr_per_quintal distribution_cost_inr_per_quintal economic_cost_inr_per_quintal',
'rbi_fci_march_national':'year capacity_lmt stocks_held_lmt reported_utilization_pct',
'national_opening_stock_history':'as_of_date commodity stock_lmt',
'central_pool_stocking_norms':'quarter_start_month day_of_month commodity norm_lmt effective_from_month'}

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def write_csv(name, rows, fields):
    with (REPORT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
def require(ok,msg):
    if not ok: raise ValueError(msg)
def main():
    manifests=[json.loads((REPORT/n).read_text(encoding='utf-8')) for n in ('source_validation.json','02_history_expansion_audit.json')]
    meta={}
    for m in manifests:
        require(not set(meta).intersection(m['tables']),'Overlapping manifest entries')
        meta.update(m['tables'])
    require(set(meta)==set(SCHEMAS),'Unexpected manifest table set')
    require({p.stem for p in RAW.glob('*.csv')}==set(meta),'Unexpected or missing source CSV')
    exceptions=[]; profiles=[]; table_summary=[]; procurement=[]; coverage=[]; geo=[]; data={}; hashes={}
    def issue(t,key,code,severity,detail): exceptions.append(dict(table=t,record_key=key,rule=code,severity=severity,detail=detail))
    for t,m in sorted(meta.items()):
        p=RAW/(t+'.csv'); hashes[p]=sha(p); require(hashes[p]==m['sha256'],f'{t}: checksum mismatch')
        with p.open(encoding='utf-8-sig',newline='') as f:
            reader=csv.DictReader(f); fields=reader.fieldnames; rows=list(reader)
        require(fields==SCHEMAS[t].split(),f'{t}: schema mismatch')
        require(len(rows)==m['rows'],f'{t}: row count mismatch')
        require(all(None not in r and all(v is not None for v in r.values()) for r in rows),f'{t}: malformed row')
        keys=[tuple(r[k] for k in m['key']) for r in rows]
        require(all(all(k.strip() for k in row) for row in keys),f'{t}: blank key')
        require(len(set(keys))==len(keys),f'{t}: duplicate key')
        data[t]=rows
        for col in fields:
            vals=[r[col] for r in rows]; blank=sum(not v.strip() for v in vals)
            numbers=[]
            if col in NUMERIC:
                for v in vals:
                    if v.strip():
                        n=D(v);require(n.is_finite() and n>=0,f'{t}.{col}: invalid number {v}');numbers.append(n)
                if col=='reported_utilization_pct': require(all(n<=100 for n in numbers),f'{t}: invalid percentage')
            require(not blank or (t=='procurement_seasons' and col=='procurement_lmt'),f'{t}.{col}: unexpected blank')
            profiles.append(dict(table=t,column=col,rows=len(rows),blank=blank,distinct_nonblank=len(set(v for v in vals if v.strip())),explicit_zero=sum(n==0 for n in numbers) if col in NUMERIC else '',min_numeric=str(min(numbers)) if numbers else '',max_numeric=str(max(numbers)) if numbers else ''))
        for r,k in zip(rows,keys):
            key=' | '.join(k)
            for col,v in r.items():
                if col=='as_of_date': date.fromisoformat(v)
                elif col in MONTHS: require(re.fullmatch(r'\d{4}-\d{2}',v) is not None,f'{t}: invalid month');date.fromisoformat(v+'-01')
                elif col in SEASONS:
                    require(re.fullmatch(r'\d{4}-\d{2}',v) is not None and (int(v[:4])+1)%100==int(v[-2:]),f'{t}: invalid year range')
                elif col=='commodity': require(v in {'rice','wheat','coarse_grain'},f'{t}: invalid commodity')
            if t=='procurement_seasons':
                if not r['procurement_lmt']: issue(t,key,'SOURCE_BLANK','INFO','Source quantity blank; meaning unconfirmed; preserve NULL, never assume zero.')
                require(r['period_status']==('as_of_2025-12-31' if r['marketing_season']=='2025-26' else 'historical_season_as_published'),f'{t}: invalid period status')
            if 'observation_type' in r:
                require(r['observation_type']==('estimated_in_transit' if r['source_geography']=='Stock in Transit' else 'reported'),f'{t}: observation status inconsistent')
            if 'capacity_lmt' in r:
                a,b,c=(D(r[x]) for x in ('capacity_lmt','stocks_held_lmt','reported_utilization_pct'))
                if not a: issue(t,key,'ZERO_CAPACITY','INFO','Calculated utilization undefined; preserve published percentage separately.')
                elif abs(b/a*100-c)>D('1'): issue(t,key,'UTILIZATION_RATIO_DIFFERENCE','REVIEW',f'Published {c}%; ratio of displayed quantities {(b/a*100):.4f}%; rounding or reporting basis may differ. Do not overwrite.')
                if b>a: issue(t,key,'STOCK_EXCEEDS_CAPACITY','REVIEW','Published stock exceeds capacity; investigate source scope.')
            if t=='nfsa_wheat_offtake_dec_2025':
                a,b=D(r['allocation_thousand_tonnes']),D(r['offtake_thousand_tonnes'])
                if b>a: issue(t,key,'OFFTAKE_ABOVE_ALLOCATION','REVIEW','Reported offtake exceeds same-month allocation; possible timing or scheme effects, not proven error.')
                if a==0: issue(t,key,'ZERO_ALLOCATION','INFO','Offtake/allocation ratio undefined; retain source quantities.')
            if t=='economic_cost_history':
                a,b,c,d=(D(r[x]) for x in ('pool_cost_inr_per_quintal','procurement_incidental_inr_per_quintal','distribution_cost_inr_per_quintal','economic_cost_inr_per_quintal'))
                require(abs(a+b+c-d)<=D('.02'),f'{t}: cost arithmetic discrepancy {key}')
            if t=='central_pool_stocking_norms': require(r['quarter_start_month'] in {'1','4','7','10'} and r['day_of_month']=='1',f'{t}: invalid threshold date')
        period_col=next((x for x in ('as_of_date','report_month','marketing_season','financial_year','year','effective_from_month') if x in fields),None)
        periods=sorted({r[period_col] for r in rows}) if period_col else []
        coverage.append(dict(table=t,period_field=period_col or '',period_count=len(periods),first_period=periods[0] if periods else '',last_period=periods[-1] if periods else '',periods='; '.join(periods),source_url=m['source_url'],source_page=m.get('source_page',m.get('printed_page','')),source_note=m.get('note',m.get('description',''))))
        for col in GEO.intersection(fields):
            for name,count in sorted(Counter(r[col] for r in rows).items()): geo.append(dict(table=t,source_geography=name,rows=count,geography_type='non_state_source_bucket' if name in SPECIAL else 'state_ut_label',mapping_status='do_not_auto_map' if name in SPECIAL else 'label_only'))
        table_summary.append(dict(table=t,rows=len(rows),columns=len(fields),blank_cells=sum(not v.strip() for r in rows for v in r.values()),duplicate_keys=0,sha256=hashes[p]))
    for commodity in ('rice','wheat','coarse_grain'):
        for season in sorted({r['marketing_season'] for r in data['procurement_seasons']}):
            rr=[r for r in data['procurement_seasons'] if r['commodity']==commodity and r['marketing_season']==season]; vals=[r['procurement_lmt'] for r in rr]; non=[D(v) for v in vals if v]
            procurement.append(dict(commodity=commodity,marketing_season=season,rows=len(rr),reported=len(non),blank=len(rr)-len(non),explicit_zero=sum(v==0 for v in non),reported_sum_lmt=str(sum(non,D(0))),period_status=rr[0]['period_status']))
    # Validate no missing national monthly opening stock observations within the stated range.
    expected={(f'{y}-{m:02d}-01',c) for y in range(2023,2027) for m in range(1,13) if y<2026 or m==1 for c in ('rice','wheat','coarse_grain')}
    require({(r['as_of_date'],r['commodity']) for r in data['national_opening_stock_history']}==expected,'National history internal coverage mismatch')
    require(all(sha(p)==h for p,h in hashes.items()),'Source changed during audit')
    write_csv('03_table_summary.csv',table_summary,list(table_summary[0]))
    write_csv('03_column_profile.csv',profiles,list(profiles[0]))
    write_csv('03_quality_observations.csv',exceptions,['table','record_key','rule','severity','detail'])
    write_csv('03_procurement_completeness.csv',procurement,list(procurement[0]))
    write_csv('03_period_coverage.csv',coverage,list(coverage[0]))
    write_csv('03_geography_profile.csv',geo,list(geo[0]))
    rules=Counter(r['rule'] for r in exceptions)
    result={'status':'DATA_QUALITY_AUDIT_PASS_WITH_OBSERVATIONS','tables':len(data),'rows':sum(len(r) for r in data.values()),'checksum_pass':len(hashes),'duplicate_keys':0,'unexpected_blank_cells':0,'procurement_blank_quantities':rules['SOURCE_BLANK'],'procurement_explicit_zero_quantities':sum(r['explicit_zero'] for r in procurement),'partial_season_rows':sum(r['period_status']=='as_of_2025-12-31' for r in data['procurement_seasons']),'estimated_in_transit_rows':sum(r['observation_type']=='estimated_in_transit' for t in ('central_pool_stock','central_pool_stock_sep_2026') for r in data[t]),'policy_threshold_rows':len(data['central_pool_stocking_norms']),'monthly_opening_stock_months':37,'review_observations':sum(r['severity']=='REVIEW' for r in exceptions),'observation_counts':dict(sorted(rules.items())),'source_unchanged':True,'limitations':['Audit verifies local extracted data and business rules, not original PDF bytes or completeness of all historical sources.','Blank procurement entries are not zeros. Partial seasons are not full-season comparisons.','Reported warehouse utilization differs from ratios of rounded quantities in some rows.','Offtake is not consumer delivery. Stocks are snapshots, not additive over time.','Policy thresholds and official estimates are not observed transactions.']}
    (REPORT/'03_data_quality_audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))
if __name__=='__main__': main()
