#!/usr/bin/env python3
"""검증 — 책나무 표지 원본에 구워진 1~2px 검은 테두리 제거 (위클리 · 베스트 · 그리드)

표지 원본(covers/*.webp, 132×180)의 바깥 1~2px는 RGB 57~120 정도의 어두운 테두리다.
그래서 화면에 그려진 표지의 바깥 고리 밝기와 4px 안쪽 고리 밝기를 비교해
'바깥 고리가 유난히 어둡지 않은지'를 숫자로 확인한다.

사용:
    python3 tools/serve_and_run.py 8831 tools/verify_cover_border.py [URL] [TAG]
    python3 tools/verify_cover_border.py https://haerimco-bit.github.io/reading-tracker/index.html noborder-live
"""
import json, os, re, sys
from playwright.sync_api import sync_playwright
from PIL import Image

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8831/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'covers-noborder'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

COVERS = ['00001', '00002', '00003', '00004', '00005', '00006', '00007', '00008']
STATE = {'v': 1, 'seeded': True, 'reads': [],
         'custom': [{'id': f'cx{i}', 'title': f'직접 등록 표지 {i}', 'level': 'JK3', 'category': '직접 등록',
                     'cover': f'covers/{c}.webp', 'pages': 32} for i, c in enumerate(COVERS)],
         'notes': [], 'bookPages': {}, 'owned': [], 'listening': [], 'customVideos': [],
         'challenges': {}, 'reading': []}

errors = []
result = {'url': URL, 'checks': {}, 'edges': {}}


def check(name, ok, detail=''):
    result['checks'][name] = {'ok': bool(ok), 'detail': str(detail)}
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail != '' else ''))


def rings(path, inset=4):
    """바깥 1px 고리 평균 밝기 vs inset 픽셀 안쪽 고리 평균 (코너 반경만큼은 제외)."""
    im = Image.open(path).convert('L')
    w, h = im.size
    px = im.load()
    m = max(3, int(w * 0.12))  # 둥근 모서리(7px)는 고리에서 뺀다
    outer, inner = [], []
    for x in range(m, w - m):
        for y in (0, h - 1):
            outer.append(px[x, y])
            inner.append(px[x, min(h - 1, inset)] if y == 0 else px[x, max(0, h - 1 - inset)])
    for y in range(m, h - m):
        for x in (0, w - 1):
            outer.append(px[x, y])
            inner.append(px[min(w - 1, inset), y] if x == 0 else px[max(0, w - 1 - inset), y])
    return sum(outer) / len(outer), sum(inner) / len(inner)


def sample(page, sel, tag, limit=8):
    rows = []
    els = page.locator(sel)
    n = min(els.count(), limit)
    for i in range(n):
        el = els.nth(i)
        if not el.is_visible():
            continue
        p = os.path.join(SHOT, f'{TAG}-{tag}-{i}.png')
        el.screenshot(path=p)
        o, inn = rings(p)
        rows.append({'i': i, 'outer': round(o, 1), 'inner': round(inn, 1),
                     'delta': round(inn - o, 1), 'file': p})
    return rows


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1500)

    # ---------- 책나무 · 한글책 · 위클리 3학년 Plan 1 ----------
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(900)
    page.locator('#catChips .chip').filter(has_text=re.compile(r'^3학년 위클리$')).first.click()
    page.wait_for_timeout(1200)
    plan = page.locator('#wkPlans .wk-plan', has_text='Plan 1').first
    if plan.count():
        plan.click()
        page.wait_for_timeout(1000)
    wk = page.locator('#wkWeeks .wk-week').first
    wk.scroll_into_view_if_needed()
    page.wait_for_timeout(1800)  # lazy 표지 로딩 대기
    wk.screenshot(path=os.path.join(SHOT, f'{TAG}-wk-week.png'))
    if 'github.io' in URL:   # 배포본 확인 컷은 정해진 이름으로도 남긴다
        page.locator('#wkWeeks .wk-week').first.screenshot(path=os.path.join(SHOT, 'wk-covers-noborder-live.png'))
    page.locator('.wk-week .wk-cover img').first.screenshot(path=os.path.join(SHOT, f'{TAG}-wk-cover-zoom.png'))
    result['edges']['weekly'] = sample(page, '.wk-week .wk-cover', 'wk')
    page.locator('#wkWeeks .wk-week').nth(0).scroll_into_view_if_needed()
    page.screenshot(path=os.path.join(SHOT, f'{TAG}-library-weekly.png'))

    st = {}
    st['weekly'] = page.evaluate("""() => {
      const c = document.querySelector('.wk-week .wk-cover'), i = c && c.querySelector('img');
      const g = el => el ? {fw: getComputedStyle(el).width, fh: getComputedStyle(el).height,
        fit: getComputedStyle(el).objectFit, tf: getComputedStyle(el).transform,
        pad: getComputedStyle(el).padding, bd: getComputedStyle(el).borderTopWidth,
        bs: getComputedStyle(el).boxShadow, bg: getComputedStyle(el).backgroundColor,
        ov: getComputedStyle(el).overflow, br: getComputedStyle(el).borderRadius} : null;
      return {cover: g(c), img: g(i)};
    }""")

    # ---------- 책나무 · 영어책 · 그림책 베스트 ----------
    page.locator('#libLangSwitch button[data-lib-lang="en"]').first.click()
    page.wait_for_timeout(900)
    page.locator('#catChips .chip').filter(has_text=re.compile(r'^그림책$')).first.click()
    page.wait_for_timeout(1600)
    grp = page.locator('.bst-covers').first
    grp.scroll_into_view_if_needed()
    page.wait_for_timeout(1800)
    grp.screenshot(path=os.path.join(SHOT, f'{TAG}-en-strip.png'))
    if 'github.io' in URL:
        page.locator('.bst-covers').first.screenshot(path=os.path.join(SHOT, 'en-covers-noborder-live.png'))
    result['edges']['best'] = sample(page, '.bst-covers .wk-cover', 'best')
    page.screenshot(path=os.path.join(SHOT, f'{TAG}-library-en.png'))
    st['best'] = page.evaluate("""() => {
      const c = document.querySelector('.bst-covers .wk-cover'), i = c && c.querySelector('img');
      const g = el => el ? {fit: getComputedStyle(el).objectFit, tf: getComputedStyle(el).transform,
        bd: getComputedStyle(el).borderTopWidth, bs: getComputedStyle(el).boxShadow} : null;
      return {cover: g(c), img: g(i)};
    }""")

    # ---------- 책나무 · 4열 그리드(우리집책장) ----------
    page.locator('#libLangSwitch button[data-lib-lang="ko"]').first.click()
    page.wait_for_timeout(800)
    page.locator('#catChips .chip').filter(has_text=re.compile(r'^우리집책장 한글책$')).first.click()
    page.wait_for_timeout(1600)
    grid = page.locator('#bookGrid')
    grid.scroll_into_view_if_needed()
    page.wait_for_timeout(1500)
    page.screenshot(path=os.path.join(SHOT, f'{TAG}-library-grid.png'))
    result['edges']['grid'] = sample(page, '.book .cov', 'grid')
    st['grid'] = page.evaluate("""() => {
      const c = document.querySelector('.book .cov'), i = c && c.querySelector('img');
      const g = el => el ? {fit: getComputedStyle(el).objectFit, tf: getComputedStyle(el).transform,
        bd: getComputedStyle(el).borderTopWidth, bs: getComputedStyle(el).boxShadow} : null;
      return {cover: g(c), img: g(i)};
    }""")
    result['styles'] = st

    def is_cover(tf):
        return bool(tf) and tf != 'none' and 'matrix(1.06' in tf

    wc, wi = st['weekly']['cover'], st['weekly']['img']
    check('.wk-cover 58×80 · padding 0 · 테두리/그림자 없음',
          wc['fw'] == '58px' and wc['fh'] == '80px' and wc['pad'] == '0px'
          and wc['bd'] == '0px' and wc['bs'] == 'none', wc)
    check('.wk-cover img cover + scale(1.06)', wi['fit'] == 'cover' and is_cover(wi['tf']), wi)
    bc, bi = st['best']['cover'], st['best']['img']
    check('.bst-covers .wk-cover img cover + scale(1.06)', bi['fit'] == 'cover' and is_cover(bi['tf']), bi)
    gc, gi = st['grid']['cover'], st['grid']['img']
    if gc:
        check('.book .cov 테두리·그림자 없음', gc['bd'] == '0px' and gc['bs'] == 'none', gc)
        check('.book .cov img cover + scale(1.06)', gi['fit'] == 'cover' and is_cover(gi['tf']), gi)

    # 바깥 고리가 안쪽 고리보다 40 이상 어두운 표지가 하나도 없어야 한다
    for k in ('weekly', 'best', 'grid'):
        rows = result['edges'][k]
        bad = [r for r in rows if r['delta'] > 40]
        check(f'{k} 표지 바깥 고리에 어두운 테두리 없음 ({len(rows)}개 측정)', bool(rows) and not bad,
              [{'i': r['i'], 'delta': r['delta']} for r in rows])

    check('콘솔 오류 0', len(errors) == 0, errors[:5])
    b.close()

failed = [k for k, v in result['checks'].items() if not v['ok']]
print('\n결과:', 'ALL PASS' if not failed else 'FAIL — ' + ', '.join(failed))
json.dump(result, open(os.path.join(SHOT, f'{TAG}-result.json'), 'w'), ensure_ascii=False, indent=2)
sys.exit(0 if not failed else 1)
