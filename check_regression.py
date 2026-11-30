"""Check decoded regression CSVs and report read-context disagreements."""
import csv
from pathlib import Path

root = Path('results')
def rows(name):
    with (root / name).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))

k = rows('KStruct-regression.csv')
def theta(fn):
    matches = [r for r in k if r['fn'] == fn]
    assert matches, f'Missing compression in {fn}'
    return set('|'.join(r['theta_j'] for r in matches).split('|'))

assert '50' in theta('count_guard')
assert 'time' not in theta('count_guard')
assert '429' not in theta('capture_guard')
assert '429' not in theta('inner')
assert theta('manual') == {'manual'}
assert theta('explicit_event') == {'trigger:quota_exhausted'}
edges = rows('RegressionEdges-regression.csv')
assert len({r['owner'] for r in edges if r['target'] == 'compact_context'}) == 2
assert all(r['target'] == 'compact_context' for r in edges)
paths = rows('ReadPaths-regression.csv')
assert any(r['operation'] == 'load_profile' and r['iota_k'] == 'session-start' for r in paths)
file_consumers = {
    (r['fn'], r['to_llm'], r['iota_k']) for r in rows('R-regression.csv')
    if r['l'].startswith('store.py:') and r['store'] == 'call:_path_for'
}
assert ('load', '1', 'session-start') in file_consumers, file_consumers
assert ('_mutate', '0', 'on-demand') in file_consumers, file_consumers
print('PASS: guard, ambiguous method, manual, and session-start fixtures')

differences = []
for r in rows('R-regression.csv'):
    actual = {p['iota_k'] for p in paths if (p['read_at'], p['beta'], p['store']) == (r['l'], r['beta'], r['store'])}
    expected = set(r['iota_k'].split('+'))
    if actual != expected:
        differences.append({'read_at': r['l'], 'R': '+'.join(sorted(expected)), 'ReadPaths': '+'.join(sorted(actual))})
with (root / 'read-context-differences.csv').open('w', encoding='utf-8', newline='') as stream:
    writer = csv.DictWriter(stream, fieldnames=['read_at', 'R', 'ReadPaths'])
    writer.writeheader()
    writer.writerows(differences)
print(f'Read-context disagreements: {len(differences)} (see results/read-context-differences.csv)')

cached = [r for r in rows('R-regression.csv') if r['l'].startswith('regression.py:') and r['store'] == 'lit:cache.txt']
assert cached and any(r['to_llm'] == '1' for r in cached), 'dict dedup/cache to LLM flow missing'
snapshots = rows('SnapshotReads-regression.csv')
assert any(r['fn'] == 'prompt' and r['field'] == 'cache' for r in snapshots), 'cache read candidate missing'
print('PASS: cache/dict.fromkeys reaches LLM and snapshot origin is reported')
writes = rows('WritePaths-regression.csv')
assert any(r['root'] == 'batch_write' and 'add' in r['selector'] and r['in_loop'] == '1' for r in writes), 'batch selector/loop missing'
print('PASS: action selector and batch loop')
full_k = rows('K-regression.csv')
assert any(r['fn'] == 'chat' and r['callee'] == 'compress' and r['nu_j'] == '0' for r in full_k)
assert any(r['fn'] == 'chat' and r['callee'] == 'distill' and r['nu_j'] == '1' for r in full_k)
print('PASS: compression filtering regression')

# --- P1: delete_collection name from variable ---
omega = rows('Omega-regression.csv')
assert any(r['store'] == 'coll:agent_memory' and r['beta'] == 'vector' for r in omega), \
    f'P1 FAIL: delete_collection name not traced; got: {[(r["store"],r["beta"]) for r in omega if r["beta"]=="vector"]}'
print('PASS P1: delete_collection traces name from variable')

# --- P2: vector write not double-counted ---
writes_v = [r for r in rows('W-regression.csv') if 'vector' in r.get('beta','')]
sites_v = [(r['l'], r['store']) for r in writes_v]
unique_sites = set(sites_v)
assert len(sites_v) == len(unique_sites), \
    f'P2 FAIL: vector write has duplicate rows: {sites_v}'
print('PASS P2: vector write rows are unique per site')

# --- P3: dict.get not false positive ---
# cleanup_collection calls client.query() result dict.get; should not appear as vector read
r_rows = rows('R-regression.csv')
# No read should be attributed to 'load_memory_json' via vector backend
false_v = [r for r in r_rows if r.get('beta') == 'vector' and 'cleanup' in r.get('fn','')]
assert not false_v, f'P3 FAIL: spurious vector read: {false_v}'
print('PASS P3: no false positive vector read from dict.get in cleanup')

# --- P4: json.load read ---
r_rows_all = rows('R-regression.csv')
json_reads = [r for r in r_rows_all if 'episodes.json' in r.get('store','')]
assert json_reads, f'P4 FAIL: json.load from episodes.json not in R; stores={set(r["store"] for r in r_rows_all)}'
print('PASS P4: json.load read captured')

# --- P5: Path.unlink() deletion ---
omega_all = rows('Omega-regression.csv')
unlink_rows = [r for r in omega_all if 'log.json' in r.get('store','')]
assert unlink_rows, f'P5 FAIL: Path.unlink() not in Omega; got stores={set(r["store"] for r in omega_all if r["beta"]=="file")}'
print('PASS P5: Path.unlink() captured in Omega')
