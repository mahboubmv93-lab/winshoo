"""Tiny stand-in for the Sibapp purchase API used by tests/test_server_sibapp.py (port 3998).
Purchase ids: ok6-<hostId> / ok1-<hostId> (paid, 6- or 1-month package), failed-*, missing-* (404), odd-<hostId> (no status field)."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def reply(self, code, body):
        b = json.dumps(body).encode(); self.send_response(code); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.headers.get('Secret-Key') != 'test-token': return self.reply(401, {'message': 'bad token'})
        parts = self.path.split('/')  # /api/v1/purchase/<id>/validate
        pid = parts[4] if len(parts) > 5 else ''
        if pid.startswith('ok6-'): return self.reply(200, {'data': {'id': pid, 'status': 'success', 'package': {'id': 'pkg-6m'}, 'developer_payload': pid[4:]}})
        if pid.startswith('ok1-'): return self.reply(200, {'data': {'id': pid, 'status': 'success', 'package_id': 'pkg-1m', 'developer_payload': pid[4:]}})
        if pid.startswith('failed-'): return self.reply(200, {'data': {'id': pid, 'status': 'failed', 'package_id': 'pkg-1m'}})
        if pid.startswith('odd-'): return self.reply(200, {'data': {'id': pid, 'package_id': 'pkg-1m', 'developer_payload': pid[4:]}})
        return self.reply(404, {'message': 'not found'})
    def do_POST(self): return self.reply(200, {'ok': True})
HTTPServer(('127.0.0.1', 3998), H).serve_forever()
