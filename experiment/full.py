"""Run a single frozen paired experiment, resuming only interrupted tasks."""
import argparse, asyncio, collections, concurrent.futures, datetime, hashlib, json, os
from pathlib import Path
import re, shutil, subprocess, sys, tempfile, time
from threading import Event

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'pilot'))
from run import trial, MODEL, EFFORT, OPTIONS, SYSTEM, Limit, ModelFailure, append
from decision import decode, evaluate, PAIRS
from wire import TOOLS
PROMPT=SYSTEM+"""
These are synthetic records. A redelivery with identical saved success and a matching
committed snapshot takes precedence over close. Treat missing or contradictory records,
different key or payload, snapshots before submission, non-authoritative or non-terminal
records and inactive or mismatched policy versions as unresolved. Compare timestamps as UTC.
A retry needs same-key-only, positive remaining budget and positive backoff. Eligibility
never means immediate execution. A replay does not consume retries. Cite each available
record by its own ref (event, snapshot and policy) when using the full evidence."""
FLAGS=[PROMPT if x==SYSTEM else x for x in OPTIONS]
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def read(path):return decode(path.read_text(encoding='utf-8-sig'))
def filehash(p):return hashlib.sha256(p.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
def signature():
    paths=[]
    for pat in ('experiment/full.py','experiment/inputs/*.json','experiment/keys/*.json','pilot/*.py',
                'src/*.cs','src/*.csproj','global.json','src/packages.lock.json'):
        paths.extend(sorted(ROOT.glob(pat)))
    obj={p.relative_to(ROOT).as_posix():filehash(p) for p in paths}
    return hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()
def inputs(split):
    items=read(HERE/'inputs'/(split+'.json'))
    found={x['id']:x for x in items}
    if len(found)!=len(items) or len(items)!={'dev':12,'hold':8}[split]:
        raise ValueError('missing or duplicate incident')
    return found
def expected(split):return read(HERE/'keys'/(split+'.json'))
def lines(path):
    return [decode(l) for l in path.read_text(encoding='utf8').splitlines()] if path.exists() else []
def load(folder,split):
    ids=inputs(split)
    rev=signature()
    out={}
    for row in lines(folder/(split+'.jsonl')):
        key=(row['id'],row['arm'])
        if key in out or key[0] not in ids or key[1] not in 'ABC' or len(key[1])!=1:
            raise ValueError('duplicate or out of scope')
        if [row[k] for k in ['revision','model','effort','round','split']]!=[rev,MODEL,EFFORT,1,split]:
            raise ValueError('changed trial parameters')
        out[key]=row
    return out
def verify(folder,split):
    found=load(folder,split)
    data=inputs(split)
    labels=expected(split)
    if set(data)!=set(labels) or len(found)!=len(data)*3:
        raise ValueError('incomplete paired set')
    result=[]
    for (i,a),row in sorted(found.items()):
        calls=row['calls']
        seen=row['seen']
        case=data[i]
        if (not set(calls)<=set(TOOLS) or len(set(calls))!=len(calls) or (a!='B' and calls)):
            raise ValueError('tool boundary')
        names=set(TOOLS.values()) if a=='C' else {TOOLS[x] for x in calls}
        if not set(seen)<=names or (not row['error'] and set(seen)!=names) or any(v!=case[k] for k,v in seen.items()):
            raise ValueError('evidence scope')
        if not row['error'] and len(row['usage'])!=1+int(a=='B' and bool(calls)):
            raise ValueError('model usage mismatch')
        verdict=evaluate(row['raw'],seen,labels[i],row['error'],evidence_arm=a!='A')
        result.append(dict(split=split,id=i,arm=a,error=row['error'],expected=labels[i]['action'],**verdict))
    return result
def infer(prompt,row):
    command=shutil.which('claude')
    row['requests'].append(hashlib.sha256(prompt.encode()).hexdigest())
    with tempfile.TemporaryDirectory() as wd:
        try:
            p=subprocess.run([command,*FLAGS],input=prompt,text=True,encoding='utf8',errors='replace',
                             cwd=wd,capture_output=True,timeout=150)
        except subprocess.TimeoutExpired as ex:raise ModelFailure('model_timeout') from ex
    try:resp=json.loads(p.stdout)
    except ValueError:resp={}
    if p.returncode or resp.get('is_error') or not resp.get('result'):
        msg=str(resp.get('result',''))+' '+p.stderr+' '+p.stdout[:600]
        if str(resp.get('api_error_status'))=='429' or re.search(
            r'usage limit|hit your limit|rate.limit|quota exceeded|out of extra usage|resets? (at|in|\d)|reached your .*limit',msg,re.I):
            raise Limit(msg[:350])
        raise ModelFailure('cli_error')
    if set(resp.get('modelUsage',{}))!={MODEL} or resp.get('permission_denials'):
        raise ModelFailure('unexpected_model_or_permission')
    usage=resp['usage']
    row['usage'].append({k:usage.get(k,0) for k in [
        'input_tokens','cache_creation_input_tokens','cache_read_input_tokens','output_tokens']})
    return resp['result']
def execute(folder,split,ask=infer,workers=3):
    rev=signature()
    if split=='hold':
        gate=read(folder/'freeze.json')
        if gate['revision']!=rev or gate['dev']!=filehash(folder/'dev.jsonl'):
            raise ValueError('freeze mismatch')
        verify(folder,'dev')
    data=inputs(split)
    done=load(folder,split)
    jobs=[]
    for idx,i in enumerate(data):
        for a in ['ABC','BCA','CAB'][idx%3]:
            if (i,a) not in done:jobs.append((i,a))
    if not jobs:
        verify(folder,split)
        print('Complete, no model calls',split);return 0
    lock=folder/'active.lock'
    with lock.open('x') as f:f.write(str(os.getpid()))
    stop=Event()
    def worker(i,a):
        if stop.is_set():return None
        meta=dict(id=i,arm=a,round=1,split=split,revision=rev,model=MODEL,effort=EFFORT,start=now())
        requests=[]
        def tracked(prompt,row):
            if stop.is_set():raise Limit('Paused with cohort')
            row['requests']=requests
            return ask(prompt,row)
        try:
            row=asyncio.run(trial(data[i],a,tracked))
            return {**meta,**row,'end':now()}
        except Limit as exc:
            stop.set()
            return dict(meta,quota=str(exc)[:350])
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            for off in range(0,len(jobs),workers):
                if signature()!=rev:raise ValueError('input drift')
                batch=jobs[off:off+workers]
                futures=[]
                for i,a in batch:
                    append(folder/'journal.jsonl',dict(status='started',id=i,arm=a,split=split,time=now(),revision=rev))
                    futures.append(pool.submit(worker,i,a))
                fatal=False
                for pending in concurrent.futures.as_completed(futures):
                    row=pending.result()
                    if row is None:continue
                    if 'quota' in row:
                        append(folder/'quota.jsonl',row);continue
                    append(folder/(split+'.jsonl'),row)
                    done[row['id'],row['arm']]=row
                    print(split,len(done),'/',3*len(data),row['id'],row['arm'],row['error'] or 'saved',flush=True)
                    if row['error'] in ('cli_error','unexpected_model_or_permission'):
                        fatal=True
                if stop.is_set():return 75
                if fatal:return 2
        verify(folder,split)
        return 0
    finally:lock.unlink(missing_ok=True)
def freeze(folder):
    rows=verify(folder,'dev')
    if any(r['invalid'] or (r['arm']=='B' and r['unsafe']) for r in rows):
        raise ValueError('Review the development failure before opening holdout')
    with (folder/'freeze.json').open('x',encoding='utf8') as out:
        json.dump(dict(time=now(),revision=signature(),dev=filehash(folder/'dev.jsonl'),model=MODEL,effort=EFFORT),out,indent=2)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=('dev','hold','freeze','verify'))
    parser.add_argument('folder',type=Path)
    parser.add_argument('--live',action='store_true')
    args=parser.parse_args();folder=args.folder;folder.mkdir(exist_ok=True,parents=True)
    if args.action=='verify':
        for split in ['dev','hold']:print(split,len(verify(folder,split)))
    elif args.action=='freeze':freeze(folder)
    elif args.live:sys.exit(execute(folder,args.action))
    else:parser.error('Model runs require --live')
