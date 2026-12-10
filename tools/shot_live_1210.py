#!/usr/bin/env python3
"""라이브 확인 컷 — 상단 로고 · 포트폴리오 · 책나무(월 위/Plan 아래) · 책벌레 위클리 나뭇잎

사용:
    python3 tools/shot_live_1210.py [빌드번호]
"""
import json, os, sys, datetime
from playwright.sync_api import sync_playwright

BUILD = sys.argv[1] if len(sys.argv) > 1 else '202612102108'
BASE = 'https://haerimco-bit.github.io/reading-tracker/'
URL = f'{BASE}index.html?v={BUILD}'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

books = json.load(open('/workspace/reading-tracker/data/books.json'))['books']
ko = [b for b in books if (b.get('level') or '').startswith('JK') and b.get('pages')][:4]
en = [b for b in books if (b.get('level') or '') in ('J3', 'J4') and b.get('pages')][:4]
today = datetime.date.today()
d = lambda n: (today - datetime.timedelta(days=n)).isoformat()

READS = [{'id': f'k{i}', 'bid': b['id'], 'who': 'eunwoo' if i % 2 == 0 else 'jiu',
          'date': d(i * 3 + 1), 'startPage': '1', 'endPage': '20', 'ts': i + 1} for i, b in enumerate(ko)]
READS += [{'id': f'e{i}', 'bid': b['id'], 'who': 'eunwoo' if i % 2 == 0 else 'jiu',
           'date': d(i * 5 + 2), 'startPage': '1', 'endPage': str(b.get('pages') or 16), 'ts': 20 + i} for i, b in enumerate(en)]
NOTES = [
    {'who': 'eunwoo', 'date': d(1), 'items': {
        'video': {'min': 30, 'memo': 'Miraculous'},
        'engListen': {'min': 40, 'memo': 'Magic Tree House', 'books': [{'id': en[0]['id'], 'title': en[0]['title'], 'level': en[0].get('level', 'J3'), 'min': 40, 'lastMin': 40}]},
        'engRead': {'min': 20, 'memo': ''}, 'koreanRead': {'min': 25, 'memo': ''},
        'math': {'min': 20, 'memo': ''}, 'exercise': {'min': 30, 'memo': '수영'}, 'piano': {'min': 20, 'memo': ''}}},
]
STATE = {'v': 1, 'seeded': True, 'reads': READS, 'custom': [], 'notes': NOTES, 'bookPages': {}, 'owned': [],
         'listening': [], 'customVideos': [], 'challenges': {},
         'reading': [{'id': 'rb1', 'bid': ko[0]['id'], 'who': 'eunwoo', 'pages': '45', 'start': '', 'end': '45',
                      'date': d(0), 'ko': True, 'level': ko[0].get('level', '')}]}

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    errs = []
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.goto(URL, wait_until='networkidle'); page.wait_for_timeout(1500)

    page.screenshot(path=f'{SHOT}/live-header.png', clip={'x': 0, 'y': 0, 'width': 390, 'height': 60})
    page.click('.tabbar button[data-view="scan"]'); page.wait_for_timeout(800)
    page.screenshot(path=f'{SHOT}/live-scan.png', full_page=True)

    # 책벌레 검색 — 위클리 수록 도서 나뭇잎
    page.fill('#bugSearchInput', '가방 들어주는 아이')
    page.wait_for_timeout(1100)
    leaf = page.evaluate("() => { const r=document.querySelector('#bugSearchResults .bug-res-item.book-pick-item'); return r ? {t:r.querySelector('.bug-res-title').textContent.trim(), leaf: !!r.querySelector('.wk-leaf'), tt:(r.querySelector('.wk-leaf')||{}).title||''} : null; }")
    print('scan search:', leaf)
    page.screenshot(path=f'{SHOT}/live-scan-search-full.png', full_page=True)
    try:
        page.locator('#bugSearchResults').screenshot(path=f'{SHOT}/live-scan-search.png')
    except Exception as e:
        print('element shot failed:', e)
    page.fill('#bugSearchInput', '')
    page.wait_for_timeout(400)

    # 흘려듣기 탭 — ※ 최근 흘려듣기 목록 제목 확인
    page.click('#bugTabs .bug-tab:nth-child(4)')
    page.wait_for_timeout(900)
    try:
        page.locator('#bugStreamRecentBox').scroll_into_view_if_needed()
        page.wait_for_timeout(300)
        page.locator('#bugStreamRecentBox').screenshot(path=f'{SHOT}/live-stream-recent.png')
        page.screenshot(path=f'{SHOT}/live-stream.png', full_page=True)
    except Exception as e:
        print('stream shot failed:', e)
    titles = page.evaluate("() => [...document.querySelectorAll('#bugStreamRecentStrip .rv-title')].slice(0,3).map(e => [e.textContent.trim().slice(0,40), Math.round(e.getBoundingClientRect().height)])")
    print('recent titles:', titles)

    page.click('.tabbar button[data-view="portfolio"]'); page.wait_for_timeout(900)
    page.screenshot(path=f'{SHOT}/live-portfolio.png', full_page=True)

    page.click('.tabbar button[data-view="library"]'); page.wait_for_timeout(1400)
    page.screenshot(path=f'{SHOT}/live-tree.png')
    order = page.evaluate("""() => {
      const m = document.querySelector('.wk-months-wrap').getBoundingClientRect().top;
      const p = document.querySelector('#wkPlans').getBoundingClientRect().top;
      const filters = !!document.querySelector('#levelSel, #readSel, #sortSel');
      return {months: m, plans: p, monthAbove: m < p, filters};
    }""")
    print('tree order:', order)
    print('errors:', errs[:5])
    b.close()
print('done')
