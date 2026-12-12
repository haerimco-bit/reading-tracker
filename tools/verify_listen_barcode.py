#!/usr/bin/env python3
"""집중듣기 바코드(#btnListenBarcode)·ISBN 입력 검증 — 390×844 로컬

사용: python3 tools/serve_and_run.py 8830 python3 tools/verify_listen_barcode.py 8830
"""
import json, os, sys
from playwright.sync_api import sync_playwright

PORT = sys.argv[1] if len(sys.argv) > 1 else '8830'
URL = f'http://127.0.0.1:{PORT}/index.html'
SHOT = '/workspace/reading-tracker-screenshots'
os.makedirs(SHOT, exist_ok=True)
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

STATE = {'v': 1, 'seeded': True, 'reads': [], 'custom': [], 'notes': [], 'bookPages': {},
         'owned': [], 'listening': [], 'customVideos': [], 'challenges': {}, 'reading': []}

out = {}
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
    page.wait_for_timeout(1200)

    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(700)
    page.click('#bugTabs .bug-tab[data-tab="listen"]')
    page.wait_for_timeout(900)

    out['initial'] = page.evaluate("""() => {
      const btn = document.querySelector('#btnListenBarcode');
      const svg = btn && btn.querySelector('svg.bar-svg');
      const cs = svg ? getComputedStyle(svg) : null;
      const wrap = document.querySelector('#listenCamWrap');
      const r = e => { const b = e.getBoundingClientRect(); return {x:+b.x.toFixed(1), y:+b.y.toFixed(1), w:+b.width.toFixed(1), h:+b.height.toFixed(1)}; };
      return {exists: !!btn, visible: btn ? !!(btn.offsetWidth||btn.offsetHeight) : null,
              svg: !!svg, svgW: cs && cs.width, aria: btn && btn.getAttribute('aria-label'),
              btnBox: btn && r(btn), camWrap: !!wrap, camHidden: wrap ? wrap.hidden : null,
              video: !!document.querySelector('#listenCam'), stopBtn: !!document.querySelector('#btnListenStopCam'),
              torch: !!document.querySelector('#btnListenTorch')};
    }""")
    page.locator('#bugListenSearchCard').screenshot(path=f'{SHOT}/local-listen-search-card.png')

    # 카메라 토글
    page.click('#btnListenBarcode')
    page.wait_for_timeout(1500)
    out['cam_open'] = page.evaluate("""() => {
      const w = document.querySelector('#listenCamWrap');
      const v = document.querySelector('#listenCam');
      return {hidden: w ? w.hidden : null, h: w ? Math.round(w.getBoundingClientRect().height) : null,
              hint: ((document.querySelector('#listenCamWrap .cam-hint-overlay')||{}).textContent||'').trim(),
              live: !!(document.querySelector('#listenCamWrap .cam-viewport')||{}).classList?.contains('live'),
              srcStream: v ? !!v.srcObject : null};
    }""")
    page.screenshot(path=f'{SHOT}/local-listen-cam-open.png')
    page.click('#btnListenBarcode')   # 다시 눌러 닫기
    page.wait_for_timeout(700)
    out['cam_toggled_off'] = page.evaluate("() => ({hidden: document.querySelector('#listenCamWrap').hidden})")
    page.click('#btnListenBarcode')
    page.wait_for_timeout(1200)
    page.click('#btnListenStopCam')
    page.wait_for_timeout(500)
    out['cam_stop_btn'] = page.evaluate("() => ({hidden: document.querySelector('#listenCamWrap').hidden})")

    # ISBN 자동 인식 → 분 입력 패널 (목록에 있는 영어책)
    page.fill('#bugListenQ', '9780061234767')
    page.wait_for_timeout(2200)
    out['isbn_local'] = page.evaluate("""() => {
      const panel = document.querySelector('#bugListenPickPanel');
      return {panelOpen: panel ? !panel.hidden : null,
              title: ((document.querySelector('#bugListenPickTitle')||{}).textContent||'').trim(),
              q: (document.querySelector('#bugListenQ')||{}).value,
              toast: ((document.querySelector('.toast.show')||{}).textContent||'').trim()};
    }""")
    page.screenshot(path=f'{SHOT}/local-listen-isbn-pick.png')

    # 엔터로 ISBN 조회 (다른 영어책)
    page.fill('#bugListenQ', '')
    page.wait_for_timeout(400)
    page.fill('#bugListenQ', '9780061234743')
    page.press('#bugListenQ', 'Enter')
    page.wait_for_timeout(2200)
    out['isbn_enter'] = page.evaluate("""() => ({
      panelOpen: !document.querySelector('#bugListenPickPanel').hidden,
      title: (document.querySelector('#bugListenPickTitle')||{}).textContent.trim(),
      q: (document.querySelector('#bugListenQ')||{}).value})""")

    # 목록에 없는 ISBN → 안내 토스트만 (새 책 등록 줄은 2026-12-12 제거)
    page.fill('#bugListenQ', '')
    page.wait_for_timeout(300)
    page.fill('#bugListenQ', '9791234567897')
    page.press('#bugListenQ', 'Enter')
    page.wait_for_timeout(9000)
    out['isbn_unknown'] = page.evaluate("""() => ({
      panelOpen: !document.querySelector('#bugListenPickPanel').hidden,
      newBox: !!document.querySelector('#bugListenNewBookBox'),
      openNewBtn: !!document.querySelector('#btnOpenListenNewBook'),
      q: (document.querySelector('#bugListenQ')||{}).value,
      toast: ((document.querySelector('.toast.show')||{}).textContent||'').trim(),
      count: (document.querySelector('#bugListenBookResults')||{}).textContent.trim().slice(0,90)})""")
    page.screenshot(path=f'{SHOT}/local-listen-isbn-unknown.png')

    out['pageerrors'] = errs[:5]
    out['console_errors'] = cerrs[:8]
    b.close()

print(json.dumps(out, ensure_ascii=False, indent=1))
