#!/usr/bin/env python3
"""검증 — 통계 오른쪽 위 권수|쪽수 토글(.topbar-units)을 책나무 위클리 칩(.chip/.chip.on)과 같은 스타일로.

확인:
 1) .topbar-units 외곽 박스(background/border/padding/box-shadow) 제거, inline-flex·gap 6px
 2) 두 버튼 = .chip 룩 (999px 알약 · 순백 바탕 · --line 테두리 · #111 12.5px/700 · 그림자 없음)
 3) 선택 버튼 = .chip.on 룩 (--green(#52525b) 채움 · 흰 글씨 · 800 · 그림자 없음)
 4) 실제 .chip / .chip.on(책나무 위클리 칩)과 계산된 스타일 일치
 5) 권수 ↔ 쪽수 전환 시 수치/차트가 바뀌고 aria-selected 갱신 · 되돌아옴 · 콘솔 에러 0

사용:
    python3 tools/serve_and_run.py 8837 python3 tools/verify_stat_units_chip_1212.py
    python3 tools/verify_stat_units_chip_1212.py https://haerimco-bit.github.io/reading-tracker/index.html?v=... live
"""
import json, os, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8837/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'local'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

errors, checks = [], {}


def check(name, ok, detail=''):
    checks[name] = {'ok': bool(ok), 'detail': str(detail)}
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail != '' else ''))


def styles(page, sel):
    return page.eval_on_selector_all(sel, '''els => els.map(e => {
        const s = getComputedStyle(e);
        return {r: s.borderTopLeftRadius, bg: s.backgroundColor, bd: s.borderTopWidth + ' ' + s.borderStyle + ' ' + s.borderColor,
                color: s.color, fw: s.fontWeight, fs: s.fontSize, pad: s.padding,
                sh: s.boxShadow, disp: s.display, gap: s.gap,
                outerBg: s.backgroundColor, el: (e.textContent || '').trim()};
    })''')


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(900)

    # ---------- 책나무 위클리 칩 기준값 ----------
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(800)
    chip_ref = styles(page, '#catChips .chip')
    chip_on_ref = page.eval_on_selector('#catChips .chip.on', '''e => {const s=getComputedStyle(e);
        return {r:s.borderTopLeftRadius, bg:s.backgroundColor, bd:s.borderColor, color:s.color, fw:s.fontWeight, fs:s.fontSize, sh:s.boxShadow};}''')
    check('기준: 책나무 위클리 칩(.chip/.chip.on) 존재', chip_ref and len(chip_ref) > 1 and bool(chip_on_ref),
          [x['el'] for x in (chip_ref or [])][:4])

    # ---------- 통계 화면 ----------
    page.click('.tabbar button[data-view="stats"]')
    page.wait_for_timeout(900)

    wrap = page.eval_on_selector('.topbar-units', '''e => {const s=getComputedStyle(e);
        return {disp:s.display, gap:s.gap, bg:s.backgroundColor, bw:s.borderTopWidth, bs:s.borderStyle,
                pad:s.padding, sh:s.boxShadow, vis: !e.hidden};}''')
    check('권수|쪽수 토글 보임', wrap['vis'] is True, wrap)
    check('.topbar-units 외곽 박스 제거(투명·테두리 0·패딩 0·그림자 없음)',
          wrap['bg'] == 'rgba(0, 0, 0, 0)' and wrap['bw'] == '0px' and wrap['pad'] == '0px' and wrap['sh'] == 'none',
          wrap)
    # .stat-top-row 가 flex 라서 inline-flex 는 flex 로 "blockify" 되어 계산된다(정상)
    check('.topbar-units inline-flex( flex 컨테이너 안에서 flex 로 계산) · gap 6px',
          wrap['disp'] in ('inline-flex', 'flex') and wrap['gap'] == '6px', [wrap['disp'], wrap['gap']])

    btns = styles(page, '.topbar-units button')
    check('버튼 두 개(권수·쪽수)', len(btns) == 2 and [x['el'] for x in btns] == ['권수', '쪽수'], [x['el'] for x in btns])
    off_btns = [x for x in btns if x['el'] != '권수']  # 선택되지 않은 쪽수 버튼
    check('비선택 버튼 999px 알약 · 순백 바탕 · --line 테두리 · 그림자 없음',
          all(x['r'] == '999px' and x['bg'] == 'rgb(255, 255, 255)' and x['bd'] == '1px solid rgb(230, 221, 208)' and x['sh'] == 'none' for x in off_btns),
          [(x['r'], x['bg'], x['bd'], x['sh']) for x in off_btns])
    check('비선택 버튼 #111 글씨 · 12.5px · 700 · padding 6px 12px',
          all(x['color'] == 'rgb(17, 17, 17)' and x['fs'] == '12.5px' and x['fw'] == '700' and x['pad'] == '6px 12px' for x in off_btns),
          [(x['color'], x['fs'], x['fw'], x['pad']) for x in off_btns])

    on = page.eval_on_selector('.topbar-units button.on', '''e => {const s=getComputedStyle(e);
        return {r:s.borderTopLeftRadius, bg:s.backgroundColor, bd:s.borderColor, color:s.color, fw:s.fontWeight, sh:s.boxShadow, el:e.textContent.trim()};}''')
    check('선택된 권수 = --green(#52525b) 채움 · 흰 글씨 · 800 · 그림자 없음',
          on['bg'] == 'rgb(82, 82, 91)' and on['bd'] == 'rgb(82, 82, 91)' and on['color'] == 'rgb(255, 255, 255)'
          and on['fw'] == '800' and on['sh'] == 'none' and on['r'] == '999px',
          on)

    # 위클리 칩과의 일치
    ref_off = chip_ref[0] if chip_ref else {}
    check('비선택 버튼 ↔ .chip 모서리·바탕·테두리·글씨 일치',
          btns[1]['r'] == ref_off.get('r') and btns[1]['bg'] == ref_off.get('bg')
          and btns[1]['bd'] == ref_off.get('bd') and btns[1]['color'] == ref_off.get('color')
          and btns[1]['fs'] == ref_off.get('fs') and btns[1]['fw'] == ref_off.get('fw') and btns[1]['sh'] == ref_off.get('sh'),
          {'units': {k: btns[1][k] for k in ('r', 'bg', 'bd', 'color', 'fs', 'fw', 'sh')},
           'chip': {k: ref_off.get(k) for k in ('r', 'bg', 'bd', 'color', 'fs', 'fw', 'sh')}})
    # .chip.on 은 굵기를 따로 올리지 않고(.chip 700 유지), 계획서는 선택 칩을 800 으로 지정 → 굵기만 차이
    check('선택 버튼 ↔ .chip.on 모서리·바탕·테두리·글씨색·그림자 일치 (굵기만 800 vs 700)',
          on['r'] == chip_on_ref['r'] and on['bg'] == chip_on_ref['bg'] and on['bd'] == chip_on_ref['bd']
          and on['color'] == chip_on_ref['color'] and on['sh'] == chip_on_ref['sh'],
          {'units_on': {k: on[k] for k in ('r', 'bg', 'bd', 'color', 'fw', 'sh')}, 'chip_on': chip_on_ref})

    # ---------- 전환 동작 ----------
    def snap():
        return page.evaluate('''() => {
            const t = document.body.innerText.replace(/\\s+/g, ' ');
            return {text: t, unit: document.querySelector('.topbar-units button.on')?.textContent.trim(),
                    aria: [...document.querySelectorAll('.topbar-units button')].map(b => b.getAttribute('aria-selected')),
                    bars: [...document.querySelectorAll('.stat-bar, .bar-fill, .kpi b, .stat-kpi b')].slice(0, 8).map(e => e.textContent.trim())};
        }''')

    s_books = snap()
    page.screenshot(path=f'{SHOT}/stat-units-chips-{TAG}-books.png', clip={'x': 0, 'y': 50, 'width': 390, 'height': 200})
    page.locator('.stat-top-row').screenshot(path=f'{SHOT}/stat-top-row-{TAG}.png')

    page.click('.topbar-units button[data-unit="pages"]')
    page.wait_for_timeout(900)
    s_pages = snap()
    page.screenshot(path=f'{SHOT}/stat-units-chips-{TAG}-pages.png', clip={'x': 0, 'y': 50, 'width': 390, 'height': 420})
    check('쪽수 클릭 → 선택 칩 이동(쪽수)·aria-selected 갱신',
          s_pages['unit'] == '쪽수' and s_pages['aria'] == ['false', 'true'], [s_pages['unit'], s_pages['aria']])
    check('쪽수 전환 시 화면 수치/차트가 실제로 바뀜', s_books['text'] != s_pages['text'], 'text changed: %s' % (s_books['text'] != s_pages['text']))

    page.click('.topbar-units button[data-unit="books"]')
    page.wait_for_timeout(900)
    s_back = snap()
    check('권수로 되돌아옴', s_back['unit'] == '권수' and s_back['aria'] == ['true', 'false'] and s_back['text'] == s_books['text'],
          [s_back['unit'], s_back['aria']])

    # 학습 시간 통계로 가면 토글 숨김(기존 동작 유지)
    page.click('.stat-type-switch button[data-stat="time"]')
    page.wait_for_timeout(800)
    hidden = page.eval_on_selector('.topbar-units', 'e => e.hidden && getComputedStyle(e).display === "none"')
    check('학습 시간 통계에서는 토글 숨김 유지', hidden is True, hidden)
    page.click('.stat-type-switch button[data-stat="books"]')
    page.wait_for_timeout(700)
    shown = page.eval_on_selector('.topbar-units', 'e => !e.hidden && getComputedStyle(e).display !== "none"')
    check('책 통계로 오면 토글 다시 보임', shown is True, shown)

    errors = [e for e in errors if 'favicon' not in e]
    check('콘솔 에러 0건', len(errors) == 0, errors)

    open(f'{SHOT}/verify-stat-units-chip-{TAG}.json', 'w').write(
        json.dumps({'url': URL, 'checks': checks, 'errors': errors}, ensure_ascii=False, indent=1))
    fails = [k for k, v in checks.items() if not v['ok']]
    print('\n=== ' + ('ALL PASS' if not fails else 'FAIL: ' + ', '.join(fails)) + f' ({len(checks) - len(fails)}/{len(checks)})')
    b.close()
    sys.exit(1 if fails else 0)
