#!/usr/bin/env python3
"""Tiny notes JSON API (v3: bare-array collection) used as the capture target for the REA agent-env example.

Endpoints:
  GET    /notes        -> list all notes
  POST   /notes        -> create a note  {"title": str, "body": str}
  GET    /notes/<id>   -> one note
  DELETE /notes/<id>   -> delete one note
State is in-memory only; ids are sequential integers starting at 1.
"""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NOTES = {}
NEXT_ID = [1]


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send(self, code, obj):
        payload = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        return json.loads(raw) if raw else {}

    def do_GET(self):
        if self.path == "/notes":
            self._send(200, [NOTES[k] for k in sorted(NOTES)])
        elif self.path.startswith("/notes/"):
            nid = self.path.rsplit("/", 1)[1]
            if nid.isdigit() and int(nid) in NOTES:
                self._send(200, NOTES[int(nid)])
            else:
                self._send(404, {"error": "note not found"})
        else:
            self._send(404, {"error": "unknown path"})

    def do_POST(self):
        if self.path == "/notes":
            data = self._read_json()
            nid = NEXT_ID[0]
            NEXT_ID[0] += 1
            note = {"id": nid, "title": data.get("title", ""), "body": data.get("body", "")}
            NOTES[nid] = note
            self._send(201, note)
        else:
            self._send(404, {"error": "unknown path"})

    def do_DELETE(self):
        if self.path.startswith("/notes/"):
            nid = self.path.rsplit("/", 1)[1]
            if nid.isdigit() and int(nid) in NOTES:
                gone = NOTES.pop(int(nid))
                self._send(200, {"deleted": gone["id"]})
            else:
                self._send(404, {"error": "note not found"})
        else:
            self._send(404, {"error": "unknown path"})

    def log_message(self, fmt, *args):
        pass  # keep stdout clean; the capture script logs the real exchanges


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8931), Handler)
    print("notes API listening on http://127.0.0.1:8931", flush=True)
    server.serve_forever()
