"""Assertions for positive and negative JS/TS fixtures; run after run-js.ps1."""
import csv,json,sys
from pathlib import Path
p=Path(sys.argv[1] if len(sys.argv)>1 else 'results/js-fixture')
def rows(n):
 with (p/(n+'.csv')).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
w,r,k,om,sf,structure=[rows(n) for n in ['W','R','K','Omega','StoreFlow','Structure']]
assert len(w)==3, w
assert not any(x['fn']=='unrelated' for x in structure), 'Lookalike methods matched SDKs'
assert any(x['store']=='lit:memory.txt' and x['sigma']=='replace' for x in w)
assert any(x['fn']=='run' and x['store']=='lit:memory.txt' and x['to_llm']=='1' for x in r), 'Promise read missing'
assert any(x['fn']=='piAiRead' and x['store']=='lit:pi_memory.txt' and x['to_llm']=='1' for x in r), 'pi-ai read missing'
assert any(x['fn']=='callbackRead' and x['to_llm']=='1' for x in r), 'Callback read missing'
assert any(x['beta']=='sql' and x['to_llm']=='1' for x in r), 'SQLite read missing'
assert any(x['beta']=='sql' for x in w), 'SQLite binding write missing'
assert any(x['fn']=='manual' and x['theta_j']=='manual' for x in k)
assert any(x['fn']=='customEvent' and x['theta_j']=='trigger:queue_pressure' for x in k)
assert any(x['store']=='lit:memory.txt' for x in om)
assert any(x['from_store']=='file:lit:memory.txt' and x['to_store']=='file:lit:copy.txt' for x in sf)
a=json.loads((p/'A.json').read_text(encoding='utf-8'))
assert a['Lambda'] is None and a['Omega'] is None
assert 'file:lit:memory.txt' in a['memory_stores']
assert all(x['alpha_i']=='unknown' for x in w)
print('PASS: API identity, promise/callback reads, SQLite, compression, deletion, store flow, and unknown-safe aggregation')
