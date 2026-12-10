#!/usr/bin/env python3
"""라이브 화면 스크린샷 — live-<탭>.png 로 저장 + 글꼴·색 확인값 출력"""
import json, os, sys, datetime
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://haerimco-bit.github.io/reading-tracker/index.html'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

books = json.load(open('/workspace/reading-tracker/data/books.json'))['books']
ko = next(b for b in books if (b.get('level') or '').startswith('JK') and b.get('pages'))
en = next(b for b in books if (b.get('level') or '').startswith('J') and not (b.get('level') or '').startswith('JK') and b.get('pages'))
today = datetime.date.today()
d = lambda n: (today - datetime.timedelta(days=n)).isoformat()
STATE = {'v': 1, 'seeded': True,
         'reads': [{'id': 'r1', 'bid': ko['id'], 'who': 'eunwoo', 'date': d(3), 'startPage': '1', 'endPage': '20', 'ts': 1},
                   {'id': 'r2', 'bid': en['id'], 'who': 'eunwoo', 'date': d(5), 'startPage': '1', 'endPage': '16', 'ts': 2},
                   {'id': 'r3', 'bid': en['id'], 'who': 'jiu', 'date': d(2), 'startPage': '1', 'endPage': '10', 'ts': 3}],
         'custom': [], 'notes': [], 'bookPages': {}, 'owned': [], 'listening': [],
         'customVideos': [], 'challenges': {}, 'reading': []}
errs, info = [], {}
with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1800)

    info['fontBody'] = page.evaluate("getComputedStyle(document.body).fontFamily")
    info['fontLoaded'] = page.evaluate("document.fonts.check('16px \"Pretendard Variable\"')")
    info['smooth'] = page.evaluate("getComputedStyle(document.body).webkitFontSmoothing")
    info['bg'] = page.evaluate("getComputedStyle(document.body).backgroundColor")
    info['card'] = page.evaluate("getComputedStyle(document.querySelector('.card')).backgroundColor")
    info['brand'] = page.evaluate("(document.querySelector('.brand-name')||{}).textContent || ''")
    info['topKidOn'] = page.evaluate("getComputedStyle(document.querySelector('.top-kid.on')).backgroundColor")
    info['build'] = page.evaluate("document.querySelector('meta[name=\"theme-color\"]').content")

    def vp(name):
        page.screenshot(path=os.path.join(SHOT, f'{name}.png'))

    vp('live-scan')
    page.fill('input[type="search"]', '마')
    page.wait_for_timeout(1600)
    vp('live-scan-search')

    page.click('.tabbar button[data-view="portfolio"]')
    page.wait_for_timeout(1200)
    vp('live-portfolio')

    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(1200)
    vp('live-tree')

    page.click('.tabbar button[data-view="stats"]')
    page.wait_for_timeout(1200)
    vp('live-stats')

    page.click('.tabbar button[data-view="settings"]')
    page.wait_for_timeout(1000)
    vp('live-settings')

    info['tabbar'] = page.evaluate("() => { const on=document.querySelector('.tabbar button.on'); const off=[...document.querySelectorAll('.tabbar button')].find(x=>x!==on); return {on: getComputedStyle(on).color, off: getComputedStyle(off).color}; }")
    b.close()
print(json.dumps({'info': info, 'errors': errs}, ensure_ascii=False, indent=2))
