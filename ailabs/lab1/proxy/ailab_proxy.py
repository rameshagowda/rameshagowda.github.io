#!/usr/bin/env python3
"""AI Labs local proxy (Lab 1).

Lets the AI Labs page (https://rameshagowda.github.io/ailabs/lab1/) call the
Azure AI Gateway from your own browser. The gateway does not answer CORS
preflight, so the page talks to this proxy on 127.0.0.1 and the proxy calls
the gateway with your Entra token.

No secrets are stored. The token comes from `az account get-access-token`
(your own az login) and is cached in memory only until it nears expiry.

Usage (on your Mac):
  export AIGW_RESPONSES_URL="https://<your-gateway-host>/default/models/openai/v1/responses"
  python3 ailab_proxy.py            # listens on http://127.0.0.1:8787
Stop with Ctrl+C.
"""
import json, os, subprocess, sys, time, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UPSTREAM = os.environ.get("AIGW_RESPONSES_URL", "")
PORT = int(os.environ.get("AIGW_PROXY_PORT", "8787"))
ALLOWED_ORIGINS = {
    "https://rameshagowda.github.io",
    "http://localhost:4000",
    "http://127.0.0.1:4000",
}
PASS_REQ_HEADERS = {"content-type"}            # plus any x-* routing headers
EXPOSE = "x-ms-served-model, x-ms-model-router-model, x-ailab-latency-ms"
SCOPE = "https://ai.gateway.azure.com/Data.All"
_token = {"value": None, "exp": 0}


def get_token():
    if _token["value"] and time.time() < _token["exp"] - 300:
        return _token["value"]
    out = subprocess.run(
        ["az", "account", "get-access-token", "--scope", SCOPE, "-o", "json"],
        capture_output=True, text=True, check=True).stdout
    data = json.loads(out)
    _token["value"] = data["accessToken"]
    _token["exp"] = int(data.get("expires_on") or time.time() + 1800)
    return _token["value"]


class Handler(BaseHTTPRequestHandler):
    def _cors(self):
        origin = self.headers.get("Origin", "")
        if origin in ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", self.headers.get(
                "Access-Control-Request-Headers", "content-type"))
            self.send_header("Access-Control-Expose-Headers", EXPOSE)
            # Chrome Private Network Access: https page -> 127.0.0.1
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Access-Control-Max-Age", "600")
        return origin in ALLOWED_ORIGINS

    def do_OPTIONS(self):
        ok = self.headers.get("Origin", "") in ALLOWED_ORIGINS
        self.send_response(204 if ok else 403)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _reply(self, code, body, extra=()):
        self.send_response(code)
        self._cors()
        for k, v in extra:
            self.send_header(k, v)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # health check used by the page
        if self.headers.get("Origin") and self.headers.get("Origin") not in ALLOWED_ORIGINS:
            return self._reply(403, b'{"error":"origin not allowed"}')
        self._reply(200, json.dumps({"ok": True, "upstream_set": bool(UPSTREAM)}).encode())

    def do_POST(self):
        if self.headers.get("Origin") not in ALLOWED_ORIGINS:
            return self._reply(403, b'{"error":"origin not allowed"}')
        if not UPSTREAM:
            return self._reply(500, b'{"error":"AIGW_RESPONSES_URL not set"}')
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        headers = {k: v for k, v in self.headers.items()
                   if k.lower() in PASS_REQ_HEADERS or
                   (k.lower().startswith("x-") or k.lower() == "session-id")}
        try:
            headers["Authorization"] = "Bearer " + get_token()
        except Exception as e:
            return self._reply(500, json.dumps({"error": "az token failed: %s" % e}).encode())
        req = urllib.request.Request(UPSTREAM, data=body, headers=headers, method="POST")
        t0 = time.time()
        try:
            resp = urllib.request.urlopen(req, timeout=120)
            code, data, rh = resp.status, resp.read(), resp.headers
        except urllib.error.HTTPError as e:
            code, data, rh = e.code, e.read(), e.headers
        ms = int((time.time() - t0) * 1000)
        extra = [(h, rh[h]) for h in ("x-ms-served-model", "x-ms-model-router-model") if rh.get(h)]
        extra.append(("x-ailab-latency-ms", str(ms)))
        if code == 401:
            _token["value"] = None
        self._reply(code, data, extra)

    def log_message(self, fmt, *args):
        sys.stderr.write("[ailab-proxy] " + (fmt % args) + "\n")


if __name__ == "__main__":
    if not UPSTREAM:
        print("Set AIGW_RESPONSES_URL first (see header of this file).")
        sys.exit(1)
    print("AI Labs proxy on http://127.0.0.1:%d -> %s" % (PORT, UPSTREAM))
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
