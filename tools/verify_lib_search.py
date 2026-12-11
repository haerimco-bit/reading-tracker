#!/usr/bin/env python3
"""책나무 검색창 돋보기(#btnLibSearch) 로컬 검증 — 390×844

사용: python3 tools/serve_and_run.py 8823 tools/verify_lib_search.py [포트]
"""
import json, os, sys
from playwright.sync_api import sync_playwright

PORT = sys.argv[1] if len(sys.argv) > 1 else '8823'
URL = f'http://127.0.0.1:{PORT}/index.html'
SHOT = '/workspace/reading-tracker-screenshots'
os.makedirs(SHOT, exist_ok=True)
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

STATE = {'v': 1, 'seeded': True, 'reads': [], 'custom': [], 'notes': [], 'bookPages': {},
         'owned': [], 'listening': [], 'customVideos': [], 'challenges': {}, 'reading': []}

out = {}
with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                        is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}"
                        % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    errs, cerrs = [], []
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.on('console', lambda m: cerrs.append(m.text) if m.type == 'error' else None)
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1200)

    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(900)

    def probe(tag):
        return page.evaluate("""(tag) => {
          const btn = document.querySelector('#btnLibSearch');
          const bar = document.querySelector('#btnLibBarcode');
          const q = document.querySelector('#q');
          const svg = btn && btn.querySelector('svg.search-svg');
          const r = e => { if (!e) return null; const b = e.getBoundingClientRect();
            return {x: +b.x.toFixed(1), y: +b.y.toFixed(1), w: +b.width.toFixed(1), h: +b.height.toFixed(1)}; };
          const cs = btn ? getComputedStyle(btn) : null;
          const scs = svg ? getComputedStyle(svg) : null;
          return {tag, exists: !!btn, btnHidden: btn ? btn.hidden : null,
                  btnVisible: btn ? !!(btn.offsetWidth || btn.offsetHeight) : null,
                  svg: !!svg, svgW: scs ? scs.width : null, svgH: scs ? scs.height : null,
                  color: cs ? cs.color : null, btnBox: r(btn), barBox: r(bar), barHidden: bar ? bar.hidden : null,
                  qBox: r(q), aria: btn ? btn.getAttribute('aria-label') : null,
                  count: (document.querySelector('#libCount') || {}).textContent || '',
                  gridCards: document.querySelectorAll('#bookGrid .bk-card, #bookGrid .book-card, #bookGrid > *').length,
                  sheetOpen: !!document.querySelector('.sheet.on, .sheet.show, #bookSheet.on, #bookSheet:not([hidden])')};
        }""", tag)

    out['ko_initial'] = probe('ko')
    page.locator('.search-row').screenshot(path=f'{SHOT}/local-lib-search-row-ko.png')

    # 클릭 검색 — 한글책
    page.fill('#q', '마녀')
    page.click('#btnLibSearch')
    page.wait_for_timeout(700)
    out['ko_after_click'] = probe('ko-click')
    out['ko_titles'] = page.evaluate("() => [...document.querySelectorAll('#bookGrid .bk-title, #bookGrid .bk-t')].slice(0,4).map(e=>e.textContent.trim().slice(0,40))")
    page.screenshot(path=f'{SHOT}/local-lib-search-result-ko.png')
    page.fill('#q', '')
    page.wait_for_timeout(500)

    # 영어영상 탭 — 돋보기만 남고 바코드는 숨김
    page.click('#libLangSwitch button[data-lib-lang="video"]')
    page.wait_for_timeout(900)
    out['video_initial'] = probe('video')
    page.locator('.search-row').screenshot(path=f'{SHOT}/local-lib-search-row-video.png')
    page.fill('#q', 'Bark')
    page.click('#btnLibSearch')
    page.wait_for_timeout(700)
    out['video_after_click'] = probe('video-click')
    out['video_titles'] = page.evaluate("() => [...document.querySelectorAll('#bookGrid .rv-title, #bookGrid .bk-title')].slice(0,5).map(e=>e.textContent.trim().slice(0,40))")
    page.screenshot(path=f'{SHOT}/local-lib-search-result-video.png')

    # 한글책 탭 복귀 + ISBN 검색
    page.click('#libLangSwitch button[data-lib-lang="ko"]')
    page.wait_for_timeout(700)
    page.fill('#q', '9788952786357')
    page.click('#btnLibSearch')
    page.wait_for_timeout(1500)
    out['isbn_after_click'] = page.evaluate("""() => {
      const m = document.querySelector('#modal');
      const sheet = document.querySelector('#sheet');
      return {modalOpen: m ? !m.hidden : null,
              title: sheet ? (sheet.querySelector('.result-head .t') || {}).textContent || '' : '',
              scanMsg: (document.querySelector('#libScanMsg') || {}).textContent || ''};
    }""")
    page.screenshot(path=f'{SHOT}/local-lib-search-isbn.png')

    out['pageerrors'] = errs[:5]
    out['console_errors'] = cerrs[:5]
    b.close()

print(json.dumps(out, ensure_ascii=False, indent=1))
