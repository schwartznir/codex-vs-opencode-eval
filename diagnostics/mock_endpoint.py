import json, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
OUT = sys.argv[2]
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        self.send_response(404); self.end_headers()
    def do_POST(self):
        n = int(self.headers.get('Content-Length', 0)); body = self.rfile.read(n)
        ts = time.time()
        with open(f"{OUT}/{ts:.3f}{self.path.replace('/','_')}.json", 'wb') as f: f.write(body)
        self.send_response(200); self.send_header('Content-Type', 'text/event-stream'); self.end_headers()
        if self.path.endswith('/responses'):
            rid = 'resp_1'
            msg = {"type":"message","id":"msg_1","role":"assistant","status":"completed","content":[{"type":"output_text","text":"hi","annotations":[]}]}
            evs = [
              {"type":"response.created","response":{"id":rid,"status":"in_progress","output":[]}},
              {"type":"response.output_item.done","output_index":0,"item":msg},
              {"type":"response.completed","response":{"id":rid,"status":"completed","output":[msg],
                 "usage":{"input_tokens":10,"output_tokens":1,"total_tokens":11,"input_tokens_details":{"cached_tokens":0},"output_tokens_details":{"reasoning_tokens":0}}}},
            ]
            for e in evs:
                self.wfile.write(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n".encode())
        else:
            chunk = {"id":"c1","object":"chat.completion.chunk","created":0,"model":"glm-5.3","choices":[{"index":0,"delta":{"role":"assistant","content":"hi"},"finish_reason":None}]}
            fin = {"id":"c1","object":"chat.completion.chunk","created":0,"model":"glm-5.3","choices":[{"index":0,"delta":{},"finish_reason":"stop"}],"usage":{"prompt_tokens":10,"completion_tokens":1,"total_tokens":11}}
            for c in (chunk, fin):
                self.wfile.write(f"data: {json.dumps(c)}\n\n".encode())
            self.wfile.write(b"data: [DONE]\n\n")
ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()
