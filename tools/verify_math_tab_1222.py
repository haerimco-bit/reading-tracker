#!/usr/bin/env python3
"""2026-12-22 검증 — 책나무 수학문제집 탭(초등·중등·고등·전체 칩, 검색, 정보 시트, 풀이 기록)
   + 우리집 책장 칩 숨김(도서 데이터는 유지 — 통합 검색·ISBN 조회에서 그대로 나옴).

사용:
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/serve_and_run.py 8845 \
        python3 tools/verify_math_tab_1222.py http://127.0.0.1:8845/index.html local
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/verify_math_tab_1222.py \
        https://haerimco-bit.github.io/reading-tracker/index.html live
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8845/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'local'
SHOT = '/workspace/reading-tracker-screenshots'
os.makedirs(SHOT, exist_ok=True)
PW = os.environ.get('NUJYUNE_LIBRARY_PASSWORD', '')
if not PW:
    sys.exit('NUJYUNE_LIBRARY_PASSWORD 가 비어 있습니다')
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

results, errors = [], []


def check(name, ok, detail=''):
    results.append({'name': name, 'ok': bool(ok), 'detail': str(detail)[:500]})
    print(('  PASS ' if ok else '  FAIL ') + name + (('  — ' + str(detail)[:360]) if detail != '' else ''))


def login(page):
    page.goto(URL, wait_until='load')
    page.wait_for_selector('#authGate', state='visible', timeout=20000)
    page.fill('#authPass', PW)
    page.click('#authSubmit')
    page.wait_for_function("() => !document.body.classList.contains('auth-locked')", timeout=60000)
    page.wait_for_timeout(1200)
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(800)


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='ko-KR')
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    print('[%s] %s' % (TAG, URL))
    login(page)

    # ---------- 0) 데이터 ----------
    data = page.evaluate("""() => ({
      math: window.__MATH && window.__MATH.problemBooks ? window.__MATH.problemBooks.length : -1,
      schools: (window.__MATH.problemBooks || []).reduce((m, x) => { const s = x.school || x.scope; m[s] = (m[s] || 0) + 1; return m; }, {}),
      withId: (window.__MATH.problemBooks || []).filter(x => /^m\\d{4}$/.test(x.id || '')).length,
      covers: (window.__MATH.problemBooks || []).filter(x => x.cover).length,
      books: window.__BOOKS.count,
      booksArr: window.__BOOKS.books.length
    })""")
    check('수학 문제집 281권 로드 (초등 127 · 중등 87 · 고등 67)',
          data['math'] == 281 and data['schools'] == {'초등': 127, '중등': 87, '고등': 67}, data)
    check('모든 문제집에 m#### id · 도서 12,636권 그대로', data['withId'] == 281 and data['books'] == data['booksArr'], data)

    # ---------- 1) 상단 스위치 4개 (한 줄) ----------
    sw = page.evaluate("""() => {
      const box = document.querySelector('#libLangSwitch');
      const btns = [...box.querySelectorAll('button')];
      const br = box.getBoundingClientRect();
      return {
        labels: btns.map(b => b.textContent.trim()),
        tops: btns.map(b => Math.round(b.getBoundingClientRect().top)),
        heights: btns.map(b => Math.round(b.getBoundingClientRect().height)),
        over: btns.filter(b => { const r = b.getBoundingClientRect(); return r.right > br.right - 1 || r.left < br.left + 1; }).length,
        scrollOver: box.scrollWidth - box.clientWidth,
        width: Math.round(br.width)
      };
    }""")
    check('상단 스위치 — 한글책 · 영어책 · 영어영상 · 수학문제집 4개', sw['labels'] == ['한글책', '영어책', '영어영상', '수학문제집'], sw['labels'])
    check('390px에서 4개 버튼이 한 줄에 깔끔히 (같은 높이 · 넘침 없음)', len(set(sw['tops'])) == 1 and sw['over'] == 0 and sw['scrollOver'] <= 1, sw)
    page.screenshot(path=f'{SHOT}/math-tab-{TAG}-switch.png')

    # ---------- 2) 우리집 책장 칩 숨김 ----------
    chips_ko = page.evaluate("""() => ({
      chips: [...document.querySelectorAll('#catChips .chip')].map(c => c.textContent.trim()),
      on: (document.querySelector('#catChips .chip.on') || {}).textContent || ''
    })""")
    check('한글책 칩 목록에 우리집 책장 없음', chips_ko['chips'] and not any('우리집' in c for c in chips_ko['chips']), chips_ko['chips'])
    check('한글책 기본 선택 칩은 위클리(우리집 책장 아님)', '위클리' in chips_ko['on'] and '우리집' not in chips_ko['on'], chips_ko['on'])
    page.screenshot(path=f'{SHOT}/math-tab-{TAG}-ko-chips.png')

    page.click('#libLangSwitch button[data-lib-lang="en"]')
    page.wait_for_timeout(700)
    chips_en = page.evaluate("""() => ({
      chips: [...document.querySelectorAll('#catChips .chip')].map(c => c.textContent.trim()),
      on: (document.querySelector('#catChips .chip.on') || {}).textContent || ''
    })""")
    check('영어책 칩 목록에 우리집 책장 없음', chips_en['chips'] and not any('우리집' in c for c in chips_en['chips']), chips_en['chips'])
    check('영어책 기본 선택 칩은 첫 베스트(우리집 책장 아님)', chips_en['on'] and '우리집' not in chips_en['on'] and chips_en['on'] == chips_en['chips'][0], chips_en['on'])

    # ---------- 3) 수학문제집 탭 ----------
    page.click('#libLangSwitch button[data-lib-lang="math"]')
    page.wait_for_timeout(800)
    st = page.evaluate("""() => ({
      chips: [...document.querySelectorAll('#catChips .chip')].map(c => c.textContent.trim()),
      on: (document.querySelector('#catChips .chip.on') || {}).textContent || '',
      count: (document.querySelector('#libCount') || {}).textContent || '',
      cards: document.querySelectorAll('#bookGrid .book.math').length,
      tcov: document.querySelectorAll('#bookGrid .book.math .cov .tcov').length,
      legendHidden: document.querySelector('#libLegend').hidden,
      barHidden: document.querySelector('#btnLibBarcode').hidden,
      gridHidden: document.querySelector('#bookGrid').hidden,
      ph: document.querySelector('#q').placeholder,
      first: (() => { const c = document.querySelector('#bookGrid .book.math'); return c ? { tt: c.querySelector('.tt').textContent, lv: c.querySelector('.lv').textContent, lv2: c.querySelector('.lv2').textContent } : null; })()
    })""")
    check('수학문제집 칩 — 초등 · 중등 · 고등 · 전체 (기본 초등)', st['chips'] == ['초등', '중등', '고등', '전체'] and st['on'] == '초등', st)
    check('초등 칩 — 127권 중 120권 표시 · 카드 120장', st['cards'] == 120 and '초등 수학문제집 127권 중 120권 표시' in st['count'], (st['cards'], st['count']))
    check('표지 없는 문제집은 텍스트 표지 카드(.tcov) 120장', st['tcov'] == 120, st['tcov'])
    check('수학 탭 — 범례·바코드 숨김, 검색창 안내문 수학 전용', st['legendHidden'] and st['barHidden'] and not st['gridHidden'] and '수학' in st['ph'], st)
    check('첫 카드 — 큐브수학 개념 · 초등 · 1단계 · 동아출판',
          st['first'] and st['first']['tt'] == '큐브수학 개념' and st['first']['lv'] == '초등 · 1단계' and st['first']['lv2'] == '동아출판', st['first'])
    page.screenshot(path=f'{SHOT}/math-tab-{TAG}-elementary.png')

    # 중등
    page.locator('#catChips .chip', has_text='중등').click()
    page.wait_for_timeout(500)
    mid = page.evaluate("""() => {
      const cards = [...document.querySelectorAll('#bookGrid .book.math')];
      return { n: cards.length, count: document.querySelector('#libCount').textContent,
               lvs: cards.slice(0, 5).map(c => c.querySelector('.lv').textContent),
               allMid: cards.every(c => c.querySelector('.lv').textContent.startsWith('중등')),
               first: cards[0] ? cards[0].querySelector('.tt').textContent : '' };
    }""")
    check('중등 칩 — 87권 전체 표시 · 모두 중등', mid['n'] == 87 and '중등 수학문제집 87권 중 87권 표시' in mid['count'] and mid['allMid'], mid)
    page.screenshot(path=f'{SHOT}/math-tab-{TAG}-middle.png')

    # 고등
    page.locator('#catChips .chip', has_text='고등').click()
    page.wait_for_timeout(500)
    hi = page.evaluate("""() => {
      const cards = [...document.querySelectorAll('#bookGrid .book.math')];
      return { n: cards.length, count: document.querySelector('#libCount').textContent,
               allHi: cards.every(c => c.querySelector('.lv').textContent.startsWith('고등')),
               first: cards[0] ? cards[0].querySelector('.tt').textContent : '' };
    }""")
    check('고등 칩 — 67권 전체 표시 · 모두 고등', hi['n'] == 67 and '고등 수학문제집 67권 중 67권 표시' in hi['count'] and hi['allHi'], hi)
    page.screenshot(path=f'{SHOT}/math-tab-{TAG}-high.png')

    # 전체 + 더 보기
    page.locator('#catChips .chip', has_text='전체').click()
    page.wait_for_timeout(500)
    all1 = page.evaluate("""() => ({ n: document.querySelectorAll('#bookGrid .book.math').length,
      count: document.querySelector('#libCount').textContent, more: !document.querySelector('#btnMore').hidden })""")
    check('전체 칩 — 281권 중 120권 표시 · 더 보기 보임', all1['n'] == 120 and '수학문제집 281권 중 120권 표시' in all1['count'] and all1['more'], all1)
    page.click('#btnMore')
    page.wait_for_timeout(400)
    page.click('#btnMore')
    page.wait_for_timeout(400)
    all3 = page.evaluate("""() => ({ n: document.querySelectorAll('#bookGrid .book.math').length,
      count: document.querySelector('#libCount').textContent, more: !document.querySelector('#btnMore').hidden })""")
    check('더 보기 두 번 — 281권 전체 표시', all3['n'] == 281 and '281권 중 281권 표시' in all3['count'] and not all3['more'], all3)
    page.screenshot(path=f'{SHOT}/math-tab-{TAG}-all.png')

    # 검색 (수학 탭 안에서)
    page.fill('#q', '쎈')
    page.wait_for_timeout(700)
    sr = page.evaluate("""() => {
      const cards = [...document.querySelectorAll('#bookGrid .book.math')];
      return { n: cards.length, count: document.querySelector('#libCount').textContent,
               titles: cards.map(c => c.querySelector('.tt').textContent),
               groups: document.querySelectorAll('#bookGrid .search-group').length };
    }""")
    check('수학 탭 검색 "쎈" — 수학 문제집만 16권 (초·중·고 섞여서)',
          sr['n'] == 16 and all('쎈' in t for t in sr['titles']) and '수학문제집 검색' in sr['count'] and sr['groups'] == 0, sr)
    page.screenshot(path=f'{SHOT}/math-tab-{TAG}-search.png')
    page.fill('#q', '')
    page.wait_for_timeout(600)
    # 초등으로 돌아가 첫 카드 정보 시트
    page.locator('#catChips .chip', has_text='초등').click()
    page.wait_for_timeout(500)

    page.locator('#bookGrid .book.math').first.click()
    page.wait_for_timeout(500)
    sheet = page.evaluate("""() => {
      const s = document.querySelector('#sheet');
      return { open: !document.querySelector('#modal').hidden, text: s ? s.innerText : '',
               hasSolveE: !!document.querySelector('#mSolveE'), hasSolveJ: !!document.querySelector('#mSolveJ'),
               tcov: s ? s.querySelectorAll('.tcov').length : 0 };
    }""")
    check('문제집 카드 → 정보 시트 열림 (제목·학교급·영역·단계·출판사·풀이 기록)',
          sheet['open'] and '큐브수학 개념' in sheet['text'] and '초등 수학문제집' in sheet['text']
          and '영역' in sheet['text'] and '단계' in sheet['text'] and '동아출판' in sheet['text']
          and '풀이 기록' in sheet['text'] and '아직 기록 없음' in sheet['text'], sheet['text'][:300])
    check('정보 시트에 텍스트 표지(.tcov.big)와 은우·지우 풀이 버튼',
          sheet['tcov'] >= 1 and sheet['hasSolveE'] and sheet['hasSolveJ'], sheet)
    page.screenshot(path=f'{SHOT}/math-tab-{TAG}-sheet.png')

    # 풀이 기록
    page.click('#mSolveE')
    page.wait_for_timeout(500)
    after = page.evaluate("""() => {
      const s = document.querySelector('#sheet');
      return { text: s ? s.innerText : '',
               reads: (Store.state.reads || []).filter(r => r.bid === 'm0001').map(r => ({ who: r.who, date: r.date })) };
    }""")
    check('은우 풀이 누르면 기록 남고 시트에 풀이 1회 · 최근 날짜 표시',
          after['reads'] and after['reads'][0]['who'] == 'eunwoo' and '풀이 1회' in after['text'] and '최근' in after['text'], (after['reads'], after['text'][:200]))
    page.click('#dClose')
    page.wait_for_timeout(400)
    dot = page.evaluate("""() => {
      const c = document.querySelector('#bookGrid .book.math[data-mid="m0001"]');
      return c ? { eon: !!c.querySelector('.dot.eon'), jiu: !!c.querySelector('.dot.jiu') } : null;
    }""")
    check('시트를 닫으면 카드에 은우(빨강) 풀이 점 표시', dot and dot['eon'] and not dot['jiu'], dot)

    # 설정 dataInfo
    page.click('.tabbar button[data-view="settings"]')
    page.wait_for_timeout(600)
    info = page.inner_text('#dataInfo')
    check('설정 #dataInfo에 수학문제집 281권 표시', '수학문제집 281권' in info and '한글책' in info and '영어영상' in info, info.replace('\n', ' / '))
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(700)
    still = page.evaluate("""() => ({
      lang: document.querySelector('#libLangSwitch button.on') ? document.querySelector('#libLangSwitch button.on').textContent.trim() : '',
      cards: document.querySelectorAll('#bookGrid .book.math').length
    })""")
    check('책나무에 다시 와도 수학문제집 탭 유지', still['lang'] == '수학문제집' and still['cards'] == 120, still)

    # ---------- 4) 우리집 책장 도서 — 통합 검색 · ISBN 조회 그대로 ----------
    page.click('#libLangSwitch button[data-lib-lang="ko"]')
    page.wait_for_timeout(600)
    page.fill('#q', '예르미타시 미술관')
    page.wait_for_timeout(800)
    uni = page.evaluate("""() => ({
      groups: [...document.querySelectorAll('#bookGrid .search-group span:first-child')].map(e => e.textContent.trim()),
      ids: [...document.querySelectorAll('#bookGrid [data-bid]')].map(e => e.dataset.bid || ''),
      count: document.querySelector('#libCount').textContent,
      titles: [...document.querySelectorAll('#bookGrid .book .tt')].map(e => e.textContent),
      inBooks: (window.__BOOKS.books.find(b => b.id === 'b08987') || {}).category || ''
    })""")
    check('우리집 책장 도서(예르미타시 미술관)가 통합 검색에 그대로 나옴',
          '한글책' in uni['groups'] and 'b08987' in uni['ids'] and any('예르미타시 미술관' in t for t in uni['titles']), uni)
    check('books.json의 우리집 책장 분류도 그대로 유지', uni['inBooks'] == '우리집책장 한글책', uni['inBooks'])
    page.screenshot(path=f'{SHOT}/math-tab-{TAG}-ourhome-search.png')
    page.fill('#q', '')
    page.wait_for_timeout(500)

    isbn_hit = page.evaluate("""() => { const b = findBookByIsbn('9788950977641'); return b ? b.id : null; }""")
    check('우리집 책장 도서 ISBN 조회(findBookByIsbn) 그대로 동작', isbn_hit == 'b08987', isbn_hit)

    # 통합 검색에서 수학문제집 묶음 (다른 탭에서 검색해도 나옴)
    page.fill('#q', '큐브수학 개념')
    page.wait_for_timeout(800)
    uni2 = page.evaluate("""() => ({
      groups: [...document.querySelectorAll('#bookGrid .search-group span:first-child')].map(e => e.textContent.trim()),
      mathCards: document.querySelectorAll('#bookGrid .book.math').length,
      count: document.querySelector('#libCount').textContent
    })""")
    check('한글책 탭 통합 검색에도 수학문제집 묶음 포함',
          '수학문제집' in uni2['groups'] and uni2['mathCards'] >= 1 and '수학문제집' in uni2['count'], uni2)
    page.screenshot(path=f'{SHOT}/math-tab-{TAG}-unified-math.png')

    # ---------- 5) 360px 좁은 화면에서도 4개 버튼 한 줄 ----------
    page.set_viewport_size({'width': 360, 'height': 800})
    page.wait_for_timeout(400)
    sw2 = page.evaluate("""() => {
      const box = document.querySelector('#libLangSwitch');
      const btns = [...box.querySelectorAll('button')];
      const br = box.getBoundingClientRect();
      return { tops: btns.map(b => Math.round(b.getBoundingClientRect().top)), over: btns.filter(b => b.getBoundingClientRect().right > br.right - 1).length,
               scrollOver: box.scrollWidth - box.clientWidth, widths: btns.map(b => Math.round(b.getBoundingClientRect().width)) };
    }""")
    check('360px에서도 4개 버튼 한 줄 · 넘침 없음', len(set(sw2['tops'])) == 1 and sw2['over'] == 0 and sw2['scrollOver'] <= 1, sw2)

    check('콘솔 오류 0건', len(errors) == 0, errors[:5])
    b.close()

ok_n = sum(1 for r in results if r['ok'])
print('\n[%s] 결과 %d/%d PASS' % (TAG, ok_n, len(results)))
for r in results:
    if not r['ok']:
        print('  FAIL:', r['name'], '—', r['detail'])
with open(f'/workspace/reading-tracker-screenshots/verify_math_tab_{TAG}.json', 'w', encoding='utf-8') as f:
    json.dump(results, f, ensure_ascii=False, indent=1)
sys.exit(0 if ok_n == len(results) else 1)
