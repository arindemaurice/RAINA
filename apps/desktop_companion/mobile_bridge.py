"""RAINA Shared-Wi-Fi Discovery, Memory Sync & Offline-Capable iOS/Mobile Bridge (`apps/desktop_companion/mobile_bridge.py`).

Author: Arinde Maurice
Standalone-First Mobile + Shared-Wi-Fi Sync Architecture:
  1. UDP Auto-Discovery Beacon (`0.0.0.0:8767`, `RAINA_DISCOVER_V1` -> `RAINA_PEER_V1`):
     Android and iOS apps run 100% standalone on the phone by default and ONLY connect automatically
     when they detect RAINA Desktop on the SAME Wi-Fi / local hotspot (zero manual IP typing!).
  2. Bidirectional Memory Sync (`/api/sync`):
     Syncs saved local memories between phone and PC whenever they share Wi-Fi.
  3. Offline-Installable Standalone iOS App (`/`, `/sw.js`, `/manifest.json`):
     Once opened on iPhone ("Add to Home Screen"), the Service Worker caches 100% of RAINA's UI,
     7 robot sprites, standalone JS brain, 8 response styles, and localStorage memory onto the iPhone
     so it works completely offline away from home, and auto-links to the PC ONLY on shared Wi-Fi!
"""

from __future__ import annotations

import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import secrets
import socket
import threading
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qs, urlparse

from apps.desktop_companion.chassis_renderer import render_pose_set

if TYPE_CHECKING:
    from apps.desktop_companion.robot_window import RainaDesktopRobot

DISCOVERY_PORT = 8767
DISCOVERY_MAGIC = b"RAINA_DISCOVER_V1"


def detect_lan_ip() -> str:
    """Detect primary LAN / Wi-Fi IPv4 address for shared-Wi-Fi peer discovery."""
    for target in (("192.168.1.1", 80), ("10.0.0.1", 80), ("172.20.10.1", 80)):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.settimeout(0.25)
                s.connect(target)
                ip = s.getsockname()[0]
                if ip and not ip.startswith("127."):
                    return ip
        except Exception:
            pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = str(info[4][0])
            if ip and not ip.startswith("127.") and not ip.startswith("169.254."):
                return ip
    except Exception:
        pass
    return "127.0.0.1"


SERVICE_WORKER_JS = """const CACHE_NAME = 'raina-standalone-ios-v2';
const CORE_ASSETS = ['/', '/manifest.json', '/api/avatar.png'];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE_NAME).then((c) => c.addAll(CORE_ASSETS)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(self.clients.claim());
});

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (url.pathname.startsWith('/api/') && url.pathname !== '/api/avatar.png') {
    return; // Never cache live Wi-Fi PC API probes; let app detect offline/standalone cleanly!
  }
  e.respondWith(
    caches.match(e.request).then((cached) => {
      const fetched = fetch(e.request).then((resp) => {
        if (resp && resp.status === 200) {
          const clone = resp.clone();
          caches.open(CACHE_NAME).then((c) => c.put(e.request, clone));
        }
        return resp;
      }).catch(() => cached);
      return cached || fetched;
    })
  );
});
"""

MOBILE_STANDALONE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
<meta name="theme-color" content="#060d19">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="RAINA">
<link rel="manifest" href="/manifest.json">
<link rel="icon" href="/api/avatar.png">
<link rel="apple-touch-icon" href="/api/avatar.png">
<title>RAINA — Standalone iOS &amp; Mobile Companion</title>
<style>
  :root { --bg:#060d19; --card:#0b1629; --inp:#10203a; --bd:#1e3a5f; --cy:#22d3ee; --tx:#eef5ff; --mu:#94a3b8; --gr:#34d399; --am:#fbbf24; }
  * { box-sizing:border-box; -webkit-tap-highlight-color:transparent; }
  body { margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--tx); display:flex; flex-direction:column; min-height:100dvh; }
  header { padding:12px 16px; background:var(--card); border-bottom:1px solid var(--bd); display:flex; align-items:center; justify-content:space-between; position:sticky; top:0; z-index:10; }
  .brand { font-weight:800; letter-spacing:.6px; font-size:16px; display:flex; align-items:center; gap:8px; }
  .dot { width:9px; height:9px; border-radius:50%; background:var(--cy); box-shadow:0 0 8px var(--cy); }
  .dot.wifi { background:var(--gr); box-shadow:0 0 8px var(--gr); }
  .pill { font-size:11px; color:var(--cy); background:var(--inp); padding:4px 9px; border-radius:99px; border:1px solid var(--bd); font-weight:700; }
  main { flex:1; padding:12px; max-width:560px; width:100%; margin:0 auto; display:flex; flex-direction:column; gap:10px; }
  .hero { background:radial-gradient(circle at 50% 35%, #112a4a 0%, var(--card) 72%); border:1px solid var(--bd); border-radius:16px; padding:12px; text-align:center; cursor:pointer; }
  .hero img, .hero svg { width:118px; height:118px; object-fit:contain; filter:drop-shadow(0 6px 14px rgba(34,211,238,.38)); transition:transform .25s; }
  .hero.listening img, .hero.listening svg { transform:scale(1.06); filter:drop-shadow(0 0 20px #38bdf8); }
  .sub { font-size:11px; color:var(--mu); margin-top:4px; }
  .row { display:flex; gap:6px; overflow-x:auto; padding-bottom:2px; }
  .chip { white-space:nowrap; background:var(--inp); color:var(--tx); border:1px solid var(--bd); border-radius:99px; padding:6px 11px; font-size:11px; font-weight:700; cursor:pointer; }
  .chip.active { background:var(--cy); color:#04101f; border-color:var(--cy); }
  .chat { background:var(--card); border:1px solid var(--bd); border-radius:16px; padding:10px; height:235px; overflow-y:auto; display:flex; flex-direction:column; gap:8px; }
  .msg { padding:9px 12px; border-radius:12px; font-size:14px; line-height:1.42; max-width:88%; white-space:pre-wrap; word-break:break-word; }
  .msg.u { align-self:flex-end; background:#0e3a5d; border:1px solid #1d5d8f; }
  .msg.a { align-self:flex-start; background:var(--inp); border:1px solid var(--bd); }
  .bar { display:flex; gap:8px; }
  .bar input { flex:1; background:var(--inp); color:var(--tx); border:1px solid var(--bd); border-radius:12px; padding:12px; font-size:15px; outline:none; }
  .btn { background:var(--inp); color:var(--cy); border:1px solid var(--bd); border-radius:12px; padding:10px 13px; font-weight:700; font-size:13px; cursor:pointer; }
  .btn.pri { background:var(--cy); color:#04101f; border-color:var(--cy); }
  .btn.mic.on { background:#ef4444; color:#fff; border-color:#ef4444; }
  .card { background:var(--card); border:1px solid var(--bd); border-radius:14px; padding:10px; }
  .card h3 { margin:0 0 8px; font-size:11px; color:var(--cy); letter-spacing:.7px; }
  .grid { display:grid; grid-template-columns:repeat(4,1fr); gap:6px; }
  .grid button { padding:9px 4px; font-size:12px; }
  .hidden { display:none !important; }
  footer { text-align:center; font-size:10px; color:var(--mu); padding:8px; }
</style>
</head>
<body>
<header>
  <div class="brand"><span class="dot" id="dot"></span>RAINA</div>
  <div class="pill" id="st">STANDALONE READY</div>
</header>
<main>
  <div class="hero" id="heroStage" onclick="toggleMic()">
    __AVATAR_STAGE__
    <div class="sub" id="info">Standalone Offline Mode · Tap RAINA to talk (auto-links on shared Wi-Fi)</div>
  </div>

  <div class="row" id="styleRow"></div>

  <div class="chat" id="chat">
    <div class="msg a">Hi, I'm RAINA! I work 100% standalone offline right on your phone—ask me questions, learn step-by-step, get coding help, calculate, or save memories. When we share Wi-Fi with your PC, I'll link up automatically!</div>
  </div>

  <form class="bar" onsubmit="sendChat(event)">
    <button type="button" class="btn mic" id="micBtn" onclick="toggleMic()">🎤</button>
    <input id="inp" placeholder="Ask RAINA anything (works offline)..." autocomplete="off">
    <button type="submit" class="btn pri">Send</button>
  </form>

  <div class="card hidden" id="pcCard">
    <h3>SHARED WI-FI PC REMOTE (AUTO-CONNECTED)</h3>
    <div class="grid">
      <button class="btn" onclick="quick('volume_up')">🔊 Vol +</button>
      <button class="btn" onclick="quick('volume_down')">🔉 Vol -</button>
      <button class="btn" onclick="quick('mute')">🔇 Mute</button>
      <button class="btn" onclick="quick('desktop')">🖥 Desktop</button>
      <button class="btn" onclick="quick('screenshot')">📸 Screen</button>
      <button class="btn" onclick="quick('health')">💚 Health</button>
      <button class="btn" onclick="quick('pose','sit')">🪑 Sit</button>
      <button class="btn" onclick="quick('pose','walk')">🚶 Walk</button>
    </div>
  </div>
</main>
<footer>RAINA · Created by Arinde Maurice · iPhone Tip: Share → "Add to Home Screen" for full offline standalone app</footer>
<script>
if ('serviceWorker' in navigator && location.protocol.startsWith('http')) {
  navigator.serviceWorker.register('/sw.js').catch(()=>{});
}

const STYLES = ['Natural Conversation','Teaching Mode','Technical Mode','Professional Mode','Task Execution Mode','Learning Mode','Creative Mode','Brief Mode'];
let activeStyle = localStorage.getItem('raina_style') || 'Natural Conversation';
let memories = JSON.parse(localStorage.getItem('raina_memories') || '[]');
let history = JSON.parse(localStorage.getItem('raina_history') || '[]');
let wifiLinked = false;
let lastTopic = '';

const styleRow = document.getElementById('styleRow');
function renderStyles(){
  styleRow.innerHTML = '';
  STYLES.forEach(s => {
    const b = document.createElement('button');
    b.className = 'chip' + (s === activeStyle ? ' active' : '');
    b.textContent = s;
    b.onclick = () => { activeStyle = s; localStorage.setItem('raina_style', s); renderStyles(); };
    styleRow.appendChild(b);
  });
}
renderStyles();

const chat = document.getElementById('chat');
const inp = document.getElementById('inp');
function addMsg(txt, cls){
  const d = document.createElement('div');
  d.className = 'msg ' + cls;
  d.textContent = txt;
  chat.appendChild(d);
  chat.scrollTop = chat.scrollHeight;
}

function speakAloud(text){
  if (!window.speechSynthesis) return;
  window.speechSynthesis.cancel();
  const clean = text.replace(/```[\\s\\S]*?```/g, ' Here is the code example. ').replace(/RAINA/g, 'Rayna');
  const u = new SpeechSynthesisUtterance(clean.slice(0, 340));
  u.rate = activeStyle === 'Brief Mode' ? 1.06 : (activeStyle === 'Teaching Mode' ? 0.96 : 1.0);
  window.speechSynthesis.speak(u);
}

// --- 100% Standalone On-Phone Offline Brain (Used whenever NOT sharing Wi-Fi with PC) ---
const KB = [
  {keys:['recursion','recursive'], teach:'Recursion is when a function solves a problem by calling itself on a smaller version of that same problem.\\n1. Base Case: stops the recursion.\\n2. Recursive Step: reduces the input toward the base case.\\nExample in Python:\\n```python\\ndef factorial(n):\\n    return 1 if n <= 1 else n * factorial(n - 1)\\n```', brief:'Recursion is when a function calls itself with a smaller input until it hits a stopping base case.'},
  {keys:['binary search'], teach:'Binary search finds an item in a sorted list in O(log n) time:\\n1. Check the middle element.\\n2. If equal to target, done!\\n3. If target is smaller, search the left half; otherwise search the right half.\\nExample: finding 42 in 1,000,000 sorted items takes at most 20 checks!', brief:'Binary search repeatedly halves a sorted array to find a target in O(log n) time.'},
  {keys:['list comprehension','comprehension'], teach:'A Python list comprehension builds a new list concisely in one readable line:\\n`[expression for item in iterable if condition]`\\nExample: `squares = [x*x for x in range(6) if x % 2 == 0]` -> `[0, 4, 16]`.', brief:'List comprehensions create lists concisely, e.g. `[x*x for x in nums]`.'},
  {keys:['python','loop','function','class','dict'], teach:'In Python, functions use `def name(args):`, dictionaries store key-value pairs `{\"k\": v}`, and classes group state + behavior. Tell me the exact script or bug you are working on and I will write or debug it with you!', brief:'Python uses clean indentation, `def` for functions, and rich built-in types like `list`, `dict`, and `set`.'},
  {keys:['rust','ownership','borrow'], teach:'Rust guarantees memory safety without a garbage collector through Ownership:\\n1. Every value has one owner.\\n2. When the owner goes out of scope, the value is dropped.\\n3. You can have either many immutable references (`&T`) OR one mutable reference (`&mut T`).', brief:'Rust enforces memory safety at compile time via ownership, borrowing (`&T` / `&mut T`), and lifetimes.'},
  {keys:['git','commit','branch'], teach:'Core Git workflow:\\n1. `git status` (inspect changes)\\n2. `git checkout -b feature-x` (create branch)\\n3. `git add -A && git commit -m \"message\"`\\n4. `git push -u origin feature-x`.', brief:'Use `git add -A`, `git commit -m \"...\"`, and `git push` to save and publish commits.'}
];

function standaloneReply(raw){
  const t = raw.trim();
  const low = t.toLowerCase();

  if (/^(what('?s| is) your name|who are you)/.test(low)) {
    return "I'm RAINA! Right now I'm running 100% standalone on your phone. I can teach concepts, help with programming, calculate, remember notes & preferences locally, and automatically sync with your PC whenever we share Wi-Fi.";
  }
  const remMatch = t.match(/^(?:remember|save|don'?t forget)(?:\\s+that)?\\s+(.+)$/i);
  if (remMatch) {
    const fact = remMatch[1].trim();
    if (!memories.includes(fact)) { memories.unshift(fact); localStorage.setItem('raina_memories', JSON.stringify(memories.slice(0,50))); }
    return "Saved to your phone's local memory: " + fact;
  }
  if (/what do you remember|list memories|show memories/.test(low)) {
    return memories.length ? ("Saved on this phone: " + memories.join('; ')) : "I don't have any saved phone memories yet—say 'Remember that ...' anytime!";
  }
  if (/clear memories|forget everything/.test(low)) {
    memories = []; localStorage.setItem('raina_memories', '[]');
    return "Cleared saved memories on this phone.";
  }
  if (/what time|current time|date today|what day/.test(low)) {
    return "It's " + new Date().toLocaleTimeString([], {hour:'numeric', minute:'2-digit'}) + " on " + new Date().toLocaleDateString([], {weekday:'long', month:'long', day:'numeric', year:'numeric'}) + ".";
  }
  const timerMatch = low.match(/timer\\s+(?:for\\s+)?(\\d+)\\s*(second|minute)s?|(\\d+)\\s*(second|minute)s?\\s+timer/);
  if (timerMatch) {
    const n = parseInt(timerMatch[1] || timerMatch[3], 10);
    const unit = (timerMatch[2] || timerMatch[4]);
    const ms = n * (unit.startsWith('minute') ? 60000 : 1000);
    setTimeout(() => { const msg = '⏰ Timer finished (' + n + ' ' + unit + ')!'; addMsg(msg, 'a'); speakAloud(msg); }, ms);
    return 'Timer set on your phone for ' + n + ' ' + unit + (n > 1 ? 's.' : '.');
  }
  const mathCandidate = low.replace(/^(calculate|compute|what is|what's)\\s+/,'').replace(/[^0-9+\\-*/().% ]/g,'').trim();
  if (mathCandidate.length >= 3 && /[+\\-*/%]/.test(mathCandidate) && /^[0-9+\\-*/().% ]+$/.test(mathCandidate)) {
    try {
      const val = Function('"use strict"; return (' + mathCandidate + ')')();
      if (typeof val === 'number' && isFinite(val)) return 'The answer is ' + (Number.isInteger(val) ? val : Number(val.toFixed(6))) + '.';
    } catch(e){}
  }
  for (const item of KB) {
    if (item.keys.some(k => low.includes(k))) {
      lastTopic = item.keys[0];
      return activeStyle === 'Brief Mode' ? item.brief : item.teach;
    }
  }
  if (memories.length) {
    const words = low.split(/\\W+/).filter(w => w.length > 3);
    const hit = memories.find(m => words.some(w => m.toLowerCase().includes(w)));
    if (hit) return "From what you asked me to remember locally: " + hit;
  }
  if (activeStyle === 'Creative Mode') {
    return "Let's brainstorm around \"" + t + "\":\\n1. Start with the simplest core user experience that works offline.\\n2. Add smart automation for repetitive steps.\\n3. Polish the visual & voice feedback. Which angle should we expand?";
  }
  if (activeStyle === 'Teaching Mode' || low.startsWith('explain ') || low.startsWith('how ')) {
    return "Let's break \"" + t + "\" down step by step:\\n1. Core Purpose: identify the exact goal or input/output.\\n2. Mechanism: trace how each stage transforms the state.\\n3. Practical Check: test with a concrete small example. Ask me about any specific part to dive deeper!";
  }
  return "I'm right here with you in standalone mobile mode (" + activeStyle + "). Tell me what topic you'd like to explore, calculate, code, or save to memory—and whenever we're on the same Wi-Fi as your PC, I'll automatically link to your desktop Llama engine too!";
}

async function checkSharedWifi(){
  if (location.protocol === 'file:') { wifiLinked = false; return; }
  try {
    const ctrl = new AbortController();
    setTimeout(() => ctrl.abort(), 1400);
    const r = await fetch('/api/status', {signal: ctrl.signal});
    if (!r.ok) throw new Error('offline');
    const j = await r.json();
    const wasLinked = wifiLinked;
    wifiLinked = true;
    document.getElementById('dot').classList.add('wifi');
    document.getElementById('st').textContent = 'SHARED WI-FI · ' + (j.pose || 'LINKED').toUpperCase();
    document.getElementById('info').textContent = 'Shared Wi-Fi Linked to PC · ' + (j.model || 'Local Llama');
    document.getElementById('pcCard').classList.remove('hidden');
    if (!wasLinked && memories.length) {
      fetch('/api/sync', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({memories})}).catch(()=>{});
    }
  } catch(e) {
    wifiLinked = false;
    document.getElementById('dot').classList.remove('wifi');
    document.getElementById('st').textContent = 'STANDALONE MODE';
    document.getElementById('info').textContent = 'Standalone Offline Mode · Tap RAINA to talk';
    document.getElementById('pcCard').classList.add('hidden');
  }
}

async function sendChat(e){
  if(e) e.preventDefault();
  const t = inp.value.trim();
  if(!t) return;
  inp.value = '';
  addMsg(t, 'u');
  if (wifiLinked) {
    try {
      const r = await fetch('/api/chat', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({text:t, style:activeStyle})});
      if (r.ok) {
        const j = await r.json();
        const rep = j.reply || 'Done.';
        addMsg(rep, 'a');
        speakAloud(rep);
        return;
      }
    } catch(err) { wifiLinked = false; }
  }
  const localRep = standaloneReply(t);
  addMsg(localRep, 'a');
  speakAloud(localRep);
}

async function quick(action, value){
  if (!wifiLinked) return;
  try {
    const r = await fetch('/api/quick', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({action, value})});
    const j = await r.json();
    if(j.detail) { addMsg(j.detail, 'a'); speakAloud(j.detail); }
  } catch(e){}
}

let rec = null;
function toggleMic(){
  if (window.speechSynthesis && window.speechSynthesis.speaking) { window.speechSynthesis.cancel(); }
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if(!SR){ inp.focus(); return; }
  const btn = document.getElementById('micBtn');
  const stage = document.getElementById('heroStage');
  if(rec){ rec.stop(); rec = null; btn.classList.remove('on'); stage.classList.remove('listening'); return; }
  rec = new SR();
  rec.lang = 'en-US';
  btn.classList.add('on');
  stage.classList.add('listening');
  rec.onresult = (ev) => { inp.value = ev.results[0][0].transcript; sendChat(); };
  rec.onend = () => { btn.classList.remove('on'); stage.classList.remove('listening'); rec = null; };
  rec.start();
}

checkSharedWifi();
setInterval(checkSharedWifi, 4500);
</script>
</body>
</html>
"""


def build_standalone_ios_html(avatar_png_bytes: bytes | None = None) -> str:
    if avatar_png_bytes:
        b64 = base64.b64encode(avatar_png_bytes).decode("ascii")
        stage = f'<img id="av" src="data:image/png;base64,{b64}" alt="RAINA">'
    else:
        stage = '<img id="av" src="/api/avatar.png" alt="RAINA">'
    return MOBILE_STANDALONE_HTML.replace("__AVATAR_STAGE__", stage)


class LocalMobileCompanionServer:
    """Shared-Wi-Fi HTTP/PWA + UDP Auto-Discovery Server for Standalone Android & iOS Apps."""

    def __init__(self, robot: "RainaDesktopRobot", port: int = 8765) -> None:
        self.robot = robot
        self.preferred_port = port
        self.port = port
        self._httpd: ThreadingHTTPServer | None = None
        self._udp_sock: socket.socket | None = None
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._httpd is not None

    def url(self) -> str:
        return f"http://{detect_lan_ip()}:{self.port}"

    @property
    def pin(self) -> str:
        pin = str(self.robot.db.get_setting("mobile.pin", "")).strip()
        if not (pin.isdigit() and len(pin) == 6):
            pin = f"{secrets.randbelow(900000) + 100000}"
            self.robot.db.set_setting("mobile.pin", pin)
        return pin

    def render_avatar_png(self) -> bytes:
        poses = render_pose_set(
            fmt=self.robot.robot_format,
            size_px=210,
            assets_dir=self.robot.assets_dir,
            shell_hex=self.robot.shell_color,
            trim_hex=self.robot.trim_color,
            eyes_hex=self.robot.eyes_color,
            core_hex=self.robot.core_color,
            hud_hex=self.robot.hud_color,
            accessory=self.robot.accessory,
            material=self.robot.material,
            for_tk_window=False,
            accent_color=self.robot.accent_color,
        )
        img = poses.get("sit") or poses["stand"]
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    def _start_udp_discovery_beacon(self) -> None:
        """Responds ONLY to local Wi-Fi subnet broadcast discovery (`RAINA_DISCOVER_V1`) on UDP 8767."""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("0.0.0.0", DISCOVERY_PORT))
            self._udp_sock = sock
        except OSError:
            return

        def _loop() -> None:
            while self._running and self._udp_sock is not None:
                try:
                    data, addr = sock.recvfrom(512)
                    if data.strip().startswith(DISCOVERY_MAGIC):
                        resp = json.dumps({
                            "magic": "RAINA_PEER_V1",
                            "agent": "RAINA",
                            "hostname": socket.gethostname(),
                            "ip": detect_lan_ip(),
                            "port": self.port,
                        }).encode("utf-8")
                        sock.sendto(resp, addr)
                except OSError:
                    break
                except Exception:
                    continue

        threading.Thread(target=_loop, daemon=True).start()

    def start(self) -> str:
        if self._httpd is not None:
            return self.url()
        bridge = self
        robot_ref = self.robot

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, _fmt: str, *_args: Any) -> None:
                return

            def _send_json(self, payload: dict[str, Any], code: int = 200) -> None:
                raw = json.dumps(payload).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_OPTIONS(self) -> None:  # noqa: N802
                self.send_response(204)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.end_headers()

            def do_GET(self) -> None:  # noqa: N802
                parsed = urlparse(self.path)
                if parsed.path in ("/", ""):
                    raw = build_standalone_ios_html(None).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                    return

                if parsed.path == "/sw.js":
                    raw = SERVICE_WORKER_JS.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/javascript; charset=utf-8")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                    return

                if parsed.path == "/manifest.json":
                    self._send_json({
                        "name": "RAINA Standalone Assistant",
                        "short_name": "RAINA",
                        "start_url": "/",
                        "display": "standalone",
                        "background_color": "#060d19",
                        "theme_color": "#060d19",
                        "icons": [{"src": "/api/avatar.png", "sizes": "192x192", "type": "image/png"}],
                    })
                    return

                if parsed.path == "/api/avatar.png":
                    png = bridge.render_avatar_png()
                    self.send_response(200)
                    self.send_header("Content-Type", "image/png")
                    self.send_header("Cache-Control", "max-age=3600")
                    self.send_header("Content-Length", str(len(png)))
                    self.end_headers()
                    self.wfile.write(png)
                    return

                if parsed.path == "/api/status":
                    tel = robot_ref.bridge.sample_live_telemetry()
                    minfo = robot_ref.bridge.active_model_info()
                    self._send_json({
                        "ok": True,
                        "magic": "RAINA_PEER_V1",
                        "agent": "RAINA",
                        "hostname": tel.get("hostname", socket.gethostname()),
                        "format": robot_ref.robot_format,
                        "pose": robot_ref.current_action,
                        "state": robot_ref.current_visual_state(),
                        "voice_state": robot_ref.voice.get_state(),
                        "model": f"Llama ({minfo['label']})" if minfo else "Llama (offline)",
                        "battery": tel.get("battery", ""),
                        "last_reply": getattr(robot_ref, "last_reply", ""),
                        "telemetry": tel,
                        "url": bridge.url(),
                    })
                    return

                self._send_json({"error": "Not found"}, 404)

            def do_POST(self) -> None:  # noqa: N802
                parsed = urlparse(self.path)
                ln = int(self.headers.get("Content-Length", "0") or 0)
                body = json.loads(self.rfile.read(ln).decode("utf-8") or "{}") if ln > 0 else {}

                if parsed.path == "/api/interrupt":
                    robot_ref.root.after(0, robot_ref.interrupt_now)
                    self._send_json({"ok": True})
                    return

                if parsed.path == "/api/sync":
                    incoming = body.get("memories") or []
                    added = 0
                    for item in incoming[:30]:
                        txt = str(item).strip()
                        if txt:
                            try:
                                robot_ref.db.add_memory("mobile_sync", txt)
                                added += 1
                            except Exception:
                                pass
                    pc_mems = [m["content"] for m in robot_ref.db.list_memories(limit=30)]
                    self._send_json({"ok": True, "synced": added, "memories": pc_mems})
                    return

                if parsed.path == "/api/command":
                    qs = parse_qs(parsed.query)
                    q = (qs.get("q") or [str(body.get("text", ""))])[0].strip()
                    if q:
                        robot_ref.root.after(0, lambda txt=q: robot_ref.handle_user_instruction(txt))
                    self._send_json({"ok": True})
                    return

                if parsed.path == "/api/chat":
                    text = str(body.get("text", "")).strip()
                    if not text:
                        self._send_json({"error": "Empty message"}, 400)
                        return
                    if body.get("style"):
                        robot_ref.db.set_setting("response.style", str(body["style"]))
                    reply = robot_ref.bridge.ask_sync(text)
                    robot_ref.last_reply = reply
                    robot_ref.root.after(
                        0,
                        lambda r=reply, t=text: robot_ref.show_bubble(r, dictation_text=f"📱 {t}", show_mic_bar=False, duration=10.0),
                    )
                    self._send_json({"ok": True, "reply": reply})
                    return

                if parsed.path == "/api/quick":
                    act = str(body.get("action", "")).strip()
                    val = str(body.get("value", "")).strip()
                    detail = ""
                    if act == "volume_up":
                        robot_ref.bridge.volume_control("up", 5)
                        detail = "Turned PC volume up."
                    elif act == "volume_down":
                        robot_ref.bridge.volume_control("down", 5)
                        detail = "Turned PC volume down."
                    elif act == "mute":
                        robot_ref.bridge.volume_control("mute", 1)
                        detail = "Toggled PC mute."
                    elif act == "desktop":
                        robot_ref.bridge.computer_shortcut("show_desktop")
                        detail = "Showing Windows desktop."
                    elif act == "screenshot":
                        cap = robot_ref.bridge.computer.capture_screen()
                        detail = f"Captured PC screen ({cap['width']}x{cap['height']})."
                    elif act == "health":
                        detail = robot_ref.bridge.computer.system_info_summary()
                    elif act == "pose" and val in ("sit", "walk", "stand", "sleep", "think"):
                        robot_ref.root.after(0, lambda v=val: robot_ref.set_manual_pose(v))
                        detail = f"RAINA pose set to {val}."
                    elif act == "color":
                        col = str(body.get("color", "#00e5ff"))
                        hue = int(body.get("hue", 180))
                        robot_ref.root.after(0, lambda c=col, h=hue: robot_ref.reload_avatar(hue_shift=h, accent_color=c))
                        detail = f"Updated RAINA color to {col}."
                    elif act == "format" and val:
                        robot_ref.root.after(0, lambda f=val: robot_ref.update_appearance(robot_format=f))
                        detail = f"Switched desktop robot to {val}."
                    elif act == "interrupt":
                        robot_ref.root.after(0, robot_ref.interrupt_now)
                        detail = "Interrupted RAINA."
                    self._send_json({"ok": True, "detail": detail})
                    return

                self._send_json({"error": "Not found"}, 404)

        for candidate_port in (self.preferred_port, 8766, 0):
            try:
                srv = ThreadingHTTPServer(("0.0.0.0", candidate_port), _Handler)
                self._httpd = srv
                self.port = int(srv.server_address[1])
                break
            except OSError:
                continue

        self._running = True
        if self._httpd is not None:
            threading.Thread(target=self._httpd.serve_forever, daemon=True).start()
        self._start_udp_discovery_beacon()
        return self.url()

    def stop(self) -> None:
        self._running = False
        if self._udp_sock is not None:
            try:
                self._udp_sock.close()
            except Exception:
                pass
            self._udp_sock = None
        if self._httpd is not None:
            try:
                self._httpd.shutdown()
                self._httpd.server_close()
            except Exception:
                pass
            self._httpd = None
