import requests
import os
import time
from datetime import datetime
import sys
import json
import threading
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Runtime state, controlled by the demo UI via the tiny HTTP server below.
state = {
    "running": True,
    "SLEEP_TIME": int(os.environ.get('SLEEP_TIME', "5000")),
}
recent = deque(maxlen=25)  # newest last


class Control(BaseHTTPRequestHandler):
    def _send(self, code=200):
        body = json.dumps({**state, "recent": list(recent)}).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._send()

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            if "running" in body:
                state["running"] = bool(body["running"])
            if "SLEEP_TIME" in body:
                state["SLEEP_TIME"] = max(100, int(body["SLEEP_TIME"]))
        except Exception:
            return self._send(400)
        self._send()

    def log_message(self, *args):
        pass


def start_control_server():
    port = int(os.environ.get('CONTROL_PORT', "5200"))
    threading.Thread(target=ThreadingHTTPServer(("0.0.0.0", port), Control).serve_forever, daemon=True).start()


def ping_frontend():
    front_end      = os.environ.get('F_HOST', "localhost")
    front_end_port = os.environ.get('F_PORT', "5000")
    az_dns_suffix  = os.environ.get('CONTAINER_APP_ENV_DNS_SUFFIX')

    req_url = ""
    if az_dns_suffix:
        req_url = 'https://' + front_end + '.' + az_dns_suffix
    else:
        req_url = 'http://' + front_end + ':' + front_end_port

    timeString = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    try:
        print(f"Attempting to reach frontend at: {req_url}")
        t0 = time.time()
        res = requests.get(req_url)
        recent.append({"time": timeString, "status": res.status_code, "ms": int((time.time() - t0) * 1000)})
        print(timeString + " - [loadgen] - Status: " + str(res.status_code) + " - " + res.text )
    except Exception as e:
        print(timeString + " - [loadgen] - Status: " + repr(e))
        recent.append({"time": timeString, "status": 0, "ms": 0, "error": repr(e)})


def loadgen():
    front_end      = os.environ.get('F_HOST', "localhost")
    front_end_port = os.environ.get('F_PORT', "5000")
    sleep_time     = str(state["SLEEP_TIME"])
    print("F_HOST: " + front_end)
    print("F_PORT: " + front_end_port)
    print("SLEEP_TIME: " + sleep_time)

    start_control_server()
    while (True):
        if state["running"]:
            ping_frontend()
        time.sleep(state["SLEEP_TIME"] / 1000)

if __name__ == '__main__':
    sys.exit(loadgen())  