#!/usr/bin/env python3
"""흘려듣기 — 목록에 없는 영상: 유튜브·OTT 찾기 버튼 + 바로 등록 + 온라인 영상 정보(TVmaze/iTunes) 확인.

사용:
    python3 tools/serve_and_run.py 8824 python3 tools/verify_stream_ext_search.py [URL] [--live]
"""
import os, sys
from playwright.sync_api import sync_playwright

args = [a for a in sys.argv[1:] if not a.startswith('--')]
LIVE = '--live' in sys.argv
URL = args[0] if args else 'http://127.0.0.1:8824/index.html'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu',
           LD_LIBRARY_PATH_2='')
TAG = 'live' if LIVE else 'local'
os.makedirs(SHOT, exist_ok=True)

fails = []


def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail else ''))
    if not ok:
        fails.append(name)


EXT = """() => {
    const box = document.querySelector('#bugStreamVideoResults .stream-ext');
    if (!box) return null;
    const links = [...box.querySelectorAll('a.ext-find-btn')].map(a => ({
        outlet: a.dataset.outlet, href: a.getAttribute('href'), target: a.getAttribute('target'),
        rel: a.getAttribute('rel') || '', text: a.textContent.trim(),
        box: (() => { const r = a.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; })()
    }));
    const quick = box.querySelector('#btnStreamQuickAdd');
    const online = box.querySelector('#btnStreamOnline');
    return {
        compact: box.classList.contains('compact'),
        links,
        quick: quick ? quick.textContent.trim() : '',
        online: online ? online.textContent.trim() : '',
        box: (() => { const r = box.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.top)]; })(),
        key: box.id
    };
}"""

ONLINE = """() => {
    const box = document.querySelector('#streamOnlineBox');
    if (!box) return {missing: true};
    return {
        html: box.innerHTML.slice(0, 80),
        note: (box.querySelector('.so-note') || {}).textContent || '',
        head: (box.querySelector('.so-head') || {}).textContent || '',
        cards: [...box.querySelectorAll('.so-card')].map(c => ({
            title: (c.querySelector('.so-title') || {}).textContent || '',
            meta: (c.querySelector('.so-meta') || {}).textContent || '',
            img: !!c.querySelector('.so-poster img'),
            btn: (c.querySelector('.so-add') || {}).textContent || ''
        }))
    };
}"""

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    errs = []
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(800)

    # ── 책벌레 → 흘려듣기
    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(500)
    page.click('#bugTabs .bug-tab[data-tab="stream"]')
    page.wait_for_timeout(600)

    Q = 'bluey'
    page.fill('#bugStreamQ', Q)
    page.wait_for_timeout(1200)

    d = page.evaluate(EXT)
    check('0건이면 외부 찾기 영역이 나온다', bool(d), d)
    check('0건: 크게(compact 아님) 보임', d and not d['compact'], d and d['compact'])
    check('찾기 버튼 4개', d and len(d['links']) == 4, d and [l['outlet'] for l in d['links']])
    got = {l['outlet']: l for l in (d or {}).get('links', [])}
    enc = Q
    check('▶ 유튜브 링크', got.get('youtube', {}).get('href') == f'https://www.youtube.com/results?search_query={enc}',
          got.get('youtube', {}).get('href'))
    check('🎬 넷플릭스 링크', got.get('netflix', {}).get('href') == f'https://www.netflix.com/search?q={enc}',
          got.get('netflix', {}).get('href'))
    check('✨ 디즈니+ 링크', got.get('disney', {}).get('href') == f'https://www.disneyplus.com/search/{enc}',
          got.get('disney', {}).get('href'))
    check('📺 OTT 통합(키노라이츠) 링크', got.get('kinolights', {}).get('href') == f'https://m.kinolights.com/search?keyword={enc}',
          got.get('kinolights', {}).get('href'))
    check('모두 새 탭 target=_blank · rel=noopener',
          d and all(l['target'] == '_blank' and 'noopener' in l['rel'] for l in d['links']),
          d and [(l['target'], l['rel']) for l in d['links']])
    check('버튼이 실제로 그려짐(가로>0, 높이>0)', d and all(l['box'][0] > 40 and l['box'][1] >= 28 for l in d['links']),
          d and [l['box'] for l in d['links']])
    check('"바로 등록" 버튼', d and Q in d['quick'] and '바로 등록' in d['quick'], d and d['quick'])
    check('"온라인 영상 정보 찾기" 버튼', d and '온라인' in (d['online'] or ''), d and d['online'])
    check('가로 넘침 없음(390px)', not page.evaluate('document.documentElement.scrollWidth > window.innerWidth + 1'),
          page.evaluate('[document.documentElement.scrollWidth, window.innerWidth]'))

    # ── 온라인 조회: 자동으로 TVmaze(없으면 iTunes) 후보 또는 안내
    on = {}
    for _ in range(24):
        on = page.evaluate(ONLINE)
        if on.get('cards') or (on.get('note') and '찾는 중' not in on['note']):
            break
        page.wait_for_timeout(500)
    cards = on.get('cards') or []
    check('온라인 조회 영역이 결과/안내로 채워짐', bool(cards) or bool(on.get('note')), on)
    if cards:
        check('후보 최대 5개 · 카드마다 표지·제목·등록 버튼',
              len(cards) <= 5 and all(c['title'] and c['btn'] for c in cards), cards)
        check('후보 카드에 표지 이미지', any(c['img'] for c in cards), [c['img'] for c in cards])
        check('후보에 방영연도/방송사 메타', any(c['meta'] for c in cards), [c['meta'] for c in cards])
        print('   온라인 후보:', [(c['title'], c['meta']) for c in cards])
    else:
        print('   온라인 후보 없음 — 안내 문구:', on.get('note'))

    page.screenshot(path=f'{SHOT}/stream-{TAG}-ext-search.png')
    page.locator('#bugStreamVideoResults').screenshot(path=f'{SHOT}/stream-{TAG}-ext-search-box.png')

    # ── 후보 1클릭 등록 → 시간 기록 화면
    if cards:
        first_title = cards[0]['title']
        page.locator('#streamOnlineBox .so-card .so-add').first.click()
        page.wait_for_timeout(900)
        det = page.evaluate("""() => {
            const d = document.querySelector('#bugStreamDetail');
            const main = document.querySelector('#bugStreamMain');
            return {
                detailShown: !!d && !d.hidden,
                mainHidden: !!main && main.hidden,
                title: (d && d.querySelector('.sd-vtitle') ? d.querySelector('.sd-vtitle').innerText : ''),
                hasMin: !!(d && d.querySelector('#bugStreamDetailMin')),
                cover: !!(d && d.querySelector('.sd-cover img'))
            };
        }""")
        check('후보 등록 → 흘려듣기 시간 기록 화면', det['detailShown'] and det['mainHidden'] and det['hasMin'], det)
        check('등록한 제목이 기록 화면에 전달', first_title[:6] in det['title'], [first_title, det['title']])
        page.screenshot(path=f'{SHOT}/stream-{TAG}-ext-registered.png')
        page.click('#btnStreamDetailCancel')
        page.wait_for_timeout(700)

    # ── "바로 등록" → 검색어 그대로 등록되고 기록 화면
    page.fill('#bugStreamQ', 'ZZ 테스트 영상')
    page.wait_for_timeout(900)
    page.click('#btnStreamQuickAdd')
    page.wait_for_timeout(900)
    det = page.evaluate("""() => {
        const d = document.querySelector('#bugStreamDetail');
        return {shown: !!d && !d.hidden,
                title: (d && d.querySelector('.sd-vtitle') ? d.querySelector('.sd-vtitle').innerText : '')};
    }""")
    check('"바로 등록" → 기록 화면에 검색어 제목', det['shown'] and 'ZZ 테스트 영상' in det['title'], det)
    page.click('#btnStreamDetailCancel')
    page.wait_for_timeout(700)

    # ── 결과가 있을 때: 맨 아래에 간결한(compact) 외부 찾기
    page.fill('#bugStreamQ', 'peppa')
    page.wait_for_timeout(900)
    d = page.evaluate("""() => {
        const res = document.querySelector('#bugStreamVideoResults');
        const items = [...res.querySelectorAll('.video-pick-item')];
        const ext = res.querySelector('.stream-ext');
        return {
            hits: items.length,
            compact: !!ext && ext.classList.contains('compact'),
            links: ext ? ext.querySelectorAll('a.ext-find-btn').length : 0,
            quick: !!(ext && ext.querySelector('#btnStreamQuickAdd')),
            online: !!(ext && ext.querySelector('#btnStreamOnline')),
            afterItems: !!(ext && items.length && (items[items.length - 1].compareDocumentPosition(ext) & Node.DOCUMENT_POSITION_FOLLOWING)),
            overflow: document.documentElement.scrollWidth > window.innerWidth + 1
        };
    }""")
    check('결과 있을 때 영상 목록이 먼저', d['hits'] > 0, d['hits'])
    check('결과 있을 때 외부 찾기는 맨 아래 간결하게', d['compact'] and d['links'] == 4 and d['afterItems'], d)
    check('간결 모드에도 바로 등록·온라인 버튼', d['quick'] and d['online'], d)
    check('간결 모드 가로 넘침 없음', not d['overflow'])
    page.screenshot(path=f'{SHOT}/stream-{TAG}-ext-compact.png')

    # ── 360px
    ctx.close()
    ctx = b.new_context(viewport={'width': 360, 'height': 800}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(700)
    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(400)
    page.click('#bugTabs .bug-tab[data-tab="stream"]')
    page.wait_for_timeout(500)
    page.fill('#bugStreamQ', 'zqxvbn')
    page.wait_for_timeout(900)
    check('360px 가로 넘침 없음', not page.evaluate('document.documentElement.scrollWidth > window.innerWidth + 1'),
          page.evaluate('[document.documentElement.scrollWidth, window.innerWidth]'))
    page.screenshot(path=f'{SHOT}/stream-{TAG}-ext-360.png')
    ctx.close()

    check('콘솔/페이지 오류 0', len(errs) == 0, errs[:5])
    b.close()

print('\n결과:', 'ALL PASS' if not fails else 'FAIL — ' + ', '.join(fails))
sys.exit(0 if not fails else 1)
