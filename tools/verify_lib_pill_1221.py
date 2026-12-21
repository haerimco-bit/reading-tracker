#!/usr/bin/env python3
"""2026-12-21 검증 — 책나무 검색창이 흰색 알약형(#ffffff + 1px #ece7de + 그림자)으로 선명하게 보이고
스크롤 중에도 상단 헤더 아래 sticky 로 유지되는지 (배경 덮개 ::before 가 알약을 가리지 않는지 픽셀 확인).

사용:
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/serve_and_run.py 8842 \
        python3 tools/verify_lib_pill_1221.py http://127.0.0.1:8842/index.html local
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/verify_lib_pill_1221.py \
        https://haerimco-bit.github.io/reading-tracker/index.html live
"""
import json
import os
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8842/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'local'
SHOT = '/workspace/reading-tracker-screenshots'
os.makedirs(SHOT, exist_ok=True)
PW = os.environ.get('NUJYUNE_LIBRARY_PASSWORD', '')
if not PW:
    sys.exit('NUJYUNE_LIBRARY_PASSWORD 가 비어 있습니다')
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

results, errors = [], []


def check(name, ok, detail=''):
    results.append({'name': name, 'ok': bool(ok), 'detail': str(detail)[:400]})
    print(('  PASS ' if ok else '  FAIL ') + name + (('  — ' + str(detail)[:300]) if detail != '' else ''))


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='ko-KR')
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='load')
    page.wait_for_selector('#authGate', state='visible', timeout=20000)
    page.fill('#authPass', PW)
    page.click('#authSubmit')
    page.wait_for_function("() => !document.body.classList.contains('auth-locked')", timeout=60000)
    page.wait_for_timeout(1200)
    print('[%s] %s' % (TAG, URL))

    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(900)

    sty = page.evaluate("""() => {
      const row = document.querySelector('#view-library .search-row');
      const st = document.querySelector('#view-library .search-sticky');
      const cr = getComputedStyle(row), cs = getComputedStyle(st), cb = getComputedStyle(st, '::before');
      return {
        row: {bg: cr.backgroundColor, radius: cr.borderTopLeftRadius, bw: cr.borderTopWidth, bc: cr.borderTopColor,
              sh: cr.boxShadow, w: Math.round(row.getBoundingClientRect().width), h: Math.round(row.getBoundingClientRect().height)},
        sticky: {pos: cs.position, top: cs.top, z: cs.zIndex,
                 topPx: Math.round(st.getBoundingClientRect().top + window.scrollY)},
        before: {content: cb.content, bg: cb.backgroundColor, pos: cb.position, z: cb.zIndex},
      };
    }""")
    check('책나무 검색창이 #ffffff 알약(999px) + 테두리 1px #ece7de + 그림자',
          sty['row']['bg'] == 'rgb(255, 255, 255)' and sty['row']['radius'] == '999px'
          and sty['row']['bw'] == '1px' and sty['row']['bc'] == 'rgb(236, 231, 222)'
          and '0px 2px 8px' in sty['row']['sh'], sty['row'])
    check('바깥 래퍼 .search-sticky 가 sticky · top 고정 · z-index 25',
          sty['sticky']['pos'] == 'sticky' and sty['sticky']['z'] == '25', sty['sticky'])
    check('배경 덮개 ::before 는 래퍼에 있고 페이지 배경색(#f6f6f3)',
          sty['before']['content'] not in ('none', 'normal') and sty['before']['bg'] == 'rgb(246, 246, 243)', sty['before'])

    # ------------- 픽셀 확인: 검색창 알약이 실제로 하얗게 보이는가 -------------
    el = page.locator('#view-library .search-row')
    el_path = f'{SHOT}/lib-searchpill-{TAG}.png'
    el.screenshot(path=el_path)
    im = Image.open(el_path).convert('RGB')
    w, h = im.size
    px = im.load()
    # 알약 안쪽(글자 없는 가장자리 안쪽 띠) 하얀 픽셀 비율
    white = total = 0
    for y in range(int(h * 0.12), int(h * 0.30)):
        for x in range(int(w * 0.08), int(w * 0.60)):
            r, g, b_ = px[x, y]
            total += 1
            if r >= 252 and g >= 252 and b_ >= 252:
                white += 1
    ratio = white / max(1, total)
    # 카드 모서리 바깥(래퍼 ::before 덮개)은 한지색 #f6f6f3
    corner = px[2, 2]
    check('픽셀: 알약 안쪽이 하얗다 (흰 픽셀 비율 ≥ 95%)', ratio >= 0.95, f'{white}/{total} = {ratio:.3f}')
    check('픽셀: 모서리 바깥은 한지색 #f6f6f3 덮개', abs(corner[0] - 246) <= 3 and abs(corner[1] - 246) <= 3 and abs(corner[2] - 243) <= 3, corner)
    # 테두리 선이 배경과 구분되는지: 상단 중앙 근처에서 흰색(255)과 테두리(#ece7de) 사이 차이
    mid_x = w // 2
    border_col = [px[mid_x, y] for y in range(0, 6)]
    check('픽셀: 상단 테두리(#ece7de 계열)와 흰 알약이 구분됨', any(c[0] < 250 and c[1] < 246 for c in border_col), border_col)

    # ------------- 전체 화면 스크린샷 (책나무 첫 화면) -------------
    page.screenshot(path=f'{SHOT}/lib-pill-fixed-{TAG}.png')
    page.locator('#view-library .search-row').screenshot(path=f'{SHOT}/searchbar-lib-fixed-{TAG}.png')

    # ------------- 스크롤 후에도 헤더 아래 sticky + 흰색 유지 -------------
    page.evaluate('window.scrollTo(0, 700)')
    page.wait_for_timeout(500)
    after = page.evaluate("""() => {
      const st = document.querySelector('#view-library .search-sticky');
      const top = document.querySelector('.topbar');
      const r = st.getBoundingClientRect(), tr = top.getBoundingClientRect();
      const row = document.querySelector('#view-library .search-row');
      return {stTop: r.top, topbarBottom: tr.bottom, rowBg: getComputedStyle(row).backgroundColor,
              sy: window.scrollY};
    }""")
    check('스크롤 700px 후에도 검색줄이 헤더 바로 아래에 고정',
          after['sy'] > 500 and abs(after['stTop'] - after['topbarBottom']) <= 3, after)
    page.screenshot(path=f'{SHOT}/lib-pill-fixed-scrolled-{TAG}.png')
    el2_path = f'{SHOT}/lib-searchpill-scrolled-{TAG}.png'
    page.locator('#view-library .search-row').screenshot(path=el2_path)
    im2 = Image.open(el2_path).convert('RGB')
    w2, h2 = im2.size
    px2 = im2.load()
    white2 = sum(1 for y in range(int(h2 * 0.12), int(h2 * 0.30)) for x in range(int(w2 * 0.08), int(w2 * 0.60))
                 if all(c >= 252 for c in px2[x, y]))
    tot2 = (int(h2 * 0.30) - int(h2 * 0.12)) * (int(w2 * 0.60) - int(w2 * 0.08))
    check('스크롤 중에도 알약이 하얗게 유지 (흰 픽셀 ≥ 95%)', white2 / max(1, tot2) >= 0.95, f'{white2}/{tot2}')

    errors = [e for e in errors if 'favicon' not in e]
    check('콘솔 오류 0', len(errors) == 0, errors[:4])
    b.close()

failed = [r for r in results if not r['ok']]
print('\n결과:', 'ALL PASS' if not failed else 'FAIL — ' + ', '.join(r['name'] for r in failed))
json.dump({'url': URL, 'checks': results, 'errors': errors},
          open(f'{SHOT}/verify-lib-pill-{TAG}.json', 'w'), ensure_ascii=False, indent=1)
sys.exit(0 if not failed else 1)
