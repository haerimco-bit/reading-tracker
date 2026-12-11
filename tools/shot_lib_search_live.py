#!/usr/bin/env python3
"""라이브 검증 — 책나무 검색창 돋보기(#btnLibSearch) 390×844

사용: python3 tools/shot_lib_search_live.py 202612111525
"""
import json, os, sys
from playwright.sync_api import sync_playwright

BUILD = sys.argv[1] if len(sys.argv) > 1 else '202612111525'
URL = f'https://haerimco-bit.github.io/reading-tracker/index.html?v={BUILD}'
SHOT = '/workspace/reading-tracker-screenshots'
os.makedirs(SHOT, exist_ok=True)
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

STATE = {'v': 1, 'seeded': True, 'reads': [], 'custom': [], 'notes': [], 'bookPages': {},
         'owned': [], 'listening': [], 'customVideos': [], 'challenges': {}, 'reading': []}

out = {'url': URL}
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
    page.wait_for_timeout(1500)

    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(1000)

    def probe(tag):
        return page.evaluate("""(tag) => {
          const btn = document.querySelector('#btnLibSearch');
          const bar = document.querySelector('#btnLibBarcode');
          const svg = btn && btn.querySelector('svg.search-svg');
          const cs = btn ? getComputedStyle(btn) : null;
          const scs = svg ? getComputedStyle(svg) : null;
          const r = e => { const b = e.getBoundingClientRect(); return {x:+b.x.toFixed(1), y:+b.y.toFixed(1), w:+b.width.toFixed(1), h:+b.height.toFixed(1)}; };
          return {tag, exists: !!btn, visible: btn ? !!(btn.offsetWidth||btn.offsetHeight) : null,
                  svg: !!svg, svgW: scs && scs.width, svgH: scs && scs.height, color: cs && cs.color,
                  btnBox: btn && r(btn), barHidden: bar ? bar.hidden : null,
                  count: (document.querySelector('#libCount')||{}).textContent||'',
                  cards: document.querySelectorAll('#bookGrid > *').length};
        }""", tag)

    out['build_in_page'] = page.evaluate("() => window.BUILD || [...document.querySelectorAll('script')].map(s=>s.src).find(s=>s.indexOf('app.js')>=0)")
    out['ko_initial'] = probe('한글책')
    page.locator('.search-row').screenshot(path=f'{SHOT}/lib-search-ico-live-row-ko.png')

    page.fill('#q', '마녀')
    page.click('#btnLibSearch')
    page.wait_for_timeout(800)
    out['ko_after_click'] = probe('한글책 클릭 검색')
    page.screenshot(path=f'{SHOT}/lib-search-ico-live.png')
    page.locator('.search-row').screenshot(path=f'{SHOT}/lib-search-ico-live-row-ko-filled.png')
    page.fill('#q', '')
    page.wait_for_timeout(600)

    page.click('#libLangSwitch button[data-lib-lang="video"]')
    page.wait_for_timeout(1200)
    out['video_initial'] = probe('영어영상')
    page.locator('.search-row').screenshot(path=f'{SHOT}/lib-search-ico-live-row-video.png')
    page.fill('#q', 'Bark')
    page.click('#btnLibSearch')
    page.wait_for_timeout(800)
    out['video_after_click'] = probe('영어영상 클릭 검색')
    page.screenshot(path=f'{SHOT}/lib-search-ico-live-video.png')

    page.click('#libLangSwitch button[data-lib-lang="ko"]')
    page.wait_for_timeout(800)
    page.fill('#q', '9788952786357')
    page.click('#btnLibSearch')
    page.wait_for_timeout(2000)
    out['isbn'] = page.evaluate("""() => {
      const m=document.querySelector('#modal'), s=document.querySelector('#sheet');
      return {modalOpen: m ? !m.hidden : null,
              title: s ? ((s.querySelector('.result-head .t')||{}).textContent||'') : '',
              scanMsg: ((document.querySelector('#libScanMsg')||{}).textContent||'')};
    }""")
    page.screenshot(path=f'{SHOT}/lib-search-ico-live-isbn.png')

    out['pageerrors'] = errs[:5]
    out['console_errors'] = cerrs[:8]
    b.close()

print(json.dumps(out, ensure_ascii=False, indent=1))
