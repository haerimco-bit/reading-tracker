#!/usr/bin/env python3
"""포트폴리오 상단 스위치 — 폭별 가운데 정렬·보기 모드 확인

사용:
    python3 tools/serve_and_run.py 8819 python3 tools/verify_pf_topbar.py [URL]
"""
import json, os, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8819/index.html'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

fails = []


def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail else ''))
    if not ok:
        fails.append(name)


def measure(page):
    return page.evaluate("""() => {
        const bar = document.querySelector('.pf-main-bar');
        const sw = document.querySelector('.pf-mode-switch');
        const btns = [...document.querySelectorAll('.pf-mode-switch .pf-mode-btn')];
        const r = bar.getBoundingClientRect(), s = sw.getBoundingClientRect();
        return {
            nameInBar: !!document.querySelector('.pf-main-bar #pfMainName, .pf-main-bar .pf-main-name'),
            nameTexts: [...bar.querySelectorAll('*')].map(e => e.textContent.trim()).filter(t => t === '은우' || t === '지우'),
            barMid: r.x + r.width / 2, swMid: s.x + s.width / 2,
            swW: s.width, barW: r.width,
            btnW: btns.map(b => Math.round(b.getBoundingClientRect().width)),
            btns: btns.map(b => b.textContent.trim()),
            overflow: document.documentElement.scrollWidth > window.innerWidth,
            justify: getComputedStyle(bar).justifyContent
        };
    }""")


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    errs = []

    for w, h in ((390, 844), (360, 800), (900, 900)):
        ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2, is_mobile=w < 500, has_touch=w < 500)
        page = ctx.new_page()
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.goto(URL, wait_until='networkidle')
        page.wait_for_timeout(900)
        page.click('.tabbar button[data-view="portfolio"]')
        page.wait_for_timeout(700)
        m = measure(page)
        check(f'{w}px — 상단 행에 아이 이름 없음', (not m['nameInBar']) and (not m['nameTexts']), m['nameTexts'])
        check(f'{w}px — 스위치 가운데 (bar {m["barMid"]:.0f} / switch {m["swMid"]:.0f})', abs(m['barMid'] - m['swMid']) <= 1.5, m['swMid'])
        check(f'{w}px — 스위치 2등분 {m["btnW"]}', len(m['btnW']) == 2 and abs(m['btnW'][0] - m['btnW'][1]) <= 1, m['btnW'])
        check(f'{w}px — 가로 스크롤 없음', not m['overflow'], m['overflow'])
        page.screenshot(path=f'{SHOT}/pf-top-{w}.png', full_page=False)
        page.locator('.pf-main-bar').screenshot(path=f'{SHOT}/pf-bar-{w}.png')

        # 보기 모드 — 스위치가 그대로 가운데이고 보기 본문이 보인다
        page.click('#btnPfView')
        page.wait_for_timeout(700)
        m2 = measure(page)
        view_on = page.evaluate("""() => [document.querySelector('#btnPfView').classList.contains('on'),
            !document.querySelector('#pfViewBody').hidden, document.querySelector('#pfWriteBody').hidden]""")
        check(f'{w}px — 보기 모드 전환 · 스위치 가운데 유지', view_on[0] and view_on[1] and view_on[2] and abs(m2['barMid'] - m2['swMid']) <= 1.5, view_on)
        page.locator('.pf-main-bar').screenshot(path=f'{SHOT}/pf-bar-view-{w}.png')
        ctx.close()

    check('콘솔 오류 0', len(errs) == 0, errs[:5])
    b.close()

print('\n결과:', 'ALL PASS' if not fails else 'FAIL — ' + ', '.join(fails))
sys.exit(0 if not fails else 1)
