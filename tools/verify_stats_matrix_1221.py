#!/usr/bin/env python3
"""2026-12-21 검증 — 통계 탭 '단계별 보기'(월×단계 표) · '종류별 보기'(단계×종류 분석표 + 가로 분포 막대)

사용:
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/serve_and_run.py 8841 \
        python3 tools/verify_stats_matrix_1221.py http://127.0.0.1:8841/index.html local
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/verify_stats_matrix_1221.py \
        https://haerimco-bit.github.io/reading-tracker/index.html live
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8841/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'local'
SHOT = '/workspace/reading-tracker-screenshots'
os.makedirs(SHOT, exist_ok=True)
PW = os.environ.get('NUJYUNE_LIBRARY_PASSWORD', '')
if not PW:
    sys.exit('NUJYUNE_LIBRARY_PASSWORD 가 비어 있습니다')
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

# ---------- 테스트용 읽은 기록 (books.json 의 실제 책으로 고정) ----------
EN_READER, EN_PIC, EN_CHAP, EN_KNOW, EN_GLR = 'b09822', 'b05991', 'b09803', 'b06282', 'b06388'
KO_MUN, KO_PIC, KO_SCI, KO_UND = 'b10838', 'b01398', 'b02762', 'b09374'
# EN_PIC 쪽수 = 100 (seed 기록은 책 전체 쪽수로 계산됨)
READS = [
    # 은우 · 영어책
    {'rid': 'r1', 'bid': EN_READER, 'who': 'eunwoo', 'date': '2026-03-10', 'startPage': '1', 'endPage': '10', 'ts': 1},
    {'rid': 'r2', 'bid': EN_PIC, 'who': 'eunwoo', 'date': '2026-03-20', 'startPage': '1', 'endPage': '20', 'ts': 2},
    {'rid': 'r3', 'bid': EN_CHAP, 'who': 'eunwoo', 'date': '2026-03-22', 'startPage': '1', 'endPage': '34', 'ts': 3},
    {'rid': 'r4', 'bid': EN_KNOW, 'who': 'eunwoo', 'date': '2026-01-15', 'startPage': '1', 'endPage': '16', 'ts': 4},
    {'rid': 'r6', 'bid': EN_READER, 'who': 'eunwoo', 'date': '2026-05-02', 'startPage': '11', 'endPage': '20', 'ts': 6},
    {'rid': 'r7', 'bid': EN_CHAP, 'who': 'eunwoo', 'date': '2025-11-11', 'startPage': '1', 'endPage': '10', 'ts': 7},
    {'rid': 'r8', 'bid': EN_PIC, 'who': 'eunwoo', 'date': None, 'rating': 0, 'memo': '', 'ts': 0, 'seed': True},
    # 지우 · 영어책
    {'rid': 'r5', 'bid': EN_GLR, 'who': 'jiu', 'date': '2026-12-05', 'startPage': '1', 'endPage': '12', 'ts': 5},
    # 은우 · 한글책
    {'rid': 'r9', 'bid': KO_MUN, 'who': 'eunwoo', 'date': '2026-03-15', 'startPage': '1', 'endPage': '25', 'ts': 9},
    {'rid': 'r10', 'bid': KO_PIC, 'who': 'eunwoo', 'date': '2026-03-18', 'startPage': '1', 'endPage': '10', 'ts': 10},
    {'rid': 'r11', 'bid': KO_SCI, 'who': 'eunwoo', 'date': '2026-01-20', 'startPage': '1', 'endPage': '40', 'ts': 11},
    {'rid': 'r12', 'bid': KO_UND, 'who': 'eunwoo', 'date': '2026-03-25', 'startPage': '1', 'endPage': '5', 'ts': 12},
]
STATE = {
    'v': 1, 'seeded': True, 'reads': READS, 'custom': [], 'notes': [],
    'bookPages': {}, 'owned': [], 'listening': [], 'customVideos': [], 'challenges': {}, 'reading': [],
}

results, errors, bad_responses = [], [], []


def check(name, ok, detail=''):
    results.append({'name': name, 'ok': bool(ok), 'detail': str(detail)[:500]})
    print(('  PASS ' if ok else '  FAIL ') + name + (('  — ' + str(detail)[:300]) if detail != '' else ''))


MATRIX_JS = r"""() => {
  const t = document.querySelector('#statMatrixWrap table.stat-matrix');
  if (!t) return {none: true, html: document.querySelector('#statMatrixWrap')?.innerText || ''};
  const head = [...t.querySelectorAll('thead th')].map(e => e.textContent.trim());
  const rows = {};
  t.querySelectorAll('tbody tr').forEach(tr => {
    const th = tr.querySelector('th');
    rows[th.textContent.trim()] = [...tr.querySelectorAll('td')].map(td => ({
      v: td.textContent.trim(), mx: td.classList.contains('sm-mx'), z: td.classList.contains('sm-z')}));
  });
  const foot = [...t.querySelectorAll('tfoot tr td')].map(td => td.textContent.trim());
  const corner = t.querySelector('th.sm-corner');
  const cs = getComputedStyle(corner);
  const sc = document.querySelector('#statMatrixWrap .stat-matrix-scroll');
  return {head, rows, foot, corner: {pos: cs.position, left: cs.left}, scroll: {sw: sc.scrollWidth, cw: sc.clientWidth},
          title: document.querySelector('#statMatrixTitle')?.textContent.trim(),
          year: document.querySelector('#statMatrixYear')?.value,
          years: [...document.querySelectorAll('#statMatrixYear option')].map(o => o.value)};
}"""

KIND_JS = r"""() => {
  const t = document.querySelector('#statKindTableWrap table.stat-kind-table');
  const tabs = [...document.querySelectorAll('#statKindTabs button')].map(b => ({p: b.dataset.per, t: b.textContent.trim(), on: b.classList.contains('on')}));
  const out = {tabs, title: document.querySelector('#statKindTitle')?.textContent.trim(),
               hint: document.querySelector('#statKindHint')?.textContent.trim(),
               barHidden: document.querySelector('#statKindBar')?.hidden,
               segs: [...document.querySelectorAll('#statKindBar .kb-seg')].map(s => ({w: s.style.width, bg: s.style.backgroundColor})),
               legend: [...document.querySelectorAll('#statKindLegend .kl-item')].map(e => e.textContent.replace(/\s+/g, ' ').trim())};
  if (!t) { out.none = true; out.wrap = document.querySelector('#statKindTableWrap')?.innerText || ''; return out; }
  out.head = [...t.querySelectorAll('thead th')].map(e => e.textContent.trim());
  out.rows = {};
  t.querySelectorAll('tbody tr').forEach(tr => {
    out.rows[tr.querySelector('th').textContent.trim()] = [...tr.querySelectorAll('td')].map(td => ({
      v: (td.querySelector('b')?.textContent || '').trim(), p: (td.querySelector('i')?.textContent || '').trim(),
      mx: td.classList.contains('sm-mx'), z: td.classList.contains('sm-z')}));
  });
  out.foot = [...t.querySelectorAll('tfoot tr td')].map(td => ({
    v: (td.querySelector('b')?.textContent || '').trim(), p: (td.querySelector('i')?.textContent || '').trim()}));
  const corner = t.querySelector('th.sm-corner');
  const cs = getComputedStyle(corner);
  out.corner = {pos: cs.position, left: cs.left};
  out.scroll = {sw: t.parentElement.scrollWidth, cw: t.parentElement.clientWidth};
  return out;
}"""


def row_vals(m, stage):
    return [c['v'] for c in m['rows'].get(stage, [])]


def cell(m, stage, month):
    return m['rows'].get(stage, [])[month - 1] if stage in m['rows'] else None


def mrow(m):
    """rows dict → {stage: [(v, mx), ...]}"""
    return {k: [(c['v'], c['mx']) for c in v] for k, v in m['rows'].items()}


def krow(k):
    """kind rows → {stage: [(v, p, mx), ...]}"""
    return {st: [(c['v'], c['p'], c['mx']) for c in v] for st, v in k['rows'].items()}


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='ko-KR')
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.on('response', lambda r: bad_responses.append('%d %s' % (r.status, r.url)) if r.status >= 400 else None)
    page.goto(URL, wait_until='load')
    page.wait_for_selector('#authGate', state='visible', timeout=20000)
    page.fill('#authPass', PW)
    page.click('#authSubmit')
    page.wait_for_function("() => !document.body.classList.contains('auth-locked')", timeout=60000)
    page.wait_for_timeout(1200)
    print('[%s] %s' % (TAG, URL))

    page.click('.tabbar button[data-view="stats"]')
    page.wait_for_timeout(700)

    # ================= 1) 영어책 · 권수 · 2026년 단계별 보기 =================
    m = page.evaluate(MATRIX_JS)
    check('단계별 보기 제목 = 영어책 단계별 보기', m.get('title') == '영어책 단계별 보기', m.get('title'))
    check('연도 선택기 기본 = 2026년 (기록 있는 최신 연도)', m.get('year') == '2026' and m.get('years') == ['2026', '2025'], (m.get('year'), m.get('years')))
    check('표 머리 = 단계 + 1월~12월 13열', m.get('head') == ['단계'] + [f'{i}월' for i in range(1, 13)], m.get('head'))
    check('영어책 행 순서 높은 단계→낮은 단계 (J5·J4·J3)', list(m['rows'].keys()) == ['J5', 'J4', 'J3'], list(m['rows'].keys()))
    check('2026-01 J5=1 (권수)', cell(m, 'J5', 1)['v'] == '1', cell(m, 'J5', 1))
    check('2026-03 J3=2 · J4=1 · J5=-', (cell(m, 'J3', 3)['v'], cell(m, 'J4', 3)['v'], cell(m, 'J5', 3)['v']) == ('2', '1', '-'),
          (cell(m, 'J3', 3), cell(m, 'J4', 3), cell(m, 'J5', 3)))
    check('2026-05 J3=1', cell(m, 'J3', 5)['v'] == '1', cell(m, 'J3', 5))
    check('월별 최댓값만 강조 (1월 J5 · 3월 J3 · 5월 J3)', cell(m, 'J5', 1)['mx'] and cell(m, 'J3', 3)['mx'] and not cell(m, 'J4', 3)['mx'] and cell(m, 'J3', 5)['mx'],
          [(k, [(i + 1, c['v'], c['mx']) for i, c in enumerate(v) if c['v'] != '-']) for k, v in m['rows'].items()])
    check('계 행 = 월별 합계 (1월 1 · 3월 3 · 5월 1, 나머지 -)',
          m['foot'] == ['1', '-', '3', '-', '1'] + ['-'] * 7, m['foot'])
    check('날짜 없는 seed 기록은 월별 표에 제외 (3월 J3 그림책 1건뿐)', cell(m, 'J3', 3)['v'] == '2', cell(m, 'J3', 3))
    check('첫 열 고정 (position: sticky · left: 0)', m['corner']['pos'] == 'sticky' and m['corner']['left'] == '0px', m['corner'])
    check('390px에서 표 가로 스크롤 (scrollWidth > clientWidth)', m['scroll']['sw'] > m['scroll']['cw'], m['scroll'])
    check('페이지 전체 가로 넘침 없음 (390px)', page.evaluate('document.documentElement.scrollWidth <= 391'))
    # 스크롤해도 첫 열이 붙어 있는지
    sticky_left = page.evaluate("""() => {
      const sc = document.querySelector('#statMatrixWrap .stat-matrix-scroll');
      sc.scrollLeft = 220;
      const cr = sc.querySelector('th.sm-corner').getBoundingClientRect();
      const sr = sc.getBoundingClientRect();
      const d = Math.abs(cr.left - sr.left);
      sc.scrollLeft = 0;
      return d;
    }""")
    check('가로로 밀어도 단계 열이 왼쪽에 고정', sticky_left < 1.5, sticky_left)

    # 종류별 보기 — 영어책 · 권수 · 전체
    k = page.evaluate(KIND_JS)
    check('종류별 보기 제목 = 영어책 종류별 보기', k.get('title') == '영어책 종류별 보기', k.get('title'))
    check('기간 탭 = 전체 · 1월~12월 (13개, 기본 전체)', [x['t'] for x in k['tabs']] == ['전체'] + [f'{i}월' for i in range(1, 13)] and k['tabs'][0]['on'],
          [x['t'] for x in k['tabs']])
    check('분석표 열 = 단계 · 계(권) · 그림책 · 리더스 · 챕터북 · 지식책',
          k.get('head') == ['단계', '계(권)', '그림책', '리더스', '챕터북', '지식책'], k.get('head'))
    check('분석표 행 = J5 · J4 · J3 + 계', list(k['rows'].keys()) == ['J5', 'J4', 'J3'] and k['foot'][0]['v'] == '7', (list(k['rows'].keys()), k['foot']))
    check('전체 탭은 날짜 없는 seed 포함 — J3 계 4권 (리더스2·그림책2)', [x[:2] for x in krow(k)['J3']] == [('4', '57%'), ('2', '100%'), ('2', '100%'), ('-', ''), ('-', '')],
          krow(k)['J3'])
    check('분석표 계 행 = 종류별 합계 (그림책2 리더스2 챕터북2 지식책1)',
          [(c['v'], c['p']) for c in k['foot'][1:]] == [('2', '100%'), ('2', '100%'), ('2', '100%'), ('1', '100%')], k['foot'])
    check('가로 분포 막대 = 종류별 비율 너비 (29%·29%·29%·14%)',
          [round(float(s['w'][:-1])) for s in k['segs']] == [29, 29, 29, 14], k['segs'])
    check('범례 = ■ 종류명 (N권 / P%)', k['legend'] == ['그림책 (2권 / 29%)', '리더스 (2권 / 29%)', '챕터북 (2권 / 29%)', '지식책 (1권 / 14%)'], k['legend'])
    check('종류 색 구분 (그림책·리더스·챕터북·지식책 색이 다름)', len({s['bg'] for s in k['segs']}) == 4, [s['bg'] for s in k['segs']])
    check('분석표도 첫 열 고정 · 390px 가로 스크롤', k['corner'] == {'pos': 'sticky', 'left': '0px'} and k['scroll']['sw'] > k['scroll']['cw'], (k['corner'], k['scroll']))

    # 3월 탭 클릭 → 즉시 갱신
    page.click('#statKindTabs button[data-per="03"]')
    page.wait_for_timeout(250)
    k3 = page.evaluate(KIND_JS)
    check('3월 탭 활성', next(x for x in k3['tabs'] if x['on'])['t'] == '3월')
    check('3월(권수) 분석표 — J4 챕터북 1, J3 그림책 1·리더스 1, 계 3권',
          krow(k3) == {'J4': [('1', '33%', False), ('-', '', False), ('-', '', False), ('1', '100%', True)],
                       'J3': [('2', '67%', True), ('1', '100%', True), ('1', '100%', True), ('-', '', False)]},
          krow(k3))
    check('3월(권수) 범례 = 그림책 (1권 / 33%) · 리더스 (1권 / 33%) · 챕터북 (1권 / 33%)',
          k3['legend'] == ['그림책 (1권 / 33%)', '리더스 (1권 / 33%)', '챕터북 (1권 / 33%)'], k3['legend'])

    # ================= 2) 쪽수 전환 =================
    page.click('#statUnitSwitch button[data-unit="pages"]')
    page.wait_for_timeout(500)
    mp = page.evaluate(MATRIX_JS)
    check('쪽수 전환 — 단계별 보기 2026-01 J5=16 · 2026-03 J3=30 · J4=34 · 2026-05 J3=10',
          (cell(mp, 'J5', 1)['v'], cell(mp, 'J3', 3)['v'], cell(mp, 'J4', 3)['v'], cell(mp, 'J3', 5)['v']) == ('16', '30', '34', '10'),
          (cell(mp, 'J5', 1), cell(mp, 'J3', 3), cell(mp, 'J4', 3), cell(mp, 'J3', 5)))
    check('쪽수 3월 최댓값 J4=34 강조, J3=30 비강조', cell(mp, 'J4', 3)['mx'] and not cell(mp, 'J3', 3)['mx'], (cell(mp, 'J4', 3), cell(mp, 'J3', 3)))
    check('쪽수 계 행 = 1월 16 · 3월 64 · 5월 10', mp['foot'][0] == '16' and mp['foot'][2] == '64' and mp['foot'][4] == '10',
          [mp['foot'][i] for i in (0, 2, 4)])
    kp3 = page.evaluate(KIND_JS)
    check('쪽수 3월 분석표 — J4 34쪽(53%) 챕터북 34(100%), J3 30쪽(47%) 그림책 20·리더스 10',
          krow(kp3) == {'J4': [('34', '53%', True), ('-', '', False), ('-', '', False), ('34', '100%', True)],
                        'J3': [('30', '47%', False), ('20', '100%', True), ('10', '100%', True), ('-', '', False)]},
          krow(kp3))
    check('쪽수 3월 계 행 = 64쪽 · 그림책 20 · 리더스 10 · 챕터북 34 (100%)',
          [(c['v'], c['p']) for c in kp3['foot']] == [('64', '100%'), ('20', '100%'), ('10', '100%'), ('34', '100%')], kp3['foot'])
    check('쪽수 3월 범례 = 챕터북 (34쪽 / 53%) · 그림책 (20쪽 / 31%) · 리더스 (10쪽 / 16%)',
          kp3['legend'] == ['챕터북 (34쪽 / 53%)', '그림책 (20쪽 / 31%)', '리더스 (10쪽 / 16%)'], kp3['legend'])
    check('쪽수 강조색 = 분홍 계열 (#c2255c)',
          page.evaluate("getComputedStyle(document.querySelector('#statKindTableWrap td.sm-mx b')).color") == 'rgb(194, 37, 92)',
          page.evaluate("getComputedStyle(document.querySelector('#statKindTableWrap td.sm-mx b')).color"))
    check('쪽수 막대 너비 = 53% · 31% · 16%', [round(float(s['w'][:-1])) for s in kp3['segs']] == [53, 31, 16], kp3['segs'])

    # 전체 탭 (쪽수) — seed 포함
    page.click('#statKindTabs button[data-per="all"]')
    page.wait_for_timeout(250)
    kpa = page.evaluate(KIND_JS)
    check('쪽수 전체 탭 — 그림책 120(20+seed100)·리더스 20·챕터북 44·지식책 16, 계 200쪽',
          kpa['legend'] == ['그림책 (120쪽 / 60%)', '챕터북 (44쪽 / 22%)', '리더스 (20쪽 / 10%)', '지식책 (16쪽 / 8%)']
          and kpa['foot'][0] == {'v': '200', 'p': '100%'}, (kpa['legend'], kpa['foot']))
    check('쪽수 전체 J3 계 140쪽 = 70%', kpa['rows']['J3'][0]['v'] == '140' and kpa['rows']['J3'][0]['p'] == '70%', kpa['rows']['J3'][0])

    # ================= 3) 연도 2025 선택 =================
    page.select_option('#statMatrixYear', '2025')
    page.wait_for_timeout(400)
    m25 = page.evaluate(MATRIX_JS)
    check('2025년 단계별 보기 — J4 11월 10쪽, 나머지 -', m25['rows'].get('J4', [])[10]['v'] == '10' and m25['foot'][10] == '10' and list(m25['rows'].keys()) == ['J4'],
          (list(m25['rows'].keys()), m25['foot']))
    page.click('#statKindTabs button[data-per="11"]')
    page.wait_for_timeout(250)
    k25 = page.evaluate(KIND_JS)
    check('2025년 11월 탭 — J4 챕터북 10쪽 (100%)', krow(k25) == {'J4': [('10', '100%', True), ('10', '100%', True)]}
          and k25['legend'] == ['챕터북 (10쪽 / 100%)'], (krow(k25), k25['legend']))
    page.select_option('#statMatrixYear', '2026')
    page.wait_for_timeout(400)
    page.click('#statKindTabs button[data-per="03"]')
    page.wait_for_timeout(250)
    kback = page.evaluate(KIND_JS)
    check('2026년 · 3월 탭 복귀 — 64쪽 그대로', kback['foot'][0]['v'] == '64', kback['foot'][0])

    # ================= 4) 지우로 전환 =================
    page.click('.top-kid[data-who="jiu"]')
    page.wait_for_timeout(500)
    mj = page.evaluate(MATRIX_JS)
    check('지우 — 영어책 2026 12월 J2 12쪽', list(mj['rows'].keys()) == ['J2'] and mj['rows']['J2'][11]['v'] == '12' and mj['rows']['J2'][11]['mx'],
          mj['rows'])
    page.click('#statKindTabs button[data-per="01"]')
    page.wait_for_timeout(250)
    kj_none = page.evaluate(KIND_JS)
    check('지우 1월 기록 없음 안내', kj_none.get('none') and '2026년 1월에 기록이 없어요' in kj_none.get('wrap', ''), kj_none.get('wrap'))
    page.click('#statKindTabs button[data-per="12"]')
    page.wait_for_timeout(250)
    kj = page.evaluate(KIND_JS)
    check('지우 12월 — J2 그림책같은리더스 12쪽 (100%)',
          kj.get('head') == ['단계', '계(쪽)', '그림책같은리더스'] and krow(kj) == {'J2': [('12', '100%', True), ('12', '100%', True)]}
          and kj['legend'] == ['그림책같은리더스 (12쪽 / 100%)'], (kj.get('head'), kj.get('rows'), kj.get('legend')))
    page.click('.top-kid[data-who="eunwoo"]')
    page.wait_for_timeout(400)

    # ================= 5) 한글책 =================
    page.click('#statCatSwitch button[data-cat="korean"]')
    page.wait_for_timeout(500)
    mk = page.evaluate(MATRIX_JS)
    check('한글책 단계별 보기 제목', mk.get('title') == '한글책 단계별 보기', mk.get('title'))
    check('한글책 행 순서 JK5 · JK4 · JK3 · 단계 미정 (JK- 는 단계 미정)',
          list(mk['rows'].keys()) == ['JK5', 'JK4', 'JK3', '단계 미정'], list(mk['rows'].keys()))
    check('한글책 쪽수 2026 — 1월 JK5 40 · 3월 JK3 25·JK4 10·단계 미정 5 · 계 1월 40·3월 40',
          (cell(mk, 'JK5', 1)['v'], cell(mk, 'JK3', 3)['v'], cell(mk, 'JK4', 3)['v'], cell(mk, '단계 미정', 3)['v'], mk['foot'][0], mk['foot'][2])
          == ('40', '25', '10', '5', '40', '40'),
          (mk['rows'], mk['foot']))
    kk = page.evaluate(KIND_JS)
    check('한글책 종류별 보기 — 탭이 전체로 초기화 · 종류 열 그림책·문학·지식책',
          kk['tabs'][0]['on'] and kk.get('head') == ['단계', '계(쪽)', '그림책', '문학', '지식책'], (kk['tabs'][0], kk.get('head')))
    check('한글책 분석표 — 단계 미정은 계 5쪽(6%) · 지식책 5쪽(11%) (JK- b09374)',
          len(krow(kk).get('단계 미정', [])) == 4 and krow(kk)['단계 미정'][0][:2] == ('5', '6%')
          and krow(kk)['단계 미정'][3][:2] == ('5', '11%'),
          krow(kk).get('단계 미정'))
    check('한글책 범례 — 지식책 45쪽 · 문학 25쪽 · 그림책 10쪽 (계 80쪽)',
          kk['legend'] == ['지식책 (45쪽 / 56%)', '문학 (25쪽 / 31%)', '그림책 (10쪽 / 13%)'] and kk['foot'][0]['v'] == '80',
          (kk['legend'], kk['foot']))
    # 카드 단위 스크린샷 (요구 경로)
    page.locator('#statMatrixCard').screenshot(path=f'{SHOT}/stats-matrix-{TAG}.png')
    page.locator('#statKindCard').screenshot(path=f'{SHOT}/stats-kind-{TAG}.png')

    # ================= 6) 집중듣기에서는 분석 섹션 숨김 =================
    page.click('#statCatSwitch button[data-cat="listen"]')
    page.wait_for_timeout(400)
    check('집중듣기 통계에서는 분석 섹션 숨김', page.evaluate("document.querySelector('#statAnalysis').hidden === true"))
    page.click('#statCatSwitch button[data-cat="english"]')
    page.wait_for_timeout(400)
    check('영어책으로 돌아오면 분석 섹션 다시 보임', page.evaluate("document.querySelector('#statAnalysis').hidden === false"))

    # ================= 7) 기존 통계 기능 유지 =================
    check('기존 통계 KPI·차트 유지 (연도·월·주·단계 막대)', page.evaluate("""() => !!document.querySelector('#kpis .kpi') &&
        document.querySelectorAll('#chartMonth .bar').length === 12 && document.querySelectorAll('#chartStage .hbar').length >= 1"""))
    page.click('#statCatSwitch button[data-cat="korean"]')
    page.wait_for_timeout(400)
    page.click('#statUnitSwitch button[data-unit="books"]')
    page.wait_for_timeout(400)
    mkb = page.evaluate(MATRIX_JS)
    check('권수로 되돌아오면 단계별 보기 권수 기준 (한글책 1월 JK5=1 · 3월 JK3=1 · JK4=1 · 단계 미정=1 · 계 3월 3)',
          cell(mkb, 'JK5', 1)['v'] == '1' and cell(mkb, 'JK3', 3)['v'] == '1' and cell(mkb, 'JK4', 3)['v'] == '1'
          and cell(mkb, '단계 미정', 3)['v'] == '1' and mkb['foot'][2] == '3', (mkb['rows'], mkb['foot']))

    # PC 넓은 화면
    ctx2 = b.new_context(viewport={'width': 1024, 'height': 900})
    ctx2.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    p2 = ctx2.new_page()
    p2.on('pageerror', lambda e: errors.append('pc pageerror: ' + str(e)))
    p2.goto(URL, wait_until='load')
    p2.wait_for_selector('#authGate', state='visible', timeout=20000)
    p2.fill('#authPass', PW)
    p2.click('#authSubmit')
    p2.wait_for_function("() => !document.body.classList.contains('auth-locked')", timeout=60000)
    p2.wait_for_timeout(1000)
    p2.click('.tabbar button[data-view="stats"]')
    p2.wait_for_timeout(600)
    mp2 = p2.evaluate(MATRIX_JS)
    check('PC 1024px — 단계별 보기 표 정상 렌더링', mp2.get('head') == ['단계'] + [f'{i}월' for i in range(1, 13)] and 'J3' in mp2.get('rows', {}), mp2.get('head'))
    p2.close()

    errors = [e for e in errors if 'favicon' not in e]
    check('콘솔 오류 0', len(errors) == 0, errors[:4])
    check('네트워크 4xx/5xx 0', len(bad_responses) == 0, bad_responses[:4])
    b.close()

failed = [r for r in results if not r['ok']]
print('\n결과:', 'ALL PASS' if not failed else 'FAIL — ' + ', '.join(r['name'] for r in failed))
json.dump({'url': URL, 'checks': results, 'errors': errors, 'bad_responses': bad_responses},
          open(f'{SHOT}/verify-stats-matrix-{TAG}.json', 'w'), ensure_ascii=False, indent=1)
sys.exit(0 if not failed else 1)
