#!/usr/bin/env python3
"""하단 탭 '포트폴리오' 아이콘 — 폴더 몸통 연한 레드(#fca5a5) · 탭 #f87171,
   활성 알약은 옆 탭과 같은 기본 회색(책벌레·포트폴리오 둘 다) 확인.

사용:
    python3 tools/serve_and_run.py 8822 python3 tools/verify_nav_portfolio_icon.py [URL] [--live]
"""
import os, sys
from playwright.sync_api import sync_playwright

args = [a for a in sys.argv[1:] if not a.startswith('--')]
LIVE = '--live' in sys.argv
URL = args[0] if args else 'http://127.0.0.1:8822/index.html'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)
TAG = 'live' if LIVE else 'local'

fails = []


def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail else ''))
    if not ok:
        fails.append(name)


def info(page):
    return page.evaluate("""() => {
        const q = v => document.querySelector(`.tabbar button[data-view="${v}"]`);
        const svg = q('portfolio').querySelector('.nav-ico svg');
        const rects = [...svg.querySelectorAll('rect')].map(r => ({
            fill: r.getAttribute('fill'), painted: getComputedStyle(r).fill,
            w: +r.getAttribute('width'), h: +r.getAttribute('height')
        }));
        const pill = v => getComputedStyle(q(v).querySelector('.nav-ico')).backgroundColor;
        const opa = v => {
            const s = q(v).querySelector('.nav-ico svg');
            return getComputedStyle(s).opacity;
        };
        return {
            svgClass: svg.getAttribute('class'),
            rects,
            size: [svg.getBoundingClientRect().width, svg.getBoundingClientRect().height],
            on: [...document.querySelectorAll('.tabbar button.on')].map(b => b.dataset.view),
            pills: {scan: pill('scan'), library: pill('library'), portfolio: pill('portfolio'),
                    stats: pill('stats'), settings: pill('settings')},
            opacity: {scan: opa('scan'), library: opa('library'), portfolio: opa('portfolio')},
            barBox: (() => { const r = document.querySelector('.tabbar').getBoundingClientRect();
                return [r.x, r.y, r.width, r.height]; })()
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
    page.wait_for_timeout(900)

    # 1) 기본 화면(책벌레 활성)
    d = info(page)
    check('책벌레 활성 상태로 시작', d['on'] == ['scan'], d['on'])
    check('포트폴리오 svg 클래스 ni-portfolio', d['svgClass'] == 'ni-portfolio', d['svgClass'])
    tab, body = d['rects'][0], d['rects'][1]
    check('폴더 탭 fill #f87171', (tab['fill'] or '').lower() == '#f87171' and tab['painted'] == 'rgb(248, 113, 113)', tab)
    check('폴더 몸통 fill #fca5a5', (body['fill'] or '').lower() == '#fca5a5' and body['painted'] == 'rgb(252, 165, 165)', body)
    check('아이콘 크기 25×25', [round(v) for v in d['size']] == [25, 25], d['size'])
    check('비활성 포트폴리오 opacity .82', d['opacity']['portfolio'] == '0.82', d['opacity']['portfolio'])
    check('책벌레 활성 알약 = 기본 회색 rgba(82,82,91,.10)',
          d['pills']['scan'] == 'rgba(82, 82, 91, 0.1)', d['pills']['scan'])
    page.locator('.tabbar').screenshot(path=f'{SHOT}/nav-portfolio-{TAG}-bar-scan-on.png')
    page.screenshot(path=f'{SHOT}/nav-portfolio-{TAG}-390-scan-on.png')

    # 기준값: 통계 탭을 활성화했을 때의 알약 색
    page.click('.tabbar button[data-view="stats"]')
    page.wait_for_timeout(600)
    stats_pill = info(page)['pills']['stats']
    check('통계 활성 알약 색 기록', stats_pill == 'rgba(82, 82, 91, 0.1)', stats_pill)
    check('활성 알약이 통계 탭과 동일', d['pills']['scan'] == stats_pill, [d['pills']['scan'], stats_pill])

    # 2) 포트폴리오 탭 활성
    page.click('.tabbar button[data-view="portfolio"]')
    page.wait_for_timeout(800)
    d = info(page)
    check('포트폴리오 활성', d['on'] == ['portfolio'], d['on'])
    check('활성 포트폴리오 opacity 1', d['opacity']['portfolio'] == '1', d['opacity']['portfolio'])
    check('포트폴리오 활성 알약 = 기본 회색 (빨강 덮어쓰기 없음)',
          d['pills']['portfolio'] == 'rgba(82, 82, 91, 0.1)', d['pills']['portfolio'])
    check('포트폴리오 알약 = 통계 탭 알약과 동일', d['pills']['portfolio'] == stats_pill,
          [d['pills']['portfolio'], stats_pill])
    bespoke = page.evaluate("""() => {
        const out = [];
        for (const sh of document.styleSheets) {
            let rules; try { rules = sh.cssRules } catch (e) { continue }
            for (const r of rules) {
                const t = r.selectorText || '';
                if (/data-view=["'](scan|portfolio)["']/.test(t) && /background/.test(r.style.cssText)) out.push(t);
            }
        }
        return out;
    }""")
    check('책벌레·포트폴리오 전용 활성 배경 규칙 없음', bespoke == [], bespoke)
    page.locator('.tabbar').screenshot(path=f'{SHOT}/nav-portfolio-{TAG}-bar-pf-on.png')
    page.screenshot(path=f'{SHOT}/nav-portfolio-{TAG}-390-pf-on.png')

    # 3) 탭바 전체가 화면 안에 다 보이는지 (잘림 없음)
    x, y, w, h = d['barBox']
    check('하단 탭바가 뷰포트 안에 온전히 표시', y >= 0 and round(y + h) <= 844 and round(x) == 0 and round(w) == 390,
          [round(v) for v in d['barBox']])
    check('가로 스크롤 없음(390)', not page.evaluate('document.documentElement.scrollWidth > window.innerWidth'))

    # 4) 좁은 폰 360px
    ctx.close()
    ctx = b.new_context(viewport={'width': 360, 'height': 800}, device_scale_factor=3, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(900)
    page.click('.tabbar button[data-view="portfolio"]')
    page.wait_for_timeout(700)
    page.locator('.tabbar').screenshot(path=f'{SHOT}/nav-portfolio-{TAG}-360-pf-on.png')
    check('가로 스크롤 없음(360)', not page.evaluate('document.documentElement.scrollWidth > window.innerWidth'))
    ctx.close()

    check('콘솔/페이지 오류 0', len(errs) == 0, errs[:5])
    b.close()

print('\n결과:', 'ALL PASS' if not fails else 'FAIL — ' + ', '.join(fails))
sys.exit(0 if not fails else 1)
