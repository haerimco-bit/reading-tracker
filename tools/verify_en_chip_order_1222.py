#!/usr/bin/env python3
"""2026-12-22 검증 — 책나무 영어책 카테고리 칩 순서에서 '지식책'을 '소설' 옆(소설 다음)으로 이동.
   기대 순서: 그림책 · 그림책같은리더스 · 리더스 · 챕터북 · 소설 · 지식책 · 전체
   기존 영어책 서브탭(단계별 | 베스트), 단계 칩(J0…전체), 베스트·단계별 필터 동작은 그대로인지 확인한다.

사용:
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/serve_and_run.py 8848 \
        python3 tools/verify_en_chip_order_1222.py http://127.0.0.1:8848/index.html local
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/verify_en_chip_order_1222.py \
        https://haerimco-bit.github.io/reading-tracker/index.html live
"""
import os
import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8848/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'local'
SHOT = '/workspace/reading-tracker-screenshots'
os.makedirs(SHOT, exist_ok=True)
PW = os.environ.get('NUJYUNE_LIBRARY_PASSWORD', '')
if not PW:
    sys.exit('NUJYUNE_LIBRARY_PASSWORD 가 비어 있습니다')
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
EXPECTED = ['그림책', '그림책같은리더스', '리더스', '챕터북', '소설', '지식책', '전체']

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
      const box = document.querySelector('#catChips');
      const btns = [...box.querySelectorAll('.chip')];
      const rects = btns.map(b => b.getBoundingClientRect());
      const sub = document.querySelector('#koSubTabs');
      const subBtns = [...sub.querySelectorAll('.ko-subtab')];
      return {
        chips: btns.map(b => b.textContent.trim()),
        lefts: rects.map(r => Math.round(r.left)),
        tops: rects.map(r => Math.round(r.top)),
        chipOn: (box.querySelector('.chip.on') || {}).textContent || '',
        subHidden: sub.hidden,
        subLabels: subBtns.map(b => b.textContent.trim()),
        subOn: (sub.querySelector('.ko-subtab.on') || {}).textContent || '',
        stageHidden: document.querySelector('#enStageChips').hidden,
        stageChips: [...document.querySelectorAll('#enStageChips .chip')].map(c => c.textContent.trim()),
        stageOn: (document.querySelector('#enStageChips .chip.on') || {}).textContent || '',
        count: (document.querySelector('#libCount') || {}).textContent || '',
        cards: document.querySelectorAll('#bookGrid .book').length,
        bstCards: document.querySelectorAll('#wkWeeks .bst-group').length,
        gridHidden: document.querySelector('#bookGrid').hidden,
        weeksHidden: document.querySelector('#wkWeeks').hidden
      };
    }""")


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='ko-KR')
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    print('[%s] %s' % (TAG, URL))
    login(page)

    # ---------- 1) 영어책 칩 순서 ----------
    page.click('#libLangSwitch button[data-lib-lang="en"]')
    page.wait_for_timeout(800)
    st = state(page)
    check('영어책 카테고리 칩 순서 = 그림책 · 그림책같은리더스 · 리더스 · 챕터북 · 소설 · 지식책 · 전체', st['chips'] == EXPECTED, st['chips'])
    idx = {c: i for i, c in enumerate(st['chips'])}
    check("'지식책'이 '소설' 바로 다음(옆)에 위치", idx.get('지식책', -1) == idx.get('소설', -2) + 1 and idx.get('소설', -1) >= 0, (idx.get('소설'), idx.get('지식책')))
    check("'지식책'이 '그림책같은리더스'·'리더스'·'챕터북' 뒤로 이동", idx['지식책'] > max(idx['그림책같은리더스'], idx['리더스'], idx['챕터북']), idx)
    check("'전체' 칩이 맨 끝", st['chips'][-1] == '전체' and st['chips'].count('전체') == 1, st['chips'])
    # 같은 줄에 놓인 칩들은 왼쪽부터 순서대로
    for row_top in sorted(set(st['tops'])):
        row = [i for i in range(len(st['chips'])) if st['tops'][i] == row_top]
        row_lefts = [st['lefts'][i] for i in row]
        check(f'칩 줄(top {row_top}) 왼쪽→오른쪽 순서 일치', row_lefts == sorted(row_lefts), [st['chips'][i] for i in row])
    # 390px 폰 폭에서는 칩 줄이 가로 스크롤 — 오른쪽 끝까지 밀어 '소설 · 지식책 · 전체'가 보이게 한 뒤 촬영
    page.evaluate("() => { const b = document.querySelector('#catChips'); b.scrollLeft = b.scrollWidth; }")
    page.wait_for_timeout(300)
    page.screenshot(path=f'{SHOT}/en-chip-order-{TAG}-01-default.png')
    page.evaluate("() => { const b = document.querySelector('#catChips'); b.scrollLeft = 0; }")
    page.wait_for_timeout(200)

    # ---------- 2) 기본 상태 유지 ----------
    check("기본 선택 칩은 그대로 '그림책'(첫 칩)", st['chipOn'] == '그림책', (st['chipOn'], st['count']))
    check('서브탭은 단계별 | 베스트 그대로 · 기본 베스트 · 단계 칩 숨김',
          (not st['subHidden']) and st['subLabels'] == ['단계별', '베스트'] and st['subOn'] == '베스트' and st['stageHidden'] and st['gridHidden'] and (not st['weeksHidden']) and st['bstCards'] > 0,
          (st['subHidden'], st['subLabels'], st['subOn'], st['stageHidden'], st['bstCards']))
    best_default_cards = st['bstCards']

    # ---------- 3) 소설 · 지식책 칩 클릭 시 필터 동작 ----------
    for label in ['소설', '지식책']:
        page.click('#catChips .chip >> nth=%d' % idx[label])
        page.wait_for_timeout(700)
        s = state(page)
        check(f"'{label}' 칩 클릭 → 선택 표시 · 베스트 카드 표시 · 서브탭 유지",
              s['chipOn'] == label and s['bstCards'] > 0 and s['gridHidden'] and (not s['weeksHidden']) and (not s['subHidden']) and s['subOn'] == '베스트',
              (s['chipOn'], s['bstCards'], s['count']))
        if label == '지식책':
            page.evaluate("() => { const b = document.querySelector('#catChips'); b.scrollLeft = b.scrollWidth; }")
            page.wait_for_timeout(250)
            page.screenshot(path=f'{SHOT}/en-chip-order-{TAG}-02-jisik-best.png')
            jisik_best_cards = s['bstCards']

            # 단계별 서브탭 → J단계 칩(J… → 전체), 기본 전체
            page.click('#koSubTabs .ko-subtab[data-sub="stage"]')
            page.wait_for_timeout(700)
            sc = state(page)
            chips = sc['stageChips']
            check("'지식책' 단계별 → 단계 칩 표시 · 맨 끝 전체 · 기본 전체 선택",
                  (not sc['stageHidden']) and chips and chips[-1] == '전체' and sc['stageOn'] == '전체' and sc['subOn'] == '단계별' and sc['cards'] > 0,
                  (chips, sc['stageOn'], sc['subOn'], sc['count']))
            check('단계 칩 J… 오름차순', all(c.startswith('J') for c in chips[:-1]) and [int(c[1:]) for c in chips[:-1]] == sorted(int(c[1:]) for c in chips[:-1]), chips)
            page.screenshot(path=f'{SHOT}/en-chip-order-{TAG}-03-jisik-stage.png')

            pick = chips[0]
            page.click('#enStageChips .chip[data-stage="%s"]' % pick)
            page.wait_for_timeout(600)
            s2 = state(page)
            check(f"단계 칩 '{pick}' 선택 → 그 단계만 필터 · 카운트에 단계 표기",
                  s2['stageOn'] == pick and pick in s2['count'] and 0 < s2['cards'] <= sc['cards'],
                  (s2['stageOn'], s2['count'], s2['cards'], sc['cards']))

            # 베스트 복귀 → 지식책 베스트 카드 수 그대로
            page.click('#koSubTabs .ko-subtab[data-sub="best"]')
            page.wait_for_timeout(700)
            s3 = state(page)
            check("'지식책' 베스트 복귀 → 베스트 카드 수·선택 칩 유지",
                  s3['subOn'] == '베스트' and s3['stageHidden'] and s3['gridHidden'] and s3['bstCards'] == jisik_best_cards and s3['chipOn'] == '지식책',
                  (s3['subOn'], s3['bstCards'], jisik_best_cards, s3['chipOn']))

    # ---------- 4) 전체 칩에서도 순서·서브탭 동작 유지 ----------
    page.click('#catChips .chip >> nth=%d' % idx['전체'])
    page.wait_for_timeout(700)
    sa = state(page)
    check("'전체' 칩 → 전체 보기 · 서브탭 유지 · 맨 끝 전체의 왼쪽 이웃이 지식책",
          sa['chipOn'] == '전체' and sa['chips'] == EXPECTED and (not sa['subHidden']) and sa['bstCards'] > 0 and sa['chips'][-2] == '지식책',
          (sa['chipOn'], sa['chips'], sa['bstCards']))
    page.screenshot(path=f'{SHOT}/en-chip-order-{TAG}-04-all.png')

    # ---------- 5) 한글책 칩은 그대로 ----------
    page.click('#libLangSwitch button[data-lib-lang="ko"]')
    page.wait_for_timeout(800)
    ko = state(page)
    check('한글책 칩은 그대로 초1~초6 · 중등 · 중3이상 · 전체',
          ko['chips'] == ['초1', '초2', '초3', '초4', '초5', '초6', '중등', '중3이상', '전체'], ko['chips'])

    check('콘솔 오류 0', len(errors) == 0, errors[:3])
    b.close()

ok = sum(1 for r in results if r['ok'])
print('[%s] %d/%d PASS' % (TAG, ok, len(results)))
if ok != len(results):
    sys.exit(1)
