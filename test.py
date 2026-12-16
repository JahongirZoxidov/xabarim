import os, asyncio, aiohttp
os.environ.update(DATABASE=':memory:')
from server import app
import server
server.admin = 'ali'
import socket, uvicorn
from contextlib import asynccontextmanager

@asynccontextmanager
async def live():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        runner = uvicorn.Server(uvicorn.Config(app, log_level='warning'))
        task = asyncio.create_task(runner.serve(sockets=[sock]))
        try:
            while not runner.started:
                if task.done():
                    raise RuntimeError('Server ishga tushmadi')
                await asyncio.sleep(0.01)
            yield ('http://127.0.0.1:' + str(sock.getsockname()[1]))
        finally:
            runner.should_exit = True
            await task

async def test():
    async with live() as url:
        sessions = [aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True), headers={'Origin': url}) for _ in range(3)]

        async def post(n, a, status=200, **kw):
            async with sessions[n].post(url + '/api/' + a, data=kw) as r:
                assert r.status == status, (a, r.status, await r.text())
                if status == 200:
                    return await r.json()
        try:
            for route in ['/', '/health', '/docs', '/openapi.json']:
                async with sessions[0].get(url + route) as r:
                    assert r.status == 200
            for n, v in enumerate(['ali', 'vali', 'gul']):
                await post(n, 'register', v=v, p='test1234')
            c = (await post(0, 'direct', v='vali'))['id']
            async with sessions[1].ws_connect(url + '/ws') as ws:
                await ws.receive_json(timeout=2)
                await post(0, 'send', c=c, t='Salom')
                assert (await ws.receive_json(timeout=2))['new'] == c
                await ws.receive_json(timeout=2)
                await post(0, 'signal', c=c, data='{}')
                assert (await ws.receive_json(timeout=2))['signal'] == c
            await post(2, 'history', 400, c=c)
            await post(1, 'history', c=c, i=1)
            assert (await post(0, 'history', c=c))['seen'] == 1
            await post(1, 'edit', 400, c=c, i=1, t='xx')
            await post(0, 'edit', c=c, i=1, t='Yangi')
            await post(1, 'send', c=c, i=1, t='Javob')
            f = aiohttp.FormData()
            f.add_field('file', b'%PDF-test', filename='file.pdf')
            f.add_field('c', str(c))
            async with sessions[0].post(url + '/api/send', data=f) as r:
                assert r.status == 200, await r.text()
            for n, status in [(1, 200), (2, 403)]:
                async with sessions[n].get(url + '/media/3') as r:
                    assert r.status == status
            g = (await post(0, 'group', v='vali', t='Test'))['id']
            await post(1, 'add', 400, c=g, v='gul')
            await post(0, 'role', c=g, v='vali')
            await post(1, 'add', c=g, v='gul')
            await post(0, 'forward', c=g, i=3)
            await post(2, 'history', c=g)
            await post(0, 'kick', c=g, v='gul')
            await post(2, 'history', 400, c=g)
            await post(0, 'delete', c=c, i=1)
            await post(1, 'block', v='ali')
            await post(0, 'send', 400, c=c, t='no')
            await post(1, 'admin', 400)
            await post(0, 'ban', v='gul')
            await post(2, 'state', 401)
            await post(0, 'admin')
            await post(0, 'logout')
            await post(0, 'state', 401)
            await post(0, 'login', v='ali', p='test1234')
            print('OK')
        finally:
            for s in sessions:
                await s.close()
asyncio.run(test())
