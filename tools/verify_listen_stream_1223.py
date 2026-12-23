#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""지우·은우 집듣·흘듣 2,338건 반영 검증 (local | live <build>).

- 데이터: books.json notes 시드 877개 · 신규 도서 14권(b15791~b15804) · 신규 영상 36편(v0626~v0661)
- 통계: 은우/지우 각각 → 통계 → 집중듣기 / 흘려듣기 (총 시간, 연도별, 월별, 단계별, 막대 클릭 상세)
- 시드 병합: 기존 사용자 노트 보존·중복 방지 / 지운 기록 재발생 없음
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = '/workspace/reading-tracker'
PRIVATE = '/workspace/reading-tracker-private-data'
WORK = '/workspace/work_listen_1223'
SHOT = '/workspace/reading-tracker-screenshots/'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
PW = os.environ.get('NUJYUNE_LIBRARY_PASSWORD', '')

results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  ✅ ' if ok else '  ❌ ') + name + (('  — ' + str(detail)[:400]) if detail else ''), flush=True)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Quiet, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.TCPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d/' % srv.server_address[1]


def login(page, url, prefix):
    page.goto(url, wait_until='load')
    page.wait_for_timeout(1500)
    page.fill('#authPass', PW)
    page.click('#authSubmit')
    page.wait_for_selector('#authGate.gate-off', state='attached', timeout=90000)
    page.wait_for_timeout(1500)


def open_stats(page, who, cat):
    page.click('#btnTop%s' % ('Jiu' if who == 'jiu' else 'Eunwoo'))
    page.wait_for_timeout(500)
    page.click('nav.tabbar button[data-view="stats"]')
    page.wait_for_timeout(600)
    page.click('#statCatSwitch button[data-cat="%s"]' % cat)
    page.wait_for_timeout(400)
    page.evaluate("ui.period = null; renderStats(); window.scrollTo(0, 0);")
    page.wait_for_timeout(500)


def read_listen_ui(page):
    return page.evaluate("""(() => {
        const q = s => document.querySelector(s);
        const kpis = [...document.querySelectorAll('#listenKpis .kpi')].map(k => [k.querySelector('.k').textContent, k.querySelector('.v').textContent]);
        const yearBars = [...document.querySelectorAll('#chartListenYear .bar')].map(b => [b.querySelector('.l').textContent, b.querySelector('.n').textContent]);
        const monthBars = [...document.querySelectorAll('#chartListenMonth .bar')].map(b => [b.querySelector('.l').textContent, b.querySelector('.n').textContent]);
        const weekBars = [...document.querySelectorAll('#chartListenWeek .bar')].map(b => b.querySelector('.l').textContent);
        const dist = [...document.querySelectorAll('#chartListenDist .hbar')].map(h => [h.querySelector('.lb').textContent, h.querySelector('.nm').textContent]);
        return {
            who: ui.who, cat: ui.statCat,
            kpis, note: (q('#listenNote') || {}).textContent,
            yearTitle: (q('#listenYearTitle') || {}).textContent,
            monthTitle: (q('#listenMonthTitle') || {}).textContent,
            distTitle: (q('#listenDistTitle') || {}).textContent,
            distNote: (q('#listenDistNote') || {}).textContent,
            yearSel: (q('#listenYearSel') || {}).value,
            yearOpts: [...document.querySelectorAll('#listenYearSel option')].map(o => o.value),
            yearBars, monthBars, weekBars, dist,
            periodTitle: (q('#listenPeriodTitle') || {}).textContent,
            periodRows: [...document.querySelectorAll('#listenPeriodList .td-row')].length,
            periodFirst: (q('#listenPeriodList .td-row') || {}).innerText || ''
        }; })()""")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'local'
    if not PW:
        sys.exit('NUJYUNE_LIBRARY_PASSWORD 없음')
    os.makedirs(SHOT, exist_ok=True)
    books_data = json.load(open(PRIVATE + '/books.json', encoding='utf-8'))
    videos_data = json.load(open(PRIVATE + '/videos.json', encoding='utf-8'))
    report = json.load(open(WORK + '/build_report.json', encoding='utf-8'))
    books = books_data['books']
    videos = videos_data['videos']
    srv = None
    if mode == 'local':
        srv, base = serve()
        build = json.load(open(ROOT + '/data/version.json'))['build']
        url = base + '?v=' + build
    else:
        build = sys.argv[2] if len(sys.argv) > 2 else json.load(open(ROOT + '/data/version.json'))['build']
        url = 'https://haerimco-bit.github.io/reading-tracker/?v=' + build
    print('대상', url, 'build', build)
    prefix = 'listen-%s-' % ('local' if mode == 'local' else 'live')
    site_errors, ext_errors, bad_site = [], [], []

    def on_console(m):
        if m.type != 'error':
            return
        u = (m.location or {}).get('url', '')
        t = m.text or ''
        if ('googleapis.com' in u or 'openlibrary.org' in u or 'covers.openlibrary.org' in u or 'kakao' in u
                or 'unpkg.com' in u or 'jsdelivr' in u or 'fonts.' in u or 'gstatic' in u or 'googlebooks' in u):
            ext_errors.append((t[:100], u[:120]))
        else:
            site_errors.append((t[:200], u[:160]))

    def on_response(r):
        if r.status >= 400 and r.url.startswith(url.split('?')[0].rsplit('/', 1)[0]):
            bad_site.append('%d %s' % (r.status, r.url))

    # ── 기대값
    exp = report['counts']
    SEED = books_data['notes']

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])

        def new_page():
            ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='ko-KR')
            page = ctx.new_page()
            page.on('console', on_console)
            page.on('response', on_response)
            page.on('pageerror', lambda e: site_errors.append(('pageerror: ' + str(e), '')))
            login(page, url, prefix)
            return ctx, page

        ctx, page = new_page()

        print('\n[1] 데이터 (암호화 번들)')
        check('로그인 해제', not page.evaluate("document.body.classList.contains('auth-locked')"))
        bmeta = page.evaluate("({n: window.__BOOKS.books.length, count: window.__BOOKS.count, notes: (window.__BOOKS.notes || []).length, vn: window.__VIDEOS.videos.length, vcount: window.__VIDEOS.count})")
        check('도서 14,703권 (books.length·count 일치)', bmeta['n'] == 14703 and bmeta['count'] == 14703, bmeta)
        check('영상 661편 (videos.length·count 일치)', bmeta['vn'] == 661 and bmeta['vcount'] == 661, bmeta)
        check('학습노트 시드 877개', bmeta['notes'] == 877 and len(SEED) == 877, bmeta['notes'])
        seed_stat = page.evaluate("""(() => {
            const ns = window.__BOOKS.notes || [];
            const r = {jiuN:0, ewN:0, jiuL:0, ewL:0, jiuS:0, ewS:0, jiuLogs:0, ewLogs:0, jiuBooks:0, ewBooks:0, rids:new Set(), dupRid:0, badBook:0, badMin:0, badStage:0, listenDates:{jiu:new Set(), eunwoo:new Set()}, streamDates:{jiu:new Set(), eunwoo:new Set()}};
            for (const n of ns) {
                if (n.who === 'jiu') r.jiuN++; else if (n.who === 'eunwoo') r.ewN++;
                const it = n.items || {};
                if (it.listen) {
                    if (n.who === 'jiu') { r.jiuL += it.listen.min; r.jiuBooks += it.listen.books.length; } else { r.ewL += it.listen.min; r.ewBooks += it.listen.books.length; }
                    r.listenDates[n.who].add(n.date);
                    let s = 0; for (const bk of it.listen.books) { s += bk.min; if (!(bk.min > 0)) r.badMin++; if (bk.id && !bookOf(bk.id)) r.badBook++; }
                    if (s !== it.listen.min) r.badMin++;
                }
                if (it.stream) {
                    if (n.who === 'jiu') r.jiuS += it.stream.min; else r.ewS += it.stream.min;
                    r.streamDates[n.who].add(n.date);
                    let s = 0;
                    for (const lg of it.stream.logs) {
                        s += lg.min;
                        if (!lg.rid || r.rids.has(lg.rid)) r.dupRid++; r.rids.add(lg.rid);
                        if (!(lg.min > 0)) r.badMin++;
                        if (!lg.stage) r.badStage++;
                    }
                    if (s !== it.stream.min || it.stream.logs.length !== it.stream.videos.length && it.stream.logs.length === 0) r.badMin++;
                    if (n.who === 'jiu') r.jiuLogs += it.stream.logs.length; else r.ewLogs += it.stream.logs.length;
                }
            }
            r.listenDates = {jiu: r.listenDates.jiu.size, eunwoo: r.listenDates.eunwoo.size};
            r.streamDates = {jiu: r.streamDates.jiu.size, eunwoo: r.streamDates.eunwoo.size};
            r.rids = r.rids.size;
            return r; })()""")
        print('   ', {k: seed_stat[k] for k in ('jiuN', 'ewN', 'jiuL', 'ewL', 'jiuS', 'ewS', 'jiuLogs', 'ewLogs', 'jiuBooks', 'ewBooks', 'rids', 'dupRid', 'badBook', 'badMin', 'badStage')})
        check('지우 집듣 3,822분(63시간 42분) · 책 370줄 · 197일', seed_stat['jiuL'] == 3822 and seed_stat['jiuBooks'] == 370 and seed_stat['listenDates']['jiu'] == 197, (seed_stat['jiuL'], seed_stat['jiuBooks']))
        check('은우 집듣 12,416분(206시간 56분) · 책 683줄 · 423일', seed_stat['ewL'] == 12416 and seed_stat['ewBooks'] == 683 and seed_stat['listenDates']['eunwoo'] == 423, (seed_stat['ewL'], seed_stat['ewBooks']))
        check('지우 흘듣 17,295분(288시간 15분) · 로그 358행 · 236일', seed_stat['jiuS'] == 17295 and seed_stat['jiuLogs'] == 358 and seed_stat['streamDates']['jiu'] == 236, (seed_stat['jiuS'], seed_stat['jiuLogs']))
        check('은우 흘듣 40,216분(670시간 16분) · 로그 917행 · 585일', seed_stat['ewS'] == 40216 and seed_stat['ewLogs'] == 917 and seed_stat['streamDates']['eunwoo'] == 585, (seed_stat['ewS'], seed_stat['ewLogs']))
        check('흘듣 로그 rid 중복 0 · 책 id 전부 존재 · min>0 · stage 비어있는 로그 0', seed_stat['dupRid'] == 0 and seed_stat['badBook'] == 0 and seed_stat['badMin'] == 0 and seed_stat['badStage'] == 0 and seed_stat['rids'] == 358 + 917, (seed_stat['dupRid'], seed_stat['badBook'], seed_stat['badMin'], seed_stat['badStage'], seed_stat['rids']))
        check('노트 수 지우 252 · 은우 625', seed_stat['jiuN'] == 252 and seed_stat['ewN'] == 625, (seed_stat['jiuN'], seed_stat['ewN']))

        nb = page.evaluate("""(() => { const ns = window.__BOOKS.books.filter(b => b.id >= 'b15791' && b.id <= 'b15804');
            return {n: ns.length, ids: ns.map(b => b.id), levels: ns.every(b => /^J[2-5]$/.test(b.level || '')), pages: ns.every(b => b.pages > 0),
                    cat: ns.every(b => b.category === '우리집책장 영어책'), noCov: ns.every(b => !b.cover && !b.isbn13),
                    noRead: ns.every(b => b.initialRead && !b.initialRead.eunwoo && !b.initialRead.jiu && !(b.readLogs || []).length),
                    titles: ns.map(b => b.title)}; })()""")
        check('신규 집듣 도서 14권 (b15791~b15804) · J2~J5 · 쪽수 · 우리집책장 영어책 · 표지/ISBN 없음 · 읽음 표시 없음', nb['n'] == 14 and nb['levels'] and nb['pages'] and nb['cat'] and nb['noCov'] and nb['noRead'], nb['titles'])
        nv = page.evaluate("""(() => { const ns = window.__VIDEOS.videos.filter(v => v.id >= 'v0626' && v.id <= 'v0661');
            return {n: ns.length, stages: ns.every(v => v.stage && v.minutes > 0), cats: [...new Set(ns.map(v => v.categories[0]))],
                    bluey: ns.find(v => /Bluey/.test(v.title)), ids: [ns[0].id, ns[ns.length-1].id]}; })()""")
        check('신규 흘듣 영상 36편 (v0626~v0661) · 단계·추천시간 있음 (Bluey 포함)', nv['n'] == 36 and nv['stages'] and nv['bluey'] and nv['bluey']['stage'] == 'JD4', nv['cats'])
        logs = page.evaluate("""(() => { let jiu=0, ew=0; for (const b of window.__BOOKS.books) for (const x of (b.readLogs||[])) { if (x.who==='jiu') jiu++; else if (x.who==='eunwoo') ew++; } return {jiu, ew}; })()""")
        check('기존 읽은 기록 보존 — readLogs 지우 1,915 · 은우 2,672', logs['jiu'] == 1915 and logs['ew'] == 2672, logs)

        print('\n[2] 시드된 학습노트 (localStorage)')
        st = page.evaluate("({notes: Store.state.notes.length, seeds: Object.keys(Store.state.noteSeeded || {}).length, jiu: Store.state.notes.filter(n => n.who === 'jiu').length, ew: Store.state.notes.filter(n => n.who === 'eunwoo').length})")
        check('Store.state.notes 877 · noteSeeded 877키 · 지우 252 / 은우 625', st['notes'] == 877 and st['seeds'] == 877 and st['jiu'] == 252 and st['ew'] == 625, st)
        stt = page.evaluate("""(() => { const out = {};
            for (const who of ['jiu', 'eunwoo']) for (const cat of ['listen', 'stream']) { ui.who = who; ui.statCat = cat; const rows = listenStatRows(who);
                out[who + '|' + cat] = {n: rows.length, total: rows.reduce((s, r) => s + r.min, 0)}; }
            return out; })()""")
        check('통계 행 합계 = PDF 합계 (지우 집듣 3,822 · 은우 집듣 12,416 · 지우 흘듣 17,295 · 은우 흘듣 40,216)',
              stt['jiu|listen']['total'] == 3822 and stt['eunwoo|listen']['total'] == 12416 and stt['jiu|stream']['total'] == 17295 and stt['eunwoo|stream']['total'] == 40216,
              {k: v['total'] for k, v in stt.items()})
        check('집듣 통계 줄 수 370 / 683 · 흘듣 줄 수 358 / 917',
              stt['jiu|listen']['n'] == 370 and stt['eunwoo|listen']['n'] == 683 and stt['jiu|stream']['n'] == 358 and stt['eunwoo|stream']['n'] == 917,
              {k: v['n'] for k, v in stt.items()})
        # 새로고침 후에도 같음 (재시드 중복 없음)
        page.reload(wait_until='load')
        page.wait_for_timeout(1200)
        page.wait_for_selector('#authGate.gate-off', state='attached', timeout=40000)
        page.wait_for_timeout(1200)
        st2 = page.evaluate("""(() => { const n = Store.state.notes.length; ui.who = 'jiu'; ui.statCat = 'stream'; const rows = listenStatRows('jiu');
            return {notes: n, total: rows.reduce((s, r) => s + r.min, 0), n2: rows.length}; })()""")
        check('새로고침(재시드) 후에도 노트 877 · 지우 흘듣 17,295분 그대로', st2['notes'] == 877 and st2['total'] == 17295 and st2['n2'] == 358, st2)

        print('\n[3] 통계 화면 — 은우 · 집중듣기')
        open_stats(page, 'eunwoo', 'listen')
        u = read_listen_ui(page)
        print('   KPI:', u['kpis'])
        print('   연도:', u['yearBars'], '| 월(2026):', u['monthBars'][2], u['monthBars'][10], u['monthBars'][11], '| 단계 상위:', u['dist'][:3])
        check('은우·집중듣기 선택 상태', u['who'] == 'eunwoo' and u['cat'] == 'listen', (u['who'], u['cat']))
        check('총 집중듣기 시간 206시간 56분 · 이번 달 11시간 45분 · 기록한 날 423일',
              u['kpis'][0][1] == '206시간 56분' and u['kpis'][1][1] == '11시간 45분' and u['kpis'][2][1] == '423일' and u['kpis'][2][0] == '기록한 날', u['kpis'])
        check('안내문 "은우 집중듣기 기록 683건"', '은우 집중듣기 기록 683건' in (u['note'] or ''), u['note'])
        check('연도별 막대 2024·2025·2026 (17 / 84 / 106시간)', [x[0] for x in u['yearBars']] == ['2024년', '2025년', '2026년'] and [x[1] for x in u['yearBars']] == ['17', '84', '106'], u['yearBars'])
        check('월별 막대 12개 · 2026년 기본 · 3월 7 · 11월 24 · 12월 12시간', len(u['monthBars']) == 12 and u['yearSel'] == '2026' and u['monthBars'][2] == ['3월', '7'] and u['monthBars'][10] == ['11월', '24'] and u['monthBars'][11] == ['12월', '12'], u['monthBars'])
        check('주별 막대 12주 렌더', len(u['weekBars']) == 12, len(u['weekBars']))
        dm = dict(u['dist']); check('단계별 막대 J0~J6 7개 · J5 104시간 41분 · J4 60시간 56분', sorted(dm.keys()) == ['J0', 'J1', 'J2', 'J3', 'J4', 'J5', 'J6'] and dm['J5'] == '104시간 41분' and dm['J4'] == '60시간 56분', u['dist'])
        page.screenshot(path=SHOT + prefix + '01-eunwoo-listen.png')
        # 단계 막대(J5) 클릭 → 상세 목록
        page.evaluate("""(() => { const els = [...document.querySelectorAll('#chartListenDist .hbar')]; els.find(e => e.querySelector('.lb').textContent === 'J5').click(); })()""")
        page.wait_for_timeout(500)
        d1 = page.evaluate("({title: document.querySelector('#listenPeriodTitle').textContent, rows: document.querySelectorAll('#listenPeriodList .td-row').length, first: (document.querySelector('#listenPeriodList .td-row') || {}).innerText || ''})")
        print('   J5 상세:', d1['title'], '|', d1['first'][:80])
        check('J5 막대 클릭 → 상세 목록 (J5 · 240건 · 104시간 41분)', d1['title'] == 'J5 · 240건 · 104시간 41분' and d1['rows'] == 240, d1['title'])
        page.evaluate("document.querySelector('#listenPeriodTitle').scrollIntoView({ block: 'start' })")
        page.wait_for_timeout(300)
        page.screenshot(path=SHOT + prefix + '02-eunwoo-listen-detail.png')
        # 연도 막대(2026년) 클릭
        page.evaluate("""(() => { const b = [...document.querySelectorAll('#chartListenYear .bar')].find(e => e.querySelector('.l').textContent === '2026년'); b.click(); })()""")
        page.wait_for_timeout(500)
        y1 = page.evaluate("({title: document.querySelector('#listenPeriodTitle').textContent, rows: document.querySelectorAll('#listenPeriodList .td-row').length})")
        check('2026년 막대 클릭 → 상세 목록 2026년 · 177건 · 105시간 58분', y1['title'] == '2026년 · 177건 · 105시간 58분' and y1['rows'] == 177, y1)
        # 월 막대(12월) 클릭
        page.evaluate("""(() => { const b = [...document.querySelectorAll('#chartListenMonth .bar')].find(e => e.querySelector('.l').textContent === '12월'); b.click(); })()""")
        page.wait_for_timeout(500)
        m1 = page.evaluate("({title: document.querySelector('#listenPeriodTitle').textContent, rows: document.querySelectorAll('#listenPeriodList .td-row').length})")
        check('2026년 12월 막대 클릭 → 상세 목록 2026년 12월 · 16건 · 11시간 45분', m1['title'] == '2026년 12월 · 16건 · 11시간 45분' and m1['rows'] == 16, m1)

        print('\n[4] 통계 화면 — 은우 · 흘려듣기')
        page.click('#statCatSwitch button[data-cat="stream"]')
        page.wait_for_timeout(400)
        page.evaluate("ui.period = null; renderStats(); window.scrollTo(0, 0);")
        page.wait_for_timeout(500)
        u = read_listen_ui(page)
        print('   KPI:', u['kpis'])
        print('   연도:', u['yearBars'])
        print('   단계:', u['dist'][:5], '...', u['dist'][-2:])
        check('은우·흘려듣기 선택 상태', u['who'] == 'eunwoo' and u['cat'] == 'stream', (u['who'], u['cat']))
        check('총 흘려듣기 시간 670시간 16분 · 이번 달 19시간 · 기록한 편수 917편',
              u['kpis'][0][1] == '670시간 16분' and u['kpis'][1][1] == '19시간' and u['kpis'][2][1] == '917편' and u['kpis'][2][0] == '기록한 편수', u['kpis'])
        check('안내문 "은우 흘려듣기 기록 917건"', '은우 흘려듣기 기록 917건' in (u['note'] or ''), u['note'])
        check('제목 "단계·유형별 흘려듣기 시간"', '단계·유형별 흘려듣기 시간' in (u['distTitle'] or ''), u['distTitle'])
        check('연도별 막대 2024·2025·2026 (120 / 249 / 301시간)', [x[0] for x in u['yearBars']] == ['2024년', '2025년', '2026년'] and [x[1] for x in u['yearBars']] == ['120', '249', '301'], u['yearBars'])
        check('월별 2026년 · 10월 41 · 11월 38 · 12월 19시간', u['monthBars'][9] == ['10월', '41'] and u['monthBars'][10] == ['11월', '38'] and u['monthBars'][11] == ['12월', '19'], u['monthBars'][9:12])
        check('단계·유형별 막대 — JD4 240시간 36분 맨 위 · JD- 포함 9개', u['dist'][0][0] == 'JD4' and u['dist'][0][1] == '240시간 36분' and any(x[0] == 'JD-' for x in u['dist']) and len(u['dist']) == 9, u['dist'])
        page.screenshot(path=SHOT + prefix + '03-eunwoo-stream.png')
        page.evaluate("""(() => { const els = [...document.querySelectorAll('#chartListenDist .hbar')]; els.find(e => e.querySelector('.lb').textContent === 'JD4').click(); })()""")
        page.wait_for_timeout(500)
        d2 = page.evaluate("({title: document.querySelector('#listenPeriodTitle').textContent, rows: document.querySelectorAll('#listenPeriodList .td-row').length, first: (document.querySelector('#listenPeriodList .td-row') || {}).innerText || ''})")
        print('   JD4 상세:', d2['title'], '|', d2['first'][:90])
        check('JD4 막대 클릭 → 상세 목록 (JD4 · 340건 · 240시간 36분) · 첫 줄에 Bluey', d2['title'] == 'JD4 · 340건 · 240시간 36분' and d2['rows'] == 340 and 'Bluey' in d2['first'], d2['title'])
        page.evaluate("document.querySelector('#listenPeriodTitle').scrollIntoView({ block: 'start' })")
        page.wait_for_timeout(300)
        page.screenshot(path=SHOT + prefix + '04-eunwoo-stream-detail.png')
        page.evaluate("""(() => { const b = [...document.querySelectorAll('#chartListenYear .bar')].find(e => e.querySelector('.l').textContent === '2026년'); b.click(); })()""")
        page.wait_for_timeout(500)
        y2 = page.evaluate("({title: document.querySelector('#listenPeriodTitle').textContent, rows: document.querySelectorAll('#listenPeriodList .td-row').length})")
        check('2026년 막대 클릭 → 상세 목록 2026년 · 373건 · 301시간 4분', y2['title'] == '2026년 · 373건 · 301시간 4분' and y2['rows'] == 373, y2)

        print('\n[5] 통계 화면 — 지우 · 집중듣기')
        open_stats(page, 'jiu', 'listen')
        u = read_listen_ui(page)
        print('   KPI:', u['kpis'])
        print('   연도:', u['yearBars'], '| 단계:', u['dist'])
        check('지우·집중듣기 · 총 63시간 42분 · 이번 달 8시간 3분 · 기록한 날 197일',
              u['who'] == 'jiu' and u['cat'] == 'listen' and u['kpis'][0][1] == '63시간 42분' and u['kpis'][1][1] == '8시간 3분' and u['kpis'][2][1] == '197일', u['kpis'])
        dm = dict(u['dist']); check('지우 집듣 연도별 2026년만 64시간 · 단계 J4 29시간 3분 · J3 22시간 31분', [x[0] for x in u['yearBars']] == ['2026년'] and u['yearBars'][0][1] == '64' and dm.get('J4') == '29시간 3분' and dm.get('J3') == '22시간 31분' and len(dm) == 4, (u['yearBars'], u['dist']))
        check('지우 집듣 월별 12월 8.1시간', u['monthBars'][11] == ['12월', '8.1'], u['monthBars'][11])
        page.screenshot(path=SHOT + prefix + '05-jiu-listen.png')
        page.evaluate("""(() => { const els = [...document.querySelectorAll('#chartListenDist .hbar')]; els.find(e => e.querySelector('.lb').textContent === 'J3').click(); })()""")
        page.wait_for_timeout(500)
        d3 = page.evaluate("({title: document.querySelector('#listenPeriodTitle').textContent, rows: document.querySelectorAll('#listenPeriodList .td-row').length, first: (document.querySelector('#listenPeriodList .td-row') || {}).innerText || ''})")
        print('   J3 상세:', d3['title'], '|', d3['first'][:80])
        check('지우 집듣 J3 막대 클릭 → 상세 목록 (J3 · 186건 · 22시간 31분)', d3['title'] == 'J3 · 186건 · 22시간 31분' and d3['rows'] == 186, d3['title'])

        print('\n[6] 통계 화면 — 지우 · 흘려듣기')
        page.click('#statCatSwitch button[data-cat="stream"]')
        page.wait_for_timeout(400)
        page.evaluate("ui.period = null; renderStats(); window.scrollTo(0, 0);")
        page.wait_for_timeout(500)
        u = read_listen_ui(page)
        print('   KPI:', u['kpis'])
        print('   연도:', u['yearBars'], '| 단계 상위:', u['dist'][:4])
        check('지우·흘려듣기 · 총 288시간 15분 · 이번 달 17시간 30분 · 기록한 편수 358편',
              u['who'] == 'jiu' and u['cat'] == 'stream' and u['kpis'][0][1] == '288시간 15분' and u['kpis'][1][1] == '17시간 30분' and u['kpis'][2][1] == '358편', u['kpis'])
        check('지우 흘듣 연도별 2025년 1 · 2026년 287시간', [x[0] for x in u['yearBars']] == ['2025년', '2026년'] and [x[1] for x in u['yearBars']] == ['1', '287'], u['yearBars'])
        check('지우 흘듣 단계별 맨 위 JD5 120시간',
              u['dist'][0] == ['JD5', '120시간'] and len(u['dist']) == 9, u['dist'])
        page.screenshot(path=SHOT + prefix + '06-jiu-stream.png')
        page.evaluate("""(() => { const els = [...document.querySelectorAll('#chartListenDist .hbar')]; els.find(e => e.querySelector('.lb').textContent === 'JD5').click(); })()""")
        page.wait_for_timeout(500)
        d4 = page.evaluate("({title: document.querySelector('#listenPeriodTitle').textContent, rows: document.querySelectorAll('#listenPeriodList .td-row').length, first: (document.querySelector('#listenPeriodList .td-row') || {}).innerText || ''})")
        print('   JD5 상세:', d4['title'], '|', d4['first'][:90])
        check('지우 흘듣 JD5 막대 클릭 → 상세 목록 (JD5 · 124건 · 120시간)', d4['title'] == 'JD5 · 124건 · 120시간' and d4['rows'] == 124, d4['title'])
        ctx.close()

        print('\n[7] 기존 사용자 노트 보존·병합 (새 기기에서 노트가 이미 있는 경우)')
        ctx2, page2 = new_page()
        page2.evaluate("""(() => {
            const n = { id: 'n_eunwoo_2026-12-20', who: 'eunwoo', date: '2026-12-20', pfItems: {}, draftItems: null, ts: 1, items: {
                listen: { min: 45, memo: '내가 적은 기록', books: [
                    { id: 'b12269', title: 'The 130-Storey Treehouse', level: 'J5', min: 30, lastMin: 30 },
                    { id: '', title: '직접 적은 책', level: 'J4', min: 10, lastMin: 10 } ] },
                stream: { min: 80, memo: '직접 적은 흘듣', videos: [
                    { id: 'v0189', title: 'Phineas and Ferb 시리즈(피니와 퍼브 시리즈)', stage: 'JD5', cover: '', min: 60, lastMin: 60, rate: 0 } ], logs: [
                    { rid: 'user1', date: '2026-12-20', id: 'v0189', title: 'Phineas and Ferb 시리즈(피니와 퍼브 시리즈)', stage: 'JD5', cover: '', min: 60, rate: 0, ts: 1 },
                    { rid: 'user2', date: '2026-12-20', id: '', title: '내 마음대로 영상', stage: '', cover: '', min: 20, rate: 0, ts: 2 } ] }
            } };
            Store.setState = { v: 1, seeded: true, reads: [], custom: [], notes: [n], bookPages: {}, challenges: {}, noteSeeded: {} };
            Store.save(); })()""")
        page2.reload(wait_until='load')
        page2.wait_for_timeout(1200)
        page2.wait_for_selector('#authGate.gate-off', state='attached', timeout=40000)
        page2.wait_for_timeout(1200)
        mg = page2.evaluate("""(() => {
            const n = Store.state.notes.find(x => x.who === 'eunwoo' && x.date === '2026-12-20');
            const rowsL = (() => { ui.who = 'eunwoo'; ui.statCat = 'listen'; return listenStatRows('eunwoo'); })();
            const rowsS = (() => { ui.statCat = 'stream'; return listenStatRows('eunwoo'); })();
            return { notes: Store.state.notes.length,
                listenMin: rowsL.reduce((s, r) => s + r.min, 0), listenRows: rowsL.length,
                streamMin: rowsS.reduce((s, r) => s + r.min, 0), streamRows: rowsS.length,
                dayBooks: n.items.listen.books.map(b => [b.title, b.min]), dayLogs: n.items.stream.logs.map(l => [l.rid, l.title, l.min]),
                noteSeeded: Object.keys(Store.state.noteSeeded || {}).length }; })()""")
        print('   ', {k: mg[k] for k in ('notes', 'listenMin', 'listenRows', 'streamMin', 'streamRows', 'noteSeeded')})
        print('    dayBooks:', mg['dayBooks'])
        print('    dayLogs:', mg['dayLogs'])
        check('기존 노트 보존+병합 — 은우 집듣 12,431분 (=12,416-30 + 사용자 45분) · 책 줄 685 (사용자 책 2줄 + 남은 5분 1줄, 중복 Treehouse 건너뜀)',
              mg['listenMin'] == 12431 and mg['listenRows'] == 685 and len(mg['dayBooks']) == 2 and mg['dayBooks'][1][0] == '직접 적은 책', (mg['listenMin'], mg['listenRows'], mg['dayBooks']))
        check('기존 노트 보존+병합 — 은우 흘듣 40,236분 (=40,216-60 + 사용자 80분, Phineas 중복 1줄 건너뜀) · 로그 918줄',
              mg['streamMin'] == 40236 and mg['streamRows'] == 918 and [x[0] for x in mg['dayLogs']] == ['user1', 'user2'], (mg['streamMin'], mg['streamRows'], mg['dayLogs']))
        check('병합 후 노트 877 · noteSeeded 877키', mg['notes'] == 877 and mg['noteSeeded'] == 877, (mg['notes'], mg['noteSeeded']))
        # 두 번째 새로고침 — 다시 더해지지 않음
        page2.reload(wait_until='load')
        page2.wait_for_timeout(1200)
        page2.wait_for_selector('#authGate.gate-off', state='attached', timeout=40000)
        page2.wait_for_timeout(1000)
        mg2 = page2.evaluate("""(() => { ui.who = 'eunwoo'; ui.statCat = 'stream'; const s = listenStatRows('eunwoo').reduce((a, r) => a + r.min, 0);
            ui.statCat = 'listen'; const l = listenStatRows('eunwoo').reduce((a, r) => a + r.min, 0); return {s, l}; })()""")
        check('병합 뒤 새로고침에도 총합 그대로 (12,431 / 40,236)', mg2['l'] == 12431 and mg2['s'] == 40236, mg2)
        ctx2.close()

        print('\n[8] 사용자가 지운 시드 기록은 다시 살아나지 않음')
        ctx3, page3 = new_page()
        before = page3.evaluate("""(() => { ui.who = 'jiu'; ui.statCat = 'stream'; return listenStatRows('jiu').reduce((a, r) => a + r.min, 0); })()""")
        page3.evaluate("""(() => {
            const n = Store.state.notes.find(x => x.who === 'jiu' && x.date === '2026-12-21');
            const lg = n.items.stream.logs.find(l => l.rid === 'ss_j_20261221_358');
            n.items.stream.logs = n.items.stream.logs.filter(l => l.rid !== 'ss_j_20261221_358');
            n.items.stream.min -= lg.min;
            Store.save(); })()""")
        page3.reload(wait_until='load')
        page3.wait_for_timeout(1200)
        page3.wait_for_selector('#authGate.gate-off', state='attached', timeout=40000)
        page3.wait_for_timeout(1200)
        after = page3.evaluate("""(() => { ui.who = 'jiu'; ui.statCat = 'stream'; const rows = listenStatRows('jiu');
            return {total: rows.reduce((a, r) => a + r.min, 0), n: rows.length, has: Store.state.notes.find(x => x.who === 'jiu' && x.date === '2026-12-21').items.stream.logs.some(l => l.rid === 'ss_j_20261221_358')}; })()""")
        check('지운 로그 1건(지우 12-21 Bluey 60분) 새로고침 후에도 없음 — 16,845분 · 357줄', before == 17295 and after['total'] == 17235 and after['n'] == 357 and not after['has'], after)
        ctx3.close()

        print('\n[9] 신규 도서·영상 검색 (통합 검색)')
        ctx4, page4 = new_page()
        page4.evaluate("() => showView('library')")
        page4.wait_for_timeout(500)
        page4.fill('#q', 'Morris Goes to School')
        page4.dispatch_event('#q', 'input')
        page4.wait_for_timeout(900)
        s1 = page4.evaluate("""(() => { const els = [...document.querySelectorAll('#bookGrid .book')]; return els.map(e => ({t: (e.innerText || '').split('\\n')[0], tcov: !!e.querySelector('.tcov')})); })()""")
        check('통합 검색 "Morris Goes to School" → 신규 집듣 도서 카드(텍스트 표지)', any('Morris Goes to School' in x['t'] for x in s1) and any(x['tcov'] for x in s1), s1[:3])
        page4.fill('#q', 'Bluey')
        page4.dispatch_event('#q', 'input')
        page4.wait_for_timeout(900)
        s2 = page4.evaluate("""(() => { const els = [...document.querySelectorAll('#bookGrid .book.vid')]; return els.map(e => (e.innerText || '').replace(/\\n/g, ' / ')); })()""")
        check('통합 검색 "Bluey" → 신규 흘듣 영상 카드 (JD4)', any('Bluey' in x and 'JD4' in x for x in s2), s2[:3])
        page4.screenshot(path=SHOT + prefix + '07-search-bluey.png')
        ctx4.close()

        print('\n[결과] 사이트 콘솔 오류 %d · 외부 %d · 사이트 4xx/5xx %d' % (len(site_errors), len(ext_errors), len(bad_site)))
        if site_errors:
            print('   site_errors:', site_errors[:5])
        if bad_site:
            print('   bad_site:', bad_site[:5])
        check('사이트 자체 콘솔 오류 0건', len(site_errors) == 0, site_errors[:3])
        check('사이트 응답 4xx/5xx 0건', len(bad_site) == 0, bad_site[:3])
        b.close()

    okn = sum(1 for _, ok, _ in results if ok)
    print('\n== %d/%d 통과 ==' % (okn, len(results)))
    json.dump({'mode': mode, 'build': build, 'passed': okn, 'total': len(results),
               'results': [{'name': n, 'ok': o, 'detail': str(d)[:500]} for n, o, d in results],
               'site_errors': site_errors[:10], 'ext_errors': len(ext_errors), 'bad_site': bad_site[:10]},
              open(WORK + '/verify_%s_result.json' % ('local' if mode == 'local' else 'live'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    if srv:
        srv.shutdown()
    sys.exit(0 if okn == len(results) else 1)


if __name__ == '__main__':
    main()
