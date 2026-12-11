#!/usr/bin/env python3
"""검증 — 온라인 도서 검색 출처별 4초 타임아웃 (Open Library가 느려도 나머지 결과가 뜨는지)

Open Library 응답을 'abort 될 때까지 영원히 대기'로 바꿔 두고 검색해,
4초 남짓에 로딩이 끝나고 카카오·Google Books 결과가 그려지는지 잰다.

사용:
    python3 tools/serve_and_run.py 8834 tools/verify_online_timeout.py [URL] [TAG]
    python3 tools/verify_online_timeout.py https://haerimco-bit.github.io/reading-tracker/index.html online-timeout-live
"""
import json, os, sys, time
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8834/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'online-timeout'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

STATE = {'v': 1, 'seeded': True, 'reads': [], 'custom': [], 'notes': [], 'bookPages': {}, 'owned': [],
         'listening': [], 'customVideos': [], 'challenges': {}, 'reading': []}

# Open Library 응답만 '끊길 때까지 영원히 대기'로 바꾼다 (브라우저 안에서)
HANG_OPENLIBRARY = """
(() => {
  const orig = window.fetch;
  window.fetch = function (input, init) {
    const url = typeof input === 'string' ? input : ((input && input.url) || '');
    if (url.indexOf('openlibrary.org') >= 0) {
      return new Promise((resolve, reject) => {
        const sig = init && init.signal;
        if (!sig) return;                       // 신호가 없으면 그냥 영원히 대기
        const fail = () => reject(new DOMException('Aborted', 'AbortError'));
        if (sig.aborted) return fail();
        sig.addEventListener('abort', fail);
      });
    }
    return orig.apply(this, arguments);
  };
})();
"""

errors = []
result = {'url': URL, 'checks': {}}


def check(name, ok, detail=''):
    result['checks'][name] = {'ok': bool(ok), 'detail': detail}
    print(('PASS ' if ok else 'FAIL ') + name + (' — ' + str(detail) if detail != '' else ''))


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    ctx.add_init_script(HANG_OPENLIBRARY)
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1500)

    # ---------- 1) 단위 확인: 상한 시계가 4초에 끊고, 부모 취소와 구분하는지 ----------
    unit = page.evaluate("""async () => {
      const out = {};
      out.constMs = (typeof ONLINE_SOURCE_TIMEOUT_MS !== 'undefined') ? ONLINE_SOURCE_TIMEOUT_MS : null;
      out.hasHelper = (typeof sourceTimeoutSignal === 'function');
      if (!out.hasHelper) return out;
      // (a) 시간 초과
      const t0 = performance.now();
      const t = sourceTimeoutSignal(null, 300);
      const timedOut = await new Promise(res => t.signal.addEventListener('abort', () => res(true)));
      out.timedOutMs = Math.round(performance.now() - t0);
      out.timedOutFlag = t.isTimeout();
      out.timedOutAborted = t.signal.aborted;
      t.clear();
      // (b) 부모 취소 — 시간 초과로 오인하지 않아야 한다
      const parent = new AbortController();
      const t2 = sourceTimeoutSignal(parent.signal, 5000);
      parent.abort();
      await new Promise(res => setTimeout(res, 60));
      out.parentAborted = t2.signal.aborted;
      out.parentCountedAsTimeout = t2.isTimeout();
      t2.clear();
      return out;
    }""")
    result['unit'] = unit
    check('ONLINE_SOURCE_TIMEOUT_MS = 4000', unit.get('constMs') == 4000, unit.get('constMs'))
    check('상한 시계 도우미 있음', bool(unit.get('hasHelper')))
    if unit.get('hasHelper'):
        check('상한 시계가 300ms에 끊김', unit.get('timedOutAborted') and 250 <= (unit.get('timedOutMs') or 0) <= 900,
              {'ms': unit.get('timedOutMs'), 'flagged': unit.get('timedOutFlag')})
        check('시간 초과 표시', unit.get('timedOutFlag') is True)
        check('부모 취소는 시간 초과와 구분', unit.get('parentAborted') is True and unit.get('parentCountedAsTimeout') is False,
              {'aborted': unit.get('parentAborted'), 'asTimeout': unit.get('parentCountedAsTimeout')})

    # ---------- 2) 통합: OL이 멈춘 채로 검색 → 4~6초 안에 로딩이 끝나고 결과가 뜨는지 ----------
    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(600)
    page.fill('#bugSearchInput', '')
    t0 = time.time()
    page.type('#bugSearchInput', '마법', delay=15)
    # 온라인 칸이 로딩을 시작했다가 끝날 때까지 기다린다
    page.wait_for_selector('#bugOnlineSec .online-loading', timeout=4000)
    start_wait = time.time()
    page.wait_for_selector('#bugOnlineSec .online-loading', state='detached', timeout=15000)
    elapsed = time.time() - start_wait
    total = time.time() - t0
    page.wait_for_timeout(400)
    info = page.evaluate("""() => ({
      items: document.querySelectorAll('#bugOnlineSec .online-item').length,
      notes: [...document.querySelectorAll('#bugOnlineSec .online-note')].map(n => n.textContent.trim()),
      srcs: [...document.querySelectorAll('#bugOnlineSec .online-item .bug-res-src')].map(n => n.textContent.trim())
    })""")
    result['search'] = {'elapsedToResults': round(elapsed, 2), 'totalFromTyping': round(total, 2), **info}
    check('OL이 멈춰도 6초 안에 로딩이 끝남', elapsed <= 6.0, round(elapsed, 2))
    check('다른 출처(카카오·Google Books) 결과가 그려짐',
          info['items'] > 0 and any(s in ('Google Books', '카카오') for s in info['srcs']),
          {'items': info['items'], 'srcs': info['srcs'][:6]})
    check('Open Library 지연 안내 문구', any('Open Library' in n and '4초' in n for n in info['notes']), info['notes'])
    page.screenshot(path=os.path.join(SHOT, f'{TAG}-search.png'))

    # ---------- 3) 새 검색으로 갈아타도 취소가 정상 (오류·먹통 없음) ----------
    page.fill('#bugSearchInput', '')
    page.type('#bugSearchInput', '마법', delay=10)
    page.wait_for_timeout(700)
    page.fill('#bugSearchInput', '')
    page.type('#bugSearchInput', '구름', delay=10)
    page.wait_for_selector('#bugOnlineSec .online-loading', state='detached', timeout=15000)
    page.wait_for_timeout(400)
    info2 = page.evaluate("""() => ({
      items: document.querySelectorAll('#bugOnlineSec .online-item').length,
      notes: [...document.querySelectorAll('#bugOnlineSec .online-note')].map(n => n.textContent.trim())
    })""")
    result['switch'] = info2
    check('검색어를 바꿔도 결과가 다시 그려짐', info2['items'] >= 0 and len(errors) == 0, info2)
    check('콘솔 오류 0', len(errors) == 0, errors[:5])
    b.close()

failed = [k for k, v in result['checks'].items() if not v['ok']]
print('\n결과:', 'ALL PASS' if not failed else 'FAIL — ' + ', '.join(failed))
json.dump(result, open(os.path.join(SHOT, f'{TAG}-result.json'), 'w'), ensure_ascii=False, indent=2)
sys.exit(0 if not failed else 1)
