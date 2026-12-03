#!/usr/bin/env python3
"""data/books.json 의 ISBN이 있는 책들에 전체 쪽수(pages)를 채워 넣습니다.

소스 (ISBN 완전 일치만 인정):
  1) Open Library  https://openlibrary.org/isbn/{isbn}.json  -> number_of_pages
  2) Google Books  https://www.googleapis.com/books/v1/volumes?q=isbn:{isbn}  -> pageCount
     (익명 쿼터가 막히면 429가 계속 나므로 3회 연속 429면 이 실행에서는 건너뜁니다)
  3) 알라딘        검색 결과(ss_book_box) -> 상품 페이지 기본정보의 "NN쪽" + "ISBN : ..."
     국내서·외서 모두 조회되며, 상품 페이지에 찍힌 ISBN이 요청한 ISBN과 같을 때만 사용합니다.

사용:
    python3 tools/fill_pages.py            # 조회 후 books.json / books.js 갱신
    python3 tools/fill_pages.py --lookup   # 조회만 (파일 갱신 없음)
    python3 tools/fill_pages.py --retry-missing   # 이전에 못 찾은 ISBN도 다시 조회

조회 결과는 data/pages_cache.json 에 쌓여서, 중간에 멈춰도 다시 실행하면 이어서 합니다.
"""
import argparse
import gzip
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOKS_JSON = os.path.join(ROOT, 'data', 'books.json')
BOOKS_JS = os.path.join(ROOT, 'data', 'books.js')
CACHE_JSON = os.path.join(ROOT, 'data', 'pages_cache.json')

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/124.0 Safari/537.36')
MIN_PAGES, MAX_PAGES = 4, 3000

google_blocked = False


def http_get(url, timeout=20):
    req = urllib.request.Request(url, headers={
        'User-Agent': UA,
        'Accept-Language': 'ko-KR,ko;q=0.9,en;q=0.8',
    })
    r = urllib.request.urlopen(req, timeout=timeout)
    raw = r.read()
    if r.headers.get('Content-Encoding') == 'gzip':
        raw = gzip.decompress(raw)
    return raw.decode('utf-8', 'replace')


def valid(n):
    try:
        n = int(n)
    except (TypeError, ValueError):
        return 0
    return n if MIN_PAGES <= n <= MAX_PAGES else 0


# ---------- 소스별 조회 ----------

def from_openlibrary(isbn):
    try:
        j = json.loads(http_get('https://openlibrary.org/isbn/%s.json' % isbn))
    except urllib.error.HTTPError as e:
        if e.code in (404, 400):
            return 0, 'not found'
        return 0, 'http %d' % e.code
    except Exception as e:
        return 0, 'err %s' % type(e).__name__
    n = valid(j.get('number_of_pages'))
    return (n, 'Open Library') if n else (0, 'no pages')


def from_google(isbn):
    global google_blocked
    if google_blocked:
        return 0, 'skipped (429)'
    try:
        j = json.loads(http_get('https://www.googleapis.com/books/v1/volumes?q=isbn:%s' % isbn))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            google_blocked = True
            return 0, '429'
        return 0, 'http %d' % e.code
    except Exception as e:
        return 0, 'err %s' % type(e).__name__
    for it in (j.get('items') or [])[:5]:
        v = it.get('volumeInfo') or {}
        ids = {str(x.get('identifier', '')).replace('-', '') for x in (v.get('industryIdentifiers') or [])}
        n = valid(v.get('pageCount'))
        if n and (not ids or isbn in ids):
            return n, 'Google Books'
    return 0, 'no pages'


def _aladin_item_pages(item_id, isbn):
    """상품 페이지 기본정보에서 쪽수와 ISBN을 읽는다. ISBN이 다르면 0."""
    t = http_get('https://www.aladin.co.kr/shop/wproduct.aspx?ItemId=%s' % item_id)
    m = re.search(r'<div class="conts_info_list1">(.*?)</div>', t, re.S)
    if not m:
        return 0, 'no info block'
    return _aladin_item_pages_from_block(m.group(1), isbn)


def _aladin_item_pages_from_block(html, isbn):
    cells = [re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', c)).strip()
             for c in re.findall(r'<li[^>]*>(.*?)</li>', html, re.S)]
    page_isbn = ''
    pages = 0
    for c in cells:
        mm = re.match(r'ISBN\s*:?\s*([0-9Xx\-]+)', c)
        if mm:
            page_isbn = re.sub(r'[^0-9Xx]', '', mm.group(1))
            continue
        mm = re.match(r'^(\d+)\s*쪽$', c)
        if mm:
            pages = valid(mm.group(1))
    if page_isbn and page_isbn != isbn:
        return 0, 'isbn mismatch (%s)' % page_isbn
    if not page_isbn:
        return 0, 'no isbn on page'
    if not pages:
        return 0, 'no page count'
    return pages, '알라딘'


def from_aladin(isbn):
    # 알라딘 ISBN 직링크 (있으면 상품 페이지로 바로 연결된다)
    try:
        t = http_get('https://www.aladin.co.kr/shop/wproduct.aspx?ISBN=%s' % isbn)
        m = re.search(r'<div class="conts_info_list1">(.*?)</div>', t, re.S)
        if m and isbn in re.sub(r'<[^>]+>', ' ', m.group(1)):
            n, why = _aladin_item_pages_from_block(m.group(1), isbn)
            if n:
                return n, '알라딘'
    except Exception:
        pass
    try:
        t = http_get('https://www.aladin.co.kr/search/wsearchresult.aspx'
                     '?SearchTarget=All&SearchWord=%s' % isbn)
    except Exception as e:
        return 0, 'search err %s' % type(e).__name__
    ids = re.findall(r'class="ss_book_box" itemId="(\d+)"', t)
    if not ids:
        return 0, 'no search result'
    last = 'no match'
    for item_id in dict.fromkeys(ids[:3]):
        try:
            n, why = _aladin_item_pages(item_id, isbn)
        except Exception as e:
            n, why = 0, 'item err %s' % type(e).__name__
        if n:
            return n, '알라딘'
        last = why
    return 0, last


def clean_title(title):
    """'비밀 파티 (네버랜드 세계의 걸작 그림책 #200)' -> '비밀 파티'"""
    t = re.sub(r'\s*[\(\[].*$', '', title or '').strip()
    return re.sub(r'\s+', ' ', t)


def from_aladin_title(title, author, isbn):
    """ISBN 검색으로 안 잡히는 책은 제목으로 찾아 상품 페이지의 ISBN을 대조한다."""
    base = clean_title(title)
    queries = ['%s %s' % (base, (author or '').split(',')[0].strip()), base]
    seen = []
    for q in queries:
        if not q.strip() or q in seen:
            continue
        seen.append(q)
        try:
            t = http_get('https://www.aladin.co.kr/search/wsearchresult.aspx'
                         '?SearchTarget=All&SearchWord=%s' % urllib.parse.quote(q))
        except Exception:
            continue
        ids = re.findall(r'class="ss_book_box" itemId="(\d+)"', t)
        for item_id in list(dict.fromkeys(ids))[:10]:
            try:
                n, _ = _aladin_item_pages(item_id, isbn)
            except Exception:
                continue
            if n:
                return n, '알라딘(제목검색)'
        time.sleep(0.2)
    return 0, 'no title match'


def lookup(isbn, title='', author=''):
    steps = [('Open Library', lambda: from_openlibrary(isbn)),
             ('Google Books', lambda: from_google(isbn)),
             ('알라딘', lambda: from_aladin(isbn)),
             ('알라딘(제목검색)', lambda: from_aladin_title(title, author, isbn))]
    notes = []
    for name, fn in steps:
        try:
            n, why = fn()
        except Exception as e:
            n, why = 0, 'err %s' % type(e).__name__
        if n:
            return n, name, '; '.join(notes + ['%s: %d' % (name, n)])
        notes.append('%s: %s' % (name, why))
        time.sleep(0.2)
    return 0, None, '; '.join(notes)


# ---------- 파일 갱신 ----------

def save_books(data, filled):
    books = data['books']
    for i, b in enumerate(books):
        n = filled.get(b.get('isbn13'))
        if n and not b.get('pages'):
            b['pages'] = n
        if 'pages' in b:  # isbn13 바로 뒤에 오도록 순서 정리
            ordered = {}
            for k, v in b.items():
                if k == 'pages':
                    continue
                ordered[k] = v
                if k == 'isbn13':
                    ordered['pages'] = b['pages']
            books[i] = ordered
    text = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    with open(BOOKS_JSON, 'w', encoding='utf-8') as f:
        f.write(text)
    with open(BOOKS_JS, 'w', encoding='utf-8') as f:
        f.write('window.__BOOKS = ' + text + ';\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--lookup', action='store_true', help='조회만 하고 파일은 쓰지 않음')
    ap.add_argument('--retry-missing', action='store_true', help='이전에 못 찾은 ISBN도 다시 조회')
    ap.add_argument('--limit', type=int, default=0, help='이번 실행에서 조회할 최대 권수')
    args = ap.parse_args()

    data = json.load(open(BOOKS_JSON, encoding='utf-8'))
    cache = {}
    if os.path.exists(CACHE_JSON):
        cache = json.load(open(CACHE_JSON, encoding='utf-8'))

    targets = []
    for b in data['books']:
        isbn = re.sub(r'[^0-9Xx]', '', b.get('isbn13') or '')
        if len(isbn) != 13 or not isbn.startswith('97'):
            continue
        if b.get('pages'):
            continue
        c = cache.get(isbn)
        if c and (c.get('pages') or not args.retry_missing):
            continue
        targets.append((b, isbn))

    # 국내 ISBN(9788/9789/9791/9798…)을 먼저 조회한다 (제목검색 보조 소스가 잘 맞는 쪽)
    targets.sort(key=lambda t: (not t[1].startswith(('9788', '9789', '9791', '9798')), t[1]))

    total_isbn = sum(1 for b in data['books'] if (b.get('isbn13') or '').strip())
    print('ISBN 있는 책 %d권 / 이번에 조회할 %d권 (캐시 %d건)' % (total_isbn, len(targets), len(cache)))
    if args.limit:
        targets = targets[:args.limit]

    todo = len(targets)
    for i, (b, isbn) in enumerate(targets, 1):
        n, src, note = lookup(isbn, b.get('title', ''), b.get('author', ''))
        cache[isbn] = {'pages': n or None, 'source': src, 'note': note,
                       'title': b['title'], 'checked': time.strftime('%Y-%m-%d')}
        print('[%d/%d] %s %s -> %s (%s)' % (i, todo, isbn, b['title'][:28],
                                            (str(n) + '쪽') if n else '못 찾음', note))
        if i % 10 == 0:
            json.dump(cache, open(CACHE_JSON, 'w', encoding='utf-8'),
                      ensure_ascii=False, indent=1)

    json.dump(cache, open(CACHE_JSON, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    filled = {k: v['pages'] for k, v in cache.items() if v.get('pages')}
    print('찾은 ISBN %d건' % len(filled))
    if not args.lookup:
        save_books(data, filled)
        print('books.json / books.js 갱신 완료')


if __name__ == '__main__':
    main()
