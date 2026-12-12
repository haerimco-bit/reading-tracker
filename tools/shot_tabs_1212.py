#!/usr/bin/env python3
"""스크린샷 — 책벌레 · 책나무 · 포트폴리오 탭 상단 (로컬/라이브)

사용:
    python3 tools/serve_and_run.py 8831 tools/shot_tabs_1212.py [URL] [TAG]
    python3 tools/shot_tabs_1212.py https://haerimco-bit.github.io/reading-tracker/index.html live
"""
import os, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8831/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'local'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(900)
    for view, name in (('scan', 'bug'), ('library', 'tree'), ('portfolio', 'pf')):
        page.click('.tabbar button[data-view="%s"]' % view)
        page.wait_for_timeout(600)
        page.screenshot(path='%s/%s-%s-top.png' % (SHOT, TAG, name))
        print(view, page.url)
    b.close()
print('DONE')
