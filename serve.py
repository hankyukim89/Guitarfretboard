#!/usr/bin/env python3
"""Run Fretlab locally: python3 serve.py. Save All updates fingerings.json."""
import argparse
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
SAVE_LOCK = Lock()

def save_fingerings(root, payload):
    if not isinstance(payload, dict) or payload.get('version') != 1:
        raise ValueError('Unsupported correction format')
    for field in ('originals', 'drafts', 'document'):
        if not isinstance(payload.get(field), dict):
            raise ValueError('Missing correction data: ' + field)
    if not isinstance(payload['document'].get('diagrams'), list):
        raise ValueError('Missing fretboard diagrams')
    target = root / 'fingerings.json'
    with SAVE_LOCK:
        previous = json.loads(target.read_text()) if target.exists() else {}
        saved = {**payload,
                 'originals': {**previous.get('originals', {}), **payload['originals']},
                 'drafts': {**previous.get('drafts', {}), **payload['drafts']},
                 'preferred': {**previous.get('preferred', {}), **payload.get('preferred', {})},
                 'choices': {**previous.get('choices', {}), **payload.get('choices', {})}}
        data = json.dumps(saved, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
        temporary = target.with_suffix('.json.saving')
        temporary.write_text(data)
        temporary.replace(target)



class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        if any(part.startswith('.') for part in urlsplit(self.path).path.split('/') if part):
            self.send_error(404)
            return
        super().do_GET()

    def do_POST(self):
        if self.path != '/api/save-fingerings':
            self.send_error(404)
            return
        expected = 'http://' + self.headers.get('Host', '')
        if self.headers.get('Origin') != expected or self.headers.get_content_type() != 'application/json':
            self.send_error(403)
            return
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 10_000_000:
                raise ValueError('Invalid save size')
            payload = json.loads(self.rfile.read(size))
            save_fingerings(ROOT, payload)
        except (ValueError, OSError) as error:
            self.send_error(400, str(error))
            return
        body = b'{"saved":true}'
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8767)
    args = parser.parse_args()
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    print(f'Fretlab: http://127.0.0.1:{args.port}', flush=True)
    server.serve_forever()
