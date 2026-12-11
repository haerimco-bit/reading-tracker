#!/usr/bin/env python3
"""라이브 검증 — 집중듣기 바코드(#btnListenBarcode) 390×844

사용: python3 tools/shot_listen_barcode_live.py 202612111530
"""
import json, os, sys
from playwright.sync_api import sync_playwright

BUILD = sys.argv[1] if len(sys.argv) > 1 else '202612111530'
URL = f'https://haerimco-bit.github.io/reading-tracker/index.html?v={BUILD}'
SHOT = '/workspace/reading-tracker-screenshots'
os.makedirs(SHOT, exist_ok=True)
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

STATE = {'v': 1, 'seeded': True, 'reads': [], 'custom': [], 'notes': [], 'bookPages': {},
         'owned': [], 'listening': [], 'customVideos': [], 'challenges': {}, 'reading': []}

out = {'url': URL}
with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV,
                          args=['--no-sandbox', '--use-fake-device-for-media-stream',
                                '--use-fake-ui-for-media-stream'])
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

    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(700)
    page.click('#bugTabs .bug-tab[data-tab="listen"]')
    page.wait_for_timeout(1000)

    out['initial'] = page.evaluate("""() => {
      const btn = document.querySelector('#btnListenBarcode');
      const svg = btn && btn.querySelector('svg.bar-svg');
      const cs = svg ? getComputedStyle(svg) : null;
      const wrap = document.querySelector('#listenCamWrap');
      return {exists: !!btn, visible: btn ? !!(btn.offsetWidth||btn.offsetHeight) : null,
              svg: !!svg, svgW: cs && cs.width, aria: btn && btn.getAttribute('aria-label'),
              camHidden: wrap ? wrap.hidden : null};
    }""")
    page.locator('#bugListenSearchCard').screenshot(path=f'{SHOT}/listen-barcode-live-row.png')

    # 카메라 열기 → 스크린샷(요청 파일)
    page.click('#btnListenBarcode')
    page.wait_for_timeout(1800)
    out['cam_open'] = page.evaluate("""() => {
      const w = document.querySelector('#listenCamWrap');
      return {hidden: w ? w.hidden : null, h: w ? Math.round(w.getBoundingClientRect().height) : null,
              hint: ((document.querySelector('#listenCamWrap .cam-hint-overlay')||{}).textContent||'').trim(),
              stopBtn: !!document.querySelector('#btnListenStopCam')};
    }""")
    page.screenshot(path=f'{SHOT}/listen-barcode-live.png')
    page.locator('#bugListenSearchCard').screenshot(path=f'{SHOT}/listen-barcode-live-cam-card.png')
    page.click('#btnListenStopCam')
    page.wait_for_timeout(600)
    out['cam_stop'] = page.evaluate("() => ({hidden: document.querySelector('#listenCamWrap').hidden})")

    # ISBN 입력 → 분 입력 패널
    page.fill('#bugListenQ', '9780061234767')
    page.wait_for_timeout(2500)
    out['isbn'] = page.evaluate("""() => ({
      panelOpen: !document.querySelector('#bugListenPickPanel').hidden,
      title: (document.querySelector('#bugListenPickTitle')||{}).textContent.trim(),
      toast: ((document.querySelector('.toast.show')||{}).textContent||'').trim()})""")
    page.screenshot(path=f'{SHOT}/listen-barcode-live-isbn.png')

    out['pageerrors'] = errs[:5]
    out['console_errors'] = cerrs[:8]
    b.close()

print(json.dumps(out, ensure_ascii=False, indent=1))
