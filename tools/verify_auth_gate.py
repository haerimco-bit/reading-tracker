#!/usr/bin/env python3
"""비밀번호 잠금(#authGate) 검증 — 로컬/라이브 공통.

사용:
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" \
      python3 tools/serve_and_run.py 8831 tools/verify_auth_gate.py http://127.0.0.1:8831/ out-gate.png out-unlocked.png
    ... python3 tools/verify_auth_gate.py https://haerimco-bit.github.io/reading-tracker/ gate.png unlocked.png

검사 항목 (390×844 모바일):
  1. 잠금 전: #authGate 만 보이고 .topbar/main/.tabbar 는 그려지지 않는다.
     은우·지우 이름, 도서 데이터(window.__BOOKS)와 평문 데이터 요청이 없다.
  2. 비밀번호 입력칸에 inputmode="numeric"·pattern="[0-9]*" 가 있다.
  3. 틀린 비밀번호 → #authErr 에 '비밀번호가 맞지 않습니다'.
  4. 맞는 비밀번호 → 잠금 해제, 도서 10,349권 · 흘려듣기 557편 · 수학 281권 로드.
  5. 새로고침 → 자동 로그인 유지(잠금 화면 없이 바로 열림).
  6. 설정 → '잠금 (로그아웃)' → #authGate 복귀, 저장된 열쇠 삭제.
  7. 콘솔 오류·페이지 예외·HTTP 4xx/5xx 0건.

비밀번호는 환경변수에서만 읽고 출력하지 않는다.
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8831/'
SHOT_GATE = sys.argv[2] if len(sys.argv) > 2 else '/tmp/gate.png'
SHOT_OPEN = sys.argv[3] if len(sys.argv) > 3 else '/tmp/unlocked.png'
PW = os.environ.get('NUJYUNE_LIBRARY_PASSWORD', '')
if not PW:
    sys.exit('NUJYUNE_LIBRARY_PASSWORD 가 비어 있습니다')
WRONG = '000000' if PW != '000000' else '111111'

EXPECT = {'books': 10349, 'videos': 557, 'math': 281}

console_errors, page_errors, bad_responses, requests = [], [], [], []
results = []


def check(name, ok, detail=''):
    results.append({'name': name, 'ok': bool(ok), 'detail': str(detail)[:400]})
    print(('  ✓ ' if ok else '  ✗ ') + name + (('  — ' + str(detail)[:200]) if detail else ''))


def visible(page, sel):
    return page.evaluate(
        """(s) => { const e = document.querySelector(s); if (!e) return false;
             const r = e.getBoundingClientRect(); const st = getComputedStyle(e);
             return !e.hidden && st.display !== 'none' && st.visibility !== 'hidden'
                    && r.width > 0 && r.height > 0; }""", sel)


with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(
        viewport={'width': 390, 'height': 844},
        device_scale_factor=2, is_mobile=True, has_touch=True,
        user_agent=('Mozilla/5.0 (Linux; Android 13; SM-G991N) AppleWebKit/537.36 '
                    '(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36'),
        locale='ko-KR',
    )
    page = ctx.new_page()
    page.on('console', lambda m: console_errors.append(m.type + ': ' + m.text)
            if m.type == 'error' else None)
    page.on('pageerror', lambda e: page_errors.append(str(e)))
    page.on('request', lambda r: requests.append(r.url))
    page.on('response', lambda r: bad_responses.append('%s %s' % (r.status, r.url))
            if r.status >= 400 else None)

    print('[1] 잠금 화면 — ' + BASE)
    page.goto(BASE, wait_until='load')
    page.wait_for_selector('#authGate', state='visible', timeout=20000)
    page.wait_for_timeout(800)

    check('#authGate 보임', visible(page, '#authGate'))
    check('body.auth-locked', page.evaluate("document.body.classList.contains('auth-locked')"))
    for sel in ('.topbar', 'main', '.tabbar'):
        check('%s 가려짐' % sel, not visible(page, sel))
    text_before = page.inner_text('body')
    check('은우 이름 미노출', '은우' not in text_before)
    check('지우 이름 미노출', '지우' not in text_before)
    check('도서 데이터 없음 (window.__BOOKS)', page.evaluate(
        "!window.__BOOKS && !window.__VIDEOS && !window.__MATH"))
    plain = [u for u in requests if ('books.js' in u or 'books.json' in u
                                     or 'videos.js' in u or 'videos.json' in u
                                     or 'math.js' in u or 'math.json' in u)]
    check('평문 데이터 요청 없음', not plain, plain[:3])

    print('[2] 입력칸 속성')
    check('inputmode=numeric', page.get_attribute('#authPass', 'inputmode') == 'numeric',
          page.get_attribute('#authPass', 'inputmode'))
    check('pattern=[0-9]*', page.get_attribute('#authPass', 'pattern') == '[0-9]*',
          page.get_attribute('#authPass', 'pattern'))

    page.screenshot(path=SHOT_GATE)
    print('  스크린샷 ' + SHOT_GATE)

    print('[3] 틀린 비밀번호')
    page.fill('#authPass', WRONG)
    page.click('#authSubmit')
    page.wait_for_selector('#authErr', state='visible', timeout=30000)
    err = page.inner_text('#authErr')
    check('오류 문구', '비밀번호가 맞지 않습니다' in err, err)
    check('잠금 유지', page.evaluate("document.body.classList.contains('auth-locked')"))
    check('입력칸 비워짐', page.input_value('#authPass') == '')

    print('[4] 맞는 비밀번호로 열기')
    page.fill('#authPass', PW)
    page.click('#authSubmit')
    page.wait_for_function("() => !document.body.classList.contains('auth-locked')",
                           timeout=45000)
    page.wait_for_selector('.tabbar', state='visible', timeout=20000)
    page.wait_for_timeout(1500)
    counts = page.evaluate(
        "() => ({books: window.__BOOKS && window.__BOOKS.count,"
        " vbooks: window.__BOOKS && window.__BOOKS.books.length,"
        " videos: window.__VIDEOS && window.__VIDEOS.count,"
        " math: window.__MATH && window.__MATH.count})")
    print('  ' + json.dumps(counts, ensure_ascii=False))
    check('도서 %d권' % EXPECT['books'],
          counts['books'] == EXPECT['books'] and counts['vbooks'] == EXPECT['books'], counts)
    check('흘려듣기 %d편' % EXPECT['videos'], counts['videos'] == EXPECT['videos'])
    check('수학 %d권' % EXPECT['math'], counts['math'] == EXPECT['math'])
    check('헤더에 은우·지우 스위치', '은우' in page.inner_text('.topbar')
          and '지우' in page.inner_text('.topbar'))
    check('로그인 유지 열쇠 저장', page.evaluate(
        "!!localStorage.getItem('chaeknamu.auth.v1')"))
    page.screenshot(path=SHOT_OPEN)
    print('  스크린샷 ' + SHOT_OPEN)

    print('[5] 새로고침 — 자동 로그인')
    page.reload(wait_until='load')
    page.wait_for_selector('.tabbar', state='visible', timeout=30000)
    page.wait_for_timeout(1200)
    check('잠금 화면 없이 열림', page.evaluate(
        "!document.body.classList.contains('auth-locked')"))
    check('새로고침 뒤 도서 수', page.evaluate(
        "() => window.__BOOKS && window.__BOOKS.count") == EXPECT['books'])

    print('[6] 설정 → 잠금 (로그아웃)')
    page.click('.tabbar button[data-view="settings"]')
    page.wait_for_selector('#view-settings', state='visible', timeout=10000)
    info = page.inner_text('#dataInfo')
    check('설정 도서 목록 문구에 10,349권', '10,349' in info, info.splitlines()[0] if info else '')
    page.click('#btnLock')
    page.wait_for_selector('#authGate', state='visible', timeout=30000)
    page.wait_for_timeout(600)
    check('#authGate 복귀', visible(page, '#authGate')
          and page.evaluate("document.body.classList.contains('auth-locked')"))
    check('저장된 열쇠 삭제', page.evaluate(
        "!localStorage.getItem('chaeknamu.auth.v1')"))
    check('도서 데이터 비움', page.evaluate("!window.__BOOKS"))

    page.screenshot(path=SHOT_GATE.replace('.png', '-after-lock.png'))
    browser.close()

print('\n[7] 오류 점검')
print('  콘솔 오류 %d · 페이지 예외 %d · 4xx/5xx %d'
      % (len(console_errors), len(page_errors), len(bad_responses)))
for e in console_errors[:10]:
    print('   console: ' + e[:200])
for e in page_errors[:10]:
    print('   pageerror: ' + e[:200])
for e in bad_responses[:10]:
    print('   http: ' + e[:200])
check('콘솔 오류 0', not console_errors)
check('페이지 예외 0', not page_errors)
check('HTTP 4xx/5xx 0', not bad_responses, bad_responses[:5])

failed = [r for r in results if not r['ok']]
print('\n결과: %d/%d 통과' % (len(results) - len(failed), len(results)))
if failed:
    print('실패: ' + ', '.join(r['name'] for r in failed))
    sys.exit(1)
