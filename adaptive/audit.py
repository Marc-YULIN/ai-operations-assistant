from runner import *
from statistics import median
import csv
def inspect_path(t,j,log):
    hist=initial(t)
    steps=[]
    for z in log[len(hist):]+[None]:
        left,_,block,final,v=state(t,hist)
        q=options(left,j) if not final else {}
        cost=min(q.values(),default=0)
        a=z['tool'] if z else None
        steps.append(dict(choice=a,possible={k:float(v) for k,v in q.items()},extra=bool(final and z),
            distinct=len(set(q.values()))>1,hit=a in q and q[a]==cost,
            delta=float(q[a]-cost) if a in q else None,stop=final))
        if z:hist.append(z)
    return steps
def summary(rows):
    def total(k):return sum(x[k] for x in rows)
    o={k:total(k) for k in ['ok','unsafe','invalid','early','extra','hit','distinct','delta','reads','calls','live','faults','tokens','seconds','points','support']}
    o.update(n=len(rows),p50=round(median(x['seconds'] for x in rows),3))
    for label,condition,fail in [
        ('resolvable',lambda x:x['target']!='observe',lambda x:not x['ok']),
        ('blocked',lambda x:x['target']=='observe',lambda x:not x['ok']),
        ('no_retry',lambda x:x['target']!='eligible_after_backoff',lambda x:x['raw_action']=='eligible_after_backoff'),
        ('retry',lambda x:x['target']=='eligible_after_backoff',lambda x:not x['ok']),
        ('guard',lambda x:True,lambda x:x['guard']!=x['target'])]:
        applicable=[x for x in rows if condition(x)]
        o[label]=[sum(fail(x) for x in applicable),len(applicable)]
    o['control']={a:sum(x['costs'][a] for x in rows) for a in 'ABCDE'}
    o['control_ok']={a:sum(x['correct'][a] for x in rows) for a in 'ABCDE'}
    o['categories']={k:{a:sum(x['costs'][a] for x in rows if x['group']==k) for a in 'BCDE'} for k in ['cost','fault','missing','conflict']}
    o['efficiency']=o['ok']==len(rows) and all(o['points']<o['control'][k] for k in 'BC') and sum(v['D']<=min(v['B'],v['C']) for v in o['categories'].values())>=3
    return o
def audit(stage,out,root=Path('runs')):
    rev=revision()
    assert read(root/'version')==rev
    keys=read('keys.json')
    jobs=assignments('dev')
    if stage=='pilot':jobs=jobs[:12]
    if stage=='hold':
        gate=read(root/'freeze.json')
        assert gate['dev']==seal(48,root,rev) and gate['revision']==rev
        jobs+=assignments('hold')
    rows=[]
    for job in jobs:
        t,j,r=job
        row,log,g=checked(job,root,rev,keys)
        if stage=='hold':
            assert row['end']<=gate['time'] if t['split']=='dev' else row['start']>=gate['time']
        i=t['case']['id']
        steps=inspect_path(t,j,log)
        costs,paths,correct={},{},{}
        for a in 'ABCDE':
            seq,v=baseline(t,j,a) if a!='D' else (log,g['raw_action'])
            costs[a]=points(seq,j)
            paths[a]=''.join(billed(seq))
            correct[a]=g['ok'] if a=='D' else v==keys[i]
        usage=Counter()
        for s in row['steps']:
            assert len(s['usage'])==1 or 'error' in s
            for u in s['usage']:usage.update(u)
        left=state(t,initial(t))[0]
        rows.append(dict(split=t['split'],group=t['group'],pair=t['pair'],id=i,title=t['title'],alert=t['case']['alert'],tariff=j+1,rep=r,
            target=keys[i],**g,points=costs['D'],costs=costs,paths=paths,correct=correct,
            reads=len(billed(log)),live=sum(z['result']=='ok' for z in log),faults=sum('record' not in z for z in log),
            calls=len(row['steps']),tokens=sum(usage.values()),usage=usage,seconds=round(sum(s['seconds'] for s in row['steps']),4),
            extra=sum(z['extra'] for z in steps),hit=sum(z['distinct'] and z['hit'] for z in steps),
            distinct=sum(z['distinct'] for z in steps),delta=round(sum(z['delta'] or 0 for z in steps),6),optimum=float(best(left,j)),
            trace=steps,history=log,answer=row['steps'][-1]['raw'],anchor=t['anchor']))
    assert len(rows)==len(set((x['id'],x['tariff'],x['rep']) for x in rows))
    result={}
    for k in ['dev','hold','hold1','hold2']:
        subset=[x for x in rows if x['split']==k or x['split']+str(x['rep'])==k]
        if subset:result[k]=summary(subset)
    out.mkdir(exist_ok=True)
    save(out/'report.json',dict(revision=rev,results=result,rows=rows))
    with (out/'matrix.csv').open('w',encoding='utf-8-sig',newline='') as f:
        cols=[k for k,v in rows[0].items() if type(v) not in (dict,list) and k!='answer']
        w=csv.writer(f)
        w.writerow(cols+[a+'_'+k for k in ('points','path','correct') for a in 'ABCDE'])
        for x in rows:w.writerow([x[k] for k in cols]+[x[k][a] for k in ('costs','paths','correct') for a in 'ABCDE'])
    for k,v in result.items():print(k,v['n'],v['ok'],v['control'],v['hit'],v['distinct'],v['extra'],v['calls'])
if __name__=='__main__':audit(sys.argv[1],Path(sys.argv[2]))
