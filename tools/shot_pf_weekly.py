#!/usr/bin/env python3
"""Weekly 결과분석 표 스크린샷 — 왼쪽(과목 고정) / 오른쪽(주간합계·일평균) 두 장.

사용:
    python3 tools/serve_and_run.py 8833 python3 tools/shot_pf_weekly.py [URL] [TAG]
"""
import json, os, sys, datetime
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8833/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'pf-weekly-shot'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

today = datetime.date.today()
d = lambda n: (today - datetime.timedelta(days=n)).isoformat()


def note(date, pf):
    items = {k: {'min': 0, 'memo': ''} for k in ('stream', 'listen', 'engRead', 'koreanRead', 'math', 'exercise', 'piano')}
    return {'id': 'n_eunwoo_' + date, 'who': 'eunwoo', 'date': date, 'items': items,
            'pfItems': {k: {'min': v, 'memo': ''} for k, v in pf.items()}, 'draftItems': None, 'ts': 1}


NOTES = [
    note(d(5), {'video': 90, 'engRead': 40, 'math': 20}),
    note(d(4), {'video': 90, 'engRead': 40, 'math': 15}),
    note(d(3), {'video': 90, 'engRead': 30, 'math': 20}),
    note(d(2), {'video': 90, 'engRead': 40, 'math': 20, 'koreanRead': 10}),
    note(d(1), {'video': 30, 'engListen': 35, 'engRead': 30, 'math': 20, 'exercise': 60}),
]
STATE = {'v': 1, 'seeded': True, 'reads': [], 'custom': [], 'notes': NOTES, 'bookPages': {},
         'owned': [], 'listening': [], 'customVideos': [], 'challenges': {}, 'reading': []}

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    widths = [int(x) for x in (sys.argv[3].split(',') if len(sys.argv) > 3 else ['390', '360'])]
    for width in widths:
        ctx = b.new_context(viewport={'width': width, 'height': 900}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx.add_init_script("try{if(!localStorage.getItem('chaeknamu.state.v1'))localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
        page = ctx.new_page()
        page.goto(URL, wait_until='networkidle')
        page.wait_for_timeout(1400)
        page.click('.tabbar button[data-view="portfolio"]')
        page.wait_for_timeout(1200)
        page.locator('#pfWeeklyWrap').scroll_into_view_if_needed()
        page.wait_for_timeout(300)
        wrap = page.locator('#pfWeeklyWrap')
        wrap.screenshot(path=os.path.join(SHOT, '%s-%d-left.png' % (TAG, width)))
        page.evaluate("() => { const el = document.querySelector('#pfWeeklyScroll'); el.scrollLeft = el.scrollWidth; }")
        page.wait_for_timeout(300)
        wrap.screenshot(path=os.path.join(SHOT, '%s-%d-right.png' % (TAG, width)))
        if width == widths[0]:
            page.evaluate("() => document.querySelector('#pfWeeklyScroll').scrollLeft = 0")
            page.screenshot(path=os.path.join(SHOT, '%s-%d-full.png' % (TAG, width)), full_page=True)
        ctx.close()
    b.close()
print('saved to', SHOT)
