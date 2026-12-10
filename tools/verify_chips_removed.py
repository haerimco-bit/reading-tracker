#!/usr/bin/env python3
"""검증 — 집중듣기·흘려듣기 단계별 검색 칩 제거 + 검색·통계 4구분 탭

사용:
    python3 tools/verify_chips_removed.py [URL] [스크린샷폴더] [TAG]
"""
import json, os, sys, datetime
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8819/index.html'
SHOT = sys.argv[2] if len(sys.argv) > 2 else '/workspace/reading-tracker-screenshots'
TAG = sys.argv[3] if len(sys.argv) > 3 else 'chips-local'
os.makedirs(SHOT, exist_ok=True)

CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

books = json.load(open('/workspace/reading-tracker/data/books.json'))['books']
ko = next(b for b in books if (b.get('level') or '').startswith('JK') and b.get('pages'))
en = next(b for b in books if (b.get('level') or '').startswith('J') and not (b.get('level') or '').startswith('JK') and b.get('pages'))
today = datetime.date.today()
d = lambda n: (today - datetime.timedelta(days=n)).isoformat()

READS = [
    {'id': 'r1', 'bid': ko['id'], 'who': 'eunwoo', 'date': d(3), 'startPage': '1', 'endPage': '20', 'ts': 1},
    {'id': 'r2', 'bid': en['id'], 'who': 'eunwoo', 'date': d(5), 'startPage': '1', 'endPage': '16', 'ts': 2},
]
NOTES = [
    {'who': 'eunwoo', 'date': d(1), 'items': {'listen': {'min': 40, 'memo': 'Magic Tree House',
        'books': [{'id': en['id'], 'title': '집중듣기 책', 'level': en.get('level', 'J3'), 'min': 40, 'lastMin': 40}]}}},
    {'who': 'eunwoo', 'date': d(2), 'items': {'stream': {'min': 30, 'memo': 'Peppa',
        'logs': [{'rid': 'l1', 'date': d(2), 'min': 30, 'title': 'Peppa Pig', 'stage': 'JD1'}], 'videos': []}}},
]
STATE = {
    'v': 1, 'seeded': True, 'reads': READS, 'custom': [], 'notes': NOTES, 'bookPages': {},
    'owned': [], 'listening': [], 'customVideos': [], 'challenges': {}, 'reading': [],
}

errors, net_bad = [], []
result = {'url': URL, 'checks': {}}


def check(name, ok, detail=''):
    result['checks'][name] = {'ok': bool(ok), 'detail': detail}
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail != '' else ''))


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
    page.on('response', lambda r: net_bad.append((r.status, r.url)) if (r.status >= 400 and r.url.startswith(URL.split('/index.html')[0])) else None)
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(800)

    # ---------- 하단 탭 일러스트 아이콘 ----------
    navs = page.eval_on_selector_all('.tabbar button', 'els => els.map(e => e.textContent.trim())')
    check('하단 탭 5개 라벨', navs == ['포트폴리오', '책벌레', '책나무', '통계', '설정'], navs)
    check('하단 탭 이모지 없음(전부 SVG)', page.eval_on_selector_all('.tabbar button',
          'els => els.every(e => !/[\\u{1F300}-\\u{1FAFF}\\u{2600}-\\u{27BF}]/u.test(e.textContent))'))
    svg_n = page.eval_on_selector_all('.tabbar button .nav-ico svg', 'els => els.length')
    check('하단 탭 SVG 5개', svg_n == 5, svg_n)
    sizes = page.eval_on_selector_all('.tabbar button .nav-ico svg',
        'els => els.map(e => { const r = e.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; })')
    check('하단 탭 SVG 24×24 (단순 기호)', all(s == [24, 24] for s in sizes), sizes)
    op = page.eval_on_selector_all('.tabbar button .nav-ico', 'els => els.map(e => getComputedStyle(e).opacity)')
    check('아이콘 5개 모두 불투명', all(o == '1' for o in op), op)
    pill = page.eval_on_selector('.tabbar button.on .nav-ico', 'el => getComputedStyle(el).backgroundColor')
    check('활성 탭 아이콘에 차콜 배경 필', pill.startswith('rgba(82, 82, 91'), pill)
    labs = page.eval_on_selector_all('.tabbar button', 'els => els.map(e => getComputedStyle(e).color)')
    check('비활성 라벨 짙은 회색 #444444', all(c == 'rgb(68, 68, 68)' for i, c in enumerate(labs) if i != 1), labs)
    check('활성 라벨 또렷한 검정 #111111', labs[1] == 'rgb(17, 17, 17)', labs[1])
    icos = page.eval_on_selector_all('.tabbar button .nav-ico', 'els => els.map(e => getComputedStyle(e).color)')
    check('비활성 아이콘 #666666', all(c == 'rgb(102, 102, 102)' for i, c in enumerate(icos) if i != 1), icos)
    check('활성 아이콘 #111111', icos[1] == 'rgb(17, 17, 17)', icos[1])
    weights = page.eval_on_selector_all('.tabbar button', 'els => els.map(e => getComputedStyle(e).fontWeight)')
    check('활성 라벨 굵게(900)', weights[1] == '900' and all(w != '900' for i, w in enumerate(weights) if i != 1), weights)
    # 단순 기호 아이콘 — 단색(currentColor) 라인
    st = page.eval_on_selector_all('.tabbar button svg', 'els => els.map(e => ({fill: e.getAttribute("fill"), stroke: e.getAttribute("stroke"), sw: e.getAttribute("stroke-width")}))')
    check('아이콘 5개 모두 fill=none · stroke=currentColor', all(x['fill'] == 'none' and x['stroke'] == 'currentColor' for x in st), st)
    check('아이콘 선 굵기 1.9', all(x['sw'] == '1.9' for x in st), [x['sw'] for x in st])
    hard = page.eval_on_selector_all('.tabbar button svg *',
        'els => els.filter(e => e.getAttribute("fill") && !["none","currentColor"].includes(e.getAttribute("fill"))).length')
    check('아이콘에 하드코딩 색 없음(단색 기호)', hard == 0, hard)
    paths = page.eval_on_selector_all('.tabbar button svg', 'els => els.map(e => e.querySelectorAll("path,circle,rect").length)')
    check('아이콘마다 기호 요소 1개 이상', all(n >= 1 for n in paths), paths)
    page.screenshot(path=f'{SHOT}/{TAG}-00-nav.png', clip={'x': 0, 'y': 844 - 90, 'width': 390, 'height': 90})

    # ---------- 집중듣기 ----------
    page.click('#bugTabs .bug-tab[data-tab="listen"]')
    page.wait_for_timeout(800)
    check('집중듣기 — 단계 칩(#bugListenJChips) 없음', page.locator('#bugListenJChips').count() == 0)
    leftovers = page.eval_on_selector_all(
        '#bugListenSearchCard .chip, #bugListenSection .jd-chips-row',
        'els => els.map(e => e.textContent.trim()).slice(0,3)')
    check('집중듣기 — 검색카드에 칩 버튼 없음', len(leftovers) == 0, leftovers)
    check('집중듣기 — 검색창 맨 위 유지', page.eval_on_selector('#bugListenQ', 'el => !!el'))
    q_top = page.eval_on_selector('#bugListenQ', 'el => el.getBoundingClientRect().top')
    card_top = page.eval_on_selector('#bugListenSearchCard', 'el => el.getBoundingClientRect().top')
    check('집중듣기 — 검색창이 카드 안 맨 위', 0 <= q_top - card_top <= 40, round(q_top - card_top, 1))
    shot(page, '01-listen-clean')

    h0 = page.eval_on_selector('#bugListenBookResults', 'el => (el.hidden && !el.textContent.trim()) ? 0 : Math.round(el.getBoundingClientRect().height)')
    check('집중듣기 — 검색 전 목록 숨김', h0 == 0, h0)
    page.fill('#bugListenQ', 'Magic Tree House')
    page.wait_for_timeout(1600)
    n = page.locator('#bugListenBookResults .video-pick-item').count()
    check('집중듣기 — 검색어 입력 시 결과 표시', n > 0, n)
    shot(page, '02-listen-search')
    page.fill('#bugListenQ', '')
    page.wait_for_timeout(500)
    h1 = page.eval_on_selector('#bugListenBookResults', 'el => el.hidden')
    check('집중듣기 — 검색어 지우면 목록 다시 숨김', h1)

    # ---------- 흘려듣기 ----------
    page.click('#bugTabs .bug-tab[data-tab="stream"]')
    page.wait_for_timeout(900)
    check('흘려듣기 — 단계 칩(#bugStreamJdChips) 없음', page.locator('#bugStreamJdChips').count() == 0)
    leftovers2 = page.eval_on_selector_all(
        '#bugStreamSearchCard .chip, #bugStreamSearchCard .jd-chips-row',
        'els => els.map(e => e.textContent.trim()).slice(0,3)')
    check('흘려듣기 — 검색카드에 칩 버튼 없음', len(leftovers2) == 0, leftovers2)
    check('흘려듣기 — ＋ 새 영상 등록 버튼 유지', page.locator('#btnNewCustomVideo').count() == 1)
    check('흘려듣기 — 새 영상 등록 단계 <select> 유지', page.locator('#bugNewVideoStage').count() == 1)
    shot(page, '03-stream-clean')

    page.fill('#bugStreamQ', 'Peppa')
    page.wait_for_timeout(900)
    n2 = page.locator('#bugStreamVideoResults .video-pick-item').count()
    check('흘려듣기 — 검색어 입력 시 결과 표시', n2 > 0, n2)
    shot(page, '04-stream-search')
    page.fill('#bugStreamQ', '')
    page.wait_for_timeout(500)
    hint = page.eval_on_selector('#bugStreamVideoResults', 'el => el.textContent.trim()')
    check('흘려듣기 — 검색어 지우면 안내문', '영상 제목을 입력하면' in hint, hint[:80])

    # 검색 결과를 골라 시간 입력 패널까지 (칩 없이도 동작)
    page.fill('#bugStreamQ', 'Peppa')
    page.wait_for_timeout(900)
    if page.locator('#bugStreamVideoResults .video-pick-item').count():
        page.locator('#bugStreamVideoResults .video-pick-item').first.click()
        page.wait_for_timeout(700)
        check('흘려듣기 — 결과 선택 시 시간 입력 카드', page.locator('#bugStreamDetail').count() >= 1
              and page.eval_on_selector('#bugStreamDetail', 'el => !el.hidden'))
        shot(page, '05-stream-card')
    else:
        check('흘려듣기 — 결과 선택 시 시간 입력 카드', False, '결과 없음')

    # ---------- 포트폴리오: 3번째 칸(학습노트) 상단 바 색 통일 ----------
    page.click('.tabbar button[data-view="portfolio"]')
    page.wait_for_timeout(800)
    bar = page.eval_on_selector('.pf-editor-bar', 'el => ({bg: getComputedStyle(el).backgroundColor, vis: !!(el.offsetWidth || el.offsetHeight)})')
    check('포트폴리오 — 학습노트 상단 바 보임', bar['vis'], bar)
    check('포트폴리오 — 상단 바 배경 #52525b', bar['bg'] == 'rgb(82, 82, 91)', bar['bg'])
    # 상단 불러오기 버튼·달력 선택칸도 같은 색인지
    impbg = page.eval_on_selector('#btnPfImport', 'el => getComputedStyle(el).backgroundColor')
    check('포트폴리오 — 불러오기 버튼과 같은 색', impbg == bar['bg'], (impbg, bar['bg']))
    selbg = page.eval_on_selector('#pfCalGrid .pf-cal-cell.sel .pf-cal-num', 'el => getComputedStyle(el).backgroundColor')
    check('포트폴리오 — 달력 선택 날짜와 같은 색', selbg == bar['bg'], (selbg, bar['bg']))
    page.eval_on_selector('#pfBarDraft', 'el => el.hidden = false')
    page.wait_for_timeout(200)
    draft = page.eval_on_selector('#pfBarDraft', 'el => getComputedStyle(el).color')
    check('포트폴리오 — 임시 배지 글자도 #52525b', draft == 'rgb(82, 82, 91)', draft)
    shot(page, '05b-portfolio-write')
    page.click('#btnPfView')
    page.wait_for_timeout(500)
    bar2 = page.eval_on_selector('.pf-editor-bar', 'el => getComputedStyle(el).backgroundColor')
    check('포트폴리오 — 보기 모드에서도 같은 색', bar2 == 'rgb(82, 82, 91)', bar2)
    imp_hidden = page.eval_on_selector('#pfImportCard', 'el => el.hidden || !el.offsetParent')
    btn_hidden = page.eval_on_selector('#btnPfImport', 'el => !el.offsetParent')
    check('포트폴리오 — 보기 모드에서 책벌레 불러오기 숨김', imp_hidden and btn_hidden, (imp_hidden, btn_hidden))
    shot(page, '05c-portfolio-view')
    page.click('#btnPfWrite')
    page.wait_for_timeout(400)
    imp_back = page.eval_on_selector('#pfImportCard', 'el => !el.hidden && !!el.offsetParent')
    check('포트폴리오 — 쓰기 모드로 돌아오면 책벌레 불러오기 다시 보임', imp_back)

    # 앱 전체 포인트 컬러
    brand = page.eval_on_selector('.brand-name', 'el => [el.textContent.trim(), getComputedStyle(el).color]')
    check('상단 고정 브랜드 누쥬네도서관(검정)', brand[0] == '누쥬네도서관' and brand[1] == 'rgb(17, 17, 17)', brand)
    kid = page.eval_on_selector('.top-kid.on', 'el => [el.textContent.trim(), getComputedStyle(el).backgroundColor]')
    check('상단 은우 알약 활성 차콜', kid[0] == '은우' and kid[1] == 'rgb(31, 36, 40)', kid)
    theme = page.eval_on_selector('meta[name="theme-color"]', 'el => el.content')
    check('meta theme-color #52525b', theme.lower() == '#52525b', theme)
    check('manifest theme_color #52525b', json.load(open('/workspace/reading-tracker/manifest.webmanifest'))['theme_color'].lower() == '#52525b')

    # ---------- 통계: 4구분 탭 ----------
    page.click('.tabbar button[data-view="stats"]')
    page.wait_for_timeout(600)
    cats = page.eval_on_selector_all('#statCatSwitch button', 'els => els.map(e => e.textContent.trim())')
    check('통계 — 구분 탭 4개 (전체 없음)', cats == ['영어책', '한글책', '집중듣기', '흘려듣기'], cats)
    check('통계 — 전체 버튼 없음', page.locator('#statCatSwitch button[data-cat="all"]').count() == 0)
    check('통계 — 기본 선택 영어책', page.eval_on_selector('#statCatSwitch button.on', 'el => el.textContent.trim()') == '영어책')
    check('통계 — 기본 aria-selected 영어책', page.eval_on_selector('#statCatSwitch button[data-cat="english"]', 'el => el.getAttribute("aria-selected")') == 'true')
    check('통계 — 기본 화면이 권수(책) 통계', page.eval_on_selector('#statBooksUnit', 'el => !el.hidden'))
    k0 = page.eval_on_selector_all('#kpis .kpi .v', 'els => els.map(e => e.textContent.trim())')
    check('통계 — 영어책 읽은 횟수 1', k0 and k0[0] == '1', k0)
    shot(page, '06-stat-english')

    flow = [('korean', '한글책'), ('listen', '집중듣기'), ('stream', '흘려듣기'), ('english', '영어책')]
    for cat, label in flow:
        page.click(f'#statCatSwitch button[data-cat="{cat}"]')
        page.wait_for_timeout(450)
        on = page.eval_on_selector('#statCatSwitch button.on', 'el => el.dataset.cat')
        n_on = page.eval_on_selector_all('#statCatSwitch button.on', 'els => els.length')
        listen = cat in ('listen', 'stream')
        unit_switch_hidden = page.eval_on_selector('#statUnitSwitch', 'el => el.hidden || !el.offsetParent')
        books_hidden = page.eval_on_selector('#statBooksUnit', 'el => el.hidden')
        listen_hidden = page.eval_on_selector('#statListenUnit', 'el => el.hidden')
        check(f'통계 — {label} 전환 (버튼 1개만 선택)', on == cat and n_on == 1, (on, n_on))
        check(f'통계 — {label} 화면 구성', books_hidden == listen and listen_hidden != listen and unit_switch_hidden == listen,
              (books_hidden, listen_hidden, unit_switch_hidden))
        shot(page, f'07-stat-{cat}')

    # 권수|쪽수 전환 (영어책 / 한글책)
    for cat, label in [('english', '영어책'), ('korean', '한글책')]:
        page.click(f'#statCatSwitch button[data-cat="{cat}"]')
        page.wait_for_timeout(400)
        page.click('#statUnitSwitch button[data-unit="pages"]')
        page.wait_for_timeout(450)
        pages_vis = page.eval_on_selector('#statPagesUnit', 'el => !el.hidden')
        check(f'통계 — {label} 쪽수 통계 표시', pages_vis)
        shot(page, f'08-stat-{cat}-pages')
        page.click('#statUnitSwitch button[data-unit="books"]')
        page.wait_for_timeout(400)
        check(f'통계 — {label} 권수로 복귀', page.eval_on_selector('#statBooksUnit', 'el => !el.hidden'))

    # 집중듣기 → 학습 시간 통계 → 책 통계 복귀 시 unbearable 없음
    page.click('#statCatSwitch button[data-cat="listen"]')
    page.wait_for_timeout(400)
    page.click('#statTypeSwitch button[data-stat="time"]')
    page.wait_for_timeout(400)
    page.click('#statTypeSwitch button[data-stat="books"]')
    page.wait_for_timeout(400)
    check('통계 — 학습시간 갔다 와도 집중듣기 유지', page.eval_on_selector('#statCatSwitch button.on', 'el => el.dataset.cat') == 'listen')

    check('콘솔 오류 0', len(errors) == 0, errors[:5])
    check('자체 요청 4xx/5xx 0 (외부 API·표지 제외)', len(net_bad) == 0, net_bad[:5])
    b.close()

failed = [k for k, v in result['checks'].items() if not v['ok']]
print('\n결과:', 'ALL PASS' if not failed else 'FAIL — ' + ', '.join(failed))
json.dump(result, open(os.path.join(SHOT, f'{TAG}-result.json'), 'w'), ensure_ascii=False, indent=2)
sys.exit(0 if not failed else 1)
