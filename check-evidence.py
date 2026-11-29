"""Check conservative aggregation using isolated synthetic CSVs."""
import contextlib
import csv
import io
import tempfile
from pathlib import Path
from aggregate_safe import aggregate

with tempfile.TemporaryDirectory(prefix='aggregation-') as temp:
    p=Path(temp)
    def save(name, fields, records):
        with (p/(name+'.csv')).open('w',newline='',encoding='utf-8') as f:
            writer=csv.DictWriter(f,fieldnames=fields)
            writer.writeheader();writer.writerows(records)
    w={'l':'a.py:1','fn':'save','beta':'file','store':'?','sigma':'append'}
    save('W',list(w),[w,w])
    r={'beta':'file','store':'?','to_llm':'1'}
    save('R',list(r),[r])
    with contextlib.redirect_stdout(io.StringIO()): a=aggregate(p,'python')
    assert a['status']=='incomplete' and a['missing_queries']==['K','Omega','StoreFlow']
    assert a['memory_stores']==[] and a['n_unique_write_sites']==1 and a['n_writes']==2
    assert all(a[x] is None for x in ['Delta','Gamma','Omega','Lambda','Lambda_prime'])
print('PASS: missing outputs explicit, unresolved stores excluded, duplicate counts separated, no guessed scores')
