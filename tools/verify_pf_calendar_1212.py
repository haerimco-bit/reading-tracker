#!/usr/bin/env python3
"""검증 — 포트폴리오 달력 ① 기록 있는 날은 동그라미 색만(칸 배경 없음) ② 공휴일·연휴 빨간색

사용:
    python3 tools/serve_and_run.py 8833 python3 tools/verify_pf_calendar_1212.py
    python3 tools/verify_pf_calendar_1212.py https://haerimco-bit.github.io/reading-tracker/index.html?v=... live
"""
import json, os, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8833/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'local'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

RED = 'rgb(239, 68, 68)'
INK = 'rgb(17, 17, 17)'
STATE = {'v': 1, 'seeded': True, 'reads': [], 'custom': [], 'bookPages': {}, 'owned': [],
         'listening': [], 'customVideos': [], 'challenges': {}, 'reading': [],
         'notes': [
             {'who': 'eunwoo', 'date': '2026-12-03', 'items': {'engListen': {'min': 30, 'memo': ''}}},
             {'who': 'eunwoo', 'date': '2026-12-05', 'items': {'video': {'min': 45, 'memo': ''}}},
             {'who': 'eunwoo', 'date': '2026-12-25', 'items': {'engListen': {'min': 20, 'memo': ''}}},
         ]}

checks, errors = {}, []


def check(name, ok, detail=''):
    checks[name] = {'ok': bool(ok), 'detail': str(detail)}
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail != '' else ''))


def cell(page, ds):
    return page.evaluate('''(ds) => {
      const c = document.querySelector('.pf-cal-cell[data-date="' + ds + '"]');
      if (!c) return null;
      const n = c.querySelector('.pf-cal-num');
      return {cls: c.className, bg: getComputedStyle(c).backgroundColor, title: c.getAttribute('title'),
              color: getComputedStyle(n).color, numBg: getComputedStyle(n).backgroundColor};
    }''', ds)


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(800)
    page.click('.tabbar button[data-view="portfolio"]')
    page.wait_for_timeout(1000)

    # ---------- ① 기록 있는 날: 칸 배경 없음 ----------
    rec1, rec2 = cell(page, '2026-12-03'), cell(page, '2026-12-05')
    check('기록 칸(12/3) 배경 투명 · 노란 동그라미 유지',
          rec1 and rec1['bg'] in ('rgba(0, 0, 0, 0)', 'transparent') and rec1['numBg'] == 'rgb(251, 241, 199)', rec1)
    check('기록 칸(12/5) 배경 투명 · 노란 동그라미 유지',
          rec2 and rec2['bg'] in ('rgba(0, 0, 0, 0)', 'transparent') and rec2['numBg'] == 'rgb(251, 241, 199)', rec2)

    # ---------- ② 공휴일 ----------
    xmas = cell(page, '2026-12-25')
    check('2026-12-25 성탄절: holiday 클래스', xmas and 'holiday' in xmas['cls'], xmas['cls'] if xmas else None)
    check('2026-12-25 성탄절: 글씨 빨강 #ef4444', xmas and xmas['color'] == RED, xmas['color'] if xmas else None)
    check('2026-12-25 title = "성탄절"', xmas and xmas['title'] == '성탄절', xmas['title'] if xmas else None)
    plain = cell(page, '2026-12-16')
    check('평일(12/16 수)은 검정 · holiday 클래스 없음',
          plain and plain['color'] == INK and 'holiday' not in plain['cls'], plain)
    sunday = cell(page, '2026-12-13')
    check('일요일(12/13)은 그대로 빨강', sunday and sunday['color'] == RED, sunday)
    check('기록 있는 공휴일(12/25)도 빨강 글씨 + 노란 동그라미',
          xmas and xmas['numBg'] == 'rgb(251, 241, 199)', xmas)

    # 선택하면 흰 글씨가 우선
    page.click('.pf-cal-cell[data-date="2026-12-25"]')
    page.wait_for_timeout(600)
    sel = cell(page, '2026-12-25')
    check('선택한 공휴일(12/25)은 흰 글씨가 우선', sel and 'sel' in sel['cls'] and sel['color'] == 'rgb(255, 255, 255)', sel)

    # 다른 달 공휴일(추석 연휴 9/25)도 찍는다
    for _ in range(3):  # 12월 → 11 → 10 → 9월
        page.click('#btnPfCalPrev')
        page.wait_for_timeout(350)
    chuseok = cell(page, '2026-09-25')
    check('2026-09-25 추석: holiday 클래스 · 빨강 · title', chuseok and 'holiday' in chuseok['cls'] and chuseok['color'] == RED and chuseok['title'] == '추석', chuseok)

    page.locator('#pfCalGrid').screenshot(path=f'{SHOT}/pfcal-holiday-{TAG}.png')
    errors = [e for e in errors if 'favicon' not in e]
    check('콘솔 에러 0건', len(errors) == 0, errors)

    open(f'{SHOT}/verify-pfholiday-{TAG}.json', 'w').write(json.dumps({'url': URL, 'checks': checks, 'errors': errors}, ensure_ascii=False, indent=1))
    fails = [k for k, v in checks.items() if not v['ok']]
    print('\n=== ' + ('ALL PASS' if not fails else 'FAIL: ' + ', '.join(fails)) + f' ({len(checks) - len(fails)}/{len(checks)})')
    b.close()
    sys.exit(1 if fails else 0)
