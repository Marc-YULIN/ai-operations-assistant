"""Render the frozen pilot, offline. No browser network requests."""
from pathlib import Path
import json
from report import compare
from wire import cases

root = Path(__file__).resolve().parent
report = compare(root / 'docs/pilot.jsonl')
payload = json.dumps({'scores':report, 'cases':cases()}, separators=(',', ':')).replace('<', r'\u003c')
template = (root / 'docs/template.html').read_text(encoding='utf8')
out = template.replace('/* EVIDENCE */null', payload)
(root/'docs/pilot.html').write_text(out, encoding='utf8', newline='\n')
