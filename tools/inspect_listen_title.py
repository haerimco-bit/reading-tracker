#!/usr/bin/env python3
"""집중듣기 입력 제목/검색창이 다른 탭과 어떻게 다른지 계산 스타일로 비교한다."""
import json, os, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8833/index.html'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

PROPS = ['fontFamily', 'fontSize', 'fontWeight', 'color', 'letterSpacing', 'lineHeight', 'padding',
         'margin', 'backgroundColor', 'borderRadius', 'border', 'boxShadow', 'display', 'gap', 'height']

def snap(page, sel):
    if page.locator(sel).count() == 0:
        return None
    return page.eval_on_selector(sel, '''el => {
        const s = getComputedStyle(el);
        const r = el.getBoundingClientRect();
        const out = {rect: [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]};
        const props = %s;
        for (const p of props) out[p] = s[p];
        return out;
    }''' % json.dumps(PROPS))

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    errs = []
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(800)

    tabs = {'korean': '#bugBookSection .bug-title', 'english': '#bugBookSection .bug-title',
            'listen': '#bugListenSection .bug-title', 'stream': '#bugStreamSection .bug-title'}
    res = {}
    for tab, tsel in tabs.items():
        page.click(f'button.bug-tab[data-tab="{tab}"]')
        page.wait_for_timeout(400)
        title = snap(page, tsel)
        row = snap(page, {'korean': '#bugBookSection .bug-title-row', 'english': '#bugBookSection .bug-title-row',
                          'listen': '#bugListenSection .bug-title-row', 'stream': '#bugStreamSection .bug-title-row'}[tab])
        searchbox = snap(page, {'korean': '#bugBookSection .bug-search-box', 'english': '#bugBookSection .bug-search-box',
                                'listen': '#bugListenSection .bug-search-box', 'stream': '#bugStreamSection .bug-search-box'}[tab])
        searchcard = snap(page, {'korean': '#bugBookSection .bug-search-box', 'english': '#bugBookSection .bug-search-box',
                                 'listen': '#bugListenSearchCard', 'stream': '#bugStreamSearchCard'}[tab])
        timenum = snap(page, '#bugListenTotalDisp')
        res[tab] = {'title': title, 'row': row, 'searchbox': searchbox, 'searchcard': searchcard, 'timenum': timenum}
        page.screenshot(path=f'{SHOT}/inspect-{tab}.png', clip={'x': 0, 'y': 0, 'width': 390, 'height': 600})

    print(json.dumps({'res': res, 'errors': errs}, ensure_ascii=False, indent=1))
    b.close()
