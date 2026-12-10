#!/usr/bin/env python3
"""하단 탭 '책벌레' 아이콘 — 책 몸통 연노랑 확인 (활성/비활성 · 폰 폭)

사용:
    python3 tools/serve_and_run.py 8821 python3 tools/verify_nav_book_icon.py [URL]
"""
import os, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8821/index.html'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

fails = []


def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail else ''))
    if not ok:
        fails.append(name)


def icon_info(page):
    return page.evaluate("""() => {
        const svg = document.querySelector('.tabbar button[data-view="scan"] .nav-ico svg');
        if (!svg) return {missing: true};
        const rects = [...svg.querySelectorAll('rect')].map(r => ({
            w: +r.getAttribute('width'), h: +r.getAttribute('height'),
            fill: r.getAttribute('fill'), opacity: r.getAttribute('opacity'),
            painted: getComputedStyle(r).fill
        }));
        return {rects, size: [svg.getBoundingClientRect().width, svg.getBoundingClientRect().height]};
    }""")


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    errs = []
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=4, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(700)

    # 기본(책벌레 활성)
    on = icon_info(page)
    body = on['rects'][0]
    check('책 몸통(큰 사각형) fill 연노랑 #fde68a',
          (body['fill'] or '').lower() == '#fde68a' and body['painted'] == 'rgb(253, 230, 138)', body)
    check('책등(왼쪽 기둥)은 currentColor 유지', on['rects'][1]['fill'] == 'currentColor', on['rects'][1])
    check('속지 선은 글자색이 아닌 따뜻한 갈색', on['rects'][2]['fill'] == '#8a5a2b', on['rects'][2])
    check('아이콘 크기 25×25', [round(v) for v in on['size']] == [25, 25], on['size'])
    page.screenshot(path=f'{SHOT}/nav-book-on.png', clip={'x': 0, 'y': 844 - 80, 'width': 390, 'height': 80})
    page.locator('.tabbar').screenshot(path=f'{SHOT}/nav-book-on-bar.png')

    # 다른 탭으로 이동 → 책벌레 비활성
    page.click('.tabbar button[data-view="portfolio"]')
    page.wait_for_timeout(700)
    off = icon_info(page)
    check('비활성일 때도 책 몸통은 연노랑 그대로',
          (off['rects'][0]['fill'] or '').lower() == '#fde68a', off['rects'][0])
    spine_color = page.evaluate("() => getComputedStyle(document.querySelector('.tabbar button[data-view=\\'scan\\'] .nav-ico')).color")
    check('비활성 책등은 탭 글자색을 따름', spine_color == 'rgb(102, 102, 102)', spine_color)
    page.screenshot(path=f'{SHOT}/nav-book-off.png', clip={'x': 0, 'y': 844 - 80, 'width': 390, 'height': 80})
    page.locator('.tabbar').screenshot(path=f'{SHOT}/nav-book-off-bar.png')

    # 좁은 폰
    ctx.close()
    ctx = b.new_context(viewport={'width': 360, 'height': 800}, device_scale_factor=4, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(700)
    page.locator('.tabbar').screenshot(path=f'{SHOT}/nav-book-360-bar.png')
    check('360px 가로 스크롤 없음', not page.evaluate('document.documentElement.scrollWidth > window.innerWidth'))
    ctx.close()

    check('콘솔 오류 0', len(errs) == 0, errs[:5])
    b.close()

print('\n결과:', 'ALL PASS' if not fails else 'FAIL — ' + ', '.join(fails))
sys.exit(0 if not fails else 1)
