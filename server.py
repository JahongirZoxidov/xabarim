from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.responses import JSONResponse, PlainTextResponse, FileResponse, Response
from starlette.datastructures import UploadFile
import uvicorn
app = FastAPI(title='Aloqa', version='2.0')

@app.exception_handler(HTTPException)
async def error(request: Request, exc: HTTPException):
    return PlainTextResponse(str(exc.detail), status_code=exc.status_code)

@app.get('/health')
async def health():
    q('select 1')
    return {'status': 'ok'}
import asyncio, sqlite3, time, hashlib, secrets, json, re, os, sys, base64
from pathlib import Path
from collections import defaultdict
os.chdir(Path(__file__).parent)
db = sqlite3.connect(os.getenv('DATABASE', 'aloqa.db'))
db.row_factory = sqlite3.Row
q = lambda s, *a: db.execute(s, a)

def rows(s, *a):
    return list(map(dict, q(s, *a)))

def one(s, *a):
    return next(iter(rows(s, *a)), {})
db.executescript("""
pragma journal_mode=DELETE;
create table if not exists users(u primary key,p,n,banned default 0,photo default '',bio default '');
create table if not exists sessions(k primary key,u,expires);
create table if not exists chats(id integer primary key,title,owner);
create table if not exists members(c,u,seen default 0,pin default 0,archive default 0,role default 0,primary key(c,u));
create table if not exists msg(id integer primary key autoincrement,c,u,t,stamp,reply,edited default 0,f,kind,content blob);
create index if not exists timeline on msg(c,id);
create table if not exists blocks(u,v,primary key(u,v));
create table if not exists reports(id integer primary key,u,v,t,status default 0);
create table if not exists audit(stamp,u,t);
""")
if __name__ == '__main__' and sys.argv[1:] == ['backup']:
    db.backup(sqlite3.connect('backup-%d.db' % time.time()))
    sys.exit()
db.execute('create table if not exists settings(k primary key,v)')
if __name__ == '__main__' and len(sys.argv) == 3 and sys.argv[1] == 'admin':
    name = sys.argv[2].lower()
    if not one('select u from users where u=?', name):
        sys.exit('Login topilmadi')
    with db:
        q("insert or replace into settings values('admin',?)", name)
    print('Administrator:', name)
    sys.exit()
admin = one("select v from settings where k='admin'").get('v', '')
clients = defaultdict(set)
limits = defaultdict(list)
now = lambda: int(time.time())

def check(cond, msg='Ruxsat yo‘q'):
    if not cond:
        raise HTTPException(400, msg)

def auth(r):
    return one('select s.u from sessions s join users using(u) where k=? and expires>? and banned=0', r.cookies.get('sid', ''), now()).get('u')

def origin(r):
    check(r.headers.get('Origin') in ('http://' + r.headers['host'], 'https://' + r.headers['host']))

def members(c):
    return [x['u'] for x in rows('select u from members where c=?', c)]

def blocked(u, v):
    return one('select 1 from blocks where (u=? and v=?) or (u=? and v=?)', u, v, v, u)

async def deliver(w, data):
    try:
        if not one('select k from sessions where k=? and u=? and expires>?', w.state.key, w.state.user, now()):
            await w.close(code=1008)
        else:
            await w.send_json(data)
    except (RuntimeError, WebSocketDisconnect, OSError):
        clients[w.state.user].discard(w)

def push(us, **data):
    for u in set(us):
        for w in list(clients.get(u, ())):
            asyncio.create_task(deliver(w, data))

@app.websocket('/ws')
async def socket(w: WebSocket):
    u = auth(w)
    if not u or w.headers.get('origin') not in ('http://' + w.headers['host'], 'https://' + w.headers['host']):
        await w.close(code=1008)
        return
    await w.accept()
    w.state.key = w.cookies['sid']
    w.state.user = u
    clients[u].add(w)
    push(list(clients), refresh=True)
    try:
        while True:
            event = await w.receive()
            if event['type'] == 'websocket.disconnect':
                break
    finally:
        clients[u].discard(w)
        push(list(clients), refresh=True)

def state(u):
    chats = rows('select id,title,owner,seen,pin,archive,role from chats join members on id=c where u=?', u)
    for x in chats:
        c = x['id']
        x.update(people=members(c), last=one('select id,t,f,u from msg where c=? order by id desc limit 1', c), count=q('select count(*) from msg where c=? and id>? and u!=?', c, x['seen'], u).fetchone()[0])
    return dict(me=u, admin=u == admin, chats=chats, users=rows('select u,n,photo,bio from users where banned=0'), online=[v for v in clients if clients[v] and (not blocked(u, v))], blocks=[b['v'] for b in rows('select v from blocks where u=?', u)], ice=json.loads(os.getenv('ICE', '[]')))

@app.post('/api/{action}')
async def api(action: str, r: Request):
    origin(r)
    size = r.headers.get('content-length', '')
    if not size.isdigit() or int(size) > 16 * 1024 ** 2:
        raise HTTPException(413, 'So‘rov 16 MiB dan oshmasligi kerak')
    async with r.form(max_files=1, max_fields=15) as d:
        for key, value in d.multi_items():
            check(isinstance(value, UploadFile) if key == 'file' else isinstance(value, str))
        for key in ('c', 'i', 'limit'):
            if key in d:
                check(re.fullmatch('[0-9]{1,16}', d[key]))
        if 'limit' in d:
            check(int(d['limit']) > 0)
        if action == 'signal':
            check('data' in d)
        return await dispatch(action, r, d)

async def dispatch(a, r, d):
    u = auth(r)
    key = ((r.client.host if r.client else 'local') if not u else u, bool(u))
    limits[key] = [i for i in limits[key] if now() - i < 60]
    check(len(limits[key]) < (600 if u else 30), 'Biroz kuting')
    limits[key].append(now())
    v = d.get('v', '').lower().strip()
    t = d.get('t', '').strip()
    check(len(t) <= 4000, 'Matn juda uzun')
    res = JSONResponse
    if a in ('login', 'register'):
        check(re.fullmatch('[a-z0-9_]{3,30}', v), 'Login 3–30 ta lotin harfi, raqam yoki _')
        p = d.get('p', '')
        check(8 <= len(p) <= 128, 'Parol 8–128 belgidan iborat bo‘lsin')
        user = one('select * from users where u=?', v)
        salt = user['p'][:32] if user else secrets.token_hex(16)
        digest = salt + (await asyncio.to_thread(hashlib.pbkdf2_hmac, 'sha256', p.encode(), salt.encode(), 500000)).hex()
        with db:
            if a == 'register':
                check(not one('select u from users where u=?', v), 'Login band')
                q('insert into users(u,n,p) values(?,?,?)', v, t[:45] or v, digest)
                push(list(clients), refresh=True)
            else:
                check(user and (not user['banned']) and secrets.compare_digest(user['p'], digest), 'Login yoki parol xato')
            k = secrets.token_urlsafe(32)
            q('insert into sessions values(?,?,?)', k, v, now() + 604800)
            q('insert into audit values(?,?,?)', now(), v, a)
        out = res({})
        out.set_cookie('sid', k, httponly=True, samesite='Strict', secure=r.headers['Origin'].startswith('https'), max_age=604800)
        return out
    if not u:
        raise HTTPException(401, 'Sessiya tugagan')
    c = int(d.get('c', 0))
    i = int(d.get('i', 0))
    with db:
        if a == 'state':
            return res(state(u))
        if a in ('logout', 'allout'):
            if a == 'logout':
                q('delete from sessions where k=?', r.cookies['sid'])
            else:
                q('delete from sessions where u=?', u)
            push([u], refresh=True)
            return res({})
        if a == 'profile':
            check(t)
            q('update users set n=?,bio=? where u=?', t[:45], d.get('bio', '')[:150], u)
            if 'photo' in d:
                photo = d['photo']
                check(len(photo) < 100000 and re.fullmatch('data:image/jpeg;base64,[A-Za-z0-9+/=]+', photo))
                q('update users set photo=? where u=?', photo, u)
            push(list(clients), refresh=True)
            return res({})
        if a in ('ban', 'resolve', 'admin'):
            check(u == admin)
            if a == 'admin':
                return res(dict(users=rows('select u,banned from users'), reports=rows('select * from reports where status=0'), logs=rows('select * from audit order by rowid desc limit 40'), total=q('select count(*) from msg').fetchone()[0]))
            if a == 'ban':
                check(v != u)
                q('update users set banned=1-banned where u=?', v)
                q('delete from sessions where u=?', v)
                push(list(clients), refresh=True)
            else:
                q('update reports set status=1 where id=?', i)
            q('insert into audit values(?,?,?)', now(), u, a + ' ' + v + str(i))
            return res({})
        if a in ('direct', 'block', 'report', 'group', 'add', 'kick', 'role'):
            check(v != u and one('select u from users where u=? and banned=0', v))
            if a == 'report':
                check(t)
                q('insert into reports(u,v,t) values(?,?,?)', u, v, t)
                return res({})
            if a == 'block':
                if not q('delete from blocks where u=? and v=?', u, v).rowcount:
                    q('insert into blocks values(?,?)', u, v)
                push([u, v], refresh=True)
                return res({})
            if a in ('direct', 'group', 'add'):
                check(not blocked(u, v), 'Aloqa cheklangan')
            if a in ('direct', 'group'):
                if a == 'direct':
                    old = one('select id from chats join members on id=c where owner is null and u=? and c in(select c from members where u=?)', u, v)
                    if old:
                        q('update members set archive=0 where c=? and u=?', old['id'], u)
                        return res(old)
                else:
                    check(t)
                c = q('insert into chats values(null,?,?)', t[:60] if a == 'group' else '', u if a == 'group' else None).lastrowid
                for m in (u, v):
                    q('insert into members(c,u,role) values(?,?,?)', c, m, int(a == 'group' and m == u))
                push([u, v], refresh=True)
                return res(dict(id=c))
        room = one('select * from chats join members on id=c where id=? and u=?', c, u)
        check(room)
        us = members(c)
        if a == 'history':
            if i and room['seen'] < i and one('select id from msg where c=? and id=?', c, i):
                q('update members set seen=? where c=? and u=?', i, c, u)
                push(us, receipt=c)
            return res(dict(messages=rows('select id,u,t,stamp,reply,edited,f,kind from msg where c=? order by id desc limit ?', c, min(5000, int(d.get('limit', 100)))), seen=min([x['seen'] for x in rows('select seen from members where c=? and u!=?', c, u)] or [0])))
        if a in ('archive', 'pin'):
            q(f'update members set {a}=1-{a} where c=? and u=?', c, u)
            us = [u]
        elif a in ('kick', 'role', 'add', 'rename', 'leave'):
            check(room['owner'])
            if a == 'leave':
                check(u != room['owner'], 'Guruh egasi chiqa olmaydi')
                q('delete from members where c=? and u=?', c, u)
            else:
                check(room['role'])
                if a == 'rename':
                    check(t)
                    q('update chats set title=? where id=?', t[:60], c)
                elif a == 'add':
                    q('insert or ignore into members(c,u) values(?,?)', c, v)
                    us.append(v)
                else:
                    check(v != room['owner'] and (room['owner'] == u or not one('select role from members where c=? and u=?', c, v).get('role')))
                    if a == 'role':
                        check(room['owner'] == u)
                        q('update members set role=1-role where c=? and u=?', c, v)
                    else:
                        q('delete from members where c=? and u=?', c, v)
        elif a in ('edit', 'delete'):
            check(one('select id from msg where id=? and c=? and u=?', i, c, u))
            if a == 'edit':
                check(t)
                q('update msg set t=?,edited=1 where id=?', t, i)
            else:
                q('delete from msg where id=?', i)
        else:
            others = [m for m in us if m != u]
            if not room['owner']:
                check(not blocked(u, others[0]), 'Aloqa cheklangan')
            if a == 'typing':
                push(others, typing=c, u=u)
                return res({})
            if a == 'signal':
                check(not room['owner'] and len(d['data']) < 65000)
                push(others, signal=c, u=u, data=d['data'])
                return res({})
            check(a in ('send', 'forward'))
            if a == 'forward':
                check(one('select id from msg join members using(c) where id=? and members.u=?', i, u))
                q('insert into msg(c,u,t,stamp,f,kind,content) select ?,?, ?,?,f,kind,content from msg where id=?', c, u, '↪ ' + one('select t from msg where id=?', i)['t'], now(), i)
            else:
                check(not i or one('select id from msg where c=? and id=?', c, i))
                f = kind = content = None
                if 'file' in d:
                    file = d['file']
                    f = file.filename[:160]
                    content = file.file.read()
                    kind = {'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'png': 'image/png', 'webp': 'image/webp', 'mp4': 'video/mp4', 'webm': 'audio/webm', 'mp3': 'audio/mpeg', 'ogg': 'audio/ogg', 'pdf': 'application/pdf', 'docx': 'application/octet-stream', 'wav': 'audio/wav', 'm4a': 'audio/mp4'}.get(f.lower().split('.')[-1])
                    check(kind and len(content) <= 15 * 1024 ** 2, 'Format yoki hajm mos emas')
                check(t or f)
                q('insert into msg(c,u,t,stamp,reply,f,kind,content) values(?,?,?,?,?,?,?,?)', c, u, t, now(), i, f, kind, content)
            push(others, new=c, u=u)
        push(us, refresh=True)
        return res({})

@app.get('/media/{id}')
async def media(id: int, r: Request):
    x = one('select kind,content from msg join members using(c) where id=? and members.u=?', id, auth(r))
    if not x or not x['content']:
        raise HTTPException(403, 'Ruxsat yo‘q')
    return Response(content=x['content'], media_type=x['kind'], headers={'X-Content-Type-Options': 'nosniff', 'Content-Security-Policy': "sandbox; default-src 'none'", 'Cache-Control': 'private,no-store', 'Content-Disposition': 'attachment' if x['kind'].startswith('application') else 'inline'})

@app.get('/')
async def home():
    return FileResponse('index.html', headers={'X-Frame-Options': 'DENY'})
if __name__ == '__main__':
    uvicorn.run(app, host=os.getenv('HOST', '127.0.0.1'), port=int(os.getenv('PORT', '8080')), ws_max_size=65536)
