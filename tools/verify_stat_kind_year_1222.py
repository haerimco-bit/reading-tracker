#!/usr/bin/env python3
"""2026-12-22 검증 — 통계 > 종류별 보기 카드 오른쪽 위 '연도 선택' 추가.
  1) 카드 제목 오른쪽 위에 단계별 보기·월별 읽은 쪽수와 같은 <select class="select small"> 연도 선택.
  2) 선택지 = 실제 읽음 기록이 있는 연도들(최신순) + '전체'. 기본은 최신 연도(2026년).
  3) 아래 월 칩(전체 · 1월~12월)과 함께 동작:
     - 연도 전체 + 월 전체 → 전체 기간 누적(날짜 없는 기존 읽음 표시 포함)
     - 연도 전체 + N월    → 모든 연도의 N월 (날짜 있는 기록만)
     - 특정 연도 + 전체   → 그 연도 전체 (날짜 있는 기록만)
     - 특정 연도 + N월    → 그 연도 그 달
  4) 종류별 분석표(계 열 맨 오른쪽 끝)·분포 막대·범례·안내 문구가 연도·월에 맞춰 갱신.
  5) 단계별 보기 연도 선택과 서로 독립.

사용:
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/serve_and_run.py 8861 \
        python3 tools/verify_stat_kind_year_1222.py http://127.0.0.1:8861/index.html local
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/verify_stat_kind_year_1222.py \
        https://haerimco-bit.github.io/reading-tracker/index.html live
"""
import os
import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8861/index.html'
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
    page.click('.tabbar button[data-view="stats"]')
    page.wait_for_timeout(900)


KIND_JS = """() => {
  const card = document.querySelector('#statKindCard');
  const sel = document.querySelector('#statKindYear');
  const title = document.querySelector('#statKindTitle');
  const head = card.querySelector('.card-head');
  const t = document.querySelector('#statKindTableWrap table.stat-kind-table');
  const tabs = [...document.querySelectorAll('#statKindTabs button')].map(b => ({p: b.dataset.per, t: b.textContent.trim(), on: b.classList.contains('on')}));
  const out = {
    title: (title || {}).textContent || '',
    options: sel ? [...sel.options].map(o => ({v: o.value, t: o.textContent.trim()})) : [],
    selValue: sel ? sel.value : null,
    selText: sel ? (sel.selectedOptions[0] || {}).textContent || '' : '',
    selClass: sel ? sel.className : '',
    selInHead: !!(sel && head && head.contains(sel)),
    selRightOfTitle: !!(sel && title && sel.getBoundingClientRect().left >= title.getBoundingClientRect().right - 1),
    tabs,
    tableCount: document.querySelectorAll('#statKindTableWrap table').length,
    empty: (() => { const p = document.querySelector('#statKindTableWrap p.hint'); return p ? p.textContent.trim() : ''; })(),
    barHidden: document.querySelector('#statKindBar').hidden,
    barSegs: document.querySelectorAll('#statKindBar .kb-seg').length,
    legend: [...document.querySelectorAll('#statKindLegend .kl-item')].map(e => e.textContent.trim()),
    hint: (document.querySelector('#statKindHint') || {}).textContent || '',
    matrixYear: (document.querySelector('#statMatrixYear') || {}).value || '',
    matrixTitle: (document.querySelector('#statMatrixTitle') || {}).textContent || '',
    matrixTable: !!document.querySelector('#statMatrixWrap table.stat-matrix'),
    overflow: document.documentElement.scrollWidth > 391
  };
  if (t) {
    const ths = [...t.querySelectorAll('thead th')];
    const rects = ths.map(h => Math.round(h.getBoundingClientRect().left));
    const hi = rects.indexOf(Math.max(...rects));
    const num = s => { const n = +String(s).replace(/[^0-9]/g, ''); return isNaN(n) ? 0 : n; };
    const foot = [...t.querySelectorAll('tfoot td')].map(td => ({
      v: (td.querySelector('b') || td).textContent.trim(),
      p: (td.querySelector('i') || {}).textContent || ''
    }));
    const rows = [...t.querySelectorAll('tbody tr')].map(tr => {
      const tds = [...tr.querySelectorAll('td')].map(td => (td.querySelector('b') || td).textContent.trim());
      const t0 = tr.querySelector('th').textContent.trim();
      const sm = tds.slice(0, -1).reduce((a, v) => a + num(v), 0);
      return {stage: t0, cells: tds, sumOk: sm === num(tds[tds.length - 1])};
    });
    out.head = ths.map(h => h.textContent.trim());
    out.headRightmost = ths[hi] ? ths[hi].textContent.trim() : '';
    out.footTh = (t.querySelector('tfoot th') || {}).textContent.trim();
    out.foot = foot;
    out.grand = foot.length ? num(foot[foot.length - 1].v) : null;
    out.rows = rows;
    out.stages = [...new Set(rows.map(r => r.stage))];
    const sc = t.parentElement;
    out.scroller = {sw: sc.scrollWidth, cw: sc.clientWidth};
  }
  return out;
}"""

# 브라우저 안에서 읽은 기록(Store.state.reads + BOOKS)으로 독립 기대값 계산
EXP_JS = """(cfg) => {
  const { who, ko, year, per, mode } = cfg;
  const readPages = (b) => { const n = parseInt(b.pages, 10); return (!isNaN(n) && n > 0 && n <= 9999) ? n : 0; };
  let dated = 0, undated = 0;
  for (const r of Store.state.reads) {
    if (r.who !== who) continue;
    const b = bookOf(r.bid); if (!b) continue;
    if (isKoBook(b) !== !!ko) continue;
    const v = mode === 'pages' ? readPages(b) : 1;
    if (r.date) {
      const y = r.date.slice(0, 4), m = r.date.slice(5, 7);
      if ((year === 'all' || y === year) && (per === 'all' || m === per)) dated += v;
    } else {
      undated += v;
    }
  }
  return { dated, undated, total: dated + undated };
}"""


def exp(page, who, ko, year, per, mode):
    return page.evaluate(EXP_JS, {'who': who, 'ko': ko, 'year': year, 'per': per, 'mode': mode})


def pick_year(page, value):
    page.select_option('#statKindYear', value)
    page.wait_for_timeout(350)


def pick_month(page, mm):
    page.click('#statKindTabs button[data-per="%s"]' % mm)
    page.wait_for_timeout(350)


def pick_cat(page, cat):
    page.click('#statCatSwitch button[data-cat="%s"]' % cat)
    page.wait_for_timeout(500)


def pick_unit(page, unit):
    page.click('#statUnitSwitch button[data-unit="%s"]' % unit)
    page.wait_for_timeout(500)


def struct_checks(tag, k, unit_word):
    head = k.get('head') or []
    exp_last = '계(' + unit_word + ')'
    check(f'{tag}: 표 머리행 단계 | 종류… | {exp_last}', head[:1] == ['단계'] and head[-1:] == [exp_last], head)
    check(f'{tag}: 세로 계 열이 배치상 맨 오른쪽 끝', k.get('headRightmost') == exp_last, (k.get('headRightmost'), head))
    check(f'{tag}: 각 행 계 = 종류 합계', k.get('rows') and all(r['sumOk'] for r in k['rows']), [r for r in k['rows'] if not r['sumOk']][:2])
    foot = k.get('foot') or []
    check(f'{tag}: 계 행 맨 끝 100% · 총계 = 종류별 합', k.get('footTh') == '계' and len(foot) == len(head) - 1 and foot[-1]['p'] == '100%', (k.get('footTh'), foot[-3:]))


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='ko-KR')
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    print('[%s] %s' % (TAG, URL))
    login(page)

    # ================= 1) 기본 상태 — 영어책 · 쪽수 · 은우 =================
    k = page.evaluate(KIND_JS)
    check('종류별 보기 제목 = 영어책 종류별 보기', k['title'] == '영어책 종류별 보기', k['title'])
    check('연도 선택이 종류별 보기 카드 card-head 안 · 제목 오른쪽', k['selInHead'] and k['selRightOfTitle'], (k['selInHead'], k['selRightOfTitle']))
    check('연도 선택 스타일 = <select class="select small"> (단계별 보기와 같은 스타일)', 'select' in k['selClass'].split() and 'small' in k['selClass'].split(), k['selClass'])
    same_style = page.evaluate("""() => {
      const pick = el => { const c = getComputedStyle(el); return [c.fontSize, c.borderRadius, c.paddingTop, c.paddingLeft, c.height, c.borderWidth].join('|'); };
      const a = document.querySelector('#statKindYear'), b = document.querySelector('#statMatrixYear'), c = document.querySelector('#pageYearSel');
      return {a: pick(a), b: pick(b), c: pick(c)};
    }""")
    check('연도 선택 모양이 단계별 보기·월별 읽은 쪽수 연도 선택과 동일', same_style['a'] == same_style['b'] == same_style['c'], same_style)
    opt_texts = [o['t'] for o in k['options']]
    opt_vals = [o['v'] for o in k['options']]
    check('연도 선택지 = 기록 있는 연도(최신순) + 전체', opt_vals[-1] == 'all' and opt_texts[-1] == '전체' and opt_vals[:-1] == sorted(opt_vals[:-1], reverse=True) and len(opt_vals) >= 2, list(zip(opt_vals, opt_texts)))
    check('연도 선택 기본값 = 최신 연도 2026년', k['selValue'] == '2026' and k['selText'] == '2026년', (k['selValue'], k['selText']))
    cur_tab = next((t['t'] for t in k['tabs'] if t['on']), '')
    check('월 칩 13개(전체·1~12월) · 기본은 이번 달', len(k['tabs']) == 13 and k['tabs'][0]['t'] == '전체' and cur_tab != '', (len(k['tabs']), cur_tab))
    cur_mm = page.evaluate("() => curMonthStr()")
    check('기본 월 칩 = 이번 달(12월)', cur_tab == f'{int(cur_mm)}월', (cur_tab, cur_mm))
    e0 = exp(page, 'eunwoo', False, '2026', cur_mm, 'pages')
    check('기본(2026년·이번 달) 종류별 합계 = 기대 쪽수', k.get('grand') == e0['dated'] and e0['dated'] > 0, (k.get('grand'), e0))
    struct_checks('영어책 2026년 12월(쪽수)', k, '쪽')

    # ================= 2) 연도 전환 (영어책 · 쪽수) =================
    pick_month(page, 'all')
    k = page.evaluate(KIND_JS)
    e = exp(page, 'eunwoo', False, '2026', 'all', 'pages')
    check('2026년 + 전체 월 = 2026년 기록 전체(날짜 있는 기록만)', k.get('grand') == e['dated'], (k.get('grand'), e))
    check('전체 월일 때 안내 문구 = 2026년 기록', '2026년 기록' in k['hint'] and '날짜 없는' not in k['hint'], k['hint'])
    check('분포 막대·범례 표시', (not k['barHidden']) and k['barSegs'] >= 2 and len(k['legend']) == k['barSegs'], (k['barHidden'], k['barSegs'], len(k['legend'])))

    pick_year(page, '2025')
    k = page.evaluate(KIND_JS)
    e = exp(page, 'eunwoo', False, '2025', 'all', 'pages')
    check('2025년 + 전체 월 = 2025년 쪽수', k['selValue'] == '2025' and k.get('grand') == e['dated'] and e['dated'] > 0, (k['selValue'], k.get('grand'), e))
    check('안내 문구 = 2025년 기록', '2025년 기록' in k['hint'], k['hint'])
    check('2025년 · 2026년 · 전체 값이 서로 다름 (연도 전환 실제 반영)', e['dated'] != e0['dated'], (e['dated'], e0['dated']))

    pick_month(page, '12')
    k = page.evaluate(KIND_JS)
    e = exp(page, 'eunwoo', False, '2025', '12', 'pages')
    check('2025년 + 12월 = 2025년 12월 쪽수', k.get('grand') == e['dated'] and e['dated'] > 0, (k.get('grand'), e))
    check('안내 문구 = 2025년 12월 기록', '2025년 12월 기록' in k['hint'], k['hint'])
    struct_checks('영어책 2025년 12월(쪽수)', k, '쪽')

    pick_month(page, '05')
    k = page.evaluate(KIND_JS)
    e = exp(page, 'eunwoo', False, '2025', '05', 'pages')
    check('2025년 + 5월 = 2025년 5월 쪽수', k.get('grand') == e['dated'] and e['dated'] > 0, (k.get('grand'), e))

    pick_year(page, '2024')
    k = page.evaluate(KIND_JS)
    e = exp(page, 'eunwoo', False, '2024', '05', 'pages')
    check('2024년 + 5월 = 2024년 5월 쪽수', k['selValue'] == '2024' and k.get('grand') == e['dated'] and e['dated'] > 0, (k['selValue'], k.get('grand'), e))

    pick_year(page, 'all')
    k = page.evaluate(KIND_JS)
    e = exp(page, 'eunwoo', False, 'all', '05', 'pages')
    check('전체 연도 + 5월 = 모든 연도의 5월 쪽수(날짜 있는 기록만)', k.get('grand') == e['dated'] and e['dated'] > e['dated'] - 1, (k.get('grand'), e))
    check('안내 문구 = 전체 기간 5월 누적', '전체 기간 5월' in k['hint'] and '모든 연도' in k['hint'], k['hint'])

    pick_month(page, 'all')
    k = page.evaluate(KIND_JS)
    e = exp(page, 'eunwoo', False, 'all', 'all', 'pages')
    check('전체 연도 + 전체 월 = 전체 기간 누적(날짜 없는 기존 읽음 표시 포함)', k.get('grand') == e['total'], (k.get('grand'), e))
    check('전체 누적 안내 문구', '전체 기간 누적(날짜 없는 기존 읽음 표시 포함)' in k['hint'], k['hint'])
    struct_checks('영어책 전체 연도·전체 월(쪽수)', k, '쪽')

    # ================= 3) 권수 단위 =================
    pick_unit(page, 'books')
    k = page.evaluate(KIND_JS)
    e = exp(page, 'eunwoo', False, 'all', 'all', 'books')
    check('권수 · 전체 연도·전체 월 = 전체 권수(날짜 없는 기존 읽음 표시 포함)', k.get('grand') == e['total'] and e['total'] == e['dated'] + e['undated'] and e['undated'] > 0, (k.get('grand'), e))
    struct_checks('영어책 전체(권수)', k, '권')
    pick_year(page, '2026')
    k = page.evaluate(KIND_JS)
    e = exp(page, 'eunwoo', False, '2026', 'all', 'books')
    check('권수 · 2026년 = 2026년 권수 (날짜 없는 표시 불포함)', k.get('grand') == e['dated'], (k.get('grand'), e))
    pick_year(page, '2025')
    k = page.evaluate(KIND_JS)
    e = exp(page, 'eunwoo', False, '2025', 'all', 'books')
    check('권수 · 2025년 = 2025년 권수', k.get('grand') == e['dated'] and e['dated'] > 0, (k.get('grand'), e))
    pick_month(page, '12')
    k = page.evaluate(KIND_JS)
    e = exp(page, 'eunwoo', False, '2025', '12', 'books')
    check('권수 · 2025년 12월 = 2025년 12월 권수', k.get('grand') == e['dated'] and e['dated'] > 0, (k.get('grand'), e))
    struct_checks('영어책 2025년 12월(권수)', k, '권')

    # ================= 4) 단계별 보기 연도 선택과 독립 =================
    before = page.evaluate("() => ({m: document.querySelector('#statMatrixYear').value, k: document.querySelector('#statKindYear').value})")
    page.select_option('#statMatrixYear', '2024')
    page.wait_for_timeout(400)
    after = page.evaluate("() => ({m: document.querySelector('#statMatrixYear').value, k: document.querySelector('#statKindYear').value, kTitle: document.querySelector('#statKindTitle').textContent, mTitle: document.querySelector('#statMatrixTitle').textContent, kTabs: [...document.querySelectorAll('#statKindTabs button.on')].map(x => x.textContent)})")
    check('단계별 보기 연도를 바꿔도 종류별 보기 연도·월은 그대로', after['m'] == '2024' and after['k'] == before['k'] and after['kTitle'] == '영어책 종류별 보기' and after['mTitle'] == '영어책 단계별 보기', (before, after))
    pick_year(page, 'all')
    pick_month(page, 'all')
    after2 = page.evaluate("() => ({m: document.querySelector('#statMatrixYear').value, k: document.querySelector('#statKindYear').value})")
    check('종류별 보기 연도를 바꿔도 단계별 보기 연도는 그대로', after2['m'] == '2024' and after2['k'] == 'all', after2)

    # ================= 5) 한글책 — 새로 열어 기본값 확인 =================
    page.reload(wait_until='load')
    page.wait_for_function("() => !document.body.classList.contains('auth-locked')", timeout=60000)
    page.wait_for_timeout(1500)
    page.click('.tabbar button[data-view="stats"]')
    page.wait_for_timeout(800)
    pick_unit(page, 'pages')
    pick_cat(page, 'korean')
    k = page.evaluate(KIND_JS)
    check('한글책 종류별 보기 — 기본 연도 = 2026년 · 선택지 = 연도들 + 전체', k['title'] == '한글책 종류별 보기' and k['selValue'] == '2026' and [o['v'] for o in k['options']][-1] == 'all' and [o['t'] for o in k['options']][-1] == '전체' and len(k['options']) >= 3, ([k['selValue']], k['options']))
    check('한글책 — 기본 이번 달 값 = 기대 쪽수', k.get('grand') == exp(page, 'eunwoo', True, '2026', cur_mm, 'pages')['dated'], k.get('grand'))
    for y, m in [('2025', 'all'), ('2025', '12'), ('2024', 'all'), ('all', '12'), ('all', 'all')]:
        pick_year(page, y)
        pick_month(page, m)
        k = page.evaluate(KIND_JS)
        e = exp(page, 'eunwoo', True, y, m, 'pages')
        want = e['total'] if (y == 'all' and m == 'all') else e['dated']
        label = ('전체' if y == 'all' else y + '년') + ' · ' + ('전체' if m == 'all' else f'{int(m)}월')
        check(f'한글책 쪽수 {label} = 기대값 {want:,}', k.get('grand') == want and want > 0, (k.get('grand'), e, k['hint'][:80]))
    e_all = exp(page, 'eunwoo', True, 'all', 'all', 'pages'); e_12 = exp(page, 'eunwoo', True, 'all', '12', 'pages')
    check('한글책 — 전체 연도+전체 월에만 날짜 없는 기존 읽음 표시(쪽수)가 더해짐', e_all['undated'] > 0 and e_all['total'] > e_all['dated'], (e_all, e_12))
    pick_month(page, 'all')
    pick_year(page, 'all')
    k = page.evaluate(KIND_JS)
    struct_checks('한글책 전체 연도·전체 월(쪽수)', k, '쪽')
    page.screenshot(path=f'{SHOT}/stat-kind-year-{TAG}-01-korean-all-pages.png')

    pick_unit(page, 'books')
    pick_month(page, '12')
    pick_year(page, '2025')
    k = page.evaluate(KIND_JS)
    e = exp(page, 'eunwoo', True, '2025', '12', 'books')
    check('한글책 권수 2025년 12월 = 기대값', k.get('grand') == e['dated'] and e['dated'] > 0, (k.get('grand'), e))
    struct_checks('한글책 2025년 12월(권수)', k, '권')
    pick_month(page, 'all')
    pick_year(page, 'all')
    k = page.evaluate(KIND_JS)
    e = exp(page, 'eunwoo', True, 'all', 'all', 'books')
    check('한글책 권수 전체 연도·전체 월 = 기대값(날짜 없는 표시 포함)', k.get('grand') == e['total'] and e['undated'] > 0, (k.get('grand'), e))

    # ================= 6) 영어책 · 쪽수로 돌려 화면 확인 + 지우 =================
    pick_cat(page, 'english')
    pick_unit(page, 'pages')
    pick_month(page, 'all')
    pick_year(page, '2025')
    k = page.evaluate(KIND_JS)
    e = exp(page, 'eunwoo', False, '2025', 'all', 'pages')
    check('영어책 쪽수 2025년(전체 월) 기대값', k.get('grand') == e['dated'] and e['dated'] > 0, (k.get('grand'), e))
    page.evaluate("""() => { document.querySelector('#statKindCard').scrollIntoView({block: 'start'}); window.scrollBy(0, -60); }""")
    page.wait_for_timeout(350)
    page.screenshot(path=f'{SHOT}/stat-kind-year-{TAG}-02-english-2025-pages.png')
    check('390px 페이지 가로 넘침 없음', not k['overflow'], k['overflow'])

    page.click('#btnTopJiu')
    page.wait_for_timeout(700)
    kj = page.evaluate(KIND_JS)
    check('지우(날짜 기록 없음) — 연도 선택지 = 2026년 · 전체', [o['t'] for o in kj['options']] == ['2026년', '전체'] and kj['selValue'] == '2026', kj['options'])
    check('지우 · 연도만 고른 전체 월 = 해당 연도 기록 없음 안내', kj['empty'] == '2026년에 기록이 없어요.' and kj['tableCount'] == 0 and kj['hint'] == '', (kj['empty'], kj['tableCount'], kj['hint']))
    pick_month(page, '12')
    kj = page.evaluate(KIND_JS)
    check('지우 · 2026년 12월 = 기록 없음 안내', '2026년 12월에 기록이 없어요.' in kj['empty'] and kj['tableCount'] == 0, (kj['empty'], kj['tableCount']))
    pick_year(page, 'all')
    pick_month(page, 'all')
    kj = page.evaluate(KIND_JS)
    ej = exp(page, 'jiu', False, 'all', 'all', 'pages')
    check('지우 — 전체 연도·전체 월 = 날짜 없는 기존 읽음 표시 포함 누적', kj.get('grand') == ej['total'] and ej['undated'] > 0 and kj['tableCount'] == 1, (kj.get('grand'), ej))

    check('콘솔 오류 0', len(errors) == 0, errors[:3])
    b.close()

ok = sum(1 for r in results if r['ok'])
print('[%s] %d/%d PASS' % (TAG, ok, len(results)))
if ok != len(results):
    sys.exit(1)
