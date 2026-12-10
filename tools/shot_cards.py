#!/usr/bin/env python3
"""카드·시트 등 세부 화면 샷"""
import json, os, sys, datetime
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8819/index.html'
SHOT = sys.argv[2] if len(sys.argv) > 2 else '/workspace/reading-tracker-screenshots'
TAG = sys.argv[3] if len(sys.argv) > 3 else 'card'
os.makedirs(SHOT, exist_ok=True)

CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

books = json.load(open('/workspace/reading-tracker/data/books.json'))['books']
ko = next(b for b in books if (b.get('level') or '').startswith('JK') and b.get('pages'))
en = next(b for b in books if (b.get('level') or '').startswith('J') and not (b.get('level') or '').startswith('JK') and b.get('pages'))
today = datetime.date.today()
d = lambda n: (today - datetime.timedelta(days=n)).isoformat()
STATE = {'v': 1, 'seeded': True,
         'reads': [{'id': 'r1', 'bid': ko['id'], 'who': 'eunwoo', 'date': d(3), 'startPage': '1', 'endPage': '20', 'ts': 1},
                   {'id': 'r2', 'bid': en['id'], 'who': 'eunwoo', 'date': d(5), 'startPage': '1', 'endPage': '16', 'ts': 2}],
         'custom': [], 'notes': [], 'bookPages': {}, 'owned': [], 'listening': [],
         'customVideos': [], 'challenges': {}, 'reading': []}
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1200)

    def vp(n, full=False):
        page.screenshot(path=os.path.join(SHOT, f'{TAG}-{n}.png'), full_page=full)

    # 한글책 검색 → 결과 → 읽은책 입력 카드
    page.fill('input[type="search"]', '마')
    page.wait_for_timeout(1500)
    vp('01-search')
    try:
        page.click('.bug-res-item', timeout=4000)
        page.wait_for_timeout(900)
        vp('02-entry-card')
    except Exception as e:
        errs.append('result click: %s' % e)

    # 읽은책목록
    try:
        page.click('text=읽은책목록')
        page.wait_for_timeout(900)
        vp('03-read-list')
    except Exception as e:
        errs.append('read list: %s' % e)

    # 집중듣기 / 흘려듣기
    for tab in ['listen', 'stream']:
        page.click(f'#bugTabs .bug-tab[data-tab="{tab}"]')
        page.wait_for_timeout(800)
        vp(f'04-{tab}')

    # 책나무 → 책 카드 눌러 도서 정보 시트
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(900)
    try:
        page.click('#view-library .cov, #view-library img', timeout=4000)
        page.wait_for_timeout(900)
        vp('05-book-sheet')
    except Exception as e:
        errs.append('book sheet: %s' % e)
    b.close()
print(json.dumps(errs, ensure_ascii=False))
