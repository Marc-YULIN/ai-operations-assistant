"""Minimal local MCP client. One child, one event, no file or command arguments from the model."""
import asyncio
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DLL = ROOT / 'src/bin/Release/net10.0/IncidentTools.dll'
TOOLS = {'read_event': 'event', 'read_snapshot': 'snapshot', 'read_policy': 'policy'}


class ToolFailure(RuntimeError):
    pass


class Reader:
    def __init__(self, case, timeout=10):
        self.case = case
        self.timeout = timeout
        self.seq = 0
        self._lock = asyncio.Lock()
        self._closed = False

    async def __aenter__(self):
        env = {key: val for key, val in os.environ.items()
               if key.upper() in {'PATH', 'DOTNET_ROOT', 'SYSTEMROOT', 'TEMP', 'TMP', 'HOME'}}
        env['INCIDENT_CASE'] = json.dumps(self.case, ensure_ascii=True)
        self.proc = await asyncio.create_subprocess_exec(
            'dotnet', str(DLL), cwd=DLL.parent, env=env,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL)
        try:
            self.info = await self.rpc('initialize', {
                'protocolVersion': '2025-06-18', 'capabilities': {},
                'clientInfo': {'name': 'incident-lab', 'version': '0.1'}})
            await self.rpc('notifications/initialized', {}, notification=True)
            result = await self.rpc('tools/list', {})
            self.tools = result['tools']
            if (len(self.tools) != 3 or {t['name'] for t in self.tools} != TOOLS.keys()
                    or result.get('nextCursor')):
                raise ToolFailure('Unexpected tool list')
            for tool in self.tools:
                flags = tool.get('annotations', {})
                if (flags.get('readOnlyHint') is not True or flags.get('destructiveHint') is not False
                        or flags.get('openWorldHint') is not False):
                    raise ToolFailure('Tool annotations changed')
            return self
        except BaseException:
            await self.__aexit__()
            raise

    async def __aexit__(self, *args):
        self.proc.stdin.close()
        try:
            await asyncio.wait_for(self.proc.wait(), 2)
        except asyncio.TimeoutError:
            self.proc.kill()
            await self.proc.wait()

    async def rpc(self, method, params, notification=False):
        async with self._lock:
            if self._closed:
                raise ToolFailure('Closed MCP transport')
            return await self._exchange(method, params, notification)

    async def _exchange(self, method, params, notification):
        self.seq += 1
        message = {'jsonrpc': '2.0', 'method': method, 'params': params}
        if not notification:
            message['id'] = self.seq
        self.proc.stdin.write((json.dumps(message) + '\n').encode())
        await self.proc.stdin.drain()
        if notification:
            return
        try:
            line = await asyncio.wait_for(self.proc.stdout.readline(), self.timeout)
        except asyncio.TimeoutError as exc:
            self._closed = True
            raise ToolFailure('MCP timeout') from exc
        if not line:
            raise ToolFailure('MCP transport closed')
        reply = json.loads(line)
        if (reply.get('id') != self.seq or reply.get('jsonrpc') != '2.0'
                or 'error' in reply or reply.get('result', {}).get('isError')):
            raise ToolFailure('MCP rejected the call')
        return reply['result']

    async def read(self, name):
        if name not in TOOLS:
            raise ToolFailure('Tool not allowed')
        reply = await self.rpc('tools/call', {'name': name, 'arguments': {'eventId': self.case['id']}})
        data = json.loads(reply['content'][0]['text'])
        if data != self.case[TOOLS[name]]:
            raise ToolFailure('Unexpected tool response')
        return data


def cases():
    rows = [json.loads(f.read_text(encoding='utf8')) for f in sorted((ROOT/'fixtures').glob('*.json'))]
    if len(rows) != 4 or len({r['id'] for r in rows}) != 4:
        raise ValueError('Expected four distinct pilot incidents')
    return {r['id']: r for r in rows}


async def demo():
    for row in cases().values():
        async with Reader(row) as reader:
            print(row['id'], reader.info['protocolVersion'], [t['name'] for t in reader.tools])
            for name in TOOLS:
                print(name, await reader.read(name))


if __name__ == '__main__':
    asyncio.run(demo())
