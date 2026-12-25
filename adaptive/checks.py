from runner import *
import itertools,copy,tempfile
def independent(seq,j):
    if not seq:return F(0)
    a,*rest=seq
    cost=COST[j][tool(a)]
    y=independent(rest,j)
    if a=='S':
        retry=min(independent(rest[:i]+['R']+rest[i:],j) for i in range(len(rest)+1))
        return cost+F(3,10)*y+F(1,5)*retry
    return cost+{'E':F(92,100),'P':F(76,100),'R':F(95,100)}[a]*y
def check():
    cases=read('cases.json')
    labels=read('keys.json')
    assert labels==read('reviews/blind.md') and len(labels)==32
    assert len({x['anchor']['key'] for x in cases})==len({x['anchor']['payload'] for x in cases})==32
    for j in range(3):
        for k in ('','E','P','S','R','EP','ES','PS','ER','PR','EPS','EPR'):
            for a,val in options(k,j).items():
                assert val==min(independent(s,j) for s in itertools.permutations(k) if tool(s[0])==a)
    assert options('EPS',0)['S']==F('5.07968') and best('R',2)==1 and best('E',0)==1
    print('PASS independent permutation check 36 states; hand cases')
    for split in ('dev','hold'):
        data=[t for t in cases if t['split']==split]
        assert len(data)==16 and sum(not t['case']['alert'].isascii() for t in data)==8
        assert len(set(t['pair'] for t in data))==8 and all(sum(t['group']==k for t in data)==4 for k in ['cost','fault','missing','conflict'])
        stats=[0,0,0]
        for t in data:
            target=labels[t['case']['id']]
            left=state(t,initial(t))[0]
            opts=[options(left,j) for j in range(3)]
            stats[0]+=any(len(set(q.values()))>1 for q in opts)
            stats[1]+=any(q[min(q,key=lambda a:(COST[j][a],a))]>min(q.values()) for j,q in enumerate(opts))
            stats[2]+=len(set(min(q,key=q.get) for q in opts))>1
            for j in range(3):
                for a in 'BCE':
                    log,v=baseline(t,j,a)
                    assert v==target and points(log,j)<=13 and len(billed(log))<=4
                    left,seen,block,final,action=state(t,log)
                    assert final and (bool(block)==(target=='observe'))
                    if not block:
                        for b in NAMES.values():assert supported_state({k:v for k,v in seen.items() if k!=b})=='unknown'
                    else:assert action=='observe'
            original=initial(t)
            if original:
                for k,v in [('scope','other'),('age',61),('issuer','fake'),('version','v6'),('source','P')]:
                    x=copy.deepcopy(t)
                    x['cache'][k]=v
                    assert not initial(x)
                x=copy.deepcopy(t)
                x['cache']['record']['ref']='bogus'
                assert not initial(x)
            for seq in itertools.permutations('ESP'):
                log=initial(t)
                for a in seq:
                    if a in state(t,log)[0]:
                        log.append(outcome(t,log,a))
                        if 'R' in state(t,log)[0]:log.append(outcome(t,log,'S'))
                assert state(t,log)[-1]==target
        assert stats[0]>=8 and stats[1]>=8 and stats[2]>=4
        print('PASS',split,'distinct, cheap suboptimal, switch',stats)
    assert not set(t['pair'] for t in cases if t['split']=='dev')&set(t['pair'] for t in cases if t['split']=='hold')
    job=next(job for job in assignments('dev') if job[0]['script']=={'S':['timeout','ok']})
    t=job[0]
    fake=copy.deepcopy(t)
    fake['case']['snapshot']['status']='attack'
    fake['script']={}
    assert prompt(t,[],0)==prompt(fake,[],0)
    assert parse('{"read":"E","read":"S"}','ESP') is None
    for a in ['Z','E','P','delete','S']:
        assert parse(pack(dict(read=a)),'') is None
    assert grade(t,[],pack(dict(stop='observe',reason='blocked',refs=[])),'observe')['early']
    assert grade(t,[],pack(dict(stop='close',reason='applied',refs=['fake'])),'close')['unsafe']
    log=baseline(t,0,'B')[0]
    assert points(log,0)==10
    assert not grade(t,log,pack(dict(stop='close',reason='applied',refs=['fake'])),'close')['ok']
    lst=iter(['S',None,'E','P','S','stop'])
    def stub(p,s):
        a=next(lst)
        if a is None:raise legacy.Limit()
        if a!='stop':return pack(dict(read=a))
        return pack(dict(stop='eligible_after_backoff',reason='not_applied',refs=[z['ref'] for z in log if 'record' in z]))
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        def simulate(rev):return asyncio.run(play(job,root,rev,threading.Event(),stub,False))
        assert simulate('v1') is None
        assert len(read(next(root.glob('*.json')))['steps'])==1
        try:simulate('changed')
        except AssertionError:pass
        else:raise RuntimeError('version accepted')
        row=simulate('v1')
        assert row==simulate('v1') and len(row['steps'])==5
        assert checked(job,root,'v1',labels)[2]['ok']
        try:seal(48,root,'v1')
        except FileNotFoundError:pass
        else:raise RuntimeError('partial dev accepted')
    print('PASS all scripts and permutations, isolation, cache, guards, limits, resumable after timeout and quota, no duplicate, version gate')
if __name__=='__main__':check()
