# Adarna Kard — online server (Python 3 lang, walang kailangang i-install)
import http.server, socketserver, json, queue, os, re, threading
from urllib.parse import urlparse, parse_qs
HERE = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("PORT", 8000))
rooms = {}  # code -> {"state": str, "clients": [queue]}
lock = threading.Lock()

def room_of(path):
    r = re.sub(r"[^A-Z0-9]", "", parse_qs(urlparse(path).query).get("r", [""])[0].upper())[:12]
    return r or None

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
                if r not in rooms and len(rooms) >= 300: rooms.pop(next(iter(rooms)))
                R = rooms.setdefault(r, {"state": "null", "clients": []})
                R["clients"].append(q); q.put(R["state"])
            try:
                while True:
                    try: msg = "data: " + q.get(timeout=15) + "\n\n"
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
        r = room_of(self.path)
        n = int(self.headers.get("Content-Length", 0))
        if not r or n > 300000: return self.send_error(400)
        try: s = json.dumps(json.loads(self.rfile.read(n).decode()), ensure_ascii=False)
        except Exception: return self.send_error(400)
        with lock:
            R = rooms.setdefault(r, {"state": "null", "clients": []})
            R["state"] = s
            for q in R["clients"]: q.put(s)
        self.send_response(204); self.end_headers()

class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True

print("Adarna Kard running on port", PORT)
S(("0.0.0.0", PORT), H).serve_forever()
