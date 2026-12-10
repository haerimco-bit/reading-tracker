#!/usr/bin/env python3
"""색감 확인용 — 탭별 스크린샷 + 주요 계산 색 수집"""
import json, os, sys, datetime
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8819/index.html'
SHOT = sys.argv[2] if len(sys.argv) > 2 else '/workspace/reading-tracker-screenshots'
TAG = sys.argv[3] if len(sys.argv) > 3 else 'recolor-local'
os.makedirs(SHOT, exist_ok=True)

CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

books = json.load(open('/workspace/reading-tracker/data/books.json'))['books']
ko = next(b for b in books if (b.get('level') or '').startswith('JK') and b.get('pages'))
en = next(b for b in books if (b.get('level') or '').startswith('J') and not (b.get('level') or '').startswith('JK') and b.get('pages'))
today = datetime.date.today()
d = lambda n: (today - datetime.timedelta(days=n)).isoformat()
READS = [
    {'id': 'r1', 'bid': ko['id'], 'who': 'eunwoo', 'date': d(3), 'startPage': '1', 'endPage': '20', 'ts': 1},
    {'id': 'r2', 'bid': en['id'], 'who': 'eunwoo', 'date': d(5), 'startPage': '1', 'endPage': '16', 'ts': 2},
    {'id': 'r3', 'bid': en['id'], 'who': 'jiu', 'date': d(2), 'startPage': '1', 'endPage': '10', 'ts': 3},
]
NOTES = [
    {'who': 'eunwoo', 'date': d(1), 'items': {'listen': {'min': 40, 'memo': 'Magic Tree House',
        'books': [{'id': en['id'], 'title': '집중듣기 책', 'level': en.get('level', 'J3'), 'min': 40, 'lastMin': 40}]}}},
    {'who': 'eunwoo', 'date': d(2), 'items': {'stream': {'min': 30, 'memo': 'Peppa',
        'logs': [{'rid': 'l1', 'date': d(2), 'min': 30, 'title': 'Peppa Pig', 'stage': 'JD1'}], 'videos': []}}},
]
STATE = {'v': 1, 'seeded': True, 'reads': READS, 'custom': [], 'notes': NOTES, 'bookPages': {},
         'owned': [], 'listening': [], 'customVideos': [], 'challenges': {}, 'reading': []}

errors = []
styles = {}
with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1200)

    def snap(name):
        page.screenshot(path=os.path.join(SHOT, f'{TAG}-{name}.png'), full_page=True)

    styles['font'] = page.evaluate("() => ({body: getComputedStyle(document.body).fontFamily, h1: getComputedStyle(document.querySelector('.topbar-title')).fontFamily, smooth: getComputedStyle(document.body).webkitFontSmoothing, family: document.fonts.check('16px \"Pretendard Variable\"')})")
    styles['bg'] = page.evaluate("() => ({body: getComputedStyle(document.body).backgroundColor, card: getComputedStyle(document.querySelector('.card')||document.body).backgroundColor, topbar: getComputedStyle(document.querySelector('.topbar')).backgroundColor, ink: getComputedStyle(document.body).color})")
    styles['loadedFonts'] = page.evaluate("() => Array.from(document.fonts).filter(f=>f.status==='loaded').map(f=>f.family).slice(0,10)")

    snap('01-scan')
    for view, label in [('portfolio', 'portfolio'), ('library', 'tree'), ('stats', 'stats'), ('settings', 'settings')]:
        try:
            page.click(f'.tabbar button[data-view="{view}"]')
            page.wait_for_timeout(1100)
            snap('02-' + label)
        except Exception as e:
            errors.append(f'click {view}: {e}')

    # 책벌레 하위 탭
    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(600)
    for tab, label in [('korean', 'ko'), ('english', 'eng'), ('listen', 'listen'), ('stream', 'stream')]:
        try:
            page.click(f'#bugTabs .bug-tab[data-tab="{tab}"]')
            page.wait_for_timeout(700)
            snap('03-scan-' + label)
        except Exception as e:
            errors.append(f'tab {tab}: {e}')

    styles['tabbar'] = page.evaluate("() => { const on=document.querySelector('.tabbar button.on'); const off=[...document.querySelectorAll('.tabbar button')].find(b=>b!==on); return {on: getComputedStyle(on).color, off: getComputedStyle(off).color, bg: getComputedStyle(document.querySelector('.tabbar')).backgroundColor}; }")
    b.close()

print(json.dumps({'styles': styles, 'errors': errors}, ensure_ascii=False, indent=2))
