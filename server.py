# Adarna Kard — online server (Python 3 lang, walang kailangang i-install)
import http.server, socketserver, json, queue, os, re, threading
from urllib.parse import urlparse, parse_qs
HERE = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("PORT", 8000))
rooms = {}  # code -> {"state","clients","chat","off"}
lock = threading.Lock()

def room_of(path):
    r = re.sub(r"[^A-Z0-9]", "", parse_qs(urlparse(path).query).get("r", [""])[0].upper())[:12]
    return r or None

def get_room(r):
    if r not in rooms and len(rooms) >= 300: rooms.pop(next(iter(rooms)))
    return rooms.setdefault(r, {"state": "null", "clients": [], "chat": [], "off": False})

def chat_json(R): return json.dumps({"m": R["chat"], "off": R["off"]}, ensure_ascii=False)

def bc(R, kind, data):
    for q in R["clients"]: q.put((kind, data))

class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        p = urlparse(self.path).path
        if p == "/events":
            r = room_of(self.path)
            if not r: return self.send_error(400)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("X-Accel-Buffering", "no")
            self.end_headers()
            q = queue.Queue()
            with lock:
                R = get_room(r)
                R["clients"].append(q); q.put(("m", R["state"])); q.put(("chat", chat_json(R)))
            try:
                while True:
                    try:
                        k, d = q.get(timeout=15)
                        msg = ("event: chat\n" if k == "chat" else "") + "data: " + d + "\n\n"
                    except queue.Empty: msg = ": ping\n\n"
                    self.wfile.write(msg.encode()); self.wfile.flush()
            except Exception: pass
            finally:
                with lock:
                    if r in rooms and q in rooms[r]["clients"]: rooms[r]["clients"].remove(q)
        else:
            data = open(os.path.join(HERE, "index.html"), "rb").read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers(); self.wfile.write(data)
    def do_POST(self):
        p = urlparse(self.path).path; r = room_of(self.path)
        n = int(self.headers.get("Content-Length", 0))
        if not r or n > 300000: return self.send_error(400)
        body = self.rfile.read(n).decode()
        try: data = json.loads(body)
        except Exception: return self.send_error(400)
        code = 204
        with lock:
            R = get_room(r)
            if p == "/state":
                s = json.dumps(data, ensure_ascii=False); R["state"] = s; bc(R, "m", s)
            elif p == "/chat":
                name = str(data.get("n", ""))[:20]; text = str(data.get("t", "")).strip()[:120]
                if R["off"]: code = 403
                elif text:
                    R["chat"] = (R["chat"] + [{"n": name, "t": text}])[-60:]; bc(R, "chat", chat_json(R))
            elif p == "/chatctl":
                a = data.get("a")
                if a == "off": R["off"] = True
                elif a == "on": R["off"] = False
                elif a == "clear": R["chat"] = []
                bc(R, "chat", chat_json(R))
            else: code = 404
        self.send_response(code); self.end_headers()

class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True

print("Adarna Kard running on port", PORT)
S(("0.0.0.0", PORT), H).serve_forever()
