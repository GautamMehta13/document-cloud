"""Local preview using the same text processing logic."""
import json
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from processing import MAX_BYTES, DOCUMENT_TYPES, extract_document, summarize

WEB = Path(__file__).resolve().parents[1] / "web"
jobs = {}
lock = threading.Lock()

class Handler(BaseHTTPRequestHandler):
    def json(self, code, payload):
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.startswith("/documents/"):
            with lock:
                job = jobs.get(self.path.rsplit("/", 1)[-1])
            return self.json(200 if job else 404, job or {"error": "Not found"})
        files = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"), "/app.js": ("app.js", "text/javascript"), "/cloud-config.js": ("cloud-config.js", "text/javascript")}
        if self.path not in files:
            return self.json(404, {"error": "Not found"})
        file, mime = files[self.path]
        data = (WEB / file).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != "/documents":
            return self.json(404, {"error": "Not found"})
        try:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            name, size = body["name"], int(body["size"])
            if Path(name).suffix.lower() not in DOCUMENT_TYPES or not 0 < size <= MAX_BYTES:
                raise ValueError()
        except (ValueError, KeyError, TypeError):
            return self.json(400, {"error": "Local preview supports PDF, TXT, MD, CSV and LOG up to 5 MB."})
        job_id = str(uuid.uuid4())
        with lock:
            jobs[job_id] = {"id": job_id, "name": name, "size": size, "status": "awaiting_upload"}
        self.json(201, {"id": job_id, "uploadUrl": "/upload/" + job_id})

    def do_PUT(self):
        job_id = self.path.rsplit("/", 1)[-1]
        with lock:
            job = jobs.get(job_id)
            if not self.path.startswith("/upload/") or not job or job["status"] != "awaiting_upload":
                return self.json(404, {"error": "Upload not found"})
            length = int(self.headers.get("Content-Length", "0"))
            if length != job["size"]:
                return self.json(400, {"error": "Size mismatch"})
            job["status"] = "processing"
        data = self.rfile.read(length)
        try:
            result = summarize(extract_document(data, Path(job["name"]).suffix.lower()))
            status = "completed"
        except ValueError as error:
            result, status = {"error": str(error)}, "failed"
        with lock:
            job.update(status=status, result=result)
        self.json(200, {"ok": True})

if __name__ == "__main__":
    print("Document Cloud preview: http://127.0.0.1:8765", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
