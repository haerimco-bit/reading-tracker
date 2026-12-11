#!/usr/bin/env python3
"""라이브 검증 — 빌드 202612111544
1) 책벌레 → 영어책: #bugArBox 없음, 콘솔 오류 0 → bug-en-no-ar-live.png
2) 목록에 없는 책(api 있음) 등록 화면: 제목/저자/AR칸 없이 단계 칩만 → bug-en-notfound-live.png
3) 집중듣기 새 책 등록 제목 자동 채움
"""
import json, os, sys
from playwright.sync_api import sync_playwright

V = sys.argv[1] if len(sys.argv) > 1 else '202612111544'
URL = f'https://haerimco-bit.github.io/reading-tracker/index.html?v={V}'
SHOT = '/workspace/reading-tracker-screenshots'
os.makedirs(SHOT, exist_ok=True)
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

out = {'build': V}
with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                        is_mobile=True, has_touch=True)
    page = ctx.new_page()
    errs, cerrs, bad = [], [], []
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.on('console', lambda m: cerrs.append(m.text) if m.type == 'error' else None)
    page.on('response', lambda r: bad.append((r.status, r.url)) if r.status >= 400 else None)
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1500)

    # 1) 책벌레 → 영어책
    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(700)
    page.click('#bugTabs .bug-tab[data-tab="english"]')
    page.wait_for_timeout(900)
    out['english_tab'] = page.evaluate("""() => ({
      build: (window.BUILD || ''),
      arBox: !!document.querySelector('#bugArBox'),
      arInput: !!document.querySelector('#bugArInput'),
      arBadge: !!document.querySelector('#bugArConvertedBadge'),
      arBtn: !!document.querySelector('#btnBugRegisterAr'),
      arText: document.body.innerText.includes('AR ➔'),
      title: document.querySelector('#bugSectionTitle').textContent,
      searchBox: !!document.querySelector('#bugSearchInput')
    })""")
    page.screenshot(path=f'{SHOT}/bug-en-no-ar-live.png', full_page=True)

    # 2) 목록에 없는 책 등록 화면 (api 있는 경우)
    page.evaluate("""() => showResult(null, { notFound: true, isbn: '9788956600000',
      api: { title: 'A Little Star', author: 'Haerim Jo', cover: null, source: 'Google Books', pages: 40 } })""")
    page.wait_for_timeout(700)
    out['notfound_with_api'] = page.evaluate("""() => ({
      nTitle: !!document.querySelector('#nTitle'),
      nAuthor: !!document.querySelector('#nAuthor'),
      nSearch: !!document.querySelector('#nSearch'),
      nAr: !!document.querySelector('#nAr'),
      arWord: document.querySelector('#bugSearchResults').innerText.includes('AR'),
      chips: document.querySelectorAll('#nLevelPick .chip').length,
      chipLabels: [...document.querySelectorAll('#nLevelPick .chip')].slice(0, 3).map(c => c.textContent.trim()),
      who: document.querySelectorAll('#bugSearchResults .who-btn').length
    })""")
    page.screenshot(path=f'{SHOT}/bug-en-notfound-live.png', full_page=True)

    # 3) 집중듣기 새 책 등록 제목 자동 채움
    page.click('#bugTabs .bug-tab[data-tab="listen"]')
    page.wait_for_timeout(800)
    page.fill('#bugListenQ', 'Dog Man')
    page.click('#btnOpenListenNewBook')
    page.wait_for_timeout(700)
    out['listen_prefill'] = page.evaluate("""() => ({
      title: document.querySelector('#bugNewListenTitle').value,
      open: document.querySelector('#bugListenNewBookBox').open
    })""")
    page.screenshot(path=f'{SHOT}/bug-listen-newbook-prefill-live.png', full_page=True)

    out['pageerrors'] = errs
    out['console_errors'] = cerrs
    out['http_errors'] = bad
    b.close()

print(json.dumps(out, ensure_ascii=False, indent=2))
