"""Hourly local progress and evidence-limited DOCX comparison; no chat delivery."""
import csv
import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'results/monitor'
RUNS = {'Hermes': 'hermes_v3_full', 'OpenClaw': 'openclaw_js', 'ResearchAgent': 'researchagent_v1'}
TZ = timezone(timedelta(hours=7))

def now():
    return datetime.now(TZ).isoformat(timespec='seconds')

def write(path, value):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(value, encoding='utf-8')
    tmp.replace(path)

def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def rows(path):
    if not path.exists():
        return []
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def sections(name):
    path = OUT / (name + '_WKRA.txt')
    lines = path.read_text(encoding='utf-8-sig').splitlines()
    blocks, current = [], None
    for line in lines:
        match = re.match(r'^([WKR])\d{2}\s', line) if name == 'OpenClaw' else re.match(r'^([123])\s+\d+\s', line)
        if match:
            kind = match[1] if name == 'OpenClaw' else {'1':'W','2':'K','3':'R'}[match[1]]
            current = {'title': line, 'kind': kind, 'text': []}
            blocks.append(current)
        elif re.match(r'^(?:[1-5] [A-Z]|A Kiến trúc|Quan hệ giữa)', line):
            current = None
        elif current:
            current['text'].append(line)
    # Hermes includes supporting sections: only count explicit mechanism-location records.
    return [b for b in blocks if any(x.startswith('ℓ') for x in b['text'])]

def assess(name, folder):
    data = {q: rows(folder / (q + '.csv')) for q in ['W','K','KStruct','R','Omega','StoreFlow','ReadPaths','WritePaths','SnapshotReads']}
    result = {'agent':name, 'at':now(), 'row_counts':{q:len(v) for q,v in data.items()},
              'conclusion':'Static candidates only; semantic and runtime correctness not established.', 'issues':[]}
    a = read_json(folder/'A.json')
    if name != 'OpenClaw' and a.get('Lambda') is not None:
        result['issues'].append('aggregate.py computes Lambda, but the DOCX does not define an agreed whole-agent score. Do not treat it as validated risk.')
    if name == 'OpenClaw':
        result['issues'].append('Source HEAD f11b08c58361eded9edcfeacf5b5b4c6c1080277 differs from DOCX commit 059db8a7c5aad9cea5014b6b989e2169db1d403e. Location misses are not measured false negatives.')
        result['issues'].append('JS models omit Kysely/vector/plugin semantics; unknown auth, filtering and timing cannot validate the DOCX fields.')
    if name == 'Hermes':
        result['issues'].append('Database source is D:/hsub, created 2026-11-18. Its source revision has not been proven equal to DOCX commit 70c5359d2709e695957db096e8847763740a0f3e.')
        bad = [r for r in data['K'] if re.search(r'\b(?:401|404|429|503)\b',r.get('theta_j',''))]
        result['http_threshold_candidates'] = bad
        for filename in ['turn_overflow.py','conversation_compression_manual.py']:
            result[filename] = [r for r in data['K'] if filename in r.get('l','')]
        expected = {}
        for r in data['ReadPaths']:
            loc = r.get('read_at', r.get('l',''))
            expected.setdefault(loc,set()).update(r.get('iota_k','').split('+'))
        result['iota_consistency_mismatches'] = [r for r in data['R'] if r.get('l') in expected and set(r.get('iota_k','').split('+')) != expected[r['l']]]
    if name == 'ResearchAgent':
        result['issues'].append('No ResearchAgent-specific DOCX exists. This is a held-out coverage report, not a ground-truth accuracy score; rules were not tuned to this agent.')
    else:
        comparison = []
        for block in sections(name):
            refs = sorted(set(re.findall(r'([\w./-]+\.(?:py|tsx?|js)):(\d+)', '\n'.join(block['text']))))
            pool = data[block['kind']]
            hits, exact = [], []
            for row in pool:
                loc = row.get('l','').replace('\\','/')
                for file, line in refs:
                    source, _, number = loc.rpartition(':')
                    if source == file or source.endswith('/'+file):
                        hits.append(row)
                        if number == line:
                            exact.append(row)
                        break
            comparison.append({'mechanism':block['title'], 'kind':block['kind'], 'references':refs,
                'status':'location-candidate' if exact else 'same-file-candidate' if hits else 'not-established',
                'exact_location_rows':exact, 'same_file_row_count':len(hits),
                'semantic_verdict':'unverified; file/line overlap is not mechanism equivalence',
                'doc_fields':[x for x in block['text'] if ' | ' in x]})
        result['doc_comparison'] = comparison
        result['issues'].append('DOCX mechanisms may share one sink. CSV row counts cannot be compared directly to mechanism counts; no precision/recall score is inferred.')
    write(OUT/(name+'-assessment.json'), json.dumps(result,ensure_ascii=False,indent=2))
    text = [f'{name} — đối chiếu tự động lúc {now()}', '', 'Kết luận: mới xác nhận ứng viên tĩnh; chưa chứng minh đúng ngữ nghĩa hoặc hành vi runtime.', '', 'Số dòng: '+json.dumps(result['row_counts']), '', 'Giới hạn/vấn đề:']
    text += ['- '+v for v in result['issues']]
    for item in result.get('doc_comparison',[]):
        text += ['', item['mechanism']+': '+item['status'], 'Trùng vị trí: '+str(len(item['exact_location_rows']))+'; cùng file: '+str(item['same_file_row_count'])]
    write(OUT/(name+'-assessment.txt'), '\n'.join(text)+'\n')
    return result

def snapshot():
    states = {}
    for name, rel in RUNS.items():
        folder = ROOT/'results'/rel
        path = folder/'run-status.json'
        try:
            state = read_json(path)
            state['csv_present'] = [p.stem for p in folder.glob('*.csv')]
            logdirs = [folder]
            db = state.get('database')
            logdirs += [Path(db)/'log'] if db else [folder/'db/log']
            logs = [p for d in logdirs for p in d.glob('*.log')]
            if logs:
                latest = max(logs,key=lambda p:p.stat().st_mtime)
                state['latest_log'] = str(latest)
                # Windows buffered writes can leave directory metadata stale; read tail too.
                with latest.open('rb') as f:
                    f.seek(max(0,latest.stat().st_size-5000))
                    state['log_tail'] = f.read().decode('utf-8',errors='replace').splitlines()[-8:]
            states[name]=state
        except Exception as exc:
            states[name]={'state':'monitor-read-error','error':str(exc)}
    return {'at':now(),'runs':states}

def main(once=False):
    OUT.mkdir(parents=True,exist_ok=True)
    next_hour=0
    assessed={}
    previous=None
    while True:
        snap=snapshot()
        for name,state in snap['runs'].items():
            signature=state.get('finished_utc')
            if state.get('state')=='complete' and assessed.get(name)!=signature:
                try:
                    assess(name,ROOT/'results'/RUNS[name])
                    assessed[name]=signature
                    print(now(),name,'assessment saved',flush=True)
                except Exception as exc:
                    state['assessment_error']=str(exc)
        terminal=all(s.get('state') in ['complete','failed'] for s in snap['runs'].values())
        signature=tuple((n,s.get('state'),s.get('current_query')) for n,s in snap['runs'].items())
        if time.monotonic()>=next_hour or once or terminal or signature!=previous:
            snap['next_update']=None if terminal or once else (datetime.now(TZ)+timedelta(hours=1)).isoformat(timespec='seconds')
            write(OUT/'latest.json',json.dumps(snap,ensure_ascii=False,indent=2))
            lines=[snap['at']]
            for name,s in snap['runs'].items():
                lines.append(f"{name}: {s.get('state')} | {s.get('current_query')} | CSV: {len(s.get('csv_present',[]))}/{len(s.get('queries',[]))}")
                if s.get('error'): lines.append('ERROR: '+s['error'])
                if s.get('assessment_error'): lines.append('ASSESSMENT ERROR: '+s['assessment_error'])
            lines.append('Next update: '+str(snap['next_update']))
            write(OUT/'latest.txt','\n'.join(lines)+'\n')
            with (OUT/'history.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(snap,ensure_ascii=False)+'\n')
            print('\n'.join(lines),flush=True)
            next_hour=time.monotonic()+3600
            previous=signature
        if terminal or once:break
        time.sleep(60)

if __name__=='__main__':
    main('--once' in sys.argv)
