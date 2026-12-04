#!/usr/bin/env python3
"""우리집책장 목록(한글책·영어책) + 영책 베스트(J1~J5)를 reading-tracker 도서 DB에 합칩니다.

소스
  booklist-reference/shelf/우리집책장 한글책 목록.xls
  booklist-reference/shelf/우리집책장 영어책 목록.xls      (둘 다 실제로는 xlsx 형식)
  booklist-reference/j1-5_eng_best_books.json

결과
  booklist-reference/my_bookshelf_korean.json / .csv
  booklist-reference/my_bookshelf_english.json / .csv
  reading-tracker/data/books.json / books.js  (기존 책은 중복 추가하지 않고 빈 필드만 보강)

사용
  python3 tools/merge_bookshelf.py --dry-run   # 통계만
  python3 tools/merge_bookshelf.py             # 파일 갱신
"""
import argparse
import collections
import csv
import io
import json
import os
import re
import sys

import openpyxl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))          # reading-tracker
WS = os.path.dirname(ROOT)                                                   # workspace
REF = os.path.join(WS, 'booklist-reference')
SHELF_DIR = os.path.join(REF, 'shelf')
BEST_JSON = os.path.join(REF, 'j1-5_eng_best_books.json')
BOOKS_JSON = os.path.join(ROOT, 'data', 'books.json')
BOOKS_JS = os.path.join(ROOT, 'data', 'books.js')

CAT_KO_SHELF = '우리집책장 한글책'
CAT_EN_SHELF = '우리집책장 영어책'
CAT_EN_BEST = '영책베스트 J1-J5'

STAGE_BY_LEVEL = {
    'JK1': '유아', 'JK2': '유치', 'JK3': '초1', 'JK4': '초2', 'JK5': '초3',
    'JK6': '초4', 'JK7': '초5', 'JK8': '초6', 'JK9': '중등', 'JK10': '중3이상',
    'J0': '유아', 'J1': '유아', 'J2': '유치', 'J3': '초1', 'J4': '초2', 'J5': '초3',
    'J6': '초4', 'J7': '초5', 'J8': '초6', 'J9': '중등', 'J10': '중고등',
}


def norm_title(t):
    t = (t or '').lower().replace('\xa0', ' ')
    t = re.sub(r'[\u2018\u2019\u201c\u201d]', "'", t)
    t = re.sub(r'[^0-9a-z가-힣]+', ' ', t)
    return re.sub(r'\s+', ' ', t).strip()


def strip_paren(t):
    """'제목 (시리즈 #12)' → '제목' (괄호가 제목 전체면 그대로)"""
    t = (t or '').strip()
    s = re.sub(r'\s*\([^()]*\)\s*$', '', t)
    return s if s.strip() else t


def norm_loose(t):
    return re.sub(r'\s+', '', (t or '').lower())


def pages_int(v):
    try:
        n = int(str(v).strip())
    except (TypeError, ValueError):
        return None
    return n if 4 <= n <= 3000 else None


def read_sheet(path):
    # 확장자는 .xls 지만 실제 내용은 xlsx(zip) — openpyxl 이 확장자로 거절하지 않도록 BytesIO 로 넘깁니다
    with open(path, 'rb') as f:
        wb = openpyxl.load_workbook(io.BytesIO(f.read()), data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    hdr = [str(h).strip() if h is not None else '' for h in rows[0]]
    out = []
    for r in rows[1:]:
        if not r or not r[2]:
            continue
        rec = dict(zip(hdr, r))
        rec = {k: ('' if v is None else str(v).strip()) for k, v in rec.items()}
        out.append(rec)
    return hdr, out


def shelf_records(path, source_name):
    hdr, rows = read_sheet(path)
    recs = []
    for i, r in enumerate(rows, 1):
        title = r.get('책제목', '')
        if not title:
            continue
        recs.append({
            'no': r.get('번호', ''),
            'level': r.get('단계', ''),
            'title': title,
            'series': r.get('시리즈', ''),
            'author': r.get('작가(글)', ''),
            'publisher': r.get('출판사', ''),
            'pages': pages_int(r.get('쪽수', '')),
            'pagesRaw': r.get('쪽수', ''),
            'audio': r.get('우리집에 오디오 있는 책', ''),
            'stage': STAGE_BY_LEVEL.get(r.get('단계', ''), ''),
            'sourceFile': source_name,
            'sourceRow': i,
        })
    return recs


def write_reference(recs, base, kind, source_note):
    payload = {
        'source': source_note,
        'kind': kind,
        'count': len(recs),
        'columns': ['번호', '단계', '책제목', '시리즈', '작가(글)', '출판사', '쪽수', '우리집에 오디오 있는 책'],
        'books': recs,
    }
    path = os.path.join(REF, base + '.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    csv_path = os.path.join(REF, base + '.csv')
    with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['번호', '단계', '학년', '책제목', '시리즈', '작가(글)', '출판사', '쪽수',
                    '우리집에 오디오 있는 책', '트래커 상태'])
        for r in recs:
            w.writerow([r['no'], r['level'], r['stage'], r['title'], r['series'], r['author'],
                        r['publisher'], r['pagesRaw'], r['audio'], r.get('trackerStatus', '')])
    return path, csv_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()

    data = json.load(open(BOOKS_JSON, encoding='utf-8'))
    books = data['books']

    ids = [int(m.group(1)) for b in books for m in [re.match(r'^b(\d+)$', b.get('id', ''))] if m]
    next_id = (max(ids) + 1) if ids else 1

    exact = collections.defaultdict(list)
    paren = collections.defaultdict(list)
    for b in books:
        exact[norm_title(b['title'])].append(b)
        paren[norm_title(strip_paren(b['title']))].append(b)

    seen_new = set()
    stats = collections.Counter()
    added_ko, added_en, added_best = [], [], []
    skipped_dups = []
    diff_level = []

    def find_match(rec, ignore_series=False):
        k1 = norm_title(rec['title'])
        k2 = norm_title(strip_paren(rec['title']))
        hits = exact.get(k1) or paren.get(k2) or []

        def series_conflict(h):
            if ignore_series:
                return False
            a, b = norm_loose(rec.get('series', '')), norm_loose(h.get('series', ''))
            return bool(a and b and a != b)

        same = [h for h in hits
                if ((not rec['level']) or (h.get('level') == rec['level'])) and not series_conflict(h)]
        return hits, same

    def add_appearance(h, category):
        apps = h.setdefault('appearances', [])
        if not any(a.get('category') == category for a in apps):
            apps.append({'category': category, 'stage': h.get('stage') or STAGE_BY_LEVEL.get(h.get('level'), ''), 'substage': ''})
            return True
        return False

    def make_book(rec, category):
        nonlocal next_id
        lv = rec['level']
        b = {'title': rec['title'], 'author': rec.get('author', '')}
        if rec.get('series'):
            b['series'] = rec['series']
        if rec.get('publisher'):
            b['publisher'] = rec['publisher']
        b.update({
            'category': category,
            'stage': rec.get('stage') or STAGE_BY_LEVEL.get(lv, ''),
            'substage': '',
            'level': lv,
            'field': '',
            'cover': None,
            'isbn13': rec.get('isbn13') or None,
        })
        if rec.get('pages'):
            b['pages'] = rec['pages']
        b['initialRead'] = {'eunwoo': False, 'jiu': False}
        b['appearances'] = [{'category': category, 'stage': b['stage'], 'substage': ''}]
        b['id'] = 'b%05d' % next_id
        next_id += 1
        return b

    def merge_list(recs, category, into, label, ignore_series=False):
        for rec in recs:
            hits, same = find_match(rec, ignore_series)
            if same:
                h = same[0]
                changed = []
                if not h.get('pages') and rec.get('pages'):
                    h['pages'] = rec['pages']; changed.append('pages')
                if not h.get('author') and rec.get('author'):
                    h['author'] = rec['author']; changed.append('author')
                if not h.get('isbn13') and rec.get('isbn13'):
                    h['isbn13'] = rec['isbn13']; changed.append('isbn13')
                if not h.get('level') and rec.get('level'):
                    h['level'] = rec['level']; changed.append('level')
                if add_appearance(h, category):
                    changed.append(category + ' 표시')
                rec['trackerStatus'] = ('기존 책 보강(' + ','.join(changed) + ')') if changed else '기존 책과 같음(추가 안 함)'
                stats['dup_' + label] += 1
                skipped_dups.append((label, rec['title'], rec['level'], h.get('title'), h.get('category')))
                continue
            if hits and not same:
                rec['trackerStatus'] = '같은 제목 다른 단계 책이 있음 → 새로 추가'
                diff_level.append((label, rec['title'], rec['level'], [(x.get('level'), x.get('category')) for x in hits]))
            key = (norm_title(rec['title']), norm_loose(rec.get('series', '')), rec['level'])
            if key in seen_new:
                rec['trackerStatus'] = rec.get('trackerStatus', '') or '같은 목록 안 중복(추가 안 함)'
                stats['dup_inlist_' + label] += 1
                continue
            seen_new.add(key)
            b = make_book(rec, category)
            books.append(b)
            exact[norm_title(b['title'])].append(b)
            paren[norm_title(strip_paren(b['title']))].append(b)
            rec['trackerStatus'] = rec.get('trackerStatus') or '새로 추가'
            into.append(b)
            stats['added_' + label] += 1

    print('기존 도서', len(books))
    ko = shelf_records(os.path.join(SHELF_DIR, '우리집책장 한글책 목록.xls'), '우리집책장 한글책 목록_20261204132303.xls')
    en = shelf_records(os.path.join(SHELF_DIR, '우리집책장 영어책 목록.xls'), '우리집책장 영어책 목록_20261204132250.xls')
    print('우리집책장 한글책', len(ko), '/ 영어책', len(en))

    merge_list(ko, CAT_KO_SHELF, added_ko, 'ko')
    merge_list(en, CAT_EN_SHELF, added_en, 'en')

    best = json.load(open(BEST_JSON, encoding='utf-8'))['books']
    best_recs = [{
        'no': '', 'level': b['level'], 'title': b['title'], 'series': b.get('series', ''),
        'author': '', 'publisher': '', 'pages': None, 'pagesRaw': '', 'audio': '',
        'stage': STAGE_BY_LEVEL.get(b['level'], ''), 'sourceFile': 'j1-5_eng_best_books.json',
        'sourceRow': i, 'occurrences': b.get('occurrences', 1),
    } for i, b in enumerate(best, 1)]
    merge_list(best_recs, CAT_EN_BEST, added_best, 'best', ignore_series=True)
    print('영책베스트 J1-5', len(best_recs))

    print('\n== 결과 ==')
    print('한글책 새로 추가', stats['added_ko'], '(기존과 같아 건너뜀', stats['dup_ko'], ', 목록 내 중복', stats['dup_inlist_ko'], ')')
    print('영어책 새로 추가', stats['added_en'], '(기존과 같아 건너뜀', stats['dup_en'], ', 목록 내 중복', stats['dup_inlist_en'], ')')
    print('영책베스트 새로 추가', stats['added_best'], '(기존과 같아 건너뜀', stats['dup_best'], ', 목록 내 중복', stats['dup_inlist_best'], ')')
    print('도서 총', len(books), '권')
    print('같은 제목·다른 단계로 새로 넣은 책', len(diff_level), '권')
    for d in diff_level[:10]:
        print('   ', d)

    if args.dry_run:
        print('\n(--dry-run: 파일 쓰지 않음)')
        return

    p1 = write_reference(ko, 'my_bookshelf_korean', '우리집책장 한글책', '읽은책+우리집책장.zip > 우리집책장 한글책 목록_20261204132303.xls')
    p2 = write_reference(en, 'my_bookshelf_english', '우리집책장 영어책', '읽은책+우리집책장.zip > 우리집책장 영어책 목록_20261204132250.xls')
    print('참고자료 저장', p1, p2, sep='\n  ')

    # 앱이 읽는 파일은 books.js — JSON과 동기화
    data['count'] = len(books)
    data['generated'] = '2026-12-04'
    cats = collections.Counter(b['category'] for b in books)
    data['categories'] = dict(cats)
    text = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    with open(BOOKS_JSON, 'w', encoding='utf-8') as f:
        f.write(text)
    with open(BOOKS_JS, 'w', encoding='utf-8') as f:
        f.write('window.__BOOKS = ' + text + ';\n')
    print('books.json / books.js 갱신 —', len(books), '권')
    print('카테고리별:', {k: cats[k] for k in (CAT_KO_SHELF, CAT_EN_SHELF, CAT_EN_BEST)})


if __name__ == '__main__':
    main()
