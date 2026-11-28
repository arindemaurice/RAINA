"""Built-in RAINA Mobile Companion Web & APK Bridge (`apps/desktop_companion/mobile_bridge.py`).

Author: Arinde Maurice
Upgraded from `assistant-repo/app/desktop/phone_bridge.py` (`RYNA Mobile` Wi-Fi / Hotspot PWA):
- Auto-starts on port 8765 (fallback 8766 / random free port) when RAINA launches.
- Serves the full dark futuristic **RAINA Mobile PWA** (`/`, `/manifest.json`, `/api/avatar.png` rendering
  whichever of the 7 robots & custom colors is currently active on your PC!).
- Supports both the Android APK (`/api/status`, `/api/chat`, `/api/quick`, `/api/command`, `/api/interrupt`)
  and any phone browser over local Wi-Fi or Hotspot with zero cloud dependencies!
"""

from __future__ import annotations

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


def detect_lan_ip() -> str:
    """Detect primary LAN / Wi-Fi IPv4 address for phone connection."""
    for target in (("192.168.1.1", 80), ("10.0.0.1", 80)):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.settimeout(0.3)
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


MOBILE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
<meta name="theme-color" content="#060d19">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<link rel="manifest" href="/manifest.json">
<link rel="icon" href="/api/avatar.png">
<link rel="apple-touch-icon" href="/api/avatar.png">
<title>RAINA Mobile</title>
<style>
  :root { --bg:#060d19; --card:#0b1629; --inp:#10203a; --bd:#1e3a5f; --cy:#22d3ee; --tx:#eef5ff; --mu:#94a3b8; --gr:#34d399; }
  * { box-sizing:border-box; -webkit-tap-highlight-color:transparent; }
  body { margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--tx); display:flex; flex-direction:column; min-height:100dvh; }
  header { padding:12px 16px; background:var(--card); border-bottom:1px solid var(--bd); display:flex; align-items:center; justify-content:space-between; position:sticky; top:0; z-index:10; }
  .brand { font-weight:800; letter-spacing:.6px; font-size:16px; display:flex; align-items:center; gap:8px; }
  .dot { width:9px; height:9px; border-radius:50%; background:var(--gr); box-shadow:0 0 8px var(--gr); }
  .pill { font-size:11px; color:var(--cy); background:var(--inp); padding:4px 9px; border-radius:99px; border:1px solid var(--bd); font-weight:700; }
  main { flex:1; padding:12px; max-width:560px; width:100%; margin:0 auto; display:flex; flex-direction:column; gap:10px; }
  .hero { background:radial-gradient(circle at 50% 35%, #112a4a 0%, var(--card) 72%); border:1px solid var(--bd); border-radius:16px; padding:12px; text-align:center; }
  .hero img { width:116px; height:116px; object-fit:contain; filter:drop-shadow(0 6px 14px rgba(34,211,238,.35)); }
  .sub { font-size:11px; color:var(--mu); margin-top:4px; }
  .chat { background:var(--card); border:1px solid var(--bd); border-radius:16px; padding:10px; height:210px; overflow-y:auto; display:flex; flex-direction:column; gap:8px; }
  .msg { padding:9px 12px; border-radius:12px; font-size:14px; line-height:1.4; max-width:88%; white-space:pre-wrap; word-break:break-word; }
  .msg.u { align-self:flex-end; background:#0e3a5d; border:1px solid #1d5d8f; }
  .msg.a { align-self:flex-start; background:var(--inp); border:1px solid var(--bd); }
  .bar { display:flex; gap:8px; }
  .bar input { flex:1; background:var(--inp); color:var(--tx); border:1px solid var(--bd); border-radius:12px; padding:12px; font-size:15px; outline:none; }
  .btn { background:var(--inp); color:var(--cy); border:1px solid var(--bd); border-radius:12px; padding:10px 14px; font-weight:700; font-size:13px; cursor:pointer; }
  .btn.pri { background:var(--cy); color:#04101f; border-color:var(--cy); }
  .btn.mic.on { background:#ef4444; color:#fff; border-color:#ef4444; }
  .card { background:var(--card); border:1px solid var(--bd); border-radius:14px; padding:10px; }
  .card h3 { margin:0 0 8px; font-size:11px; color:var(--cy); letter-spacing:.7px; }
  .grid { display:grid; grid-template-columns:repeat(4,1fr); gap:6px; }
  .grid button { padding:9px 4px; font-size:12px; }
  .swatches { display:flex; gap:7px; justify-content:space-between; }
  .sw { flex:1; height:30px; border-radius:8px; border:2px solid rgba(255,255,255,.18); cursor:pointer; font-size:10px; font-weight:800; color:#04101f; }
  footer { text-align:center; font-size:10px; color:var(--mu); padding:8px; }
</style>
</head>
<body>
<header>
  <div class="brand"><span class="dot"></span>RAINA MOBILE</div>
  <div class="pill" id="st">CONNECTING...</div>
</header>
<main>
  <div class="hero">
    <img id="av" src="/api/avatar.png" alt="RAINA">
    <div class="sub" id="info">Connected to your Windows PC &amp; Local llama.cpp</div>
  </div>

  <div class="chat" id="chat">
    <div class="msg a">Hi! I'm RAINA on your phone (100% Local LAN, Zero Cloud). Type or tap 🎤 to control your PC or ask llama.cpp anything!</div>
  </div>

  <form class="bar" onsubmit="sendChat(event)">
    <button type="button" class="btn mic" id="micBtn" onclick="toggleMic()">🎤</button>
    <input id="inp" placeholder="Ask RAINA or control PC..." autocomplete="off">
    <button type="submit" class="btn pri">Send</button>
  </form>

  <div class="card">
    <h3>SWITCH DESKTOP ROBOT AVATAR</h3>
    <div class="grid">
      <button class="btn" onclick="setFmt('ryna_classic')">Orig RYNA</button>
      <button class="btn" onclick="setFmt('astra_hover_pod')">Hover-Pod</button>
      <button class="btn" onclick="setFmt('aero_bipedal')">Bipedal</button>
      <button class="btn" onclick="setFmt('cyber_analyst')">Analyst</button>
    </div>
  </div>

  <div class="card">
    <h3>PC QUICK REMOTE</h3>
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

  <div class="card">
    <h3>LIVE AVATAR COLOR</h3>
    <div class="swatches">
      <button class="sw" style="background:#94a3b8" onclick="setColor('original',0)">Orig</button>
      <button class="sw" style="background:#00e5ff" onclick="setColor('#00e5ff',180)"></button>
      <button class="sw" style="background:#2979ff" onclick="setColor('#2979ff',220)"></button>
      <button class="sw" style="background:#00e676" onclick="setColor('#00e676',140)"></button>
      <button class="sw" style="background:#ffab00" onclick="setColor('#ffab00',40)"></button>
      <button class="sw" style="background:#ff1744" onclick="setColor('#ff1744',0)"></button>
      <button class="sw" style="background:#d500f9" onclick="setColor('#d500f9',280)"></button>
      <button class="sw" style="background:#ff4081" onclick="setColor('#ff4081',330)"></button>
    </div>
  </div>
</main>
<footer>RAINA v1.0.0 · Copyright (c) 2026 Arinde Maurice · Tip: Tap browser menu → "Add to Home Screen"</footer>
<script>
const chat = document.getElementById('chat');
const inp = document.getElementById('inp');
function addMsg(txt, cls){
  const d = document.createElement('div');
  d.className = 'msg ' + cls;
  d.textContent = txt;
  chat.appendChild(d);
  chat.scrollTop = chat.scrollHeight;
}
async function refreshStatus(){
  try {
    const r = await fetch('/api/status');
    const j = await r.json();
    document.getElementById('st').textContent = (j.pose || 'READY').toUpperCase();
    document.getElementById('info').textContent = (j.model || 'llama.cpp') + (j.battery ? ' · ' + j.battery : '');
  } catch(e) {
    document.getElementById('st').textContent = 'OFFLINE';
  }
}
async function sendChat(e){
  if(e) e.preventDefault();
  const t = inp.value.trim();
  if(!t) return;
  inp.value = '';
  addMsg(t, 'u');
  try {
    const r = await fetch('/api/chat', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({text:t})});
    const j = await r.json();
    const reply = j.reply || 'Done.';
    addMsg(reply, 'a');
    if(window.speechSynthesis && reply.length < 260){
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(new SpeechSynthesisUtterance(reply));
    }
    refreshStatus();
  } catch(err) {
    addMsg('Connection error: ' + err, 'a');
  }
}
async function quick(action, value){
  try {
    const r = await fetch('/api/quick', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({action, value})});
    const j = await r.json();
    if(j.detail) addMsg(j.detail, 'a');
    refreshStatus();
  } catch(e){}
}
async function setColor(color, hue){
  await fetch('/api/quick', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({action:'color', color, hue})});
  setTimeout(() => { document.getElementById('av').src = '/api/avatar.png?t=' + Date.now(); }, 180);
}
async function setFmt(fmt){
  await fetch('/api/quick', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({action:'format', value:fmt})});
  setTimeout(() => { document.getElementById('av').src = '/api/avatar.png?t=' + Date.now(); refreshStatus(); }, 220);
}
let rec = null;
function toggleMic(){
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if(!SR){ alert('Voice input requires Chrome on Android or Safari on iPhone.'); return; }
  const btn = document.getElementById('micBtn');
  if(rec){ rec.stop(); rec = null; btn.classList.remove('on'); return; }
  rec = new SR();
  rec.lang = 'en-US';
  btn.classList.add('on');
  rec.onresult = (ev) => { inp.value = ev.results[0][0].transcript; sendChat(); };
  rec.onend = () => { btn.classList.remove('on'); rec = null; };
  rec.start();
}
refreshStatus();
setInterval(refreshStatus, 4000);
</script>
</body>
</html>
"""


class LocalMobileCompanionServer:
    """Thread-safe local Wi-Fi HTTP/PWA & Android APK companion server embedded in RAINA."""

    def __init__(self, robot: "RainaDesktopRobot", port: int = 8765) -> None:
        self.robot = robot
        self.preferred_port = port
        self.port = port
        self._httpd: ThreadingHTTPServer | None = None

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
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self) -> None:  # noqa: N802
                parsed = urlparse(self.path)
                if parsed.path in ("/", ""):
                    raw = MOBILE_HTML.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                    return

                if parsed.path == "/manifest.json":
                    self._send_json({
                        "name": "RAINA Mobile Companion",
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
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("Content-Length", str(len(png)))
                    self.end_headers()
                    self.wfile.write(png)
                    return

                if parsed.path == "/api/status":
                    tel = robot_ref.bridge.sample_live_telemetry()
                    gguf = robot_ref.bridge.active_gguf_path()
                    self._send_json({
                        "ok": True,
                        "agent": "RAINA v1.0.0",
                        "author": "Arinde Maurice",
                        "format": robot_ref.robot_format,
                        "pose": robot_ref.current_action,
                        "state": robot_ref.voice.get_state(),
                        "voice_state": robot_ref.voice.get_state(),
                        "model": f"llama.cpp ({gguf.name})" if gguf else "llama.cpp (offline)",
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

        if self._httpd is not None:
            threading.Thread(target=self._httpd.serve_forever, daemon=True).start()
        return self.url()

    def stop(self) -> None:
        if self._httpd is not None:
            try:
                self._httpd.shutdown()
                self._httpd.server_close()
            except Exception:
                pass
            self._httpd = None
