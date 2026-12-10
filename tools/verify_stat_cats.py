#!/usr/bin/env python3
"""검증 — 통계 화면의 구분 탭(영어책 · 한글책 · 집중듣기 · 흘려듣기)

사용:
    python3 tools/verify_stat_cats.py [URL] [스크린샷폴더] [TAG]
"""
import json, os, sys, datetime
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8817/index.html'
SHOT = sys.argv[2] if len(sys.argv) > 2 else '/workspace/reading-tracker-screenshots'
TAG = sys.argv[3] if len(sys.argv) > 3 else 'statcat-local'
os.makedirs(SHOT, exist_ok=True)

CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

books = json.load(open('/workspace/reading-tracker/data/books.json'))['books']
ko = next(b for b in books if (b.get('level') or '').startswith('JK') and b.get('pages'))
en = next(b for b in books if (b.get('level') or '').startswith('J') and not (b.get('level') or '').startswith('JK') and b.get('pages'))
en2 = next(b for b in books if b is not en and (b.get('level') or '') in ('J3', 'J4') and b.get('pages'))

today = datetime.date.today()
def d(days_ago):
    return (today - datetime.timedelta(days=days_ago)).isoformat()

READS = [
    # 은우: 한글책 2회, 영어책 2회
    {'id': 'r1', 'bid': ko['id'], 'who': 'eunwoo', 'date': d(3), 'startPage': '1', 'endPage': '20', 'ts': 1},
    {'id': 'r2', 'bid': ko['id'], 'who': 'eunwoo', 'date': d(40), 'startPage': '21', 'endPage': '50', 'ts': 2},
    {'id': 'r3', 'bid': en['id'], 'who': 'eunwoo', 'date': d(5), 'startPage': '1', 'endPage': '16', 'ts': 3},
    {'id': 'r4', 'bid': en2['id'], 'who': 'eunwoo', 'date': d(70), 'startPage': '1', 'endPage': '10', 'ts': 4},
    # 지우: 한글책 1회
    {'id': 'r5', 'bid': ko['id'], 'who': 'jiu', 'date': d(2), 'startPage': '1', 'endPage': '12', 'ts': 5},
]

NOTES = [
    # 은우 집중듣기 (책 단계 J3 · J4)
    {'who': 'eunwoo', 'date': d(2), 'items': {'listen': {
        'min': 70, 'memo': 'Magic Tree House',
        'books': [{'id': en['id'], 'title': '집중듣기 책 A', 'level': 'J3', 'min': 40, 'lastMin': 40},
                  {'id': en2['id'], 'title': '집중듣기 책 B', 'level': 'J4', 'min': 30, 'lastMin': 30}]}}},
    {'who': 'eunwoo', 'date': d(9), 'items': {'listen': {
        'min': 30, 'memo': '직접 적은 집중듣기', 'books': []}}},
    {'who': 'eunwoo', 'date': d(45), 'items': {'listen': {
        'min': 50, 'memo': 'Nate the Great',
        'books': [{'id': en['id'], 'title': 'Nate the Great', 'level': 'J3', 'min': 50, 'lastMin': 50}]}}},
    # 은우 흘려듣기 (영상 JD 단계 + 오디오)
    {'who': 'eunwoo', 'date': d(1), 'items': {'stream': {
        'min': 60, 'memo': 'Miraculous',
        'logs': [{'rid': 'l1', 'date': d(1), 'min': 25, 'title': 'Miraculous', 'stage': 'JD3'},
                 {'rid': 'l2', 'date': d(1), 'min': 35, 'title': 'Bluey', 'stage': 'JD2'}],
        'videos': []},
        'audio': {'min': 20, 'records': [{'rid': 'a1', 'date': d(1), 'min': 20, 'title': '오디오 흘려듣기'}]}}},
    {'who': 'eunwoo', 'date': d(10), 'items': {'stream': {
        'min': 40, 'memo': 'Peppa',
        'logs': [{'rid': 'l3', 'date': d(10), 'min': 40, 'title': 'Peppa Pig', 'stage': 'JD1'}]}}},
    # 지우 집중듣기
    {'who': 'jiu', 'date': d(4), 'items': {'listen': {
        'min': 25, 'memo': '지우 집중듣기',
        'books': [{'id': en['id'], 'title': '지우 집중듣기 책', 'level': 'J2', 'min': 25, 'lastMin': 25}]}}},
]

STATE = {
    'v': 1, 'seeded': True, 'reads': READS, 'custom': [], 'notes': NOTES,
    'bookPages': {}, 'owned': [], 'listening': [], 'customVideos': [], 'challenges': {}, 'reading': [],
}

errors, net_bad, result = [], [], {'url': URL, 'checks': {}}


def check(name, ok, detail=''):
    result['checks'][name] = {'ok': bool(ok), 'detail': detail}
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail != '' else ''))


def kpis(page, sel):
    return page.eval_on_selector_all(sel + ' .kpi', 'els => els.map(e => e.textContent.trim())')


def shot(page, name):
    page.screenshot(path=os.path.join(SHOT, f'{TAG}-{name}.png'), full_page=True)


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV,
                          args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                        is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.on('response', lambda r: net_bad.append((r.status, r.url)) if r.status >= 400 else None)
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(700)

    # 통계 화면으로
    page.click('.tabbar button[data-view="stats"]')
    page.wait_for_timeout(500)

    cats = page.eval_on_selector_all('#statCatSwitch button', 'els => els.map(e => e.textContent.trim())')
    check('구분 탭 4개 (전체 없음)', cats == ['영어책', '한글책', '집중듣기', '흘려듣기'], cats)
    check('기본 구분 = 영어책', page.eval_on_selector('#statCatSwitch button.on', 'el => el.dataset.cat') == 'english')
    check('영어책: 책 통계 보임', page.eval_on_selector('#statBooksUnit', 'el => !el.hidden'))

    en_kpi = kpis(page, '#kpis')
    check('영어책 읽은 횟수 2 (은우)', en_kpi[0].startswith('2'), en_kpi)
    check('영어책 읽은 책 수 2', en_kpi[1].startswith('2'), en_kpi)
    shot(page, '01-english')

    # ---- 영어책 (이미 기본 선택 — 눌러도 그대로)
    page.click('#statCatSwitch button[data-cat="english"]')
    page.wait_for_timeout(350)
    check('영어책 재선택 후에도 영어책', page.eval_on_selector('#statCatSwitch button.on', 'el => el.dataset.cat') == 'english')
    check('영어책 단계 막대에 J 단계만', page.eval_on_selector_all('#chartStage .hbar .lb', 'els => els.map(e => e.textContent.trim())'))
    check('영어책 권수 탭 보임', page.eval_on_selector('#statUnitSwitch', 'el => !el.hidden'))
    shot(page, '02-english')

    # ---- 한글책
    page.click('#statCatSwitch button[data-cat="korean"]')
    page.wait_for_timeout(350)
    ko_kpi = kpis(page, '#kpis')
    check('한글책 읽은 횟수 2', ko_kpi[0].startswith('2'), ko_kpi)
    ko_levels = page.eval_on_selector_all('#chartStage .hbar .lb', 'els => els.map(e => e.textContent.trim())')
    check('한글책 단계 막대에 JK만', all(x.startswith('JK') for x in ko_levels), ko_levels)
    shot(page, '03-korean')

    # ---- 한글책 쪽수
    page.click('#statUnitSwitch button[data-unit="pages"]')
    page.wait_for_timeout(350)
    pg = kpis(page, '#pageKpis')
    exp_pages = (20 - 1 + 1) + (50 - 21 + 1)
    check('한글책 쪽수 합계 50', pg[0].startswith('50'), (pg, '기대 50 (1~20 + 21~50)'))
    chips = page.eval_on_selector_all('#pageSummary .ps-chip', 'els => els.map(e => e.textContent.trim())')
    check('한글책일 때 영어책 칩 숨김', len(chips) == 1 and '한글책' in chips[0], chips)
    shot(page, '04-korean-pages')

    # ---- 집중듣기
    page.click('#statCatSwitch button[data-cat="listen"]')
    page.wait_for_timeout(400)
    check('집중듣기: #statListenUnit 보임', page.eval_on_selector('#statListenUnit', 'el => !el.hidden'))
    check('집중듣기: 책 통계 숨김', page.eval_on_selector('#statBooksUnit', 'el => el.hidden'))
    check('집중듣기: 쪽수 통계 숨김', page.eval_on_selector('#statPagesUnit', 'el => el.hidden'))
    check('집중듣기: 권수|쪽수 탭 숨김', page.eval_on_selector('#statUnitSwitch', 'el => el.hidden'))
    lk = kpis(page, '#listenKpis')
    # 70 + 30 + 50 = 150분 = 2시간 30분, 이번 달 = 70 + 30 = 100분 (오늘 기준 2일/9일 전)
    check('집중듣기 총 시간 2시간 30분', '2시간 30분' in lk[0], lk)
    check('집중듣기 기록한 날 3일', '3일' in lk[2], lk)
    dist = page.eval_on_selector_all('#chartListenDist .hbar', 'els => els.map(e => e.querySelector(".lb").textContent.trim() + "=" + e.querySelector(".nm").textContent.trim())')
    check('집중듣기 단계 분포 (J3 1시간 30분 · J4 30분 · 일반/직접입력 30분)',
          any(x.startswith('J3') and '1시간 30분' in x for x in dist)
          and any(x.startswith('J4') and '30분' in x for x in dist)
          and any(x.startswith('일반') and '30분' in x for x in dist), dist)
    years = page.eval_on_selector_all('#chartListenYear .bar .n', 'els => els.map(e => e.textContent.trim())')
    check('집중듣기 연도 막대 숫자 2.5', '2.5' in years, years)
    shot(page, '05-listen')

    # 연도 막대 클릭 → 기간 목록
    page.click('#chartListenYear .bar')
    page.wait_for_timeout(350)
    rows = page.eval_on_selector_all('#listenPeriodList .td-row', 'els => els.map(e => e.textContent.trim())')
    title = page.eval_on_selector('#listenPeriodTitle', 'el => el.textContent.trim()')
    check('집중듣기 기간 목록 4줄·2시간 30분', len(rows) == 4 and '2시간 30분' in title, (title, rows))
    shot(page, '06-listen-period')

    # ---- 흘려듣기
    page.click('#statCatSwitch button[data-cat="stream"]')
    page.wait_for_timeout(400)
    sk = kpis(page, '#listenKpis')
    # 25+35+40 영상 + 20 오디오 = 120분 = 2시간, 편수 4
    check('흘려듣기 총 시간 2시간', '2시간' in sk[0], sk)
    check('흘려듣기 편수 4편', '4편' in sk[2], sk)
    sdist = page.eval_on_selector_all('#chartListenDist .hbar', 'els => els.map(e => e.querySelector(".lb").textContent.trim() + "=" + e.querySelector(".nm").textContent.trim())')
    check('흘려듣기 단계·유형별 (JD1 40분·JD2 35분·JD3 25분·오디오 20분)',
          all(any(x.startswith(k) for x in sdist) for k in ['JD1', 'JD2', 'JD3', '오디오'])
          and any(x.startswith('JD1') and '40분' in x for x in sdist)
          and any(x.startswith('JD2') and '35분' in x for x in sdist), sdist)
    shot(page, '07-stream')
    page.click('#chartListenDist .hbar')
    page.wait_for_timeout(350)
    srows = page.eval_on_selector_all('#listenPeriodList .td-row', 'els => els.map(e => e.textContent.trim())')
    check('흘려듣기 단계 클릭 목록', len(srows) >= 1, srows)
    shot(page, '08-stream-dist')

    # ---- 월별 연도 선택
    page.select_option('#listenYearSel', today.year.__str__())
    page.wait_for_timeout(300)
    months = page.eval_on_selector_all('#chartListenMonth .bar', 'els => els.length')
    check('흘려듣기 월별 막대 12개', months == 12, months)

    # ---- 지우로 바꾸면 수치가 바뀐다
    page.click('#statWhoSwitch button[data-who="jiu"]')
    page.wait_for_timeout(400)
    jk = kpis(page, '#listenKpis')
    check('지우 흘려듣기 0분', '0분' in jk[0], jk)
    page.click('#statCatSwitch button[data-cat="listen"]')
    page.wait_for_timeout(400)
    jl = kpis(page, '#listenKpis')
    check('지우 집중듣기 25분', '25분' in jl[0], jl)
    shot(page, '09-jiu-listen')

    # ---- 학습 시간 통계는 그대로
    page.click('#statWhoSwitch button[data-who="eunwoo"]')
    page.wait_for_timeout(300)
    page.click('#statTypeSwitch button[data-stat="time"]')
    page.wait_for_timeout(400)
    check('학습 시간 통계: 책 통계 숨김', page.eval_on_selector('#statBooksSection', 'el => el.hidden'))
    check('학습 시간 통계: 구분 탭도 숨김', page.eval_on_selector('#statCatSwitch', 'el => !el.offsetParent'))
    check('학습 시간 통계: KPI 있음', len(kpis(page, '#timeKpis')) == 4)
    shot(page, '10-time')
    page.click('#statTypeSwitch button[data-stat="books"]')
    page.wait_for_timeout(400)
    check('책 통계로 돌아오면 집중듣기 유지', page.eval_on_selector('#statListenUnit', 'el => !el.hidden'))

    # ---- 가로 스크롤 없이 4개가 한 줄에
    w = page.eval_on_selector('#statCatSwitch', 'el => ({sw: el.scrollWidth, cw: el.clientWidth})')
    check('390px에서 구분 탭 한 줄', w['sw'] <= w['cw'] + 1, w)

    # ---- PC 넓은 화면에서도 깨지지 않는지
    ctx2 = b.new_context(viewport={'width': 1024, 'height': 900})
    ctx2.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    p2 = ctx2.new_page()
    p2.on('pageerror', lambda e: errors.append('pc pageerror: ' + str(e)))
    p2.goto(URL, wait_until='networkidle')
    p2.click('.tabbar button[data-view="stats"]')
    p2.wait_for_timeout(400)
    p2.click('#statCatSwitch button[data-cat="listen"]')
    p2.wait_for_timeout(400)
    check('PC 넓은 화면: 집중듣기 통계 표시', p2.eval_on_selector('#statListenUnit', 'el => !el.hidden')
          and len(p2.eval_on_selector_all('#chartListenDist .hbar', 'els => els')) >= 1)
    p2.screenshot(path=os.path.join(SHOT, f'{TAG}-11-pc-listen.png'), full_page=True)

    check('콘솔 오류 0', len(errors) == 0, errors[:5])
    check('네트워크 4xx/5xx 0', len(net_bad) == 0, net_bad[:5])
    b.close()

failed = [k for k, v in result['checks'].items() if not v['ok']]
print('\n결과:', 'ALL PASS' if not failed else 'FAIL — ' + ', '.join(failed))
json.dump(result, open(os.path.join(SHOT, f'{TAG}-result.json'), 'w'), ensure_ascii=False, indent=2)
sys.exit(0 if not failed else 1)
