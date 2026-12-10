#!/usr/bin/env python3
"""검증 — 포트폴리오 달력 일요일 빨강 + 시간 입력 '안함' 버튼 제거

사용:
    python3 tools/serve_and_run.py 8819 python3 tools/verify_cal_time.py [URL]
    python3 tools/verify_cal_time.py https://haerimco-bit.github.io/reading-tracker/index.html
"""
import json, os, sys, datetime
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8819/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'cal-time'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

books = json.load(open('/workspace/reading-tracker/data/books.json'))['books']
ko = next(b for b in books if (b.get('level') or '').startswith('JK') and b.get('pages'))
en = next(b for b in books if (b.get('level') or '').startswith('J') and not (b.get('level') or '').startswith('JK') and b.get('pages'))
today = datetime.date.today()
d = lambda n: (today - datetime.timedelta(days=n)).isoformat()
STATE = {'v': 1, 'seeded': True,
         'reads': [{'id': 'r1', 'bid': ko['id'], 'who': 'eunwoo', 'date': d(3), 'startPage': '1', 'endPage': '20', 'ts': 1},
                   {'id': 'r2', 'bid': en['id'], 'who': 'eunwoo', 'date': d(5), 'startPage': '1', 'endPage': '16', 'ts': 2}],
         'custom': [], 'notes': [{'who': 'eunwoo', 'date': d(1),
                                  'items': {'englishworkbook': {'min': 20, 'memo': '기존 기록'},
                                            'listen': {'min': 30, 'memo': 'Magic Tree House'}}}],
         'bookPages': {}, 'owned': [], 'listening': [], 'customVideos': [], 'challenges': {}, 'reading': []}

RED = 'rgb(239, 68, 68)'
errors = []
result = {'url': URL, 'checks': {}}


def check(name, ok, detail=''):
    result['checks'][name] = {'ok': bool(ok), 'detail': str(detail)}
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail != '' else ''))


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1200)

    # ---------- 포트폴리오 달력 ----------
    page.click('.tabbar button[data-view="portfolio"]')
    page.wait_for_timeout(1200)
    sun_head = page.eval_on_selector('.pf-cal-dow-row .sun', 'el => [el.textContent.trim(), getComputedStyle(el).color]')
    check('달력 SUN 헤더 밝은 빨강 #ef4444', sun_head[1] == RED, sun_head)
    sun_cells = page.eval_on_selector_all('.pf-cal-cell.sun:not(.other) .pf-cal-num',
                                          'els => els.map(e => [e.textContent.trim(), getComputedStyle(e).color])')
    check('일요일 날짜 숫자 밝은 빨강 #ef4444', len(sun_cells) >= 3 and all(c[1] == RED for c in sun_cells), sun_cells[:5])
    other = page.eval_on_selector_all('.pf-cal-cell.other', 'els => els.map(e => getComputedStyle(e).opacity)')
    check('이전·다음 달 날짜 흐림 완화 (opacity 0.5)', len(other) >= 1 and all(o == '0.5' for o in other), other[:7])
    other_sun = page.eval_on_selector_all('.pf-cal-cell.other.sun .pf-cal-num',
                                          'els => els.map(e => getComputedStyle(e).color)')
    check('이전·다음 달 일요일도 같은 빨강', all(c == RED for c in other_sun), other_sun[:4])
    sat_head = page.eval_on_selector('.pf-cal-dow-row .sat', 'el => getComputedStyle(el).color')
    check('SAT 헤더 검정 #111111', sat_head == 'rgb(17, 17, 17)', sat_head)
    page.screenshot(path=os.path.join(SHOT, f'{TAG}-portfolio-cal.png'))

    # ---------- 포트폴리오 시간 입력: 안함 없음 ----------
    quicks = page.eval_on_selector_all('#pfWriteBody .pf-quick', 'els => els.map(e => [...e.querySelectorAll("button")].map(b => b.textContent.trim()))')
    check('포트폴리오 시간 빠른입력 행 있음', len(quicks) >= 4, quicks)
    check('포트폴리오 시간 버튼 = 5m·15m·30m·1h·정정', all(q == ['5m', '15m', '30m', '1h', '정정'] for q in quicks), quicks)
    check('포트폴리오에 안함 없음', not any('안함' in x for q in quicks for x in q), quicks)
    subs = page.eval_on_selector_all('#pfWriteBody .pf-wblock', 'els => els.map(e => e.dataset.sub)')
    check('학습노트 과목 8개 (오디오흘려듣기 제외 · 영어워크북·수학·운동·피아노 포함)', len(subs) >= 8, subs)
    page.screenshot(path=os.path.join(SHOT, f'{TAG}-portfolio-write.png'))

    # ---------- 학습노트 '기록 없음' 작은 글씨 ----------
    empties = page.eval_on_selector_all('#pfWriteBody .pf-lock-val.empty',
                                        'els => els.map(e => [e.textContent.trim(), getComputedStyle(e).fontSize, getComputedStyle(e).fontWeight])')
    if empties:
        check('기록 없음 글씨 13.5px · 600', all(e[0] == '기록 없음' and e[1] == '13.5px' and e[2] == '600' for e in empties), empties)
    else:
        check('기록 없음 글씨 13.5px · 600', False, '기록 없음 없음')
    vals = page.eval_on_selector_all('#pfWriteBody .pf-lock-val:not(.empty)',
                                     'els => els.map(e => [e.textContent.trim(), getComputedStyle(e).fontSize])')
    check('기록 있는 값은 큰 글씨 유지(18px)', all(v[1] == '18px' for v in vals), vals)

    # ---------- 책벌레 집중듣기 · 흘려듣기 ----------
    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(800)
    page.click('#bugTabs .bug-tab[data-tab="listen"]')
    page.wait_for_timeout(900)
    lq = page.eval_on_selector_all('#bugListenSection .btn-time', 'els => els.map(e => e.textContent.trim())')
    check('집중듣기 시간 버튼 5개 (안함 제거)', lq == ['+5분', '+15분', '+30분', '+1시간', '직접입력'], lq)
    page.screenshot(path=os.path.join(SHOT, f'{TAG}-listen.png'))
    page.click('#bugTabs .bug-tab[data-tab="stream"]')
    page.wait_for_timeout(900)
    sq = page.eval_on_selector_all('#bugStreamSection .stream-today-quick .btn-time', 'els => els.map(e => e.textContent.trim())')
    check('흘려듣기 시간 버튼 3개 (안함 제거)', sq == ['+15분', '+30분', '+1시간'], sq)
    sd = page.eval_on_selector_all('#bugStreamDetail .sd-quick button', 'els => els.map(e => e.textContent.trim())')
    check('흘려듣기 상세 카드에 안함 없음', all('안함' not in x for x in sd), sd)
    page.screenshot(path=os.path.join(SHOT, f'{TAG}-stream.png'))

    # 화면 어디에도 '안함' 글씨가 남지 않았는지 (모든 탭)
    left = {}
    for view in ['portfolio', 'scan', 'library', 'stats', 'settings']:
        page.click(f'.tabbar button[data-view="{view}"]')
        page.wait_for_timeout(700)
        body = page.evaluate("document.body.innerText")
        if '안함' in body:
            left[view] = [ln for ln in body.split('\n') if '안함' in ln][:3]
    check('전체 화면에 안함 버튼 없음', not left, left)

    check('콘솔 오류 0', len(errors) == 0, errors[:5])
    b.close()

failed = [k for k, v in result['checks'].items() if not v['ok']]
print('\n결과:', 'ALL PASS' if not failed else 'FAIL — ' + ', '.join(failed))
json.dump(result, open(os.path.join(SHOT, f'{TAG}-result.json'), 'w'), ensure_ascii=False, indent=2)
sys.exit(0 if not failed else 1)
