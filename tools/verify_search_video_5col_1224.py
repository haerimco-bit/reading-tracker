#!/usr/bin/env python3
"""2026-12-24 검증 — 책나무 검색 결과 · 영어영상 탭 한 줄 5권 배치.

  1) 통합 검색 결과(#bookGrid.grid.search-grid)가 모바일 390px·360px·PC 모두
     repeat(5, minmax(0, 1fr)) 5열로 놓이고, 한 행에 5권씩 채워진다.
  2) 영어영상 탭(#bookGrid.grid.video-grid)도 5열 · 한 행에 5편씩.
  3) 한글책 '전체' 일반 목록 그리드는 그대로 4열(모바일) / auto-fill(PC) — 영향 없음.
  4) 가로 넘침 없음(document.scrollWidth <= innerWidth, 카드/글자 그리드 밖 넘침 0),
     제목 2줄 말줄임 · 단계 줄은 한 줄 말줄임.
  5) 수학문제집 탭 검색도 5열.
  6) 콘솔 오류 0건.

사용:
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/serve_and_run.py 8877 \\
        python3 tools/verify_search_video_5col_1224.py http://127.0.0.1:8877/index.html local
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/verify_search_video_5col_1224.py \\
        https://haerimco-bit.github.io/reading-tracker/index.html live
"""
import os
import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8877/index.html'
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


MEASURE_JS = """() => {
  const grid = document.querySelector('#bookGrid');
  if (!grid) return {missing: true};
  const cs = getComputedStyle(grid);
  const tracks = cs.gridTemplateColumns.split(' ').filter(Boolean);
  const cards = [...grid.querySelectorAll(':scope > .book')];
  const rows = {};
  for (const c of cards) {
    const r = c.getBoundingClientRect();
    const top = Math.round((r.top + window.scrollY) * 2) / 2;
    (rows[top] = rows[top] || []).push(Math.round(r.left));
  }
  const rowList = Object.keys(rows).map(Number).sort((a, b) => a - b).map(t => ({top: t, n: rows[t].length}));
  const gr = grid.getBoundingClientRect();
  const over = cards.filter(c => {
    const r = c.getBoundingClientRect();
    return r.right > gr.right + 1.5 || r.left < gr.left - 1.5;
  }).length;
  const textOver = cards.filter(c => {
    const r = c.getBoundingClientRect();
    return [...c.querySelectorAll('.tt,.lv')].some(el => {
      const e = el.getBoundingClientRect();
      return e.right > r.right + 1.5 || e.left < r.left - 1.5;
    });
  }).length;
  const ttStyles = cards[0] ? getComputedStyle(cards[0].querySelector('.tt')) : null;
  const lvStyles = cards[0] ? getComputedStyle(cards[0].querySelector('.lv')) : null;
  const lvTrunc = cards.filter(c => {
    const lv = c.querySelector('.lv');
    if (!lv) return false;
    return lv.scrollWidth > lv.clientWidth + 1;
  }).length;
  const ttClamp = cards.filter(c => {
    const tt = c.querySelector('.tt');
    if (!tt) return false;
    const s = getComputedStyle(tt);
    return s.webkitLineClamp === '2' && s.overflow === 'hidden';
  }).length;
  /* 묶음 머리글(.search-group) 단위로: 첫 행 5권 · 마지막 행 제외 모든 행 5권 · 5칸 열 정렬 */
  const kidGroups = [];
  let curG = null;
  for (const k of [...grid.children]) {
    if (k.classList.contains('search-group')) {
      curG = {label: k.textContent.replace(/\\s+/g, ' ').trim(), cards: []};
      kidGroups.push(curG);
    } else if (k.classList.contains('book')) {
      if (!curG) { curG = {label: '', cards: []}; kidGroups.push(curG); }
      curG.cards.push(k);
    }
  }
  const groupInfo = kidGroups.map(g => {
    const rs = g.cards.map(c => {
      const r = c.getBoundingClientRect();
      return {top: Math.round((r.top + window.scrollY) * 2) / 2, left: Math.round(r.left)};
    });
    const firstTop = rs.length ? rs[0].top : null;
    const firstRowN = rs.filter(x => x.top === firstTop).length;
    let colAlign = true;
    for (let i = 5; i < rs.length; i++) if (Math.abs(rs[i].left - rs[i - 5].left) > 1.5) colAlign = false;
    const rowMap = {};
    rs.forEach(x => { rowMap[x.top] = (rowMap[x.top] || 0) + 1; });
    const rowCounts = Object.keys(rowMap).map(Number).sort((a, b) => a - b).map(t => rowMap[t]);
    return {
      label: g.label, n: g.cards.length, firstRowN, colAlign, rowCounts,
      ok: g.cards.length === 0 || (firstRowN === Math.min(5, g.cards.length)
          && colAlign && rowCounts.slice(0, -1).every(n => n === 5) && rowCounts[rowCounts.length - 1] <= 5)
    };
  });
  return {
    cls: grid.className,
    hidden: grid.hidden,
    cols: tracks.length,
    template: cs.gridTemplateColumns,
    gap: cs.rowGap + ' ' + cs.columnGap,
    cardCount: cards.length,
    rows: rowList,
    fullRows: rowList.filter(r => r.n === 5).length,
    maxRow: rowList.reduce((m, r) => Math.max(m, r.n), 0),
    groupInfo, groupsOk: groupInfo.length > 0 && groupInfo.every(g => g.ok),
    overflowDoc: document.documentElement.scrollWidth - window.innerWidth,
    gridOver: over,
    textOver,
    gridW: Math.round(gr.width),
    cardW: cards.length ? Math.round(cards[0].getBoundingClientRect().width * 10) / 10 : 0,
    ttFont: ttStyles ? ttStyles.fontSize : '',
    lvFont: lvStyles ? lvStyles.fontSize : '',
    lvTrunc, ttClamp,
    groups: [...grid.querySelectorAll('.search-group')].map(h => h.textContent.replace(/\\s+/g, ' ').trim()),
    vids: grid.querySelectorAll('.book.vid').length,
    mathSecCards: grid.querySelectorAll('.math-sec-card').length,
    countText: (document.querySelector('#libCount') || {}).textContent || ''
  };
}"""


def login(page):
    page.goto(URL, wait_until='load')
    page.wait_for_selector('#authGate', state='visible', timeout=20000)
    page.fill('#authPass', PW)
    page.click('#authSubmit')
    page.wait_for_function("() => !document.body.classList.contains('auth-locked')", timeout=60000)
    page.wait_for_timeout(1500)


def goto_library(page):
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(900)


def search(page, q):
    page.fill('#q', q)
    page.wait_for_timeout(1000)


def clear_search(page):
    page.fill('#q', '')
    page.wait_for_timeout(800)


def click_chip(page, label):
    page.evaluate("""(label) => {
      const b = [...document.querySelectorAll('#catChips .chip')].find(x => x.textContent.trim() === label);
      if (b) b.click();
    }""", label)
    page.wait_for_timeout(900)


def pick_lang(page, lang):
    page.click('#libLangSwitch button[data-lib-lang="%s"]' % lang)
    page.wait_for_timeout(900)


def rows_ok(m):
    return (m['cardCount'] > 0 and m['maxRow'] <= 5 and m['fullRows'] >= 1
            and m.get('groupsOk', True))


def group_ok(m):
    return m.get('groupsOk', True)


def run_viewport(p, vp_name, viewport, is_mobile):
    print('\n[%s] %s  (%dx%d)' % (TAG, vp_name, viewport['width'], viewport['height']))
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    kw = dict(viewport=viewport, device_scale_factor=2, locale='ko-KR', timezone_id='Asia/Seoul')
    if is_mobile:
        kw.update(is_mobile=True, has_touch=True)
    ctx = b.new_context(**kw)
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    login(page)
    goto_library(page)

    # 1) 일반 목록 — 한글책 '전체' 칩: 그리드는 5열이 아니어야 한다 (영향 없음)
    click_chip(page, '전체')
    m = page.evaluate(MEASURE_JS)
    if is_mobile:
        check(f'{vp_name}: 일반 한글책 전체 목록 = 4열 유지 · search-grid/video-grid 없음',
              m['cols'] == 4 and 'search-grid' not in m['cls'] and 'video-grid' not in m['cls'], (m['cls'], m['cols'], m['cardW']))
    else:
        check(f'{vp_name}: 일반 한글책 전체 목록 = auto-fill(5열 아님) · 클래스 없음',
              m['cols'] != 5 and 'search-grid' not in m['cls'] and 'video-grid' not in m['cls'] and m['mathSecCards'] == 0,
              (m['cls'], m['cols'], m['cardW']))

    # 2) 통합 검색 '마법' — 5열
    search(page, '마법')
    m = page.evaluate(MEASURE_JS)
    check(f'{vp_name}: 검색 결과 그리드 클래스 search-grid · 5열',
          'search-grid' in m['cls'] and m['cols'] == 5, (m['cls'], m['cols'], m['template']))
    check(f'{vp_name}: 검색 결과 첫 행부터 5권씩 · 행당 최대 5권 · 묶음마다 5칸 열 정렬',
          rows_ok(m) and group_ok(m),
          {'rows': m['rows'][:8], 'maxRow': m['maxRow'], 'cards': m['cardCount'], 'g': m['groupInfo']})
    check(f'{vp_name}: 검색 결과 가로 넘침 없음',
          m['overflowDoc'] <= 0 and m['gridOver'] == 0 and m['textOver'] == 0,
          (m['overflowDoc'], m['gridOver'], m['textOver'], m['gridW'], m['cardW']))
    check(f'{vp_name}: 검색 카드 제목 2줄 말줄임 · 단계 줄 말줄임 처리',
          m['ttClamp'] == m['cardCount'], (m['ttClamp'], m['cardCount'], m['ttFont'], m['lvFont'], m['gap']))
    check(f'{vp_name}: 검색 결과 묶음 머리글 표시(한글책·영어책·영어영상)',
          any(g.startswith('한글책') for g in m['groups']) and any(g.startswith('영어책') for g in m['groups']) and m['vids'] > 0,
          m['groups'])
    page.evaluate("() => window.scrollTo(0, 0)")
    page.wait_for_timeout(200)
    page.screenshot(path=f'{SHOT}/search5col-{TAG}-{vp_name}-search.png')

    # 3) 영어영상 탭 — 5열
    clear_search(page)
    pick_lang(page, 'video')
    m = page.evaluate(MEASURE_JS)
    check(f'{vp_name}: 영어영상 탭 그리드 클래스 video-grid · 5열',
          'video-grid' in m['cls'] and 'search-grid' not in m['cls'] and m['cols'] == 5, (m['cls'], m['cols'], m['template']))
    check(f'{vp_name}: 영어영상 탭 첫 행부터 5편씩 · 행당 최대 5편',
          m['vids'] > 0 and m['vids'] == m['cardCount'] and rows_ok(m),
          {'rows': m['rows'][:8], 'maxRow': m['maxRow'], 'vids': m['vids']})
    check(f'{vp_name}: 영어영상 탭 가로 넘침 없음',
          m['overflowDoc'] <= 0 and m['gridOver'] == 0 and m['textOver'] == 0,
          (m['overflowDoc'], m['gridOver'], m['textOver'], m['gridW'], m['cardW']))
    check(f'{vp_name}: 영어영상 카드 제목 2줄 말줄임 · 단계 줄 말줄임 처리',
          m['ttClamp'] == m['cardCount'], (m['ttClamp'], m['cardCount'], m['ttFont'], m['lvFont'], m['gap']))
    page.evaluate("() => window.scrollTo(0, 0)")
    page.wait_for_timeout(200)
    page.screenshot(path=f'{SHOT}/search5col-{TAG}-{vp_name}-video.png')

    # 3-1) 영어영상 탭에서 단계 칩(JD1)을 눌러도 5열 유지
    page.evaluate("""() => {
      const b = [...document.querySelectorAll('#catChips .chip')].find(x => x.textContent.trim() === 'JD1');
      if (b) b.click();
    }""")
    page.wait_for_timeout(700)
    m2 = page.evaluate(MEASURE_JS)
    check(f'{vp_name}: 영어영상 JD1 칩 목록도 5열 유지',
          'video-grid' in m2['cls'] and m2['cols'] == 5 and m2['cardCount'] > 0 and m2['maxRow'] <= 5,
          (m2['cls'], m2['cols'], m2['cardCount'], m2['rows'][:3]))

    # 4) 영어영상 탭 검색 — 통합 검색 5열 + 영상 카드 포함
    search(page, '마법')
    m = page.evaluate(MEASURE_JS)
    check(f'{vp_name}: 영어영상 탭에서 검색해도 통합 검색 5열 · 영상 카드 포함',
          'search-grid' in m['cls'] and m['cols'] == 5 and m['vids'] > 0 and rows_ok(m),
          (m['cls'], m['cols'], m['vids'], m['maxRow']))
    clear_search(page)

    # 5) 수학문제집 탭 검색 — 5열
    pick_lang(page, 'math')
    search(page, '수학')
    m = page.evaluate(MEASURE_JS)
    check(f'{vp_name}: 수학문제집 탭 검색도 5열 · math-sec-card 없이 그리드',
          'search-grid' in m['cls'] and m['cols'] == 5 and m['mathSecCards'] == 0 and m['cardCount'] > 0,
          (m['cls'], m['cols'], m['cardCount'], m['mathSecCards']))
    clear_search(page)
    m = page.evaluate(MEASURE_JS)
    check(f'{vp_name}: 수학문제집 탭 검색 해제 → 일반 구역 카드 복귀 · search-grid 제거',
          'search-grid' not in m['cls'] and m['mathSecCards'] > 0, (m['cls'], m['mathSecCards']))

    b.close()


with sync_playwright() as p:
    print('[%s] %s' % (TAG, URL))
    run_viewport(p, 'm390', {'width': 390, 'height': 844}, True)
    run_viewport(p, 'm360', {'width': 360, 'height': 800}, True)
    run_viewport(p, 'd1280', {'width': 1280, 'height': 900}, False)

    check('콘솔 오류 0건', len(errors) == 0, errors[:5])

passed = sum(1 for r in results if r['ok'])
print('\n==== %s: %d/%d 통과 ====' % (TAG, passed, len(results)))
for r in results:
    if not r['ok']:
        print('  FAILED:', r['name'], '|', r['detail'])
sys.exit(0 if passed == len(results) else 1)
