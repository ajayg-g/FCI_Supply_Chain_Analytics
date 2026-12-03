"""DA-02 Step 5: reproducible descriptive EDA (Python 3.10+, stdlib only).
Reads the validated processed extracts. Writes separate reports, never source data.
All metrics are scoped by grain, period and unit. No imputation or forecasting.
"""
from pathlib import Path
from decimal import Decimal as D, ROUND_HALF_UP
from collections import defaultdict, Counter
from html import escape
import csv, json, hashlib, io

ROOT=Path(__file__).resolve().parent
if ROOT.name.lower()=="02_python": ROOT=ROOT.parent
DATA=ROOT/'01_Data'/'Processed'
REPORT=ROOT/'06_Reports'
OUT=REPORT/'EDA'

def require(ok,msg):
    if not ok: raise ValueError(msg)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
def write(p,content):
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix(p.suffix+'.tmp'); tmp.write_text(content,encoding='utf-8',newline=''); tmp.replace(p)
def csvout(name,rows):
    require(bool(rows),'No data: '+name)
    b=io.StringIO(newline=''); w=csv.DictWriter(b,fieldnames=list(rows[0]),lineterminator='\n'); w.writeheader(); w.writerows(rows); write(OUT/name,b.getvalue())
def s(rows,col): return sum((D(r[col]) for r in rows if r[col]!=''),D(0))
def q(v): return v.quantize(D('.0001'),rounding=ROUND_HALF_UP)
def pct(a,b): return q(a/b*100) if b else None
def group(rows,*cols):
    out=defaultdict(list)
    for r in rows: out[tuple(r[c] for c in cols)].append(r)
    return sorted(out.items())
def js(v): return str(v) if isinstance(v,D) else v

def svg_bars(name,title,subtitle,items,unit):
    # Pure SVG, no external dependency; bars are restricted to nonnegative quantities.
    require(items and all(v>=0 for _,v in items),'Invalid chart values')
    width=960; height=110+42*len(items); left=240; span=560; mx=max(v for _,v in items) or D(1)
    a=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">','<rect width="100%" height="100%" fill="#fff"/>',f'<text x="24" y="33" font-family="Arial" font-size="23" font-weight="bold" fill="#18344a">{escape(title)}</text>',f'<text x="24" y="58" font-family="Arial" font-size="14" fill="#526575">{escape(subtitle)} | {escape(unit)}</text>']
    for i,(label,v) in enumerate(items):
        y=83+i*42; w=float(v/mx)*span
        a.extend([f'<text x="24" y="{y+18}" font-family="Arial" font-size="15" fill="#18344a">{escape(label)}</text>',f'<rect x="{left}" y="{y}" width="{w:.2f}" height="24" rx="3" fill="#317987"/>',f'<text x="{left+w+8:.2f}" y="{y+17}" font-family="Arial" font-size="14" fill="#18344a">{v:,.2f}</text>'])
    a.append('</svg>'); write(OUT/'Charts'/name,'\n'.join(a))

def svg_lines(name,rows):
    dates=sorted({r['as_of_date'] for r in rows}); require(len(dates)==37,'Unexpected timeline')
    lookup={(r['as_of_date'],r['commodity']):D(r['stock_lmt']) for r in rows}; top=max(lookup.values()); top=(int(top)//100+1)*100
    a=['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="480" viewBox="0 0 960 480">','<rect width="100%" height="100%" fill="white"/>','<g font-family="Arial" fill="#18344a">','<text x="24" y="33" font-size="23" font-weight="bold">National central pool opening stock</text>','<text x="24" y="58" font-size="14">Jan 2023–Jan 2026 | Lakh metric tonnes | Published monthly observations</text>']
    for v in range(0,top+1,100):
        y=395-v/top*300; a.extend([f'<line x1="65" x2="920" y1="{y}" y2="{y}" stroke="#dbe4ea"/>',f'<text x="54" y="{y+4}" text-anchor="end" font-size="12">{v}</text>'])
    for i,d in enumerate(dates):
        if i%6==0: a.append(f'<text x="{65+i*855/36}" y="420" font-size="12" text-anchor="middle">{d[:7]}</text>')
    for j,(c,color) in enumerate([('rice','#317987'),('wheat','#bd7837'),('coarse_grain','#6b5a9c')]):
        points=' '.join(f'{65+i*855/36:.2f},{395-float(lookup[d,c])/top*300:.2f}' for i,d in enumerate(dates)); a.extend([f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.8"/>',f'<rect x="{240+j*180}" y="445" width="22" height="5" fill="{color}"/>',f'<text x="{270+j*180}" y="453" font-size="13">{c.replace("_"," ")}</text>'])
    a.append('</g></svg>'); write(OUT/'Charts'/name,'\n'.join(a))

def main():
    prep=json.loads((REPORT/'04_data_preparation_audit.json').read_text(encoding='utf-8')); require(prep['status']=='DATA_PREPARATION_PASS','Run Step 4 first')
    manifest=read(REPORT/'04_prepared_table_manifest.csv'); require(len(manifest)==10,'Unexpected manifest')
    hashes={r['table']:r['sha256'] for r in manifest}; hashes['derived_quarterly_stock_adequacy']=prep['derived_table_sha256']; data={}
    for t,h in hashes.items():
        p=DATA/(t+'.csv'); require(sha(p)==h,'Checksum mismatch: '+t); data[t]=read(p)
    require(sum(len(v) for k,v in data.items() if not k.startswith('derived_'))==796 and len(data['derived_quarterly_stock_adequacy'])==26,'Unexpected data scope')
    proc=[]
    for (season,c),r in group(data['procurement_seasons'],'marketing_season','commodity'):
        obs=[x for x in r if x['procurement_lmt']!='']; total=s(obs,'procurement_lmt') if obs else None
        proc.append(dict(marketing_season=season,commodity=c,period_status=r[0]['period_status'],published_geography_rows=len(r),reported_rows=len(obs),source_blank_rows=len(r)-len(obs),reported_zero_rows=sum(D(x['procurement_lmt'])==0 for x in obs),reported_quantity_sum_lmt=total,scope='Sum of reported quantities only; blanks excluded, not imputed'))
    csvout('01_procurement_summary.csv',proc)
    ranks=[]
    for (season,c),r in group(data['procurement_seasons'],'marketing_season','commodity'):
        obs=sorted((x for x in r if x['procurement_lmt']!='' and x['geography_type']=='state_ut'),key=lambda x:(-D(x['procurement_lmt']),x['source_geography']))
        for i,x in enumerate(obs,1): ranks.append(dict(marketing_season=season,commodity=c,period_status=x['period_status'],rank_by_quantity_then_name=i,state_ut=x['source_geography'],procurement_lmt=x['procurement_lmt'],scope='Reported state/UT rows only'))
    csvout('02_procurement_rankings.csv',ranks)
    wh=data['storage_nov_2025']; cap=s(wh,'capacity_lmt'); stock=s(wh,'stocks_held_lmt'); utilization=pct(stock,cap)
    whsum=[dict(state_ut=r['state_ut'],report_month=r['report_month'],capacity_lmt=r['capacity_lmt'],stocks_held_lmt=r['stocks_held_lmt'],reported_utilization_pct=r['reported_utilization_pct'],calculated_utilization_pct=r['calculated_utilization_pct'],capacity_minus_stock_tonnes=r['capacity_minus_stock_tonnes'],review_flag=r['utilization_review_flag'],capacity_zero_flag=r['zero_capacity_flag']) for r in sorted(wh,key=lambda x:(-D(x['capacity_lmt']),x['state_ut']))]; csvout('03_warehouse_capacity.csv',whsum)
    stocks=[]
    for name in ('central_pool_stock','central_pool_stock_sep_2026'):
        for (dt,c),r in group(data[name],'as_of_date','commodity'):
            est=[x for x in r if x['official_estimate_flag']=='1']; observed=[x for x in r if x['official_estimate_flag']=='0']; states=[x for x in observed if x['geography_type']=='state_ut']; total=s(r,'stock_lmt')
            require(total==s(est,'stock_lmt')+s(observed,'stock_lmt'),'Stock split mismatch')
            stocks.append(dict(as_of_date=dt,commodity=c,all_published_buckets_lmt=total,reported_non_estimate_lmt=s(observed,'stock_lmt'),official_estimate_lmt=s(est,'stock_lmt'),reported_state_only_lmt=s(states,'stock_lmt'),scope='Includes separate source buckets; snapshots not summed across dates'))
    csvout('04_regional_stock_snapshots.csv',stocks)
    movement=[]
    for (dt,c),r in group(data['movement_nov_2025'],'report_month','commodity'):
        movement.append(dict(report_month=dt,commodity=c,movement_tonnes=s(r,'movement_tonnes'),source_geography_rows=len(r),scope='Published movement; no individual route or transit-time data'))
    csvout('05_movement_summary.csv',movement)
    off=data['nfsa_wheat_offtake_dec_2025']; alloc=s(off,'allocation_tonnes'); offtake=s(off,'offtake_tonnes'); offratio=pct(offtake,alloc)
    offrows=[dict(state_ut=r['state_ut'],report_month=r['report_month'],allocation_tonnes=r['allocation_tonnes'],offtake_tonnes=r['offtake_tonnes'],allocation_minus_offtake_tonnes=r['allocation_minus_offtake_tonnes'],offtake_to_allocation_pct=r['offtake_to_allocation_pct'],review_flag=r['offtake_above_allocation_flag'],zero_allocation_flag=r['zero_allocation_flag']) for r in sorted(off,key=lambda x:(-D(x['allocation_tonnes']),x['state_ut']))]; csvout('06_distribution_summary.csv',offrows)
    costs=[]
    for (c,),r in group(data['economic_cost_history'],'commodity'):
        ordered=sorted(r,key=lambda x:x['financial_year']); previous=None
        for x in ordered:
            v=D(x['economic_cost_inr_per_quintal']); costs.append(dict(commodity=c,financial_year=x['financial_year'],economic_cost_inr_per_quintal=v,pool_cost_inr_per_quintal=x['pool_cost_inr_per_quintal'],procurement_incidental_inr_per_quintal=x['procurement_incidental_inr_per_quintal'],distribution_cost_inr_per_quintal=x['distribution_cost_inr_per_quintal'],yoy_change_pct=pct(v-previous,previous) if previous is not None else None)); previous=v
    csvout('07_economic_cost_trends.csv',costs)
    history=data['national_opening_stock_history']; monthly=[]
    for (c,),r in group(history,'commodity'):
        ordered=sorted(r,key=lambda x:x['as_of_date']); low=min(r,key=lambda x:D(x['stock_lmt'])); high=max(r,key=lambda x:D(x['stock_lmt'])); monthly.append(dict(commodity=c,months=len(r),first_date=ordered[0]['as_of_date'],latest_date=ordered[-1]['as_of_date'],latest_stock_lmt=ordered[-1]['stock_lmt'],minimum_stock_lmt=low['stock_lmt'],minimum_date=low['as_of_date'],maximum_stock_lmt=high['stock_lmt'],maximum_date=high['as_of_date'],mean_monthly_snapshot_lmt=q(s(r,'stock_lmt')/len(r))))
    csvout('08_monthly_stock_profile.csv',monthly)
    adequacy=[]
    for (c,),r in group(data['derived_quarterly_stock_adequacy'],'commodity'):
        low=min(r,key=lambda x:D(x['stock_to_norm_pct'])); adequacy.append(dict(commodity=c,quarter_opening_observations=len(r),above_norm=sum(x['adequacy_status']=='above_norm' for x in r),at_norm=sum(x['adequacy_status']=='at_norm' for x in r),below_norm=sum(x['adequacy_status']=='below_norm' for x in r),minimum_stock_to_norm_pct=low['stock_to_norm_pct'],minimum_ratio_date=low['as_of_date']))
    csvout('09_stock_adequacy_summary.csv',adequacy)
    historical=data['rbi_fci_march_national']; csvout('10_historical_storage.csv',[{k:r[k] for k in ('year','capacity_lmt','stocks_held_lmt','reported_utilization_pct','calculated_utilization_pct')} for r in sorted(historical,key=lambda x:x['year'])])
    svg_lines('01_monthly_inventory.svg',history)
    svg_bars('02_warehouse_capacity.svg','Top 10 storage capacities','November 2025; state/UT rows',[(r['state_ut'],D(r['capacity_lmt'])) for r in whsum[:10]],'LMT')
    for c in ('rice','wheat'):
        r=[x for x in ranks if x['marketing_season']=='2024-25' and x['commodity']==c][:8]; svg_bars(f'03_{c}_procurement.svg',f'Top reported {c} procurement','2024–25 marketing season; state/UT rows',[(x['state_ut'],D(x['procurement_lmt'])) for x in r],'LMT')
    svg_bars('04_offtake.svg','Top 10 wheat offtake quantities','December 2025; state/UT rows',[(r['state_ut'],D(r['offtake_tonnes'])/1000) for r in sorted(offrows,key=lambda x:-D(x['offtake_tonnes']))[:10]],'Thousand metric tonnes')
    result=dict(status='EDA_PASS',source_tables=10,source_rows=796,derived_rows=26,processed_checksums_pass=11,summary_csv_files=10,svg_charts=5,warehouse_capacity_lmt=cap,warehouse_stock_lmt=stock,warehouse_weighted_utilization_pct=utilization,movement_total_tonnes=sum(x['movement_tonnes'] for x in movement),wheat_allocation_tonnes=alloc,wheat_offtake_tonnes=offtake,wheat_offtake_to_allocation_pct=offratio,procurement_blank_quantities=sum(x['source_blank_rows'] for x in proc),quarterly_adequacy=adequacy,processed_unchanged=True)
    require(result['procurement_blank_quantities']==127,'Blank count mismatch'); require(all(sha(DATA/(t+'.csv'))==h for t,h in hashes.items()),'Processed files changed')
    text='''# FCI exploratory analysis — source-scoped findings\n\nThese are calculations from the current official-table transcriptions. They are not estimates of missing values or individual transactions.\n\n'''
    text+=f'- November 2025 storage: {cap} LMT capacity; {stock} LMT stock; weighted ratio {utilization}% (sum of displayed stocks / sum of displayed capacity).\n- November 2025 foodgrain movement: {result["movement_total_tonnes"]} tonnes, across the published geography/commodity buckets.\n- December 2025 wheat allocation: {alloc} tonnes; offtake: {offtake} tonnes; aggregate ratio {offratio}%. Offtake is not final delivery or service level.\n- Procurement: 127 source blanks remain missing; 2025–26 observations are partial as published.\n- Monthly national stock: 37 observations per commodity; gaps after January 2026 are not imputed.\n'
    for x in adequacy: text+=f'- {x["commodity"].title()}: {x["above_norm"]}/{x["quarter_opening_observations"]} quarterly opening observations above the published norm; minimum stock-to-norm ratio {x["minimum_stock_to_norm_pct"]}% on {x["minimum_ratio_date"]}.\n'
    text+='\n## Limitations\n\nStock snapshots are not additive over time. Do not sum national and regional totals. Procurement rows with blanks are excluded from reported quantity sums, not treated as zero. Economic cost per quintal is not total spending or profit. Geographic buckets and reporting periods do not establish transaction links. No causal, delivery-time, or warehouse-level claims are made. Source extracts are transcriptions, not original PDF byte verification. Historical coverage remains incomplete.\n'
    write(OUT/'11_findings.md',text); write(REPORT/'05_eda_audit.json',json.dumps(result,default=js,indent=2)); print(json.dumps(result,default=js,indent=2))
if __name__=='__main__': main()
