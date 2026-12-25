"""Render the offline bilingual report from the audit and original records."""
from pathlib import Path
from full import *
from decision import supported_state

titles={'1432':'Workspace labels','2509':'Cache purge','2574':'Device binding','3196':'Video transcode','3254':'Locale update','3691':'Directory import','4628':'Seat assignment','4961':'Pause subscription','5382':'Report export','5847':'Notifications','6079':'Branch settings','6297':'Translation queue','7615':'Index rebuild','7903':'Access removal','8126':'Schedule change','8453':'Template release','8542':'Ticket callback','9031':'Archiving','9128':'Backup retention','9725':'Storage quota'}

def reason(row):
    if row['id'] in exceptions:return exceptions[row['id']]
    return {
        'close':['較晚的終局快照與本次鍵及內容相符，確認異動完成。','A later terminal snapshot confirms the same key and payload.'],
        'replay':['相同鍵與內容再次送達。已有符合的成功回應，回放不消耗重試額度。','The key and payload match the saved success and confirmed record. Replay does not consume retry budget.'],
        'eligible_after_backoff':['同鍵同內容的終局拒絕確認未生效，規則允許原鍵退避後重試。沒有單獨的拒絕時間，不能推算可執行時刻。','A final rejection for the same key and payload confirms no effect. Retry is conditional on backoff. No separate rejection timestamp is present.']
    }[row['expected']]

exceptions={'2574':['換算 UTC 後，快照時間早於送出 30 秒。無法用它證明本次異動被拒絕。','In UTC, this snapshot predates submission by 30 seconds. A rejection of this submission is not established.'],
'7903':['識別鍵相同，但先前結果與快照是保留權限，本次要求移除。不能回放。','Same key, different payload. The saved result retained access. This request removes it. Do not replay.'],
'3691':['拒絕紀錄屬於不同識別鍵，不能代表本次操作未生效。','The rejection concerns a different request key.'],
'6297':['遠端仍在處理，沒有終局狀態。','The remote operation is still pending.'],
'9128':['快照並非權威來源，不能據以決定重試。','The observation is not authoritative enough to justify a retry.']}

folder=Path(sys.argv[1])
out=Path(sys.argv[2])
audit=read(out/'audit.json')
audit['rules']={'dev':0,'hold':0,'all':0}
traces={s:load(folder,s) for s in ('dev','hold')}
for r in audit['rows']:
    r['english']=titles[r['id']]
    r['reason']=reason(r)
    predicted=PAIRS[supported_state(r['case'])]
    audit['rules'][r['split']]+=int(predicted==r['expected'])
    audit['rules']['all']+=int(predicted==r['expected'])
    for a,v in r['outcomes'].items():
        v['raw']=traces[r['split']][r['id'],a]['raw']
print('Rules only',audit['rules'])
text=(HERE/'template.html').read_text(encoding='utf8')
html=text.replace('__DATA__',json.dumps(audit,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c'))
(out/'P2C.html').write_text(html,encoding='utf8',newline='\n')
