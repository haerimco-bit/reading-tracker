#!/usr/bin/env python3
"""화면(뷰포트) 단위 색감 확인 샷 — 스크롤 위치별"""
import json, os, sys, datetime
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8819/index.html'
SHOT = sys.argv[2] if len(sys.argv) > 2 else '/workspace/reading-tracker-screenshots'
TAG = sys.argv[3] if len(sys.argv) > 3 else 'vp'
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
with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1200)

    def vp(name):
        page.screenshot(path=os.path.join(SHOT, f'{TAG}-{name}.png'))

    for view in ['library', 'stats', 'settings']:
        page.click(f'.tabbar button[data-view="{view}"]')
        page.wait_for_timeout(1000)
        vp(f'{view}-top')
        for i in (1, 2):
            page.mouse.wheel(0, 700)
            page.wait_for_timeout(500)
            vp(f'{view}-s{i}')

    # 책벌레: 검색 결과 카드, 읽은책목록, 집중듣기, 흘려듣기
    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(700)
    page.fill('#bugKoSearchInput' if page.locator('#bugKoSearchInput').count() else 'input[type="search"]', '마')
    page.wait_for_timeout(1400)
    vp('scan-search')
    b.close()
print(json.dumps(errors, ensure_ascii=False))
