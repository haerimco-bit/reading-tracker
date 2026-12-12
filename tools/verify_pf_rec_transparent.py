#!/usr/bin/env python3
"""검증 — 포트폴리오 달력: 기록 있는 날짜(.rec)의 칸 배경 제거, 동그라미 색만 남기기

사용:
    python3 tools/serve_and_run.py 8833 python3 tools/verify_pf_rec_transparent.py
    python3 tools/verify_pf_rec_transparent.py https://haerimco-bit.github.io/reading-tracker/index.html?v=... live
"""
import json, os, sys, datetime
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8833/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'local'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

today = datetime.date(2026, 12, 12)
d1 = '2026-12-03'
d2 = '2026-12-12'
d3 = '2026-12-05'
STATE = {'v': 1, 'seeded': True, 'reads': [], 'custom': [], 'bookPages': {}, 'owned': [],
         'listening': [], 'customVideos': [], 'challenges': {}, 'reading': [],
         'notes': [
             {'who': 'eunwoo', 'date': d1, 'items': {'engListen': {'min': 30, 'memo': ''}}},
             {'who': 'eunwoo', 'date': d2, 'items': {'engListen': {'min': 20, 'memo': ''}}},
             {'who': 'eunwoo', 'date': d3, 'items': {'video': {'min': 45, 'memo': ''}}},
         ]}

checks = {}


def check(name, ok, detail=''):
    checks[name] = {'ok': bool(ok), 'detail': str(detail)}
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail != '' else ''))


errors = []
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
    page.wait_for_timeout(900)
    page.click('#pfModeView') if page.locator('#pfModeView').count() else None
    page.wait_for_timeout(700)

    data = page.evaluate('''() => {
      const cells = [...document.querySelectorAll('.pf-cal-cell.rec')].map(c => {
        const s = getComputedStyle(c), num = c.querySelector('.pf-cal-num');
        const ns = num ? getComputedStyle(num) : null;
        return {date: c.dataset.date, bg: s.backgroundColor, border: s.borderTopWidth,
                numBg: ns && ns.backgroundColor, numColor: ns && ns.color, numRadius: ns && ns.borderTopLeftRadius};
      });
      const plain = [...document.querySelectorAll('.pf-cal-cell:not(.rec)')].slice(0, 3).map(c => ({date: c.dataset.date, bg: getComputedStyle(c).backgroundColor}));
      return {rec: cells, plain};
    }''')

    recs = data['rec']
    check('달력에 기록(.rec) 칸이 있다', len(recs) >= 2, [r['date'] for r in recs])
    check('기록 칸 배경 = 투명(사각형 배경 없음)', len(recs) > 0 and all(r['bg'] in ('rgba(0, 0, 0, 0)', 'transparent') for r in recs),
          [r['bg'] for r in recs])
    check('기록 칸 동그라미 색은 그대로 (노란 원)', len(recs) > 0 and all(r['numBg'] == 'rgb(251, 241, 199)' for r in recs),
          [r['numBg'] for r in recs])
    check('동그라미는 원형(999px)·숫자 어두운 색 유지', all(r['numRadius'] == '999px' and r['numColor'] == 'rgb(17, 17, 17)' for r in recs),
          [(r['numRadius'], r['numColor']) for r in recs])
    check('기록 없는 칸도 투명 배경 그대로', all(x['bg'] == 'rgba(0, 0, 0, 0)' for x in data['plain']), data['plain'])

    page.locator('#pfCalGrid').screenshot(path=f'{SHOT}/pfcal-{TAG}.png')
    errors = [e for e in errors if 'favicon' not in e]
    check('콘솔 에러 0건', len(errors) == 0, errors)

    open(f'{SHOT}/verify-pfcal-{TAG}.json', 'w').write(json.dumps({'url': URL, 'checks': checks, 'errors': errors}, ensure_ascii=False, indent=1))
    fails = [k for k, v in checks.items() if not v['ok']]
    print('\n=== ' + ('ALL PASS' if not fails else 'FAIL: ' + ', '.join(fails)) + f' ({len(checks) - len(fails)}/{len(checks)})')
    b.close()
    sys.exit(1 if fails else 0)
