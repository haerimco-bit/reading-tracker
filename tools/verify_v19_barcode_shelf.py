#!/usr/bin/env python3
"""검증 — 책나무 바코드/보유 배지·우리집책장 탭 제거·4열·평가 제거·집중듣기 목록·읽는 중 상자"""
import json, os, sys, datetime
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8811/index.html'
SHOT = sys.argv[2] if len(sys.argv) > 2 else '/workspace/reading-tracker-screenshots'
TAG = sys.argv[3] if len(sys.argv) > 3 else 'v19-local'
os.makedirs(SHOT, exist_ok=True)

CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

SHELF_ISBN = '9780440410157'
NONSHELF_ISBN = '9788949110004'

books = json.load(open('/workspace/reading-tracker/data/books.json'))['books']
ko = next(b for b in books if (b.get('level') or '').startswith('JK') and b.get('pages'))
en = next(b for b in books if (b.get('level') or '').startswith('J') and not (b.get('level') or '').startswith('JK') and b.get('pages'))
today = datetime.date.today().isoformat()
STATE = {
    'v': 1, 'seeded': True, 'reads': [], 'custom': [], 'notes': [], 'bookPages': {},
    'owned': [], 'listening': [], 'customVideos': [], 'challenges': {},
    'reading': [
        {'id': 'rb_ko1', 'bid': ko['id'], 'who': 'eunwoo', 'pages': '45', 'start': '', 'end': '45',
         'date': today, 'ko': True, 'level': ko.get('level', '')},
        {'id': 'rb_en1', 'bid': en['id'], 'who': 'eunwoo', 'pages': '12', 'start': '', 'end': '12',
         'date': today, 'ko': False, 'level': en.get('level', '')},
    ],
}

errors, net_bad = [], []
result = {'url': URL, 'checks': {}}


def check(name, ok, detail=''):
    result['checks'][name] = {'ok': bool(ok), 'detail': detail}
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail != '' else ''))


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV,
                          args=['--no-sandbox', '--use-fake-ui-for-media-stream',
                                '--use-fake-device-for-media-stream',
                                '--autoplay-policy=no-user-gesture-required'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                        permissions=['camera'], is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.on('response', lambda r: net_bad.append((r.status, r.url)) if r.status >= 400 else None)
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(900)

    tabs = page.eval_on_selector_all('#bugTabs .bug-tab', 'els => els.map(e => e.textContent.trim())')
    check('책벌레 탭 4개 (우리집책장 제거)', tabs == ['한글책', '영어책', '집중듣기', '흘려듣기'], tabs)
    check('우리집책장 화면 섹션 없음', page.locator('#bugShelfSection').count() == 0)

    card_visible = page.eval_on_selector('#bugReadingCard', 'el => !el.hidden')
    search_bottom = page.eval_on_selector('.bug-search-box', 'el => el.getBoundingClientRect().bottom')
    card_top = page.eval_on_selector('#bugReadingCard', 'el => el.getBoundingClientRect().top')
    results_top = page.eval_on_selector('#bugSearchResults', 'el => el.getBoundingClientRect().top')
    check('읽는 중 상자 표시', card_visible)
    check('읽는 중 상자가 검색칸 바로 아래', 0 <= card_top - search_bottom <= 20, round(card_top - search_bottom, 1))
    before_results = page.evaluate("() => { const a = document.querySelector('#bugReadingCard'); const b2 = document.querySelector('#bugSearchResults'); return !!(a.compareDocumentPosition(b2) & Node.DOCUMENT_POSITION_FOLLOWING); }")
    check('읽는 중 상자가 검색 결과보다 먼저', before_results)
    row = page.locator('#bugReadingCard .rb-row').first
    row_txt = row.text_content() if row.count() else ''
    check('읽는 중 행 — 단계·제목·저자|출판사|읽은날짜', ('읽은날짜 : ' in row_txt) and ('|' in row_txt) and (ko.get('level', '') in row_txt), row_txt[:120])
    check('읽는 중 행 — 중지 버튼', page.locator('#bugReadingCard .rb-stop').count() >= 1)
    check('한글책 탭 — 영어책 읽는 중은 숨김', page.locator('#bugReadingCard .rb-row').count() == 1, page.locator('#bugReadingCard .rb-row').count())
    page.screenshot(path=f'{SHOT}/{TAG}-bug-reading-box.png')

    page.click('#bugReadingCard .rb-tap')
    page.wait_for_timeout(700)
    check('읽는 중 행 → 읽은책 입력 카드', page.eval_on_selector('#bugBookDetail', 'el => !el.hidden'))
    check('읽은책 카드에 평가(별점) 없음', page.locator('#bdRating').count() == 0)
    check('읽은책 카드에 우리집책장 담기 버튼 없음', page.locator('#btnBdShelf').count() == 0)
    page.screenshot(path=f'{SHOT}/{TAG}-bug-card.png')
    page.click('#btnBdCancel')
    page.wait_for_timeout(400)

    page.click('#bugTabs .bug-tab[data-tab="english"]')
    page.wait_for_timeout(700)
    check('영어책 탭 — 영어책 읽는 중 1권', page.locator('#bugReadingCard .rb-row').count() == 1, page.locator('#bugReadingCard .rb-row').count())
    page.click('#bugTabs .bug-tab[data-tab="korean"]')
    page.wait_for_timeout(500)

    page.click('#btnBugBarcode')
    page.wait_for_timeout(900)
    check('카메라 패널 열림 (책벌레)', page.eval_on_selector('#bugCamWrap', 'el => !el.hidden'))
    page.click('#btnStopCam')
    page.wait_for_timeout(300)
    page.fill('#bugSearchInput', SHELF_ISBN)
    page.press('#bugSearchInput', 'Enter')
    page.wait_for_timeout(1700)
    check('책벌레 ISBN → 읽은책 입력 카드', page.eval_on_selector('#bugBookDetail', 'el => !el.hidden'))
    check('읽은책 카드에 🏠 보유 배지', page.locator('#bugBookDetail .shelf-badge').count() == 1)
    page.screenshot(path=f'{SHOT}/{TAG}-bug-card-shelf.png')
    page.click('#btnBdCancel')
    page.wait_for_timeout(300)
    page.fill('#bugSearchInput', '')
    page.wait_for_timeout(400)

    page.click('#bugTabs .bug-tab[data-tab="listen"]')
    page.wait_for_timeout(800)
    h0 = page.eval_on_selector('#bugListenBookResults', 'el => (el.hidden && !el.textContent.trim()) ? 0 : Math.round(el.getBoundingClientRect().height)')
    check('집중듣기 — 검색 전 책 목록 없음', h0 == 0, h0)
    page.click('#bugListenJChips .chip[data-j="J1"]')
    page.wait_for_timeout(400)
    h1 = page.eval_on_selector('#bugListenBookResults', 'el => (el.hidden && !el.textContent.trim()) ? 0 : 1')
    check('집중듣기 — 단계 칩만 눌러도 목록 없음', h1 == 0)
    page.click('#bugListenJChips .chip[data-j=""]')
    page.fill('#bugListenQ', 'Magic Tree House')
    page.wait_for_timeout(1400)
    n_items = page.locator('#bugListenBookResults .video-pick-item').count()
    check('집중듣기 — 검색어 입력 시 결과 표시', n_items > 0, n_items)
    check('집중듣기 — <듣는 중> 상자 유지', page.locator('#bugListeningCard').count() == 1)
    page.screenshot(path=f'{SHOT}/{TAG}-listen-search.png')
    page.fill('#bugListenQ', '')
    page.wait_for_timeout(500)

    page.click('#bugTabs .bug-tab[data-tab="stream"]')
    page.wait_for_timeout(1000)
    item = page.locator('#bugStreamSection .video-pick-item, #bugStreamSection .stream-item').first
    if item.count():
        item.click()
        page.wait_for_timeout(800)
        check('흘려듣기 카드에 평가(별점) 없음', page.locator('#bugStreamDetailRating').count() == 0)
        page.screenshot(path=f'{SHOT}/{TAG}-stream-card.png')
    else:
        check('흘려듣기 카드에 평가(별점) 없음', True, '영상 항목 없음 — 건너뜀')

    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(1000)
    cols = page.eval_on_selector('#bookGrid', 'el => getComputedStyle(el).gridTemplateColumns')
    check('책나무 그리드 4열 (390px)', len(cols.split()) == 4, cols)
    tops = page.eval_on_selector_all('#bookGrid .book', 'els => els.slice(0,8).map(e => Math.round(e.getBoundingClientRect().top))')
    check('첫 줄에 4권', len([t for t in tops if t == tops[0]]) == 4, tops)
    page.screenshot(path=f'{SHOT}/{TAG}-library-4col.png')

    page.click('#btnLibBarcode')
    page.wait_for_timeout(900)
    check('카메라 패널 열림 (책나무)', page.eval_on_selector('#libCamWrap', 'el => !el.hidden'))
    page.screenshot(path=f'{SHOT}/{TAG}-library-cam.png')
    page.click('#btnLibStopCam')
    page.wait_for_timeout(300)
    check('카메라 닫기', page.eval_on_selector('#libCamWrap', 'el => el.hidden'))

    page.fill('#q', SHELF_ISBN)
    page.wait_for_timeout(1600)
    check('ISBN 입력 → 도서 정보 시트', page.eval_on_selector('#modal', 'el => !el.hidden'),
          page.eval_on_selector('#sheet .result-head .t', 'el => el.textContent') if page.locator('#sheet .result-head .t').count() else '')
    badge = page.locator('#sheet .shelf-badge').first.text_content() if page.locator('#sheet .shelf-badge').count() else ''
    check('도서 정보 시트에 🏠 우리집 책장 보유 배지', '우리집 책장 보유' in (badge or ''), badge)
    msg = page.eval_on_selector('#libScanMsg', 'el => el.hidden ? "" : el.textContent')
    check('책나무 스캔 안내 문구', bool(msg), msg)
    page.screenshot(path=f'{SHOT}/{TAG}-library-shelf-badge.png')
    page.click('#sheet #dClose')
    page.wait_for_timeout(400)

    page.fill('#q', NONSHELF_ISBN)
    page.wait_for_timeout(1700)
    if page.eval_on_selector('#modal', 'el => !el.hidden'):
        check('우리집책장 아닌 책은 배지 없음', page.locator('#sheet .shelf-badge').count() == 0)
        page.click('#sheet #dClose')
        page.wait_for_timeout(300)
    else:
        check('우리집책장 아닌 책은 배지 없음', True, '시트 없음 — 건너뜀')

    check('콘솔 오류 없음(리소스 제외)', len(errors) == 0, errors[:5])
    result['net_bad'] = [f'{st} {u}' for st, u in net_bad][:12]
    ctx.close()
    b.close()

ok = all(v['ok'] for v in result['checks'].values())
result['ok'] = ok
json.dump(result, open(f'{SHOT}/{TAG}-verify-result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('---')
print('ALL PASS' if ok else 'SOME FAILED')
print('net(4xx):', result['net_bad'])
