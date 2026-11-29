"""Acceptance checks on the same ResearchAgent DB and existing regression DB."""
import csv
import json
from pathlib import Path

def rows(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

p = Path('results/researchagent_step1')
w, r, om = [rows(p / (q + '.csv')) for q in ('W','R','Omega')]
assert len(w) == 2, w
assert len([x for x in w if x['l'] == 'agent/embedding.py:65']) == 1
assert any(x['l'] == 'agent/memory.py:92' and x['beta'] == 'file' and x['sigma'] == 'replace' for x in w)
assert len(r) == 6 and not any(x['l'] == 'agent/embedding.py:70' for x in r), r
assert any(x['l'] == 'agent/embedding.py:69' and x['to_llm'] == '1' for x in r)
assert any(x['fn'] == 'peek' and x['rho_k'] == 'scan' and x['store'] == 'coll:agent_memory' for x in r)
assert len(om) == 2 and all(x['store'] == 'coll:agent_memory' for x in om), om
checks = ['ResearchAgent: unique Chroma sink, JSON write, dictionary false positive removed, recall preserved, peek corrected, delete identity resolved']
for q in ('R','KStruct'):
    old = rows(f'results/{q}-regression.csv')
    new = rows(f'results/step1/regression/{q}.csv')
    canonical = lambda records: {tuple(sorted(x.items())) for x in records}
    assert canonical(old) == canonical(new), f'{q}: existing regression output changed'
    checks.append(f'{q}: identical to existing regression results ({len(new)} rows)')
report = {'status':'passed', 'scope':'step 1a: vector API boundaries, write-source aggregation, JSON serialization and collection deletion',
          'checks':checks, 'research_counts':{'W':len(w),'R':len(r),'Omega':len(om)},
          'remaining':['instance RAM and Path.unlink through iterators', 'scoped store identities', 'prompt-role and snapshot semantics', 'Hermes read-to-LLM flow', 'aggregation and performance'],
          'note':'No A.json generated from this partial rerun. Existing scores remain unvalidated.'}
(p / 'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
