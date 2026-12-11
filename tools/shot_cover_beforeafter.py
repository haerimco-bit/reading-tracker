#!/usr/bin/env python3
"""전/후 비교 컷 — 같은 표지를 예전 규칙(contain + padding 2px)과 새 규칙(cover + scale 1.06)으로
각각 찍어 4배로 키워 저장한다. (배포 검증용이 아니라 눈으로 확인하는 자료)

    python3 tools/serve_and_run.py 8835 tools/shot_cover_beforeafter.py [URL]
"""
import os, sys
from playwright.sync_api import sync_playwright
from PIL import Image

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8835/index.html'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

OLD_CSS = """
.wk-cover{width:60px !important; height:82px !important; padding:2px !important}
.wk-cover img{object-fit:contain !important; transform:none !important; border-radius:4px !important}
"""

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=3, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1200)
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(900)
    page.locator('#catChips .chip').first.click()
    page.wait_for_timeout(1800)
    cover = page.locator('.wk-week .wk-cover').first
    cover.scroll_into_view_if_needed()
    page.wait_for_timeout(900)

    after = os.path.join(SHOT, 'wk-cover-after.png')
    cover.screenshot(path=after)

    page.add_style_tag(content=OLD_CSS)
    page.wait_for_timeout(600)
    before = os.path.join(SHOT, 'wk-cover-before.png')
    cover.screenshot(path=before)
    page.evaluate("() => { const s=[...document.querySelectorAll('style')].pop(); s.remove(); }")

    for src, dst in ((before, os.path.join(SHOT, 'wk-cover-before-x4.png')), (after, os.path.join(SHOT, 'wk-cover-after-x4.png'))):
        im = Image.open(src)
        im.resize((im.width * 4, im.height * 4), Image.NEAREST).save(dst)
        print(src, im.size, '→', dst)
    b.close()
