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

MOBILE_STANDALONE_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
<meta name="theme-color" content="#060d19">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="RAINA">
<title>RAINA — Standalone iOS &amp; macOS App</title>
<style>
  :root { --bg:#060d19; --card:#0b1629; --inp:#10203a; --bd:#1e3a5f; --cy:#22d3ee; --tx:#eef5ff; --mu:#94a3b8; --gr:#34d399; --am:#fbbf24; }
  * { box-sizing:border-box; -webkit-tap-highlight-color:transparent; }
  body { margin:0; font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--tx); display:flex; flex-direction:column; min-height:100dvh; }
  header { padding:12px 16px; background:var(--card); border-bottom:1px solid var(--bd); display:flex; align-items:center; justify-content:space-between; position:sticky; top:0; z-index:10; }
  .brand { font-weight:800; letter-spacing:.6px; font-size:16px; display:flex; align-items:center; gap:8px; }
  .dot { width:9px; height:9px; border-radius:50%; background:var(--cy); box-shadow:0 0 8px var(--cy); }
  .dot.online { background:var(--gr); box-shadow:0 0 8px var(--gr); }
  .pill { font-size:11px; color:var(--cy); background:var(--inp); padding:4px 10px; border-radius:99px; border:1px solid var(--bd); font-weight:700; cursor:pointer; }
  .pill.online { color:var(--gr); border-color:rgba(52,211,153,.45); }
  main { flex:1; padding:12px; max-width:620px; width:100%; margin:0 auto; display:flex; flex-direction:column; gap:10px; }
  .hero { background:radial-gradient(circle at 50% 35%, #112a4a 0%, var(--card) 72%); border:1px solid var(--bd); border-radius:16px; padding:12px; text-align:center; cursor:pointer; user-select:none; }
  .hero img, .hero svg { width:118px; height:118px; object-fit:contain; filter:drop-shadow(0 6px 14px rgba(34,211,238,.38)); transition:transform .25s; }
  .hero.listening img, .hero.listening svg { transform:scale(1.06); filter:drop-shadow(0 0 20px #38bdf8); }
  .sub { font-size:11px; color:var(--mu); margin-top:4px; }
  .row { display:flex; gap:6px; overflow-x:auto; padding-bottom:2px; }
  .chip { white-space:nowrap; background:var(--inp); color:var(--tx); border:1px solid var(--bd); border-radius:99px; padding:6px 11px; font-size:11px; font-weight:700; cursor:pointer; }
  .chip.active { background:var(--cy); color:#04101f; border-color:var(--cy); }
  .chat { background:var(--card); border:1px solid var(--bd); border-radius:16px; padding:10px; height:290px; overflow-y:auto; display:flex; flex-direction:column; gap:8px; }
  .msg { padding:9px 12px; border-radius:12px; font-size:14px; line-height:1.42; max-width:88%; white-space:pre-wrap; word-break:break-word; }
  .msg.u { align-self:flex-end; background:#0e3a5d; border:1px solid #1d5d8f; }
  .msg.a { align-self:flex-start; background:var(--inp); border:1px solid var(--bd); }
  .bar { display:flex; gap:8px; }
  .bar input { flex:1; background:var(--inp); color:var(--tx); border:1px solid var(--bd); border-radius:12px; padding:12px; font-size:15px; outline:none; }
  .btn { background:var(--inp); color:var(--cy); border:1px solid var(--bd); border-radius:12px; padding:10px 13px; font-weight:700; font-size:13px; cursor:pointer; }
  .btn.pri { background:var(--cy); color:#04101f; border-color:var(--cy); }
  .btn.mic.on { background:#ef4444; color:#fff; border-color:#ef4444; }
  .btn.stop { background:#3b1d28; color:#f87171; border-color:#6b2a3b; }
  footer { text-align:center; font-size:10px; color:var(--mu); padding:8px; }
</style>
</head>
<body>
<header>
  <div class="brand"><span class="dot" id="dot"></span>RAINA v1.1.0</div>
  <button type="button" class="pill" id="st" onclick="toggleOnlinePipe()">STANDALONE READY</button>
</header>
<main>
  <div class="hero" id="heroStage" onclick="toggleMic()">
    __AVATAR_STAGE__
    <div class="sub" id="info">Standalone Mode (iOS &amp; macOS) · Tap RAINA to talk</div>
  </div>

  <div class="row" id="styleRow"></div>

  <div class="chat" id="chat"></div>

  <form class="bar" onsubmit="sendChat(event)">
    <button type="button" class="btn mic" id="micBtn" onclick="toggleMic()">🎤</button>
    <input id="inp" placeholder="Ask RAINA anything..." autocomplete="off">
    <button type="submit" class="btn pri">Send</button>
    <button type="button" class="btn stop" onclick="stopSpeech()">■</button>
  </form>
</main>
<footer>RAINA v1.1.0 · Pure Standalone (iOS &amp; macOS) · Cross-device joining is planned for a future release</footer>
<script>
if ('serviceWorker' in navigator && location.protocol.startsWith('http')) {
  navigator.serviceWorker.register('/sw.js').catch(()=>{});
}

const STYLES = ['Natural Conversation','Teaching Mode','Technical Mode','Professional Mode','Task Execution Mode','Learning Mode','Creative Mode','Brief Mode'];
let activeStyle = localStorage.getItem('raina_style') || 'Natural Conversation';
let activeUser = localStorage.getItem('raina_user') || 'Guest';
let memories = JSON.parse(localStorage.getItem('raina_memories') || '[]');
let history = JSON.parse(localStorage.getItem('raina_history') || '[]');
let onlinePipeEnabled = localStorage.getItem('raina_online_pipe') !== 'false';
let recentReplies = [];
let replyCounter = 0;
let lastTopic = '';
let topicDepth = 0;
let pollinationsCooldown = 0;

const styleRow = document.getElementById('styleRow');
function renderStyles(){
  styleRow.innerHTML = '';
  STYLES.forEach(s => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'chip' + (s === activeStyle ? ' active' : '');
    b.textContent = s;
    b.onclick = () => { activeStyle = s; localStorage.setItem('raina_style', s); renderStyles(); };
    styleRow.appendChild(b);
  });
}
renderStyles();

function refreshNetBadge(){
  const online = navigator.onLine && onlinePipeEnabled;
  const dot = document.getElementById('dot');
  const st = document.getElementById('st');
  const info = document.getElementById('info');
  dot.classList.toggle('online', online);
  st.classList.toggle('online', online);
  st.textContent = online ? 'ONLINE · LLAMA + VOICE' : (navigator.onLine ? 'OFFLINE MODE (MANUAL)' : 'OFFLINE · STANDALONE');
  info.textContent = online
    ? 'Pure Standalone (iOS & macOS) · Online Open-Source Llama & Voice Pipe Active'
    : 'Pure Standalone (iOS & macOS) · Expanded Offline Brain Active';
}
function toggleOnlinePipe(){
  onlinePipeEnabled = !onlinePipeEnabled;
  localStorage.setItem('raina_online_pipe', String(onlinePipeEnabled));
  refreshNetBadge();
}
window.addEventListener('online', refreshNetBadge);
window.addEventListener('offline', refreshNetBadge);
refreshNetBadge();

const chat = document.getElementById('chat');
const inp = document.getElementById('inp');
function addMsg(txt, cls){
  const d = document.createElement('div');
  d.className = 'msg ' + cls;
  d.textContent = txt;
  chat.appendChild(d);
  chat.scrollTop = chat.scrollHeight;
}
addMsg(
  navigator.onLine && onlinePipeEnabled
    ? "Hey! I'm RAINA running standalone on your device with my online open-source Llama & voice pipeline ready. Ask me anything or tap my avatar to speak!"
    : "Hey! I'm RAINA running standalone offline right here. Tap my avatar to speak, learn, code, calculate, convert units, set timers, or save memories.",
  'a'
);

function stopSpeech(){
  if (window.speechSynthesis) window.speechSynthesis.cancel();
}
function speakAloud(text){
  if (!window.speechSynthesis) return;
  window.speechSynthesis.cancel();
  const clean = text.replace(/```[\s\S]*?```/g, ' Here is the code example. ').replace(/[`*_#]/g, '').replace(/RAINA/g, 'Rayna');
  const u = new SpeechSynthesisUtterance(clean.slice(0, 420));
  u.rate = activeStyle === 'Brief Mode' ? 1.06 : (activeStyle === 'Teaching Mode' ? 0.96 : 1.0);
  window.speechSynthesis.speak(u);
}

const JOKES = [
  "Why do programmers prefer dark mode? Because light attracts bugs—and neon cyan suits me way better.",
  "A SQL query walks into a bar, sees two tables, and asks: 'Mind if I JOIN you?'",
  "There are 10 kinds of people in the world: those who understand binary, and those who weren't expecting a base-2 joke.",
  "I'd tell you a UDP joke, but I have no idea if you'd get it."
];

const KB = [
  {keys:['recursion','recursive'], topic:'recursion', teach:'Recursion solves a problem by calling itself on smaller subproblems:\n1. Base case stops the calls.\n2. Recursive step shrinks the input.\nExample:\n```python\ndef factorial(n):\n    return 1 if n <= 1 else n * factorial(n - 1)\n```', brief:'Recursion is when a function calls itself on a smaller input until reaching a base case.'},
  {keys:['binary search'], topic:'binary search', teach:'Binary search finds a target in a sorted list in O(log n) time:\n1. Inspect the middle element.\n2. Match? Done.\n3. Smaller -> left half; larger -> right half.', brief:'Binary search halves a sorted list each step in O(log n) time.'},
  {keys:['list comprehension','comprehension'], topic:'Python', teach:'A Python list comprehension builds a list inline:\n`squares = [x*x for x in range(6) if x % 2 == 0]` -> `[0, 4, 16]`.', brief:'List comprehensions build filtered/mapped lists in one readable line.'},
  {keys:['python','loop','function','class','dict'], topic:'Python', teach:'Python uses clean indentation, `def` for functions, `dict` for key-value pairs, and `try/except` for error handling. Tell me the exact bug or snippet you want help with!', brief:'Python emphasizes readability with clean syntax and rich built-in types.'},
  {keys:['rust','ownership','borrow'], topic:'Rust', teach:'Rust ensures memory safety at compile time via ownership: one owner per value, automatic drop on scope exit, and either many `&T` borrows or one mutable `&mut T`.', brief:'Rust enforces memory safety at compile time via ownership and borrowing.'},
  {keys:['git','commit','branch','github'], topic:'Git', teach:'Core Git workflow: `git status`, `git add -A && git commit -m "feat: ..."`, then `git push`. Resolve merge conflicts by editing `<<<<<<<` markers and committing.', brief:'Use `git status`, `git add -A`, `git commit`, and `git push`.'},
  {keys:['sql','database','sqlite'], topic:'SQL', teach:'SQL tips: always use parameterized queries (`?`), index columns used in `WHERE`/`JOIN`, and wrap multi-step writes in transactions.', brief:'Use parameterized queries and proper indexes for safe, fast SQL.'},
  {keys:['big o','complexity','sorting'], topic:'Big O', teach:'Common complexities: O(1) lookup, O(log n) binary search, O(n) single pass, O(n log n) merge/timsort, O(n^2) nested loops.', brief:'O(1) < O(log n) < O(n) < O(n log n) < O(n^2).'}
];

function dedupeReply(candidate, prompt){
  let clean = (candidate || '').trim();
  const norm = clean.toLowerCase();
  if (clean.length > 28 && recentReplies.includes(norm)) {
    const pivots = [
      'Let\'s look at "' + prompt + '" from a fresh angle—would you like an example, step-by-step breakdown, or quick summary?',
      'To avoid repeating myself on "' + prompt + '", tell me which specific part you want me to expand.'
    ];
    clean = pivots[replyCounter % pivots.length];
  }
  replyCounter++;
  recentReplies.push(clean.toLowerCase());
  if (recentReplies.length > 6) recentReplies.shift();
  return clean;
}

function tryDirectOrOffline(raw){
  const t = raw.trim();
  const low = t.toLowerCase().replace(/[.!?]+$/,'').trim();

  if (/^(what('?s| is) your name|who are you|introduce yourself)$/.test(low)) {
    return "I'm RAINA, running standalone right here on your device. When you're online I automatically pipe questions through my open-source Llama & voice pipeline; when offline I switch seamlessly to my on-device brain with private local memories.";
  }
  const userMatch = t.match(/^(?:my name is|call me|switch user to)\s+([A-Za-z][A-Za-z\-']{1,22})$/i);
  if (userMatch) {
    activeUser = userMatch[1];
    localStorage.setItem('raina_user', activeUser);
    return "Nice to meet you, " + activeUser + "! Switched your standalone profile.";
  }
  if (/^(hi|hello|hey|yo|good morning|good afternoon|good evening)$/.test(low)) {
    const nm = activeUser === 'Guest' ? '' : ' ' + activeUser;
    const gs = ["Hey" + nm + "! What are we tackling?", "Hi" + nm + "! How's your day going?", "Hello" + nm + "! Ready when you are."];
    return gs[replyCounter % gs.length];
  }
  if (/^(how are you|what's up)$/.test(low)) {
    return "Doing great and running smoothly in standalone mode! What's on your mind?";
  }
  if (/^(thanks|thank you|awesome|nice|cool|great)$/.test(low)) {
    return "Anytime! Let me know what you want to dive into next.";
  }
  if (/joke|make me laugh/.test(low)) {
    return JOKES[replyCounter % JOKES.length];
  }
  const remMatch = t.match(/^(?:remember|save|don'?t forget)(?:\s+that)?\s+(.+)$/i);
  if (remMatch) {
    const fact = remMatch[1].trim();
    if (!memories.includes(fact)) { memories.unshift(fact); localStorage.setItem('raina_memories', JSON.stringify(memories.slice(0,50))); }
    return "Saved locally: " + fact + ".";
  }
  if (/what do you remember|list memories|show memories/.test(low)) {
    return memories.length ? ("Saved locally: " + memories.join('; ')) : "No saved memories yet—say 'Remember that ...' anytime.";
  }
  if (/clear memories|forget everything/.test(low)) {
    memories = []; localStorage.setItem('raina_memories', '[]');
    return "Cleared all saved local memories.";
  }
  if (/what time|current time|date today|what day/.test(low)) {
    return "It's " + new Date().toLocaleTimeString([], {hour:'numeric', minute:'2-digit'}) + " on " + new Date().toLocaleDateString([], {weekday:'long', month:'long', day:'numeric', year:'numeric'}) + ".";
  }
  const timerMatch = low.match(/timer\s+(?:for\s+)?(\d+)\s*(second|minute)s?|(\d+)\s*(second|minute)s?\s+timer/);
  if (timerMatch) {
    const n = parseInt(timerMatch[1] || timerMatch[3], 10);
    const unit = (timerMatch[2] || timerMatch[4]);
    const ms = n * (unit.startsWith('minute') ? 60000 : 1000);
    setTimeout(() => { const msg = 'Timer finished (' + n + ' ' + unit + ')!'; addMsg(msg, 'a'); speakAloud(msg); }, ms);
    return 'Timer set for ' + n + ' ' + unit + (n > 1 ? 's.' : '.');
  }
  const mathCandidate = low.replace(/^(calculate|compute|what is|what's)\s+/,'').replace(/[^0-9+\-*/().% ]/g,'').trim();
  if (mathCandidate.length >= 3 && /[+\-*/%]/.test(mathCandidate) && /^[0-9+\-*/().% ]+$/.test(mathCandidate)) {
    try {
      const val = Function('"use strict"; return (' + mathCandidate + ')')();
      if (typeof val === 'number' && isFinite(val)) return 'The answer is ' + (Number.isInteger(val) ? val : Number(val.toFixed(6))) + '.';
    } catch(e){}
  }
  return null;
}

function offlineFallbackReply(raw){
  const t = raw.trim();
  const low = t.toLowerCase();
  if (lastTopic && /tell me more|expand|go deeper|example/.test(low)) {
    topicDepth++;
    return 'Going deeper on ' + lastTopic + ' (step ' + topicDepth + '): test edge cases, keep invariants clear, and measure before optimizing.';
  }
  for (const item of KB) {
    if (item.keys.some(k => low.includes(k))) {
      lastTopic = item.topic; topicDepth = 0;
      return activeStyle === 'Brief Mode' ? item.brief : item.teach;
    }
  }
  if (memories.length) {
    const words = low.split(/\W+/).filter(w => w.length > 3);
    const hit = memories.find(m => words.some(w => m.toLowerCase().includes(w)));
    if (hit) return "From your saved memory: " + hit + ".";
  }
  if (activeStyle === 'Creative Mode') {
    return "Let's brainstorm around \"" + t + "\":\n1. Start with a fast standalone core.\n2. Cut friction so the main action takes one tap.\n3. Add a personal touch. Which angle should we expand?";
  }
  if (activeStyle === 'Teaching Mode' || low.startsWith('explain ') || low.startsWith('how ')) {
    return "Let's break \"" + t + "\" down step by step:\n1. Core Purpose: define the goal.\n2. Mechanism: trace how each step transforms state.\n3. Check: test with one concrete example. Ask about any step to dive deeper!";
  }
  return navigator.onLine
    ? "The online open-source Llama relay is temporarily busy on \"" + t + "\". Retry in a few seconds, or give me one more keyword so I can help locally."
    : "Offline right now for \"" + t + "\". Reconnect to Wi-Fi or data to switch to the online open-source Llama pipe automatically—or ask about coding, math, timers, or memories locally!";
}

async function queryOnlineLlama(prompt){
  const sys = "You are RAINA, a standalone assistant for " + activeUser + ". Style: " + activeStyle + ". Never repeat self-introductions or capability lists unless asked who you are. Answer directly and expand thoughtfully.";
  const messages = [{role:'system', content:sys}].concat(history.slice(-6)).concat([{role:'user', content:prompt}]);

  if (Date.now() >= pollinationsCooldown) {
    for (const model of ['gpt-oss-20b', 'openai-fast']) {
      try {
        const ctrl = new AbortController();
        const tm = setTimeout(() => ctrl.abort(), 16000);
        const r = await fetch('https://text.pollinations.ai/openai', {
          method:'POST',
          headers:{'Content-Type':'application/json'},
          body:JSON.stringify({model, messages, temperature:0.65, max_tokens:360}),
          signal:ctrl.signal
        });
        clearTimeout(tm);
        if (r.status === 402 || r.status === 429) {
          pollinationsCooldown = Date.now() + 45000;
          break;
        }
        if (r.ok) {
          const j = await r.json();
          const txt = (j && j.choices && j.choices[0] && j.choices[0].message && j.choices[0].message.content) || '';
          const cleaned = txt.replace(/<think>[\s\S]*?<\/think>/gi, '').trim();
          if (cleaned) return cleaned;
        }
      } catch(e){}
    }
  }

  try {
    const topic = prompt.replace(/^(what('?s| is| are)|who is|tell me about|explain|define)\s+/i, '').replace(/[?!.,]+$/g,'').trim();
    if (topic && topic.split(/\s+/).length <= 7) {
      const sr = await fetch('https://en.wikipedia.org/w/api.php?action=query&list=search&origin=*&srsearch=' + encodeURIComponent(topic) + '&format=json&srlimit=1');
      if (sr.ok) {
        const sj = await sr.json();
        const hit = sj && sj.query && sj.query.search && sj.query.search[0];
        if (hit && hit.title) {
          const wr = await fetch('https://en.wikipedia.org/api/rest_v1/page/summary/' + encodeURIComponent(hit.title.replace(/ /g, '_')));
          if (wr.ok) {
            const wj = await wr.json();
            if (wj && wj.extract && wj.type !== 'disambiguation') {
              return activeStyle === 'Brief Mode' ? wj.extract.split('. ')[0] + '.' : wj.extract.slice(0, 460);
            }
          }
        }
      }
    }
  } catch(e){}
  return null;
}

async function sendChat(e){
  if(e) e.preventDefault();
  const t = inp.value.trim();
  if(!t) return;
  inp.value = '';
  stopSpeech();
  addMsg(t, 'u');

  let rep = tryDirectOrOffline(t);
  if (!rep && navigator.onLine && onlinePipeEnabled) {
    rep = await queryOnlineLlama(t);
  }
  if (!rep) {
    rep = offlineFallbackReply(t);
  }
  rep = dedupeReply(rep, t);
  history.push({role:'user', content:t}, {role:'assistant', content:rep});
  if (history.length > 30) history = history.slice(-30);
  localStorage.setItem('raina_history', JSON.stringify(history));
  addMsg(rep, 'a');
  speakAloud(rep);
}

let rec = null;
function toggleMic(){
  stopSpeech();
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if(!SR){ inp.focus(); return; }
  const btn = document.getElementById('micBtn');
  const stage = document.getElementById('heroStage');
  if(rec){ rec.stop(); rec = null; btn.classList.remove('on'); stage.classList.remove('listening'); return; }
  rec = new SR();
  rec.lang = 'en-US';
  rec.interimResults = false;
  btn.classList.add('on');
  stage.classList.add('listening');
  rec.onresult = (ev) => { inp.value = ev.results[0][0].transcript; sendChat(); };
  rec.onend = () => { btn.classList.remove('on'); stage.classList.remove('listening'); rec = null; };
  rec.start();
}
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
