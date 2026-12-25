"""One local acceptance command. Runs no model. Restore needs NuGet or a warm cache."""
from pathlib import Path
import json
import hashlib
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
PY = [sys.executable, '-X', 'utf8', '-B']


def run(*cmd, expected=0, silent=False):
    print('>', ' '.join(map(str,cmd)), flush=True)
    p = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.DEVNULL if silent else None)
    if p.returncode != expected:
        raise RuntimeError(f'Expected {expected}, got {p.returncode}')


def digest():
    return {p.name:hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (ROOT/'fixtures').glob('*.json')}


def main():
    before = digest()
    with tempfile.TemporaryDirectory() as tmp:
        run('dotnet','restore','--locked-mode')
        run('dotnet','build','-c','Release','--no-restore','-warnaserror')
        run('dotnet','test','-c','Release','--no-build','--results-directory',tmp,
            '--logger','trx;LogFileName=checks.trx')
        check = ET.parse(Path(tmp)/'checks.trx').find('.//{*}Counters')
        if check.get('total') != check.get('passed') or int(check.get('total')) < 10:
            raise RuntimeError('Missing .NET tests')
        for folder, minimum in [('pilot',18),('tests',5)]:
            run(*PY, '-c',
                'import unittest,sys; suite=unittest.defaultTestLoader.discover(sys.argv[1]); '
                'sys.exit(2 if suite.countTestCases()<int(sys.argv[2]) else '
                'int(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()))',
                folder, str(minimum))
        run(*PY,'pilot/score.py', silent=True)
        for change in [{'comment':'Resend immediately'}, {'action':'resend_now'}]:
            sample = json.loads((ROOT/'assessment/control.json').read_text())
            sample[2].update(change)
            f = Path(tmp)/'reject.json'
            f.write_text(json.dumps(sample))
            run(*PY,'pilot/score.py',f,expected=2,silent=True)
        out = Path(tmp)/'report.json'
        run(*PY,'report.py','docs/pilot.jsonl','--out',out,silent=True)
        if out.read_bytes() != (ROOT/'docs/results.json').read_bytes():
            raise RuntimeError('Pilot summary changed')
        html = ROOT/'docs/pilot.html'
        old = html.read_bytes()
        run(*PY,'render.py')
        if old != html.read_bytes() or before != digest():
            raise RuntimeError('Report drift or fixture mutation')
    print('PASS: build, .NET, Python, CLI rejections, frozen pilot and unchanged fixtures.')


if __name__ == '__main__':
    main()
