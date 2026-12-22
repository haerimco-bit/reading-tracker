#!/usr/bin/env python3
"""2026-12-22 검증 — 책나무 한글책 '중등·중3이상' 학년 칩과 위클리·베스트 서브탭 복구.

  · 칩: 초1 · 초2 · 초3 · 초4 · 초5 · 초6 · 중등 · 중3이상 · 전체 (390px·360px 한 줄, 잘림 없음)
  · 중등 → '중등 위클리 | 중등 베스트' (기본 중등 위클리, 실제 책 표시)
  · 중3이상 → '중3이상 위클리 | 중3이상 베스트' (기본 중3이상 위클리, 실제 책 표시)
  · 초1~초6 서브탭·전체 칩·영어책 서브탭은 그대로

사용:
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/serve_and_run.py 8847 \
        python3 tools/verify_ko_mid_tabs_1222.py http://127.0.0.1:8847/index.html local
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/verify_ko_mid_tabs_1222.py \
        https://haerimco-bit.github.io/reading-tracker/index.html live
"""
import os
import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8847/index.html'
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


def state(page):
    return page.evaluate("""() => {
      const box = document.querySelector('#koSubTabs');
      const btns = [...box.querySelectorAll('.ko-subtab')];
      const chips = [...document.querySelectorAll('#catChips .chip')];
      const rect = chips.map(c => c.getBoundingClientRect());
      const chipBox = document.querySelector('#catChips').getBoundingClientRect();
      return {
        chips: chips.map(c => c.textContent.trim()),
        chipOn: (chips.find(c => c.classList.contains('on')) || {}).textContent || '',
        chipGrades: chips.map(c => c.dataset.grade || ''),
        chipTops: rect.map(r => Math.round(r.top)),
        chipClipped: chips.map((c, i) => ({ t: c.textContent.trim(), sw: c.scrollWidth, cw: c.clientWidth, r: Math.round(rect[i].right), w: Math.round(rect[i].width) })),
        rowRight: Math.round(Math.max(...rect.map(r => r.right))),
        rowLeft: Math.round(Math.min(...rect.map(r => r.left))),
        cw: Math.round(chipBox.width), cr: Math.round(chipBox.right),
        barScroll: document.querySelector('#catChips').scrollWidth,
        barClient: document.querySelector('#catChips').clientWidth,
        vw: window.innerWidth,
        subHidden: box.hidden,
        labels: btns.map(b => b.textContent.trim()),
        on: (box.querySelector('.ko-subtab.on') || {}).textContent || '',
        selected: btns.filter(b => b.getAttribute('aria-selected') === 'true').map(b => b.dataset.sub),
        plans: [...document.querySelectorAll('#wkPlans .wk-plan')].map(b => b.textContent.trim()),
        planOn: (document.querySelector('#wkPlans .wk-plan.on') || {}).textContent || '',
        months: document.querySelectorAll('#wkMonths .wk-month').length,
        monthOn: (document.querySelector('#wkMonths .wk-month.on') || {}).textContent || '',
        weekCards: document.querySelectorAll('#wkWeeks .wk-week').length,
        weekTitles: [...document.querySelectorAll('#wkWeeks .wk-title')].map(e => e.textContent.trim()).filter(Boolean).slice(0, 5),
        weekTitleCount: document.querySelectorAll('#wkWeeks .wk-title').length,
        bstCards: document.querySelectorAll('#wkWeeks .bst-group').length,
        bstTitles: [...document.querySelectorAll('#wkWeeks .bst-title, #wkWeeks .wk-title')].map(e => e.textContent.trim()).filter(Boolean).slice(0, 5),
        bstTitleCount: document.querySelectorAll('#wkWeeks .bst-title, #wkWeeks .wk-title').length,
        cards: document.querySelectorAll('#bookGrid .book').length,
        count: (document.querySelector('#libCount') || {}).textContent || '',
        panelHidden: document.querySelector('#wkPanel').hidden,
        weeksHidden: document.querySelector('#wkWeeks').hidden,
        gridHidden: document.querySelector('#bookGrid').hidden,
        stageHidden: document.querySelector('#enStageChips').hidden,
        enChips: [...document.querySelectorAll('#enStageChips .chip')].map(c => c.textContent.trim())
      };
    }""")


def chip_index(page, label):
    st = state(page)
    for i, c in enumerate(st['chips']):
        if c == label:
            return i
    return -1


def click_chip(page, label):
    i = chip_index(page, label)
    if i < 0:
        raise RuntimeError('칩 없음: ' + label)
    page.click('#catChips .chip >> nth=%d' % i)
    page.wait_for_timeout(700)


def layout_ok(st):
    return (len(set(st['chipTops'])) == 1 and st['rowLeft'] >= 0 and st['rowRight'] <= st['cr'] + 1
            and st['barScroll'] <= st['barClient'] + 1
            and all(c['sw'] <= c['cw'] + 1 for c in st['chipClipped']))


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='ko-KR')
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    print('[%s] %s' % (TAG, URL))
    login(page)

    # ---------- 1) 칩 9개 · 390px 한 줄 · 잘림 없음 ----------
    st = state(page)
    want_chips = ['초1', '초2', '초3', '초4', '초5', '초6', '중등', '중3이상', '전체']
    check('한글책 칩 9개 순서 — 초1~초6 · 중등 · 중3이상 · 전체', st['chips'] == want_chips, st['chips'])
    check('390px 한 줄에 다 보이고 글자 잘림·가로 스크롤 없음', layout_ok(st), (st['chipTops'], st['rowRight'], st['cr'], st['barScroll'], st['barClient'], st['chipClipped']))
    page.screenshot(path=f'{SHOT}/ko-mid-{TAG}-01-chips-390.png')

    # ---------- 2) 기본 초3 상태는 그대로 ----------
    check('기본 선택 초3 · 서브탭 초3 위클리 → 초3 베스트 · 기본 위클리',
          st['chipOn'] == '초3' and st['labels'] == ['초3 위클리', '초3 베스트'] and st['on'] == '초3 위클리' and st['selected'] == ['weekly'],
          (st['chipOn'], st['labels'], st['on']))
    check('초3 위클리 — 주차 카드와 책 제목 표시', st['weekCards'] > 0 and st['weekTitleCount'] > 0 and st['count'].startswith('초3 위클리'), (st['weekCards'], st['weekTitleCount'], st['count']))

    # ---------- 3) 중등 → 중등 위클리 (기본) ----------
    click_chip(page, '중등')
    st = state(page)
    check("'중등' 칩 → 서브탭 '중등 위클리 | 중등 베스트' · 기본 중등 위클리",
          st['chipOn'] == '중등' and st['labels'] == ['중등 위클리', '중등 베스트'] and st['on'] == '중등 위클리' and st['selected'] == ['weekly'],
          (st['chipOn'], st['labels'], st['on']))
    check('중등 위클리 — 월 12개 · Plan 3개 · 주차 카드에 책 표시',
          (not st['panelHidden']) and st['months'] == 12 and st['plans'] == ['Plan 1', 'Plan 2', 'Plan 3']
          and st['weekCards'] > 0 and st['weekTitleCount'] > 0 and st['count'].startswith('중등 위클리 · Plan'),
          (st['months'], st['plans'], st['weekCards'], st['weekTitleCount'], st['count'], st['weekTitles']))
    check('중등 위클리 — 제목에 책 이름이 실제로 보임', any(len(t) > 1 for t in st['weekTitles']), st['weekTitles'])
    page.screenshot(path=f'{SHOT}/ko-mid-{TAG}-02-jungdeung-weekly.png')
    # Plan 1·2·3 모두 책이 있는지
    plan_ok = True
    plan_detail = []
    for pn in (1, 2, 3):
        page.click('#wkPlans .wk-plan[data-plan="%d"]' % pn)
        page.wait_for_timeout(450)
        s2 = state(page)
        plan_detail.append((pn, s2['weekTitleCount'], s2['count']))
        plan_ok = plan_ok and s2['weekTitleCount'] > 0 and s2['planOn'] == 'Plan %d' % pn
    check('중등 위클리 — Plan 1·2·3 모두 책이 뜸', plan_ok, plan_detail)

    # ---------- 4) 중등 베스트 ----------
    page.click('#koSubTabs .ko-subtab[data-sub="best"]')
    page.wait_for_timeout(700)
    st = state(page)
    check("'중등 베스트' 클릭 → 선택 베스트 · 5권씩 베스트 카드와 책 제목 표시",
          st['on'] == '중등 베스트' and st['selected'] == ['best'] and st['chipOn'] == '중등'
          and st['bstCards'] > 0 and st['bstTitleCount'] > 0 and '중등 베스트 — ' in st['count'] and st['gridHidden'] and not st['weeksHidden'],
          (st['on'], st['bstCards'], st['bstTitleCount'], st['count'], st['bstTitles']))
    page.screenshot(path=f'{SHOT}/ko-mid-{TAG}-03-jungdeung-best.png')
    # 같은 '중등' 칩을 다시 눌러도 서브탭 유지
    click_chip(page, '중등')
    st2 = state(page)
    check('이미 보는 학년 칩(중등)을 다시 눌러도 베스트 서브탭 유지', st2['on'] == '중등 베스트' and st2['bstCards'] > 0, (st2['on'], st2['bstCards']))

    # ---------- 5) 중3이상 → 중3이상 위클리 ----------
    click_chip(page, '중3이상')
    st = state(page)
    check("'중3이상' 칩 → 서브탭 '중3이상 위클리 | 중3이상 베스트' · 기본 중3이상 위클리",
          st['chipOn'] == '중3이상' and st['labels'] == ['중3이상 위클리', '중3이상 베스트'] and st['on'] == '중3이상 위클리' and st['selected'] == ['weekly'],
          (st['chipOn'], st['labels'], st['on']))
    check('중3이상 위클리 — 월 12개 · Plan 1·2 · 주차 카드에 책 표시',
          (not st['panelHidden']) and st['months'] == 12 and st['plans'] == ['Plan 1', 'Plan 2']
          and st['weekCards'] > 0 and st['weekTitleCount'] > 0 and st['count'].startswith('중3이상 위클리 · Plan'),
          (st['months'], st['plans'], st['weekCards'], st['weekTitleCount'], st['count'], st['weekTitles']))
    check('중3이상 위클리 — 제목에 책 이름이 실제로 보임', any(len(t) > 1 for t in st['weekTitles']), st['weekTitles'])
    page.screenshot(path=f'{SHOT}/ko-mid-{TAG}-04-jung3-weekly.png')
    page.click('#wkPlans .wk-plan[data-plan="2"]')
    page.wait_for_timeout(450)
    s2 = state(page)
    check('중3이상 위클리 — Plan 2에도 책이 뜸', s2['weekTitleCount'] > 0 and s2['planOn'] == 'Plan 2', (s2['weekTitleCount'], s2['count']))

    # ---------- 6) 중3이상 베스트 ----------
    page.click('#koSubTabs .ko-subtab[data-sub="best"]')
    page.wait_for_timeout(700)
    st = state(page)
    check("'중3이상 베스트' 클릭 → 선택 베스트 · 베스트 카드와 책 제목 표시",
          st['on'] == '중3이상 베스트' and st['selected'] == ['best'] and st['chipOn'] == '중3이상'
          and st['bstCards'] > 0 and st['bstTitleCount'] > 0 and '중3이상 베스트 — ' in st['count'] and st['gridHidden'] and not st['weeksHidden'],
          (st['on'], st['bstCards'], st['bstTitleCount'], st['count'], st['bstTitles']))
    page.screenshot(path=f'{SHOT}/ko-mid-{TAG}-05-jung3-best.png')

    # ---------- 7) 초1 서브탭·전체 칩 그대로 ----------
    click_chip(page, '초1')
    st = state(page)
    check("'초1' 칩 → 서브탭 '초1 위클리 | 초1 베스트' · 기본 위클리",
          st['chipOn'] == '초1' and st['labels'] == ['초1 위클리', '초1 베스트'] and st['on'] == '초1 위클리' and st['weekTitleCount'] > 0,
          (st['labels'], st['on'], st['weekTitleCount']))
    page.click('#koSubTabs .ko-subtab[data-sub="best"]')
    page.wait_for_timeout(650)
    st = state(page)
    check("'초1 베스트' 클릭 → 베스트 카드 표시", st['on'] == '초1 베스트' and st['bstCards'] > 0 and '초1 베스트 — ' in st['count'], (st['on'], st['bstCards'], st['count']))

    click_chip(page, '전체')
    st = state(page)
    check("'전체' 칩 → 서브탭 숨김 · 한글책 전체 그리드(카드 표시)",
          st['chipOn'] == '전체' and st['subHidden'] and (not st['gridHidden']) and st['cards'] > 0,
          (st['chipOn'], st['subHidden'], st['gridHidden'], st['cards'], st['count']))
    page.screenshot(path=f'{SHOT}/ko-mid-{TAG}-06-all.png')

    # ---------- 8) 360px 폭에서도 칩 잘림 없음 ----------
    page.set_viewport_size({'width': 360, 'height': 800})
    page.wait_for_timeout(500)
    st = state(page)
    check('360px 폭에서도 칩 9개 한 줄 · 잘림 없음', layout_ok(st), (st['chipTops'], st['rowRight'], st['cr'], st['barScroll'], st['barClient'], st['chipClipped']))
    page.screenshot(path=f'{SHOT}/ko-mid-{TAG}-07-chips-360.png')
    page.set_viewport_size({'width': 390, 'height': 844})
    page.wait_for_timeout(400)

    # ---------- 9) 영어책 서브탭은 그대로 ----------
    page.click('#libLangSwitch button[data-lib-lang="en"]')
    page.wait_for_timeout(800)
    st = state(page)
    check('영어책 탭 서브탭은 그대로 단계별 → 베스트 · 기본 베스트',
          st['labels'] == ['단계별', '베스트'] and st['on'] == '베스트' and st['bstCards'] > 0,
          (st['labels'], st['on'], st['bstCards']))
    page.click('#libLangSwitch button[data-lib-lang="ko"]')
    page.wait_for_timeout(800)
    st = state(page)
    check('한글책 복귀 — 그 아이 학년 위클리(초3)와 서브탭 복원', st['chipOn'] == '초3' and st['labels'] == ['초3 위클리', '초3 베스트'] and st['on'] == '초3 위클리',
          (st['chipOn'], st['labels'], st['on']))

    check('콘솔 오류 0', len(errors) == 0, errors[:3])
    b.close()

ok = sum(1 for r in results if r['ok'])
print('[%s] %d/%d PASS' % (TAG, ok, len(results)))
if ok != len(results):
    sys.exit(1)
