#!/usr/bin/env python3
"""2026-12-22 검증 — 책나무 영어책 서브탭 순서 '단계별 | 베스트' (단계별 왼쪽, 베스트 오른쪽).
   기본 선택·동작은 변경 전과 동일(기본 베스트, 베스트 카드/전체 그리드 · 단계별 J칩 · 카테고리 전환 · 한글책 서브탭 그대로).

사용:
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/serve_and_run.py 8846 \
        python3 tools/verify_en_subtabs_order_1222.py http://127.0.0.1:8846/index.html local
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/verify_en_subtabs_order_1222.py \
        https://haerimco-bit.github.io/reading-tracker/index.html live
"""
import os
import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8846/index.html'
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


def subtab_state(page):
    return page.evaluate("""() => {
      const box = document.querySelector('#koSubTabs');
      const btns = [...box.querySelectorAll('.ko-subtab')];
      return {
        hidden: box.hidden,
        labels: btns.map(b => b.textContent.trim()),
        subs: btns.map(b => b.dataset.sub),
        on: (box.querySelector('.ko-subtab.on') || {}).textContent || '',
        selected: btns.filter(b => b.getAttribute('aria-selected') === 'true').map(b => b.dataset.sub),
        lefts: btns.map(b => Math.round(b.getBoundingClientRect().left)),
        chips: [...document.querySelectorAll('#catChips .chip')].map(c => c.textContent.trim()),
        chipOn: (document.querySelector('#catChips .chip.on') || {}).textContent || '',
        stageHidden: document.querySelector('#enStageChips').hidden,
        stageChips: [...document.querySelectorAll('#enStageChips .chip')].map(c => c.textContent.trim()),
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

    # ---------- 1) 영어책 기본 상태 ----------
    page.click('#libLangSwitch button[data-lib-lang="en"]')
    page.wait_for_timeout(800)
    st = subtab_state(page)
    check('영어책 첫 칩(그림책 베스트) 서브탭 — 순서 단계별 → 베스트', st['labels'] == ['단계별', '베스트'] and st['subs'] == ['stage', 'best'], st['labels'])
    check('단계별 버튼이 베스트 버튼 왼쪽에 배치', len(st['lefts']) == 2 and st['lefts'][0] < st['lefts'][1], st['lefts'])
    check('기본 선택은 변경 전과 동일하게 베스트', st['on'] == '베스트' and st['selected'] == ['best'], (st['on'], st['selected']))
    check('기본 상태는 베스트 보기 그대로 — 단계 칩 숨김 · 베스트 카드 표시 · 그리드 숨김',
          st['stageHidden'] and st['gridHidden'] and (not st['weeksHidden']) and st['bstCards'] > 0 and '[0]' not in st['count'] and st['count'].endswith(st['count'].split('중 ')[-1]),
          (st['stageHidden'], st['gridHidden'], st['weeksHidden'], st['bstCards'], st['count']))
    best_cards_default = st['bstCards']
    page.screenshot(path=f'{SHOT}/en-subtab-{TAG}-01-default-best.png')

    # ---------- 2) 단계별 클릭 → J칩 → 베스트 복귀 ----------
    page.click('#koSubTabs .ko-subtab[data-sub="stage"]')
    page.wait_for_timeout(700)
    st2 = subtab_state(page)
    check('단계별 클릭 시 선택이 단계별로 바뀜', st2['on'] == '단계별' and st2['selected'] == ['stage'], (st2['on'], st2['selected']))
    check('단계 칩 열림 (J단계 + 맨 끝 전체)', (not st2['stageHidden']) and st2['stageChips'][-1] == '전체' and any(c.startswith('J') for c in st2['stageChips']), st2['stageChips'])
    check('단계별 카운트 문구 — 범위 · J칩 형식', ('—' in st2['count']) and st2['count'].endswith('권 표시'), st2['count'])
    page.screenshot(path=f'{SHOT}/en-subtab-{TAG}-02-stage.png')

    if len(st2['stageChips']) > 1:
        pick = st2['stageChips'][1]
        page.click('#enStageChips .chip[data-stage="%s"]' % pick)
        page.wait_for_timeout(600)
        st3 = subtab_state(page)
        check('J단계 칩 선택 → 그 단계만 표시', pick in st3['count'] and st3['cards'] > 0 and st3['cards'] <= st2['cards'],
              (pick, st3['count'], st3['cards'], st2['cards']))
    else:
        check('J단계 칩 존재', False, st2['stageChips'])

    page.click('#koSubTabs .ko-subtab[data-sub="best"]')
    page.wait_for_timeout(700)
    st4 = subtab_state(page)
    check('베스트로 복귀 — 선택 베스트 · 단계 칩 숨김 · 베스트 카드 수 복원',
          st4['on'] == '베스트' and st4['stageHidden'] and st4['gridHidden'] and st4['bstCards'] == best_cards_default,
          (st4['on'], st4['stageHidden'], st4['bstCards'], best_cards_default))

    # ---------- 3) 다른 베스트 카테고리·전체에서도 같은 순서 ----------
    for label in ['리더스', '전체']:
        chips = subtab_state(page)['chips']
        idx = [i for i, c in enumerate(chips) if c == label or c.replace(' ', '') == label]
        if not idx:
            continue
        page.click('#catChips .chip >> nth=%d' % idx[0])
        page.wait_for_timeout(650)
        s = subtab_state(page)
        check(f"'{label}' 칩에서도 서브탭 순서 단계별 → 베스트 · 기본 베스트",
              s['labels'] == ['단계별', '베스트'] and s['on'] == '베스트' and s['lefts'][0] < s['lefts'][1],
              (s['labels'], s['on'], s['lefts']))
        if label == '전체':
            page.screenshot(path=f'{SHOT}/en-subtab-{TAG}-03-all-best.png')

    # ---------- 4) 한글책 서브탭은 그대로 ----------
    page.click('#libLangSwitch button[data-lib-lang="ko"]')
    page.wait_for_timeout(800)
    ko = subtab_state(page)
    check('한글책 서브탭은 그대로 초N 위클리 → 초N 베스트 (기본 위클리)',
          ko['labels'] == ['초3 위클리', '초3 베스트'] and ko['on'] == '초3 위클리' and ko['lefts'][0] < ko['lefts'][1],
          (ko['labels'], ko['on']))
    page.screenshot(path=f'{SHOT}/en-subtab-{TAG}-04-ko.png')

    check('콘솔 오류 0', len(errors) == 0, errors[:3])
    b.close()

ok = sum(1 for r in results if r['ok'])
print('[%s] %d/%d PASS' % (TAG, ok, len(results)))
if ok != len(results):
    sys.exit(1)
