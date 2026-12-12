#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""중복 병합 + 우리집책장 칩 3번째 배치 검증 (로컬/라이브 공용).

    python3 tools/serve_and_run.py 8831 tools/verify_dedup_shelf_chip.py
    python3 tools/verify_dedup_shelf_chip.py https://haerimco-bit.github.io/reading-tracker/index.html --live
"""
import os, sys, json
from playwright.sync_api import sync_playwright

args = [a for a in sys.argv[1:] if not a.startswith('--')]
LIVE = '--live' in sys.argv
URL = args[0] if args else 'http://127.0.0.1:8831/index.html'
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


with sync_playwright() as p:
    br = p.chromium.launch(executable_path=CHROME, env=ENV)
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                         is_mobile=True, has_touch=True,
                         user_agent='Mozilla/5.0 (Linux; Android 13; SM-G991B) AppleWebKit/537.36 '
                                    '(KHTML, like Gecko) Chrome/119.0.0.0 Mobile Safari/537.36')
    page = ctx.new_page()
    console_errs, bad_assets = [], []
    page.on('console', lambda m: console_errs.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: console_errs.append('pageerror: ' + str(e)))
    page.on('response', lambda r: bad_assets.append(f'{r.status} {r.url}') if r.status >= 400 else None)
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1200)

    page.evaluate("() => { document.querySelector('.tabbar button[data-view=\"library\"]').click(); }")
    page.wait_for_timeout(600)

    def chips():
        return page.evaluate("() => [...document.querySelectorAll('#catChips .chip')].map(c => c.textContent.trim())")

    def set_lang(lang):
        page.evaluate("(l) => window.setLibLang(l)", lang)
        page.wait_for_timeout(500)

    # ---------- 영어책: 우리집책장 칩 3번째 ----------
    set_lang('en')
    en = chips()
    print('EN chips:', en)
    check('영어책 우리집책장 칩이 3번째', len(en) >= 3 and en[2].startswith('우리집책장'), en[:4])

    shelf_stats = page.evaluate("""() => {
        ui.q = ''; const q = document.querySelector('#q'); if (q) q.value = '';
        ui.cat = '우리집책장 영어책'; buildCatChips(); buildLevelOptions(); renderLibrary(true);
        const list = filteredBooks();
        return {
            n: list.length,
            ids: list.map(b => b.id),
            noCover: list.filter(b => !b.cover).map(b => b.id + ' ' + b.title).slice(0, 5),
            noCoverN: list.filter(b => !b.cover).length
        };
    }""")
    print('우리집책장 영어책 칩:', shelf_stats['n'], '권 / 표지 없는 책', shelf_stats['noCoverN'], shelf_stats['noCover'])
    for mid in ['b09946', 'b09883', 'b09822', 'b10242', 'b09934', 'b09951', 'b09839']:
        check(f'{mid} 가 우리집책장 영어책 칩에 있음', mid in shelf_stats['ids'])
    page.screenshot(path=f'{SHOT}/dedup-{TAG}-shelf-chip.png', full_page=False)

    # ---------- 베스트 칩에도 남아 있는지 ----------
    best = page.evaluate("""() => {
        const out = {};
        for (const cat of ['챕터북 베스트', '리더스 베스트']) {
            ui.cat = cat; buildCatChips(); buildLevelOptions(); renderLibrary(true);
            const ids = filteredBooks().map(b => b.id);
            out[cat] = ids;
        }
        return out;
    }""")
    expect = {'b09946': '챕터북 베스트', 'b09883': '챕터북 베스트', 'b09839': '챕터북 베스트',
              'b09822': '리더스 베스트', 'b10242': '리더스 베스트'}
    print('베스트 칩 권수:', {k: len(v) for k, v in best.items()})
    for mid, cat in expect.items():
        check(f'{cat} 에 {mid} 포함', mid in best[cat])
        other = '리더스 베스트' if cat == '챕터북 베스트' else '챕터북 베스트'
        check(f'{other} 에 {mid} 없음', mid not in best[other])

    # ---------- 통합 검색: 중복 두 줄 없음 (실제 검색창에 입력하듯) ----------
    def search(q):
        page.evaluate("() => { ui.cat = ''; ui.libLang = 'en'; buildCatChips(); renderLibrary(true); }")
        page.fill('#q', q)
        page.wait_for_timeout(900)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        return page.evaluate("""() => {
            const out = { groups: [], count: (document.querySelector('#libCount')||{}).textContent || '' };
            const grid = document.querySelector('#bookGrid');
            let cur = null;
            for (const el of grid.children) {
                if (el.classList.contains('search-group')) {
                    const sp = el.querySelectorAll('span');
                    cur = { label: (sp[0] || {}).textContent.trim(), titles: [], noImg: 0 };
                    out.groups.push(cur);
                } else if (el.classList.contains('book') && cur) {
                    const t = el.querySelector('.tt');
                    cur.titles.push((t || {}).textContent.trim());
                    if (!el.querySelector('.cov img')) cur.noImg++;
                }
            }
            out.model = unifiedSearchGroups().groups.map(g => ({
                label: g.label,
                books: g.items.filter(it => it.type === 'book').map(it => ({
                    id: it.b.id, title: it.b.title, series: it.b.series || '',
                    cat: it.b.category, cover: !!it.b.cover }))
            }));
            return out;
        }""")

    live_groups = {}
    for q in ['Horrid Henry', 'Amelia Bedelia', 'Captain Underpants', 'Henry and Mudge']:
        res = search(q)
        titles = [(g['label'], t) for g in res['groups'] for t in g['titles']]
        allt = [t.lower() for _, t in titles]
        dup = sorted({t for t in allt if allt.count(t) > 1})
        # 판본이 다른 책(본편 vs Early Reader)이 같은 제목으로 남는 것은 의도된 것 — 따로 센다
        byk = {}
        for g in res['model']:
            for b in g['books']:
                byk.setdefault(b['title'].lower(), []).append(dict(b, group=g['label']))
        edition_pairs, real_dup = [], []
        for t in dup:
            rows = byk.get(t, [])
            nonshelf = [r for r in rows if '우리집' not in r['group']]
            series = {r['series'] for r in rows}
            if len(rows) == 2 and series == {'b06529', 'b06531'}:
                edition_pairs.append(t)
            else:
                real_dup.append(t)
        print(f'[{q}]', res['count'], [(g['label'], len(g['titles']), g['noImg']) for g in res['groups']])
        check(f'검색 "{q}" 같은 책 중복 없음(판본 차이는 제외)', not real_dup, real_dup)
        if edition_pairs:
            print(f'   판본 차이(본편/Early Reader, 다른 책)로 남은 제목 {len(edition_pairs)}건:', edition_pairs)
        check(f'검색 "{q}" 우리집 책장 그룹에 표지 없는 항목 없음',
              all(g['noImg'] == 0 for g in res['groups'] if '우리집' in g['label']),
              [(g['label'], g['noImg']) for g in res['groups']])
        live_groups[q] = res
        if q == 'Henry and Mudge':
            page.screenshot(path=f'{SHOT}/dedup-{TAG}-search-hm.png', full_page=False)
        if q == 'Horrid Henry':
            page.screenshot(path=f'{SHOT}/dedup-{TAG}-search-hh.png', full_page=False)
    page.fill('#q', '')
    page.wait_for_timeout(500)

    # ---------- 한글책: 우리집책장 칩 3번째 ----------
    set_lang('ko')
    page.evaluate("() => { ui.q = ''; const q = document.querySelector('#q'); if (q) q.value = ''; renderLibrary(true); window.scrollTo(0,0); }")
    page.wait_for_timeout(400)
    ko = chips()
    print('KO chips:', ko)
    check('한글책 우리집책장 한글책 칩이 3번째', len(ko) >= 3 and ko[2].startswith('우리집책장'), ko[:4])
    ko_n = page.evaluate("""() => { ui.cat = '우리집책장 한글책'; buildCatChips(); buildLevelOptions(); renderLibrary(true);
        return { n: filteredBooks().length, label: (document.querySelector('#libCount')||{}).textContent } }""")
    print('우리집책장 한글책 칩:', ko_n)
    check('우리집책장 한글책 칩에 책이 나옴', ko_n['n'] > 700, ko_n)
    page.evaluate("() => window.scrollTo(0,0)")
    page.wait_for_timeout(300)
    page.screenshot(path=f'{SHOT}/dedup-{TAG}-ko-chips.png', full_page=False)

    # 도서 정보 시트: 병합한 책이 🏠 배지와 두 분류를 함께 보여 주는지
    info = page.evaluate("""() => {
        ui.libLang = 'en'; ui.cat = '챕터북 베스트';
        openBookInfo('b09946');
        const sheet = document.querySelector('#sheet') || document.body;
        const txt = sheet.innerText || '';
        return { hasShelfBadge: /우리집 책장 보유/.test(txt), hasChapter: /챕터북/.test(txt),
                 hasShelfCat: /우리집책장 영어책/.test(txt), text: txt.slice(0, 400) };
    }""")
    print('도서 정보 시트:', info['hasShelfBadge'], info['hasShelfCat'])
    check('도서 정보 시트에 🏠 우리집 책장 보유', info['hasShelfBadge'])
    shelfflags = page.evaluate("""() => ['b09946','b09883','b09822','b10242','b09839'].map(id => {
        const b = bookOf(id); return [id, isShelfListed(b), shelfBadgeHtml(b).length > 0]; })""")
    print('보유 판정:', shelfflags)
    check('병합 책이 우리집책장 보유로 판정됨', all(f[1] and f[2] for f in shelfflags), shelfflags)
    page.screenshot(path=f'{SHOT}/dedup-{TAG}-bookinfo-merged.png', full_page=False)
    page.evaluate("() => { const c = document.querySelector('#dClose') || document.querySelector('#sheet .close'); if (c) c.click(); }")
    page.wait_for_timeout(300)

    # ---------- 다른 탭 스모크 ----------
    smoke = {}
    for view in ['portfolio', 'scan', 'stats', 'settings']:
        page.evaluate("(v) => document.querySelector('.tabbar button[data-view=\"'+v+'\"]').click()", view)
        page.wait_for_timeout(900)
        smoke[view] = page.evaluate("() => ({ view: ui.view, title: (document.querySelector('#viewTitle')||{}).textContent || '' })")
    print('탭 스모크:', json.dumps(smoke, ensure_ascii=False))
    for view in ['portfolio', 'scan', 'stats', 'settings']:
        check(f'{view} 탭 진입', smoke[view]['view'] == view, smoke[view])
    page.evaluate("() => document.querySelector('.tabbar button[data-view=\"library\"]').click()")
    page.wait_for_timeout(600)

    # 시리즈 시트: 병합한 책이 시리즈에 들어갔고, 판본이 다른 시리즈에 겹치지 않는지
    ser = page.evaluate("""() => {
        const ids = ['b06531','b06529','b06573','b06494','b06492'];
        const out = {};
        for (const id of ids) { const b = bookOf(id); const m = seriesMembers(b);
            out[id] = { title: b.title, members: m.length,
                        has: ['b09946','b09883','b09822','b10242'].filter(x => m.includes(x)) }; }
        return out;
    }""")
    print('시리즈:', json.dumps(ser, ensure_ascii=False))
    check('Early Reader 시리즈(b06531) 45권', ser['b06531']['members'] == 45, ser['b06531'])
    check('본편 시리즈(b06529) 37권', ser['b06529']['members'] == 37, ser['b06529'])
    check('본편 시리즈에 Early Reader 병합 책이 안 섞임', ser['b06529']['has'] == [], ser['b06529']['has'])
    check('Captain Underpants 시리즈(b06573)에 병합 책 포함', 'b09883' in ser['b06573']['has'])
    check('Amelia Bedelia 시리즈(b06494)에 병합 책 포함', 'b09822' in ser['b06494']['has'])
    check('Henry and Mudge 시리즈(b06492)에 병합 책 포함', 'b10242' in ser['b06492']['has'])

    # 시리즈 시트 화면
    page.evaluate("""() => { ui.libLang='en'; ui.cat='챕터북 베스트'; ui.q='Horrid Henry'; const q=document.querySelector('#q'); if(q) q.value='Horrid Henry'; renderLibrary(true); }""")
    page.wait_for_timeout(800)
    page.screenshot(path=f'{SHOT}/dedup-{TAG}-horrid-henry.png', full_page=True)

    # ---------- 콘솔·404 ----------
    local_bad = [b for b in bad_assets if '127.0.0.1' in b or 'github.io' in b or 'haerimco' in b]
    local_err = [e for e in console_errs if 'Failed to load resource' not in e]
    print('console errors:', console_errs[:6])
    print('bad assets:', bad_assets[:8])
    check('콘솔 오류 0(로컬 자산·스크립트)', len(local_err) == 0, local_err[:3])
    check('사이트 자산 404 없음', len(local_bad) == 0, local_bad[:3])
    br.close()

print('\n== 실패', len(fails), fails if fails else '')
sys.exit(1 if fails else 0)
