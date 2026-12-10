#!/usr/bin/env python3
"""검증 — 새로고침·다시 열기 때 직전에 보던 화면/탭 유지 (rt_last_view)

사용:
    python3 tools/serve_and_run.py 8819 python3 tools/verify_last_view.py [URL]
    python3 tools/verify_last_view.py https://haerimco-bit.github.io/reading-tracker/index.html
"""
import json, os, sys, datetime
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8819/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'last-view'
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

errors, result = [], {'url': URL, 'checks': {}}


def check(name, ok, detail=''):
    result['checks'][name] = {'ok': bool(ok), 'detail': str(detail)}
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail != '' else ''))


def state(page):
    return page.evaluate("""() => ({
        body: document.body.className,
        title: (() => { const el = document.querySelector('.tabbar button.on'); return el ? el.textContent.trim() : ''; })(),
        brand: (document.querySelector('.brand-name') || {}).textContent || '',
        who: (() => { const el = document.querySelector('.top-kid.on'); return el ? el.textContent.trim() : ''; })(),
        bugTab: (() => { const el = document.querySelector('#bugTabs .bug-tab.on'); return el ? el.textContent.trim() : ''; })(),
        statCat: (() => { const el = document.querySelector('#statCatSwitch button.on'); return el ? el.textContent.trim() : ''; })(),
        statKind: (() => { const el = document.querySelector('#statTypeSwitch button.on'); return el ? el.textContent.trim() : ''; })(),
        mem: (() => { try { return localStorage.getItem('rt_last_view'); } catch (e) { return null; } })()
    })""")


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    # 1) 첫 방문 — 저장값 없음 → 책벌레 · 은우
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1300)
    st = state(page)
    check('첫 방문 — 책벌레(scan)로 시작', st['body'] == 'view-scan' and st['title'] == '책벌레', (st['body'], st['title']))
    check('상단 브랜드 고정', st['brand'] == '누쥬네도서관', st['brand'])
    check('첫 방문 — 은우 선택', st['who'] == '은우', st['who'])
    check('첫 방문 — 한글책 탭', st['bugTab'] == '한글책', st['bugTab'])

    # 2) 포트폴리오 → 새로고침 → 포트폴리오 유지
    page.click('.tabbar button[data-view="portfolio"]')
    page.wait_for_timeout(900)
    page.reload(wait_until='networkidle')
    page.wait_for_timeout(1200)
    st = state(page)
    check('포트폴리오 새로고침 후 포트폴리오 유지', st['body'] == 'view-portfolio' and st['title'] == '포트폴리오', (st['body'], st['title']))
    check('rt_last_view 저장됨(JSON)', bool(st['mem']) and json.loads(st['mem'])['view'] == 'portfolio', st['mem'])
    page.screenshot(path=os.path.join(SHOT, f'{TAG}-reload-portfolio.png'))

    # 3) 지우로 바꾸고 새로고침 → 지우 유지
    page.click('.top-kid[data-who="jiu"]')
    page.wait_for_timeout(700)
    page.reload(wait_until='networkidle')
    page.wait_for_timeout(1200)
    st = state(page)
    check('포트폴리오 + 지우 새로고침 후 유지', st['body'] == 'view-portfolio' and st['who'] == '지우', (st['body'], st['who']))

    # 4) 통계 + 한글책 + 학습 시간 → 새로고침 → 그대로
    page.click('.tabbar button[data-view="stats"]')
    page.wait_for_timeout(800)
    page.click('#statCatSwitch button[data-cat="korean"]')
    page.wait_for_timeout(600)
    page.click('#statTypeSwitch button[data-stat="time"]')
    page.wait_for_timeout(700)
    page.reload(wait_until='networkidle')
    page.wait_for_timeout(1300)
    st = state(page)
    check('통계 새로고침 후 통계 유지', st['body'] == 'view-stats' and st['title'] == '통계', (st['body'], st['title']))
    check('통계 구분 한글책 유지', st['statCat'] == '한글책', st['statCat'])
    check('통계 유형 학습 시간 유지', '학습 시간' in st['statKind'], st['statKind'])
    page.screenshot(path=os.path.join(SHOT, f'{TAG}-reload-stats.png'))

    # 5) 책벌레 집중듣기 → 새로고침 → 집중듣기 유지
    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(700)
    page.click('#bugTabs .bug-tab[data-tab="listen"]')
    page.wait_for_timeout(700)
    page.reload(wait_until='networkidle')
    page.wait_for_timeout(1300)
    st = state(page)
    check('책벌레 새로고침 후 책벌레 유지', st['body'] == 'view-scan' and st['title'] == '책벌레', (st['body'], st['title']))
    check('집중듣기 탭 유지', st['bugTab'] == '집중듣기', st['bugTab'])

    # 6) 책나무 · 설정도 유지
    for view, title in [('library', '책나무'), ('settings', '설정')]:
        page.click(f'.tabbar button[data-view="{view}"]')
        page.wait_for_timeout(800)
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(1200)
        st = state(page)
        check(f'{title} 새로고침 후 유지', st['body'] == f'view-{view}' and st['title'] == title, (st['body'], st['title']))

    # 7) URL 해시가 있으면 해시 우선
    page.goto('about:blank')
    page.goto(URL + '#portfolio', wait_until='networkidle')
    page.wait_for_timeout(1300)
    st = state(page)
    check('URL 해시(#portfolio) 우선', st['body'] == 'view-portfolio', (st['body'], st['title']))

    check('콘솔 오류 0', len(errors) == 0, errors[:5])
    b.close()

failed = [k for k, v in result['checks'].items() if not v['ok']]
print('\n결과:', 'ALL PASS' if not failed else 'FAIL — ' + ', '.join(failed))
json.dump(result, open(os.path.join(SHOT, f'{TAG}-result.json'), 'w'), ensure_ascii=False, indent=2)
sys.exit(0 if not failed else 1)
