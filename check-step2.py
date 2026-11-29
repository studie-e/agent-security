"""Check RAM, glob, verified snapshot flow and literal forwarding."""
import csv
import sys
from pathlib import Path

p=Path(sys.argv[1] if len(sys.argv)>1 else 'results/step3-fixture')
def rows(q):
    with (p/(q+'.csv')).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
s=rows('Structure')
assert any(x['kind']=='W' and x['fn']=='add' and x['info'].startswith('ram:') for x in s)
assert any(x['kind']=='R' and x['info'].startswith('ram:') for x in s)
assert any(x['kind']=='Omega' and x['fn']=='prune' and x['info'].startswith('file:') for x in s)
snap=rows('SnapshotReads')
assert any(x['field']=='cached' and x['evidence'].startswith('taint-to-field') for x in snap)
assert not any(x['field']=='col' for x in snap), snap
edges=rows('ForwardEdges')
assert len(edges)==1 and edges[0]['target_file']=='forward_target.py' and edges[0]['target']=='complete',edges
r=rows('R')
assert any(x['store']=='lit:forward.txt' and x['to_llm']=='1' for x in r),r
assert any(x['store']=='lit:dispatch.txt' and x['to_llm']=='1' for x in r),r
assert all(x['delta_k']=='unknown' for x in r)
paths=rows('ReadPaths')
for x in r:
    labels={p['iota_k'] for p in paths if (p['read_at'],p['beta'],p['store'])==(x['l'],x['beta'],x['store'])}
    if labels: assert labels==set(x['iota_k'].split('+')),(x,labels)
print('PASS: RAM, glob unlink, snapshot data dependence, literal forwarding with negative case, read-to-LLM, honest delta and consistent contexts')
