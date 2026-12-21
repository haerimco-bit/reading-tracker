#!/usr/bin/env python3
"""2026-12-21 검증 — 우리집책장 중복 병합 + 검색창 알약 스타일 + 🏠 책장 보유 표시 제거 (로컬/라이브 공통)

사용:
    python3 tools/serve_and_run.py 8837 python3 tools/verify_dedup_shelf_ui_1221.py http://127.0.0.1:8837/ local
    python3 tools/verify_dedup_shelf_ui_1221.py https://haerimco-bit.github.io/reading-tracker/ live

확인 항목:
  1. 도서 11,826권 (중복 4쌍 병합: b08999→b02897, b10462→b10411, b10443→b10458, b10560→b10467).
  2. 설정 → 도서 목록 개수 정상 표시 (도서 11,826권).
  3. 병합 대표 도서가 책나무 검색·우리집책장 칩·도서 정보 시트에서 중복 없이 1권씩, 분류 2개·읽음 기록 유지.
  4. 🏠 우리집 책장 보유 배지·🏠 표시 없음 (도서 정보 시트·읽은책 입력 카드·통합 검색 카드).
  5. 통합 검색에 '우리집 책장' 별도 그룹 없음 — 한글책·영어책·영어영상 그룹에 바로 포함.
  6. 검색창(책나무 .search-row / 책벌레 .bug-search-inner)이 알약형(999px)·진회색 아이콘·#e6e1d6 구분선·
     placeholder 13.5px/회색, 책나무 검색줄 sticky·::before 유지.
  7. 콘솔 오류 0.
비밀번호는 환경변수에서만 읽고 출력하지 않는다.
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8837/'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'local'
SHOT = '/workspace/reading-tracker-screenshots'
os.makedirs(SHOT, exist_ok=True)
PW = os.environ.get('NUJYUNE_LIBRARY_PASSWORD', '')
if not PW:
    sys.exit('NUJYUNE_LIBRARY_PASSWORD 가 비어 있습니다')
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
UA = ('Mozilla/5.0 (Linux; Android 13; SM-G991N) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36')

results, console_errors, page_errors, bad_responses = [], [], [], []


def check(name, ok, detail=''):
    results.append({'name': name, 'ok': bool(ok), 'detail': str(detail)[:400]})
    print(('  ✓ ' if ok else '  ✗ ') + name + (('  — ' + str(detail)[:300]) if detail else ''))


STYLE_JS = r"""(sel) => {
  const inner = document.querySelector(sel.inner), input = document.querySelector(sel.input);
  const sbtn = document.querySelector(sel.sbtn), bbtn = document.querySelector(sel.bbtn);
  const wrap = sel.sticky ? document.querySelector(sel.sticky) : inner;
  const cs = e => e ? getComputedStyle(e) : null;
  const c = cs(inner), cic = cs(wrap), ci = cs(input), csp = cs(sbtn), cb = cs(bbtn);
  const ph = input ? getComputedStyle(input, '::placeholder') : null;
  const before = wrap ? getComputedStyle(wrap, '::before') : null;
  const r = inner ? inner.getBoundingClientRect() : null;
  return {
    inner: c && {borderRadius:c.borderRadius, backgroundColor:c.backgroundColor, borderTopWidth:c.borderTopWidth,
      borderTopColor:c.borderTopColor, paddingTop:c.paddingTop, paddingRight:c.paddingRight,
      paddingBottom:c.paddingBottom, paddingLeft:c.paddingLeft, boxShadow:c.boxShadow,
      height:+r.height.toFixed(2), width:+r.width.toFixed(2)},
    sticky: cic && {position:cic.position, top:cic.top, zIndex:cic.zIndex},
    input: ci && {fontSize:ci.fontSize, color:ci.color, outlineStyle:ci.outlineStyle},
    placeholder: ph && {fontSize:ph.fontSize, color:ph.color, text: input.placeholder},
    sbtn: csp && {color:csp.color, fontSize:csp.fontSize},
    bbtn: cb && {color:cb.color, borderLeftWidth:cb.borderLeftWidth, borderLeftColor:cb.borderLeftColor},
    before: before && {content: before.content, position: before.position, background: before.backgroundColor},
  };
}"""

BUG_SEL = {'inner': '#bugBookSection .bug-search-inner', 'input': '#bugSearchInput',
           'sbtn': '#btnBugSearch', 'bbtn': '#btnBugBarcode'}
LIB_SEL = {'inner': '#view-library .search-row', 'sticky': '#view-library .search-sticky', 'input': '#q',
           'sbtn': '#btnLibSearch', 'bbtn': '#btnLibBarcode'}

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                        is_mobile=True, has_touch=True, user_agent=UA, locale='ko-KR')
    page = ctx.new_page()
    page.on('pageerror', lambda e: page_errors.append(str(e)))
    page.on('console', lambda m: console_errors.append(m.text + ' @' + str(m.location)) if m.type == 'error' else None)
    page.on('response', lambda r: bad_responses.append('%d %s' % (r.status, r.url)) if r.status >= 400 else None)
    BUILD = os.environ.get('RT_BUILD', '')
    page.goto(BASE + (('?v=' + BUILD) if BUILD else ''), wait_until='load')
    page.wait_for_selector('#authGate', state='visible', timeout=20000)
    page.fill('#authPass', PW)
    page.click('#authSubmit')
    page.wait_for_function("() => !document.body.classList.contains('auth-locked')", timeout=60000)
    page.wait_for_timeout(1500)
    print('[%s] %s' % (TAG, BASE))

    # ---------- 1) 데이터 ----------
    info = page.evaluate("""() => {
      const B = window.__BOOKS.books, by = Object.fromEntries(B.map(b => [b.id, b]));
      const shelf = B.filter(b => (b.appearances||[]).some(a => (a.category||'').includes('우리집책장')));
      const g = (id) => by[id];
      return {
        count: window.__BOOKS.count, len: B.length,
        dropped: ['b08999','b10462','b10443','b10560'].filter(id => !!by[id]),
        shelfCount: shelf.length,
        b02897: g('b02897'), b10411: g('b10411'), b10458: g('b10458'), b10467: g('b10467'),
        shelfDup: {
          village: shelf.filter(b => b.title.includes('Village in the Snow') && (b.appearances||[]).some(a=>a.category==='우리집책장 영어책')).length,
          candle: shelf.filter(b => b.title.includes('Birthday Candle') && (b.appearances||[]).some(a=>a.category==='우리집책장 영어책')).length,
          park: shelf.filter(b => b.title.includes('At the Park (ORT') && (b.appearances||[]).some(a=>a.category==='우리집책장 영어책')).length,
          숙제: shelf.filter(b => b.title.includes('숙제 해 간 날')).length,
        },
      };
    }""")
    check('도서 11,826권 (count·books 일치)', info['count'] == 11826 and info['len'] == 11826, f"{info['count']} / {info['len']}")
    check('중복으로 삭제한 4개 id 없음', info['dropped'] == [], info['dropped'])
    check('우리집책장 권수 1,594권 (한글 814 + 영어 780)', info['shelfCount'] == 1594, info['shelfCount'])
    m = info['b02897']
    check('b02897 숙제 해 간 날 — 우리집책장 한글책+위클리 3학년 분류 2개',
          m and sorted(a['category'] for a in m['appearances']) == sorted(['위클리 3학년', '우리집책장 한글책']),
          m and [a['category'] for a in m['appearances']])
    check('b02897 읽음 기록 은우 유지', m and m['initialRead'] == {'eunwoo': True, 'jiu': False}, m and m['initialRead'])
    check('b02897 정보 보강 (series·publisher·pages·title #50)',
          m and m.get('series') == '익사이팅북스(EXCITING BOOKS) #50' and m.get('publisher') == '아이세움'
          and m.get('pages') == 92 and '#50' in m['title'] and m.get('cover') == 'covers/02897.webp',
          m and (m.get('series'), m.get('publisher'), m.get('pages'), m.get('cover')))
    for mid, title, cat in [('b10411', 'Stories: Village in the Snow (ORT Oxford Reading Tree Stage 5)', '리더스 베스트'),
                            ('b10458', 'Decode and Develop: The Birthday Candle (ORT Oxford Reading Tree Stage 4)', '리더스 베스트'),
                            ('b10467', 'Patterned Stories: At the Park (ORT Oxford Reading Tree Stage 1+)', '리더스 베스트')]:
        x = info[mid]
        ok = bool(x) and x['title'] == title and sorted(a['category'] for a in x['appearances']) == sorted(['리더스 베스트', '우리집책장 영어책'])
        check(f'{mid} 병합 도서 분류 2개·제목 유지', ok, x and (x['title'], [a['category'] for a in x['appearances']]))
    sd = info['shelfDup']
    check('우리집책장 안 중복 제목 각 1권', sd == {'village': 1, 'candle': 1, 'park': 1, '숙제': 1}, sd)

    # ---------- 2) 설정 → 도서 목록 ----------
    page.click('.tabbar button[data-view="settings"]')
    page.wait_for_timeout(600)
    data_info = page.inner_text('#dataInfo')
    check('설정 도서 목록 — 도서 11,826권 표시', '도서 11,826권' in data_info and '기본 11,826권' in data_info, data_info.replace('\n', ' / '))
    page.screenshot(path=f'{SHOT}/dedup-settings-{TAG}.png')

    # ---------- 3) 검색창 스타일 ----------
    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(700)
    bug = page.evaluate(STYLE_JS, BUG_SEL)
    page.locator('#bugBookSection .bug-search-inner').screenshot(path=f'{SHOT}/searchbar-bug-{TAG}.png')
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(1200)
    lib = page.evaluate(STYLE_JS, LIB_SEL)
    page.locator('#view-library .search-row').screenshot(path=f'{SHOT}/searchbar-lib-{TAG}.png')
    page.screenshot(path=f'{SHOT}/dedup-library-{TAG}.png')

    for label, s in [('책벌레', bug), ('책나무', lib)]:
        i = s['inner']
        check(f'{label} 검색창 알약형 999px', i['borderRadius'] == '999px', i['borderRadius'])
        check(f'{label} 검색창 흰색 배경 #ffffff', i['backgroundColor'] == 'rgb(255, 255, 255)', i['backgroundColor'])
        check(f'{label} 검색창 테두리 1px #ece7de', i['borderTopWidth'] == '1px' and i['borderTopColor'] == 'rgb(236, 231, 222)',
              (i['borderTopWidth'], i['borderTopColor']))
        check(f'{label} 검색창 그림자 0 2px 8px rgba(17,17,17,.06)',
              '0px 2px 8px' in i['boxShadow'] and 'rgba(17, 17, 17, 0.06)' in i['boxShadow'], i['boxShadow'])
        check(f'{label} 검색창 패딩 6px 14px 6px 18px',
              (i['paddingTop'], i['paddingRight'], i['paddingBottom'], i['paddingLeft']) == ('6px', '14px', '6px', '18px'),
              (i['paddingTop'], i['paddingRight'], i['paddingBottom'], i['paddingLeft']))
        check(f'{label} 돋보기 아이콘 진회색 #4a4a4e',
              s['sbtn']['color'] in ('rgb(74, 74, 78)', 'rgb(82, 82, 91)'), s['sbtn']['color'])
        check(f'{label} 바코드 아이콘 진회색 #4a4a4e',
              s['bbtn']['color'] in ('rgb(74, 74, 78)', 'rgb(82, 82, 91)'), s['bbtn']['color'])
        check(f'{label} 아이콘 구분선 1px #e6e1d6',
              s['bbtn']['borderLeftWidth'] == '1px' and s['bbtn']['borderLeftColor'] == 'rgb(230, 225, 214)',
              (s['bbtn']['borderLeftWidth'], s['bbtn']['borderLeftColor']))
        check(f'{label} placeholder 13.5px·#8c8c8c',
              s['placeholder']['fontSize'] == '13.5px' and s['placeholder']['color'] == 'rgb(140, 140, 140)', s['placeholder'])
        check(f'{label} 입력칸 13.5px', s['input']['fontSize'] == '13.5px', s['input']['fontSize'])
    check('책나무 검색줄 sticky 유지', lib['sticky'] and lib['sticky']['position'] == 'sticky', lib['sticky'])
    check('책나무 검색줄 ::before 덮개 유지', lib['before']['content'] not in ('none', 'normal') and lib['before']['background'] == 'rgb(246, 246, 243)', lib['before'])
    VIS = lambda s: ({k: v for k, v in s['inner'].items() if k not in ('position', 'top', 'width', 'height')}, s['input'], {k: v for k, v in s['placeholder'].items() if k != 'text'}, s['sbtn'], s['bbtn'])
    check('두 검색창 스타일 동일(모양·아이콘·입력칸)', VIS(bug) == VIS(lib),
          f"책벌레={VIS(bug)} / 책나무={VIS(lib)}")

    # ---------- 4) 책나무 검색·정보 시트·칩 ----------
    def lib_search(q):
        page.fill('#q', q)
        page.wait_for_timeout(700)
        return page.evaluate("""() => ({
          cards: [...document.querySelectorAll('#bookGrid .book')].map(e => e.innerText.replace(/\\n/g,' | ')),
          groups: [...document.querySelectorAll('#bookGrid .search-group')].map(e => e.innerText.replace(/\\n/g,' ')),
          marks: document.querySelectorAll('#bookGrid .shelf-mark').length,
          count: document.querySelector('#libCount')?.textContent || '',
          html: document.querySelector('#bookGrid').innerText.slice(0, 1200),
        })""")

    r = lib_search('숙제 해 간 날')
    check('책나무 검색 숙제 해 간 날 — 1장만 표시', len(r['cards']) == 1 and '숙제 해 간 날' in r['cards'][0], r['cards'])
    check('통합 검색 — 우리집 책장 그룹 없음, 한글책 그룹에 포함', r['groups'] and not any('우리집 책장' in g for g in r['groups'])
          and any('한글책' in g for g in r['groups']), r['groups'])
    check('통합 검색 카드에 🏠 표시 없음', r['marks'] == 0 and '🏠' not in r['html'], (r['marks'], '🏠' in r['html']))
    page.screenshot(path=f'{SHOT}/dedup-unified-search-{TAG}.png')

    # 도서 정보 시트
    page.click('#bookGrid .book')
    page.wait_for_timeout(700)
    sheet = page.inner_text('#sheet')
    check('도서 정보 시트 — 분류 2개 안내', '3학년 위클리' in sheet and '우리집책장 한글책' in sheet, sheet.replace('\n', ' / ')[:240])
    check('도서 정보 시트 — 은우 읽음 1회', '읽음 1회' in sheet, [l for l in sheet.split('\n') if '읽음' in l][:4])
    check('도서 정보 시트 — 🏠 책장 보유 배지 없음', '우리집 책장 보유' not in sheet and '🏠' not in sheet
          and page.locator('#sheet .bi-shelf').count() == 0 and page.locator('#sheet .shelf-badge').count() == 0,
          ('🏠' in sheet))
    cover_src = page.get_attribute('#sheet img', 'src') if page.locator('#sheet img').count() else ''
    check('도서 정보 시트 — 표지 covers/02897.webp', 'covers/02897.webp' in (cover_src or ''), cover_src)
    page.screenshot(path=f'{SHOT}/dedup-info-sheet-{TAG}.png')
    page.click('#dClose')
    page.wait_for_timeout(300)

    r2 = lib_search('Village in the Snow')
    check('책나무 검색 Village in the Snow — 1장, 시리즈명 제목 유지',
          len(r2['cards']) == 1 and 'Stories: Village in the Snow (ORT Oxford Reading Tree Stage 5)' in r2['cards'][0], r2['cards'])
    check('통합 검색 영어책 그룹에 포함', any('영어책' in g for g in r2['groups']) and not any('우리집 책장' in g for g in r2['groups']), r2['groups'])
    r3 = lib_search('Birthday Candle')
    check('책나무 검색 Birthday Candle — 1장, Decode and Develop 제목',
          len(r3['cards']) == 1 and 'Decode and Develop: The Birthday Candle' in r3['cards'][0], r3['cards'])
    r4 = lib_search('Patterned Stories: At the Park')
    check('책나무 검색 At the Park — 1장', len(r4['cards']) == 1 and 'Patterned Stories: At the Park' in r4['cards'][0], r4['cards'])
    # 다른 책에도 🏠 아이콘 없는지 (검색 결과 전체 확인용)
    page.fill('#q', '')
    page.wait_for_timeout(500)

    # 우리집책장 칩
    def chip_list(lang, chip_text):
        page.click(f'#libLangSwitch button[data-lib-lang="{lang}"]')
        page.wait_for_timeout(500)
        page.evaluate("""(t) => { const c=[...document.querySelectorAll('#catChips .chip, #catChips button')].find(x => x.textContent.includes(t)); if (c) c.click(); }""", chip_text)
        page.wait_for_timeout(700)
        return page.evaluate("""() => ({
          count: document.querySelector('#libCount')?.textContent || '',
          cards: [...document.querySelectorAll('#bookGrid .book')].map(e => e.innerText.replace(/\\n/g,' | ')),
          on: [...document.querySelectorAll('#catChips .chip.on, #catChips button.on')].map(e => e.textContent.trim()),
        })""")

    c_ko = chip_list('ko', '우리집책장 한글책')
    check('우리집책장 한글책 칩 — 814권', '814' in c_ko['count'], c_ko['count'])
    check('우리집책장 한글책 칩에 숙제 해 간 날 1장', sum(1 for c in c_ko['cards'] if '숙제 해 간 날' in c) == 1,
          [c for c in c_ko['cards'] if '숙제 해 간 날' in c])
    page.screenshot(path=f'{SHOT}/dedup-shelf-chip-ko-{TAG}.png')
    c_en = chip_list('en', '우리집책장 영어책')
    check('우리집책장 영어책 칩 — 780권', '780' in c_en['count'], c_en['count'])
    vc = [c for c in c_en['cards'] if 'Village in the Snow' in c]
    # 목록은 120권씩 펼쳐지므로 '더 보기'를 눌러 Village in the Snow가 나올 때까지 찾는다
    for _ in range(10):
        if vc: break
        more = page.locator('#btnMore')
        if not more.is_visible(): break
        more.click(); page.wait_for_timeout(500)
        vc += page.evaluate("() => [...document.querySelectorAll('#bookGrid .book')].map(e => e.innerText.replace(/\\n/g,' | ')).filter(t => t.includes('Village in the Snow'))")
    check('우리집책장 영어책 칩에 Village in the Snow 1장', len(vc) == 1, vc)
    page.screenshot(path=f'{SHOT}/dedup-shelf-chip-en-{TAG}.png')

    # ---------- 5) 읽은책 입력 카드 (책벌레 검색 → 카드) ----------
    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(600)
    page.fill('#bugSearchInput', '숙제 해 간 날')
    page.wait_for_timeout(700)
    items = page.locator('#bugSearchResults .bug-res-item')
    check('책벌레 검색 숙제 해 간 날 — 결과 있음', items.count() >= 1, items.count())
    if items.count():
        items.first.click()
        page.wait_for_timeout(800)
        card = page.inner_text('#bugSearchResults') + '\n' + page.evaluate("() => (document.querySelector('.sd-card') ? document.querySelector('.sd-card').innerText : '')")
        check('읽은책 입력 카드 — 🏠 책장 보유 배지 없음',
              '우리집 책장 보유' not in card and '🏠' not in card
              and page.locator('.sd-shelf').count() == 0 and page.locator('.shelf-badge').count() == 0,
              ('🏠' in card))
        page.screenshot(path=f'{SHOT}/dedup-reading-card-{TAG}.png')
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(600)
    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(600)

    # ---------- 6) 전체 화면에 🏠·보유 배지 없음 ----------
    bad = page.evaluate("""() => ({
      shelfBadge: document.querySelectorAll('.shelf-badge').length,
      shelfMark: document.querySelectorAll('.shelf-mark').length,
      text: (document.body.innerText.match(/🏠|우리집 책장 보유/g) || []).length
    })""")
    check('화면 전체에 .shelf-badge/.shelf-mark/🏠·보유 문구 없음',
          bad['shelfBadge'] == 0 and bad['shelfMark'] == 0 and bad['text'] == 0, bad)

    local_bad = [x for x in bad_responses if x.split(' ', 1)[1].startswith(BASE)]
    print('  (외부 온라인 검색 4xx/5xx %d건: %s)' % (len(bad_responses) - len(local_bad), (bad_responses[:4])))
    check('로컬/자사 4xx·5xx 0', len(local_bad) == 0, local_bad[:5])
    console_app_errors = [e for e in console_errors if 'Failed to load resource' not in e]
    print('  (브라우저 네트워크 콘솔 오류 %d건 / 앱 오류 %d건)' % (len(console_errors) - len(console_app_errors), len(console_app_errors)))
    check('앱 콘솔 오류 0 (외부 온라인 검색 실패 제외)', len(console_app_errors) == 0, console_app_errors[:5])
    check('페이지 예외 0', len(page_errors) == 0, page_errors[:5])

    b.close()

failed = [x for x in results if not x['ok']]
print('\n결과: %d PASS / %d FAIL' % (len(results) - len(failed), len(failed)))
for x in failed:
    print('  FAIL:', x['name'], '—', x['detail'])
sys.exit(1 if failed else 0)
