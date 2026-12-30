"""Die echte Logger-Firmware im Browser bedienen, ohne Hardware.

  python3 firmware/test/logger_im_browser.py [port]     dann http://127.0.0.1:8088 öffnen
Rad bewegen:  curl 'http://127.0.0.1:8088/_welt?vorn=60'     (Befehle wie in sim.cpp, z. B. hinten=20, halt=35, schuettel=60)
Einstellungen des Nachbaus als Umgebungsvariablen, z. B. DREH=22 (beide Boxen V2), RAUSCH=0.7, MITSD=1, AGC=112,64. V3=1 nimmt den Logger V3 (XIAO ESP32S3), dazu AKKU=3950 in mV"""
import http.server, os, subprocess, sys, threading, time, urllib.parse

HIER = os.path.dirname(os.path.abspath(__file__))


class Logger:
    def __init__(self, zustand='/tmp/fw/browser.bin', neu=True, **env):
        os.makedirs('/tmp/fw', exist_ok=True)
        v3 = str(env.get('V3', os.environ.get('V3', ''))) == '1'; prog = '/tmp/fw/sim_dienst' + ('3' if v3 else '')
        subprocess.run(['g++', '-std=c++17', '-O2', '-w', '-I.', *(['-DCONFIG_IDF_TARGET_ESP32S3=1'] if v3 else []), 'sim.cpp', '-o', prog], check=True, cwd=HIER)
        if neu or not os.path.exists(zustand): open(zustand, 'wb').write(b'\xff' * (0x5E0000 if v3 else 0x260000) + b'\0\0\0\0')
        self.p = subprocess.Popen([prog, zustand, 'dienst'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={**os.environ, **{k: str(v) for k, v in env.items()}})
        self.sperre = threading.Lock(); self.p.stdout.readline(); self.zuletzt = time.time()

    def _zeile(self, z): self.p.stdin.write((z + '\n').encode()); self.p.stdin.flush()

    def zeit(self, s):
        """virtuelle Uhr des Loggers vorstellen"""
        with self.sperre: self._zeile(f'T {s}'); self.p.stdout.readline(); self.zuletzt = time.time()

    def welt(self, befehl):
        with self.sperre:
            self._zeile('B ' + befehl); aus = []
            while (z := self.p.stdout.readline().decode()) not in ('ENDE\n', ''): aus.append(z)
            self.zuletzt = time.time(); return ''.join(aus)

    def anfrage(self, art, url, bereich=''):
        with self.sperre:
            jetzt = time.time(); self._zeile(f'T {min(5, jetzt - self.zuletzt):.3f}'); self.p.stdout.readline(); self.zuletzt = jetzt
            self._zeile(f'R {art} {url} {bereich}'); code, typ, n, kopf = self.p.stdout.readline().decode().rstrip('\n').split('\t')
            return int(code), typ, dict(k.split(': ', 1) for k in kopf.split('\x1f') if k), self.p.stdout.read(int(n))

    def ende(self): self.p.kill()


def server(logger, port=0, stoerung=None):
    """stoerung(pfad) -> None oder Anzahl Bytes, nach der die Verbindung abreißt"""
    class H(http.server.BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.0'
        def log_message(self, *a): pass
        def bedienen(self, art):
            if self.path.startswith('/_welt?'):
                t = logger.welt(urllib.parse.unquote(self.path[7:])).encode(); self.send_response(200); self.end_headers(); self.wfile.write(t); return
            code, typ, kopf, body = logger.anfrage(art, self.path, self.headers.get('Range', ''))
            weg = stoerung(self.path) if stoerung else None
            self.send_response(code)
            if typ: self.send_header('Content-Type', typ)
            for k, v in kopf.items(): self.send_header(k, v)
            self.send_header('Content-Length', str(len(body))); self.end_headers()
            try: self.wfile.write(body if weg is None else body[:weg])
            except OSError: pass
        def do_GET(self): self.bedienen('GET')
        def do_POST(self): self.bedienen('POST')
    s = http.server.ThreadingHTTPServer(('127.0.0.1', port), H); threading.Thread(target=s.serve_forever, daemon=True).start(); return s


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8088
    l = Logger(); server(l, port); print(f'http://127.0.0.1:{port}   Ende mit Strg+C')
    try:
        while True: time.sleep(1)
    except KeyboardInterrupt: l.ende()
