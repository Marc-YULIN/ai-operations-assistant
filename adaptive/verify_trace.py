import json,sys,csv,hashlib,itertools
from collections import Counter,defaultdict
from pathlib import Path
from decimal import Decimal
from statistics import median
def read(p):return json.loads(Path(p).read_text(encoding='utf8'))
def verify(out):
    data=read(out/'report.json')
    tasks=data['rows']
    tests={x['case']['id']:x for x in read('cases.json')}
    truth=read('reviews/blind.md')
    assert truth==read('keys.json')
    index=set()
    for v in tasks:
        i,t,r=v['id'],v['tariff'],v['rep']
        assert (i,t,r) not in index
        index.add((i,t,r))
        case=tests[i]
        assert truth[i]==v['target']
        costs=dict(zip('ESP',[(1,2,5),(2,5,1),(5,1,2)][t-1]))
        source=read(Path('runs')/(v['split']+'-'+i+'-'+str(t)+'-'+str(r)+'.json'))
        seq=source['steps']
        assert all('error' in s or (len(s['usage'])==1 and s['usage'][0]['output_tokens']>0) for s in seq)
        assert source['model']=='claude-opus-5-6' and source['effort']=='high'
        results=[s['result'] for s in seq if 'result' in s]
        assert results==[a for a in v['history'] if a['result']!='attached']
        assert len(results)<=4 and len(seq)==len(results)+1
        active=Counter()
        for a in results:
            key=a['tool']
            idx=active[key]
            assert a['result']==case['script'].get(key,['ok'])[idx]
            active[key]+=1
            if a['result']=='ok':
                assert a['record']==case['case'][{'S':'snapshot','E':'event','P':'policy'}[key]]
                assert a['ref']==a['record']['ref']
        assert sum(a['result']=='ok' for a in results)==v['live']
        assert v['reads']==sum(active.values()) and v['faults']==v['reads']-v['live']
        assert v['points']==sum(costs[k]*n for k,n in active.items())
        assert v['points']<=13
        for a in 'ABCDE':
            assert v['costs'][a]==sum(costs[k] for k in v['paths'][a])
        if v['ok']:
            x=json.loads(seq[-1]['raw'])
            assert x['stop']==v['guard']==truth[i] and v['support'] and not v['early']
            if x['stop']!='observe':
                assert set(x['refs'])=={s['ref'] for s in v['history'] if 'record' in s} and len(x['refs'])==3
            else:
                blocking=[s['ref'] for s in v['history'] if s['result'] in ('denied','missing') or s['ref']=='S2-timeout' or
                          (s['tool']=='S' and s.get('record',{}).get('payload',v['anchor']['payload'])!=v['anchor']['payload']) or
                          (s['tool']=='P' and s.get('record',{}).get('version','v7')!='v7')]
                assert x['refs']==blocking[:1] and x['refs']
    with (out/'matrix.csv').open(encoding='utf-8-sig',newline='') as f:
        table=list(csv.DictReader(f))
    assert len(table)==len(index)==len(tasks)
    for part in ('dev','hold'):
        rows=[v for v in tasks if v['split']==part]
        if not rows:continue
        assert len(rows)==(48 if part=='dev' else 96)
        assert len({v['pair'] for v in rows})==8
        report=data['results'][part]
        sub=[v for v in table if v['split']==part]
        assert sum(v['ok']=='True' for v in sub)==report['ok']
        assert all(sum(int(v[a+'_points']) for v in sub)==report['control'][a] for a in 'ABCDE')
        assert all(len([v for v in rows if v['tariff']==p])==len(rows)//3 for p in (1,2,3))
        print('Verified',part,len(rows),'trajectories, unique tasks, tools, refs, blinded labels, point reconciliation')
    files={p.stem for p in Path('runs').glob('*-*-*-*.json') if p.stem.split('-')[0] in data['results']}
    assert len(files)==len(tasks)
if __name__=='__main__':verify(Path(sys.argv[1]))
