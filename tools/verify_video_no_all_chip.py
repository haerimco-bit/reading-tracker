#!/usr/bin/env python3
"""검증 — (1) 영어영상 '전체' 칩 제거·JD1 기본, (2) 책나무 통합 검색(보유 책 → 한글책 → 영어책 → 영어영상 → 온라인)

사용:
    python3 tools/serve_and_run.py 8827 python3 tools/verify_video_no_all_chip.py [URL] [스크린샷폴더] [TAG]
"""
import json, os, re, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8827/index.html'
SHOT = sys.argv[2] if len(sys.argv) > 2 else '/workspace/reading-tracker-screenshots'
TAG = sys.argv[3] if len(sys.argv) > 3 else 'video-chips-local'
os.makedirs(SHOT, exist_ok=True)

CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

ROOT = '/workspace/reading-tracker'
raw = open(f'{ROOT}/data/videos.js', encoding='utf-8').read()
VIDEOS = json.loads(re.search(r'window\.__VIDEOS\s*=\s*(\{.*\})', raw, re.S).group(1))['videos']
BOOKS = json.load(open(f'{ROOT}/data/books.json'))['books']

stage_counts = {}
for v in VIDEOS:
    stage_counts[v['stage']] = stage_counts.get(v['stage'], 0) + 1


def nloose(t):
    return re.sub(r'\s+', '', (t or '')).lower()


def cats_of(b):
    return [b.get('category')] + [a.get('category') for a in (b.get('appearances') or []) if a]


def held(b):
    return any('우리집책장' in (c or '') for c in cats_of(b))


def is_ko(b):
    c = b.get('category') or ''
    if c == '새 영어책':
        return False
    if c in ('새 한글책', '직접 등록'):
        return True
    return not re.match(r'^J\d+$', b.get('level') or '')


def book_hit(b, q):
    return any(q in nloose(b.get(k)) for k in ('title', 'author', 'titleEn', 'koTitle'))


def video_hit(v, q):
    return (q in nloose(v.get('title')) or q in nloose(v.get('titleEn')) or q in nloose(v.get('titleKo'))
            or any(q in nloose(c) for c in (v.get('categories') or [])))


def expected(qraw):
    """통합 검색 결과 — (묶음 라벨, 항목) 순서"""
    q = nloose(qraw)
    hk, he, ko, en = [], [], [], []
    for b in BOOKS:
        if not book_hit(b, q):
            continue
        if held(b):
            (hk if is_ko(b) else he).append(b)
        else:
            (ko if is_ko(b) else en).append(b)
    vids = [v for v in VIDEOS if video_hit(v, q)]
    groups = []
    if hk or he:
        groups.append(('우리집 책장', [b['title'] for b in hk + he]))
    if ko:
        groups.append(('한글책', [b['title'] for b in ko]))
    if en:
        groups.append(('영어책', [b['title'] for b in en]))
    if vids:
        groups.append(('영어영상', [v['title'] for v in vids]))
    return groups


STATE = {'v': 1, 'seeded': True, 'reads': [], 'custom': [], 'notes': [], 'bookPages': {},
         'owned': [], 'listening': [], 'customVideos': [], 'challenges': {}, 'reading': []}

errors, net_bad = [], []
result = {'url': URL, 'checks': {}}


def check(name, ok, detail=''):
    result['checks'][name] = {'ok': bool(ok), 'detail': detail}
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail != '' else ''))


def shot(page, name):
    page.screenshot(path=os.path.join(SHOT, f'{TAG}-{name}.png'), full_page=True)


def chips(page):
    return page.eval_on_selector_all('#catChips .chip',
                                     'els => els.map(e => ({t: e.textContent.trim(), on: e.classList.contains("on")}))')


def txt(page, sel):
    return page.eval_on_selector(sel, 'el => el.textContent.trim()')


def dom_groups(page):
    return page.eval_on_selector_all('#bookGrid .search-group', 'els => els.map(e => e.textContent.trim())')


def dom_entries(page):
    """#bookGrid 안의 카드 제목과 그 카드가 속한 묶음 라벨"""
    return page.evaluate("""() => {
        const out = []; let g = '';
        for (const el of document.querySelectorAll('#bookGrid > *')) {
            if (el.classList.contains('search-group')) { g = el.firstElementChild.textContent.trim(); continue; }
            if (el.classList.contains('book')) out.push([g, (el.querySelector('.tt') || {}).textContent || '']);
        }
        return out;
    }""")


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                        is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.on('response', lambda r: net_bad.append((r.status, r.url)) if (r.status >= 400 and r.url.startswith(URL.split('/index.html')[0])) else None)
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(600)

    # ================= 1) 영어영상 탭 — '전체' 칩 제거 =================
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(400)
    tabs = page.eval_on_selector_all('#libLangSwitch button', 'els => els.map(e => e.textContent.trim())')
    check('책나무 상단 탭 3개 (한글책·영어책·영어영상)', tabs == ['한글책', '영어책', '영어영상'], tabs)
    check('우리집책장 탭 없음', '우리집책장' not in tabs, tabs)

    page.click('#libLangSwitch button[data-lib-lang="video"]')
    page.wait_for_timeout(700)
    ch = chips(page)
    labels = [c['t'] for c in ch]
    check('영어영상 — 전체 칩 없음', '전체' not in labels, labels)
    check('영어영상 — JD1~JD9 9개 칩', labels == [f'JD{i}' for i in range(1, 10)], labels)
    check('영어영상 — JD1 기본 선택', ch[0]['on'] and not any(c['on'] for c in ch[1:]), ch[:3])
    check('영어영상 — JD1 편수·문구', txt(page, '#libCount') == f'JD1 영어영상 {stage_counts["JD1"]}편 중 {stage_counts["JD1"]}편 표시',
          txt(page, '#libCount'))
    check('영어영상 — JD1 카드 수', page.locator('#bookGrid .book').count() == stage_counts['JD1'],
          page.locator('#bookGrid .book').count())
    shot(page, '01-video-jd1')

    bad = []
    for i in range(2, 10):
        page.click(f'#catChips .chip >> text="JD{i}"')
        page.wait_for_timeout(420)
        c = chips(page)
        on = [x['t'] for x in c if x['on']]
        n = page.locator('#bookGrid .book').count()
        if on != [f'JD{i}'] or n != stage_counts[f'JD{i}'] or not txt(page, '#libCount').startswith(f'JD{i} 영어영상'):
            bad.append((i, on, n, txt(page, '#libCount')))
    check('영어영상 — JD2~JD9 전환 정상', not bad, bad)
    shot(page, '02-video-jd9')

    # ================= 2) 통합 검색 — 영어영상 탭에서 =================
    page.click('#catChips .chip >> text="JD1"')
    page.wait_for_timeout(300)
    Q = '공룡'
    page.fill('#q', Q)
    page.wait_for_timeout(1100)
    exp = expected(Q)
    got = dom_entries(page)
    exp_head = [g for g, _ in exp]
    got_head = [re.sub(r'[0-9,]+\s*[권편]$', '', g) for g in dom_groups(page)]
    check(f'통합 검색({Q}) — 영어영상 탭에서도 책까지 나옴',
          sum(1 for g, _ in got if g in ('한글책', '영어책')) > 0, [g for g in got_head])
    check(f'통합 검색({Q}) — 묶음 순서(보유 → 한글 → 영어 → 영상)', got_head == exp_head, (exp_head, got_head))
    seq_ok = [t for _, t in got][:len([t for _, ts in exp for t in ts])] == [t for _, ts in exp for t in ts]
    check(f'통합 검색({Q}) — 항목 순서가 보유→한글→영어→영상과 일치', seq_ok,
          (len(got), sum(len(ts) for _, ts in exp)))
    check(f'통합 검색({Q}) — 영상 결과 포함', any(g == '영어영상' for g, _ in got), got_head)
    check(f'통합 검색({Q}) — 결과 문구', txt(page, '#libCount').startswith(f'‘{Q}’ 통합 검색 — 책'),
          txt(page, '#libCount'))
    check(f'통합 검색({Q}) — 보유 책에 🏠 표시', page.eval_on_selector_all('#bookGrid .shelf-mark', 'els => els.length') > 0,
          page.eval_on_selector_all('#bookGrid .shelf-mark', 'els => els.length'))
    check(f'통합 검색({Q}) — 카드에 종류·영역 줄', page.eval_on_selector_all('#bookGrid .lv2', 'els => els.length') > 0)
    check(f'통합 검색({Q}) — 온라인 검색 칸이 아래에 열림', page.eval_on_selector('#libOnlineSec', 'el => !el.hidden'))
    shot(page, '03-unified-search-video-tab')

    # 보유 책 카드가 '우리집 책장' 묶음에 있는지 (첫 보유 책 제목)
    first_held = exp[0][1][0] if exp and exp[0][0] == '우리집 책장' else None
    if first_held:
        firsts = [t for g, t in got if g == '우리집 책장'][:1]
        check(f'통합 검색({Q}) — 보유 책이 맨 위 묶음에', firsts == [first_held], (firsts, first_held))

    # 검색어를 지우면 영어영상 JD1로 복귀
    page.fill('#q', '')
    page.wait_for_timeout(800)
    ch2 = chips(page)
    check('검색 지움 — 영어영상 JD1 화면 복귀', ch2 and ch2[0]['t'] == 'JD1' and ch2[0]['on']
          and page.locator('#bookGrid .book').count() == stage_counts['JD1'], txt(page, '#libCount'))
    check('검색 지움 — 온라인 칸 닫힘', page.eval_on_selector('#libOnlineSec', 'el => el.hidden'))

    # ================= 3) 통합 검색 — 한글책 탭에서 (영어 보유 책 포함) =================
    page.click('#libLangSwitch button[data-lib-lang="ko"]')
    page.wait_for_timeout(500)
    Q2 = 'Magic'
    page.fill('#q', Q2)
    page.wait_for_timeout(1100)
    exp2 = expected(Q2)
    got2 = dom_entries(page)
    heads2 = dom_groups(page)
    check(f'통합 검색({Q2}) — 한글책 탭에서도 영어책·보유 책 포함',
          any(g == '우리집 책장' for g, _ in got2) and any(g == '영어책' for g, _ in got2), heads2)
    check(f'통합 검색({Q2}) — 순서 일치',
          [t for _, t in got2][:len([t for _, ts in exp2 for t in ts])] == [t for _, ts in exp2 for t in ts],
          (len(got2), [t for _, ts in exp2 for t in ts]))
    check(f'통합 검색({Q2}) — 영상 결과 포함', any(g == '영어영상' for g, _ in got2), heads2)
    shot(page, '04-unified-search-ko-tab')

    # 책 카드 → 도서 정보 시트 (단계·종류·영역·쪽수·보유 배지)
    page.locator('#bookGrid .book').first.click()
    page.wait_for_timeout(600)
    sheet = page.eval_on_selector('#sheet', 'el => el.innerText')
    check('통합 검색 — 책 카드 → 도서 정보 시트', page.eval_on_selector('#modal', 'el => !el.hidden'))
    keys = [k for k in ['단계', '종류', '영역', '출판사', '쪽수', 'ISBN', '읽은 기록'] if k in sheet]
    check('도서 정보 시트 — 단계·종류·영역·쪽수 등 표시', len(keys) >= 4, keys)
    check('도서 정보 시트 — 우리집 책장 보유 배지', '우리집 책장' in sheet or page.locator('#sheet .bi-shelf').count() > 0,
          sheet[:120])
    shot(page, '05-book-sheet')
    page.click('#dClose')
    page.wait_for_timeout(300)

    # 영상 결과 → 흘려듣기 기록 시트
    page.evaluate("""() => { for (const el of document.querySelectorAll('#bookGrid > *')) {
        if (el.classList.contains('search-group') && el.textContent.includes('영어영상')) {
            let n = el.nextElementSibling; el.scrollIntoView();
            if (n && n.classList.contains('book')) { n.click(); return; } } } }""")
    page.wait_for_timeout(600)
    vtext = page.eval_on_selector('#sheet', 'el => el.innerText')
    check('통합 검색 — 영상 카드 → 영상 정보 시트·흘려듣기 버튼',
          page.eval_on_selector('#modal', 'el => !el.hidden') and '흘려듣기에서 기록' in vtext, vtext[:80])
    shot(page, '06-video-sheet')
    page.click('#dClose')
    page.wait_for_timeout(300)

    # 검색어를 지우면 한글책 위클리 칩으로 복귀
    page.fill('#q', '')
    page.wait_for_timeout(900)
    ko_chips = [c['t'] for c in chips(page)]
    check('검색 지움 — 한글책 위클리 화면 복귀', ko_chips and '위클리' in ko_chips[0], ko_chips[:3])

    # ================= 4) 영어책 탭은 그대로 =================
    page.click('#libLangSwitch button[data-lib-lang="en"]')
    page.wait_for_timeout(500)
    en_chips = [c['t'] for c in chips(page)]
    check('영어책 — 베스트 칩 유지(전체 없음)', en_chips and '전체' not in en_chips, en_chips[:4])

    # ================= 5) 새로고침 복원 =================
    page.click('#libLangSwitch button[data-lib-lang="video"]')
    page.wait_for_timeout(400)
    page.reload(wait_until='networkidle')
    page.wait_for_timeout(900)
    check('새로고침 — 영어영상 탭 복원', page.eval_on_selector('#libLangSwitch button.on', 'el => el.dataset.libLang') == 'video')
    ch3 = chips(page)
    check('새로고침 — 전체 칩 없이 JD1 선택', ch3 and ch3[0]['t'] == 'JD1' and ch3[0]['on'], ch3[:2])
    page.evaluate("""() => localStorage.setItem('rt_last_view', JSON.stringify(
        {view:'library', who:'eunwoo', bugTab:'korean', statCat:'english', statKind:'books',
         statUnit:'books', pfMode:'write', libLang:'video'}))""")
    page.reload(wait_until='networkidle')
    page.wait_for_timeout(900)
    ch4 = chips(page)
    check('빈 단계 값에서도 JD1 폴백', ch4 and ch4[0]['t'] == 'JD1' and ch4[0]['on'], ch4[:2])

    # ================= 6) 폭 360·390 탭 한 줄 =================
    for W in (390, 360):
        page.set_viewport_size({'width': W, 'height': 844})
        page.wait_for_timeout(300)
        rows = page.eval_on_selector_all('#libLangSwitch button',
                                         'els => els.map(e => Math.round(e.getBoundingClientRect().top))')
        clipped = page.eval_on_selector_all('#libLangSwitch button',
                                            'els => els.map(e => e.scrollWidth > e.clientWidth + 1)')
        check(f'{W}px — 탭 한 줄·글씨 잘림 없음', len(set(rows)) == 1 and not any(clipped), (rows, clipped))
    page.set_viewport_size({'width': 390, 'height': 844})

    check('콘솔 오류 0', len(errors) == 0, errors[:5])
    check('자체 요청 4xx/5xx 0 (외부 API·표지 제외)', len(net_bad) == 0, net_bad[:5])
    b.close()

failed = [k for k, v in result['checks'].items() if not v['ok']]
print('\n결과:', 'ALL PASS' if not failed else 'FAIL — ' + ', '.join(failed))
json.dump(result, open(os.path.join(SHOT, f'{TAG}-result.json'), 'w'), ensure_ascii=False, indent=2)
sys.exit(0 if not failed else 1)
