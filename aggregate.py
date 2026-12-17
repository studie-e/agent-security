"""Evidence-only aggregation shared by Python and JS. No inferred risk score."""
import csv
import json
from pathlib import Path


def store_key(row):
    """Admit only static keys produced by the supported query packs."""
    backend, store = row["beta"], row["store"]
    def concrete(value):
        return value.strip().lower() not in {"", "-", "?", "unknown", "unresolved"}

    if backend == "sql" and store.startswith("db:lit:"):
        database, _, table = store[7:].rpartition(":table:")
        if concrete(database) and concrete(table):
            return backend, store
    prefix = {"file": "lit:", "sql": "table:", "vector": "coll:"}.get(backend)
    if prefix and store.startswith(prefix) and concrete(store[len(prefix):]):
        return backend, store
    return None


def aggregate(directory, language):
    out = Path(directory)
    required = ['W','R','K','Omega','StoreFlow']
    data, missing = {}, []
    for name in required:
        path = out/(name+'.csv')
        if not path.exists():
            missing.append(name)
            data[name] = []
        else:
            with path.open(encoding='utf-8-sig',newline='') as f:
                data[name] = list(csv.DictReader(f))
    w,r,k,om,sf = [data[n] for n in required]
    consumed = {store_key(x) for x in r if x['to_llm']=='1'}
    candidates = (consumed & {store_key(x) for x in w}) - {None}
    delete_matches = candidates & {store_key(x) for x in om}
    unique = {(x['l'],x['fn'],x['beta'],x['store'],x['sigma']) for x in w}
    n_reads_to_llm = sum(x['to_llm']=='1' for x in r)
    if missing:
        confidence = 'low-incomplete'
    elif not candidates and (len(w) > 0 or len(r) > 0):
        confidence = 'low-no-llm-flow-established'
    else:
        confidence = 'partial'
    extra_notes = []
    if not candidates and len(r) > 0 and n_reads_to_llm == 0:
        extra_notes.append(
            f'All {len(r)} detected reads have to_llm=0; memory_stores=[] means flow to LLM was not established (e.g. dynamic dispatch/forwarding), not that the agent has no memory.'
        )
    result = {
        'language':language, 'status':'incomplete' if missing else 'partial-evidence',
        'analysis_confidence':confidence,
        'missing_queries':missing, 'Delta':None, 'Gamma':None, 'Omega':None,
        'Lambda':None, 'Lambda_prime':None,
        'memory_stores':sorted(':'.join(x) for x in candidates),
        'store_identity_level':'static keys only; runtime identity and scope not proven',
        'observed_delete_matches':sorted(':'.join(x) for x in delete_matches),
        'n_writes':len(w), 'n_unique_write_sites':len(unique),
        'n_memory_writes':sum(store_key(x) in candidates for x in w),
        'n_reads':len(r), 'n_reads_to_llm':n_reads_to_llm,
        'n_compression_candidates':len(k), 'n_delete_candidates':len(om),
        'cross_store_flows':sorted({(x['from_store'],x['to_store']) for x in sf
            if x['from_store'] != x['to_store'] and
            x.get('flow_kind','memory->write') == 'memory->write' and
            tuple(x['from_store'].split(':',1)) in candidates and
            tuple(x['to_store'].split(':',1)) in candidates}),
        'limitations':[
            'No path found is not proof of absence. Unknown is not safe or zero.',
            'Static-key matches are candidates, not runtime consumes or same-object proof.',
            'Channels, auth, prompt role, filtering and deletion coverage are not fully verified.',
            'No whole-agent architecture or risk score is inferred from incomplete observations.',
            'Counts are CSV rows and unique sink keys, not independent mechanisms or vulnerabilities.'
        ] + extra_notes,
        'W':[dict(x,memory=int(store_key(x) in candidates),Lambda_i=None,Lambda_prime_i=None) for x in w]
    }
    (out/'A.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='W'},ensure_ascii=False,indent=2))
    return result
