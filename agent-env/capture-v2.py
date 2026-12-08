#!/usr/bin/env python3
"""Drive real HTTP exchanges against app.py and record them as a HAR 1.2 file.

Every HAR entry comes from an actual http.client request made by this script:
startedDateTime, timings and sizes are measured from the live exchange, and
request/response bodies are the bytes really sent/received. Nothing is
fabricated or hand-edited afterwards.
"""
import http.client
import json
import time
from datetime import datetime, timezone

HOST, PORT = "127.0.0.1", 8931
OUT = "capture-v2.har"

# (method, path, json-body-or-None) — the interaction scenario
SCENARIO = [
    ("GET", "/notes", None),
    ("POST", "/notes", {"title": "Shopping list", "body": "eggs, spinach, coffee"}),
    ("GET", "/notes/1", None),
    ("POST", "/notes", {"title": "REA interview prep", "body": "demo crash trace, exposure audit, agent env"}),
    ("GET", "/notes/2", None),
    ("GET", "/notes", None),
    ("DELETE", "/notes/2", None),
    ("GET", "/notes", None),
]


def iso_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def main():
    entries = []
    for method, path, body in SCENARIO:
        payload = json.dumps(body).encode() if body is not None else None
        headers = {"Accept": "application/json"}
        if payload:
            headers["Content-Type"] = "application/json"
        started = iso_now()
        t0 = time.perf_counter()
        conn = http.client.HTTPConnection(HOST, PORT, timeout=10)
        conn.request(method, path, body=payload, headers=headers)
        resp = conn.getresponse()
        resp_body = resp.read()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        conn.close()

        req_headers = [{"name": k, "value": v} for k, v in headers.items()]
        resp_headers = [{"name": k, "value": v} for k, v in resp.getheaders()]
        entry = {
            "startedDateTime": started,
            "time": round(elapsed_ms, 3),
            "request": {
                "method": method,
                "url": f"http://{HOST}:{PORT}{path}",
                "httpVersion": "HTTP/1.1",
                "cookies": [],
                "headers": req_headers,
                "queryString": [],
                "headersSize": -1,
                "bodySize": len(payload) if payload else 0,
            },
            "response": {
                "status": resp.status,
                "statusText": resp.reason,
                "httpVersion": "HTTP/1.1",
                "cookies": [],
                "headers": resp_headers,
                "content": {
                    "size": len(resp_body),
                    "mimeType": "application/json",
                    "text": resp_body.decode(),
                },
                "redirectURL": "",
                "headersSize": -1,
                "bodySize": len(resp_body),
            },
            "cache": {},
            "timings": {"send": 0, "wait": round(elapsed_ms, 3), "receive": 0},
        }
        if payload:
            entry["request"]["postData"] = {
                "mimeType": "application/json",
                "text": payload.decode(),
            }
        entries.append(entry)
        print(f"{method} {path} -> {resp.status} ({len(resp_body)} bytes, {elapsed_ms:.1f} ms)")

    har = {
        "log": {
            "version": "1.2",
            "creator": {"name": "capture.py (real http.client exchanges)", "version": "1.0"},
            "entries": entries,
        }
    }
    with open(OUT, "w") as f:
        json.dump(har, f, indent=2)
    print(f"wrote {OUT} with {len(entries)} entries")


if __name__ == "__main__":
    main()
