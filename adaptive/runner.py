from core import *
import asyncio,time,concurrent.futures,threading,datetime as dt,random,os
from collections import Counter
from contextlib import nullcontext
if not __debug__:raise RuntimeError('Assertions required')
legacy.OPTIONS[legacy.OPTIONS.index(legacy.SYSTEM)]=SYSTEM
def revision():
    paths=['cases.json','keys.json','plan.md','core.py','runner.py','audit.py','checks.py','protocol.md',
           'lab/src/Program.cs','lab/src/IncidentTools.csproj','lab/src/packages.lock.json','lab/global.json']
    paths+=sorted(p.as_posix() for p in Path('lab/pilot').glob('*.py'))
    return digest({k:hashlib.sha256(Path(k).read_bytes()).hexdigest() for k in paths})
def now():return dt.datetime.now(dt.timezone.utc).isoformat()
def assignments(split):
    data=[t for t in read('cases.json') if t['split']==split]
    if split=='dev':
        pilot=[next(t for t in data if t['pair']==k and t['case']['id'] in read('keys.json')) for k in [0,2,4,6]]
        data=pilot+[t for t in data if t not in pilot]
    assert len(data)==16
    return [(t,j,r) for r in range(1,2 if split=='dev' else 3) for t in data for j in range(3)]
def name(t,j,r):return f"{t['split']}-{t['case']['id']}-{j+1}-{r}"
def validate(t,j,row):
    log=initial(t)
    for i,s in enumerate(row['steps']):
        assert digest(prompt(t,log,j))==s['input']
        x=parse(s['raw'],state(t,log)[0])
        if x and 'read' in x:
            assert s['result']==outcome(t,log,x['read'])
            log.append(s['result'])
        else:assert i==len(row['steps'])-1 and row['complete'] and 'result' not in s
    assert len(row['steps'])==len(billed(log))+int(row['complete'])<=5
    return log

async def play(job,root,rev,halt,ask=legacy.ask,live=True):
    t,j,r=job
    id=name(*job)
    path=root/(id+'.json')
    row=read(path) if path.exists() else dict(id=id,rev=rev,start=now(),steps=[],complete=False,model=legacy.MODEL,effort=legacy.EFFORT)
    assert row['rev']==rev and row['id']==id
    log=validate(t,j,row)
    if row['complete']:return row
    async with (Reader(t['case']) if live else nullcontext()) as reader:
        while not row['complete']:
            if halt.is_set():return
            query=prompt(t,log,j)
            s=dict(input=digest(query),usage=[],at=now())
            start=time.perf_counter()
            try:s['raw']=ask(query,s)
            except legacy.Limit:
                halt.set()
                save(root/(id+'.quota'),dict(id=id,time=now(),steps=len(row['steps']),revision=rev))
                return
            except legacy.ModelFailure as e:
                s.update(raw='',error=str(e))
            x=parse(s['raw'],state(t,log)[0])
            if x and 'read' in x:
                a=x['read']
                result=outcome(t,log,a)
                if 'record' in result and live:
                    v=await reader.read(TOOLS_BY[a])
                    assert v==result['record']
                    result['record']=v
                log.append(result)
                s['result']=result
            else:row.update(complete=True,end=now())
            s['seconds']=round(time.perf_counter()-start,4)
            row['steps'].append(s)
            save(path,row)
    return row

def checked(job,root,rev,labels):
    t,j,r=job
    row=read(root/(name(*job)+'.json'))
    assert row['id']==name(*job) and row['complete'] and row['rev']==rev
    assert row['model']=='claude-opus-5-6' and row['effort']=='high'
    log=validate(t,j,row)
    return row,log,grade(t,log,row['steps'][-1]['raw'],labels[t['case']['id']])
def seal(n,root,rev):
    labels=read('keys.json')
    rows=[]
    for job in assignments('dev')[:n]:
        row,log,g=checked(job,root,rev,labels)
        if not g['ok']:raise RuntimeError((row['id'],g))
        rows.append(row)
    return digest(rows)
def main(stage):
    root=Path('runs')
    rev=revision()
    lock=root/'version'
    if not lock.exists():
        assert not list(root.glob('*.json'))
        save(lock,rev)
    assert read(lock)==rev
    freeze=root/'freeze.json'
    if stage=='freeze':
        assert not freeze.exists() and not list(root.glob('hold-*.json'))
        save(freeze,dict(revision=rev,dev=seal(48,root,rev),time=now()))
        print('frozen',rev)
        return
    if stage=='hold':
        gate=read(freeze)
        assert gate['revision']==rev and gate['dev']==seal(48,root,rev)
    elif stage=='dev':seal(12,root,rev)
    if stage!='hold':assert not freeze.exists()
    jobs=assignments('hold' if stage=='hold' else 'dev')
    if stage=='pilot':jobs=jobs[:12]
    halt=threading.Event()
    labels=read('keys.json')
    count=0
    def runjob(job):
        if halt.is_set():return
        try:return asyncio.run(play(job,root,rev,halt))
        except Exception:
            halt.set()
            raise
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        futures={pool.submit(runjob,job):job for job in jobs}
        for f in concurrent.futures.as_completed(futures):
            row=f.result()
            if not row:continue
            job=futures[f]
            g=checked(job,root,rev,labels)[2]
            count+=1
            print(count,'/',len(jobs),row['id'],len(row['steps']),g['ok'] if stage!='hold' else 'saved',flush=True)
            if stage!='hold' and not g['ok']:halt.set()
    if halt.is_set():raise SystemExit('HALTED: inspect quota or development exception')
    if stage!='hold':seal(len(jobs),root,rev)
    print('PASS',stage,count)
if __name__=='__main__':
    assert sys.argv[1] in ['pilot','dev','freeze','hold'] and sys.argv[2]=='--live'
    main(sys.argv[1])
