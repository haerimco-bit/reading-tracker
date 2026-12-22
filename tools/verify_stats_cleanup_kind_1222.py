#!/usr/bin/env python3
"""2026-12-22 검증 — 통계 > 책 통계 정리 + 종류별 보기 세로 '계' 열을 맨 끝으로.
  1) 쪽수 통계: 상단 요약 4칸(총 읽은 쪽수 ~ 오늘 쪽수 · 영어책/한글책 칩 · 쪽수 안내)과
     '연도별 읽은 쪽수' 카드를 제거 — 월별 읽은 쪽수부터 바로 보인다.
     (권수 통계의 상단 요약 카드도 함께 제거 — 연도별 읽은 책부터 바로 보인다.)
  2) 종류별 보기 표: 단계 | 종류… | 계  (세로 '계' 열이 맨 오른쪽 끝)
  3) 월별 읽은 쪽수 · 단계별 보기 · 종류별 보기 · 집중듣기/흘려듣기 탭이 그대로 동작한다.

사용:
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/serve_and_run.py 8850 \
        python3 tools/verify_stats_cleanup_kind_1222.py http://127.0.0.1:8850/index.html local
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/verify_stats_cleanup_kind_1222.py \
        https://haerimco-bit.github.io/reading-tracker/index.html live
"""
import os
import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8850/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'local'
SHOT = '/workspace/reading-tracker-screenshots'
os.makedirs(SHOT, exist_ok=True)
PW = os.environ.get('NUJYUNE_LIBRARY_PASSWORD', '')
if not PW:
    sys.exit('NUJYUNE_LIBRARY_PASSWORD 가 비어 있습니다')
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

EN_KINDS = ['그림책', '그림책같은리더스', '리더스', '챕터북', '지식책', '소설', '기타']
KO_KINDS = ['그림책', '문학', '지식책', '기타']
REMOVED_IDS = ['pageKpis', 'pageSummary', 'pageNote', 'chartPageYear', 'pageYearNote', 'kpis']
REMOVED_TEXT = ['총 읽은 쪽수', '올해 쪽수', '이번 달 쪽수', '오늘 쪽수', '연도별 읽은 쪽수', '쪽수가 기록된 책', '쪽수 미기록은 0쪽']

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
    page.click('.tabbar button[data-view="stats"]')
    page.wait_for_timeout(900)


BOOK_JS = """() => {
  const vis = el => !!(el && el.offsetParent !== null);
  const titles = sel => [...document.querySelectorAll(sel + ' > .card > .card-head > .card-title, ' + sel + ' > .card > .card-title')].map(e => e.textContent.trim());
  const sec = document.querySelector('#statBooksSection');
  return {
    unit: (document.querySelector('#statUnitSwitch button.on') || {}).textContent || '',
    pagesHidden: document.querySelector('#statPagesUnit').hidden,
    booksHidden: document.querySelector('#statBooksUnit').hidden,
    listenHidden: document.querySelector('#statListenUnit').hidden,
    anaHidden: document.querySelector('#statAnalysis').hidden,
    removedPresent: """ + str(REMOVED_IDS) + """.filter(id => document.getElementById(id)),
    kpiVisible: [...document.querySelectorAll('#statBooksSection .kpis')].filter(vis).length,
    pageCardTitles: titles('#statPagesUnit'),
    bookCardTitles: titles('#statBooksUnit'),
    pageMonthBars: document.querySelectorAll('#chartPageMonth .bar').length,
    pageMonthFilled: [...document.querySelectorAll('#chartPageMonth .bar .n')].filter(n => n.textContent.trim()).length,
    monthBars: document.querySelectorAll('#chartMonth .bar').length,
    matrixTitle: (document.querySelector('#statMatrixTitle') || {}).textContent || '',
    kindTitle: (document.querySelector('#statKindTitle') || {}).textContent || '',
    matrixTable: !!document.querySelector('#statMatrixWrap table.stat-matrix'),
    kindTable: !!document.querySelector('#statKindTableWrap table.stat-kind-table'),
    bodyText: sec ? sec.innerText : '',
    overflow: document.documentElement.scrollWidth > 391,
    unitSwitchHidden: document.querySelector('#statUnitSwitch').hidden,
    listenKpiVisible: [...document.querySelectorAll('#statListenUnit .kpis')].filter(vis).length,
    listenTitle: (document.querySelector('#listenYearTitle') || {}).textContent || '',
    listenYearBars: document.querySelectorAll('#chartListenYear .bar').length,
    pagePeriodTitle: (document.querySelector('#pagePeriodTitle') || {}).textContent || ''
  };
}"""

KIND_JS = """() => {
  const t = document.querySelector('#statKindTableWrap table.stat-kind-table');
  const tabs = [...document.querySelectorAll('#statKindTabs button')].map(b => ({p: b.dataset.per, t: b.textContent.trim(), on: b.classList.contains('on')}));
  if (!t) return {none: true, tabs};
  const head = [...t.querySelectorAll('thead th')];
  const num = s => { const m = String(s).replace(/,/g, '').match(/^-?\\d+$/); return m ? +m : 0; };
  const rows = [...t.querySelectorAll('tbody tr')].map(tr => {
    const th = tr.querySelector('th').textContent.trim();
    const tds = [...tr.querySelectorAll('td')];
    return {stage: th, cells: tds.map(td => (td.querySelector('b') ? td.querySelector('b').textContent.trim() : td.textContent.trim())),
            pcts: tds.map(td => (td.querySelector('i') ? td.querySelector('i').textContent.trim() : ''))};
  });
  const footTh = (t.querySelector('tfoot th') || {}).textContent || '';
  const foot = [...t.querySelectorAll('tfoot td')].map(td => ({v: (td.querySelector('b') || td).textContent.trim(), p: (td.querySelector('i') || {}).textContent || ''}));
  const rects = head.map(h => Math.round(h.getBoundingClientRect().left));
  const hi = rects.indexOf(Math.max(...rects));
  return {
    head: head.map(h => h.textContent.trim()),
    headRightmost: hi === head.length - 1 ? head[head.length - 1].textContent.trim() : head[hi].textContent.trim(),
    rows, footTh, foot, tabs,
    scroller: (() => { const sc = t.parentElement; return {sw: sc.scrollWidth, cw: sc.clientWidth}; })(),
    title: (document.querySelector('#statKindTitle') || {}).textContent || '',
    barHidden: document.querySelector('#statKindBar').hidden,
    legend: document.querySelectorAll('#statKindLegend .kl-item').length,
    tableCount: document.querySelectorAll('#statKindTableWrap table').length
  };
}"""


def kind_checks(tag, k, kinds_order, unit_word):
    exp_last = '계(' + unit_word + ')'
    head = k.get('head') or []
    check(f'{tag}: 머리행 첫 칸 = 단계 · 맨 끝 칸 = {exp_last}', head[:1] == ['단계'] and head[-1:] == [exp_last], head)
    mids = head[1:-1]
    check(f'{tag}: 종류 열 순서 유지 · 가운데에 계 없음', mids and all(m in kinds_order for m in mids) and [kinds_order.index(m) for m in mids] == sorted(kinds_order.index(m) for m in mids), mids)
    check(f'{tag}: 계 열이 화면 배치상 가장 오른쪽', k.get('headRightmost') == exp_last, (k.get('headRightmost'), head))
    check(f'{tag}: 종류 열이 둘 이상', len(mids) >= 2, mids)
    ok_rows, bad = True, []
    for r in k['rows']:
        cells = r['cells']
        if len(cells) != len(head) - 1:
            ok_rows = False; bad.append((r['stage'], len(cells), len(head) - 1)); continue
        sm = sum(int(c.replace(',', '')) for c in cells[:-1] if c not in ('-', ''))
        if sm != int(cells[-1].replace(',', '')):
            ok_rows = False; bad.append((r['stage'], cells))
    check(f'{tag}: 각 단계 행 — 맨 끝 계 = 종류 합계', ok_rows and len(k['rows']) > 0, bad[:2] or len(k['rows']))
    foot = k['foot']
    ok_foot = False
    if foot and len(foot) == len(head) - 1:
        sm = sum(int(c['v'].replace(',', '')) for c in foot[:-1] if c['v'] not in ('-', ''))
        ok_foot = sm == int(foot[-1]['v'].replace(',', '')) and foot[-1]['p'] == '100%'
    check(f'{tag}: 계 행 — 맨 끝 총계 = 종류별 합계 합 · 100%', ok_foot and k['footTh'] == '계', (k['footTh'], foot))
    return ok_foot


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='ko-KR')
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    print('[%s] %s' % (TAG, URL))
    login(page)

    # ================= 1) 책 통계 · 쪽수 · 영어책 (기본) =================
    st = page.evaluate(BOOK_JS)
    check("기본 단위 = 쪽수 · 책 통계 화면 표시", st['unit'] == '쪽수' and (not st['pagesHidden']) and st['booksHidden'] and st['listenHidden'], (st['unit'], st['pagesHidden'], st['booksHidden']))
    check('제거된 요소 없음 (#pageKpis·#pageSummary·#pageNote·#chartPageYear·#pageYearNote·#kpis)', st['removedPresent'] == [], st['removedPresent'])
    check('제거 문구 화면에 없음 (총 읽은 쪽수·올해/이번 달/오늘 쪽수·연도별 읽은 쪽수·쪽수 안내·칩)',
          all(t not in st['bodyText'] for t in REMOVED_TEXT), [t for t in REMOVED_TEXT if t in st['bodyText']])
    check('책 통계 화면에 요약 KPI 카드 없음', st['kpiVisible'] == 0, st['kpiVisible'])
    check('쪽수 통계 첫 카드 = 월별 읽은 쪽수 (바로 위에서부터)', st['pageCardTitles'][:1] == ['월별 읽은 쪽수'] and st['pageMonthBars'] == 12 and st['pageMonthFilled'] > 0,
          (st['pageCardTitles'], st['pageMonthBars'], st['pageMonthFilled']))
    check('쪽수 통계 카드 = 월별 읽은 쪽수 · 선택한 기간의 책 (연도별 카드 없음)', st['pageCardTitles'] == ['월별 읽은 쪽수', '선택한 기간의 책'], st['pageCardTitles'])
    check('단계별 보기 · 종류별 보기 유지 (영어책)', (not st['anaHidden']) and st['matrixTitle'] == '영어책 단계별 보기' and st['kindTitle'] == '영어책 종류별 보기' and st['matrixTable'] and st['kindTable'],
          (st['matrixTitle'], st['kindTitle'], st['matrixTable'], st['kindTable']))
    # 월별 막대 카드가 단계별 보기 카드보다 위에 있는지 (화면 순서)
    tops = page.evaluate("""() => {
      const m = document.querySelector('#chartPageMonth').closest('.card').getBoundingClientRect().top;
      const a = document.querySelector('#statMatrixCard').getBoundingClientRect().top;
      const k = document.querySelector('#statKindCard').getBoundingClientRect().top;
      const sw = document.querySelector('#statCatSwitch').getBoundingClientRect().top;
      return {m: Math.round(m), a: Math.round(a), k: Math.round(k), sw: Math.round(sw), y: Math.round(window.scrollY)};
    }""")
    check('화면 순서: 카테고리 탭 → 월별 읽은 쪽수 → 단계별 보기 → 종류별 보기', tops['sw'] < tops['m'] < tops['a'] < tops['k'] and (tops['m'] - tops['sw']) < 220,
          tops)
    page.screenshot(path=f'{SHOT}/stats-cleanup-{TAG}-01-book-stats-pages.png')

    # 월별 막대 클릭 → 선택한 기간의 책 갱신
    clicked = page.evaluate("""() => {
      const bars = [...document.querySelectorAll('#chartPageMonth .bar')];
      const b = bars.find(x => x.querySelector('.n') && x.querySelector('.n').textContent.trim());
      if (!b) return null;
      b.click();
      return b.querySelector('.l').textContent.trim();
    }""")
    page.wait_for_timeout(500)
    st2 = page.evaluate(BOOK_JS)
    check('월별 읽은 쪽수 막대 클릭 → 선택한 기간의 책 즉시 갱신', clicked and clicked in st2['pagePeriodTitle'] and '권' in st2['pagePeriodTitle'], (clicked, st2['pagePeriodTitle']))

    # ================= 2) 종류별 보기 표 — 영어책 · 쪽수 =================
    page.click('#statKindTabs button[data-per="all"]')
    page.wait_for_timeout(500)
    k = page.evaluate(KIND_JS)
    check('종류별 보기 · 전체 탭 활성 · 표 하나', next(x for x in k['tabs'] if x['on'])['t'] == '전체' and k['tableCount'] == 1, k['tabs'])
    kind_checks('영어책 종류별(쪽수)', k, EN_KINDS, '쪽')
    check('영어책 종류별(쪽수) — 범례·분포 막대 표시', (not k['barHidden']) and k['legend'] >= 2, (k['barHidden'], k['legend']))
    # 표를 오른쪽 끝까지 밀어 '계' 열이 보이게 하고 촬영
    page.evaluate("""() => {
      const sc = document.querySelector('#statKindTableWrap table.stat-kind-table').parentElement;
      sc.scrollLeft = sc.scrollWidth;
      document.querySelector('#statKindCard').scrollIntoView({block: 'start'});
      window.scrollBy(0, -70);
    }""")
    page.wait_for_timeout(350)
    page.screenshot(path=f'{SHOT}/stats-cleanup-{TAG}-02-kind-table-english.png')
    check('390px 표 가로 스크롤 가능 (붙는 단계 열 + 계 끝 열)', k['scroller']['sw'] > k['scroller']['cw'], k['scroller'])

    # 기간 탭 12월 클릭 → 다시 그려도 계가 맨 끝
    page.click('#statKindTabs button[data-per="12"]')
    page.wait_for_timeout(400)
    k12 = page.evaluate(KIND_JS)
    check('12월 탭 전환 후에도 머리행 맨 끝 = 계(쪽)', (k12.get('head') or [None])[-1] == '계(쪽)' and next(x for x in k12['tabs'] if x['on'])['t'] == '12월', k12.get('head'))

    # ================= 3) 한글책 · 쪽수 =================
    page.click('#statCatSwitch button[data-cat="korean"]')
    page.wait_for_timeout(600)
    stk = page.evaluate(BOOK_JS)
    check('한글책 · 쪽수 — 요약 카드 없음 · 첫 카드 = 월별 읽은 쪽수', stk['removedPresent'] == [] and stk['kpiVisible'] == 0 and stk['pageCardTitles'][:1] == ['월별 읽은 쪽수'] and stk['pageMonthBars'] == 12,
          (stk['removedPresent'], stk['kpiVisible'], stk['pageCardTitles']))
    check('한글책 — 단계별 보기 · 종류별 보기 유지', (not stk['anaHidden']) and stk['matrixTitle'] == '한글책 단계별 보기' and stk['kindTitle'] == '한글책 종류별 보기', (stk['matrixTitle'], stk['kindTitle']))
    page.click('#statKindTabs button[data-per="all"]')
    page.wait_for_timeout(450)
    kk = page.evaluate(KIND_JS)
    kind_checks('한글책 종류별(쪽수)', kk, KO_KINDS, '쪽')

    # ================= 4) 권수 단위 =================
    page.click('#statCatSwitch button[data-cat="english"]')
    page.wait_for_timeout(400)
    page.click('#statUnitSwitch button[data-unit="books"]')
    page.wait_for_timeout(600)
    stb = page.evaluate(BOOK_JS)
    check('권수 전환 — 상단 요약 KPI 없음 · 첫 카드 = 연도별 읽은 책', stb['unit'] == '권수' and stb['removedPresent'] == [] and stb['kpiVisible'] == 0 and stb['bookCardTitles'][:1] == ['연도별 읽은 책'],
          (stb['unit'], stb['removedPresent'], stb['kpiVisible'], stb['bookCardTitles']))
    check('권수 통계 카드 순서 = 연도별 · 월별 · 주별 · 단계별 · 선택한 기간의 책', stb['bookCardTitles'] == ['연도별 읽은 책', '월별 읽은 책', '주별 읽은 책 (최근 12주)', '단계별 읽은 책', '선택한 기간의 책'], stb['bookCardTitles'])
    check('권수 영어책 — 단계별 보기 · 종류별 보기 유지', (not stb['anaHidden']) and stb['matrixTitle'] == '영어책 단계별 보기' and stb['kindTitle'] == '영어책 종류별 보기', (stb['matrixTitle'], stb['kindTitle']))
    page.click('#statKindTabs button[data-per="all"]')
    page.wait_for_timeout(450)
    kb = page.evaluate(KIND_JS)
    kind_checks('영어책 종류별(권수)', kb, EN_KINDS, '권')
    page.click('#statCatSwitch button[data-cat="korean"]')
    page.wait_for_timeout(500)
    stbk = page.evaluate(BOOK_JS)
    check('권수 한글책 — 요약 없음 · 첫 카드 = 연도별 읽은 책', stbk['removedPresent'] == [] and stbk['kpiVisible'] == 0 and stbk['bookCardTitles'][:1] == ['연도별 읽은 책'], (stbk['bookCardTitles'], stbk['kpiVisible']))
    page.click('#statKindTabs button[data-per="all"]')
    page.wait_for_timeout(400)
    kkb = page.evaluate(KIND_JS)
    kind_checks('한글책 종류별(권수)', kkb, KO_KINDS, '권')

    # ================= 5) 집중듣기 · 흘려듣기 =================
    for cat, label in [('listen', '집중듣기'), ('stream', '흘려듣기')]:
        page.click('#statCatSwitch button[data-cat="%s"]' % cat)
        page.wait_for_timeout(550)
        sl = page.evaluate(BOOK_JS)
        check(f'{label} 탭 정상 — 통계 영역 표시 · 단위 탭/분석 영역 숨김 · 연도별 {label} 시간 카드 유지',
              (not sl['listenHidden']) and sl['pagesHidden'] and sl['booksHidden'] and sl['anaHidden'] and sl['unitSwitchHidden'] and sl['listenTitle'].startswith('연도별 ' + label + ' 시간'),
              (sl['listenHidden'], sl['pagesHidden'], sl['anaHidden'], sl['unitSwitchHidden'], sl['listenTitle']))
        check(f'{label} 탭 — 요약 카드·연도별 차트 정상 표시(기존 그대로)', sl['listenKpiVisible'] == 1 and sl['listenYearBars'] >= 0, (sl['listenKpiVisible'], sl['listenYearBars']))

    # 영어책 · 쪽수로 되돌림
    page.click('#statCatSwitch button[data-cat="english"]')
    page.wait_for_timeout(300)
    page.click('#statUnitSwitch button[data-unit="pages"]')
    page.wait_for_timeout(500)
    stf = page.evaluate(BOOK_JS)
    check('다시 영어책 · 쪽수 기본 화면 정상', stf['unit'] == '쪽수' and (not stf['pagesHidden']) and stf['pageCardTitles'][:1] == ['월별 읽은 쪽수'], (stf['unit'], stf['pageCardTitles']))
    check('페이지 가로 넘침 없음 (390px)', not stf['overflow'], stf['overflow'])
    check('콘솔 오류 0', len(errors) == 0, errors[:3])
    b.close()

ok = sum(1 for r in results if r['ok'])
print('[%s] %d/%d PASS' % (TAG, ok, len(results)))
if ok != len(results):
    sys.exit(1)
