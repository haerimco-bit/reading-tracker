#!/usr/bin/env python3
"""책나무 한글책(위클리·베스트) | 영어책(나머지) 분리 + 통계 아이콘 가운데 연한 파랑 확인.

사용:
    python3 tools/serve_and_run.py 8823 python3 tools/verify_library_lang.py [URL] [--live]
"""
import os, sys
from playwright.sync_api import sync_playwright

args = [a for a in sys.argv[1:] if not a.startswith('--')]
LIVE = '--live' in sys.argv
URL = args[0] if args else 'http://127.0.0.1:8823/index.html'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)
TAG = 'live' if LIVE else 'local'

KO_CHIPS = [f'{g}학년 위클리' for g in range(1, 7)] + ['중등 위클리', '중3이상 위클리'] \
    + [f'{g}학년 베스트' for g in range(1, 7)] + ['중등 베스트', '중3이상 베스트']
EN_CHIPS = ['전체', '그림책', '지식책', '그림책같은리더스', '리더스', '챕터북', '소설']

fails = []


def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail else ''))
    if not ok:
        fails.append(name)


def state(page):
    return page.evaluate("""() => {
        const chipEls = [...document.querySelectorAll('#catChips .chip')];
        return {
            chips: chipEls.map(c => c.textContent.trim()),
            chipOn: chipEls.filter(c => c.classList.contains('on')).map(c => c.textContent.trim()),
            switchOn: [...document.querySelectorAll('#libLangSwitch button')]
                .filter(b => b.classList.contains('on')).map(b => b.textContent.trim()),
            switchVisible: !!document.querySelector('#libLangSwitch') &&
                document.querySelector('#libLangSwitch').getBoundingClientRect().height > 0,
            wkPanelVisible: (() => { const p = document.querySelector('#wkPanel');
                return !!p && !p.hidden && p.getBoundingClientRect().height > 0; })(),
            wkMonths: [...document.querySelectorAll('#wkMonths .wk-month')].length,
            gridVisible: (() => { const g = document.querySelector('#bookGrid'); return !!g && !g.hidden; })(),
            count: (document.querySelector('#libCount') || {}).textContent || '',
            cards: document.querySelectorAll('#bookGrid .book').length,
            koOk: filteredBooks().every(b => isKoBook(b)),
            enOk: filteredBooks().every(b => !isKoBook(b)),
            n: filteredBooks().length,
            ui: {libLang: ui.libLang, cat: ui.cat, level: ui.level, wkPlan: ui.wkPlan, wkMonth: ui.wkMonth},
            koTotal: BOOKS.filter(isKoBook).length,
            enTotal: BOOKS.filter(b => !isKoBook(b)).length,
            mem: JSON.parse(localStorage.getItem('rt_last_view') || '{}')
        };
    }""")


def icon_state(page):
    return page.evaluate("""() => {
        const btn = document.querySelector('.tabbar button[data-view="stats"]');
        const svg = btn.querySelector('.nav-ico svg');
        const rects = [...svg.querySelectorAll('rect')].map(r => ({
            fill: r.getAttribute('fill'), opacity: r.getAttribute('opacity'),
            painted: getComputedStyle(r).fill, o: getComputedStyle(r).opacity
        }));
        return {
            cls: svg.getAttribute('class'),
            rects,
            svgOpacity: getComputedStyle(svg).opacity,
            pill: getComputedStyle(btn.querySelector('.nav-ico')).backgroundColor
        };
    }""")


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    errs = []
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=3, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1000)

    # ── 통계 아이콘: 가운데 막대만 연한 파랑
    ic = icon_state(page)
    check('통계 svg 클래스 ni-stats', ic['cls'] == 'ni-stats', ic['cls'])
    check('가운데 막대 연한 파랑 #93c5fd', (ic['rects'][1]['fill'] or '').lower() == '#93c5fd'
          and ic['rects'][1]['painted'] == 'rgb(147, 197, 253)', ic['rects'][1])
    check('양옆 막대는 currentColor + opacity .38',
          ic['rects'][0]['fill'] == 'currentColor' and ic['rects'][0]['opacity'] == '.38'
          and ic['rects'][2]['fill'] == 'currentColor' and ic['rects'][2]['opacity'] == '.38',
          [ic['rects'][0], ic['rects'][2]])
    check('비활성 통계 아이콘 opacity .82', ic['svgOpacity'] == '0.82', ic['svgOpacity'])

    # ── 책나무: 기본 한글책
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(900)
    d = state(page)
    check('한글책/영어책 스위치 보임', d['switchVisible'])
    check('기본은 한글책', d['switchOn'] == ['한글책'], d['switchOn'])
    check('한글책 칩 = 위클리·베스트 (전체 없음)', d['chips'] == KO_CHIPS and '전체' not in d['chips'], d['chips'])
    check('한글책 첫 칩 = 1학년 위클리', d['chips'][:1] == ['1학년 위클리'], d['chips'][:2])
    check('한글책 데이터 = 7,843권 / 영어책 = 2,208권', d['koTotal'] == 7843 and d['enTotal'] == 2208,
          [d['koTotal'], d['enTotal']])
    check('한글책이면 은우 학년 위클리(3학년 위클리)가 열림', d['ui']['cat'] == '위클리 3학년'
          and d['chipOn'] == ['3학년 위클리'] and d['wkPanelVisible'] and d['wkMonths'] == 12,
          [d['ui']['cat'], d['chipOn'], d['wkPanelVisible'], d['wkMonths']])
    page.screenshot(path=f'{SHOT}/lib-{TAG}-ko-weekly.png')

    # ── 영어책 전환
    page.click('#libLangSwitch button[data-lib-lang="en"]')
    page.wait_for_timeout(900)
    d = state(page)
    check('영어책 전환', d['switchOn'] == ['영어책'], d['switchOn'])
    check('영어책 칩 = 전체+그림책·지식책·리더스·챕터북·소설', d['chips'] == EN_CHIPS, d['chips'])
    check('영어책: 전체 선택', d['chipOn'] == ['전체'] and d['ui']['cat'] == '', [d['chipOn'], d['ui']['cat']])
    check('영어책: 위클리 패널 없이 목록', not d['wkPanelVisible'] and d['gridVisible'] and d['cards'] > 0,
          [d['wkPanelVisible'], d['gridVisible'], d['cards']])
    check('영어책 전체 2,208권', d['n'] == 2208 and d['count'].startswith('2,208권'), [d['n'], d['count']])
    check('영어책 목록에 한글책 없음', d['enOk'])
    check('전환 시 wkPlan=1 · wkMonth=null', d['ui']['wkPlan'] == 1 and d['ui']['wkMonth'] is None, d['ui'])
    check('rt_last_view 에 libLang=en 저장', d['mem'].get('libLang') == 'en', d['mem'])
    page.screenshot(path=f'{SHOT}/lib-{TAG}-en-all.png')

    # 영어책 칩 하나 눌러 보기
    page.click('#catChips .chip:has-text("챕터북")')
    page.wait_for_timeout(800)
    d = state(page)
    check('영어책 챕터북 칩 256권', d['ui']['cat'] == '챕터북 베스트' and d['n'] == 256, [d['ui']['cat'], d['n']])
    page.screenshot(path=f'{SHOT}/lib-{TAG}-en-chapter.png')

    # ── 새로고침해도 영어책 상태 유지
    page.reload(wait_until='networkidle')
    page.wait_for_timeout(1200)
    d = state(page)
    check('새로고침 후에도 책나무·영어책 유지', d['switchOn'] == ['영어책'] and d['chips'] == EN_CHIPS,
          [d['switchOn'], d['chips']])

    # ── 영어책 → 한글책으로 되돌아오면 빈 분류 없이 그 아이 학년 위클리
    page.click('#libLangSwitch button[data-lib-lang="ko"]')
    page.wait_for_timeout(900)
    d = state(page)
    check('영어책→한글책: 전체 칩 없이 위클리·베스트', d['chips'] == KO_CHIPS and '전체' not in d['chips'], d['chips'])
    check('영어책→한글책: ui.cat 비어 있지 않고 은우 학년 위클리',
          d['ui']['cat'] == '위클리 3학년' and d['chipOn'] == ['3학년 위클리'], [d['ui'], d['chipOn']])

    # ── 아이 전환 → 한글책·그 아이 학년 위클리
    page.click('.top-kid[data-who="jiu"]')
    page.wait_for_timeout(900)
    d = state(page)
    check('아이 전환 시 한글책 + 지우 학년 위클리(1학년 위클리)',
          d['switchOn'] == ['한글책'] and d['ui']['cat'] == '위클리 1학년', [d['switchOn'], d['ui']['cat']])

    # ── 한글책에는 '전체' 칩이 없다 (지우 = 1학년 위클리, 첫 칩부터 시작)
    d = state(page)
    check('한글책 칩에 전체 없음', '전체' not in d['chips'], d['chips'])
    check('한글책 첫 칩 = 1학년 위클리', d['chips'][:1] == ['1학년 위클리'], d['chips'][:2])
    check('한글책 ui.cat 비어 있지 않고 칩 하나가 선택됨', d['ui']['cat'] != '' and len(d['chipOn']) == 1, [d['ui'], d['chipOn']])
    page.locator('#catChips').screenshot(path=f'{SHOT}/lib-{TAG}-ko-nowhole.png')
    page.screenshot(path=f'{SHOT}/lib-{TAG}-ko-nowhole-page.png')

    # ── 한글책 베스트 칩도 그대로 동작 (1학년 베스트 180권)
    page.click('#catChips .chip:has-text("1학년 베스트")')
    page.wait_for_timeout(900)
    d = state(page)
    check('한글책 1학년 베스트 180권', d['n'] == 180, [d['ui']['cat'], d['n'], d['count']])
    check('한글책 목록에 영어책 없음', d['koOk'])
    page.screenshot(path=f'{SHOT}/lib-{TAG}-ko-best.png')

    # ── 통계 탭 활성: 회색 알약 + opacity 1
    page.click('.tabbar button[data-view="stats"]')
    page.wait_for_timeout(900)
    ic = icon_state(page)
    check('활성 통계 아이콘 opacity 1', ic['svgOpacity'] == '1', ic['svgOpacity'])
    check('통계 활성 바탕 = 기본 회색', ic['pill'] == 'rgba(82, 82, 91, 0.1)', ic['pill'])
    check('활성 상태에서도 가운데 막대 연한 파랑', ic['rects'][1]['painted'] == 'rgb(147, 197, 253)', ic['rects'][1])
    page.locator('.tabbar').screenshot(path=f'{SHOT}/nav-stats-{TAG}-bar-on.png')
    page.screenshot(path=f'{SHOT}/nav-stats-{TAG}-390-on.png')

    # 하단 탭바 전체(책벌레 활성 = 회색 알약) 다시 한 번
    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(700)
    page.locator('.tabbar').screenshot(path=f'{SHOT}/nav-{TAG}-bar-scan-on.png')

    # ── 책벌레 → 흘려듣기: '오디오 흘려듣기' 버튼·패널·글씨 0건
    page.click('#bugTabs .bug-tab[data-tab="stream"]')
    page.wait_for_timeout(900)
    st = page.evaluate("""() => {
        const sec = document.querySelector('#bugStreamSection');
        const txt = (sec ? sec.innerText : '');
        return {
            visible: !!sec && !sec.hidden,
            audioText: (txt.match(/오디오/g) || []).length,
            btn: !!document.querySelector('#btnOpenAudioStream'),
            panel: !!document.querySelector('#bugAudioPanel'),
            title: (document.querySelector('#bugStreamMain .bug-title') || {}).textContent || '',
            radios: document.querySelectorAll('#bugStreamSection input[type=radio], #bugStreamSection input[type=number]').length
        };
    }""")
    check('흘려듣기 화면 보임', st['visible'])
    check('흘려듣기 화면에 "오디오" 글씨 0건', st['audioText'] == 0, st['audioText'])
    check('#btnOpenAudioStream 없음', not st['btn'])
    check('#bugAudioPanel 없음', not st['panel'])
    check('흘려듣기 제목 유지', '흘려듣기 입력' in st['title'], st['title'])
    nv = page.evaluate("""() => {
        const box = document.querySelector('#bugStreamNewVideoBox');
        const sec = document.querySelector('#bugStreamSection');
        const txt = sec ? sec.innerText : '';
        return {
            boxHidden: !!box && box.hidden === true && box.offsetHeight === 0,
            boxOpen: !!box && box.open,
            listless: (txt.match(/목록에 없는/g) || []).length,
            newVideoBtn: !!document.querySelector('#btnNewCustomVideo')
        };
    }""")
    check('기본 흘려듣기 화면에 "목록에 없는" 문구 0건', nv['listless'] == 0, nv['listless'])
    check('#bugStreamNewVideoBox 기본 숨김·접힘', nv['boxHidden'] and not nv['boxOpen'], nv)
    check('＋ 새 영상 등록 버튼은 그대로 있음', nv['newVideoBtn'])
    page.screenshot(path=f'{SHOT}/bug-{TAG}-stream.png')

    # ＋ 새 영상 등록 → 그때만 펼쳐짐
    page.click('#btnNewCustomVideo')
    page.wait_for_timeout(600)
    nv2 = page.evaluate("""() => {
        const box = document.querySelector('#bugStreamNewVideoBox');
        return {hidden: box.hidden, open: box.open, shown: box.offsetHeight > 0,
                summary: (box.querySelector('summary') || {}).textContent || '',
                listless: (document.querySelector('#bugStreamSection').innerText.match(/목록에 없는/g) || []).length};
    }""")
    check('새 영상 등록 버튼 → 박스 펼쳐짐', nv2['open'] and nv2['shown'] and not nv2['hidden'], nv2)
    check('펼쳤을 때도 "목록에 없는" 문구 없음(제목 "새 영상 등록")',
          nv2['listless'] == 0 and '새 영상 등록' in nv2['summary'], nv2)
    page.screenshot(path=f'{SHOT}/bug-{TAG}-stream-newvideo.png')

    # ── 바코드 아이콘(책벌레·책나무) = 촘촘한 세로줄 SVG
    page.click('#bugTabs .bug-tab[data-tab="korean"]')
    page.wait_for_timeout(800)
    bar = page.evaluate("""() => {
        const out = {};
        for (const id of ['btnBugBarcode', 'btnLibBarcode']) {
            const b = document.querySelector('#' + id);
            if (!b) { out[id] = {missing: true}; continue; }
            const svg = b.querySelector('svg');
            const r = b.getBoundingClientRect();
            const sr = svg ? svg.getBoundingClientRect() : null;
            out[id] = {
                text: b.textContent.trim(),
                hasSvg: !!svg,
                rects: svg ? svg.querySelectorAll('rect').length : 0,
                box: sr ? [Math.round(sr.width), Math.round(sr.height)] : null,
                btnBox: [Math.round(r.width), Math.round(r.height)],
                visible: r.width > 0 && r.height > 0,
                fill: svg ? getComputedStyle(svg).fill : ''
            };
        }
        return out;
    }""")
    o = bar['btnBugBarcode']
    check('btnBugBarcode: 텍스트 기호 없이 SVG 9개 세로줄', o.get('hasSvg') and o.get('rects') == 9 and o.get('text') == '', o)
    check('btnBugBarcode: 화면에 보이고 세로줄이 세로로 김', o.get('visible') and o.get('box', [0, 0])[1] >= 12
          and o.get('box', [0, 0])[1] > 0 and o.get('box', [0, 0])[0] >= 16, o)
    page.locator('#bugSearchInput').locator('xpath=..').screenshot(path=f'{SHOT}/barcode-{TAG}-bug.png')

    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(900)
    o = page.evaluate("""() => {
        const b = document.querySelector('#btnLibBarcode');
        const svg = b && b.querySelector('svg');
        const r = b ? b.getBoundingClientRect() : null;
        const sr = svg ? svg.getBoundingClientRect() : null;
        return {text: b ? b.textContent.trim() : '', hasSvg: !!svg, rects: svg ? svg.querySelectorAll('rect').length : 0,
                box: sr ? [Math.round(sr.width), Math.round(sr.height)] : null,
                visible: !!r && r.width > 0 && r.height > 0, fill: svg ? getComputedStyle(svg).fill : ''};
    }""")
    check('btnLibBarcode: 텍스트 기호 없이 SVG 9개 세로줄', o.get('hasSvg') and o.get('rects') == 9 and o.get('text') == '', o)
    check('btnLibBarcode: 화면에 보이고 세로줄이 세로로 김', o.get('visible') and o.get('box', [0, 0])[1] >= 12
          and o.get('box', [0, 0])[0] >= 16, o)
    page.locator('.search-row').screenshot(path=f'{SHOT}/barcode-{TAG}-lib.png')

    # 360px 폰
    ctx.close()
    ctx = b.new_context(viewport={'width': 360, 'height': 800}, device_scale_factor=3, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1000)
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(800)
    page.click('#libLangSwitch button[data-lib-lang="en"]')
    page.wait_for_timeout(800)
    check('360px 가로 스크롤 없음', not page.evaluate('document.documentElement.scrollWidth > window.innerWidth'))
    page.screenshot(path=f'{SHOT}/lib-{TAG}-360-en.png')
    ctx.close()

    check('콘솔/페이지 오류 0', len(errs) == 0, errs[:5])
    b.close()

print('\n결과:', 'ALL PASS' if not fails else 'FAIL — ' + ', '.join(fails))
sys.exit(0 if not fails else 1)
