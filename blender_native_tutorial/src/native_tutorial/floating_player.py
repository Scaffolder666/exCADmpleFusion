"""Standalone localhost HTML player for Blender's original modeling viewport.

The HTTP worker serves UI and queues commands. All Blender operations and
state mutation happen on Blender's existing MAIN thread/timer.
"""
from __future__ import annotations
import json
import platform
import queue
import secrets
import subprocess
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ACTIONS = frozenset({'PLAY','PAUSE','PREVIOUS','NEXT','REPEAT','RESTART',
                     'EXPLORE','HIDE','STEP','PHASE','SEEK','SPEED',
                     'INCLUDE','ALL','NONE','IMPORT','FRAME'})
MAX_BODY = 2_000_000


class PlayerBridge:
    def __init__(self, html_path: Path):
        self.html_path = Path(html_path)
        self.inbox = queue.Queue(maxsize=64)
        self.lock = threading.Lock()
        self.state = {'ready': False, 'steps': [], 'playing': False,
                      'status': 'Open Blender to load a tutorial'}
        self.server = None
        self.thread = None
        self.token = secrets.token_urlsafe(24)
        self.url = None
        self.origin = None

    def update(self, state):
        with self.lock:
            self.state = state

    def read(self):
        with self.lock:
            return dict(self.state)

    def start(self):
        if self.server:
            return self.url
        parent = self
        prefix = '/player/' + self.token

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                return

            def _reply(self, status, data, content_type):
                self.send_response(status)
                self.send_header('Content-Type', content_type)
                self.send_header('Cache-Control', 'no-store')
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.send_header('Referrer-Policy', 'no-referrer')
                self.send_header('Content-Security-Policy',
                                 "default-src 'self'; script-src 'self'; style-src 'self'; "
                                 "img-src 'self'; connect-src 'self'; object-src 'none'; "
                                 "base-uri 'none'; frame-ancestors 'none'")
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path in (prefix, prefix + '/'):
                    try:
                        data = parent.html_path.read_bytes()
                    except OSError:
                        self._reply(500, b'Missing floating player HTML', 'text/plain')
                        return
                    self._reply(200, data, 'text/html; charset=utf-8')
                elif self.path == prefix + '/player.js':
                    self._reply(200, parent.html_path.with_name('player.js').read_bytes(),
                                'text/javascript; charset=utf-8')
                elif self.path == prefix + '/player.css':
                    self._reply(200, parent.html_path.with_name('player.css').read_bytes(),
                                'text/css; charset=utf-8')
                elif self.path == prefix + '/state':
                    data = json.dumps(parent.read(), ensure_ascii=False).encode('utf-8')
                    self._reply(200, data, 'application/json; charset=utf-8')
                else:
                    self._reply(404, b'Not found', 'text/plain')

            def do_POST(self):
                if self.path != prefix + '/action':
                    self._reply(404, b'Not found', 'text/plain')
                    return
                if self.headers.get('Origin') not in (None, parent.origin):
                    self._reply(403, b'Unexpected origin', 'text/plain')
                    return
                try:
                    size = int(self.headers.get('Content-Length', '-1'))
                    if not 1 <= size <= MAX_BODY:
                        raise ValueError('Payload too large')
                    data = json.loads(self.rfile.read(size).decode('utf-8'))
                    if not isinstance(data, dict) or data.get('action') not in ACTIONS:
                        raise ValueError('Unsupported player action')
                    parent.inbox.put_nowait(data)
                except (ValueError, UnicodeError, json.JSONDecodeError, queue.Full):
                    self._reply(400, b'Invalid player action', 'text/plain')
                    return
                self._reply(200, b'{"queued":true}', 'application/json; charset=utf-8')

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        server.daemon_threads = True
        self.server = server
        self.url = 'http://127.0.0.1:%d%s/' % (server.server_address[1], prefix)
        self.origin = 'http://127.0.0.1:%d' % server.server_address[1]
        self.thread = threading.Thread(target=server.serve_forever,
                                       name='exCADmple floating player', daemon=True)
        self.thread.start()
        return self.url

    def open_window(self):
        url = self.start()
        # On macOS with Chrome installed this launches an independent
        # app-style window; otherwise default browser gets a new window.
        if platform.system() == 'Darwin':
            try:
                available = subprocess.run(['/usr/bin/open', '-Ra', 'Google Chrome'],
                                           stdout=subprocess.DEVNULL,
                                           stderr=subprocess.DEVNULL,
                                           timeout=3, check=False)
                if available.returncode == 0:
                    subprocess.Popen(['/usr/bin/open', '-a', 'Google Chrome',
                                      '--args', '--app=' + url],
                                     stdin=subprocess.DEVNULL,
                                     stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
                    return url
            except (OSError, subprocess.TimeoutExpired):
                pass
        webbrowser.open_new(url)
        return url

    def commands(self, max_count=24):
        for _ in range(max_count):
            try:
                yield self.inbox.get_nowait()
            except queue.Empty:
                return

    def stop(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
            self.url = None
        self.thread = None
