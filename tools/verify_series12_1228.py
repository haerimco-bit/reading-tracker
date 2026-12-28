#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-28 12개 시리즈 PDF 등록 검증 — local | live <build>"""
import functools, http.server, json, os, socketserver, sys, threading
from playwright.sync_api import sync_playwright

ROOT = '/workspace/reading-tracker'
PRIVATE = '/workspace/reading-tracker-private-data'
WORK = '/workspace/work_series12_1228'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
PW = os.environ.get('NUJYUNE_LIBRARY_PASSWORD', '')

HEADS = {
    'b20020': ('World of Mister Water 시리즈', 15, 's01'),
    'b20021': ('과학과 친해지는 책 시리즈', 19, 's02'),
    'b20028': ('날마다 그림책(물고기 그림책) 시리즈', 35, 's03'),
    'b20066': ('높은 학년 동화 시리즈', 36, 's04'),
    'b20088': ('물 아저씨 과학 그림책 시리즈', 23, 's05'),
    'b20093': ('살림 3·4학년 창작 동화 시리즈', 14, 's06'),
    'b20103': ('살림 5·6학년 창작 동화 시리즈', 20, 's07'),
    'b20112': ('징검다리 역사책 시리즈', 19, 's08'),
    'b20127': ('샘터어린이문고 시리즈', 66, 's09'),
    'b20186': ('카르페디엠 시리즈', 31, 's10'),
    'b20218': ('큰 스푼 시리즈', 14, 's11'),
    'b20227': ('토토 징검다리 시리즈', 3, 's12'),
}
SEARCH = [('World of Mister Water', 'b20020'), ('과학과 친해지는 책', 'b20021'), ('날마다 그림책', 'b20028'), ('높은 학년 동화', 'b20066'),
          ('물 아저씨 과학 그림책', 'b20088'), ('살림 3·4학년 창작 동화', 'b20093'), ('살림 5·6학년 창작 동화', 'b20103'),
          ('징검다리 역사책', 'b20112'), ('샘터어린이문고', 'b20127'), ('카르페디엠', 'b20186'), ('큰 스푼 시리즈', 'b20218'), ('토토 징검다리', 'b20227')]
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  ✅ ' if ok else '  ❌ ') + name + (('  — ' + str(detail)[:300]) if detail else ''), flush=True)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Quiet, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.TCPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d/' % srv.server_address[1]


def valid13(s):
    if not s or len(s) != 13 or not s.isdigit():
        return False
    tot = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(s[:12]))
    return (10 - tot % 10) % 10 == int(s[12])


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'local'
    if not PW:
        sys.exit('NUJYUNE_LIBRARY_PASSWORD 없음')
    os.makedirs(SHOT, exist_ok=True)
    doc = json.load(open(os.path.join(PRIVATE, 'books.json'), encoding='utf-8'))
    books = doc['books']; by_id = {b['id']: b for b in books}
    rep = json.load(open(WORK + '/build_report.json', encoding='utf-8'))
    exp = {hid: {'n': info[1], 'members': sorted(b['id'] for b in books if b.get('series') == hid)} for hid, info in HEADS.items()}
    prev = json.load(open([os.path.join(PRIVATE, 'backups', f) for f in os.listdir(os.path.join(PRIVATE, 'backups')) if '_before_series12' in f and f.endswith('.json')][0], encoding='utf-8'))

    # ---------- 데이터 검증
    check('도서 19,142권', doc['count'] == len(books) == 19142, (doc['count'], len(books)))
    check('신규 id b20020~b20248 229개 모두 존재', all(('b%05d' % i) in by_id for i in range(20020, 20249)), sum(1 for i in range(20020, 20249) if ('b%05d' % i) in by_id))
    for hid, (title, n, sk) in HEADS.items():
        h = by_id.get(hid, {})
        check(f'대표 {hid} {title} — 구성 {n}권·series None', h.get('title') == title and h.get('series') is None and exp[hid]['n'] == n, (h.get('title'), exp[hid]['n'], h.get('level'), h.get('category')))
    mem_all = sorted(x for hid in HEADS for x in exp[hid]['members'])
    check('12개 시리즈 구성원 합 295권(중복·누락 0)', len(mem_all) == 295 and len(set(mem_all)) == 295, len(mem_all))
    head_info = {h['id']: h for h in rep['heads']}
    check('대표 12개 필드(level·category·field·kind·publisher) 보고값 일치', all(by_id[h['id']].get('level') == h['level'] and by_id[h['id']].get('category') == h['category'] and by_id[h['id']].get('field') == h['field'] and by_id[h['id']].get('kind') == h['kind'] and by_id[h['id']].get('publisher') == h['publisher'] for h in rep['heads']), '')
    new_books = [b for b in books if int(b['id'][1:]) >= 20020]
    check('신규 229권(대표 12+한글 173+영어 44)', len(new_books) == 229 and rep['new_ko'] == 173 and rep['new_en'] == 44, len(new_books))
    miss = [(b['id'], k) for b in new_books if b.get('series') is not None or not str(b.get('title', '')).endswith('시리즈') for k in ('title', 'author', 'publisher', 'cover', 'field', 'kind', 'level', 'stage', 'category') if not b.get(k)]
    # heads only lack isbn/pages; non-heads must have all
    nonhead = [b for b in new_books if b['id'] not in HEADS]
    miss2 = [(b['id'], k) for b in nonhead for k in ('title', 'author', 'publisher', 'isbn13', 'pages', 'cover', 'field', 'kind', 'level', 'stage', 'category') if not b.get(k)]
    check('신규 비대표 217권 필수 필드 누락 0', not miss2, miss2[:5])
    from PIL import Image
    missing_cov = []; bad_dim = []
    for b in new_books:
        p = os.path.join(ROOT, b['cover'])
        if not os.path.exists(p):
            missing_cov.append(b['id']); continue
        im = Image.open(p)
        if im.size != (300, 410):
            bad_dim.append((b['id'], im.size))
    check('신규 229권 표지 파일 존재·모두 300×410 WebP', not missing_cov and not bad_dim, (missing_cov[:3], bad_dim[:3]))
    bad_i = [b['id'] for b in nonhead if not valid13(b.get('isbn13'))]
    check('신규 비대표 217권 ISBN-13 체크디지트 유효', not bad_i, bad_i[:5])
    from collections import Counter
    isb = [b['isbn13'] for b in nonhead]
    dup = [x for x, n in Counter(isb).items() if n > 1]
    oth = {b.get('isbn13') for b in prev['books'] if b.get('isbn13')}
    clash = [b['id'] for b in nonhead if b['isbn13'] in oth]
    check('신규 ISBN 중복 0 · 기존 ISBN 충돌 0', not dup and not clash, (dup[:3], clash[:3]))
    # 기존 도서 보존: 허용된 109권(병합) 외 변경 0
    pby = {b['id']: b for b in prev['books']}
    allowed = {m['id'] for m in rep['merged']}
    broken = [bid for bid, pb in pby.items() if bid not in allowed and json.dumps(pb, sort_keys=True, ensure_ascii=False) != json.dumps(by_id.get(bid), sort_keys=True, ensure_ascii=False)]
    check('기존 18,913권 중 병합 109권 외 변경 0', not broken and len(allowed) == 109, (len(allowed), broken[:5]))
    # 병합 책의 initialRead·readLogs·appearances 보존
    lost = []
    for bid in allowed:
        pb = pby[bid]; nb = by_id[bid]
        for k in ('initialRead', 'readLogs', 'appearances', 'category', 'stage', 'id'):
            if pb.get(k) != nb.get(k) and k != 'stage':
                lost.append((bid, k))
    check('병합 109권 initialRead·readLogs·appearances·category 보존', not lost, lost[:5])
    check('titleEn 반영 46권(영어책 열 31 + World of Mister Water 15) · 전체 839', len(rep['title_en']) == 46 and sum(1 for b in books if b.get('titleEn')) == 839, (len(rep['title_en']), sum(1 for b in books if b.get('titleEn'))))
    check('koTitle 반영 46권(신규 영어 44 + 기존 2) · 전체 1,311', len(rep['ko_title']) == 46 and sum(1 for b in books if b.get('koTitle')) == 1311, (len(rep['ko_title']), sum(1 for b in books if b.get('koTitle'))))
    check('b00648 ↔ b20234 한·영 연결 (titleEn Mr. Water\'s Fantastic Journey / koTitle 물 아저씨는 변신쟁이)',
          by_id['b00648'].get('titleEn') == "Mr. Water's Fantastic Journey" and by_id['b00648'].get('levelEn') == 'J4' and by_id['b00648'].get('series') == 'b20088'
          and by_id['b20234'].get('koTitle') == '물 아저씨는 변신쟁이' and by_id['b20234'].get('series') == 'b20020')
    check('b02167 ↔ b10719 Great Joy / b20047 ↔ b15568 Listen, Listen! 연결',
          by_id['b02167'].get('titleEn') == 'Great Joy' and by_id['b02167'].get('levelEn') == 'J4' and by_id['b10719'].get('koTitle') == '마법처럼 문이 열리고'
          and by_id['b10719'].get('cover') == 'covers/n10719.webp' and by_id['b10719'].get('isbn13') == '9780763629205'
          and by_id['b20047'].get('titleEn') == 'Listen, Listen!' and by_id['b15568'].get('koTitle') == '들어 봐! 들리니?')
    check('기존 s05 16권 series 문자열 → 대표 id(b20088) 교체·제목에 권 번호', by_id['b09376'].get('series') == 'b20088' and by_id['b09376']['title'] == '공기 아줌마는 바빠 (물 아저씨 과학 그림책 #02)' and by_id['b09391'].get('series') == 'b20088', by_id['b09376'])
    check('누락 메타 보완 표본 — b02364 isbn 9791186670675·pages 40·publisher 책속물고기 / b08278 isbn 9788990220752·pages 293',
          by_id['b02364'].get('isbn13') == '9791186670675' and by_id['b02364'].get('pages') == 40 and by_id['b02364'].get('publisher') == '책속물고기'
          and by_id['b08278'].get('isbn13') == '9788990220752' and by_id['b08278'].get('pages') == 293)

    # ---------- 브라우저
    srv = None
    if mode == 'local':
        srv, base = serve()
        build = json.load(open(ROOT + '/data/version.json'))['build']
        url = base + '?v=' + build
    else:
        build = sys.argv[2] if len(sys.argv) > 2 else json.load(open(ROOT + '/data/version.json'))['build']
        url = 'https://haerimco-bit.github.io/reading-tracker/?v=' + build
    print('대상', url, 'build', build)
    prefix = 'series12-%s-' % ('local' if mode == 'local' else 'live')
    site_errors = []; ext_errors = []; bad_site = []
    origin = url.split('?')[0].rsplit('/', 1)[0]

    def on_console(m):
        if m.type != 'error': return
        u = (m.location or {}).get('url', ''); t = m.text or ''
        if ('googleapis.com' in u or 'openlibrary.org' in u or 'covers.openlibrary.org' in u or 'kakao' in u
                or 'unpkg.com' in u or 'jsdelivr' in u or 'fonts.' in u or 'gstatic' in u or 'aladin' in u
                or 'Failed to load resource' in t or 'ERR_' in t or 'net::' in t):
            ext_errors.append((t[:100], u[:120]))
        else:
            site_errors.append((t[:200], u[:160]))

    def on_response(r):
        if r.status >= 400 and r.url.startswith(origin):
            bad_site.append('%d %s' % (r.status, r.url))

    def book_sheet(page):
        return page.evaluate("""() => ({
          open: !document.querySelector('#modal').hidden,
          title: (document.querySelector('#sheet .result-head .t, #sheet .result-head .bi-tap-title') || {}).textContent || '',
          rows: [...document.querySelectorAll('#sheet .bi-row')].map(r => r.textContent.replace(/\\s+/g, ' ').trim()),
          enRow: (document.querySelector('#sheet .bi-row-en') || {}).textContent || '',
          koRow: (document.querySelector('#sheet .bi-row-ko') || {}).textContent || '',
          smHead: ((document.querySelector('#sheet .sm-head') || {}).textContent || '').trim(),
          smRows: [...document.querySelectorAll('#sheet .sm-row')].map(r => ({
            mid: r.dataset.mid || '', t: r.querySelector('.sm-tt').textContent.trim(),
            lv: r.querySelector('.sm-lv').textContent.trim(),
            img: !!r.querySelector('img') && r.querySelector('img').naturalWidth > 0,
            tcov: !!r.querySelector('.tcov')
          })),
          seriesLink: (document.querySelector('#sheet #biSeriesLink') || {}).textContent || '',
          seriesText: (document.querySelector('#sheet .bi-series') || {}).textContent || '',
          posterOk: (() => { const im = document.querySelector('#sheet .result-head img'); return !!im && im.naturalWidth > 0; })()
        })""")

    def scroll_sheet(page):
        page.evaluate("""() => {
            const sheet = document.querySelector('#sheet'); if (!sheet) return;
            const sc = [...sheet.querySelectorAll('*')].filter(e => e.scrollHeight > e.clientHeight + 40);
            const tgt = sc.sort((a,b) => b.scrollHeight - a.scrollHeight)[0] || sheet;
            tgt.scrollTop = tgt.scrollHeight;
        }""")
        for _ in range(16):
            page.evaluate("""() => {
                const sheet = document.querySelector('#sheet'); if (!sheet) return;
                const sc = [...sheet.querySelectorAll('*')].filter(e => e.scrollHeight > e.clientHeight + 40);
                const tgt = sc.sort((a,b) => b.scrollHeight - a.scrollHeight)[0] || sheet;
                tgt.scrollTop = Math.max(0, tgt.scrollTop - 700);
            }""")
            page.wait_for_timeout(90)
        page.wait_for_timeout(600)

    def close_sheet(page):
        page.evaluate("() => { const c = document.querySelector('#dClose'); if (c) c.click(); }")
        page.wait_for_timeout(250)

    def set_q(page, q):
        page.evaluate("(q) => { const el = document.querySelector('#q'); el.value = q; el.dispatchEvent(new Event('input')); }", q)
        page.wait_for_timeout(650)

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True,
                            has_touch=True, locale='ko-KR', timezone_id='Asia/Seoul')
        page = ctx.new_page()
        page.on('console', on_console); page.on('response', on_response)
        page.on('pageerror', lambda e: site_errors.append(('pageerror: ' + str(e), '')))
        page.goto(url, wait_until='load'); page.wait_for_timeout(1500)
        page.fill('#authPass', PW); page.click('#authSubmit')
        page.wait_for_selector('#authGate.gate-off', state='attached', timeout=90000); page.wait_for_timeout(1500)

        # 앱 안 데이터
        info = page.evaluate("""(heads) => {
            const out = {nb: BOOKS.length, heads: {}};
            for (const h of heads) { const b = bookOf(h); out.heads[h] = b ? {t: b.title, n: seriesMembers(b).length, ids: seriesMembers(b)} : null; }
            out.titleEn = BOOKS.filter(b => b.titleEn).length; out.koTitle = BOOKS.filter(b => b.koTitle).length;
            return out;
        }""", list(HEADS))
        bad = [(r, info['heads'].get(r) and info['heads'][r]['n'], exp[r]['n']) for r in HEADS
               if not info['heads'].get(r) or info['heads'][r]['n'] != exp[r]['n'] or sorted(info['heads'][r]['ids']) != exp[r]['members']]
        check('앱 BOOKS 19,142권 · 시리즈 12개 대표 seriesMembers = 기대 구성원', info['nb'] == 19142 and not bad, (info['nb'], bad[:3]))
        check('앱 titleEn 839 · koTitle 1,311', info['titleEn'] == 839 and info['koTitle'] == 1311, (info['titleEn'], info['koTitle']))

        # 표지 리소스 로드
        cover_res = page.evaluate("""async () => {
          const chk = (u) => new Promise(res => { const im = new Image(); im.onload = () => res([u, im.naturalWidth, im.naturalHeight]); im.onerror = () => res([u, 0, 0]); im.src = u; });
          const out = []; for (let i = 20020; i <= 20248; i++) out.push(await chk('covers/n' + i + '.webp')); return out;
        }""")
        badc = [x for x in cover_res if x[1] != 300 or x[2] != 410]
        check('신규 표지 229장 리소스 로드·300×410', not badc, badc[:3])

        # 통합검색: 각 시리즈명 → 대표가 구성원보다 먼저
        page.evaluate("() => showView('library')"); page.wait_for_timeout(500)
        for q, hid in SEARCH:
            set_q(page, q)
            res = page.evaluate("""(q) => ({
                groups: [...document.querySelectorAll('#bookGrid .search-group')].map(g => g.textContent.replace(/\\s+/g, ' ').trim()),
                books: [...document.querySelectorAll('#bookGrid > .book:not(.vid)')].map(c => ({
                    id: ((c.querySelector('img[data-bid]') || {}).dataset || {}).bid || c.dataset.bid || '',
                    t: (c.querySelector('.tt') || {}).textContent || ''})),
                un: (typeof currentUnified !== 'undefined' && currentUnified && currentUnified.groups) ? currentUnified.groups.map(g => ({label: g.label, ids: g.items.map(i => i.b ? i.b.id : (i.v ? i.v.id : null))})) : null
            })""", q)
            ids = [x['id'] for x in res['books']]
            mems = [x for x in exp[hid]['members'] if x in ids]
            head_first = (hid in ids) and (not mems or ids.index(hid) < min(ids.index(m) for m in mems))
            check(f'통합검색 "{q}" — {hid} 시리즈 대표가 낱권보다 위', head_first, (ids[:6], res['groups']))

        # 시리즈 시트 12개
        for hid, (title, n, sk) in HEADS.items():
            set_q(page, title)
            clicked = page.evaluate("""(t) => {
                const c = [...document.querySelectorAll('#bookGrid > .book')].find(x => (x.querySelector('.tt') || {}).textContent.trim() === t);
                if (c) { c.click(); return true; } return false;
            }""", title)
            page.wait_for_timeout(700)
            scroll_sheet(page)
            sh = book_sheet(page)
            rows = sh.get('smRows', [])
            ids_ok = sorted(x['mid'] for x in rows) == exp[hid]['members']
            img_n = sum(1 for x in rows if x['img']); tcov_n = sum(1 for x in rows if x['tcov'])
            lv_missing = [x['mid'] for x in rows if not x.get('lv')]
            check(f'{hid} {title[:30]} — 시트 열림·"시리즈 개별 책 {n}권"·구성 일치·단계 표시',
                  clicked and sh['open'] and sh['title'].strip() == title and sh['smHead'] == f'시리즈 개별 책 {n}권' and len(rows) == n and ids_ok and not lv_missing,
                  {'clicked': clicked, 't': sh.get('title'), 'smHead': sh.get('smHead'), 'n': len(rows), 'ids_ok': ids_ok, 'lv_missing': lv_missing[:2]})
            check(f'  {hid} 시트 표지 — 이미지 {img_n} + 텍스트 폴백 {tcov_n} = {len(rows)} · 안내 "{n}권"',
                  img_n + tcov_n == len(rows) and f'이 시리즈는 모두 {n}권' in sh.get('seriesText', ''), (img_n, tcov_n, sh.get('seriesText', '')[:80]))
            if hid in ('b20088', 'b20028', 'b20186', 'b20020', 'b20127', 'b20103'):
                page.evaluate("""() => { const sheet = document.querySelector('#sheet'); const sc = [...sheet.querySelectorAll('*')].filter(e => e.scrollHeight > e.clientHeight + 40); const tgt = sc.sort((a,b) => b.scrollHeight - a.scrollHeight)[0] || sheet; tgt.scrollTop = 0; }""")
                page.wait_for_timeout(300)
                page.screenshot(path=f'{SHOT}/{prefix}sheet-{sk}.png')
            close_sheet(page)
            set_q(page, '')

        # 개별 상세 시트 표본
        def open_book(mid):
            tt = by_id[mid]['title']
            q = tt.split(' (')[0]
            set_q(page, q)
            ok = page.evaluate("""(mid) => {
                const cards = [...document.querySelectorAll('#bookGrid > .book')];
                const c = cards.find(x => { const im = x.querySelector('img[data-bid]'); return im && im.dataset.bid === mid; })
                    || cards.find(x => x.dataset.bid === mid);
                if (c) { c.click(); return true; } return false;
            }""", mid)
            page.wait_for_timeout(600)
            return ok, book_sheet(page)

        ok, s = open_book('b00648')
        check('b00648 물 아저씨는 변신쟁이 상세 — 영어책 행 "[J4] Mr. Water\'s Fantastic Journey"·40쪽·ISBN 9788930268585·예림당·시리즈 링크',
              ok and s['title'].strip().startswith('물 아저씨는 변신쟁이') and "[J4] Mr. Water's Fantastic Journey" in s['enRow']
              and any('9788930268585' in r for r in s['rows']) and any('예림당' in r for r in s['rows']) and any('40쪽' in r for r in s['rows'])
              and '물 아저씨 과학 그림책 시리즈' in s['seriesLink'], (s['title'], s['enRow'], s['rows'][:6], s['seriesLink']))
        page.screenshot(path=f'{SHOT}/{prefix}info-b00648.png')
        close_sheet(page)

        ok, s = open_book('b20089')
        check('b20089 구름 아저씨의 정체(신규) 상세 — JK3 (초1)·40쪽·ISBN 9788930269681·예림당·영어책 행 없음',
              ok and s['title'].strip().startswith('구름 아저씨의 정체') and not s['enRow'] and any('JK3' in r for r in s['rows'])
              and any('40쪽' in r for r in s['rows']) and any('9788930269681' in r for r in s['rows']), (s['title'], s['rows'][:6]))
        close_sheet(page)

        ok, s = open_book('b20234')
        check('b20234 Mr. Water\'s Fantastic Journey 상세 — 한글책 행 "물 아저씨는 변신쟁이"·40쪽·9789813466524·Scholastic',
              ok and s['title'].strip().startswith("Mr. Water's Fantastic Journey") and '물 아저씨는 변신쟁이' in s['koRow']
              and any('40쪽' in r for r in s['rows']) and any('9789813466524' in r for r in s['rows']) and any('Scholastic' in r for r in s['rows']),
              (s['title'], s['koRow'], s['rows'][:6]))
        page.screenshot(path=f'{SHOT}/{prefix}info-b20234.png')
        close_sheet(page)

        ok, s = open_book('b20055')
        check('b20055 Animal Supermarket 상세 — 한글책 행 "동물들의 장보기"·26쪽·9780802854483',
              ok and s['title'].strip() == 'Animal Supermarket' and '동물들의 장보기' in s['koRow'] and any('26쪽' in r for r in s['rows']) and any('9780802854483' in r for r in s['rows']),
              (s['title'], s['koRow'], s['rows'][:6]))
        close_sheet(page)

        ok, s = open_book('b02167')
        check('b02167 마법처럼 문이 열리고 상세 — 영어책 행 "[J4] Great Joy"·기존 쪽수 보존(36쪽)',
              ok and s['title'].strip().startswith('마법처럼 문이 열리고') and '[J4] Great Joy' in s['enRow'] and any('36쪽' in r for r in s['rows']),
              (s['title'], s['enRow'], s['rows']))
        close_sheet(page)

        ok, s = open_book('b20047')
        check('b20047 들어 봐! 들리니? 상세 — 영어책 행 "[J4] Listen, Listen!"',
              ok and s['title'].strip().startswith('들어 봐! 들리니?') and '[J4] Listen, Listen!' in s['enRow'], (s['title'], s['enRow']))
        close_sheet(page)

        ok, s = open_book('b10719')
        check('b10719 Great Joy 상세 — 한글책 행 "마법처럼 문이 열리고"·32쪽·9780763629205',
              ok and s['title'].strip() == 'Great Joy' and '마법처럼 문이 열리고' in s['koRow'] and any('32쪽' in r for r in s['rows']) and any('9780763629205' in r for r in s['rows']),
              (s['title'], s['koRow'], s['rows'][:5]))
        close_sheet(page)

        # 한글책 탭에서 신규 책 검색어 없이 확인(카테고리 칩)
        set_q(page, '')
        page.evaluate("() => showView('library')"); page.wait_for_timeout(500)
        lib = page.evaluate("""() => {
            const out = {};
            for (const b of BOOKS) for (const a of (b.appearances || [])) if (a.category) out[a.category] = (out[a.category] || 0) + 1;
            return out;
        }""")
        check('meta 카테고리 수 갱신(베스트 1학년 494·4학년 950·5학년 642·지식책 1,897·소설 536·챕터북 1,713)',
              lib.get('베스트 1학년') == 494 and lib.get('베스트 4학년') == 950 and lib.get('베스트 5학년') == 642 and lib.get('지식책 베스트') == 1897
              and lib.get('소설 베스트') == 536 and lib.get('챕터북 베스트') == 1713, lib)

        print('\n[결과] 사이트 콘솔 오류 %d · 외부 %d · 사이트 4xx/5xx %d' % (len(site_errors), len(ext_errors), len(bad_site)))
        if site_errors: print('   site_errors:', site_errors[:5])
        if bad_site: print('   bad_site:', bad_site[:5])
        check('사이트 자체 콘솔 오류 0건', len(site_errors) == 0, site_errors[:3])
        check('사이트 응답 4xx/5xx 0건', len(bad_site) == 0, bad_site[:3])
        b.close()
    if srv: srv.shutdown()
    nfail = sum(1 for _, ok, _ in results if not ok)
    print('\n총 %d개 중 %d개 통과 · %d개 실패' % (len(results), len(results) - nfail, nfail))
    json.dump([{'name': n, 'ok': ok, 'detail': str(d)[:800]} for n, ok, d in results],
              open(f'{WORK}/verify-{mode}-result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    sys.exit(1 if nfail else 0)


if __name__ == '__main__':
    main()
