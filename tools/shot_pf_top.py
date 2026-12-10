#!/usr/bin/env python3
"""포트폴리오 상단 행 컷 — 로컬/라이브 비교용

사용:
    python3 tools/serve_and_run.py 8823 tools/shot_pf_top.py before
    python3 tools/shot_pf_top.py https://...  after
"""
import json, os, sys, datetime
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8823/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'pf-top'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

books = json.load(open('/workspace/reading-tracker/data/books.json'))['books']
ko = next(b for b in books if (b.get('level') or '').startswith('JK') and b.get('pages'))
today = datetime.date.today()
d = lambda n: (today - datetime.timedelta(days=n)).isoformat()
STATE = {'v': 1, 'seeded': True,
         'reads': [{'id': 'r1', 'bid': ko['id'], 'who': 'eunwoo', 'date': d(3), 'startPage': '1', 'endPage': '20', 'ts': 1}],
         'custom': [], 'notes': [], 'bookPages': {}, 'owned': [], 'listening': [],
         'customVideos': [], 'challenges': {}, 'reading': []}

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    errs = []
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1200)
    page.click('.tabbar button[data-view="portfolio"]')
    page.wait_for_timeout(900)

    info = page.evaluate("""() => {
        const bar = document.querySelector('.pf-main-bar');
        if (!bar) return {bar: null};
        const r = bar.getBoundingClientRect();
        const name = document.querySelector('#pfMainName');
        const sw = document.querySelector('.pf-mode-switch');
        const sr = sw ? sw.getBoundingClientRect() : null;
        const cs = getComputedStyle(bar);
        return {
            bar: {x: r.x, w: r.width, h: r.height, justify: cs.justifyContent, display: cs.display},
            name: name ? {text: name.textContent.trim(), visible: !!(name.offsetParent || name.getClientRects().length)} : 'REMOVED',
            switch: sr ? {x: sr.x, w: sr.width, center: sr.x + sr.width / 2, mid: r.x + r.width / 2} : null,
            errors: null
        };
    }""")
    print('layout:', json.dumps(info, ensure_ascii=False))
    page.screenshot(path=f'{SHOT}/{TAG}-full.png', full_page=True)
    try:
        page.locator('.pf-wrap').screenshot(path=f'{SHOT}/{TAG}-wrap.png')
    except Exception as e:
        print('wrap shot failed', e)
    page.screenshot(path=f'{SHOT}/{TAG}-viewport.png')
    print('console errors:', errs[:5], len(errs))
    b.close()
