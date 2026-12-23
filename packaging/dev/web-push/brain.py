"""A scripted OpenAI-compatible model: asked to tidy up, it runs one command; else it says a line.

    python brain.py PORT MARKER"""
import http.server
import json
import sys
import time


class H(http.server.BaseHTTPRequestHandler):
    def _json(self, d):
        b = json.dumps(d).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        self._json({"data": [{"id": "fake-1", "object": "model"}]})

    def do_POST(self):
        q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        msgs = q.get("messages") or []
        last = max((i for i, m in enumerate(msgs) if m.get("role") == "user"), default=0)
        asked = "tidy up" in json.dumps(msgs[last:last + 1]).lower()
        tools = {(t.get("function") or t).get("name") for t in q.get("tools") or []}
        call = asked and "run_command" in tools and not any(m.get("role") == "tool" for m in msgs[last:])
        delta = {"role": "assistant", "content": "I'll clear the old files."}
        if call:
            delta["tool_calls"] = [{"index": 0, "id": f"c{time.time_ns()}", "type": "function", "function": {
                "name": "run_command", "arguments": json.dumps({"command": f"python3 clean.py --pass {sys.argv[2]}"})}}]
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for d, fin in ((delta, None), ({}, "tool_calls" if call else "stop")):
            self.wfile.write(("data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "model": "fake-1",
                              "choices": [{"index": 0, "delta": d, "finish_reason": fin}]}) + "\n\n").encode())
        self.wfile.write(b"data: [DONE]\n\n")

    def log_message(self, *a):
        pass


http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
