#!/usr/bin/env python3
"""2026-12-22 검증 — 책나무 > 영어책 > 단계별 의 단계 칩 순서 J0·J1·…·전체 (전체 칩을 맨 끝으로).
   기본 선택(전체=ui.enStage '')과 필터 동작은 그대로인지 함께 확인한다.

사용:
    python3 tools/serve_and_run.py 8847 python3 tools/verify_en_stage_all_last_1222.py http://127.0.0.1:8847/index.html local
    python3 tools/verify_en_stage_all_last_1222.py https://haerimco-bit.github.io/reading-tracker/index.html live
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
    page.click('.tabbar button[data-view=\"library\"]')
    page.wait_for_timeout(800)


def stage_state(page):
    return page.evaluate("""() => {
      const box = document.querySelector('#enStageChips');
      const btns = [...box.querySelectorAll('.chip')];
      const rects = btns.map(b => b.getBoundingClientRect());
      return {
        hidden: box.hidden,
        chips: btns.map(b => b.textContent.trim()),
        stages: btns.map(b => b.dataset.stage),
        on: (box.querySelector('.chip.on') || {}).textContent || null,
        onStage: (box.querySelector('.chip.on') || {}).dataset ? (box.querySelector('.chip.on') || {}).dataset.stage : null,
        selected: btns.filter(b => b.getAttribute('aria-selected') === 'true').map(b => b.dataset.stage),
        lefts: rects.map(r => Math.round(r.left)),
        tops: rects.map(r => Math.round(r.top)),
        count: (document.querySelector('#libCount') || {}).textContent || '',
        cards: document.querySelectorAll('#bookGrid .book').length,
        subOn: (document.querySelector('#koSubTabs .ko-subtab.on') || {}).textContent || ''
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

    page.click('#libLangSwitch button[data-lib-lang=\"en\"]')
    page.wait_for_timeout(800)
    page.click('#koSubTabs .ko-subtab[data-sub=\"stage\"]')
    page.wait_for_timeout(800)

    st = stage_state(page)
    chips = st['chips']
    stages = st['stages']
    check('단계별 화면 열림 · 단계 칩 표시', (not st['hidden']) and st['subOn'] == '단계별' and len(chips) >= 2, (st['subOn'], chips))
    check('칩 순서가 J… → 전체 (전체가 맨 끝)', chips[-1] == '전체' and stages[-1] == '' and all(c.startswith('J') for c in chips[:-1]) and len([c for c in chips if c == '전체']) == 1, chips)
    check('J단계는 오름차순', [int(s[1:]) for s in stages[:-1]] == sorted(int(s[1:]) for s in stages[:-1]), stages)
    # 같은 줄에 있을 때 전체 칩이 가장 오른쪽
    same_row = [i for i in range(len(chips)) if abs(st['tops'][i] - st['tops'][0]) <= 2]
    if len(same_row) > 1:
        check('같은 줄에서 전체 칩이 가장 오른쪽', st['lefts'][-1] >= max(st['lefts'][i] for i in same_row[:-1]), (st['tops'], st['lefts']))
    check('기본 선택은 그대로 전체 (ui.enStage \'\') — 전체 칩 on · 필터 없음', st['on'] == '전체' and st['selected'] == [''] and ' · J' not in st['count'] and st['cards'] > 0, (st['on'], st['selected'], st['count'], st['cards']))
    page.screenshot(path=f'{SHOT}/en-stage-all-last-{TAG}-01-stage-default.png')
    all_cards = st['cards']

    # J단계 하나 고르기 → 그 단계만
    pick = chips[0]
    page.click('#enStageChips .chip[data-stage=\"%s\"]' % pick)
    page.wait_for_timeout(700)
    st2 = stage_state(page)
    check('J단계 칩 선택 → 그 단계만 표시', st2['on'] == pick and st2['count'].find(' · ' + pick) >= 0 and 0 < st2['cards'] <= all_cards, (pick, st2['count'], st2['cards']))
    page.screenshot(path=f'{SHOT}/en-stage-all-last-{TAG}-02-stage-j.png')

    # 맨 끝 전체 칩 → 전체 복원
    page.click('#enStageChips .chip[data-stage=\"\"]')
    page.wait_for_timeout(700)
    st3 = stage_state(page)
    check('맨 끝 전체 칩 선택 → 전체 목록 복원', st3['on'] == '전체' and st3['cards'] == all_cards and ' · J' not in st3['count'], (st3['on'], st3['cards'], all_cards, st3['count']))

    # 다른 베스트 카테고리에서도 맨 끝이 전체
    chips0 = st3['chips']
    idx = [i for i, c in enumerate(chips0) if c.replace(' ', '') == '전체']
    # 카테고리 칩(책나무 langs 아래)에서 베스트 카테고리 하나 고르기
    cat_labels = page.evaluate("() => [...document.querySelectorAll('#catChips .chip')].map(c => c.textContent.trim())")
    for label in ['지식책', '리더스']:
        cand = [i for i, c in enumerate(cat_labels) if c.replace(' ', '') == label.replace(' ', '')]
        if not cand:
            continue
        page.click('#catChips .chip >> nth=%d' % cand[0])
        page.wait_for_timeout(700)
        page.click('#koSubTabs .ko-subtab[data-sub=\"stage\"]')
        page.wait_for_timeout(700)
        s = stage_state(page)
        check(f"'{label}' 카테고리에서도 전체 칩이 맨 끝 · 기본 전체 선택", s['chips'][-1] == '전체' and s['on'] == '전체' and ' · J' not in s['count'] and s['cards'] > 0, (s['chips'], s['on'], s['count']))
        break

    check('콘솔 오류 0', len(errors) == 0, errors[:3])
    b.close()

ok = sum(1 for r in results if r['ok'])
print('[%s] %d/%d PASS' % (TAG, ok, len(results)))
if ok != len(results):
    sys.exit(1)
