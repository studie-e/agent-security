"""Validate query results, without running fixture applications."""
import csv
import sys
from pathlib import Path

p = Path(sys.argv[1])
def rows(name):
    with (p / (name + '.csv')).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

s = rows('Structure')
reads = [r for r in s if r['kind'] == 'R']
assert len(reads) == 2, reads
assert {r['fn'] for r in reads} == {'recall', 'inspect_records'}, reads
assert all('coll:facts' in r['info'] for r in reads), reads
assert any(r['fn'] == 'inspect_records' and 'scan' in r['info'] for r in reads)
assert not any(r['fn'] in ('unrelated', 'serialize_only') for r in s), s
w = rows('W')
assert len(w) == 3, w
assert {r['fn'] for r in w} == {'write_record', 'write_json', 'append_json'}, w
assert next(r for r in w if r['fn'] == 'write_json')['sigma'] == 'replace'
assert next(r for r in w if r['fn'] == 'append_json')['sigma'] == 'append'
deletes = [r for r in rows('Omega') if r['how_deleted'] == 'physical']
assert len(deletes) == 2, deletes
assert all(r['store'] == 'coll:facts' for r in deletes), deletes
print('PASS: vector handles vs payloads, peek, unique write rows, JSON handles/aliases/modes, named/positional deletion, unrelated methods')
