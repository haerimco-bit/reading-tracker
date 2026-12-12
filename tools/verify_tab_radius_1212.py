#!/usr/bin/env python3
"""검증 — 탭 버튼 모서리를 알약(999px) → 둥근 네모(10px)로
   책벌레 .bug-tab · 책나무 .lib-lang-switch/.wk-plan · 포트폴리오 .pf-mode-btn · 통계 .stat-type-switch/.stat-cat-switch/.topbar-units

사용:
    python3 tools/serve_and_run.py 8833 python3 tools/verify_tab_radius_1212.py
    python3 tools/verify_tab_radius_1212.py https://haerimco-bit.github.io/reading-tracker/index.html?v=... live
"""
import json, os, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8833/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'local'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

WHITE = 'rgb(255, 255, 255)'
errors, checks = [], {}


def check(name, ok, detail=''):
    checks[name] = {'ok': bool(ok), 'detail': str(detail)}
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail != '' else ''))


def radii(page, sel):
    if page.locator(sel).count() == 0:
        return None
    return page.eval_on_selector_all(sel, '''els => els.map(e => {
        const s = getComputedStyle(e);
        return {r: s.borderTopLeftRadius, bg: s.backgroundColor, color: s.color,
                w: s.fontWeight, fs: s.fontSize, ring: s.boxShadow.slice(0, 34)};
    })''')


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(900)

    # ---------- 책벌레 서브 탭 ----------
    rs = radii(page, '#bugTabs .bug-tab')
    check('책벌레 .bug-tab 네 개 모두 border-radius 10px', rs and len(rs) == 4 and all(x['r'] == '10px' for x in rs),
          [x['r'] for x in rs] if rs else None)
    on = page.eval_on_selector('#bugTabs .bug-tab.on', 'el => {const s=getComputedStyle(el); return [s.backgroundColor, s.color, s.fontWeight, s.boxShadow];}')
    check('책벌레 선택 탭 = 순백 바탕 · 검정 900 · 차콜 링 유지',
          on[0] == WHITE and on[1] == 'rgb(17, 17, 17)' and on[2] == '900' and '82, 82, 91' in on[3], on)
    off = page.eval_on_selector_all('#bugTabs .bug-tab:not(.on)', 'els => els.map(e => {const s=getComputedStyle(e); return [s.backgroundColor, s.color];})')
    check('책벌레 비선택 탭 = 투명 바탕 · #333 글씨 유지', all(x[0] == 'rgba(0, 0, 0, 0)' and x[1] == 'rgb(51, 51, 51)' for x in off), off)
    bar = page.eval_on_selector('#view-scan .bug-nav-bar', 'el => {const s=getComputedStyle(el); return [s.borderTopLeftRadius, s.padding];}')
    check('책벌레 바깥 바는 14px·6px 그대로', bar == ['14px', '6px'], bar)
    page.screenshot(path=f'{SHOT}/radius-scan-{TAG}.png', clip={'x': 0, 'y': 100, 'width': 390, 'height': 200})

    # ---------- 책나무 ----------
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(700)
    rs = radii(page, '#libLangSwitch button')
    check('책나무 .lib-lang-switch 버튼 10px', rs and all(x['r'] == '10px' for x in rs), [x['r'] for x in rs] if rs else None)
    page.click('#libLangSwitch button[data-lib-lang="ko"]')
    page.wait_for_timeout(700)
    rs = radii(page, '.wk-plan')
    check('책나무 Plan 1·2·3 버튼 10px', rs and len(rs) >= 1 and all(x['r'] == '10px' for x in rs), [x['r'] for x in rs] if rs else None)
    page.screenshot(path=f'{SHOT}/radius-library-{TAG}.png', clip={'x': 0, 'y': 100, 'width': 390, 'height': 260})

    # ---------- 포트폴리오 ----------
    page.click('.tabbar button[data-view="portfolio"]')
    page.wait_for_timeout(900)
    rs = radii(page, '.pf-mode-btn')
    check('포트폴리오 .pf-mode-btn 10px', rs and all(x['r'] == '10px' for x in rs), [x['r'] for x in rs] if rs else None)
    page.screenshot(path=f'{SHOT}/radius-portfolio-{TAG}.png', clip={'x': 0, 'y': 60, 'width': 390, 'height': 200})

    # ---------- 통계 ----------
    page.click('.tabbar button[data-view="stats"]')
    page.wait_for_timeout(900)
    rs = radii(page, '.stat-type-switch button')
    check('통계 .stat-type-switch 버튼 10px', rs and all(x['r'] == '10px' for x in rs), [x['r'] for x in rs] if rs else None)
    rs = radii(page, '.stat-cat-switch button')
    check('통계 .stat-cat-switch 버튼 10px', rs is None or all(x['r'] == '10px' for x in rs), [x['r'] for x in rs] if rs else 'none')
    rs = radii(page, '.topbar-units button')
    # 2026-12-12: 권수|쪽수 토글은 탭(10px)이 아니라 책나무 위클리 칩과 같은 알약(999px) 스타일
    check('통계 권수|쪽수 .topbar-units 버튼 알약(999px) — 위클리 칩 스타일',
          rs is None or all(x['r'] == '999px' for x in rs), [x['r'] for x in rs] if rs else 'hidden')
    page.screenshot(path=f'{SHOT}/radius-stats-{TAG}.png', clip={'x': 0, 'y': 60, 'width': 390, 'height': 260})

    errors = [e for e in errors if 'favicon' not in e]
    check('콘솔 에러 0건', len(errors) == 0, errors)

    open(f'{SHOT}/verify-radius-{TAG}.json', 'w').write(json.dumps({'url': URL, 'checks': checks, 'errors': errors}, ensure_ascii=False, indent=1))
    fails = [k for k, v in checks.items() if not v['ok']]
    print('\n=== ' + ('ALL PASS' if not fails else 'FAIL: ' + ', '.join(fails)) + f' ({len(checks) - len(fails)}/{len(checks)})')
    b.close()
    sys.exit(1 if fails else 0)
