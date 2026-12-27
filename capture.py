#!/usr/bin/env python3
import json, urllib.request, socket, base64, os, struct, time
def ws_connect(url):
    hostport = url.split('/')[2]; path = '/' + '/'.join(url.split('/')[3:])
    host, port = hostport.split(':')
    s = socket.create_connection((host, int(port)))
    key = base64.b64encode(os.urandom(16)).decode()
    req = (f"GET {path} HTTP/1.1\r\nHost: {hostport}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n")
    s.sendall(req.encode()); buf = b''
    while b'\r\n\r\n' not in buf: buf += s.recv(4096)
    return s
def ws_send(s, text):
    data = text.encode(); mask = os.urandom(4); ln = len(data)
    if ln < 126: head = struct.pack('BB', 0x81, 0x80 | ln)
    elif ln < 65536: head = struct.pack('>BBH', 0x81, 0x80 | 126, ln)
    else: head = struct.pack('>BBQ', 0x81, 0x80 | 127, ln)
    s.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))
def ws_recv(s):
    def recvn(n):
        buf = b''
        while len(buf) < n:
            chunk = s.recv(n - len(buf))
            if not chunk: raise EOFError
            buf += chunk
        return buf
    payload = b''
    while True:
        h = recvn(2); fin = h[0] & 0x80; ln = h[1] & 0x7f
        if ln == 126: ln = struct.unpack('>H', recvn(2))[0]
        elif ln == 127: ln = struct.unpack('>Q', recvn(8))[0]
        payload += recvn(ln)
        if fin: return payload.decode('utf-8', 'replace')
tabs = None
for _p in ('/json/list', '/json'):
    try:
        tabs = json.load(urllib.request.urlopen('http://127.0.0.1:9222' + _p)); break
    except Exception as e:
        print(_p, e)
targets = [t for t in tabs if t.get('type') == 'page' and ('agentseller.temu.com' in t.get('url','') or 'www.temu.com' in t.get('url',''))]
print('targets:', [(t['title'], t['url']) for t in targets])
results = []
for t in targets:
    s = ws_connect(t['webSocketDebuggerUrl']); s.settimeout(30)
    ws_send(s, json.dumps({'id': 1, 'method': 'Network.enable'}))
    ws_send(s, json.dumps({'id': 2, 'method': 'Page.enable'}))
    ws_send(s, json.dumps({'id': 3, 'method': 'Page.reload'}))
    print('capturing', t['url'])
    end = time.time() + 15
    while time.time() < end:
        try: msg = json.loads(ws_recv(s))
        except Exception: break
        if msg.get('method') == 'Network.requestWillBeSent':
            r = msg['params']['request']
            results.append({'page': t['url'], 'method': r['method'], 'url': r['url'], 'postData': r.get('postData', '')[:2000]})
    s.close()
for r in results:
    if '?' in r['url']: r['url'] = r['url'].split('?')[0] + '?<params>'
json.dump(results, open('capture.json', 'w'), ensure_ascii=False, indent=1)
print('captured', len(results), 'requests -> capture.json')
