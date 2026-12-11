#!/usr/bin/env python3
"""책벌레 → 영어책 화면에서 #bugArBox 제거 검증 — 390×844

사용: python3 tools/serve_and_run.py 8831 python3 tools/verify_no_arbox.py 8831
"""
import json, os, sys
from playwright.sync_api import sync_playwright

PORT = sys.argv[1] if len(sys.argv) > 1 else '8831'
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

    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(600)
    page.click('#bugTabs .bug-tab[data-tab="english"]')
    page.wait_for_timeout(800)

    out['english'] = page.evaluate("""() => ({
      arBox: !!document.querySelector('#bugArBox'),
      arInput: !!document.querySelector('#bugArInput'),
      arBadge: !!document.querySelector('#bugArConvertedBadge'),
      arBtn: !!document.querySelector('#btnBugRegisterAr'),
      arText: document.body.innerText.includes('AR ➔ 잠수네'),
      mainVisible: !document.querySelector('#bugBookMain').hidden,
      searchVisible: !!document.querySelector('#bugSearchInput'),
      title: document.querySelector('#bugSectionTitle') ? document.querySelector('#bugSectionTitle').textContent : null
    })""")
    page.screenshot(path=f'{SHOT}/local-no-ar-english.png', full_page=True)

    # 한글책으로 갔다가 다시 영어책으로 (탭 전환 시 오류 확인)
    page.click('#bugTabs .bug-tab[data-tab="korean"]')
    page.wait_for_timeout(600)
    out['korean'] = page.evaluate("() => ({ arBox: !!document.querySelector('#bugArBox'), title: document.querySelector('#bugSectionTitle').textContent })")
    page.click('#bugTabs .bug-tab[data-tab="english"]')
    page.wait_for_timeout(600)
    out['english_again'] = page.evaluate("() => ({ arBox: !!document.querySelector('#bugArBox') })")

    out['pageerrors'] = errs
    out['console_errors'] = cerrs
    b.close()

print(json.dumps(out, ensure_ascii=False, indent=2))
