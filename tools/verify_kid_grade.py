#!/usr/bin/env python3
"""검증 — 상단 은우·지우 ↔ 책나무 위클리 연동 + 3월 기준 학년 자동 계산

사용:
    python3 tools/serve_and_run.py 8819 python3 tools/verify_kid_grade.py [URL]
    python3 tools/verify_kid_grade.py https://haerimco-bit.github.io/reading-tracker/index.html
"""
import json, os, sys, datetime
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8819/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'kid-grade'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

books = json.load(open('/workspace/reading-tracker/data/books.json'))['books']
ko = next(b for b in books if (b.get('level') or '').startswith('JK') and b.get('pages'))
today = datetime.date.today()
d = lambda n: (today - datetime.timedelta(days=n)).isoformat()
STATE = {'v': 1, 'seeded': True,
         'reads': [{'id': 'r1', 'bid': ko['id'], 'who': 'eunwoo', 'date': d(3), 'startPage': '1', 'endPage': '20', 'ts': 1}],
         'custom': [], 'notes': [], 'bookPages': {}, 'owned': [], 'listening': [],
         'customVideos': [], 'challenges': {}, 'reading': []}

errors, result = [], {'url': URL, 'checks': {}}


def check(name, ok, detail=''):
    result['checks'][name] = {'ok': bool(ok), 'detail': str(detail)}
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail != '' else ''))


def on_chip(page):
    return page.eval_on_selector_all('#catChips .chip.on', 'els => els.map(e => e.textContent.trim())')


def first_levels(page):
    return page.eval_on_selector_all('#wkWeeks .wk-meta',
                                     'els => els.slice(0, 4).map(e => e.textContent.replace(/\s+/g, " ").trim())')


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{if(!localStorage.getItem('chaeknamu.state.v1'))localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1400)

    # ---------- 학년 계산 (단위) ----------
    grades = page.evaluate("""() => ({
        y2026_dec: [getChildGrade('eunwoo', new Date('2026-12-10T12:00:00')), getChildGrade('jiu', new Date('2026-12-10T12:00:00'))],
        y2027_feb: [getChildGrade('eunwoo', new Date('2027-02-28T12:00:00')), getChildGrade('jiu', new Date('2027-02-28T12:00:00'))],
        y2027_mar: [getChildGrade('eunwoo', new Date('2027-03-01T12:00:00')), getChildGrade('jiu', new Date('2027-03-01T12:00:00'))],
        y2028_mar: [getChildGrade('eunwoo', new Date('2028-03-01T12:00:00')), getChildGrade('jiu', new Date('2028-03-01T12:00:00'))],
        label2027: [gradeText('eunwoo', new Date('2027-03-01T12:00:00')), gradeText('jiu', new Date('2027-03-01T12:00:00'))],
        cat2027: [weeklyCatFor('eunwoo', new Date('2027-03-01T12:00:00')), weeklyCatFor('jiu', new Date('2027-03-01T12:00:00'))],
        cat2032: [weeklyCatFor('eunwoo', new Date('2032-03-01T12:00:00')), weeklyCatFor('jiu', new Date('2032-03-01T12:00:00'))]
    })""")
    check('2026년 12월 — 은우 3학년 · 지우 1학년', grades['y2026_dec'] == [3, 1], grades['y2026_dec'])
    check('2027년 2월(학년도 끝) — 그대로 3·1학년', grades['y2027_feb'] == [3, 1], grades['y2027_feb'])
    check('2027년 3월 — 은우 4학년 · 지우 2학년', grades['y2027_mar'] == [4, 2], grades['y2027_mar'])
    check('2028년 3월 — 은우 5학년 · 지우 3학년', grades['y2028_mar'] == [5, 3], grades['y2028_mar'])
    check('2027년 3월 학년 표기 초4·초2', grades['label2027'] == ['초4', '초2'], grades['label2027'])
    check('2027년 3월 위클리 = 4학년·2학년', grades['cat2027'] == ['위클리 4학년', '위클리 2학년'], grades['cat2027'])
    check('초6 이후는 중등 위클리로 안전 처리', grades['cat2032'] == ['중등 위클리', '중등 위클리'], grades['cat2032'])

    # ---------- 책벌레 학년 배지 ----------
    badge_e = page.eval_on_selector('#bugGradeBadge', 'el => el.textContent.trim()')
    check('책벌레 학년 배지 초3', badge_e == '초3', badge_e)
    page.click('.top-kid[data-who="jiu"]')
    page.wait_for_timeout(800)
    badge_j = page.eval_on_selector('#bugGradeBadge', 'el => el.textContent.trim()')
    check('지우로 바꾸면 배지 초1', badge_j == '초1', badge_j)

    # ---------- 책나무 — 지우 → 1학년 위클리 ----------
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(1200)
    for _ in range(8):
        if any('JK3' in t for t in first_levels(page)):
            break
        page.wait_for_timeout(400)
    check('책나무 첫 진입(지우) — 1학년 위클리 칩 선택', on_chip(page) == ['1학년 위클리'], on_chip(page))
    check('1학년 위클리 목록 — JK3(초1) 책', bool(first_levels(page)) and all('JK3' in t for t in first_levels(page)), first_levels(page))
    check('Plan 1·2·3 탭 표시', page.locator('#wkPlans .wk-plan').count() >= 1)
    page.screenshot(path=os.path.join(SHOT, f'{TAG}-jiu-weekly.png'))

    # ---------- 은우 → 3학년 위클리 ----------
    page.click('.top-kid[data-who="eunwoo"]')
    page.wait_for_timeout(1000)
    for _ in range(8):
        if any('JK5' in t for t in first_levels(page)):
            break
        page.wait_for_timeout(400)
    check('은우로 바꾸면 3학년 위클리 칩 선택', on_chip(page) == ['3학년 위클리'], on_chip(page))
    check('3학년 위클리 목록 — JK5(초3) 책', bool(first_levels(page)) and all('JK5' in t for t in first_levels(page)), first_levels(page))
    page.screenshot(path=os.path.join(SHOT, f'{TAG}-eunwoo-weekly.png'))

    # ---------- 다른 칩을 직접 고르면 그대로, 다시 아이를 누르면 위클리로 복귀 ----------
    page.locator('#catChips .chip', has_text='전체').first.click()
    page.wait_for_timeout(900)
    check('전체 칩 직접 선택 유지', on_chip(page) == ['전체'], on_chip(page))
    page.click('.top-kid[data-who="eunwoo"]')
    page.wait_for_timeout(900)
    check('다시 은우를 누르면 3학년 위클리로 복귀', on_chip(page) == ['3학년 위클리'], on_chip(page))

    # 다른 화면에서 아이를 눌러도 책나무 칩이 따라간다
    page.click('.tabbar button[data-view="stats"]')
    page.wait_for_timeout(700)
    page.click('.top-kid[data-who="jiu"]')
    page.wait_for_timeout(700)
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(1000)
    check('통계에서 지우 선택 후 책나무 → 1학년 위클리', on_chip(page) == ['1학년 위클리'], on_chip(page))

    check('콘솔 오류 0', len(errors) == 0, errors[:5])
    b.close()

failed = [k for k, v in result['checks'].items() if not v['ok']]
print('\n결과:', 'ALL PASS' if not failed else 'FAIL — ' + ', '.join(failed))
json.dump(result, open(os.path.join(SHOT, f'{TAG}-result.json'), 'w'), ensure_ascii=False, indent=2)
sys.exit(0 if not failed else 1)
