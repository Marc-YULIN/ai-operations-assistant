from core import *
from collections import Counter
import itertools,csv

def lower_bound(t,j):
    def visit(log):
        left,seen,block,finished,action=state(t,log)
        if finished:return points(log,j)
        return min(visit(log+[outcome(t,log,tool(a))]) for a in left)
    return visit(initial(t))

def compare(folder):
    d=read(folder/'report.json')
    cases={t['case']['id']:t for t in read('cases.json')}
    extra=[]
    for x in d['rows']:
        t=cases[x['id']]
        j=x['tariff']-1
        lb=lower_bound(t,j)
        assert all(lb<=x['costs'][a] for a in 'BCE')
        if x['ok']:assert lb<=x['points']
        extra.append(dict(split=x['split'],rep=x['rep'],id=x['id'],tariff=x['tariff'],group=x['group'],hindsight=lb,
                    AI=x['points'],cheap=x['costs']['C'],full=x['costs']['B'],optimal=x['costs']['E'],
                    AI_reads=x['reads'],cheap_reads=len(x['paths']['C']),full_reads=len(x['paths']['B']),
                    optimal_reads=len(x['paths']['E']),path_AI=x['paths']['D'],path_cheap=x['paths']['C'],
                    path_optimal=x['paths']['E'],expected_gap=x['delta'],observed_gap=x['points']-x['costs']['C'],
                    correct=x['ok'],extra_if_invalid=0 if x['ok'] else x['costs']['B']))
    with (folder/'paired-costs.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(extra[0]))
        w.writeheader()
        w.writerows(extra)
    for sp in ['dev','hold']:
        y=[a for a in extra if a['split']==sp]
        if not y:continue
        print(sp,dict((k,sum(a[k] for a in y)) for k in ['hindsight','AI','cheap','full','optimal','AI_reads','cheap_reads','full_reads','optimal_reads','extra_if_invalid']))
        print('D vs C win/draw/loss', [sum((a['observed_gap']>0)-(a['observed_gap']<0)==v for a in y) for v in (-1,0,1)])
        print('D vs E same path',sum(a['path_AI']==a['path_optimal'] for a in y))
        for j in range(1,4):
            print('T',j,[(k,sum(a[k] for a in y if a['tariff']==j)) for k in ('AI','cheap','full')])
        if sp=='hold':
            a=[x for x in y if x['rep']==1]
            b=[x for x in y if x['rep']==2]
            assert [(x['id'],x['tariff']) for x in a]==[(x['id'],x['tariff']) for x in b]
            print('same AI paths across repeats',sum(m['path_AI']==n['path_AI'] for m,n in zip(a,b)))
if __name__=='__main__':compare(Path(sys.argv[1]))
