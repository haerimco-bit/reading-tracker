#!/usr/bin/env python3
"""책나무 검색창(.search-row)이 책벌레 검색창(.bug-search-inner)과 같은 모양인지 검증 (로컬/라이브 공통) — 390×844

사용:
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" \
      python3 tools/serve_and_run.py 8837 tools/verify_lib_search_match.py http://127.0.0.1:8837/ local
    ... python3 tools/verify_lib_search_match.py https://haerimco-bit.github.io/reading-tracker/ live

검사 항목:
  1. 책벌레(body.view-scan) 검색창과 책나무(#view-library > .search-row)의
     모서리·테두리·배경·그림자·패딩·높이·input 글자 크기/패딩/색/placeholder,
     돋보기·바코드 버튼 색·크기·패딩·구분선·SVG 크기·위치가 같다.
  2. 책나무 검색줄은 position:sticky 이고 스크롤해도 헤더(.topbar) 바로 아래에 붙어 있다.
  3. placeholder 어디에도 '음성인식' 문구가 없다 (한글책·영어책·집중듣기·흘려듣기·책나무).
  4. 콘솔 오류 0.

비밀번호는 환경변수에서만 읽고 출력하지 않는다.
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8837/'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'local'
SHOT = '/workspace/reading-tracker-screenshots'
os.makedirs(SHOT, exist_ok=True)
PW = os.environ.get('NUJYUNE_LIBRARY_PASSWORD', '')
if not PW:
    sys.exit('NUJYUNE_LIBRARY_PASSWORD 가 비어 있습니다')
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
UA = ('Mozilla/5.0 (Linux; Android 13; SM-G991N) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36')

results = []
console_errors, page_errors = [], []


def check(name, ok, detail=''):
    results.append({'name': name, 'ok': bool(ok), 'detail': str(detail)[:400]})
    print(('  ✓ ' if ok else '  ✗ ') + name + (('  — ' + str(detail)[:300]) if detail else ''))


SNAP_JS = r"""(sel) => {
  const inner = document.querySelector(sel.inner);
  const input = document.querySelector(sel.input);
  const sbtn = document.querySelector(sel.sbtn);
  const bbtn = document.querySelector(sel.bbtn);
  const box = e => { if (!e) return null; const r = e.getBoundingClientRect();
    return {x:+r.x.toFixed(2), y:+r.y.toFixed(2), w:+r.width.toFixed(2), h:+r.height.toFixed(2)}; };
  const st = e => e ? getComputedStyle(e) : null;
  const pick = (e, keys, pseudo) => { if (!e) return null; const c = getComputedStyle(e, pseudo || null);
    const o = {}; keys.forEach(k => o[k] = c[k]); return o; };
  const BOXKEYS = ['display','borderTopWidth','borderRightWidth','borderBottomWidth','borderLeftWidth',
    'borderTopColor','borderRightColor','borderBottomColor','borderLeftColor','borderTopStyle',
    'borderRadius','paddingTop','paddingRight','paddingBottom','paddingLeft','backgroundColor','boxShadow'];
  const BTNKEYS = ['fontSize','fontWeight','letterSpacing','color','paddingTop','paddingRight','paddingBottom','paddingLeft',
    'marginTop','marginRight','marginBottom','marginLeft','borderLeftWidth','borderLeftColor','borderTopWidth','borderRightWidth','borderBottomWidth','backgroundColor','lineHeight'];
  const INKEYS = ['fontSize','color','paddingTop','paddingRight','paddingBottom','paddingLeft','marginTop','marginRight','marginBottom','marginLeft','outlineStyle','borderTopWidth','backgroundColor','lineHeight','fontFamily'];
  const svgInfo = b => { if (!b) return null; const s = b.querySelector('svg'); if (!s) return null;
    const r = s.getBoundingClientRect(); const c = getComputedStyle(s);
    return {w:+r.width.toFixed(2), h:+r.height.toFixed(2), cssW:c.width, cssH:c.height, display:c.display, color:c.color}; };
  return {
    inner: pick(inner, BOXKEYS), innerBox: box(inner),
    innerBefore: inner ? (() => { const c = getComputedStyle(inner, '::before'); return {content:c.content, position:c.position, background:c.backgroundColor}; })() : null,
    input: pick(input, INKEYS), inputBox: box(input),
    inputPlaceholder: input ? {text: input.placeholder, fontSize: getComputedStyle(input, '::placeholder').fontSize, color: getComputedStyle(input, '::placeholder').color} : null,
    sbtn: pick(sbtn, BTNKEYS), sbtnBox: box(sbtn), sbtnSvg: svgInfo(sbtn),
    bbtn: pick(bbtn, BTNKEYS), bbtnBox: box(bbtn), bbtnSvg: svgInfo(bbtn),
    gap: inner ? getComputedStyle(inner).gap : null,
  };
}"""

BUG_SEL = {'inner': '#bugBookSection .bug-search-inner', 'input': '#bugSearchInput',
           'sbtn': '#btnBugSearch', 'bbtn': '#btnBugBarcode'}
LIB_SEL = {'inner': '#view-library > .search-row', 'input': '#q',
           'sbtn': '#btnLibSearch', 'bbtn': '#btnLibBarcode'}

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                        is_mobile=True, has_touch=True, user_agent=UA, locale='ko-KR')
    page = ctx.new_page()
    page.on('pageerror', lambda e: page_errors.append(str(e)))
    page.on('console', lambda m: console_errors.append(m.text) if m.type == 'error' else None)
    page.goto(BASE, wait_until='load')
    page.wait_for_selector('#authGate', state='visible', timeout=20000)
    page.fill('#authPass', PW)
    page.click('#authSubmit')
    page.wait_for_function("() => !document.body.classList.contains('auth-locked')", timeout=40000)
    page.wait_for_timeout(1500)

    print('[%s] %s' % (TAG, BASE))

    # --- 책벌레: 한글책 ---
    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(500)
    bug_ko = page.evaluate(SNAP_JS, BUG_SEL)
    ph_ko = page.input_value('#bugSearchInput') or page.get_attribute('#bugSearchInput', 'placeholder')
    page.screenshot(path=f'{SHOT}/search-match-{TAG}-bug-ko.png')

    # --- 책벌레: 영어책 placeholder ---
    page.click('#bugTabs .bug-tab[data-tab="english"]')
    page.wait_for_timeout(600)
    ph_en = page.evaluate("() => document.querySelector('#bugSearchInput').placeholder")
    bug_en = page.evaluate(SNAP_JS, BUG_SEL)
    page.click('#bugTabs .bug-tab[data-tab="korean"]')
    page.wait_for_timeout(400)

    # --- 책벌레: 집중듣기 placeholder ---
    page.click('#bugTabs .bug-tab[data-tab="listen"]')
    page.wait_for_timeout(600)
    ph_listen = page.evaluate("() => document.querySelector('#bugListenQ').placeholder")
    page.click('#bugTabs .bug-tab[data-tab="stream"]')
    page.wait_for_timeout(600)
    ph_stream = page.evaluate("() => document.querySelector('#bugStreamQ').placeholder")
    page.click('#bugTabs .bug-tab[data-tab="korean"]')
    page.wait_for_timeout(400)

    # --- 책나무 ---
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(1200)
    lib = page.evaluate(SNAP_JS, LIB_SEL)
    ph_lib = page.evaluate("() => document.querySelector('#q').placeholder")
    page.locator('#view-library > .search-row').screenshot(path=f'{SHOT}/search-match-{TAG}-lib-row.png')
    page.screenshot(path=f'{SHOT}/search-match-{TAG}-lib.png')

    # --- sticky 검증: 목록을 스크롤해도 헤더 바로 아래 고정 ---
    sticky = page.evaluate("""() => {
      const row = document.querySelector('#view-library > .search-row');
      const tb = document.querySelector('.topbar');
      const cs = getComputedStyle(row);
      const before = row.getBoundingClientRect();
      const tbRect = tb.getBoundingClientRect();
      const grid = document.querySelector('#bookGrid');
      let scrolled = 0;
      window.scrollTo(0, 0);
      const scroller = document.scrollingElement;
      const maxScroll = scroller.scrollHeight - window.innerHeight;
      window.scrollTo(0, Math.min(600, Math.max(0, maxScroll)));
      const after = row.getBoundingClientRect();
      const sy = window.scrollY;
      window.scrollTo(0, 0);
      return {position: cs.position, top: cs.top, zIndex: cs.zIndex,
              topbarBottom: +tbRect.bottom.toFixed(2), beforeTop: +before.top.toFixed(2),
              afterTop: +after.top.toFixed(2), scrollY: sy,
              maxScroll: maxScroll};
    }""")
    page.wait_for_timeout(200)

    print('\n=== 책벌레 검색창 (한글책) ===')
    print(json.dumps(bug_ko, ensure_ascii=False, indent=1))
    print('\n=== 책나무 검색창 ===')
    print(json.dumps(lib, ensure_ascii=False, indent=1))

    print('\n=== 일치 검사 ===')
    pairs = [
        ('inner borderRadius', 'inner', 'borderRadius'),
        ('inner boxShadow', 'inner', 'boxShadow'),
        ('inner borderTopWidth', 'inner', 'borderTopWidth'),
        ('inner borderTopColor', 'inner', 'borderTopColor'),
        ('inner borderLeftWidth', 'inner', 'borderLeftWidth'),
        ('inner borderBottomWidth', 'inner', 'borderBottomWidth'),
        ('inner borderRightWidth', 'inner', 'borderRightWidth'),
        ('inner backgroundColor', 'inner', 'backgroundColor'),
        ('inner paddingTop', 'inner', 'paddingTop'),
        ('inner paddingRight', 'inner', 'paddingRight'),
        ('inner paddingBottom', 'inner', 'paddingBottom'),
        ('inner paddingLeft', 'inner', 'paddingLeft'),
        ('inner display', 'inner', 'display'),
        ('input fontSize', 'input', 'fontSize'),
        ('input color', 'input', 'color'),
        ('input paddingTop', 'input', 'paddingTop'),
        ('input paddingRight', 'input', 'paddingRight'),
        ('input paddingBottom', 'input', 'paddingBottom'),
        ('input paddingLeft', 'input', 'paddingLeft'),
        ('input marginTop', 'input', 'marginTop'),
        ('input outlineStyle', 'input', 'outlineStyle'),
        ('placeholder fontSize', 'inputPlaceholder', 'fontSize'),
        ('placeholder color', 'inputPlaceholder', 'color'),
        ('sbtn color', 'sbtn', 'color'),
        ('sbtn fontSize', 'sbtn', 'fontSize'),
        ('sbtn paddingTop', 'sbtn', 'paddingTop'),
        ('sbtn paddingRight', 'sbtn', 'paddingRight'),
        ('sbtn paddingBottom', 'sbtn', 'paddingBottom'),
        ('sbtn paddingLeft', 'sbtn', 'paddingLeft'),
        ('sbtn marginLeft', 'sbtn', 'marginLeft'),
        ('sbtn borderLeftWidth', 'sbtn', 'borderLeftWidth'),
        ('sbtn bg', 'sbtn', 'backgroundColor'),
        ('bbtn color', 'bbtn', 'color'),
        ('bbtn fontSize', 'bbtn', 'fontSize'),
        ('bbtn fontWeight', 'bbtn', 'fontWeight'),
        ('bbtn letterSpacing', 'bbtn', 'letterSpacing'),
        ('bbtn paddingTop', 'bbtn', 'paddingTop'),
        ('bbtn paddingRight', 'bbtn', 'paddingRight'),
        ('bbtn paddingBottom', 'bbtn', 'paddingBottom'),
        ('bbtn paddingLeft', 'bbtn', 'paddingLeft'),
        ('bbtn marginLeft', 'bbtn', 'marginLeft'),
        ('bbtn borderLeftWidth', 'bbtn', 'borderLeftWidth'),
        ('bbtn borderLeftColor', 'bbtn', 'borderLeftColor'),
        ('bbtn borderTopWidth', 'bbtn', 'borderTopWidth'),
        ('bbtn bg', 'bbtn', 'backgroundColor'),
        ('sbtnSvg cssW', 'sbtnSvg', 'cssW'),
        ('sbtnSvg cssH', 'sbtnSvg', 'cssH'),
        ('sbtnSvg w', 'sbtnSvg', 'w'),
        ('sbtnSvg h', 'sbtnSvg', 'h'),
        ('bbtnSvg cssW', 'bbtnSvg', 'cssW'),
        ('bbtnSvg cssH', 'bbtnSvg', 'cssH'),
        ('bbtnSvg w', 'bbtnSvg', 'w'),
        ('bbtnSvg h', 'bbtnSvg', 'h'),
    ]
    def gv(snap, sec, key):
        v = snap.get(sec)
        if isinstance(v, dict):
            return v.get(key)
        return v
    for label, sec, key in pairs:
        bv, lv = gv(bug_ko, sec, key), gv(lib, sec, key)
        check(label + f' 일치 ({bv})', bv == lv, f'책벌레={bv} / 책나무={lv}')

    check('inner 높이 일치 (%.2f / %.2f)' % (bug_ko['innerBox']['h'], lib['innerBox']['h']),
          abs(bug_ko['innerBox']['h'] - lib['innerBox']['h']) <= 0.6)
    check('inner 너비 일치 (%.2f / %.2f)' % (bug_ko['innerBox']['w'], lib['innerBox']['w']),
          abs(bug_ko['innerBox']['w'] - lib['innerBox']['w']) <= 0.6)
    check('돋보기 버튼 박스 일치', bug_ko['sbtnBox']['w'] == lib['sbtnBox']['w'] and abs(bug_ko['sbtnBox']['h'] - lib['sbtnBox']['h']) <= 0.6,
          f"책벌레={bug_ko['sbtnBox']} / 책나무={lib['sbtnBox']}")
    check('바코드 버튼 박스 일치', bug_ko['bbtnBox']['w'] == lib['bbtnBox']['w'] and abs(bug_ko['bbtnBox']['h'] - lib['bbtnBox']['h']) <= 0.6,
          f"책벌레={bug_ko['bbtnBox']} / 책나무={lib['bbtnBox']}")
    check('입력칸 박스 높이 일치', abs(bug_ko['inputBox']['h'] - lib['inputBox']['h']) <= 0.6,
          f"책벌레={bug_ko['inputBox']} / 책나무={lib['inputBox']}")
    check('영어책 검색창 스타일도 동일', bug_en['inner'] == bug_ko['inner'] and bug_en['input'] == bug_ko['input'],
          f"inner={{r:{bug_en['inner']['borderRadius']}, fs:{bug_en['input']['fontSize']}}}")
    check('gap 없음(0px)', bug_ko.get('gap') in ('normal', '0px') and lib.get('gap') in ('normal', '0px'),
          f"책벌레={bug_ko.get('gap')} / 책나무={lib.get('gap')}")
    check('책나무 검색줄 ::before 배경 덮개 유지', lib['innerBefore'] and lib['innerBefore']['content'] not in ('none', 'normal'),
          lib['innerBefore'])

    print('\n=== sticky 검증 ===')
    print(json.dumps(sticky, ensure_ascii=False))
    check('sticky position', sticky['position'] == 'sticky', sticky['position'])
    check('스크롤 후에도 헤더 바로 아래 고정',
          sticky['scrollY'] > 100 and abs(sticky['afterTop'] - sticky['topbarBottom']) <= 1.5,
          f"afterTop={sticky['afterTop']} topbarBottom={sticky['topbarBottom']} scrollY={sticky['scrollY']}")
    check('sten: 스크롤 전에는 헤더 아래 여백 안에 위치', 0 <= sticky['beforeTop'] - sticky['topbarBottom'] <= 20,
          f"beforeTop={sticky['beforeTop']} topbarBottom={sticky['topbarBottom']}")

    print('\n=== placeholder ===')
    for name, ph in [('한글책 #bugSearchInput', ph_ko), ('영어책 #bugSearchInput', ph_en),
                     ('집중듣기 #bugListenQ', ph_listen), ('흘려듣기 #bugStreamQ', ph_stream),
                     ('책나무 #q', ph_lib)]:
        # input_value 는 빈 문자열이므로 placeholder 속성을 직접 읽는다
        pass
    ph_ko = page.evaluate("() => document.querySelector('#bugSearchInput').placeholder")
    for name, ph in [('한글책 #bugSearchInput', ph_ko), ('영어책 #bugSearchInput', ph_en),
                     ('집중듣기 #bugListenQ', ph_listen), ('흘려듣기 #bugStreamQ', ph_stream),
                     ('책나무 #q', ph_lib)]:
        check(f'{name} placeholder에 음성인식 없음', '음성인식' not in (ph or ''), ph)
    check('한글책 placeholder = 책제목 또는 ISBN 입력', ph_ko == '책제목 또는 ISBN 입력', ph_ko)
    check('영어책 placeholder = 영어 원서 제목 또는 ISBN', ph_en == '영어 원서 제목 또는 ISBN', ph_en)
    check('집중듣기 placeholder = 영어책 제목 또는 ISBN 입력', ph_listen == '영어책 제목 또는 ISBN 입력', ph_listen)

    check('콘솔 오류 0', len(console_errors) == 0, console_errors[:5])
    check('페이지 예외 0', len(page_errors) == 0, page_errors[:5])

    if TAG == 'live':
        page.click('.tabbar button[data-view="library"]')
        page.wait_for_timeout(900)
        page.screenshot(path=f'{SHOT}/lib-search-match-bug.png')
        print('\n라이브 스크린샷 저장:', f'{SHOT}/lib-search-match-bug.png')

    b.close()

failed = [r for r in results if not r['ok']]
print('\n결과: %d PASS / %d FAIL' % (len(results) - len(failed), len(failed)))
sys.exit(1 if failed else 0)
