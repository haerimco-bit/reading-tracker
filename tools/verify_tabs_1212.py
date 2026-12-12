#!/usr/bin/env python3
"""검증 — 책벌레·책나무·포트폴리오 상단 탭 통일 + 달력·검색창 순백 + 은우·지우 알약 차콜

사용:
    python3 tools/serve_and_run.py 8833 python3 tools/verify_tabs_1212.py
    python3 tools/verify_tabs_1212.py https://haerimco-bit.github.io/reading-tracker/index.html?v=... live
"""
import json, os, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8833/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'tabs1212'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

WARM = 'rgb(248, 247, 243)'      # #f8f7f3
WHITE = 'rgb(255, 255, 255)'     # #ffffff
LINE = 'rgb(236, 231, 222)'      # #ece7de
INK = 'rgb(17, 17, 17)'          # #111111
DARK = 'rgb(51, 51, 51)'         # #333333
CHARC = 'rgb(82, 82, 91)'        # #52525b
RING = 'rgb(82, 82, 91) 0px 0px 0px 1.5px'

errors, result = [], {'url': URL, 'checks': {}}


def check(name, ok, detail=''):
    result['checks'][name] = {'ok': bool(ok), 'detail': str(detail)}
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail != '' else ''))


def cs(page, sel, prop):
    if page.locator(sel).count() == 0:
        return 'MISSING'
    return page.eval_on_selector(sel, '(el, p) => getComputedStyle(el)[p]', prop)


def css(page, sel):
    if page.locator(sel).count() == 0:
        return {}
    return page.eval_on_selector(sel, '''el => {
        const s = getComputedStyle(el);
        return {bg: s.backgroundColor, color: s.color, radius: s.borderTopLeftRadius,
                pad: s.padding, border: s.borderTopWidth + ' ' + s.borderTopStyle + ' ' + s.borderTopColor,
                shadow: s.boxShadow, weight: s.fontWeight, size: s.fontSize};
    }''')


def bar_set(page, bar, btn, label):
    b = css(page, bar)
    ok = b and b['bg'] == WARM and b['border'] == '1px solid ' + LINE and b['radius'] == '14px' and b['pad'] == '6px' and b['shadow'] != 'none'
    check(label + ' 바깥 바(#f8f7f3·1px #ece7de·r14·p6·shadow)', ok, b)
    off = page.locator(btn).evaluate_all('els => els.filter(e => !e.classList.contains("on")).map(e => {const s=getComputedStyle(e); return [s.backgroundColor, s.color, s.borderTopLeftRadius, s.fontWeight, s.fontSize];})')
    check(label + ' 비활성 탭(투명·#333·r999·800·12.5px)',
          len(off) > 0 and all(x == ['rgba(0, 0, 0, 0)', DARK, '999px', '800', '12.5px'] for x in off), off)
    on = css(page, btn + '.on')
    check(label + ' 활성 탭(흰 알약·#111·900·차콜 링)',
          on and on['bg'] == WHITE and on['color'] == INK and on['weight'] == '900'
          and on['radius'] == '999px' and on['shadow'].startswith(RING), on)


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(900)

    # ---------- 은우·지우 (상단 공통 헤더) ----------
    check('헤더 은우 활성 알약 = 차콜 #52525b · 흰 글씨',
          cs(page, '#btnTopEunwoo', 'backgroundColor') == CHARC and cs(page, '#btnTopEunwoo', 'color') == WHITE,
          (cs(page, '#btnTopEunwoo', 'backgroundColor'), cs(page, '#btnTopEunwoo', 'color')))
    check('헤더 지우 비활성 = 미색 바탕 #f8f7f3 · 검정 글씨',
          cs(page, '#btnTopJiu', 'backgroundColor') == WARM and cs(page, '#btnTopJiu', 'color') == INK,
          (cs(page, '#btnTopJiu', 'backgroundColor'), cs(page, '#btnTopJiu', 'color')))
    page.click('#btnTopJiu')
    page.wait_for_timeout(250)
    check('지우 누르면 차콜로 전환',
          cs(page, '#btnTopJiu', 'backgroundColor') == CHARC and cs(page, '#btnTopEunwoo', 'backgroundColor') == WARM,
          (cs(page, '#btnTopJiu', 'backgroundColor'), cs(page, '#btnTopEunwoo', 'backgroundColor')))
    page.screenshot(path='%s/%s-header-jiu.png' % (SHOT, TAG))
    page.click('#btnTopEunwoo')
    page.wait_for_timeout(250)

    # ---------- 책벌레 ----------
    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(500)
    bar_set(page, 'body.view-scan .bug-nav-bar', 'body.view-scan .bug-tab', '책벌레')
    check('책벌레 검색창 흰 바탕 #ffffff',
          cs(page, 'body.view-scan .bug-search-inner', 'backgroundColor') == WHITE
          and cs(page, 'body.view-scan .bug-search-inner', 'borderTopColor') == LINE,
          (cs(page, 'body.view-scan .bug-search-inner', 'backgroundColor'),
           cs(page, 'body.view-scan .bug-search-inner', 'borderTopColor')))
    page.screenshot(path='%s/%s-bug.png' % (SHOT, TAG))
    page.click('body.view-scan .bug-tab:nth-child(2)')
    page.wait_for_timeout(400)
    check('책벌레 탭 클릭 전환(영어책 활성)',
          page.eval_on_selector_all('body.view-scan .bug-tab', 'els => els.filter(e=>e.classList.contains("on")).map(e=>e.textContent.trim())') == ['영어책'],
          page.eval_on_selector_all('body.view-scan .bug-tab', 'els => els.filter(e=>e.classList.contains("on")).map(e=>e.textContent.trim())'))
    page.screenshot(path='%s/%s-bug-en.png' % (SHOT, TAG))
    page.click('body.view-scan .bug-tab:nth-child(1)')
    page.wait_for_timeout(300)

    # 집중듣기·흘려듣기 검색창도 흰색
    page.click('body.view-scan .bug-tab:nth-child(3)')
    page.wait_for_timeout(400)
    check('집중듣기 검색창 흰 바탕',
          page.evaluate('''() => {const el = document.querySelector('#bugListenQ').closest('.bug-search-inner');
              return el ? getComputedStyle(el).backgroundColor : 'MISSING';}''') == WHITE,
          page.evaluate('''() => {const el = document.querySelector('#bugListenQ').closest('.bug-search-inner');
              return el ? getComputedStyle(el).backgroundColor : 'MISSING';}'''))
    page.click('body.view-scan .bug-tab:nth-child(4)')
    page.wait_for_timeout(400)
    check('흘려듣기 검색창 흰 바탕',
          page.evaluate('''() => {const el = document.querySelector('#bugStreamQ').closest('.bug-search-inner');
              return el ? getComputedStyle(el).backgroundColor : 'MISSING';}''') == WHITE,
          page.evaluate('''() => {const el = document.querySelector('#bugStreamQ').closest('.bug-search-inner');
              return el ? getComputedStyle(el).backgroundColor : 'MISSING';}'''))
    page.screenshot(path='%s/%s-bug-stream.png' % (SHOT, TAG))
    page.click('body.view-scan .bug-tab:nth-child(1)')
    page.wait_for_timeout(300)

    # ---------- 책나무 ----------
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(700)
    if page.locator('.lib-lang-switch').count() == 0:
        check('책나무 한글책/영어책/영어영상 탭 존재', False, 'lib-lang-switch 없음')
    else:
        bar_set(page, '.lib-lang-switch', '.lib-lang-switch button', '책나무')
        check('책나무 검색창 흰 바탕 #ffffff',
              cs(page, '.search-row', 'backgroundColor') == WHITE and cs(page, '.search-row', 'borderTopColor') == LINE,
              (cs(page, '.search-row', 'backgroundColor'), cs(page, '.search-row', 'borderTopColor')))
        page.screenshot(path='%s/%s-tree.png' % (SHOT, TAG))
        page.click('.lib-lang-switch button:nth-child(2)')
        page.wait_for_timeout(600)
        check('책나무 탭 클릭 전환(영어책 활성)',
              page.eval_on_selector_all('.lib-lang-switch button', 'els => els.filter(e=>e.classList.contains("on")).map(e=>e.textContent.trim())') == ['영어책'],
              page.eval_on_selector_all('.lib-lang-switch button', 'els => els.filter(e=>e.classList.contains("on")).map(e=>e.textContent.trim())'))
        page.screenshot(path='%s/%s-tree-en.png' % (SHOT, TAG))
        page.click('.lib-lang-switch button:nth-child(1)')
        page.wait_for_timeout(500)

    # ---------- 포트폴리오 ----------
    page.click('.tabbar button[data-view="portfolio"]')
    page.wait_for_timeout(600)
    bar_set(page, '.pf-main-bar', '.pf-mode-btn', '포트폴리오')
    sw = css(page, '.pf-mode-switch')
    check('포트폴리오 속박스 없음(투명·그림자 없음·p0)',
          sw and sw['bg'] == 'rgba(0, 0, 0, 0)' and sw['shadow'] == 'none' and sw['pad'] == '0px', sw)
    cal = css(page, '.pf-cal-card')
    check('달력 배경 순백 #ffffff · 테두리 #ece7de',
          cal and cal['bg'] == WHITE and cal['border'] == '1px solid ' + LINE, cal)
    check('달력 날짜 셀 스타일 유지(sel=차콜·sun=빨강)',
          cs(page, '.pf-cal-cell.sel .pf-cal-num', 'backgroundColor') == CHARC
          and cs(page, '#view-portfolio .pf-cal-cell.sun .pf-cal-num', 'color') == 'rgb(239, 68, 68)',
          (cs(page, '.pf-cal-cell.sel .pf-cal-num', 'backgroundColor'),
           cs(page, '#view-portfolio .pf-cal-cell.sun .pf-cal-num', 'color')))
    page.screenshot(path='%s/%s-pf.png' % (SHOT, TAG))
    page.click('#btnPfView')
    page.wait_for_timeout(700)
    check('포트폴리오 탭 클릭 전환(학습노트 보기 활성)',
          page.eval_on_selector_all('.pf-mode-btn', 'els => els.filter(e=>e.classList.contains("on")).map(e=>e.textContent.trim())') == ['학습노트 보기'],
          page.eval_on_selector_all('.pf-mode-btn', 'els => els.filter(e=>e.classList.contains("on")).map(e=>e.textContent.trim())'))
    check('보기 모드에서도 활성 탭 흰 알약·차콜 링',
          cs(page, '#btnPfView', 'backgroundColor') == WHITE and cs(page, '#btnPfView', 'boxShadow').startswith(RING),
          (cs(page, '#btnPfView', 'backgroundColor'), cs(page, '#btnPfView', 'boxShadow')))
    page.screenshot(path='%s/%s-pf-view.png' % (SHOT, TAG))
    page.click('#btnPfWrite')
    page.wait_for_timeout(500)

    # 다른 화면(통계·설정) 세그먼트도 같은 톤인지
    page.click('.tabbar button[data-view="stats"]')
    page.wait_for_timeout(700)
    for sel, label in (('.stat-type-switch', '통계 책통계|학습시간'), ('.stat-cat-switch', '통계 영어책|한글책|집중|흘려'), ('.topbar-units', '통계 권수|쪽수')):
        b2 = css(page, sel)
        check(label + ' 바(#f8f7f3·1px #ece7de·r14)',
              b2 and b2['bg'] == WARM and b2['border'] == '1px solid ' + LINE, b2)
        on2 = css(page, sel + ' button.on')
        check(label + ' 활성 탭(흰 알약·차콜 링)',
              on2 and on2['bg'] == WHITE and on2['shadow'].startswith(RING), on2)
    page.screenshot(path='%s/%s-stats.png' % (SHOT, TAG))
    page.click('.tabbar button[data-view="settings"]')
    page.wait_for_timeout(500)
    page.screenshot(path='%s/%s-settings.png' % (SHOT, TAG))

    # 책나무 Plan 1|2|3 도 같은 톤인지
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(800)
    b3 = css(page, '.wk-plans')
    on3 = css(page, '.wk-plan.on')
    check('책나무 Plan 1|2|3 바(#f8f7f3·1px #ece7de·r14)', b3 and b3['bg'] == WARM and b3['border'] == '1px solid ' + LINE, b3)
    check('책나무 Plan 활성(흰 알약·차콜 링)', on3 and on3['bg'] == WHITE and on3['shadow'].startswith(RING), on3)

    # 가로 넘침 확인(탭 바가 390 폭을 넘지 않는지)
    for view, name in (('scan', '책벌레'), ('library', '책나무'), ('portfolio', '포트폴리오')):
        page.click('.tabbar button[data-view="%s"]' % view)
        page.wait_for_timeout(450)
        over = page.evaluate('() => document.documentElement.scrollWidth - window.innerWidth')
        check(name + ' 가로 스크롤 없음', over <= 1, over)

    check('콘솔 오류 0건', len(errors) == 0, errors)

    # ---------- 360 폭 ----------
    page.set_viewport_size({'width': 360, 'height': 800})
    for view, name in (('scan', 'bug'), ('library', 'tree'), ('portfolio', 'pf')):
        page.click('.tabbar button[data-view="%s"]' % view)
        page.wait_for_timeout(500)
        over = page.evaluate('() => document.documentElement.scrollWidth - window.innerWidth')
        check('360 ' + view + ' 가로 넘침 없음', over <= 1, over)
        page.screenshot(path='%s/%s-360-%s.png' % (SHOT, TAG, name))
    b.close()

fails = [k for k, v in result['checks'].items() if not v['ok']]
print('\n== %d checks, %d FAIL ==' % (len(result['checks']), len(fails)))
for f in fails:
    print('FAILED:', f)
json.dump(result, open('%s/%s-result.json' % (SHOT, TAG), 'w'), ensure_ascii=False, indent=1)
sys.exit(1 if fails else 0)
