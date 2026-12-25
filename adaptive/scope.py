from runner import *
from collections import Counter
from audit import inspect_path
def scope():
    for split in ['pilot','dev','hold']:
        jobs=assignments('dev' if split=='pilot' else split)
        if split=='pilot':jobs=jobs[:12]
        counts=Counter(t['group'] for t,j,r in jobs)
        assert set(counts)=={'cost','fault','missing','conflict'} and set(counts.values())=={len(jobs)//4}
        assert len(set(name(*job) for job in jobs))==len(jobs)
        for t,j,r in jobs:
            assert all('timeout' not in v or k=='S' for k,v in t['script'].items())
            assert t['case']['policy']['rule']==POLICY
            log,valid=baseline(t,j,'B')
            if valid!='observe':
                s=state(t,log)[1]
                ans=dict(state=next(k for k,v in PAIRS.items() if v==valid),action=valid,refs=[v['ref'] for v in s.values()])
                assert inspect_answer(pack(ans),s)['grounded']
                ans['refs'].pop()
                assert not inspect_answer(pack(ans),s)['grounded']
        print(split,dict(counts),'PASS scope, scripts, policy, required refs')
if __name__=='__main__':scope()
