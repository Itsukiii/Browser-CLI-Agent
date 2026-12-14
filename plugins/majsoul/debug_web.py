"""Opt-in loopback-only, read-only snapshot dashboard (standard library only)."""

import json
import socket
import threading
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

_PAGE = r"""<!doctype html>
<meta charset="utf-8">
<title>Mahjong Soul debug</title>
<style>body{background:#171b24;
color:#eee;
font:15px system-ui;
margin:20px}img,canvas{max-width:49%;
vertical-align:top}pre{white-space:pre-wrap;
overflow-wrap:anywhere;
background:#242b38;
padding:14px}button,select{padding:8px}h1{font-size:22px}</style>
<h1>Debug only / Read-only</h1>
<p>No game controls. Images, state and timing belong to one completed scan.</p>
<p id="status">Connecting…</p>
<label>Scan history <select id="history">
</select>
</label>
<button id="live">Follow latest</button>
<p id="identity">
</p>
<div>
<img id="original" alt="Original frame">
<img id="annotated" alt="Algorithm annotation">
</div>
<h2>Fast / current scan: state, source and timing</h2>
<p>Absent timing fields are unmeasured. Page polling is not scan throughput.</p>
<pre id="data">Waiting for a completed scan.</pre>
<h2>Full / independent older scan (never overlaid on Fast)</h2>
<pre id="full">No Full snapshot available.</pre>
<script>
let selected=null,shown=null,busy=false,urls=[];

const el=id=>document.getElementById(id);

el('history').onchange=()=>{
selected=Number(el('history').value);
refresh()};

el('live').onclick=()=>{
selected=null;
refresh()};

async function fetchOK(url){const r=await fetch(url,{cache:'no-store'});
if(!r.ok)throw Error('HTTP '+r.status);
return r}
function drawQuads(image,state){
 const canvas=document.createElement('canvas');
 canvas.width=image.naturalWidth;canvas.height=image.naturalHeight;
 const ctx=canvas.getContext('2d');ctx.drawImage(image,0,0);
 ctx.font='16px sans-serif';ctx.lineWidth=2;
 function walk(value,path){
  if(!value || typeof value!=='object')return;
  if(Array.isArray(value)){value.forEach((v,i)=>walk(v,path+'['+i+']'));return}
  const quad=value.candidate_quad || value.quad;
  if(Array.isArray(quad) && quad.length===4 && quad.every(p=>
   Array.isArray(p) && p.length===2 && p.every(Number.isFinite))){
   ctx.strokeStyle=value.status==='valid'?'#43e59a':'#ffb74d';
   ctx.fillStyle=ctx.strokeStyle;ctx.beginPath();
   quad.forEach((p,i)=>i?ctx.lineTo(...p):ctx.moveTo(...p));ctx.closePath();ctx.stroke();
   const code=typeof value.value==='string'?value.value:value.type;
   const label=path+': '+(code || value.status || 'unknown')
    +(value.horizontal?' sideways':'');
   ctx.fillText(label,Math.max(0,quad[0][0]),Math.max(16,quad[0][1]-3));
  }
  Object.entries(value).forEach(([k,v])=>{
   if(k!=='quad' && k!=='local_quad' && k!=='candidate_quad')walk(v,path?path+'.'+k:k);
  });
 }
 walk(state,'');return canvas;
}
function separateSnapshots(snapshot){
 const {full,_debug_overlay,...fast}=snapshot;
 return {fast,full:full || null};
}
async function refresh(){if(busy)return;
busy=true;
try{
 const info=await (await fetchOK('/api')).json();

 el('status').textContent=info.status+(info.error?' — '+info.error:'')
 +' | retained '+info.history.length
 +' | evicted '+info.evicted+' | bytes '+info.bytes;

 const target=selected===null?info.latest:selected;

 el('history').replaceChildren(...info.history.map(s=>{
const o=document.createElement('option');
o.value=s;
o.textContent='Scan '+s;
o.selected=s===target;
return o}));

 if(target!==null && target!==shown){
  const prefix='/snapshot/'+target;

  const state=await (await fetchOK(prefix+'.json')).json();
  const blobs=await Promise.all([
   fetchOK(prefix+'/original.png').then(r=>r.blob()),
   ...(state._debug_overlay==='client_quads'?[]:
    [fetchOK(prefix+'/annotated.png').then(r=>r.blob())])]);

  const next=blobs.map(blob=>URL.createObjectURL(blob));

  const imgs=await Promise.all(next.map(src=>new Promise((resolve,reject)=>{
const im=new Image();
im.onload=()=>resolve(im);
im.onerror=reject;
im.src=src}))).catch(e=>{
next.forEach(URL.revokeObjectURL);
throw e});

  if(state._debug_overlay==='client_quads')imgs.push(drawQuads(imgs[0],state.state));
  imgs[0].id='original';
imgs[0].alt='Original frame';
imgs[1].id='annotated';
imgs[1].alt='Algorithm annotation';

  el('original').replaceWith(imgs[0]);
el('annotated').replaceWith(imgs[1]);

  const sections=separateSnapshots(state);
el('data').textContent=JSON.stringify(sections.fast,null,2);
el('full').textContent=sections.full?JSON.stringify(sections.full,null,2):
 'No Full snapshot available. No older values merged into Fast.';
el('identity').textContent='Displayed scan '+target;

  urls.forEach(URL.revokeObjectURL);
urls=next;
shown=target;

 }
}
catch(e){el('status').textContent='Disconnected / snapshot unavailable: '+e.message}
finally{busy=false}}
refresh();
setInterval(refresh,1000);

</script>""".encode()


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    block_on_close = False
    allow_reuse_address = False

    def __init__(self, address, handler):
        self.slots = threading.BoundedSemaphore(8)
        self.clients = set()
        self.clients_lock = threading.Lock()
        super().__init__(address, handler)

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        request.settimeout(2)
        with self.clients_lock:
            self.clients.add(request)
        try:
            super().process_request(request, address)
        except BaseException:
            with self.clients_lock:
                self.clients.discard(request)
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            with self.clients_lock:
                self.clients.discard(request)
            self.slots.release()

    def close_clients(self):
        with self.clients_lock:
            for client in self.clients:
                try:
                    client.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                client.close()

    def handle_error(self, request, client_address):
        # Disconnects/timeouts are expected; never dump screenshot request logs.
        pass


class Dashboard:
    """No listener until start(); snapshots are immutable copies, not live state.

    port=0 selects an ephemeral port; read .port or .url after start().
    publish returns False for an over-budget scan, and raises on reused/out-of-order
    scan_seq or after close. Failed publication never replaces the current scan.
    """

    def __init__(self, port=8765, *, max_history=10, max_bytes=32 * 1024 * 1024):
        if not isinstance(port, int) or not 0 <= port <= 65535:
            raise ValueError("invalid port")
        if not 1 <= max_history <= 10 or max_bytes < 1:
            raise ValueError("invalid history budget")
        self.port = port
        self.max_history = max_history
        self.max_bytes = max_bytes
        self._lock = threading.RLock()
        self._history = OrderedDict()
        self._bytes = self._evicted = 0
        self._last_seq = -1
        self._status = "stopped"
        self._error = None
        self._closed = False
        self._server = self._thread = None

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}"

    def start(self):
        with self._lock:
            if self._closed:
                raise RuntimeError("dashboard is closed")
            if self._server is not None:
                return
            dashboard = self

            class Handler(BaseHTTPRequestHandler):
                def log_message(self, *args):
                    pass

                def _allowed(self):
                    host = f"127.0.0.1:{dashboard.port}"
                    hosts = self.headers.get_all("Host", [])
                    origins = self.headers.get_all("Origin", [])
                    sites = self.headers.get_all("Sec-Fetch-Site", [])
                    return (
                        hosts == [host]
                        and (not origins or origins == [dashboard.url])
                        and (not sites or sites in (["same-origin"], ["none"]))
                    )

                def _send(self, code, data=b"", mime="text/plain; charset=utf-8"):
                    self.send_response(code)
                    self.send_header("Content-Type", mime)
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.send_header("Cross-Origin-Resource-Policy", "same-origin")
                    self.send_header("X-Frame-Options", "DENY")
                    self.send_header(
                        "Content-Security-Policy",
                        "default-src 'self'; script-src 'unsafe-inline'; "
                        "style-src 'unsafe-inline'; img-src 'self' blob:; "
                        "frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
                    )
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.close_connection = True
                    self.wfile.write(data)

                def do_GET(self):
                    if not self._allowed():
                        self._send(403)
                        return
                    path = urlsplit(self.path)
                    if path.scheme or path.netloc or path.query or path.fragment:
                        self._send(404)
                        return
                    code, data, mime = dashboard._get(path.path)
                    self._send(code, data, mime)

                def _reject(self):
                    self._send(405 if self._allowed() else 403)

                do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_HEAD = _reject

            self._server = _Server(("127.0.0.1", self.port), Handler)
            self.port = self._server.server_port
            self._thread = threading.Thread(
                target=self._server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True
            )
            self._thread.start()

    def publish(self, snapshot, original_png, annotated_png=None):
        seq = snapshot.get("scan_seq")
        if type(seq) is not int or seq < 0:
            raise ValueError("scan_seq must be a nonnegative integer")
        record = dict(snapshot)
        record["_debug_overlay"] = "client_quads" if annotated_png is None else "server_png"
        payload = json.dumps(record, ensure_ascii=False, allow_nan=False).encode("utf-8")
        original = bytes(original_png)
        annotated = None if annotated_png is None else bytes(annotated_png)
        size = len(payload) + len(original) + (len(annotated) if annotated is not None else 0)
        with self._lock:
            if self._closed:
                raise RuntimeError("dashboard is closed")
            if seq <= self._last_seq:
                raise ValueError("scan_seq must increase")
            if size > self.max_bytes:
                return False
            self._history[seq] = (payload, original, annotated)
            self._last_seq = seq
            self._bytes += size
            while len(self._history) > self.max_history or self._bytes > self.max_bytes:
                _, old = self._history.popitem(last=False)
                self._bytes -= sum(len(part) for part in old if part is not None)
                self._evicted += 1
            return True

    def set_status(self, status, error=None):
        if status not in {"running", "stopped", "disconnected", "error"}:
            raise ValueError("invalid dashboard status")
        with self._lock:
            if not self._closed:
                self._status = status
                self._error = None if error is None else str(error)[:4096]

    def _get(self, path):
        with self._lock:
            if self._closed:
                return 503, b"", "text/plain"
            if path == "/":
                return 200, _PAGE, "text/html; charset=utf-8"
            if path == "/api":
                data = dict(
                    status=self._status,
                    error=self._error,
                    history=list(self._history),
                    latest=next(reversed(self._history), None),
                    bytes=self._bytes,
                    evicted=self._evicted,
                    max_bytes=self.max_bytes,
                    max_history=self.max_history,
                )
                return 200, json.dumps(data).encode(), "application/json"
            for seq, (state, original, annotated) in self._history.items():
                prefix = f"/snapshot/{seq}"
                if path == prefix + ".json":
                    return 200, state, "application/json; charset=utf-8"
                if path == prefix + "/original.png":
                    return 200, original, "image/png"
                if path == prefix + "/annotated.png":
                    return 200, original if annotated is None else annotated, "image/png"
        return 404, b"", "text/plain"

    def close(self):
        with self._lock:
            self._closed = True
            server, thread = self._server, self._thread
            self._server = self._thread = None
            self._history.clear()
            self._bytes = 0
            self._status, self._error = "stopped", None
        if server is not None:
            server.shutdown()
            server.close_clients()
            server.server_close()
            thread.join(timeout=3)
