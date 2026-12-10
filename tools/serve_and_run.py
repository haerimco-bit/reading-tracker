#!/usr/bin/env python3
"""로컬 정적 서버를 띄운 채로 다른 스크립트를 실행한다: python3 tools/serve_and_run.py 8819 tools/verify_chips_removed.py [args...]"""
import os, sys, threading, functools, subprocess, time
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

port = int(sys.argv[1])
cmd = sys.argv[2:]
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

handler = functools.partial(Quiet, directory=root)
srv = ThreadingHTTPServer(('127.0.0.1', port), handler)
t = threading.Thread(target=srv.serve_forever, daemon=True)
t.start()
time.sleep(0.3)
try:
    rc = subprocess.call(cmd, cwd=root)
finally:
    srv.shutdown()
sys.exit(rc)
