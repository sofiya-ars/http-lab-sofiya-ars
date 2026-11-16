import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import parse_qs, urlsplit

CATALOG = []
CACHE = {}
CACHE_LOCK = Lock()
LAST_MTIME = 0.0


def load_catalog(path: Path) -> None:
    global CATALOG, LAST_MTIME
    try:
        with path.open(encoding="utf-8") as source:
            CATALOG = [json.loads(line) for line in source]
        LAST_MTIME = os.path.getmtime(path)
    except (json.JSONDecodeError, OSError, ValueError):
        CATALOG = []
        LAST_MTIME = -1.0


def search(path: Path, query: str) -> dict:
    try:
        current_mtime = os.path.getmtime(path)
    except OSError:
        raise ValueError("catalog file is missing") from None

    if current_mtime != LAST_MTIME:
        load_catalog(path)
        if not CATALOG:
            raise ValueError("cannot read catalog")
        with CACHE_LOCK:
            CACHE.clear()

    with CACHE_LOCK:
        if query in CACHE:
            return CACHE[query]

    query_lower = query.lower()
    matches = []
    for record in CATALOG:
        if query_lower in record["title"].lower():
            matches.append(record)
    
    matches.sort(key=lambda record: (-record["score"], record["id"]))
    result = {"total": len(matches), "items": matches[:10]}
    
    with CACHE_LOCK:
        CACHE[query] = result
        
    return result


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    timeout = 5

    def reply(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path != "/search":
            self.reply(404, {"error": "not found"})
            return
        params = parse_qs(url.query, keep_blank_values=True)
        queries = params.get("q", [])
        if set(params) != {"q"} or len(queries) != 1 or not 1 <= len(queries[0]) <= 64:
            self.reply(400, {"error": "expected one q, 1..64 characters"})
            return
        try:
            result = search(self.server.data_path, queries[0])
        except (ValueError, OSError, KeyError, TypeError):
            self.reply(500, {"error": "cannot read catalog"})
            return
        self.reply(200, result)


def main():
    parser = argparse.ArgumentParser(description="Single-threaded catalog search")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--data", type=Path, default=Path("data/catalog.jsonl"))
    args = parser.parse_args()
    if not args.data.is_file():
        parser.error(f"catalog does not exist: {args.data}")

    load_catalog(args.data)

    with ThreadingHTTPServer((args.host, args.port), Handler) as server:
        server.data_path = args.data
        print(f"listening on http://{args.host}:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
