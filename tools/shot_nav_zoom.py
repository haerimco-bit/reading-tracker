#!/usr/bin/env python3
"""하단 탭 아이콘 확대 캡처 (디자인 확인용)"""
import os, sys
from playwright.sync_api import sync_playwright
URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8820/index.html'
OUT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=4, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.goto(URL, wait_until='networkidle')
    pg.wait_for_timeout(600)
    pg.screenshot(path=f'{OUT}/zoom-nav-all.png', clip={'x': 0, 'y': 844 - 80, 'width': 390, 'height': 80})
    btns = pg.query_selector_all('.tabbar button')
    for i, btn in enumerate(btns):
        btn.screenshot(path=f'{OUT}/zoom-nav-{i}.png')
    b.close()
print('ok')
