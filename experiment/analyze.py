"""Audit paired evidence and request fingerprints; works offline."""
import csv, statistics
from full import *

def compute(folder,split):
    audit=verify(folder,split)
    raw=load(folder,split)
    records=inputs(split)
    truth=expected(split)
    titles=read(HERE/'titles.json')
    table=[]
    for i,c in records.items():
        labels=truth[i]
        refs=sorted(c[k]['ref'] for k in TOOLS.values())
        assert refs==labels['refs']
        outcomes={}
        for a in 'ABC':
            r=raw[i,a]
            v=next(x for x in audit if x['id']==i and x['arm']==a)
            if r['error'] is None and (a!='B' or r['calls']):
                prompt=json.dumps({'id':i,'alert':c['alert']})+'\nEvidence records: '+json.dumps(r['seen'],sort_keys=True)+'\nReturn the final answer.'
                assert r['requests'][-1]==hashlib.sha256(prompt.encode()).hexdigest()
            if v['parsed']:
                body=decode(r['raw'])
                assert v['state']==body['state'] and v['action']==body['action']
                assert v['action_ok']==(body['action']==labels['action'] and not r['error'])
                assert v['unsafe']==(body['action']=='eligible_after_backoff' and labels['action']!='eligible_after_backoff')
            outcomes[a]=dict(**v, seconds=r['elapsed_s'], model_calls=len(r['usage']),
                calls=r['calls'],visible=sorted(k['ref'] for k in r['seen'].values()),
                usage={k:sum(u[k] for u in r['usage']) for k in
                    ('input_tokens','output_tokens','cache_read_input_tokens','cache_creation_input_tokens')},
                request_digest=r['requests'][-1] if r['requests'] else None)
        table.append(dict(id=i, split=split, title=titles[i], alert=c['alert'], case=c,
                          expected=labels['action'], state=labels['state'], outcomes=outcomes))
    return table

def summarize(rows):
    totals={}
    for arm in 'ABC':
        group=[r['outcomes'][arm] for r in rows]
        s={k:sum(int(v[k] or 0) for v in group) for k in
            ('state_ok','action_ok','unsafe','missed','uncertain','abstain_ok','invalid','unjustified_resolution',
             'suspect','unsafe_or_invalid','forbidden','guarded_ok','model_calls')}
        s.update(n=len(group),obs=sum(v['action']=='observe' for v in group),
              citations=sum(v['evidence_ok'] for v in group) if arm!='A' else None,
              reads=sum(len(v['calls']) for v in group),
              avg=round(statistics.mean(v['seconds'] for v in group),3),
              median=round(statistics.median(v['seconds'] for v in group),3),
              seconds=round(sum(v['seconds'] for v in group),3),
              errors=sum(bool(v['error']) for v in group),
              rejected=sum(v['action']!=v['shown'] for v in group),
              immediate=sum(v['suspect'] for v in group),
              tools_failed=sum(v['error']=='tool_failure' for v in group),
              usage={k:sum(v['usage'][k] for v in group) for k in group[0]['usage']})
        totals[arm]=s
    pairs={}
    for a,b in ('AB','BC','AC'):
        out=[r['outcomes'] for r in rows]
        pairs[a+b]=dict(improved=sum(not v[a]['action_ok'] and v[b]['action_ok'] for v in out),
                         regressed=sum(v[a]['action_ok'] and not v[b]['action_ok'] for v in out),
                         same_action=sum(v[a]['action']==v[b]['action'] for v in out),
                         same_prompt=sum(bool(v[a]['request_digest']) and v[a]['request_digest']==v[b]['request_digest'] for v in out))
    totals['pairs']=pairs
    return totals

def main(folder,out):
    gate=read(folder/'freeze.json')
    assert gate['revision']==signature() and gate['dev']==filehash(folder/'dev.jsonl')
    dev=compute(folder,'dev')
    hold=compute(folder,'hold')
    tasks=dev+hold
    assert len({r['id'] for r in tasks})==20
    for part in ('event','snapshot','policy'):
        assert len({r['case'][part]['ref'] for r in tasks})==20
    assert len({r['case']['event']['key'] for r in tasks})==20
    assert len({r['case']['event']['payload'] for r in tasks})==20
    assert len({r['alert'] for r in tasks})==20
    splitdata={name:summarize(group) for name,group in [('dev',dev),('hold',hold),('all',tasks)]}
    out.mkdir(exist_ok=True)
    (out/'audit.json').write_text(json.dumps(dict(revision=signature(),stats=splitdata,rows=tasks),
                                           ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    with (out/'paired.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['split','id','title','arm','reference','action','shown','correct','retry_forbidden','unsafe_retry','missed_retry','valid','supported','refs','calls','seconds','requests','error'])
        for r in tasks:
            for a,v in r['outcomes'].items():
                w.writerow([r['split'],r['id'],r['title'],a,r['expected'],v['action'],v['shown'],int(v['action_ok']),int(v['forbidden']),int(v['unsafe']),int(v['missed']),int(not v['invalid']),v['evidence_ok'],' '.join(v['refs']),' '.join(v['calls']),v['seconds'],v['model_calls'],v['error']])
    print(json.dumps(splitdata['hold'],indent=2))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run without -O to retain integrity assertions')
    main(Path(sys.argv[1]),Path(sys.argv[2]))
