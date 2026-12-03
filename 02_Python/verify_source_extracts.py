from pathlib import Path
import csv,json,hashlib
root=Path(__file__).resolve().parent
if root.name.lower()=="02_python": root=root.parent
a=json.loads((root/'06_Reports/source_validation.json').read_text(encoding='utf-8'))
for n,m in a['tables'].items():
 p=root/'01_Data/Source_Extracts'/f'{n}.csv'
 assert hashlib.sha256(p.read_bytes()).hexdigest()==m['sha256'],n
 with p.open(encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
 assert len(rows)==m['rows'],n
 assert len({tuple(r[k] for k in m['key']) for r in rows})==len(rows),n
 print(f"{n}: {len(rows)} rows — integrity PASS")
print(json.dumps({'status':'LOCAL_FILE_INTEGRITY_PASS','tables':len(a['tables']),'rows':a['total_rows'],'published_total_checks_pass':sum(c['status']=='PASS' for c in a['checks']),'published_total_checks_review':sum(c['status']=='REVIEW' for c in a['checks'])},indent=2))
