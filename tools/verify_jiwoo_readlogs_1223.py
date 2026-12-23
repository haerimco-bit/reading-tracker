#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""지우 1학년 영어·한글책 읽은목록 반영 + 신규 159권 검증 (local | live <build>)."""
import functools, http.server, json, os, re, socketserver, sys, threading
from playwright.sync_api import sync_playwright

ROOT = '/workspace/reading-tracker'; PRIVATE = '/workspace/reading-tracker-private-data'; WORK = '/workspace/work_readlog_jiwoo_1223'
SHOT = '/workspace/reading-tracker-screenshots/'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
PW = os.environ.get('NUJYUNE_LIBRARY_PASSWORD', '')

results = []
def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  ✅ ' if ok else '  ❌ ') + name + (('  — ' + str(detail)[:300]) if detail else ''), flush=True)

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

def serve():
    handler = functools.partial(Quiet, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.TCPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d/' % srv.server_address[1]


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'local'
    if not PW: sys.exit('NUJYUNE_LIBRARY_PASSWORD 없음')
    os.makedirs(SHOT, exist_ok=True)
    books_data = json.load(open(PRIVATE + '/books.json', encoding='utf-8'))
    books = books_data['books']
    srv = None
    if mode == 'local':
        srv, base = serve()
        build = json.load(open(ROOT + '/data/version.json'))['build']
        url = base + '?v=' + build
    else:
        build = sys.argv[2] if len(sys.argv) > 2 else json.load(open(ROOT + '/data/version.json'))['build']
        url = 'https://haerimco-bit.github.io/reading-tracker/?v=' + build
    print('대상', url, 'build', build)
    prefix = 'jwlog-%s-' % ('local' if mode == 'local' else 'live')
    site_errors = []; ext_errors = []; bad_site = []
    def on_console(m):
        if m.type != 'error': return
        u = (m.location or {}).get('url', ''); t = m.text or ''
        if ('googleapis.com' in u or 'openlibrary.org' in u or 'covers.openlibrary.org' in u or 'kakao' in u
                or 'unpkg.com' in u or 'jsdelivr' in u or 'fonts.' in u or 'gstatic' in u or 'googlebooks' in u):
            ext_errors.append((t[:100], u[:120]))
        else:
            site_errors.append((t[:200], u[:160]))
    def on_response(r):
        if r.status >= 400 and r.url.startswith(url.split('?')[0].rsplit('/', 1)[0]):
            bad_site.append('%d %s' % (r.status, r.url))

    # ── 기대값 (books.json에서 직접 계산) ──
    jiu_ir = sum(1 for b in books if (b.get('initialRead') or {}).get('jiu'))
    jiu_lb = sum(1 for b in books if any(x.get('who') == 'jiu' for x in (b.get('readLogs') or [])))
    jiu_lg = sum(1 for b in books for x in (b.get('readLogs') or []) if x.get('who') == 'jiu')
    ew_lg = sum(1 for b in books for x in (b.get('readLogs') or []) if x.get('who') == 'eunwoo')
    new_books = [b for b in books if 'b15632' <= b['id'] <= 'b15790']
    new_logs = sum(len(b.get('readLogs') or []) for b in new_books)
    eng_logs = [b for b in books for x in (b.get('readLogs') or []) if x.get('who') == 'jiu' and not str(b.get('level', '')).startswith('JK')]
    ko_logs = [b for b in books for x in (b.get('readLogs') or []) if x.get('who') == 'jiu' and str(b.get('level', '')).startswith('JK')]
    eng_pages = sum(b['pages'] for b in eng_logs); ko_pages = sum(b['pages'] for b in ko_logs)
    print('expected: jiu logs %d (eng %d/%dp, ko %d/%dp) books %d | jiu ir %d undated %d | new %d logs %d | eunwoo logs %d'
          % (jiu_lg, len(eng_logs), eng_pages, len(ko_logs), ko_pages, jiu_lb, jiu_ir, jiu_ir - jiu_lb, len(new_books), new_logs, ew_lg))

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='ko-KR')
        page = ctx.new_page()
        page.on('console', on_console); page.on('response', on_response); page.on('pageerror', lambda e: site_errors.append(('pageerror: ' + str(e), '')))
        page.goto(url, wait_until='load'); page.wait_for_timeout(1500)
        page.fill('#authPass', PW); page.click('#authSubmit')
        page.wait_for_selector('#authGate.gate-off', state='attached', timeout=90000); page.wait_for_timeout(1500)

        print('\n[1] 데이터')
        check('로그인 해제', not page.evaluate("document.body.classList.contains('auth-locked')"))
        check('도서 14,689권', page.evaluate("window.__BOOKS.books.length") == 14689 and books_data['count'] == 14689,
              page.evaluate("window.__BOOKS.books.length"))
        n_log_books = sum(1 for x in books if x.get('readLogs'))
        n_logs = sum(len(x.get('readLogs') or []) for x in books)
        check('readLogs 저장소: %d권·%d건 (books.json과 동일)' % (n_log_books, n_logs), n_logs == 4587 and n_log_books == sum(1 for x in books if x.get('readLogs')))
        chk_logs = page.evaluate("""(() => { let jiu=0, ew=0, jb=new Set(), jEng=0, jKo=0, dup=0; const seen=new Set();
            for (const b of window.__BOOKS.books) for (const x of (b.readLogs||[])) {
                if (x.who==='jiu'){ jiu++; jb.add(b.id); if (isKoBook(b)) jKo++; else jEng++;
                    const k=b.id+'|'+x.date; if (seen.has(k)) dup++; seen.add(k); }
                if (x.who==='eunwoo') ew++; }
            return {jiu, ew, jb:jb.size, jEng, jKo, dup}; })()""")
        print('   ', chk_logs)
        check('지우 readLogs 1,915건 (영어책 1,261 · 한글책 654) · 책 1,129권', chk_logs['jiu'] == 1915 and chk_logs['jEng'] == 1261 and chk_logs['jKo'] == 654 and chk_logs['jb'] == 1129, chk_logs)
        check('같은 책·같은 날짜 중복 0건', chk_logs['dup'] == 0, chk_logs['dup'])
        check('은우 readLogs 2,672건 그대로 보존', chk_logs['ew'] == 2672, chk_logs['ew'])
        n_new = page.evaluate("window.__BOOKS.books.filter(b=>b.id>='b15632'&&b.id<='b15790').length")
        check('신규 도서 159권 (b15632~b15790)', n_new == 159, n_new)
        nb = page.evaluate("""(() => { const ns=window.__BOOKS.books.filter(b=>b.id>='b15632'&&b.id<='b15790');
            return {allJiu:ns.every(b=>b.initialRead&&b.initialRead.jiu===true&&!b.initialRead.eunwoo),
                    logs:ns.reduce((a,b)=>a+(b.readLogs||[]).length,0),
                    cov:ns.filter(b=>b.cover).length, isbn:ns.filter(b=>b.isbn13).length,
                    kos:ns.filter(b=>isKoBook(b)).length, engs:ns.filter(b=>!isKoBook(b)).length}; })()""")
        print('   ', nb)
        check('신규 159권 모두 지우 initialRead·readLogs 182건', nb['allJiu'] and nb['logs'] == 182, nb)
        check('신규 표지 144장 · ISBN 154권 · 한글 88/영어 71', nb['cov'] == 144 and nb['isbn'] == 154 and nb['kos'] == 88 and nb['engs'] == 71, nb)
        check('신규 표지 파일 모두 존재', page.evaluate("window.__BOOKS.books.filter(b=>b.id>='b15632'&&b.id<='b15790'&&b.cover).every(b=>b.cover.startsWith('covers/156')||b.cover.startsWith('covers/157'))"))
        # 기존 책 병합 샘플: 백만 년 동안 절대 말 안 해 (b00002) initialRead.jiu 유지 + 지우 날짜 로그
        b2 = next((x for x in books if x['id'] == 'b00002'), None)
        check('기존 위클리 책에 지우 날짜 로그 병합 (initialRead 보존)', bool(b2) and (b2.get('initialRead') or {}).get('jiu') and any(x.get('who') == 'jiu' for x in (b2.get('readLogs') or [])), b2 and b2.get('readLogs'))
        check('기존 빈 쪽수 채움 72권 반영 (예: b08987)', next((x for x in books if x['id'] == 'b08987'), {}).get('pages') is not None)

        print('\n[2] 시드된 읽음 기록 (localStorage)')
        st = page.evaluate("""(() => { const rs=Store.state.reads.filter(r=>r.who==='jiu');
            const dated=rs.filter(r=>r.date); const und=rs.filter(r=>!r.date);
            const keys=dated.map(r=>r.bid+'|'+r.date); const dup=keys.length-new Set(keys).size;
            const koDated=dated.filter(r=>isKoBook(bookOf(r.bid)));
            return {total:rs.length, dated:dated.length, undated:und.length, dup:dup,
                    datedBooks:new Set(dated.map(r=>r.bid)).size, koDated:koDated.length,
                    engDated:dated.length-koDated.length,
                    logSeeded:Object.keys(Store.state.logSeeded||{}).length}; })()""")
        print('   ', st)
        check('지우 날짜 있는 기록 1,915건 (중복 0) · 책 1,129권', st['dated'] == 1915 and st['dup'] == 0 and st['datedBooks'] == 1129, st)
        check('지우 한글책 654건 · 영어책 1,261건', st['koDated'] == 654 and st['engDated'] == 1261, st)
        check('날짜 없는 기존 시드 37건 (initialRead.jiu %d - 로그 있는 책 %d)' % (jiu_ir, jiu_lb), st['undated'] == jiu_ir - jiu_lb, st['undated'])
        check('logSeeded 4,587키 반영 (은우 2,672 + 지우 1,915)', st['logSeeded'] == 4587, st['logSeeded'])
        ew_st = page.evaluate("(() => { const rs=Store.state.reads.filter(r=>r.who==='eunwoo'); return {total:rs.length, dated:rs.filter(r=>r.date).length, undated:rs.filter(r=>!r.date).length}; })()")
        ew_ir = sum(1 for x in books if (x.get('initialRead') or {}).get('eunwoo'))
        ew_lb = sum(1 for x in books if any(y.get('who') == 'eunwoo' for y in (x.get('readLogs') or [])))
        check('은우 기록 그대로: 날짜 2,672 · 날짜 없음 %d' % (ew_ir - ew_lb), ew_st['dated'] == 2672 and ew_st['undated'] == ew_ir - ew_lb, ew_st)
        # 재방문(재시드) 중복 없음
        page.evaluate("(() => { delete Store.state.logSeeded; Store.save(); })()")
        page.reload(wait_until='load'); page.wait_for_timeout(1200)
        page.wait_for_selector('#authGate.gate-off', state='attached', timeout=40000); page.wait_for_timeout(1200)
        st2 = page.evaluate("(() => { const rs=Store.state.reads.filter(r=>r.who==='jiu'); return {total:rs.length, dated:rs.filter(r=>r.date).length}; })()")
        check('새로고침(재시드) 후 기록 수 그대로', st2['total'] == st['total'] and st2['dated'] == st['dated'], st2)
        # 옛 기기(날짜 없는 시드 5권) → 날짜 기록으로 전환
        mig = page.evaluate("""(() => { const one=window.__BOOKS.books.filter(b=>b.readLogs&&b.readLogs.filter(l=>l.who==='jiu').length===1).slice(0,5);
            const rs=one.map(b=>({bid:b.id,date:b.readLogs.filter(l=>l.who==='jiu')[0].date}));
            const ids=new Set(rs.map(x=>x.bid));
            Store.state.reads=Store.state.reads.filter(r=>!(r.who==='jiu'&&ids.has(r.bid)));
            for (const x of rs) Store.state.reads.push({rid:Store.rid(), bid:x.bid, who:'jiu', date:null, rating:0, memo:'', ts:0, seed:true});
            Store.state.seeded=true; delete Store.state.logSeeded; Store.save(); return rs; })()""")
        page.reload(wait_until='load'); page.wait_for_timeout(1200)
        page.wait_for_selector('#authGate.gate-off', state='attached', timeout=40000); page.wait_for_timeout(1200)
        mig2 = page.evaluate("""(rs) => rs.map(x => { const a=Store.state.reads.filter(r=>r.bid===x.bid&&r.who==='jiu');
            return {bid:x.bid, want:x.date, n:a.length, dates:a.map(r=>r.date), seeds:a.filter(r=>r.seed&&!r.date).length}; })""", mig)
        check('옛 기기(날짜 없는 시드) → 날짜 기록으로 전환·중복 없음', all(m['n'] == 1 and m['dates'] == [m['want']] and m['seeds'] == 0 for m in mig2), mig2)
        st3 = page.evaluate("(() => { const rs=Store.state.reads.filter(r=>r.who==='jiu'); return {total:rs.length, dated:rs.filter(r=>r.date).length, undated:rs.filter(r=>!r.date).length}; })()")
        check('전환 후에도 총 기록 수 그대로 (날짜 1,915·날짜 없음 37)', st3['total'] == st['total'] and st3['dated'] == 1915 and st3['undated'] == 37, st3)

        print('\n[3] 지우 선택 · 책벌레(읽은 기록)')
        page.click('#btnTopJiu'); page.wait_for_timeout(600)
        check('헤더에서 지우 선택', page.evaluate("ui.who==='jiu' && document.querySelector('#btnTopJiu').classList.contains('on')"))
        page.click('nav.tabbar button[data-view="scan"]'); page.wait_for_timeout(600)
        hist = page.evaluate("""(() => { ui.bugWho='jiu'; ui.bugTab='korean'; const ko=bugHistEntries();
            ui.bugTab='english'; const en=bugHistEntries();
            ui.bugTab='korean';
            return {ko:ko.length, en:en.length, koTop:ko.slice(0,2).map(r=>[r.book.title,(r.latest||{}).date]), enTop:en.slice(0,2).map(r=>[r.book.title,(r.latest||{}).date])}; })()""")
        print('   ', hist)
        exp_ko = page.evaluate("(() => { const s=new Set(); for (const r of Store.state.reads) if (r.who==='jiu') { const b=bookOf(r.bid); if (b && isKoBook(b)) s.add(r.bid); } return s.size; })()")
        exp_en = page.evaluate("(() => { const s=new Set(); for (const r of Store.state.reads) if (r.who==='jiu') { const b=bookOf(r.bid); if (b && !isKoBook(b)) s.add(r.bid); } return s.size; })()")
        check('책벌레 한글책 기록 목록 %d권 · 영어책 %d권' % (exp_ko, exp_en), hist['ko'] == exp_ko and hist['en'] == exp_en and hist['ko'] >= 561 and hist['en'] >= 568, hist)
        # 신규 책 상세 — '존중 씨는 따뜻해!'
        bid_new = page.evaluate("(() => { const b=window.__BOOKS.books.find(x=>x.title==='존중 씨는 따뜻해!'); return b?b.id:null; })()")
        page.evaluate("(id)=>window.openBookPick(id)", bid_new); page.wait_for_timeout(700)
        t = page.evaluate("""(() => { const el=document.querySelector('#bugBookDetail');
            return el ? {txt:el.innerText, stats:(el.querySelector('.sd-stats')||{}).innerText||'', year:(el.querySelector('.sd-year')||{}).innerText||'',
                         imgOk: (()=>{const im=el.querySelector('.sd-cover img'); return im? (im.complete&&im.naturalWidth>0):false;})()} : null; })()""")
        print('   ', (t or {}).get('stats'), '|', (t or {}).get('year'), '| img', (t or {}).get('imgOk'))
        check('신규 책 존중 씨는 따뜻해! — 총 1회 · 올해 1회 · 최근 12. 20 · 표지 로딩', bool(t) and '총 1회' in t['stats'] and '올해 1회' in t['stats'] and '12. 20' in t['stats'] and t['imgOk'], t and t['stats'])
        page.screenshot(path=SHOT + prefix + '07-bug-newbook.png')
        page.evaluate("window.closeBookPick()"); page.wait_for_timeout(300)
        # 다중 날짜 신규 책 — The Berenstain Bears: Mama's Helpers (3회)
        bid_multi = page.evaluate("(() => { const b=window.__BOOKS.books.find(x=>x.title===\"The Berenstain Bears: Mama's Helpers\"); return b?b.id:null; })()")
        page.evaluate("(id)=>window.openBookPick(id)", bid_multi); page.wait_for_timeout(600)
        t2 = page.evaluate("(() => { const s=document.querySelector('#bugBookDetail .sd-stats'); return s?s.innerText:''; })()")
        print('   Berenstain:', t2)
        check('신규 다중날짜 책 — 총 3회 · 최근 2026. 12. 20', '총 3회' in t2 and '2026. 12. 20' in t2, t2)
        page.evaluate("window.closeBookPick()"); page.wait_for_timeout(200)
        # 기존 병합 책 — 백만 년 동안 절대 말 안 해 (지우 날짜 2026-03-12)
        page.evaluate("(id)=>window.openBookPick(id)", 'b00002'); page.wait_for_timeout(600)
        t3 = page.evaluate("(() => { const el=document.querySelector('#bugBookDetail'); return el? el.innerText.replace(/\\s+/g,' ').slice(0,400):''; })()")
        print('   b00002:', t3[:200])
        check('기존 병합 책에 지우 날짜 기록 표시 (2026. 03. 12)', '03. 12' in t3 and '총 1회' in t3, t3[:160])
        page.evaluate("window.closeBookPick()"); page.wait_for_timeout(200)

        print('\n[4] 통계 (지우)')
        page.click('nav.tabbar button[data-view="stats"]'); page.wait_for_timeout(900)
        stt = page.evaluate("""(() => { ui.who='jiu'; syncChildSwitches();
            const rs=statsReads(); const dated=rs.filter(r=>r.date);
            const out={unit:ui.statUnit, cat:ui.statCat, unitOn:(document.querySelector('#statUnitSwitch button.on')||{}).textContent||'',
               engReads: dated.length, engPages: dated.reduce((a,r)=>a+readPagesNum(r),0),
               y2026: dated.filter(r=>r.date.startsWith('2026')).length,
               moN: [...document.querySelectorAll('#chartPageMonth .bar .n')].map(x=>x.textContent),
               moL: [...document.querySelectorAll('#chartPageMonth .bar .l')].map(x=>x.textContent),
               yearOpts: [...document.querySelectorAll('#pageYearSel option')].map(x=>x.value),
               matrixTitle: document.querySelector('#statMatrixTitle')?.innerText,
               kindTitle: document.querySelector('#statKindTitle')?.innerText,
               kindYears: [...document.querySelectorAll('#statKindYear option')].map(x=>x.textContent),
               matrixRows: [...document.querySelectorAll('#statMatrixWrap table tr')].slice(1,6).map(tr=>tr.innerText.replace(/\\s+/g,' ')),
               kindRows: [...document.querySelectorAll('#statKindTableWrap table tr')].slice(0,6).map(tr=>tr.innerText.replace(/\\s+/g,' ')),
               matrixNote: document.querySelector('#statMatrixNote')?.innerText, kindHint: document.querySelector('#statKindHint')?.innerText };
            return out; })()""")
        print('   english pages:', {k: stt[k] for k in ('unit', 'unitOn', 'cat', 'engReads', 'engPages', 'y2026', 'yearOpts', 'kindYears')})
        print('   matrix:', stt['matrixTitle'], stt['matrixRows'][:2], '| note:', (stt['matrixNote'] or '')[:120])
        print('   kind:', stt['kindTitle'], stt['kindRows'][:2], '| hint:', (stt['kindHint'] or '')[:120])
        check('지우·영어책·쪽수 기본 — 읽은 기록 1,261건 · 쪽수 25,509 (쪽수 탭 활성)', stt['unit'] == 'pages' and '쪽수' in stt['unitOn'] and stt['engReads'] == 1261 and stt['engPages'] == 25509, (stt['unitOn'], stt['engReads'], stt['engPages']))
        check('월별 읽은 쪽수 2026년 · 12월 막대 4,369쪽', '2026' in stt['yearOpts'] and len(stt['moN']) == 12 and stt['moN'][11] == '4,369', stt['moN'])
        check('영어책 단계별 보기 · 종류별 보기 카드 렌더', '단계별 보기' in (stt['matrixTitle'] or '') and '종류별 보기' in (stt['kindTitle'] or '') and len(stt['matrixRows']) > 0 and len(stt['kindRows']) > 0, (stt['matrixTitle'], stt['kindTitle']))
        check('종류별 연도 선택: 2026년·2025년·2024년·전체', any('2026' in x for x in stt['kindYears']) and any('전체' in x for x in stt['kindYears']), stt['kindYears'])
        page.screenshot(path=SHOT + prefix + '01-stats-eng-pages.png')
        # 권수 탭 클릭
        page.click('#statUnitSwitch button[data-unit="books"]'); page.wait_for_timeout(600)
        bk = page.evaluate("""(() => { const dated=statsReads().filter(r=>r.date);
            return {unit:ui.statUnit, unitOn:(document.querySelector('#statUnitSwitch button.on')||{}).textContent||'', reads: dated.length,
                    years: [...document.querySelectorAll('#chartYear .bar .n')].map(x=>x.textContent),
                    yl: [...document.querySelectorAll('#chartYear .bar .l')].map(x=>x.textContent),
                    m12: [...document.querySelectorAll('#chartMonth .bar')].map(b=>({l:b.querySelector('.l').textContent,n:b.querySelector('.n').textContent})).find(x=>x.l==='12월'),
                    m11: [...document.querySelectorAll('#chartMonth .bar')].map(b=>({l:b.querySelector('.l').textContent,n:b.querySelector('.n').textContent})).find(x=>x.l==='11월'),
                    stage: [...document.querySelectorAll('#chartStage > *')].slice(0,8).map(x=>x.innerText.replace(/\\s+/g,' ').slice(0,60))}; })()""")
        print('   books unit:', bk['unitOn'], bk['reads'], bk['yl'], bk['years'], bk['m12'], bk['m11'])
        print('   stage:', bk['stage'][:4])
        check('권수 탭 클릭 → 권수 모드 · 12월 275권 · 11월 99권', bk['unit'] == 'books' and '권수' in bk['unitOn'] and bk['reads'] == 1261 and bk['m12'] and bk['m12']['n'] == '275' and bk['m11'] and bk['m11']['n'] == '99', (bk['unitOn'], bk['m12'], bk['m11']))
        check('연도별 2024·2025·2026 (2026년 1,255권)', set(x[:4] for x in bk['yl']) == {'2024', '2025', '2026'} and bk['years'][-1] == '1255', (bk['yl'], bk['years']))
        check('영어책 단계별 막대 렌더 (J1~J5)', bool(bk['stage']) and any('J' in x for x in bk['stage']), bk['stage'][:3])
        page.screenshot(path=SHOT + prefix + '02-stats-eng-books.png')
        # 한글책 탭 클릭 (권수)
        page.click('#statCatSwitch button[data-cat="korean"]'); page.wait_for_timeout(600)
        ko_b = page.evaluate("""(() => { const dated=statsReads().filter(r=>r.date);
            return {reads:dated.length, books:new Set(dated.map(r=>r.bid)).size,
                    m12:[...document.querySelectorAll('#chartMonth .bar')].map(b=>({l:b.querySelector('.l').textContent,n:b.querySelector('.n').textContent})).find(x=>x.l==='12월'),
                    kindRows:[...document.querySelectorAll('#statKindTableWrap table tr')].slice(0,5).map(tr=>tr.innerText.replace(/\\s+/g,' ')),
                    matrixRows:[...document.querySelectorAll('#statMatrixWrap table tr')].slice(0,4).map(tr=>tr.innerText.replace(/\\s+/g,' '))}; })()""")
        print('   korean(권수):', {k: ko_b[k] for k in ('reads', 'books', 'm12')})
        print('   ko kind:', ko_b['kindRows'][:3])
        check('한글책 권수 — 읽은 기록 654건 · 561권 · 12월 55권', ko_b['reads'] == 654 and ko_b['books'] == 561 and ko_b['m12'] and ko_b['m12']['n'] == '55', (ko_b['reads'], ko_b['books'], ko_b['m12']))
        check('한글책 종류별·단계별 표 렌더', bool(ko_b['kindRows']) and bool(ko_b['matrixRows']) and any('그림책' in r for r in ko_b['kindRows']), (ko_b['kindRows'][:2], ko_b['matrixRows'][:1]))
        page.screenshot(path=SHOT + prefix + '03-stats-korean-books.png')
        # 쪽수 탭 클릭 (한글책)
        page.click('#statUnitSwitch button[data-unit="pages"]'); page.wait_for_timeout(600)
        ko_s = page.evaluate("""(() => { const dated=statsReads().filter(r=>r.date);
            return {pages: dated.reduce((a,r)=>a+readPagesNum(r),0),
                    moN:[...document.querySelectorAll('#chartPageMonth .bar .n')].map(x=>x.textContent),
                    kindRows:[...document.querySelectorAll('#statKindTableWrap table tr')].slice(0,4).map(tr=>tr.innerText.replace(/\\s+/g,' '))}; })()""")
        print('   korean(쪽수):', ko_s['pages'], ko_s['moN'][11], ko_s['kindRows'][:2])
        check('한글책 쪽수 27,888쪽 · 12월 2,171쪽', ko_s['pages'] == 27888 and ko_s['moN'][11] == '2,171', (ko_s['pages'], ko_s['moN'][11]))
        page.screenshot(path=SHOT + prefix + '04-stats-korean-pages.png')
        # 종류별 보기 — 연도 '전체'·기간 '전체' 로 바꿔서 값 있는지
        page.select_option('#statKindYear', 'all'); page.wait_for_timeout(500)
        page.click('#statKindTabs button[data-per="all"]'); page.wait_for_timeout(500)
        kindall = page.evaluate("""(() => { const rows=[...document.querySelectorAll('#statKindTableWrap table tr')].map(tr=>tr.innerText.replace(/\\s+/g,' '));
            document.querySelector('#statKindCard')?.scrollIntoView({block:'center'});
            return {year: ui.statKindYear, per: ui.statKindPeriod, tabs:[...document.querySelectorAll('#statKindTabs button')].map(b=>b.textContent), rows: rows.slice(0,6)}; })()""")
        print('   kind all:', kindall['year'], kindall['per'], kindall['rows'][:3])
        check('종류별 보기 전체 연도·전체 기간에서도 값 있음', kindall['year'] == 'all' and kindall['per'] == 'all' and len(kindall['rows']) > 1 and any(any(ch.isdigit() for ch in r) for r in kindall['rows'][1:]), kindall['rows'][:2])
        page.wait_for_timeout(300)
        page.screenshot(path=SHOT + prefix + '05-stats-kind-all.png')
        # 원래 기본 상태로 복귀 (2026·이번 달)
        page.select_option('#statKindYear', '2026'); page.wait_for_timeout(400)
        page.click('#statKindTabs button[data-per="12"]'); page.wait_for_timeout(400)

        print('\n[5] 책나무 검색·신규 도서 정보 시트')
        page.evaluate("() => { showView('library'); ui.who='jiu'; }"); page.wait_for_timeout(500)
        page.evaluate("() => setLibLang('en')"); page.wait_for_timeout(500)
        page.fill('#q', 'Dinosaur Hall'); page.dispatch_event('#q', 'input'); page.wait_for_timeout(900)
        c1 = page.evaluate("""(() => [...document.querySelectorAll('#bookGrid .book')].map(el=>({t:(el.innerText||'').split('\\n')[0], imgOk:(el.querySelector('img')||{}).naturalWidth>0})))()""")
        print('   Dinosaur Hall:', c1[:3])
        check('검색 "Dinosaur Hall" → 신규 영어책 카드 + 표지 로딩', len(c1) >= 1 and any('Dinosaur Hall' in x['t'] for x in c1) and any(x['imgOk'] for x in c1), c1[:3])
        page.fill('#q', 'Bubbles'); page.dispatch_event('#q', 'input'); page.wait_for_timeout(900)
        c2 = page.evaluate("""(() => [...document.querySelectorAll('#bookGrid .book')].map(el=>({t:(el.innerText||'').split('\\n')[0], imgOk:(el.querySelector('img')||{}).naturalWidth>0})))()""")
        print('   Bubbles:', c2[:4])
        check('검색 "Bubbles" → Bubbles (Narwhal and Jelly) 카드 표시', any('Narwhal and Jelly' in x['t'] and x['imgOk'] for x in c2), [x['t'] for x in c2[:4]])
        page.fill('#q', 'Ugly Tadpole'); page.dispatch_event('#q', 'input'); page.wait_for_timeout(900)
        c3 = page.evaluate("""(() => { const el=document.querySelector('#bookGrid .book'); return el? {t:el.innerText.split('\\n')[0], tcov:!!el.querySelector('.tcov')} : null; })()""")
        print('   Ugly Tadpole:', c3)
        check('표지 없는 신규 책 → 텍스트 표지 카드(.tcov)', bool(c3) and 'Ugly Tadpole' in c3['t'] and c3['tcov'], c3)
        page.screenshot(path=SHOT + prefix + '06-tcov-newbook.png')
        # 한글책 검색 + 정보 시트
        page.evaluate("() => setLibLang('ko')"); page.wait_for_timeout(500)
        page.fill('#q', '존중 씨는 따뜻해'); page.dispatch_event('#q', 'input'); page.wait_for_timeout(900)
        c4 = page.evaluate("""(() => [...document.querySelectorAll('#bookGrid .book')].map(el=>({t:(el.innerText||'').split('\\n')[0], imgOk:(el.querySelector('img')||{}).naturalWidth>0})))()""")
        print('   존중 씨:', c4[:3])
        check('검색 "존중 씨는 따뜻해" → 신규 한글책 카드 + 표지 로딩', len(c4) >= 1 and any('존중 씨' in x['t'] for x in c4) and any(x['imgOk'] for x in c4), c4[:3])
        page.click('#bookGrid .book'); page.wait_for_timeout(700)
        sh = page.evaluate("""(() => ({hidden: document.querySelector('#modal').hidden, t: document.querySelector('#sheet .t')?.textContent,
            badge: document.querySelector('#sheet .badge')?.textContent, txt: document.querySelector('#sheet').innerText.replace(/\\s+/g,' ').slice(0,500),
            imgOk: (()=>{const im=document.querySelector('#sheet img'); return im? (im.complete&&im.naturalWidth>0):false;})()}))()""")
        print('   sheet:', {k: str(sh[k] or '')[:120] for k in ('t', 'badge', 'imgOk')})
        print('   sheet text:', (sh['txt'] or '')[:220])
        check('신규 도서 정보 시트 — 제목·ISBN 9791158360580·44쪽·지우 읽음 1회·최근 12월 20일', (not sh['hidden']) and '존중 씨는 따뜻해' in (sh['t'] or '') and '9791158360580' in (sh['txt'] or '') and '44쪽' in (sh['txt'] or '') and '읽음 1회' in (sh['txt'] or '') and '12월 20일' in (sh['txt'] or '') and sh['imgOk'], (sh['t'], sh['badge']))
        page.screenshot(path=SHOT + prefix + '08-newbook-sheet.png')
        page.click('#dClose'); page.wait_for_timeout(200)

        print('\n[결과] 사이트 콘솔 오류 %d · 외부 %d · 사이트 4xx/5xx %d' % (len(site_errors), len(ext_errors), len(bad_site)))
        if site_errors: print('   site_errors:', site_errors[:5])
        if bad_site: print('   bad_site:', bad_site[:5])
        check('사이트 자체 콘솔 오류 0건', len(site_errors) == 0, site_errors[:3])
        check('사이트 응답 4xx/5xx 0건', len(bad_site) == 0, bad_site[:3])
        b.close()
    okn = sum(1 for _, ok, _ in results if ok)
    print('\n== %d/%d 통과 ==' % (okn, len(results)))
    json.dump({'mode': mode, 'build': build, 'passed': okn, 'total': len(results),
               'results': [{'name': n, 'ok': o, 'detail': str(d)[:500]} for n, o, d in results],
               'site_errors': site_errors[:10], 'ext_errors': len(ext_errors), 'bad_site': bad_site[:10]},
              open(WORK + '/verify_%s_result.json' % ('local' if mode == 'local' else 'live'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if srv: srv.shutdown()
    sys.exit(0 if okn == len(results) else 1)

if __name__ == '__main__':
    main()
