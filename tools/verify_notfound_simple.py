#!/usr/bin/env python3
"""목록에 없는 책 등록 화면 단순화 검증 — 390×844 로컬

- notFound(api 있음): 제목/저자/제목찾기/AR 입력칸 없음, 단계 칩·은우·지우만
- 저장 시 api.title·api.author 그대로, 고른 단계(JK면 한글책)로 등록
- 집중듣기 '목록에 없는 책 새로 등록' 열면 검색어가 제목칸에 채워짐

사용: python3 tools/serve_and_run.py 8832 python3 tools/verify_notfound_simple.py 8832
"""
import json, os, sys
from playwright.sync_api import sync_playwright

PORT = sys.argv[1] if len(sys.argv) > 1 else '8832'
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
    page.wait_for_timeout(500)
    page.click('#bugTabs .bug-tab[data-tab="english"]')
    page.wait_for_timeout(500)

    # 1) api 있는 notFound
    page.evaluate("""() => showResult(null, { notFound: true, isbn: '9780000000001',
      api: { title: 'The Blue Rocket', author: 'Kim Lee', cover: null, source: 'Google Books', pages: 32 } })""")
    page.wait_for_timeout(500)
    out['with_api'] = page.evaluate("""() => ({
      nTitle: !!document.querySelector('#nTitle'),
      nAuthor: !!document.querySelector('#nAuthor'),
      nSearch: !!document.querySelector('#nSearch'),
      nAr: !!document.querySelector('#nAr'),
      arText: document.querySelector('#bugSearchResults').innerText.includes('AR'),
      chips: document.querySelectorAll('#nLevelPick .chip').length,
      who: document.querySelectorAll('#bugSearchResults .who-btn').length,
      titleShown: document.querySelector('#bugSearchResults .result-head .t').textContent,
      authorShown: document.querySelector('#bugSearchResults .result-head .a').textContent
    })""")
    page.screenshot(path=f'{SHOT}/local-notfound-with-api.png', full_page=True)

    # 단계 JK4 고르고 지우 읽음 → 등록
    page.click('#nLevelPick .chip[data-level="JK4"]')
    page.click('#bugSearchResults .who-btn[data-who="jiu"]')
    page.wait_for_timeout(200)
    out['picked'] = page.evaluate("() => document.querySelector('#nLevelPick .chip.on').dataset.level")
    page.click('#nSave')
    page.wait_for_timeout(800)
    out['saved_with_api'] = page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('chaeknamu.state.v1'));
      const c = (s.custom || [])[s.custom.length - 1];
      return { custom: c, reads: (s.reads || []).slice(-1) };
    }""")

    # 2) api 없는 notFound
    page.evaluate("() => { try { ui.bookDetail = null; renderBugBookTab(); } catch (e) {} }")
    page.wait_for_timeout(300)
    page.evaluate("() => showResult(null, { notFound: true, isbn: '9780000000002' })")
    page.wait_for_timeout(400)
    out['no_api'] = page.evaluate("""() => ({
      nTitle: !!document.querySelector('#nTitle'),
      nAuthor: !!document.querySelector('#nAuthor'),
      nSearch: !!document.querySelector('#nSearch'),
      nAr: !!document.querySelector('#nAr'),
      chips: document.querySelectorAll('#nLevelPick .chip').length
    })""")
    page.screenshot(path=f'{SHOT}/local-notfound-no-api.png', full_page=True)
    # 제목 채우고 J3으로 등록
    page.fill('#nTitle', 'My Own Book')
    page.fill('#nAuthor', 'Someone')
    page.click('#nLevelPick .chip[data-level="J3"]')
    page.click('#nSave')
    page.wait_for_timeout(800)
    out['saved_no_api'] = page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('chaeknamu.state.v1'));
      const c = (s.custom || [])[s.custom.length - 1];
      return { custom: c };
    }""")

    # 3) 집중듣기 새 책 등록 제목 자동 채움
    page.click('#bugTabs .bug-tab[data-tab="listen"]')
    page.wait_for_timeout(600)
    page.fill('#bugListenQ', 'Dog Man')
    page.click('#btnOpenListenNewBook')
    page.wait_for_timeout(600)
    out['listen_prefill'] = page.evaluate("""() => ({
      value: document.querySelector('#bugNewListenTitle').value,
      open: document.querySelector('#bugListenNewBookBox').open
    })""")
    page.screenshot(path=f'{SHOT}/local-listen-newbook-prefill.png', full_page=True)

    # 4) 책벌레 영어책 화면 AR 카드 여전히 없음
    page.click('#bugTabs .bug-tab[data-tab="english"]')
    page.wait_for_timeout(400)
    out['english'] = page.evaluate("() => ({ arBox: !!document.querySelector('#bugArBox'), nAr: !!document.querySelector('#nAr') })")

    out['pageerrors'] = errs
    out['console_errors'] = cerrs
    b.close()

print(json.dumps(out, ensure_ascii=False, indent=2))
