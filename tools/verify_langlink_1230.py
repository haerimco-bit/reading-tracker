#!/usr/bin/env python3
"""영·한 연동 도서 제목 클릭 이동 검증 (2026-12-30).

사용:
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" \
      python3 tools/serve_and_run.py 8841 tools/verify_langlink_1230.py http://127.0.0.1:8841/ /workspace/reading-tracker-screenshots/langlink-local local
    ... python3 tools/verify_langlink_1230.py https://haerimco-bit.github.io/reading-tracker/ /workspace/reading-tracker-screenshots/langlink-live live

검사 항목:
  1. findLinkedLanguageBook 매칭 집계 (한글책→영어책 1120/1186 · 영어책→한글책 1203/1638) · 예시 쌍 왕복
  2. 모바일(390×844): 상세 시트의 영어책·한글책 제목 버튼 클릭 왕복 이동, 스크롤 초기화, 닫기
  3. 연결 도서가 없는 책 — 일반 텍스트로 유지(버튼 없음)
  4. 책나무 통합검색 → 카드 → 상세 시트 → 연결 도서 이동
  5. PC(1366×900) 레이아웃·오버플로 점검
  6. 콘솔 오류 · 페이지 예외 · HTTP 4xx/5xx 0건
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8841/'
OUTDIR = sys.argv[2] if len(sys.argv) > 2 else '/workspace/reading-tracker-screenshots/langlink-local'
TAG = sys.argv[3] if len(sys.argv) > 3 else 'local'
PW = os.environ.get('NUJYUNE_LIBRARY_PASSWORD', '')
if not PW:
    sys.exit('NUJYUNE_LIBRARY_PASSWORD 가 비어 있습니다')
os.makedirs(OUTDIR, exist_ok=True)

EXPECT_KO = {'n': 1186, 'm': 1120}
EXPECT_EN = {'n': 1638, 'm': 1203}

results = []


def check(name, ok, detail=''):
    results.append({'name': name, 'ok': bool(ok), 'detail': str(detail)[:400]})
    print(('  ✓ ' if ok else '  ✗ ') + name + (('  — ' + str(detail)[:240]) if detail else ''))


SHOT_TAG = TAG


def shot(page, name):
    p = os.path.join(OUTDIR, '%s-%s.png' % (SHOT_TAG, name))
    page.screenshot(path=p)
    print('  스크린샷 ' + p)
    return p


def sheet_title(page):
    return page.evaluate("() => { const e = document.querySelector('#sheet .result-head .t'); return e ? e.textContent.trim() : ''; }")


def sheet_row(page, cls):
    return page.evaluate("""(c) => {
      const row = document.querySelector('#sheet .bi-row.' + c);
      if (!row) return null;
      const btn = row.querySelector('.bi-link-book');
      return { text: row.querySelector('.bi-v') ? row.querySelector('.bi-v').textContent.trim() : '',
               hasBtn: !!btn, btnText: btn ? btn.textContent.trim() : '', id: btn ? btn.dataset.link : '' };
    }""", cls)


def sheet_overflow(page):
    return page.evaluate("""() => {
      const sh = document.querySelector('#sheet');
      const doc = document.documentElement;
      const btn = document.querySelector('#sheet .bi-link-book');
      let br = null;
      if (btn) { const r = btn.getBoundingClientRect(); br = { l: r.left, r: r.right, w: r.width, h: r.height }; }
      return { vw: window.innerWidth, docSW: doc.scrollWidth, shSW: sh.scrollWidth, shCW: sh.clientWidth, btn: br };
    }""")


def open_info(page, bid):
    page.evaluate("(id) => openBookInfo(id)", bid)
    page.wait_for_selector('#modal:not([hidden])', timeout=5000)
    page.wait_for_timeout(250)


def click_link_and_wait(page):
    page.click('#sheet .bi-link-book')
    page.wait_for_timeout(350)


def run_flow(p, tag, viewport, mobile):
    global SHOT_TAG
    SHOT_TAG = tag
    console_errors, page_errors, bad_responses = [], [], []
    browser = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    if mobile:
        ctx = browser.new_context(viewport=viewport, device_scale_factor=2, is_mobile=True, has_touch=True,
                                  user_agent=('Mozilla/5.0 (Linux; Android 13; SM-G991N) AppleWebKit/537.36 '
                                              '(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36'),
                                  locale='ko-KR')
    else:
        ctx = browser.new_context(viewport=viewport, device_scale_factor=1, locale='ko-KR')
    page = ctx.new_page()

    def ext_route(route):
        u = route.request.url
        if 'googleapis.com/books' in u:
            route.fulfill(status=200, content_type='application/json', body='{"items":[]}')
        elif 'openlibrary.org/search' in u:
            route.fulfill(status=200, content_type='application/json', body='{"docs":[]}')
        elif 'covers.openlibrary.org' in u:
            route.fulfill(status=200, content_type='image/gif', body=b'GIF89a')
        else:
            route.continue_()

    # 검증 중 외부 온라인 검색(Google Books·Open Library)은 빈 응답으로 막아 둔다 — 이 기능은 검증 대상이 아니다
    page.route('**/*', ext_route)
    page.on('console', lambda m: console_errors.append(m.type + ': ' + m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: page_errors.append(str(e)))
    page.on('response', lambda r: bad_responses.append('%s %s' % (r.status, r.url)) if r.status >= 400 else None)

    print('\n=== [%s] %s %dx%d ===' % (tag, '모바일' if mobile else 'PC', viewport['width'], viewport['height']))
    page.goto(BASE, wait_until='load')
    page.wait_for_selector('#authGate', state='visible', timeout=30000)
    page.fill('#authPass', PW)
    page.click('#authSubmit')
    page.wait_for_function("() => !document.body.classList.contains('auth-locked')", timeout=60000)
    page.wait_for_selector('.tabbar', state='visible', timeout=30000)
    page.wait_for_timeout(1500)

    print('[1] 매칭 집계 · 예시 쌍')
    info = page.evaluate("""() => {
      let koN = 0, koM = 0, enN = 0, enM = 0, selfLinks = 0;
      for (const b of allBooks()) {
        if (b.titleEn && isKoBook(b)) { koN++; const x = findLinkedLanguageBook(b, 'en'); if (x) { koM++; if (x.id === b.id) selfLinks++; } }
        else if (b.koTitle && !isKoBook(b)) { enN++; const x = findLinkedLanguageBook(b, 'ko'); if (x) { enM++; if (x.id === b.id) selfLinks++; } }
      }
      const L = (id, lang) => { const x = findLinkedLanguageBook(bookOf(id), lang); return x ? x.id : null; };
      return {
        koN, koM, enN, enM, selfLinks,
        koEn: { b16776: L('b16776', 'en'), b22755: L('b22755', 'en'), b00571: L('b00571', 'en'), b21608: L('b21608', 'en') },
        enKo: { b22761: L('b22761', 'ko'), b22751: L('b22751', 'ko'), b17033: L('b17033', 'ko'), b21894: L('b21894', 'ko') },
        prefix: { b06007: L('b06007', 'ko'), b06348: L('b06348', 'ko') },
        none: { b08507: L('b08507', 'en'), b05875: L('b05875', 'ko'), b06692en: L('b06692', 'en') },
        books: window.__BOOKS.count
      };
    }""")
    print('  ' + json.dumps(info, ensure_ascii=False))
    check('한글책→영어책 %d/%d' % (info['koM'], info['koN']), info['koN'] == EXPECT_KO['n'] and info['koM'] == EXPECT_KO['m'], info)
    check('영어책→한글책 %d/%d' % (info['enM'], info['enN']), info['enN'] == EXPECT_EN['n'] and info['enM'] == EXPECT_EN['m'], info)
    check('자기 자신 연결 0', info['selfLinks'] == 0, info['selfLinks'])
    check('초원의 집 4 → By the Shores of Silver Lake', info['koEn']['b16776'] == 'b22761', info['koEn'])
    check('By the Shores of Silver Lake → 초원의 집 4', info['enKo']['b22761'] == 'b16776', info['enKo'])
    check('엘머의 모험 1 → My Father\'s Dragon', info['koEn']['b22755'] == 'b22751', info['koEn'])
    check('My Father\'s Dragon → 엘머의 모험 1', info['enKo']['b22751'] == 'b22755', info['enKo'])
    check('오싹오싹 팬티! → Creepy Pair of Underwear!', info['koEn']['b00571'] == 'b17033', info['koEn'])
    check('Creepy Pair of Underwear! → 오싹오싹 팬티!', info['enKo']['b17033'] == 'b00571', info['enKo'])
    check('시리즈 대표 연결 (이것저것들의 하루 시리즈 → A Day in the Life 시리즈)', info['koEn']['b21608'] == 'b21894', info['koEn']['b21608'])
    check('A Day in the Life 시리즈는 koTitle이 없어 연결 행 없음(null)', info['enKo']['b21894'] is None, info['enKo']['b21894'])
    check('잘린 koTitle 앞부분 일치 (Zomo ↔ 꾀주머니 토끼 조모)', info['prefix']['b06007'] == 'b00350', info['prefix'])
    check('연결 도서 없는 책은 null', info['none']['b08507'] is None and info['none']['b05875'] is None, info['none'])

    print('[2] 상세 시트 클릭 왕복 (초원의 집 4 ↔ By the Shores of Silver Lake)')
    open_info(page, 'b16776')
    t0 = sheet_title(page)
    r_en = sheet_row(page, 'bi-row-en')
    print('  시트 제목:', t0, '| 영어책 행:', json.dumps(r_en, ensure_ascii=False))
    check('시트 열림 — 초원의 집 4', '초원의 집 4: 실버 호숫가' in t0, t0)
    check('영어책 행이 버튼(.bi-link-book)', r_en and r_en['hasBtn'], r_en)
    check('영어책 행 텍스트에 levelEn·제목·›', r_en and 'By the Shores of Silver Lake' in r_en['btnText'] and '›' in r_en['btnText'], r_en)
    check('영어책 행 data-link = b22761', r_en and r_en['id'] == 'b22761', r_en)
    style = page.evaluate("""() => { const b = document.querySelector('#sheet .bi-link-book'); if (!b) return null; const s = getComputedStyle(b);
        return { deco: s.textDecorationLine, cursor: s.cursor, color: s.color, ff: s.fontFamily.slice(0, 30), fs: s.fontSize, fw: s.fontWeight }; }""")
    if not style:
        print('  (버튼이 없어 스타일 확인 불가 — 중단)')
        browser.close()
        return 1
    print('  버튼 스타일:', json.dumps(style, ensure_ascii=False))
    check('밑줄·포인터 스타일', 'underline' in style['deco'] and style['cursor'] == 'pointer', style)
    shot(page, 'm1-ko-sheet')
    ov = sheet_overflow(page)
    check('시트 가로 넘침 없음', ov['shSW'] <= ov['shCW'] + 1 and ov['docSW'] <= ov['vw'] + 1, ov)
    check('버튼이 화면 안에 있음', ov['btn'] and ov['btn']['l'] >= 0 and ov['btn']['r'] <= ov['vw'] and ov['btn']['w'] > 40, ov['btn'])

    page.evaluate("() => { document.querySelector('#sheet').scrollTop = 140; }")
    sc_before = page.evaluate("() => document.querySelector('#sheet').scrollTop")
    click_link_and_wait(page)
    t1 = sheet_title(page)
    sc_after = page.evaluate("() => document.querySelector('#sheet').scrollTop")
    r_ko = sheet_row(page, 'bi-row-ko')
    print('  클릭 후 시트 제목:', t1, '| 한글책 행:', json.dumps(r_ko, ensure_ascii=False), '| scrollTop', sc_before, '→', sc_after)
    check('클릭 → 영어책 상세로 전환', t1 == 'By the Shores of Silver Lake', t1)
    check('전환 후 스크롤 맨 위로', sc_after == 0, sc_after)
    check('한글책 행이 버튼이고 data-link = b16776', r_ko and r_ko['hasBtn'] and r_ko['id'] == 'b16776', r_ko)
    check('한글책 행 텍스트', r_ko and '초원의 집 4: 실버 호숫가' in r_ko['btnText'], r_ko)
    shot(page, 'm2-en-sheet')
    click_link_and_wait(page)
    t2 = sheet_title(page)
    check('한글책 클릭 → 초원의 집 4로 되돌아옴', t2 == t0, t2)

    print('[2b] 다른 예시 쌍 왕복')
    for ko_id, en_title_part, ko_part in (('b22755', "My Father's Dragon", '엘머의 모험 1'), ('b00571', 'Creepy Pair of Underwear!', '오싹오싹 팬티!')):
        open_info(page, ko_id)
        a = sheet_title(page)
        click_link_and_wait(page)
        b = sheet_title(page)
        r = sheet_row(page, 'bi-row-ko')
        click_link_and_wait(page)
        c = sheet_title(page)
        check('%s → %s → 되돌아옴' % (ko_part, en_title_part), en_title_part in b and r and r['hasBtn'] and c == a, [a, b, c, r])
    open_info(page, 'b17033')
    shot(page, 'm3-creepy-en-sheet')
    page.click('#dClose')
    page.wait_for_timeout(200)
    check('닫기 버튼 → 모달 닫힘', page.evaluate("document.querySelector('#modal').hidden === true"))

    print('[3] 연결 도서 없는 책 — 일반 텍스트')
    open_info(page, 'b08507')
    r_en = sheet_row(page, 'bi-row-en')
    t = sheet_title(page)
    check('파리대왕 — 영어책 행은 글자만', r_en and (not r_en['hasBtn']) and 'Lord of the Flies' in r_en['text'], [t, r_en])
    check('파리대왕 시트에 연결 버튼 없음', page.evaluate("document.querySelectorAll('#sheet .bi-link-book').length") == 0)
    shot(page, 'm4-unmatched-ko-sheet')
    page.click('#dClose'); page.wait_for_timeout(150)
    open_info(page, 'b05875')
    r_ko = sheet_row(page, 'bi-row-ko')
    check('Alphabet City — 한글책 행은 글자만', r_ko and (not r_ko['hasBtn']) and '알파벳 도시' in r_ko['text'], r_ko)
    check('Alphabet City 시트에 연결 버튼 없음', page.evaluate("document.querySelectorAll('#sheet .bi-link-book').length") == 0)
    page.click('#dClose'); page.wait_for_timeout(150)

    open_info(page, 'b06007')
    r_ko = sheet_row(page, 'bi-row-ko')
    check('Zomo the Rabbit — 잘린 koTitle 앞부분으로 한글책 연결', r_ko and r_ko['hasBtn'] and r_ko['id'] == 'b00350', r_ko)
    click_link_and_wait(page)
    z = sheet_title(page)
    check('클릭 → 꾀주머니 토끼 조모 상세', '꾀주머니 토끼 조모' in z, z)
    check('상대 책엔 titleEn이 없어 일반 텍스트(빈 연결 없음)', page.evaluate("document.querySelectorAll('#sheet .bi-link-book').length") == 0)
    shot(page, 'm5-prefix-target')
    page.click('#dClose'); page.wait_for_timeout(150)

    print('[4] 책나무 통합검색 → 카드 → 상세 → 연결 도서')
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_selector('#view-library', state='visible', timeout=10000)
    page.fill('#q', '실버 호숫가')
    page.wait_for_timeout(900)
    cards = page.evaluate("""() => [...document.querySelectorAll('#bookGrid .book .tt, #bookGrid .book')].slice(0, 6).map(e => e.textContent.trim().slice(0, 60))""")
    print('  검색 카드:', json.dumps(cards, ensure_ascii=False))
    clicked = page.evaluate("""() => {
      const cards = [...document.querySelectorAll('#bookGrid .book')];
      const c = cards.find(e => (e.textContent || '').includes('초원의 집 4: 실버 호숫가'));
      if (!c) return false; c.click(); return true;
    }""")
    page.wait_for_timeout(500)
    st = sheet_title(page)
    check('검색 카드 클릭 → 상세 시트 열림', clicked and '초원의 집 4: 실버 호숫가' in st, [clicked, st])
    r_en = sheet_row(page, 'bi-row-en')
    check('검색으로 연 시트에도 영어책 링크 버튼', r_en and r_en['hasBtn'] and r_en['id'] == 'b22761', r_en)
    shot(page, 'm6-search-sheet')
    click_link_and_wait(page)
    check('→ 영어책 상세로 이동', sheet_title(page) == 'By the Shores of Silver Lake', sheet_title(page))
    page.click('#dClose'); page.wait_for_timeout(150)
    page.fill('#q', '')
    page.wait_for_timeout(400)

    print('[5] %s 레이아웃' % ('모바일' if mobile else 'PC'))
    open_info(page, 'b16776')
    check('시리즈에 속한 책 — 연결 버튼과 시리즈 링크(#biSeriesLink) 공존', page.evaluate("!!document.querySelector('#sheet .bi-link-book') && !!document.querySelector('#sheet #biSeriesLink')"))
    page.click('#dClose'); page.wait_for_timeout(150)
    open_info(page, 'b00571')
    ov = sheet_overflow(page)
    check('시트·문서 가로 넘침 없음', ov['shSW'] <= ov['shCW'] + 1 and ov['docSW'] <= ov['vw'] + 1, ov)
    check('버튼 폭·위치 정상', ov['btn'] and ov['btn']['l'] >= 0 and ov['btn']['r'] <= ov['vw'], ov['btn'])
    shot(page, 'pc1-sheet' if not mobile else 'm7-sheet')
    # 시리즈 대표(이것저것들의 하루 시리즈) 시트 — 연결 버튼
    open_info(page, 'b21608')
    r_en = sheet_row(page, 'bi-row-en')
    check('시리즈 대표 — 영어책 연결 버튼 표시', r_en and r_en['hasBtn'] and r_en['id'] == 'b21894', r_en)
    shot(page, 'pc2-series-sheet' if not mobile else 'm8-series-sheet')
    page.click('#dClose'); page.wait_for_timeout(150)

    print('[6] 오류 점검')
    print('  콘솔 오류 %d · 페이지 예외 %d · HTTP 4xx/5xx %d' % (len(console_errors), len(page_errors), len(bad_responses)))
    for e in console_errors[:10]:
        print('   console: ' + e[:200])
    for e in page_errors[:10]:
        print('   pageerror: ' + e[:200])
    for e in bad_responses[:10]:
        print('   http: ' + e[:200])
    check('콘솔 오류 0', not console_errors, console_errors[:3])
    check('페이지 예외 0', not page_errors, page_errors[:3])
    check('HTTP 4xx/5xx 0', not bad_responses, bad_responses[:5])
    browser.close()
    return len(console_errors) + len(page_errors) + len(bad_responses)


with sync_playwright() as p:
    run_flow(p, TAG + '-m', {'width': 390, 'height': 844}, True)
    run_flow(p, TAG + '-pc', {'width': 1366, 'height': 900}, False)

failed = [r for r in results if not r['ok']]
print('\n결과: %d/%d 통과' % (len(results) - len(failed), len(results)))
if failed:
    print('실패: ' + ' | '.join(r['name'] for r in failed))
    sys.exit(1)
