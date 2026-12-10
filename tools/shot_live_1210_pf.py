#!/usr/bin/env python3
"""라이브 확인 컷 — 하단 책벌레 아이콘(연노랑 책) · 포트폴리오 상단 스위치

사용:
    python3 tools/shot_live_1210_pf.py [빌드번호]
"""
import json, os, sys
from playwright.sync_api import sync_playwright

BUILD = sys.argv[1] if len(sys.argv) > 1 else '202612102148'
URL = f'https://haerimco-bit.github.io/reading-tracker/index.html?v={BUILD}'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    errs = []

    # 1) 책벌레 화면 + 하단 탭 (아이콘 확인용)
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1400)
    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(900)
    page.locator('.tabbar').screenshot(path=f'{SHOT}/live-nav-bar.png')
    page.screenshot(path=f'{SHOT}/live-scan.png')
    page.screenshot(path=f'{SHOT}/live-scan-full.png', full_page=True)
    icon = page.evaluate("""() => {
        const svg = document.querySelector('.tabbar button[data-view="scan"] .nav-ico svg');
        const r = [...svg.querySelectorAll('rect')];
        return {body: getComputedStyle(r[0]).fill, spine: getComputedStyle(r[1]).fill, line: getComputedStyle(r[2]).fill,
                pill: getComputedStyle(document.querySelector('.tabbar button[data-view="scan"] .nav-ico')).backgroundColor};
    }""")
    print('live icon:', json.dumps(icon, ensure_ascii=False))

    # 2) 포트폴리오 상단
    page.click('.tabbar button[data-view="portfolio"]')
    page.wait_for_timeout(1000)
    bar = page.evaluate("""() => {
        const b = document.querySelector('.pf-main-bar'), s = document.querySelector('.pf-mode-switch');
        const br = b.getBoundingClientRect(), sr = s.getBoundingClientRect();
        return {names: !!document.querySelector('.pf-main-bar #pfMainName, .pf-main-bar .pf-main-name'),
                barMid: br.x + br.width / 2, swMid: sr.x + sr.width / 2,
                btns: [...s.querySelectorAll('.pf-mode-btn')].map(e => [e.textContent.trim(), Math.round(e.getBoundingClientRect().width)])};
    }""")
    print('live portfolio bar:', json.dumps(bar, ensure_ascii=False))
    page.screenshot(path=f'{SHOT}/live-portfolio.png')
    page.locator('.pf-main-bar').screenshot(path=f'{SHOT}/live-portfolio-bar.png')
    print('console errors:', len(errs), errs[:3])
    ctx.close()
    b.close()
