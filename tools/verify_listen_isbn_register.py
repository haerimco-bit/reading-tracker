#!/usr/bin/env python3
"""집중듣기 — 목록에 없는 ISBN을 온라인에서 찾아 새 영어책 등록 후 분 입력 패널이 열리는지.
   외부 API는 응답을 가로채 가짜 Google Books 결과로 검증한다(실제 키·네트워크 불필요).

사용: python3 tools/serve_and_run.py 8833 python3 tools/verify_listen_isbn_register.py 8833
"""
import json, os, sys
from playwright.sync_api import sync_playwright

PORT = sys.argv[1] if len(sys.argv) > 1 else '8833'
URL = f'http://127.0.0.1:{PORT}/index.html'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
STATE = {'v': 1, 'seeded': True, 'reads': [], 'custom': [], 'notes': [], 'bookPages': {},
         'owned': [], 'listening': [], 'customVideos': [], 'challenges': {}, 'reading': []}
FAKE = {"kind": "books#volumes", "totalItems": 1, "items": [{"volumeInfo": {
    "title": "Zack Files 01: Great Grandpa's in the Bathtub", "authors": ["Dan Greenburg"],
    "publisher": "Grosset & Dunlap", "pageCount": 64,
    "imageLinks": {"thumbnail": "covers_video/v0001.webp"}}}]}

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    errs = []
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.route('https://www.googleapis.com/books/v1/volumes**', lambda r: r.fulfill(status=200, content_type='application/json', body=json.dumps(FAKE)))
    page.route('https://openlibrary.org/**', lambda r: r.fulfill(status=200, content_type='application/json', body='{}'))
    page.goto(URL, wait_until='networkidle'); page.wait_for_timeout(1200)
    page.click('.tabbar button[data-view="scan"]'); page.wait_for_timeout(600)
    page.click('#bugTabs .bug-tab[data-tab="listen"]'); page.wait_for_timeout(900)

    page.fill('#bugListenQ', '9780448417592')
    page.press('#bugListenQ', 'Enter')
    page.wait_for_timeout(4000)
    res = page.evaluate("""() => {
      const panel = document.querySelector('#bugListenPickPanel');
      const st = JSON.parse(localStorage.getItem('chaeknamu.state.v1') || '{}');
      const cs = (st.custom || []);
      const c = cs.find(x => (x.isbn13 || '').indexOf('9780448417592') >= 0) || cs[cs.length - 1];
      return {panelOpen: panel ? !panel.hidden : null,
              title: ((document.querySelector('#bugListenPickTitle')||{}).textContent||'').trim(),
              toast: ((document.querySelector('.toast.show')||{}).textContent||'').trim(),
              customCount: cs.length,
              custom: c ? {id: c.id, title: c.title, isbn13: c.isbn13, category: c.category, pages: c.pages, source: c.onlineSource} : null,
              q: (document.querySelector('#bugListenQ')||{}).value};
    }""")
    print(json.dumps({'result': res, 'pageerrors': errs[:3]}, ensure_ascii=False, indent=1))
    b.close()
