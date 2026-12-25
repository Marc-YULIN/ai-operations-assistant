from pathlib import Path
import sys,json
out=Path(sys.argv[1])
data=(out/'report.json').read_text(encoding='utf8')
template=Path('dashboard.html').read_text(encoding='utf-8-sig')
assert template.count('%%DATA%%')==1
(out/'P2C6.html').write_text(template.replace('%%DATA%%',data.replace('<',r'\u003c')),encoding='utf8',newline='\n')
