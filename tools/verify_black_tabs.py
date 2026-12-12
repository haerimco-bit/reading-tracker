#!/usr/bin/env python3
"""검증 — 글씨색 검정 통일 (본문 · 탭 · 스위치 · 칩)

사용:
    python3 tools/serve_and_run.py 8819 tools/verify_black_tabs.py [URL]
    python3 tools/verify_black_tabs.py https://haerimco-bit.github.io/reading-tracker/index.html
"""
import json, os, sys, datetime
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8819/index.html'
SHOT = '/workspace/reading-tracker-screenshots'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'black-tabs'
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
                   {'id': 'r2', 'bid': en['id'], 'who': 'eunwoo', 'date': d(5), 'startPage': '1', 'endPage': '16', 'ts': 2},
                   {'id': 'r3', 'bid': en['id'], 'who': 'jiu', 'date': d(2), 'startPage': '1', 'endPage': '10', 'ts': 3}],
         'custom': [], 'notes': [], 'bookPages': {}, 'owned': [], 'listening': [],
         'customVideos': [], 'challenges': {}, 'reading': []}

INK = 'rgb(17, 17, 17)'
DARK = 'rgb(51, 51, 51)'
NAV_INACTIVE = 'rgb(68, 68, 68)'
errors = []
result = {'url': URL, 'checks': {}}


def check(name, ok, detail=''):
    result['checks'][name] = {'ok': bool(ok), 'detail': str(detail)}
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail != '' else ''))


def color_of(page, sel):
    return page.eval_on_selector(sel, 'el => getComputedStyle(el).color') if page.locator(sel).count() else 'MISSING'


def all_colors(page, sel):
    return page.eval_on_selector_all(sel, 'els => els.map(e => [e.textContent.trim().slice(0,10), getComputedStyle(e).color])')


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1200)

    # ---------- 본문 ----------
    vars_ = page.evaluate("""() => { const cs = getComputedStyle(document.documentElement);
        return {ink: cs.getPropertyValue('--ink').trim(), pfink: cs.getPropertyValue('--pf-ink').trim(),
                muted: cs.getPropertyValue('--muted').trim(), bg: cs.getPropertyValue('--bg').trim(),
                card: cs.getPropertyValue('--card').trim(), line: cs.getPropertyValue('--line').trim(),
                green: cs.getPropertyValue('--green').trim(), red: cs.getPropertyValue('--red').trim(),
                jiu: cs.getPropertyValue('--jiu').trim()}; }""")
    check('--ink #111111', vars_['ink'].lower() == '#111111', vars_['ink'])
    check('--pf-ink #111111', vars_['pfink'].lower() == '#111111', vars_['pfink'])
    check('--muted 보조 글씨 #595550', vars_['muted'].lower() == '#595550', vars_['muted'])
    check('배경 #f6f6f3 유지', vars_['bg'].lower() == '#f6f6f3', vars_['bg'])
    check('카드 #fffdf9 유지', vars_['card'].lower() == '#fffdf9', vars_['card'])
    check('테두리 #e6ddd0 유지', vars_['line'].lower() == '#e6ddd0', vars_['line'])
    check('포인트 차콜 #52525b', vars_['green'].lower() == '#52525b', vars_['green'])
    check('은우 빨강 --red 유지 #d6336c', vars_['red'].lower() == '#d6336c', vars_['red'])
    check('지우 초록 --jiu 유지 #16a34a', vars_['jiu'].lower() == '#16a34a', vars_['jiu'])
    check('본문 글씨 rgb(17,17,17)', page.eval_on_selector('body', 'el => getComputedStyle(el).color') == INK,
          page.eval_on_selector('body', 'el => getComputedStyle(el).color'))
    bg_body = page.eval_on_selector('body', 'el => getComputedStyle(el).backgroundColor')
    check('본문 배경 밝은 한지 #f6f6f3', bg_body == 'rgb(246, 246, 243)', bg_body)

    # ---------- 하단 내비게이션 ----------
    labs = page.eval_on_selector_all('.tabbar button', 'els => els.map(e => [e.textContent.trim(), getComputedStyle(e).color, getComputedStyle(e).fontWeight])')
    check('하단 탭 5개', len(labs) == 5, [l[0] for l in labs])
    inact = [l for l in labs if l[0] != '책벌레']
    check('하단 탭 비활성 라벨 #444444', all(l[1] == NAV_INACTIVE for l in inact), inact)
    act = [l for l in labs if l[0] == '책벌레'][0]
    check('하단 탭 활성 라벨 #111111 굵게', act[1] == INK and act[2] == '900', act)
    icos = page.eval_on_selector_all('.tabbar button .nav-ico', 'els => els.map(e => getComputedStyle(e).color)')
    check('하단 아이콘 비활성 #666666', all(c == 'rgb(102, 102, 102)' for i, c in enumerate(icos) if i != 1), icos)
    check('하단 아이콘 활성 #111111', icos[1] == INK, icos[1])

    # ---------- 상단 고정 헤더: 브랜드 · 은우|지우 알약 ----------
    brand = page.eval_on_selector('.brand-name', 'el => [el.textContent.trim(), getComputedStyle(el).color]')
    check('상단 브랜드 누쥬네도서관 · 검정 글씨', brand[0] == '누쥬네도서관' and brand[1] == INK, brand)
    icon = page.eval_on_selector('.brand-mark', 'el => [el.tagName, el.getAttribute("src") || "", el.complete === true && el.naturalWidth > 0]')
    check('상단 초록 나무 앱 아이콘 (icons/icon-192.png)', icon[0] == 'IMG' and 'icons/' in icon[1] and icon[2] is True, icon)
    brand_font = page.eval_on_selector('.brand-name', 'el => [getComputedStyle(el).fontFamily, getComputedStyle(el).fontWeight, getComputedStyle(el).letterSpacing]')
    check('상단 브랜드 간판체 (Noto Serif KR)', 'Noto Serif KR' in brand_font[0], brand_font)
    kids = page.eval_on_selector_all('.top-kid', 'els => els.map(e => [e.textContent.trim(), getComputedStyle(e).color, getComputedStyle(e).backgroundColor])')
    check('상단 은우·지우 알약 2개', [k[0] for k in kids] == ['은우', '지우'], kids)
    check('상단 알약 비활성 흰색 바탕 + 검정 글씨', kids[1][1] == INK and kids[1][2] == 'rgb(248, 247, 243)', kids[1])
    check('상단 알약 활성 차콜(#52525b) 바탕 + 흰 글씨', kids[0][1] == 'rgb(255, 255, 255)' and kids[0][2] == 'rgb(82, 82, 91)', kids[0])
    dots = page.eval_on_selector_all('.top-kid .dot', 'els => els.map(e => getComputedStyle(e).backgroundColor)')
    check('은우 빨강 점 · 지우 초록 점', dots == ['rgb(214, 51, 108)', 'rgb(22, 163, 74)'], dots)
    check('본문 큰 아이 스위치는 숨김', page.eval_on_selector('#bugChildSwitch', 'el => el.hidden || getComputedStyle(el).display === "none"'))
    btabs = page.eval_on_selector_all('#bugTabs .bug-tab', 'els => els.map(e => [e.textContent.trim(), getComputedStyle(e).color, e.classList.contains("on")])')
    check('책벌레 카테고리 탭 4개', [t[0] for t in btabs] == ['한글책', '영어책', '집중듣기', '흘려듣기'], [t[0] for t in btabs])
    check('카테고리 탭 비활성 #333333', all(t[1] == DARK for t in btabs if not t[2]), [t for t in btabs if not t[2]])
    check('카테고리 탭 활성 #111111', all(t[1] == INK for t in btabs if t[2]), [t for t in btabs if t[2]])
    subs = page.eval_on_selector_all('.bug-subnav-bar .bug-sublink',
                                     'els => els.map(e => [e.textContent.trim(), getComputedStyle(e).color, getComputedStyle(e).borderBottomColor, e.classList.contains("on")])')
    check('밑줄 서브탭 있음', len(subs) >= 3, [s[0] for s in subs])
    on_sub = page.eval_on_selector('.bug-sublink.on', 'el => [el.textContent.trim(), getComputedStyle(el).color, getComputedStyle(el).borderBottomColor]')
    check('서브탭 활성 #111111 + 밑줄 #111111', on_sub[1] == INK and on_sub[2] == INK, on_sub)
    off_subs = [s for s in subs if s[0] != on_sub[0]]
    check('서브탭 비활성 #333333', all(s[1] == DARK for s in off_subs), off_subs)

    # ---------- 포트폴리오 ----------
    page.click('.tabbar button[data-view="portfolio"]')
    page.wait_for_timeout(900)
    pfkids = page.eval_on_selector_all('.top-kid', 'els => els.map(e => [e.textContent.trim(), getComputedStyle(e).color, getComputedStyle(e).backgroundColor])')
    check('포트폴리오에서도 상단 알약 그대로', pfkids[0][0] == '은우' and pfkids[1][0] == '지우', pfkids)
    check('포트폴리오 큰 아이 스위치 숨김', page.eval_on_selector('#pfChildSwitch', 'el => el.hidden || getComputedStyle(el).display === "none"'))
    modes = page.eval_on_selector_all('.pf-mode-btn', 'els => els.map(e => [e.textContent.trim(), getComputedStyle(e).color])')
    check('학습노트 쓰기|보기 비활성 #333333', modes[1][1] == DARK, modes)
    check('학습노트 쓰기|보기 활성 #111111', modes[0][1] == INK, modes[0])
    tracks = page.evaluate("""() => {
        const g = (sel) => { const el = document.querySelector(sel); return el ? [getComputedStyle(el).backgroundColor, getComputedStyle(el).boxShadow, getComputedStyle(el).borderColor] : null; };
        return {kid: g('.top-kid:not(.on)'), mode: g('.pf-mode-btn.on')};
    }""")
    check('탭 트랙 밝은 아이보리 #f8f7f3', tracks['kid'] and tracks['kid'][0] == 'rgb(248, 247, 243)', tracks['kid'])
    check('활성 알약 깨끗한 흰색 #ffffff', tracks['mode'] and tracks['mode'][0] == 'rgb(255, 255, 255)', tracks['mode'])
    check('비활성 알약 연한 테두리 #ece7de', tracks['kid'] and tracks['kid'][2] == 'rgb(236, 231, 222)', tracks['kid'])
    page.screenshot(path=os.path.join(SHOT, f'{TAG}-portfolio.png'))

    # ---------- 책나무 ----------
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(900)
    # 위클리 칩을 눌러 Plan 1·2·3 탭과 월 스트립을 띄운다
    wk_chip = page.locator('#catChips .chip', has_text='3학년 위클리').first
    if wk_chip.count():
        wk_chip.click()
        page.wait_for_timeout(900)
    plans = page.eval_on_selector_all('#wkPlans .wk-plan', 'els => els.map(e => [e.textContent.trim(), getComputedStyle(e).color])')
    if plans:
        check('Plan 1·2·3 비활성 #333333', all(p[1] == DARK for p in plans if not p[1] == INK), plans)
        check('Plan 1·2·3 활성 #111111', any(p[1] == INK for p in plans), plans)
    else:
        check('Plan 1·2·3 비활성 #333333', False, '탭 없음')
    months = page.eval_on_selector_all('#wkMonths .wk-month', 'els => els.map(e => [e.textContent.trim(), getComputedStyle(e).color])')
    if months:
        check('월 스트립 활성 #111111', any(m[1] == INK for m in months), [m for m in months if m[1] == INK][:3])
        check('월 스트립 비활성 #444444', all(m[1] == 'rgb(68, 68, 68)' for m in months if m[1] != INK), months[:4])
    chips = page.eval_on_selector_all('#catChips .chip', 'els => els.map(e => [e.textContent.trim(), getComputedStyle(e).color, getComputedStyle(e).backgroundColor])')
    check('책나무 필터 칩 있음', len(chips) > 0, [c[0] for c in chips][:6])
    if chips:
        on_chip = [c for c in chips if c[2] == 'rgb(82, 82, 91)']
        off_chip = [c for c in chips if c[2] != 'rgb(82, 82, 91)']
        check('칩 활성(진한 배경) 글씨 #fff 유지', all(c[1] == 'rgb(255, 255, 255)' for c in on_chip), on_chip[:3])
        check('칩 비활성 글씨 #111111', all(c[1] == INK for c in off_chip), off_chip[:6])
    page.screenshot(path=os.path.join(SHOT, f'{TAG}-library.png'))

    # ---------- 통계 ----------
    page.click('.tabbar button[data-view="stats"]')
    page.wait_for_timeout(900)
    units = page.eval_on_selector_all('#statUnitSwitch button', 'els => els.map(e => [e.textContent.trim(), getComputedStyle(e).color])')
    check('권수|쪽수 비활성 #333333', units[1][1] == DARK, units)
    check('권수|쪽수 활성 #111111', units[0][1] == INK, units[0])
    types = page.eval_on_selector_all('#statTypeSwitch button', 'els => els.map(e => [e.textContent.trim(), getComputedStyle(e).color])')
    check('책 통계|학습 시간 비활성 #333333', types[1][1] == DARK, types)
    check('책 통계|학습 시간 활성 #111111', types[0][1] == INK, types[0])
    cats = page.eval_on_selector_all('#statCatSwitch button', 'els => els.map(e => [e.textContent.trim(), getComputedStyle(e).color])')
    check('통계 구분 탭 4개', [c[0] for c in cats] == ['영어책', '한글책', '집중듣기', '흘려듣기'], [c[0] for c in cats])
    stat_on = page.eval_on_selector('#statCatSwitch button.on', 'el => [el.textContent.trim(), getComputedStyle(el).color]')
    check('통계 구분 활성 #111111', stat_on[1] == INK, stat_on)
    check('통계 구분 비활성 #333333', all(c[1] == DARK for c in cats if c[0] != stat_on[0]), cats)
    in_stats = page.evaluate("() => !!document.querySelector('#view-stats #statUnitSwitch')")
    check('권수|쪽수 탭이 통계 화면 안으로 이동', in_stats)
    page.screenshot(path=os.path.join(SHOT, f'{TAG}-stats.png'))

    # ---------- 의미 색 유지 (은우 빨강 · 지우 초록) ----------
    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(700)
    red = page.eval_on_selector_all('.log-item .w.eon', 'els => els.map(e => getComputedStyle(e).color)')
    check('은우 빨강 글씨 유지', all(c == 'rgb(214, 51, 108)' for c in red) if red else True, red)
    page.screenshot(path=os.path.join(SHOT, f'{TAG}-scan.png'))

    check('콘솔 오류 0', len(errors) == 0, errors[:5])
    b.close()

failed = [k for k, v in result['checks'].items() if not v['ok']]
print('\n결과:', 'ALL PASS' if not failed else 'FAIL — ' + ', '.join(failed))
json.dump(result, open(os.path.join(SHOT, f'{TAG}-result.json'), 'w'), ensure_ascii=False, indent=2)
sys.exit(0 if not failed else 1)
