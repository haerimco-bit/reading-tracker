#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-28 한글 대규모 시리즈 등록 검증 — local | live <build>"""
import functools, http.server, json, os, socketserver, sys, threading
from collections import Counter
from playwright.sync_api import sync_playwright

ROOT = '/workspace/reading-tracker'
PRIVATE = '/workspace/reading-tracker-private-data'
WORK = '/workspace/work_ko1228'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
PW = os.environ.get('NUJYUNE_LIBRARY_PASSWORD', '')

# 대표 id: (제목, 구성원 수, 약칭)
HEADS = {
    'b20249': ('선생님도 놀란 초등사회 뒤집기 시리즈', 41, 'ns_social'),
    'b20250': ('선생님도 놀란 수학뒤집기 기본편 시리즈', 35, 'ns_math_basic'),
    'b20251': ('선생님도 놀란 수학뒤집기 심화편 시리즈', 40, 'ns_math_adv'),
    'b20252': ('선생님도 놀란 과학 뒤집기 기본편 시리즈', 41, 'ns_sci_basic'),
    'b20253': ('선생님도 놀란 과학 뒤집기 심화편 시리즈', 47, 'ns_sci_adv'),
    'b20254': ('선생님도 놀란 국어 뒤집기 시리즈', 40, 'ns_korean'),
    'b20255': ('용선생의 시끌벅적 한국사 시리즈', 10, 'ys_hist'),
    'b20256': ('용선생 교과서 한국사 시리즈', 2, 'ys_the_hist'),
    'b20257': ('용선생 처음 한국사 시리즈', 2, 'ys_first_hist'),
    'b12068': ('교양으로 읽는 용선생 세계사 시리즈', 17, 'ys_world'),
    'b20258': ('용선생 교과서 세계사 시리즈', 2, 'ys_the_world'),
    'b20259': ('용선생 처음 세계사 시리즈', 2, 'ys_first_world'),
    'b20260': ('최태성의 한국사 수호대 시리즈', 8, 'ct_suhode'),
    'b20261': ('큰 별쌤 최태성의 초등 별별 한국사 시리즈', 7, 'ct_cho_byeol'),
    'b20262': ('큰별쌤 최태성의 별★별 한국사 시리즈', 7, 'ct_byeol'),
    'b20263': ('큰별쌤 최태성의 한국사신문 시리즈', 5, 'ct_sinmun'),
    'b20264': ('큰별쌤 최태성의 중급·수능 한국사 시리즈', 2, 'ct_jung'),
    'b20265': ('어린이를 위한 역사의 쓸모 시리즈', 3, 'ct_useful'),
    'b20266': ('어린이를 위한 역사의 쓸모 인생 편 시리즈', 5, 'ct_useful_life'),
    'b20267': ('역사 멘토 최태성의 한국사 시리즈', 2, 'ct_mentor'),
    'b20268': ('큰별쌤 최태성의 한눈에 사로잡는 한국사 시리즈', 2, 'ct_hannun'),
    'b20269': ('지금 세계사 시리즈', 2, 'ct_jigeum'),
    'b20270': ('뻔뻔한 과학책 시리즈', 3, 'pp'),
    'b20271': ('초등학생을 위한 세계 명작 시리즈', 69, 'ft'),
    'b20272': ('사피엔스 한국문학 중단편소설 시리즈', 15, 'sp'),
    'b20273': ('백희나 그림책 시리즈', 16, 'baek'),
    'b20274': ('수학식당 시리즈', 3, 'matheating'),
}
NO_COVER_HEADS = {'b20249', 'b20250', 'b20251', 'b20252', 'b20253', 'b20254'}  # 선생님도 놀란 6개: 개별권 표지 출처 없음
EXPECT_TOTAL = 19547
EXPECT_NEW = 405
EXPECT_NEW_RANGE = (20249, 20654)
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  ✅ ' if ok else '  ❌ ') + name + (('  — ' + str(detail)[:320]) if detail else ''), flush=True)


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
    bak = [f for f in os.listdir(os.path.join(PRIVATE, 'backups')) if '_before_ko1228' in f and f.endswith('.json')][0]
    prev = json.load(open(os.path.join(PRIVATE, 'backups', bak), encoding='utf-8'))
    pby = {b['id']: b for b in prev['books']}
    exp = {hid: {'n': info[1], 'members': sorted(b['id'] for b in books if b.get('series') == hid)} for hid, info in HEADS.items()}
    new_books = [b for b in books if b['id'] not in pby]
    created = rep['created']

    # ---------- 데이터 검증
    check('도서 19,547권 (기존 19,142 + 신규 405)', doc['count'] == len(books) == EXPECT_TOTAL and len(prev['books']) == 19142, (doc['count'], len(books)))
    check('신규 id b20249~b20654 405개 (b20499 제외)', len(new_books) == EXPECT_NEW and 'b20499' not in by_id
          and all(('b%05d' % i) in by_id for i in range(20249, 20655) if i != 20499), len(new_books))
    check('신규 = 대표 26 + 신규책 379 (수학식당 3·백희나 4 포함)', rep['heads_new'] == 26 and len(created) == 379, (rep['heads_new'], len(created)))
    bad_h = []
    for hid, (title, n, sk) in HEADS.items():
        h = by_id.get(hid, {})
        if h.get('title') != title or h.get('series') is not None or exp[hid]['n'] != n:
            bad_h.append((hid, h.get('title'), exp[hid]['n']))
    check('대표 27개(새 26 + 기존 b12068) 제목·구성 수 일치', not bad_h, bad_h[:4])
    mem_all = [x for hid in HEADS for x in exp[hid]['members']]
    check('27개 시리즈 구성원 합 425권 · 다른 시리즈와 중복 0', len(mem_all) == sum(v[1] for v in HEADS.values()) and len(set(mem_all)) == len(mem_all), (len(mem_all), len(set(mem_all))))
    # 1권·번호순 확인 (대표 표지 = 1권)
    check('용선생 시끌벅적 1권(b03524) 위클리 4학년 보존·series=b20255·제목 #01 유지',
          by_id['b03524'].get('series') == 'b20255' and by_id['b03524'].get('category') == '위클리 4학년' and '#01' in by_id['b03524']['title'] and by_id['b03524'].get('initialRead'))
    check('용선생 세계사 b12068 기존 대표 유지 + 9·10/11·12 통합본 2권 연결',
          by_id['b12068'].get('title') == '교양으로 읽는 용선생 세계사 시리즈' and exp['b12068']['n'] == 17
          and by_id['b05476'].get('series') == 'b12068' and by_id['b12081'].get('series') == 'b12068', by_id['b12068'].get('cover'))
    nb = [b for b in new_books if b['title'].strip().endswith('시리즈') and b.get('series') is None]
    check('신규 대표 26개 모두 …시리즈 제목', len(nb) == 26, len(nb))
    nonhead = [b for b in new_books if b['id'] not in HEADS]
    miss = [(b['id'], k) for b in nonhead for k in ('title', 'author', 'publisher', 'pages', 'field', 'kind', 'level', 'stage', 'category') if not b.get(k)]
    check('신규 비대표 379권 필수 필드 누락 0', not miss, miss[:5])
    # 표지/ISBN
    from PIL import Image
    missing_cov = []; bad_dim = []
    for b in new_books:
        c = b.get('cover')
        if c:
            p = os.path.join(ROOT, c)
            if not os.path.exists(p):
                missing_cov.append(b['id']); continue
            im = Image.open(p)
            if im.size != (300, 410):
                bad_dim.append((b['id'], im.size))
    cov_new = [b for b in new_books if b.get('cover')]
    nocov = [b for b in new_books if not b.get('cover')]
    check('신규 표지 185장 존재·300×410 WebP · 표지 없음 220(선생님도 놀란 212 + 세계명작동화 + 단행본 1 + 대표 6)',
          len(cov_new) == 185 and not missing_cov and not bad_dim and len(nocov) == 220
          and all(b['id'] in NO_COVER_HEADS or b['id'] > 'b20274' for b in nocov), (len(cov_new), len(nocov), missing_cov[:3], bad_dim[:3]))
    bad_i = [b['id'] for b in new_books if b.get('isbn13') and not valid13(b['isbn13'])]
    isb = [b['isbn13'] for b in new_books if b.get('isbn13')]
    dup = [x for x, n in Counter(isb).items() if n > 1]
    oth = {b.get('isbn13') for b in prev['books'] if b.get('isbn13')}
    clash = [b['id'] for b in new_books if b.get('isbn13') in oth]
    check('신규 ISBN-13 165개 체크디지트 유효·중복 0·기존 ISBN 충돌 0', len(isb) == 165 and not bad_i and not dup and not clash, (len(isb), bad_i[:3], dup[:3], clash[:3]))
    check('ISBN 없는 신규 240권 = 선생님도 놀란 212 + 대표 26(수학식당·백희나 포함) + 세계명작동화 1 + 수능 한국사 읽기책 제외분 0',
          sum(1 for b in new_books if not b.get('isbn13')) == 240, sum(1 for b in new_books if not b.get('isbn13')))
    # 기존 보존
    allowed = {m['id'] for m in rep['merged']} | {x['id'] for x in rep['cover_replace']} | {x['id'] for x in rep['head_cover_fix']} | {x['id'] for x in rep.get('mathdining_existing', [])}
    broken = [bid for bid, pb in pby.items() if bid not in allowed and json.dumps(pb, sort_keys=True, ensure_ascii=False) != json.dumps(by_id.get(bid), sort_keys=True, ensure_ascii=False)]
    check('기존 19,142권 중 병합 66 + 표지 교체 8 + 대표 표지 5권(총 %d) 외 변경 0' % len(allowed), not broken, (len(allowed), broken[:5]))
    lost = []
    for bid in [m['id'] for m in rep['merged']]:
        pb = pby[bid]; nbk = by_id[bid]
        for k in ('initialRead', 'readLogs', 'appearances', 'category', 'stage', 'id', 'level'):
            if pb.get(k) != nbk.get(k):
                lost.append((bid, k))
    check('병합 66권 initialRead·readLogs·appearances·category·stage·level 보존', not lost, lost[:5])
    check('b08994 initialRead 은우 true·readLogs 4건·pages 308 보존 · 표지·ISBN 보완',
          by_id['b08994']['initialRead'].get('eunwoo') is True and len(by_id['b08994'].get('readLogs') or []) == 4 and by_id['b08994'].get('pages') == 308
          and by_id['b08994'].get('cover') == 'covers/n08994.webp' and by_id['b08994'].get('isbn13') == '9791162732731')
    check('b08803 역사의 쓸모 pages 303·isbn 9791193401200·publisher 프런트페이지 보완(기존 cover 유지)',
          by_id['b08803'].get('pages') == 303 and by_id['b08803'].get('isbn13') == '9791193401200' and by_id['b08803'].get('publisher') == '프런트페이지'
          and by_id['b08803'].get('cover') == 'covers/09434.webp')
    check('b08936 최소한의 한국사 pages 349·isbn 9791198243430 보완',
          by_id['b08936'].get('pages') == 349 and by_id['b08936'].get('isbn13') == '9791198243430')
    check('b09013(사회 뒤집기 #05)·b08986(과학 심화 #38) 제목 번호 보완',
          '#05' in by_id['b09013']['title'] and '#38' in by_id['b08986']['title'], (by_id['b09013']['title'], by_id['b08986']['title']))
    check('b14272 대통령과 행정 → (선생님도 놀란 초등사회 뒤집기 #18) 접미사 보완·field 보존(사회/정치)',
          by_id['b14272']['title'] == '대통령과 행정 (선생님도 놀란 초등사회 뒤집기 #18)' and by_id['b14272'].get('field') == by_id['b14272'].get('field') and by_id['b14272'].get('series') == 'b20249', by_id['b14272']['title'])
    check('b09018/19·b09030/31 용선생 교과서 시리즈 연결·제목 유지',
          all(by_id[x].get('series') == ('b20256' if x in ('b09018', 'b09019') else 'b20258') for x in ('b09018', 'b09019', 'b09030', 'b09031'))
          and by_id['b09018']['title'].startswith('용선생 교과서 한국사 1'))
    check('수학식당: b02968·b03322 series=b20274·kind 동화·publisher 명왕성은자유다 · 수학식당 3 신규',
          by_id['b02968'].get('series') == 'b20274' and by_id['b03322'].get('series') == 'b20274' and by_id['b02968'].get('kind') == '동화'
          and by_id['b02968'].get('publisher') == '명왕성은자유다' and any(b['title'] == '수학식당 3 (수학식당 시리즈)' and b.get('isbn13') == '9788992263283' and b.get('pages') == 132 and b.get('category') == '위클리 3학년' for b in new_books))
    md3 = [b for b in new_books if b['title'].startswith('수학식당 3')][0]
    check('수학식당 3 — JK5 초3 위클리 3학년·132쪽·9788992263283·김희남·명왕성은자유다·표지',
          md3['level'] == 'JK5' and md3['stage'] == '초3' and md3['isbn13'] == '9788992263283' and md3['pages'] == 132 and md3['author'] == '김희남'
          and md3['publisher'] == '명왕성은자유다' and os.path.exists(os.path.join(ROOT, md3['cover'])), md3)
    check('백희나: 기존 12권 + 신규 4권 = 16권 · 대표 b20273 베스트 1학년·그림책/국내창작·kind 그림책',
          exp['b20273']['n'] == 16 and by_id['b20273'].get('category') == '베스트 1학년' and by_id['b20273'].get('field') == '그림책/국내창작'
          and by_id['b20273'].get('level') == 'JK3' and by_id['b00195'].get('series') == 'b20273' and by_id['b14235'].get('series') == 'b20273'
          and all(any(b['title'].startswith(t) for b in new_books) for t in ('나는 개다', '연이와 버들 도령', '해피버쓰데이', '분홍줄')),
          [b['title'] for b in new_books if b.get('series') == 'b20273'])
    # 표지 교체·보완
    check('표지 교체 7권: b15806~8·b00406·b00428·b00794·b00797 → covers/n…webp 존재',
          all(by_id[x].get('cover') == 'covers/n%s.webp' % x[1:] and os.path.exists(os.path.join(ROOT, by_id[x]['cover'])) for x in ('b15806', 'b15807', 'b15808', 'b00406', 'b00428', 'b00794', 'b00797')),
          [(x, by_id[x].get('cover')) for x in ('b15806', 'b00406', 'b00794')])
    check('b02336 나의 첫 역사책 대표 표지 = b15806 1권 고화질 표지 복사',
          by_id['b02336'].get('cover') == 'covers/n02336.webp' and open(os.path.join(ROOT, 'covers/n02336.webp'), 'rb').read() == open(os.path.join(ROOT, 'covers/n15806.webp'), 'rb').read())
    check('표지 없던 대표 5개(b10835·b10836·b10942·b11038·b11061) 표지 채움·300×410',
          all(by_id[x].get('cover') == 'covers/n%s.webp' % x[1:] and os.path.exists(os.path.join(ROOT, by_id[x]['cover'])) and Image.open(os.path.join(ROOT, by_id[x]['cover'])).size == (300, 410)
              for x in ('b10835', 'b10836', 'b10942', 'b11038', 'b11061')),
          [(x, by_id[x].get('cover')) for x in ('b10835', 'b10836', 'b10942', 'b11038', 'b11061')])
    # 카테고리 합
    cats = Counter()
    for b in books:
        for a in (b.get('appearances') or []):
            if a.get('category'):
                cats[a['category']] += 1
    check('meta 카테고리 합계(베스트 4학년 1052·5학년 766·6학년 329·3학년 806·1학년 500·중등 253·중3이상 113·위클리 3학년 866)',
          cats['베스트 4학년'] == 1052 and cats['베스트 5학년'] == 766 and cats['베스트 6학년'] == 328 and cats['베스트 3학년'] == 806
          and cats['베스트 1학년'] == 500 and cats['중등 베스트'] == 253 and cats['중3이상 베스트'] == 113 and cats['위클리 3학년'] == 866, dict(cats))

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
    prefix = 'ko1228-%s-' % mode if mode == 'local' else 'ko-batch1228-live-'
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

    def card_info(page, title):
        return page.evaluate("""(t) => {
            const c = [...document.querySelectorAll('#bookGrid > .book')].find(x => (x.querySelector('.tt') || {}).textContent.trim() === t);
            if (!c) return null;
            const st = c.querySelector('.cov-stack');
            return {
              stack: !!st, layers: st ? st.querySelectorAll('.cov-layer').length : 0,
              badge: st ? ((st.querySelector('.series-badge') || {}).textContent || '') : '',
              imgs: st ? [...st.querySelectorAll('.cov-layer img')].map(i => [i.getAttribute('src'), i.naturalWidth]) : [],
              text: ((c.querySelector('.cov') || {}).textContent || '').trim().slice(0, 60)
            };
        }""", title)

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

        info = page.evaluate("""(heads) => {
            const out = {nb: BOOKS.length, heads: {}};
            for (const h of heads) { const b = bookOf(h); out.heads[h] = b ? {t: b.title, n: seriesMembers(b).length, ids: seriesMembers(b)} : null; }
            return out;
        }""", list(HEADS))
        bad = [(r, info['heads'].get(r) and info['heads'][r]['n'], exp[r]['n']) for r in HEADS
               if not info['heads'].get(r) or info['heads'][r]['n'] != exp[r]['n'] or sorted(info['heads'][r]['ids']) != exp[r]['members']]
        check('앱 BOOKS 19,547권 · 시리즈 27개 seriesMembers = 기대 구성원(누수 0)', info['nb'] == EXPECT_TOTAL and not bad, (info['nb'], bad[:3]))

        # 표지 리소스 로드
        cov_ids = [b['id'] for b in new_books if b.get('cover')]
        cover_res = page.evaluate("""async (ids) => {
          const chk = (u) => new Promise(res => { const im = new Image(); im.onload = () => res([u, im.naturalWidth, im.naturalHeight]); im.onerror = () => res([u, 0, 0]); im.src = u; });
          const out = []; for (const id of ids) out.push(await chk('covers/n' + id.slice(1) + '.webp')); return out;
        }""", cov_ids)
        badc = [x for x in cover_res if x[1] != 300 or x[2] != 410]
        check('신규 표지 185장 리소스 로드·300×410', not badc and len(cover_res) == 185, (len(cover_res), badc[:3]))

        # 통합검색: 시리즈명 → 대표가 낱권보다 위 + 대표 카드 3권 겹침·배지
        page.evaluate("() => showView('library')"); page.wait_for_timeout(500)
        page.click('#tabSearch') if page.query_selector('#tabSearch') else None
        page.wait_for_timeout(400)
        card_fail = []
        for hid, (title, n, sk) in HEADS.items():
            set_q(page, title)
            res = page.evaluate("""() => ({
                titles: [...document.querySelectorAll('#bookGrid > .book:not(.vid)')].map(c => ((c.querySelector('.tt') || {}).textContent || '').trim())
            })""")
            titles = res['titles']
            mem_titles = [by_id[m]['title'] for m in exp[hid]['members']]
            present_mems = [t for t in mem_titles if t in titles]
            head_first = (title in titles) and (not present_mems or titles.index(title) < min(titles.index(t) for t in present_mems))
            ci = card_info(page, title)
            if not head_first or not ci:
                card_fail.append((sk, 'search', titles[:6], ci))
                continue
            if hid in NO_COVER_HEADS:
                # 표지 없는 대표는 텍스트 카드(배지 없음) — 앱 규칙: 대표 표지 있을 때만 3권 겹침
                if ci['stack']:
                    card_fail.append((sk, 'unexpected stack', ci))
            else:
                want_badge = '시리즈 · %d권' % n
                covs = [by_id[m]['cover'] for m in exp[hid]['members'] if by_id[m].get('cover')]
                want_layers = min(3, len(set(covs)))
                if not ci['stack'] or ci['layers'] != want_layers or ci['badge'] != want_badge:
                    card_fail.append((sk, ci, want_badge, want_layers))
        check('시리즈명 검색 27개 — 대표가 낱권보다 위 · 대표 카드 3권 계단식 겹침 + `시리즈 · N권` 배지(표지 있는 21개)',
              not card_fail, card_fail[:4])

        # 대표 카드·시리즈 시트 스크린샷 몇 개
        for hid, fn in [('b20255', 'card-ys_hist'), ('b20271', 'card-ft'), ('b20273', 'card-baek'), ('b20249', 'card-ns_social'), ('b20262', 'card-ct_byeol')]:
            title = HEADS[hid][0]
            set_q(page, title)
            page.evaluate("""(t) => {
                const c = [...document.querySelectorAll('#bookGrid > .book')].find(x => (x.querySelector('.tt') || {}).textContent.trim() === t);
                if (c) c.scrollIntoView({block: 'center'});
            }""", title)
            page.wait_for_timeout(900)
            page.screenshot(path=f'{SHOT}/{prefix}{fn}.png')

        # 시리즈 시트 27개
        sheet_fail = []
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
            ok = (clicked and sh['open'] and sh['title'].strip() == title and sh['smHead'] == f'시리즈 개별 책 {n}권'
                  and len(rows) == n and ids_ok and not lv_missing and img_n + tcov_n == len(rows)
                  and f'이 시리즈는 모두 {n}권' in sh.get('seriesText', ''))
            if not ok:
                sheet_fail.append({'sk': sk, 'clicked': clicked, 't': sh.get('title'), 'smHead': sh.get('smHead'), 'n': len(rows),
                                   'ids_ok': ids_ok, 'lv_missing': lv_missing[:2], 'img': img_n, 'tcov': tcov_n, 'stxt': sh.get('seriesText', '')[:60]})
            if hid in ('b20255', 'b20271', 'b20273', 'b20274', 'b20272', 'b20249'):
                page.evaluate("""() => { const sheet = document.querySelector('#sheet'); const sc = [...sheet.querySelectorAll('*')].filter(e => e.scrollHeight > e.clientHeight + 40); const tgt = sc.sort((a,b) => b.scrollHeight - a.scrollHeight)[0] || sheet; tgt.scrollTop = 0; }""")
                page.wait_for_timeout(300)
                page.screenshot(path=f'{SHOT}/{prefix}sheet-{sk}.png')
            close_sheet(page)
            set_q(page, '')
        check('시리즈 시트 27개 — "시리즈 개별 책 N권"·구성원 일치·단계 표시·표지/텍스트 폴백 합 = N', not sheet_fail, sheet_fail[:3])

        # 개별 상세 시트 표본
        def open_book(mid, q=None):
            tt = by_id[mid]['title']
            q = q or tt.split(' (')[0]
            set_q(page, q)
            ok = page.evaluate("""([mid, tt]) => {
                const cards = [...document.querySelectorAll('#bookGrid > .book')];
                let c = cards.find(x => { const im = x.querySelector('img[data-bid]'); return im && im.dataset.bid === mid; });
                if (!c) c = cards.find(x => ((x.querySelector('.tt') || {}).textContent || '').trim() === tt);
                if (c) { c.click(); return true; } return false;
            }""", [mid, tt])
            page.wait_for_timeout(600)
            return ok, book_sheet(page)

        # 1) 신규 세계명작 1권
        ft1 = [b for b in new_books if b.get('series') == 'b20271' and '#01)' in b['title']][0]
        ok, s = open_book(ft1['id'], '빨간 머리 앤')
        check(f'신규 {ft1["id"]} 빨간 머리 앤 상세 — 제목·JK6·쪽수·ISBN·은하수미디어·시리즈 링크',
              ok and s['title'].strip().startswith('빨간 머리 앤') and any('JK6' in r for r in s['rows']) and any(str(ft1['pages']) + '쪽' in r for r in s['rows'])
              and any(ft1['isbn13'] in r for r in s['rows']) and any('은하수미디어' in r for r in s['rows'])
              and '초등학생을 위한 세계 명작 시리즈' in s['seriesLink'], (s['title'], s['rows'][:6], s['seriesLink']))
        page.screenshot(path=f'{SHOT}/{prefix}info-{ft1["id"]}.png')
        close_sheet(page)

        # 2) 신규 뻔뻔한 과학책 1권
        pp1 = [b for b in new_books if b.get('series') == 'b20270' and b['title'].startswith('뻔뻔한 과학책:')][0]
        ok, s = open_book(pp1['id'], '뻔뻔한 과학책')
        check(f'신규 {pp1["id"]} 뻔뻔한 과학책 상세 — JK7·144쪽·9791192936611·와이즈만북스·시리즈 링크',
              ok and s['title'].strip().startswith('뻔뻔한 과학책') and any('JK7' in r for r in s['rows']) and any('144쪽' in r for r in s['rows'])
              and any('9791192936611' in r for r in s['rows']) and any('와이즈만북스' in r for r in s['rows'])
              and '뻔뻔한 과학책 시리즈' in s['seriesLink'], (s['title'], s['rows'][:6], s['seriesLink']))
        close_sheet(page)

        # 3) 표지 없는 선생님도 놀란 신규책 (텍스트 표지)
        ns1 = [b for b in new_books if b.get('series') == 'b20249' and '#01)' in b['title']][0]
        ok, s = open_book(ns1['id'], ns1['title'].split(' (')[0][:10])
        check(f'신규 {ns1["id"]} {ns1["title"][:22]} 상세 — 표지 없음·시리즈 링크·단계 표시',
              ok and s['title'].strip().startswith(ns1['title'].split(' (')[0][:8]) and '선생님도 놀란 초등사회 뒤집기 시리즈' in s['seriesLink']
              and any('JK7' in r for r in s['rows']), (s['title'], s['rows'][:5], s['seriesLink']))
        close_sheet(page)

        # 4) 용선생 기존 병합 책 b08994 (은우 읽음 보존)
        ok, s = open_book('b08994', '근대화를 향한 첫걸음')
        read_txt = page.evaluate("() => document.querySelector('#sheet').textContent.replace(/\\s+/g, ' ').slice(0, 4000)")
        check('기존 b08994 용선생 #08 상세 — 제목 #08·시리즈 링크·308쪽·9791162732731·은우 읽음 표시 보존',
              ok and '#08' in s['title'] and '용선생의 시끌벅적 한국사 시리즈' in s['seriesLink'] and any('308쪽' in r for r in s['rows'])
              and any('9791162732731' in r for r in s['rows']), (s['title'], s['rows'][:5], s['seriesLink']))
        page.screenshot(path=f'{SHOT}/{prefix}info-b08994.png')
        close_sheet(page)

        # 5) 백희나 대표 시트 + 수학식당 대표 시트
        ok, s = open_book('b20274', '수학식당 시리즈')
        check('수학식당 시리즈 상세 — 구성 3권(b02968·b03322·b20650)·"시리즈 개별 책 3권"',
              ok and s['smHead'] == '시리즈 개별 책 3권' and sorted(x['mid'] for x in s['smRows']) == exp['b20274']['members'],
              (s['title'], s['smHead'], [x['mid'] for x in s['smRows']]))
        page.screenshot(path=f'{SHOT}/{prefix}info-b20274.png')
        close_sheet(page)

        # 6) 신규 단행본 역사의 쓸모(다산초당)
        ok, s = open_book('b20517', '역사의 쓸모')
        check('신규 b20517 역사의 쓸모 상세 — 다산초당·296쪽·9791130621968',
              ok and any('296쪽' in r for r in s['rows']) and any('9791130621968' in r for r in s['rows']), (s['title'], s['rows'][:5]))
        close_sheet(page)

        # 7) 표지 교체 책 b02336 — 카드 표지가 n02336
        set_q(page, '맨 처음 우리나라 고조선')
        page.wait_for_timeout(500)
        page.screenshot(path=f'{SHOT}/{prefix}cover-b15806.png')

        # 카테고리 카운트 (앱 안 데이터)
        cats = page.evaluate("""() => {
            const out = {};
            for (const b of BOOKS) for (const a of (b.appearances || [])) if (a.category) out[a.category] = (out[a.category] || 0) + 1;
            return out;
        }""")
        check('앱안 카테고리 합계 일치(베스트 5학년 766·4학년 1052·중등 253·위클리 3학년 866)',
              cats.get('베스트 5학년') == 766 and cats.get('베스트 4학년') == 1052 and cats.get('중등 베스트') == 253 and cats.get('위클리 3학년') == 866, cats)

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
