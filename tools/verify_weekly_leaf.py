#!/usr/bin/env python3
"""검증 — 책벌레 검색 결과의 '위클리 수록' 나뭇잎 표시

사용:
    python3 tools/serve_and_run.py 8830 tools/verify_weekly_leaf.py [URL]
    python3 tools/verify_weekly_leaf.py https://haerimco-bit.github.io/reading-tracker/index.html
"""
import json, os, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8830/index.html'
SHOT = '/workspace/reading-tracker-screenshots'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'weekly-leaf'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

BOOKS = json.load(open('/workspace/reading-tracker/data/books.json'))['books']
STATE = {'v': 1, 'seeded': True, 'reads': [], 'custom': [], 'notes': [], 'bookPages': {}, 'owned': [],
         'listening': [], 'customVideos': [], 'challenges': [], 'reading': []}

errors = []
result = {'url': URL, 'checks': {}}


def check(name, ok, detail=''):
    result['checks'][name] = {'ok': bool(ok), 'detail': str(detail)}
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail != '' else ''))


def search(page, q):
    page.fill('#bugSearchInput', '')
    page.type('#bugSearchInput', q, delay=20)
    page.wait_for_timeout(900)
    return page.evaluate("""() => {
      const rows = [...document.querySelectorAll('#bugSearchResults .bug-res-item.book-pick-item')];
      return rows.map(r => ({
        title: (r.querySelector('.bug-res-title') || {}).textContent || '',
        leaf: !!r.querySelector('.wk-leaf'),
        leafTitle: (r.querySelector('.wk-leaf') || {}).title || '',
        sub: (r.querySelector('.bug-res-sub') || {}).textContent || ''
      }));
    }""")


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1200)
    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(500)

    for q in ['우리 소 늙다리', '가방 들어주는 아이']:
        rows = search(page, q)
        first = rows[0] if rows else {}
        check(f'{q} — 검색 결과 있음', len(rows) > 0, [r['title'] for r in rows][:3])
        check(f'{q} — 첫 결과에 나뭇잎', bool(first.get('leaf')) and '위클리' in (first.get('leafTitle') or ''), first)
        page.screenshot(path=f'{SHOT}/{TAG}-{q.replace(" ", "_")}.png', clip={'x': 0, 'y': 90, 'width': 390, 'height': 330})

    # 위클리가 아닌 책 — 우리집책장 한글책
    shelf = next(b for b in BOOKS if b.get('category') == '우리집책장 한글책')
    rows = search(page, shelf['title'][:14])
    hit = [r for r in rows if shelf['title'].startswith(r['title'].replace(shelf.get('level') or '', '').strip()[:6])]
    check('우리집책장 책 — 나뭇잎 없음', all(not r['leaf'] for r in rows), [{'t': r['title'][:24], 'leaf': r['leaf']} for r in rows[:4]])

    check('콘솔 오류 0', not errors, errors[:3])
    page.screenshot(path=f'{SHOT}/{TAG}.png', full_page=True)
    b.close()

json.dump(result, open(f'/workspace/verify-{TAG}-result.json', 'w'), ensure_ascii=False, indent=1)
fails = [k for k, v in result['checks'].items() if not v['ok']]
print('\n결과: ' + ('ALL PASS' if not fails else 'FAIL — ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
