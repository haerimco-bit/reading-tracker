
/* 표지 파일 캐시 버스팅 — bump_cache.py 가 빌드 번호(COVER_VER)를 함께 올린다.
   우리 사이트의 상대 경로 표지(covers/·covers_video/·covers_math/)에만 ?v= 를 붙이고,
   data: URL 과 외부 URL(Open Library·Google Books 등)은 그대로 둔다. */
const COVER_VER = '202701022030';
function coverUrl(u) {
  if (!u) return u;
  const s = String(u);
  if (s.startsWith('data:') || /^(https?:)?\/\//i.test(s)) return s;
  return s + (s.includes('?') ? '&' : '?') + 'v=' + COVER_VER;
}

function videoCoverImg(v) {
  if (v && v.cover) {
    return `<img src="${esc(coverUrl(v.cover))}" alt="${esc(v.title)}" loading="lazy">`;
  }
  return `<div class="cov-ph">🎬</div>`;
}

/* 책나무 — 잠수네 독서기록 (정적 웹앱) */
'use strict';

/* ============================================================ 데이터 */
const DATA = window.__BOOKS || { books: [] };
const BOOKS = DATA.books;
const VDATA = window.__VIDEOS || { videos: [], stages: {} };
const VIDEOS = VDATA.videos || [];
const MDATA = window.__MATH || { problemBooks: [] };
const MATHBOOKS = MDATA.problemBooks || [];
const MATH_BY_ID = new Map();
for (const m of MATHBOOKS) if (m && m.id) MATH_BY_ID.set(m.id, m);
const META = { categories: [], levels: {} };

const $ = (s, el) => (el || document).querySelector(s);
const $$ = (s, el) => [...(el || document).querySelectorAll(s)];

function normTitle(t) {
  let s = (t || '').trim();
  for (let i = 0; i < 3; i++) {
    const before = s;
    s = s.replace(/\s*\([^()]*\)\s*$/, '').replace(/\s*\[[^\[\]]*\]\s*$/, '');
    if (s === before) break;
  }
  return s.toLowerCase().replace(/^(the|a|an)\s+/, '').replace(/[^0-9a-z가-힣]+/g, '');
}
const normLoose = t => (t || '').toLowerCase().replace(/\s+/g, '');

/* ============================================================ 영·한 연결 도서 (2026-12-30)
   한글책의 titleEn(영어책 열)·영어책의 koTitle(한글책 열)에 적힌 제목으로 실제 목록(allBooks)에 있는
   반대 언어 책을 찾는다. 상세 시트에서 영어책·한글책 제목을 누르면 그 책의 상세로 넘어간다. */
const LINK_TRUNC_RE = /(…|\.\.\.)\s*$/;
let LANG_LINK_CACHE = null;
function linkStripLeadNum(t) {
  let s = String(t == null ? '' : t).trim();
  s = s.replace(/^#\s*\d+\s*[.\):：\-–—]?\s*/, '').replace(/^\d{1,3}\s*[.\):：]\s*/, '');
  return s;
}
const normLinkTitle = t => normTitle(linkStripLeadNum(t));
function langLinkItems() {
  const total = BOOKS.length + ((Store.state && Store.state.custom) || []).length;
  if (LANG_LINK_CACHE && LANG_LINK_CACHE.total === total) return LANG_LINK_CACHE.items;
  const items = allBooks().map(x => ({
    book: x, ko: isKoBook(x),
    t: normTitle(x.title), t2: normLinkTitle(x.title),
    te: normLinkTitle(x.titleEn || ''), kt: normTitle(x.koTitle || ''),
    series: isSeriesEntry(x)
  }));
  LANG_LINK_CACHE = { total, items };
  return items;
}
/* b의 반대 언어 책 찾기 — lang 'en'(한글책→영어책) / 'ko'(영어책→한글책).
   1) 정확 일치: 제목 정규화(괄호·기호 제거, 앞 번호 제거) 또는 서로의 연결 제목이 맞을 때
   2) 잘린 제목(… 붙은 titleEn·koTitle)은 앞부분 일치
   시리즈 대표는 낱권보다 뒤로, levelEn이 같으면 가점. 못 찾으면 null(일반 텍스트로 보여 준다). */
function findLinkedLanguageBook(b, lang) {
  if (!b) return null;
  const wantEn = lang === 'en';
  if (wantEn !== isKoBook(b)) return null;
  const raw = wantEn ? b.titleEn : b.koTitle;
  if (!raw) return null;
  const items = langLinkItems();
  const key = wantEn ? normLinkTitle(raw) : normTitle(raw);
  const keyFull = normTitle(raw);
  const otherTitle = wantEn ? normTitle(b.title) : normLinkTitle(b.title);
  const otherFull = wantEn ? '' : normTitle(b.title);
  let pre = '';
  if (LINK_TRUNC_RE.test(raw)) {
    const p = wantEn ? normLinkTitle(raw.replace(LINK_TRUNC_RE, '')) : normTitle(raw.replace(LINK_TRUNC_RE, ''));
    if (p.length >= 4) pre = p;
  }
  if (!key && !pre) return null;
  let best = null, bestSc = -1e9;
  for (const x of items) {
    if (x.ko === wantEn) continue;            // 한글책→영어책이면 영어책만, 영어책→한글책이면 한글책만
    if (x.book.id === b.id) continue;
    let sc = -1;
    if (wantEn) {
      const exact = !!key && (x.t === key || x.t2 === key || x.t === keyFull);
      const mutual = !!x.kt && x.kt === otherTitle;
      if (exact || mutual) sc = (exact ? 100 : 0) + (mutual ? 100 : 0);
      else if (pre && (x.t.startsWith(pre) || x.t2.startsWith(pre))) sc = 60;
    } else {
      const exact = !!key && (x.t === key || x.t2 === key);
      const mutual = !!x.te && (x.te === otherTitle || x.te === otherFull);
      if (exact || mutual) sc = (exact ? 100 : 0) + (mutual ? 100 : 0);
      else if (pre && (x.t.startsWith(pre) || x.t2.startsWith(pre))) sc = 60;
    }
    if (sc < 0) continue;
    if (x.series) sc -= 60;
    const otherLv = wantEn ? b.levelEn : b.level;
    const candLv = wantEn ? x.book.level : x.book.levelEn;
    if (otherLv && candLv) sc += (candLv === otherLv ? 25 : -8);
    if (wantEn) {
      if (x.book.koTitle) sc += 5;
      if (x.book.category === '영어책') sc += 8;
    } else {
      if (x.book.titleEn) sc += 5;
      if (x.book.category === '한글책') sc += 8;
    }
    if (sc > bestSc) { bestSc = sc; best = x.book; }
  }
  return best;
}
/* 검색어를 공백으로 나눠, 단어 순서와 상관없이 모든 단어가 들어 있는지 본다 (2026-12-22) */
const queryTokens = q => String(q == null ? '' : q).toLowerCase().split(/\s+/).map(t => normLoose(t.replace(/[-‐‑–]/g, ''))).filter(Boolean);
function hasAllTokens(fields, tokens) {
  if (!tokens.length) return true;
  const hay = normLoose(fields.filter(Boolean).join(' ').replace(/[-‐‑–]/g, ''));
  return tokens.every(t => hay.includes(t));
}
/* 한 책의 바코드 목록 — 대표 ISBN + 다른 판본의 보조 바코드(altIsbns). 검색 매칭에 함께 넣는다 (2027-01-02) */
const bookIsbnTokens = b => [b.isbn, b.isbn13].concat(Array.isArray(b.altIsbns) ? b.altIsbns : []);

/* 잠수네 책벌레 QR코드 문자열을 찾기용 키로 — 대소문자·공백 차이를 없앤다 (2026-12-22) */
const qrKeyOf = raw => String(raw == null ? '' : raw).toLowerCase().replace(/\s+/g, ' ').trim();

const byId = new Map();
const byIsbn = new Map();
const byQr = new Map();
const byNorm = new Map();
for (const b of BOOKS) {
  byId.set(b.id, b);
  if (b.isbn13) byIsbn.set(b.isbn13, b);
  /* 2027-01-02: 한 책의 다른 판본 바코드(구판·개정판)도 같은 책으로 찾도록 보조 바코드 altIsbns 를 인덱스에 넣는다 */
  if (Array.isArray(b.altIsbns)) for (const a of b.altIsbns) if (a && !byIsbn.has(a)) byIsbn.set(a, b);
  if (b.qr) { const qk = qrKeyOf(b.qr); if (qk && !byQr.has(qk)) byQr.set(qk, b); }
  const k = normTitle(b.title);
  if (k) {
    if (!byNorm.has(k)) byNorm.set(k, []);
    byNorm.get(k).push(b);
  }
  if (b.koTitle) {
    const kk = normTitle(b.koTitle);
    if (kk && !byNorm.has(kk)) byNorm.set(kk, [b]);
  }
}
const allBooks = () => BOOKS.concat(Store.state.custom || []);

const bookOf = id => byId.get(id) || (Store.state.custom || []).find(c => c.id === id);
/* 내가 직접 등록한 책(Store.state.custom)인지 — 이 책만 상세/입력 카드에서 수정·삭제할 수 있다 (2027-01-02) */
const customBookOf = b => (b && b.id) ? ((Store.state.custom || []).find(c => c && c.id === b.id) || null) : null;
const isCustomBook = b => !!customBookOf(b);
/* 직접 등록한 책을 수정·삭제하면 제목·단계로 만들어 둔 파생 캐시(언어 연결·시리즈 목록)를 비운다 */
function invalidateBookCaches() {
  LANG_LINK_CACHE = null;
  SERIES_MEMBERS = null;
  SERIES_HEAD_OF = null;
}

/* ============================================================ 날짜 */
function todayStr(d) {
  const x = d ? new Date(d) : new Date();
  const p = n => String(n).padStart(2, '0');
  return `${x.getFullYear()}-${p(x.getMonth() + 1)}-${p(x.getDate())}`;
}
function parseDate(s) { const [y, m, d] = s.split('-').map(Number); return new Date(y, m - 1, d); }
/* 오늘로부터 n일 전 날짜 문자열 — '최근 1년(365일)' 집계는 오늘 포함 daysAgoStr(364) 이상 */
function daysAgoStr(n) {
  const d = new Date();
  d.setDate(d.getDate() - n);
  return todayStr(d);
}
/* 최근 1년(오늘 포함 365일) 기준일 — date >= recentYearCutoff() */
function recentYearCutoff() { return daysAgoStr(364); }
function weekStartOf(s) {
  const d = parseDate(s);
  const dow = (d.getDay() + 6) % 7;          // 월요일 = 0
  d.setDate(d.getDate() - dow);
  return todayStr(d);
}
function fmtDate(s) {
  if (!s) return '';
  const d = parseDate(s);
  return `${d.getMonth() + 1}월 ${d.getDate()}일`;
}
const CUR_YEAR = new Date().getFullYear();

/* ============================================================ 기록 인덱스 */
let readIndex = new Map();   // bid -> [{...read}]
function reindex() {
  readIndex = new Map();
  for (const r of Store.state.reads) {
    if (!readIndex.has(r.bid)) readIndex.set(r.bid, []);
    readIndex.get(r.bid).push(r);
  }
  for (const arr of readIndex.values()) arr.sort((a, b) => (b.date || '').localeCompare(a.date || ''));
  /* 잠수네 목록에서 레벨이 비어 있던 책에 이 기기에서 고른 레벨을 붙인다 (Store.state.levelFix) */
  const fixes = Store.state.levelFix || {};
  for (const bid in fixes) {
    const b = byId.get(bid);
    if (b) b.level = fixes[bid] || '';
  }
}
const readsOf = bid => readIndex.get(bid) || [];
const hasRead = (bid, who) => readsOf(bid).some(r => r.who === who);

function addRead(bid, who, date, extra) {
  const r = Object.assign({ rid: Store.rid(), bid, who, date: date || todayStr(), rating: 0, memo: '', ts: Date.now() }, extra || {});
  // 기존 '읽음 표시'에 날짜를 넣는 경우: 새 기록을 쌓지 않고 그 기록에 날짜를 붙임
  const seed = readsOf(bid).find(x => x.who === who && x.seed && !x.date);
  if (seed) {
    seed.date = r.date; seed.seed = false; seed.ts = r.ts;
    if (r.rating) seed.rating = r.rating;
    if (r.memo) seed.memo = r.memo;
    Store.save();
    return { converted: true, read: seed };
  }
  // 같은 날 같은 사람이 이미 기록했으면 새로 쌓지 않고 안내
  const dup = readsOf(bid).find(x => x.who === who && x.date === r.date);
  if (dup) {
    if (r.rating) dup.rating = r.rating;
    if (r.memo) dup.memo = r.memo;
    Store.save();
    return { dup: true, read: dup };
  }
  Store.state.reads.push(r);
  Store.save();
  return { dup: false, read: r };
}
function removeRead(rid) {
  Store.state.reads = Store.state.reads.filter(r => r.rid !== rid);
  Store.save();
}

/* ============================================================ AR → J단계 환산 */
function arToJ(val) {
  const n = parseFloat(val);
  if (isNaN(n) || n <= 0) return { j: '', label: '' };
  if (n < 1.5) return { j: 'J1', label: 'J1 (유아/기초)' };
  if (n < 2.0) return { j: 'J2', label: 'J2 (취학전~초1)' };
  if (n < 2.6) return { j: 'J3', label: 'J3 (초1)' };
  if (n < 3.3) return { j: 'J4', label: 'J4 (초2)' };
  if (n < 3.9) return { j: 'J5', label: 'J5 (초3)' };
  if (n < 4.5) return { j: 'J6', label: 'J6 (초4)' };
  if (n < 5.3) return { j: 'J7', label: 'J7 (초5)' };
  if (n < 6.1) return { j: 'J8', label: 'J8 (초6)' };
  if (n < 7.1) return { j: 'J9', label: 'J9 (중등)' };
  return { j: 'J10', label: 'J10 (고수)' };
}

/* ============================================================ 초기 시드 */
function seedInitialReads() {
  if (Store.state.seeded) return;
  const reads = [];
  for (const b of BOOKS) {
    const ir = b.initialRead || {};
    for (const who of ['eunwoo', 'jiu']) {
      if (ir[who]) {
        reads.push({ rid: Store.rid(), bid: b.id, who, date: null, rating: 0, memo: '', ts: 0, seed: true });
      }
    }
  }
  Store.state.reads = Store.state.reads.concat(reads);
  Store.state.seeded = true;
  Store.save();
}

/* ============================================================ 읽은 날짜 시드 (books.json readLogs)
   잠수네 읽은목록에서 옮긴 날짜별 기록. 기기에 이미 시드된 읽음 표시(날짜 없음)가 있으면
   그 표시 하나를 날짜 있는 기록으로 바꾸고, 더 있는 날짜는 새 기록으로 쌓는다.
   한 번 반영한 기록은 state.logSeeded 에 남겨, 사용자가 지운 뒤 다시 살아나지 않게 한다. */
function seedReadLogs() {
  const applied = (Store.state.logSeeded && typeof Store.state.logSeeded === 'object') ? Store.state.logSeeded : {};
  let changed = false;
  for (const b of BOOKS) {
    const logs = b.readLogs;
    if (!Array.isArray(logs) || !logs.length) continue;
    for (const lg of logs) {
      if (!lg || !lg.who || !lg.date) continue;
      const key = b.id + '|' + lg.who + '|' + lg.date;
      if (applied[key]) continue;
      const rs = Store.state.reads.filter(r => r.bid === b.id && r.who === lg.who);
      const already = rs.find(r => r.date === lg.date);
      if (!already) {
        const seed = rs.find(r => r.seed && !r.date);
        if (seed) { seed.date = lg.date; seed.seed = false; }
        else {
          Store.state.reads.push({ rid: 's_' + b.id + '_' + lg.who + '_' + lg.date.replace(/-/g, ''), bid: b.id, who: lg.who, date: lg.date, rating: 0, memo: '', ts: 0, seed: false });
        }
      }
      applied[key] = 1;
      changed = true;
    }
  }
  Store.state.logSeeded = applied;
  if (changed) { reindex(); Store.save(); }
}

/* ============================================================ 학습노트 시드 (books.json notes)
   잠수네 집듣·흘듣 목록에서 옮긴 날짜별 기록을 학습노트에 반영한다.
   기기에 이미 있는 노트(사용자가 직접 적은 기록)는 보존하고 겹치지 않는 책·영상 기록만 더한다.
   반영한 시드는 state.noteSeeded 에 남겨, 사용자가 지운 기록이 다시 살아나지 않게 한다. */
function seedNotes() {
  const seeds = Array.isArray(DATA.notes) ? DATA.notes : [];
  if (!seeds.length) return;
  const applied = (Store.state.noteSeeded && typeof Store.state.noteSeeded === 'object') ? Store.state.noteSeeded : {};
  const nk = s => String(s || '').toLowerCase().replace(/[\s\W_]+/g, '');
  let changed = false;
  for (const sd of seeds) {
    if (!sd || !sd.who || !sd.date || !sd.items) continue;
    const ls = sd.items.listen, ss = sd.items.stream;
    const key = [sd.who, sd.date,
      ls ? ((ls.min || 0) + ':' + ((ls.books || []).length)) : '-',
      ss ? ((ss.min || 0) + ':' + ((ss.logs || []).length)) : '-' ].join('|');
    if (applied[key]) continue;
    let note = Store.state.notes.find(n => n.who === sd.who && n.date === sd.date);
    if (!note) {
      note = { id: 'n_' + sd.who + '_' + sd.date, who: sd.who, date: sd.date, items: {}, pfItems: {}, draftItems: null, ts: Date.now() };
      for (const k of Store.NOTE_KEYS) note.items[k] = { min: 0, memo: '' };
      Store.state.notes.push(note);
    }
    if (!note.items) note.items = {};
    let touched = false;

    /* 집중듣기 — 같은 날 같은 책은 합산해 한 줄로, 이미 그 책이 있는 날은 건너뛴다 */
    if (ls && Array.isArray(ls.books) && ls.books.length) {
      const cur = (note.items.listen && typeof note.items.listen === 'object') ? note.items.listen : { min: 0, memo: '', books: [] };
      const books = Array.isArray(cur.books) ? cur.books.slice() : [];
      const curSum = books.reduce((s, b) => s + (+b.min || 0), 0);
      const leftover = Math.max(0, (+cur.min || 0) - curSum);
      const memos = String(cur.memo || '').split(',').map(s => s.trim()).filter(Boolean);
      let added = 0;
      for (const sb of ls.books) {
        const m = +sb.min || 0;
        if (!(m > 0)) continue;
        if (books.some(b => (sb.id && b.id === sb.id) || nk(b.title) === nk(sb.title))) continue;
        books.push({ id: sb.id || '', title: sb.title || '', level: sb.level || '', cover: sb.cover || null, min: m, lastMin: m });
        added += m;
        if (sb.title && memos.indexOf(sb.title) < 0) memos.push(sb.title);
      }
      if (added > 0) {
        cur.books = books;
        cur.min = leftover + books.reduce((s, b) => s + (+b.min || 0), 0);
        cur.memo = memos.join(', ');
        note.items.listen = cur;
        touched = true;
      }
    }

    /* 흘려듣기 — 시드 로그 한 줄 = 목록 한 행. 사용자가 같은 날 같은 제목·같은 시간을 이미 적었으면 건너뛴다 */
    if (ss && Array.isArray(ss.logs) && ss.logs.length) {
      const cur = (note.items.stream && typeof note.items.stream === 'object') ? note.items.stream : { min: 0, memo: '', videos: [], logs: [] };
      const logs = Array.isArray(cur.logs) ? cur.logs.slice() : [];
      const videos = Array.isArray(cur.videos) ? cur.videos.slice() : [];
      const logsSum = logs.reduce((s, l) => s + (+l.min || 0), 0);
      let leftover = logs.length ? Math.max(0, (+cur.min || 0) - logsSum) : (+cur.min || 0);
      if (!logs.length && leftover > 0) {
        logs.push({ rid: 'ss_' + sd.who + '_' + sd.date.replace(/-/g, '') + '_prev', date: sd.date, id: '', title: cur.memo || '흘려듣기', stage: '', cover: '', min: leftover, rate: 0, ts: 0 });
        leftover = 0;
      }
      const avail = new Map();
      for (const l of logs) {
        const k = nk(l.title) + '|' + (+l.min || 0) + '|' + (l.date || sd.date);
        avail.set(k, (avail.get(k) || 0) + 1);
      }
      const memos = String(cur.memo || '').split(',').map(s => s.trim()).filter(Boolean);
      let added = 0;
      for (const sl of ss.logs) {
        const m = +sl.min || 0;
        if (!(m > 0)) continue;
        if (sl.rid && logs.some(l => l.rid === sl.rid)) continue;
        const d = sl.date || sd.date;
        const k = nk(sl.title) + '|' + m + '|' + d;
        if ((avail.get(k) || 0) > 0) { avail.set(k, avail.get(k) - 1); continue; }
        logs.push({ rid: sl.rid || ('ss_' + sd.who + '_' + d.replace(/-/g, '') + '_' + logs.length), date: d, id: sl.id || '', title: sl.title || '흘려듣기', stage: sl.stage || '', cover: sl.cover || '', min: m, rate: +sl.rate || 0, ts: 0 });
        added += m;
        const v = videos.find(x => (sl.id && x.id === sl.id) || nk(x.title) === nk(sl.title));
        if (v) { v.min = (+v.min || 0) + m; v.lastMin = m; if (!v.cover) v.cover = sl.cover || ''; }
        else videos.push({ id: sl.id || '', title: sl.title || '흘려듣기', stage: sl.stage || '', cover: sl.cover || '', min: m, lastMin: m, rate: +sl.rate || 0 });
        const label = (sl.stage ? '[' + sl.stage + '] ' : '') + (sl.title || '흘려듣기');
        if (memos.indexOf(label) < 0) memos.push(label);
      }
      if (added > 0) {
        cur.logs = logs;
        cur.videos = videos;
        cur.min = leftover + logs.reduce((s, l) => s + (+l.min || 0), 0);
        cur.memo = memos.join(', ');
        note.items.stream = cur;
        touched = true;
      }
    }

    applied[key] = 1;
    changed = true;
    if (touched) note.ts = Date.now();
  }
  if (changed) { Store.state.noteSeeded = applied; Store.save(); }
}

/* ============================================================ UI 상태 */
function curMonthStr() { return String(new Date().getMonth() + 1).padStart(2, '0'); }
const ui = {
  view: 'scan',
  who: 'eunwoo',           // eunwoo | jiu
  cat: '',
  catAll: false,           // 책나무 칩 맨 마지막 '전체'를 골라 그 탭 전체를 보는 중 (2026-12-19)
  libLang: 'ko',           // ko(한글책: 위클리·베스트) | en(영어책: 나머지) | video(영어영상) | math(수학문제집) — 책나무 상단 스위치
  videoOtt: '',            // 영어영상 OTT 필터 — ''(전체) | 서비스명 (2027-01-02 · 내 OTT 칩 제거)
  level: '',
  read: '',
  q: '',
  sort: 'default',
  shown: 0,
  pageSize: 120,
  bestShown: 0,            // 베스트 보기: 지금까지 그린 묶음(5권) 수
  statYear: String(CUR_YEAR),
  stageMode: 'level',
  period: null,
  statKind: 'books',       // books | time
  statUnit: 'pages',       // books(권수) | pages(쪽수) — 통계 오른쪽 위 탭 (2026-12-22 기본 쪽수)
  statCat: 'english',      // english | korean | listen | stream — 통계 구분 탭
  listenYear: String(CUR_YEAR),
  pageStatYear: String(CUR_YEAR),
  statMatrixYear: '',       // 단계별 보기(월×단계) 연도
  statKindYear: '',         // 종류별 보기 학년도 — '' = 최신 학년도 자동, 0 = 자동, 'YYYY'(학년도)
  statKindPeriod: 'all',    // 종류별 보기 기간 — 'all'(12개월 전체) | '1'~'12'(학년도 월)
  statDailySY: 0,           // 일 평균 학년도 (0 = 자동)
  statEng3SY: 0,            // 영어3종 학년도 (0 = 자동 — 일평균 학년도/현재 학년도와 따로 움직인다)
  statStageSY: 0,           // 책단계분석 학년도 (0 = 자동)
  statStageMode: 'quarter', // 책단계분석 — quarter(분기별) | year(연도별)
  statStageUnit: 'pages',   // 책단계분석 — pages(쪽수) | books(권수)
  statListenSY: 0,          // 집중듣기·흘려듣기 단계별 보기 학년도 (0 = 자동)
  statMonth: '',            // 월간 보기 — 'YYYY-MM' ('' = 자동)
  statMonthFilter: 'all',   // 월간 달력 필터 — all | english | 과목 id
  timeStatYear: String(CUR_YEAR),
  wkPlan: 1,
  wkMonth: null,
  enSub: 'best',            // 영어책 서브탭(상단 탭): stage(단계별) | best(베스트) — 2027-01-02 한글책과 통일
  enStage: '',              // 영어책 단계별에서 고른 J단계 ('' = 전체)
  enStageKind: '',          // 영어책 단계별에서 고른 종류 ('' = 전체 · 그림책 · 지식책 · 그림책같은리더스 · 리더스 · 챕터북 · 소설) — 2027-01-02
  enBestCat: '',            // 영어책 베스트에서 마지막으로 보던 분류 (단계별 ↔ 베스트 전환 복귀용)
  koSub: 'weekly',          // 한글책 서브탭: stage(단계별) | weekly(위클리) | best(베스트) (2027-01-02 확정)
  koStage: '',              // 한글책 단계별에서 고른 JK단계 ('' = 전체)
  noteWho: 'eunwoo',
  noteDate: todayStr(),
  calYear: CUR_YEAR,
  calMonth: new Date().getMonth() + 1
};

function whoName(w) { return w === 'eunwoo' ? '은우' : w === 'jiu' ? '지우' : '전체'; }

/* ── 학년 계산 — 한국 학년도는 매년 3월에 시작한다 ──
   2026학년도(2026.03~2027.02): 은우 3학년 · 지우 1학년
   2027학년도(2027.03~2028.02): 은우 4학년 · 지우 2학년 … 3월마다 한 학년씩 올라간다. */
const BASE_SCHOOL_YEAR = 2026;
const CHILD_BASE_GRADE = { eunwoo: 3, jiu: 1 };

function schoolYearOf(date) {
  const d = date || new Date();
  const y = d.getFullYear(), m = d.getMonth() + 1;
  return m >= 3 ? y : y - 1;
}

/* 학년도(3월 시작) 기준 학년 — 통계 라벨용: 2026학년도 은우 초3·지우 초1, 2027학년도 은우 초4·지우 초2 */
function getChildGrade(who, date) {
  const base = CHILD_BASE_GRADE[who] || CHILD_BASE_GRADE.eunwoo;
  return Math.max(1, base + (schoolYearOf(date) - BASE_SCHOOL_YEAR));
}

function gradeText(who, date) {
  const g = getChildGrade(who, date);
  if (g <= 6) return `초${g}`;
  if (g <= 9) return `중${g - 6}`;
  return `고${g - 9}`;
}

/* 2027-01-01: 화면에 보여 주는 '지금 학년' — 달력 연도 기준(2027년 은우 초4 · 지우 초2).
   통계의 학년도 라벨(2026 · 초3 / 2027 · 초4)은 위 gradeText() 를 그대로 쓴다. */
function currentGradeOf(who, date) {
  const base = CHILD_BASE_GRADE[who] || CHILD_BASE_GRADE.eunwoo;
  const d = date ? (typeof date === 'string' ? parseDate(date) : date) : new Date();
  return Math.max(1, base + (d.getFullYear() - BASE_SCHOOL_YEAR));
}
function gradeTextNow(who, date) {
  const g = currentGradeOf(who, date);
  if (g <= 6) return `초${g}`;
  if (g <= 9) return `중${g - 6}`;
  return `고${g - 9}`;
}

/* 책나무 기본 분류 칩 — 지금 학년의 위클리 (2027년 은우 위클리 4학년 · 지우 위클리 2학년, 7학년 이상은 중등 위클리) */
function weeklyCatFor(who, date) {
  const g = currentGradeOf(who, date);
  return g <= 6 ? `위클리 ${g}학년` : '중등 위클리';
}

/* 검증·디버그용 */
window.getChildGrade = getChildGrade;
window.weeklyCatFor = weeklyCatFor;
window.gradeText = gradeText;
window.gradeTextNow = gradeTextNow;
window.currentGradeOf = currentGradeOf;

/* 은우·지우 선택 — 모든 탭(포트폴리오·책벌레·책나무·통계)이 같은 상태를 공유한다. */
function syncChildSwitches() {
  $$('.kid-switch .child-btn, .top-kid').forEach(b => b.classList.toggle('on', b.dataset.who === ui.who));
  $$('.top-kid').forEach(b => b.setAttribute('aria-pressed', b.dataset.who === ui.who ? 'true' : 'false'));
  /* 아이별 색 변수(은우 파랑 · 지우 초록)를 통계·포트폴리오 화면에 걸어 둔다 */
  for (const id of ['view-stats', 'view-portfolio']) {
    const el = document.getElementById(id);
    if (el) {
      el.classList.toggle('who-eunwoo', ui.who !== 'jiu');
      el.classList.toggle('who-jiu', ui.who === 'jiu');
    }
  }
}

/* 책나무 상단 스위치 상태 — 한글책 | 영어책 | 영어영상 | 수학문제집 */
function normLibLang(lang) {
  return lang === 'en' ? 'en' : lang === 'video' ? 'video' : lang === 'math' ? 'math' : 'ko';
}
function isVideoLib() { return ui.libLang === 'video'; }
function isMathLib() { return ui.libLang === 'math'; }

function syncLibLangSwitch() {
  const cur = normLibLang(ui.libLang);
  $$('#libLangSwitch button').forEach(b => {
    const on = normLibLang(b.dataset.libLang) === cur;
    b.classList.toggle('on', on);
    b.setAttribute('aria-selected', on ? 'true' : 'false');
  });
}

function selectChild(who) {
  if (who !== 'eunwoo' && who !== 'jiu') return;
  if (ui.view === 'portfolio') { pfFlushDraft(); pfWorking = null; }
  if (ui.view === 'scan') { ui.listenPick = null; ui.streamDetail = null; ui.bookDetail = null; ui.histEdit = null; ui.histPage = 1; ui.chalEdit = false; ui.chalPeriodId = null; }
  ui.who = who;
  ui.bugWho = who;
  ui.pfWho = who;
  ui.noteWho = who;
  syncChildSwitches();
  saveUiMemory();
  /* 책나무 분류 칩을 그 아이의 학년 위클리로 맞춘다 (직접 고른 칩은 그대로 두고, 아이를 누를 때만)
     지금 영어영상·수학문제집 탭을 보고 있으면 그 탭에 그대로 머문다. */
  const prevLang = normLibLang(ui.libLang);
  const stayedLang = (prevLang === 'video' || prevLang === 'math') ? prevLang : 'ko';
  ui.libLang = stayedLang;
  syncLibLangSwitch();
  if (stayedLang === 'ko') {
    if (ui.koSub === 'stage') { ui.cat = ''; ui.catAll = true; }
    else {
      const wk = weeklyCatFor(who);
      const g = koGradeOfCat(wk);
      ui.cat = ui.koSub === 'best' ? koGradeCats(g).best : wk;
      ui.catAll = false;
    }
  }
  else if (stayedLang === 'video') { ui.cat = ''; ui.catAll = false; }
  /* 수학문제집은 학교급 칩(초등/중등/고등/전체)을 그대로 둔다 */
  buildCatChips();
  if (ui.view === 'library') {
    /* 읽음 필터(ui.read)는 사용자가 고른 값을 그대로 둔다 — 아이 선택은 학년 위클리만 바꾼다 */
    renderLibrary(true);
  } else if (ui.view === 'portfolio') {
    renderPortfolio();
  } else if (ui.view === 'scan') {
    renderBug();
  } else if (ui.view === 'stats') {
    if (ui.statKind === 'time') renderTimeStats();
    else renderStats();
  }
}

function readToast(res, who, date) {
  if (res.converted) return `${whoName(who)} 기존 읽음 표시에 ${fmtDate(date)} 날짜를 넣었어요`;
  if (res.dup) return `${whoName(who)} ${fmtDate(date)} 기록이 이미 있어요`;
  return `${whoName(who)} 읽음으로 남겼어요`;
}

function toast(msg, ms) {
  const t = $('#toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(t._t);
  t._t = setTimeout(() => t.classList.remove('show'), ms || 2200);
}

/* ============================================================ 화면 전환 */
const VIEW_TITLES = { portfolio: '포트폴리오', scan: '책벌레', library: '책나무', stats: '통계', settings: '설정' };
const VALID_VIEWS = ['portfolio', 'scan', 'library', 'stats', 'settings'];
const LAST_VIEW_KEY = 'rt_last_view';

/* 새로고침·다시 열기 때 직전에 보던 화면과 탭 상태를 그대로 되살리기 위한 기억 */
function saveUiMemory() {
  try {
    localStorage.setItem(LAST_VIEW_KEY, JSON.stringify({
      view: ui.view, who: ui.who || 'eunwoo',
      bugTab: ui.bugTab || 'korean', statCat: ui.statCat || 'english',
      statKind: ui.statKind || 'books', statUnit: ui.statUnit || 'pages', unitV: 'pages',
      pfMode: ui.pfMode || 'write',
      libLang: normLibLang(ui.libLang)
    }));
  } catch (e) {}
}

function loadUiMemory() {
  try {
    const raw = localStorage.getItem(LAST_VIEW_KEY);
    if (!raw) return null;
    const mem = JSON.parse(raw);
    if (!mem || typeof mem !== 'object') return null;
    /* 2027-01-01: 통계 날짜(월·연도·학년도)는 기억값을 쓰지 않는다 — 열 때마다 오늘 기준으로 다시 정한다 */
    ['statMonth', 'statYear', 'statDailySY', 'statEng3SY', 'statKindYear', 'statMatrixYear', 'statKindPeriod',
      'pageStatYear', 'timeStatYear', 'listenYear', 'statStageSY', 'statListenSY', 'period'].forEach(k => { delete mem[k]; });
    return mem;
  } catch (e) { return null; }
}

/* 2027-01-01: 통계 탭을 처음 열 때 날짜 기준을 모두 오늘(todayStr())에 맞춘다 —
   학습 진행률 2027년 1월 · 월별/단계별 보기 2027년 · 영어3종·일평균·책단계·종류별·집중듣기·흘려듣기 2026학년도(2026 · 초3/초1).
   localStorage 등에 예전 날짜가 남아 있어도 여기서 덮어쓴다. */
function resetStatsDatesToToday() {
  const now = new Date();
  const y = String(now.getFullYear());
  const sy = now.getFullYear();
  ui.statYear = y;
  ui.pageStatYear = y;
  ui.statMatrixYear = y;
  ui.timeStatYear = y;
  ui.listenYear = y;
  ui.statKindYear = sy;
  ui.statDailySY = sy;
  ui.statEng3SY = sy;
  ui.statStageSY = sy;
  ui.statListenSY = sy;
  ui.statMonth = todayStr().slice(0, 7);
  ui.statMonthFilter = 'all';
  ui.statKindPeriod = 'all';
  ui.period = null;
}

function showView(name) {
  if (name === 'note') name = 'portfolio';
  if (name === 'bug') name = 'scan';
  if (ui.view === 'portfolio' && name !== 'portfolio') pfFlushDraft();
  ui.view = name;
  document.body.className = 'view-' + name;
  saveUiMemory();
  const viewTitle = VIEW_TITLES[name] || '';
  const titleEl = $('#topbarTitle');
  if (titleEl && viewTitle) titleEl.textContent = viewTitle;
  if (viewTitle) document.title = `${viewTitle} · 누쥬네도서관`;
  /* 화면을 옮겨도 선택한 아이가 그대로 유지되도록 맞춰 준다 */
  ui.bugWho = ui.who; ui.pfWho = ui.who; ui.noteWho = ui.who;
  syncChildSwitches();
  $$('.view').forEach(v => { v.hidden = v.id !== 'view-' + name; });
  $$('.tabbar button').forEach(b => b.classList.toggle('on', b.dataset.view === name));
  syncStatUnits();
  if (name === 'stats') syncStatTypeSwitch();
  if (name === 'scan' || name === 'bug') renderBug();
  if (name === 'portfolio') renderPortfolio();
  if (name === 'stats') renderStats();
  if (name === 'library') renderLibrary(true);
  if (name === 'settings') renderSettings();
  if (name !== 'scan') stopCamera();
  window.scrollTo({ top: 0 });
  navAfterViewChange(name);
}

/* 통계 상단 오른쪽 권수 | 쪽수 탭 — 통계 화면의 책 통계(전체·영어책·한글책)일 때만 보인다 */
function syncStatTypeSwitch() {
  $$('#statTypeSwitch button').forEach(b => {
    const on = b.dataset.stat === (ui.statKind === 'time' ? 'time' : 'books');
    b.classList.toggle('on', on);
    b.setAttribute('aria-selected', on ? 'true' : 'false');
  });
  const booksSec = $('#statBooksSection'), timeSec = $('#statTimeSection');
  if (booksSec) booksSec.hidden = ui.statKind === 'time';
  if (timeSec) timeSec.hidden = ui.statKind !== 'time';
}

function syncStatUnits() {
  const sw = $('#statUnitSwitch');
  if (!sw) return;
  /* 책 통계(한글책·영어책)에서만 보인다 (집중·흘려듣기는 단위 없음) */
  sw.hidden = !(ui.view === 'stats' && ui.statKind === 'books' && !isListenCat());
  $$('#statUnitSwitch button').forEach(b => {
    const on = (b.dataset.unit === 'pages') === (ui.statUnit === 'pages');
    b.classList.toggle('on', on);
    b.setAttribute('aria-selected', on ? 'true' : 'false');
  });
}

/* ============================================================ 서재 */
/* 책이 속한 분류 전체 — 대표 분류 + appearances 분류(중복 없이) */
function bookCats(b) {
  const out = [];
  const add = c => { if (c && out.indexOf(c) < 0) out.push(c); };
  if (b) {
    add(b.category);
    for (const a of (b.appearances || [])) if (a) add(a.category);
  }
  return out;
}
/* 분류 칩 필터 — 대표 분류가 베스트여도 appearances 에 다른 분류가 있으면 그 칩에도 나오게 한다 */
function inCat(b, cat) {
  if (!b) return false;
  if (b.category === cat) return true;
  return (b.appearances || []).some(a => a && a.category === cat);
}

/* 책나무 칩 순서 — 한글책은 위클리·베스트, 영어책은 나머지 (2026-12-11)
   칩으로 내지 않는 옛 분류(영책베스트 J1-J5)와 언어만 나타내는 분류(한글책·영어책)는 칩 목록에서 숨긴다. */
const HIDDEN_LIB_CATS = new Set(['영책베스트 J1-J5', '한글책', '영어책']);
const isHiddenLibCat = c => HIDDEN_LIB_CATS.has(c);
function libCatOrder() {
  /* 영어책의 옛 분류 '영책베스트 J1-J5' 도 순서를 정해 두어야 그 뒤로 밀려나지 않는다. */
  if (ui.libLang === 'en') {
    return ['그림책 베스트', '그림책같은리더스 베스트', '리더스 베스트', '챕터북 베스트', '소설 베스트', '지식책 베스트', '영책베스트 J1-J5'];
  }
  const order = ['위클리 1학년', '위클리 2학년'];
  for (let g = 3; g <= 6; g++) order.push(`위클리 ${g}학년`);
  order.push('중등 위클리', '중3이상 위클리');
  for (let g = 1; g <= 6; g++) order.push(`베스트 ${g}학년`);
  order.push('중등 베스트', '중3이상 베스트');
  return order;
}

/* 한글책 학년 칩 도우미 — 분류이름에서 학년(1~6) 또는 'mid'(중등) · 'mid3'(중3이상) 를 얻는다 (2026-12-22) */
function koGradeOfCat(cat) {
  const m = (cat || '').match(/^(?:위클리|베스트) (\d)학년$/);
  if (m) return +m[1];
  if ((cat || '').startsWith('중3이상')) return 'mid3';
  if ((cat || '').startsWith('중등')) return 'mid';
  return null;
}
/* 학년 칩 하나에 해당하는 위클리·베스트 분류와 서브탭 이름 (초N · 중등 · 중3이상) */
function koGradeCats(g) {
  if (g === 'mid') return { weekly: '중등 위클리', best: '중등 베스트', labels: ['중등 위클리', '중등 베스트'] };
  if (g === 'mid3') return { weekly: '중3이상 위클리', best: '중3이상 베스트', labels: ['중3이상 위클리', '중3이상 베스트'] };
  return { weekly: `위클리 ${g}학년`, best: `베스트 ${g}학년`, labels: [`초${g} 위클리`, `초${g} 베스트`] };
}
/* 한글책 — 서브탭 '단계별 | 위클리 | 베스트' (2027-01-02 사용자 확정 구조)
   단계별: JK1~JK10·전체 칩 / 위클리·베스트: 초1~초6·중등·중3이상 학년 칩.
   기본 진입 탭은 위클리(그 아이의 학년 위클리)다. */
function buildKoTabs() {
  const box = $('#koTabs');
  if (!box) return;
  if (ui.libLang !== 'ko') { box.hidden = true; box.innerHTML = ''; return; }
  const sub = (ui.koSub === 'best' || ui.koSub === 'stage') ? ui.koSub : 'weekly';
  box.hidden = false;
  box.innerHTML = '';
  [['stage', '단계별'], ['weekly', '위클리'], ['best', '베스트']].forEach(([k, label]) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'ko-subtab' + (sub === k ? ' on' : '');
    b.setAttribute('role', 'tab');
    b.setAttribute('aria-selected', sub === k ? 'true' : 'false');
    b.dataset.sub = k;
    b.textContent = label;
    b.onclick = () => {
      if (ui.koSub === k) return;
      ui.wkPlan = 1; ui.wkMonth = null;
      const g = koGradeOfCat(ui.cat) || koGradeOfCat(weeklyCatFor(ui.who)) || 1;
      if (k === 'stage') {
        ui.koSub = 'stage'; ui.cat = ''; ui.catAll = true;
      } else {
        const cats = koGradeCats(g);
        ui.koSub = k; ui.cat = k === 'best' ? cats.best : cats.weekly; ui.catAll = false;
      }
      buildCatChips(); buildLevelOptions(); renderLibrary(true);
    };
    box.appendChild(b);
  });
}

/* ============================================================ 영어영상 OTT 배지·필터 (2027-01-02)
   videos.json 각 항목의 ott { flatrate, free, buy_rent, justwatchUrl }.
   구독 정액(flatrate) 우선, 없으면 무료(free), 그것도 없으면 대여/구매(buy_rent)만 — 서로 헷갈리지 않게 붙여 보여 준다.
   시리즈 대표(isSeries)의 ott 는 개별 편 제공 현황의 합집합이다. */
const VIDEO_OTT_FILTERS = [
  { key: '', label: '전체' },
  { key: '디즈니+', label: '디즈니+' },
  { key: '넷플릭스', label: '넷플릭스' },
  { key: '쿠팡플레이', label: '쿠팡플레이' },
  { key: '왓챠', label: '왓챠' },
  { key: '웨이브', label: '웨이브' }
];
function videoOtt(v) {
  const o = (v && v.ott) || {};
  const arr = x => (Array.isArray(x) ? x.filter(Boolean) : []);
  const flatrate = arr(o.flatrate), free = arr(o.free), buy_rent = arr(o.buy_rent);
  let kind = '', names = [];
  if (flatrate.length) { kind = 'flatrate'; names = flatrate; }
  else if (free.length) { kind = 'free'; names = free; }
  else if (buy_rent.length) { kind = 'rent'; names = buy_rent; }
  return { kind, names, flatrate, free, buy_rent, justwatchUrl: o.justwatchUrl || '' };
}
/* 상세 시트 배지용 한 줄 문구 — '디즈니+ · 넷플릭스' / '무료 Plex' / '대여/구매 웨이브' */
function videoOttText(v) {
  const o = videoOtt(v);
  if (!o.names.length) return '';
  if (o.kind === 'free') return '무료 ' + o.names.join(' · ');
  if (o.kind === 'rent') return '대여/구매 ' + o.names.join(' · ');
  return o.names.join(' · ');
}
function videoOttMatches(v, key) {
  if (!key) return true;
  const fl = videoOtt(v).flatrate;
  if (!fl.length) return false;
  return fl.includes(key);
}
/* 카드용 — 러닝타임 바로 옆에 붙는 작은 OTT 배지 (이름이 잘리지 않게 줄바꿈 허용) */
function videoOttPillsHtml(v) {
  const o = videoOtt(v);
  if (!o.names.length) return '';
  const pre = o.kind === 'free' ? '무료 ' : o.kind === 'rent' ? '대여/구매 ' : '';
  return `<span class="vott ${o.kind}">` + o.names.map(n => `<span class="vott-b">${esc(pre + n)}</span>`).join('') + '</span>';
}
function buildVideoOttChips(box) {
  if (!box) return;
  box.hidden = false;
  box.innerHTML = '';
  if (!VIDEO_OTT_FILTERS.some(f => f.key === ui.videoOtt)) ui.videoOtt = '';
  for (const f of VIDEO_OTT_FILTERS) {
    const el = document.createElement('button');
    el.type = 'button';
    el.className = 'chip' + (ui.videoOtt === f.key ? ' on' : '');
    el.textContent = f.label;
    el.dataset.ott = f.key;
    el.onclick = () => {
      if (ui.videoOtt === f.key) return;
      ui.videoOtt = f.key;
      buildCatChips();
      renderLibrary(true);
    };
    box.appendChild(el);
  }
}

/* ============================================================ 영어책 베스트 음원 배지 (오더블·스토리텔·에픽, 2027-01-02)
   books.json 의 영어책 베스트 276권에 audio { audible, storytel, epic } URL 이 있다(없는 플랫폼은 키 자체가 없다).
   사용자 지시 "배지만 넣어주고탭은 넣지마" — 탭·필터 칩은 만들지 않고
   ① 베스트 목록 행(제목·단계 메타 아래)에 작은 배지 칩 ② 도서 정보 시트의 '음원' 행에 링크만 보여 준다. */
const AUDIO_PLATFORMS = [
  ['audible', '오더블'],
  ['storytel', '스토리텔'],
  ['epic', '에픽']
];
function audioItemsOf(b) {
  const a = (b && b.audio) || null;
  if (!a) return [];
  const out = [];
  for (const [key, label] of AUDIO_PLATFORMS) if (a[key]) out.push({ key: key, label: label, url: String(a[key]) });
  return out;
}
/* 목록 행용 — 행 전체가 카드(버튼)라서 링크가 아닌 일반 배지 칩으로 둔다 */
function audioBadgesHtml(b) {
  const items = audioItemsOf(b);
  if (!items.length) return '';
  return '<span class="aud-badges">' + items.map(it => `<span class="aud-b aud-${it.key}">${esc(it.label)}</span>`).join('') + '</span>';
}
/* 도서 정보 시트 '음원' 행 — 누르면 해당 플랫폼 페이지가 새 탭으로 열린다 */
function audioLinksHtml(b) {
  const items = audioItemsOf(b);
  if (!items.length) return '';
  return items.map(it => `<a class="aud-link aud-${it.key}" href="${esc(it.url)}" target="_blank" rel="noopener">${esc(it.label)} ↗</a>`).join('');
}

function buildCatChips() {
  const box = $('#catChips');
  box.innerHTML = '';
  box.hidden = false;
  box.classList.remove('ko-chips', 'en-chips');
  const videoOttBox = $('#videoOttChips');
  if (videoOttBox) { videoOttBox.hidden = true; videoOttBox.innerHTML = ''; }
  const koTabs = $('#koTabs');
  if (koTabs) { koTabs.hidden = true; koTabs.innerHTML = ''; }
  const enTabs = $('#enTabs');
  if (enTabs) { enTabs.hidden = true; enTabs.innerHTML = ''; }
  const enStageBox = $('#enStageChips');
  if (enStageBox) { enStageBox.hidden = true; enStageBox.innerHTML = ''; }
  const enKindBox = $('#enKindChips');
  if (enKindBox) { enKindBox.hidden = true; enKindBox.innerHTML = ''; }
  const koStageBox = $('#koStageChips');
  if (koStageBox) { koStageBox.hidden = true; koStageBox.innerHTML = ''; }
  const mk = (val, label) => {
    const el = document.createElement('button');
    el.className = 'chip' + (ui.cat === val ? ' on' : '');
    el.textContent = label;
    el.dataset.val = val;
    el.onclick = () => {
      const whole = val === '';
      if (ui.cat !== val || ui.catAll !== whole) { ui.wkPlan = 1; ui.wkMonth = null; }
      ui.cat = val; ui.catAll = whole;
      buildCatChips(); buildLevelOptions(); renderLibrary(true);
    };
    box.appendChild(el);
  };

  /* 영어영상 — 단계 칩 위에 OTT 필터 칩(전체·디즈니+·넷플릭스·쿠팡플레이·왓챠·웨이브, 내 OTT 칩 제거 2027-01-02),
     그 아래 '전체' + 영상이 있는 JD1~JD10 단계 칩 (2027-01-02 요청 — 전체를 맨 앞으로, 한글책·영어책 단계별과 같은 순서) */
  if (isVideoLib()) {
    buildVideoOttChips(videoOttBox);
    const vcounts = new Map();
    for (const v of allVideos()) {
      const st = v.stage || '';
      if (!st) continue;
      vcounts.set(st, (vcounts.get(st) || 0) + 1);
    }
    const stages = [...vcounts.keys()].sort(cmpLevel);
    /* 고른 단계가 없거나 사라졌으면 첫 단계(JD1)로 잡는다. '전체'(ui.catAll)를 고른 빈 값은 그대로 둔다. */
    if (!ui.catAll && (!ui.cat || !vcounts.has(ui.cat))) ui.cat = stages[0] || '';
    META.categories = stages.map(name => ({ name, count: vcounts.get(name) }));
    /* 2027-01-02 요청 — 전체를 맨 앞으로: 전체 · JD1 · JD2 · … · JD10 (기본 선택 JD1·클릭·OTT 조합 필터 그대로) */
    mk('', '전체');
    for (const s of stages) mk(s, s);
    return;
  }

  /* 수학문제집 — 초·중·고 학교급 칩 + 맨 마지막에 '전체' */
  if (isMathLib()) {
    const schools = ['초등', '중등', '고등'];
    const mcounts = new Map();
    for (const m of MATHBOOKS) {
      const s = (m && (m.school || m.scope)) || '';
      if (s) mcounts.set(s, (mcounts.get(s) || 0) + 1);
    }
    const list = schools.filter(s => mcounts.has(s));
    /* 고른 학교급이 없으면 첫 학교급(초등)으로. '전체'(ui.catAll)를 고른 빈 값은 그대로 둔다. */
    if (!ui.catAll && (!ui.cat || !mcounts.has(ui.cat))) ui.cat = list[0] || '';
    META.categories = list.map(name => ({ name, count: mcounts.get(name) }));
    for (const s of list) mk(s, s);
    mk('', '전체');
    return;
  }

  const ko = ui.libLang !== 'en';
  const counts = new Map();
  for (const b of BOOKS) {
    if (isKoBook(b) !== ko) continue;
    /* 병합한 책은 대표 분류가 베스트이고 다른 분류는 appearances 에만 있어도 칩에 잡히게 한다 */
    for (const c of bookCats(b)) counts.set(c, (counts.get(c) || 0) + 1);
  }
  /* 한글책 칩은 초1~초6·중등·중3이상·전체 9개가 한 줄에 다 보이도록 살짝 좁게 그린다 */
  box.classList.toggle('ko-chips', ko);

  /* 한글책 — 상단 서브탭 단계별 | 위클리 | 베스트 (2027-01-02 확정).
     단계별은 JK1~JK10·전체 칩 줄, 위클리·베스트는 초1~초6·중등·중3이상 학년 칩 8개 */
  if (ko) {
    if (ui.koSub !== 'weekly' && ui.koSub !== 'best' && ui.koSub !== 'stage') ui.koSub = 'weekly';
    buildKoTabs();
    if (ui.koSub === 'stage') {
      box.hidden = true;
      buildKoStageChips(koStageBox);
      return;
    }
    const valid = new Set(['중등 위클리', '중등 베스트', '중3이상 위클리', '중3이상 베스트']);
    for (let g = 1; g <= 6; g++) { valid.add(`위클리 ${g}학년`); valid.add(`베스트 ${g}학년`); }
    /* 보고 있는 서브탭(위클리/베스트)에 맞는 분류가 없으면 그 아이의 학년으로 맞춘다 */
    if (ui.catAll || !ui.cat || !valid.has(ui.cat)) {
      const g = koGradeOfCat(ui.cat) || koGradeOfCat(weeklyCatFor(ui.who)) || 1;
      ui.cat = koGradeCats(g)[ui.koSub === 'best' ? 'best' : 'weekly'];
      ui.catAll = false;
    }
    META.categories = [...valid].map(name => ({ name, count: counts.get(name) || 0 }));
    const mkGrade = (g, label) => {
      const on = !ui.catAll && koGradeOfCat(ui.cat) === g;
      const el = document.createElement('button');
      el.className = 'chip' + (on ? ' on' : '');
      el.textContent = label;
      el.dataset.grade = g;
      el.onclick = () => {
        if (!ui.catAll && koGradeOfCat(ui.cat) === g) return;
        ui.wkPlan = 1; ui.wkMonth = null;
        ui.cat = koGradeCats(g)[ui.koSub === 'best' ? 'best' : 'weekly']; ui.catAll = false;
        buildCatChips(); buildLevelOptions(); renderLibrary(true);
      };
      box.appendChild(el);
    };
    for (let g = 1; g <= 6; g++) mkGrade(g, `초${g}`);
    mkGrade('mid', '중등');
    mkGrade('mid3', '중3이상');
    return;
  }

  /* 영어책 — 상단 서브탭 '단계별 | 베스트' (2027-01-02 한글책과 같은 위치·모양으로 통일).
     단계별은 J0~J10·전체 칩으로 영어책 전체를 J단계별 그리드 조회,
     베스트는 6개 베스트 분류 칩(그림책·지식책·그림책같은리더스·리더스·챕터북·소설)으로 5권 묶음 카드 조회 */
  if (ui.enSub !== 'stage' && ui.enSub !== 'best') ui.enSub = 'best';
  buildEnTabs();
  if (ui.enSub === 'stage') {
    box.hidden = true;
    buildEnKindChips(enKindBox);
    buildEnStageChips(enStageBox);
    return;
  }
  const cats = EN_SUB_CATS.slice();
  /* 영어책 베스트 6칩 — 한글책 학년 칩처럼 390px 폭에서도 한 줄에 다 들어가게 균등 배분(그림책같은리더스만 넓게) */
  box.classList.add('en-chips');
  META.categories = cats.map(name => ({ name, count: counts.get(name) }));
  if (ui.catAll || !ui.cat || cats.indexOf(ui.cat) < 0) {
    ui.cat = (ui.enBestCat && cats.indexOf(ui.enBestCat) >= 0) ? ui.enBestCat : cats[0];
    ui.catAll = false;
  }
  ui.enBestCat = ui.cat;
  for (const c of cats) mk(c, labelOfCat(c));
}

/* 영어책 — 베스트 카테고리를 고르면 바로 아래에 나오는 '단계별 | 베스트' 서브탭 (2026-12-22, 단계별을 왼쪽으로)
   베스트(기본 선택): 기존 카테고리 전체 목록(베스트는 5권씩 카드), 단계별: J0·J1·J2… 단계 칩 + 맨 끝 '전체' 칩으로 골라 보기 */
const EN_SUB_CATS = ['그림책 베스트', '지식책 베스트', '그림책같은리더스 베스트', '리더스 베스트', '챕터북 베스트', '소설 베스트'];
/* 영어책 → 베스트 서브탭 필터 (2027-01-02) — 잠수네 베스트 목록으로 준 책은 appearances 에
   'J4단계' 같은 단계 표기(또는 'N위')와 베스트 점수가 함께 있다. 점수 숫자만 있고 substage 가 빈
   시리즈 낱권 133권(챕터북 106·지식책 18·그림책같은리더스 9)은 베스트가 아니므로 제외한다.
   단계별 서브탭·전체 칩·통합 검색에는 모든 책이 그대로 나온다. */
function hasEnBestEntry(b, cat) {
  for (const a of (b && b.appearances) || []) {
    if (!a || a.category !== cat) continue;
    const sub = a.substage || '';
    if (!/단계|위/.test(sub)) continue;
    if (/위/.test(sub)) return true;
    const sc = a.score;
    if (sc != null && sc !== '' && +sc > 0) return true;
  }
  return false;
}
function enSubScopeOk() {
  /* 2027-01-02: 영어책 서브탭이 상단 탭(단계별 | 베스트)으로 바뀌어 영어책 탭이면 항상 쓴다 */
  return ui.libLang === 'en';
}
/* 한글책 → 베스트 서브탭 필터 (2027-01-02) — 한글 베스트 8개 분류(베스트 1~6학년·중등·중3이상)에서
   실제 베스트 목록에 오른 책만 남긴다. 1~6학년 베스트는 appearances.substage 가 '베스트 N위',
   중등·중3이상 베스트는 'JK9단계'·'JK10단계' + 점수(score>0)로 표시된다. substage 가 비어 있는
   시리즈 낱권(난 책읽기가 좋아 1~3단계 100권 등)·시리즈 대표는 베스트 순위가 없으므로 제외한다.
   검색 모드·단계별 보기·전체 칩에는 모든 책이 그대로 나온다. */
const KO_BEST_CATS = ['베스트 1학년', '베스트 2학년', '베스트 3학년', '베스트 4학년', '베스트 5학년', '베스트 6학년', '중등 베스트', '중3이상 베스트'];
function hasKoBestEntry(b, cat) {
  for (const a of (b && b.appearances) || []) {
    if (!a || a.category !== cat) continue;
    const sub = a.substage || '';
    if (/^베스트\s*\d+위$/.test(sub)) return true;
    if (/^JK\d+단계$/.test(sub)) {
      const sc = a.score;
      if (sc != null && sc !== '' && +sc > 0) return true;
    }
  }
  return false;
}
/* 한글책 → 단계별 탭에서 고를 수 있는 JK 단계 — 지금 한글책 전체에 있는 JK1~JK10만 오름차순 */
function buildKoStageChips(box) {
  if (!box) return;
  const set = new Set();
  for (const b of allBooks()) {
    if (!isKoBook(b)) continue;
    if (/^JK\d+$/.test(b.level || '')) set.add(b.level);
  }
  const levels = [...set].sort(cmpLevel);
  if (ui.koStage && levels.indexOf(ui.koStage) < 0) ui.koStage = '';
  box.hidden = false; box.innerHTML = '';
  const mk = (val, label) => {
    const el = document.createElement('button');
    el.type = 'button';
    el.className = 'chip' + (ui.koStage === val ? ' on' : '');
    el.textContent = label;
    el.dataset.stage = val;
    el.setAttribute('role', 'tab');
    el.setAttribute('aria-selected', ui.koStage === val ? 'true' : 'false');
    el.onclick = () => {
      if (ui.koStage === val) return;
      ui.koStage = val; buildKoStageChips(box); renderLibrary(true);
    };
    box.appendChild(el);
  };
  /* 2027-01-02 요청 — 전체를 맨 앞으로: 전체 · JK1 · JK2 · … · JK10 */
  mk('', '전체');
  for (const l of levels) mk(l, l);
}
/* 영어책 — 서브탭 '단계별 | 베스트' (2027-01-02 한글책 '단계별 | 위클리 | 베스트'와 같은 위쪽 탭·같은 모양).
   단계별: J0~J10·전체 칩 / 베스트: 그림책·지식책·그림책같은리더스·리더스·챕터북·소설 칩. 기본 진입 탭은 베스트. */
function buildEnTabs() {
  const box = $('#enTabs');
  if (!box) return;
  if (ui.libLang !== 'en') { box.hidden = true; box.innerHTML = ''; return; }
  const sub = ui.enSub === 'stage' ? 'stage' : 'best';
  box.hidden = false;
  box.innerHTML = '';
  [['stage', '단계별'], ['best', '베스트']].forEach(([k, label]) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'ko-subtab' + (sub === k ? ' on' : '');
    b.setAttribute('role', 'tab');
    b.setAttribute('aria-selected', sub === k ? 'true' : 'false');
    b.dataset.sub = k;
    b.textContent = label;
    b.onclick = () => {
      if (ui.enSub === k) return;
      if (k === 'stage') {
        ui.enSub = 'stage'; ui.cat = ''; ui.catAll = true;
      } else {
        ui.enSub = 'best';
        ui.cat = (ui.enBestCat && EN_SUB_CATS.indexOf(ui.enBestCat) >= 0) ? ui.enBestCat : EN_SUB_CATS[0];
        ui.catAll = false;
      }
      buildCatChips(); buildLevelOptions(); renderLibrary(true);
    };
    box.appendChild(b);
  });
}
/* 영어책 → 단계별 탭의 '종류' 칩 (2027-01-02 사용자 요청) — 전체 · 그림책 · 지식책 · 그림책같은리더스 · 리더스 · 챕터북 · 소설.
   '전체'(ui.enStageKind '')가 기본이고, 고른 종류 안에서 다시 J단계 칩으로 좁힌다(종류 × 단계). */
const EN_STAGE_KINDS = ['그림책', '지식책', '그림책같은리더스', '리더스', '챕터북', '소설'];
/* 책 한 권의 영어 종류 — kind(그림책·지식책·…)를 먼저 보고, kind가 빈 옛 등록 책은
   분류(appearances 포함)의 '○○ 베스트'에서 종류를 읽는다(그림책 베스트 ↔ 그림책).
   kind가 만화처럼 6종류 밖이거나 비어 종류를 알 수 없으면 '' — '전체'에만 나온다. */
function enKindOf(b) {
  if (!b) return '';
  const k = b.kind || '';
  if (EN_STAGE_KINDS.indexOf(k) >= 0) return k;
  if (k) return '';
  for (const c of bookCats(b)) {
    const guess = String(c).replace(/\s*베스트$/, '');
    if (guess !== c && EN_STAGE_KINDS.indexOf(guess) >= 0) return guess;
  }
  return '';
}
function buildEnKindChips(box) {
  if (!box) return;
  if (EN_STAGE_KINDS.indexOf(ui.enStageKind) < 0) ui.enStageKind = '';
  box.hidden = false; box.innerHTML = '';
  const mk = (val, label) => {
    const el = document.createElement('button');
    el.type = 'button';
    el.className = 'chip' + (ui.enStageKind === val ? ' on' : '');
    el.textContent = label;
    el.dataset.kind = val;
    el.setAttribute('role', 'tab');
    el.setAttribute('aria-selected', ui.enStageKind === val ? 'true' : 'false');
    el.onclick = () => {
      if (ui.enStageKind === val) return;
      ui.enStageKind = val; buildEnKindChips(box); buildEnStageChips($('#enStageChips')); renderLibrary(true);
    };
    box.appendChild(el);
  };
  mk('', '전체');
  for (const k of EN_STAGE_KINDS) mk(k, k);
}
/* 영어책 → 단계별 탭에서 고를 수 있는 J 단계 — 지금 영어책 전체에 있는 J0~J10만 오름차순 */
function buildEnStageChips(box) {
  if (!box) return;
  const set = new Set();
  for (const b of allBooks()) {
    if (isKoBook(b)) continue;
    if (/^J\d+$/.test(b.level || '')) set.add(b.level);
  }
  const levels = [...set].sort(cmpLevel);
  if (ui.enStage && levels.indexOf(ui.enStage) < 0) ui.enStage = '';
  /* 고른 종류에 실제로 있는 낱권이 0권인 단계는 흐리게(.zero) 표시한다 — 칩은 그대로 둔다 */
  const kind = EN_STAGE_KINDS.indexOf(ui.enStageKind) >= 0 ? ui.enStageKind : '';
  const kindCount = new Map();
  for (const b of allBooks()) {
    if (isKoBook(b) || isSeriesEntry(b)) continue;
    const lv = b.level || '';
    if (!/^J\d+$/.test(lv)) continue;
    if (kind && enKindOf(b) !== kind) continue;
    kindCount.set(lv, (kindCount.get(lv) || 0) + 1);
  }
  box.hidden = false; box.innerHTML = '';
  const mk = (val, label) => {
    const el = document.createElement('button');
    el.type = 'button';
    el.className = 'chip' + (ui.enStage === val ? ' on' : '') + ((val && !(kindCount.get(val) > 0)) ? ' zero' : '');
    el.textContent = label;
    el.dataset.stage = val;
    if (val) el.dataset.count = String(kindCount.get(val) || 0);
    el.setAttribute('role', 'tab');
    el.setAttribute('aria-selected', ui.enStage === val ? 'true' : 'false');
    el.onclick = () => {
      if (ui.enStage === val) return;
      ui.enStage = val; buildEnStageChips(box); renderLibrary(true);
    };
    box.appendChild(el);
  };
  /* 2027-01-02 요청 — 전체를 맨 앞으로: 전체 · J0 · J1 · … · J10 (기본 선택 ui.enStage ''·필터 동작 그대로) */
  mk('', '전체');
  for (const l of levels) mk(l, l);
}

/* 책나무 한글책 ↔ 영어책 ↔ 영어영상 ↔ 수학문제집 전환 */
function setLibLang(lang) {
  const next = normLibLang(lang);
  ui.libLang = next;
  ui.level = '';
  ui.wkPlan = 1;
  ui.wkMonth = null;
  ui.enSub = 'best'; ui.enStage = ''; ui.enStageKind = ''; ui.enBestCat = '';
  ui.koSub = 'weekly'; ui.koStage = '';
  ui.cat = next === 'ko' ? weeklyCatFor(ui.who) : '';
  ui.catAll = false;
  /* 검색어는 어느 탭을 바꿔도 그대로 둔다 — 검색 중에는 탭과 상관없이
     모든 책·영상을 한 번에 보여 주는 통합 검색이라 탭을 눌러도 검색 결과가 유지된다 (2026-12-21).
     수학문제집 탭은 그 탭 안에서 수학 목록만 검색한다. */
  syncLibLangSwitch();
  saveUiMemory();
  buildCatChips();
  buildLevelOptions();
  renderLibrary(true);
  window.scrollTo({ top: 0 });
}
window.setLibLang = setLibLang;
function labelOfCat(c) {
  let m = c.match(/^위클리 (\d)학년$/); if (m) return `초${m[1]} 위클리`;
  m = c.match(/^베스트 (\d)학년$/); if (m) return `초${m[1]} 베스트`;
  if (c.startsWith('중등') || c.startsWith('중3이상')) return c;
  return c.replace(' 베스트', '');
}
function formatLevel(l) {
  if (!l) return '';
  const map = {
    'J1': 'J1 (유아/입문)',
    'J2': 'J2 (유치/입문)',
    'J3': 'J3 (초1)',
    'J4': 'J4 (초2)',
    'J5': 'J5 (초3)',
    'J6': 'J6 (초4)',
    'J7': 'J7 (초5)',
    'J8': 'J8 (초6)',
    'J9': 'J9 (중등)',
    'J10': 'J10 (중고등)',
    'JK1': 'JK1 (유아)',
    'JK2': 'JK2 (유치)',
    'JK3': 'JK3 (초1)',
    'JK4': 'JK4 (초2)',
    'JK5': 'JK5 (초3)',
    'JK6': 'JK6 (초4)',
    'JK7': 'JK7 (초5)',
    'JK8': 'JK8 (초6)',
    'JK9': 'JK9 (중등)',
    'JK10': 'JK10 (중3이상)',
    'J11': 'J11 (고등)'
  };
  return map[l] || l;
}

/* 새로 등록한 책에 붙이는 레벨 — 영어책 J1~J11, 한글책 JK1~JK10 */
const BOOK_LEVELS_EN = ['J1', 'J2', 'J3', 'J4', 'J5', 'J6', 'J7', 'J8', 'J9', 'J10', 'J11'];
const BOOK_LEVELS_KO = ['JK1', 'JK2', 'JK3', 'JK4', 'JK5', 'JK6', 'JK7', 'JK8', 'JK9', 'JK10'];
function bookLevels(ko) { return (ko ? BOOK_LEVELS_KO : BOOK_LEVELS_EN).slice(); }
function levelGradeOf(l) {
  const m = formatLevel(l).match(/\(([^)]+)\)/);
  return m ? m[1].split('/')[0] : '';
}
/* 레벨 칩 — 흘려듣기 단계 칩(.sd-stage-chip)과 같은 모양, 두 줄(레벨 + 학년) */
function levelChipsHtml(current, ko) {
  const cur = current || '';
  const list = bookLevels(ko);
  if (cur && list.indexOf(cur) < 0) list.push(cur);
  return `<button type="button" class="sd-stage-chip sd-level-chip sd-level-none${cur ? '' : ' on'}" data-level="">없음</button>` +
    list.map(l => {
      const g = levelGradeOf(l);
      return `<button type="button" class="sd-stage-chip sd-level-chip${cur === l ? ' on' : ''}" data-level="${l}"><b>${l}</b>${g ? `<span>${g}</span>` : ''}</button>`;
    }).join('');
}
function levelOptionsHtml(ko, current) {
  const cur = current || '';
  return '<option value="">단계 없음</option>' + bookLevels(ko).map(l =>
    `<option value="${l}"${cur === l ? ' selected' : ''}>${l} (${levelGradeOf(l)})</option>`).join('');
}
function bdLevelHintHtml(level) {
  return level
    ? '레벨을 바꾸면 읽은책목록·통계에도 그 레벨로 남아요.'
    : '<b>이 책은 레벨이 없어요.</b> 고르면 읽은책목록·통계에 그 레벨로 남아요.';
}

function buildLevelOptions() {
  const sel = $('#levelSel');
  // 책나무 상단 '단계 전체' 드롭다운 제거 — 화면은 항상 전체 단계로 본다
  if (!sel) { ui.level = ''; return; }
  const set = new Set();
  const ko = ui.libLang !== 'en';
  for (const b of BOOKS) {
    if (ui.cat) { if (!inCat(b, ui.cat)) continue; }
    else if (isKoBook(b) !== ko) continue;
    if (b.level) set.add(b.level);
  }
  const levels = [...set].sort(cmpLevel);
  sel.innerHTML = '<option value="">단계 전체</option>' +
    levels.map(l => `<option value="${l}"${ui.level === l ? ' selected' : ''}>${formatLevel(l)}</option>`).join('');
  if (ui.level && !set.has(ui.level)) ui.level = '';
}
function cmpLevel(a, b) {
  const pa = a.match(/^([A-Z]*)(\d+)$/), pb = b.match(/^([A-Z]*)(\d+)$/);
  if (!pa || !pb) return a.localeCompare(b);
  return pa[1] === pb[1] ? (+pa[2]) - (+pb[2]) : pa[1].localeCompare(pb[1]);
}

function filteredBooks() {
  const q = queryTokens(ui.q);
  const ko = ui.libLang !== 'en';
  const enBestOnly = ui.libLang === 'en' && ui.enSub === 'best' && !q.length && !ui.catAll
    && !!ui.cat && EN_SUB_CATS.indexOf(ui.cat) >= 0;
  const koBestOnly = ui.libLang !== 'en' && ui.koSub === 'best' && !q.length && !ui.catAll
    && !!ui.cat && KO_BEST_CATS.indexOf(ui.cat) >= 0;
  const out = [];
  for (const b of allBooks()) {
    if (ui.cat) { if (!inCat(b, ui.cat)) continue; }
    else if (isKoBook(b) !== ko) continue;
    if (ui.level && b.level !== ui.level) continue;
    if (ui.libLang === 'en' && ui.enSub === 'stage' && ui.enStage && b.level !== ui.enStage) continue;
    if (ui.libLang === 'en' && ui.enSub === 'stage' && ui.enStageKind && enKindOf(b) !== ui.enStageKind) continue;
    if (ui.libLang === 'ko' && ui.koSub === 'stage' && ui.koStage && b.level !== ui.koStage) continue;
    if (enBestOnly && !hasEnBestEntry(b, ui.cat)) continue;
    if (koBestOnly && !hasKoBestEntry(b, ui.cat)) continue;
    if (ui.read) {
      const e = hasRead(b.id, 'eunwoo'), j = hasRead(b.id, 'jiu');
      if (ui.read === 'read' && !e && !j) continue;
      if (ui.read === 'unread' && (e || j)) continue;
      if (ui.read === 'eunwoo' && !e) continue;
      if (ui.read === 'jiu' && !j) continue;
      if (ui.read === 'both' && !(e && j)) continue;
    }
    if (q.length && !hasAllTokens([b.title, b.author, b.titleEn, b.koTitle].concat(bookIsbnTokens(b)), q)) continue;
    out.push(b);
  }
  if (ui.sort === 'title') out.sort((a, b) => a.title.localeCompare(b.title, 'ko'));
  else if (ui.sort === 'level') out.sort((a, b) => cmpLevel(a.level || '', b.level || ''));
  else if (ui.sort === 'recent') {
    const last = b => { const rs = readsOf(b.id).filter(r => r.date); return rs.length ? rs[0].date : ''; };
    out.sort((a, b) => last(b).localeCompare(last(a)));
  }
  return out;
}

let currentList = [];
function renderLibrary(reset) {
  const video = isVideoLib();
  const math = isMathLib();
  const searching = !!(ui.q && ui.q.trim());
  const enStageView = !video && !math && !searching && enSubScopeOk() && ui.enSub === 'stage';
  const koStageView = !video && !math && !searching && ui.libLang === 'ko' && ui.koSub === 'stage';
  const weekly = !video && !math && !searching && weeklyMode();
  const best = !video && !math && !searching && !weekly && !enStageView && !koStageView && bestMode();
  const panel = $('#wkPanel'), weeks = $('#wkWeeks'), grid = $('#bookGrid');
  const moreWrap = document.querySelector('.more-wrap');
  if (panel) panel.hidden = !weekly;
  if (weeks) weeks.hidden = !(weekly || best);
  if (grid) grid.hidden = weekly || best;
  /* 검색 결과와 영어영상 탭은 한 줄에 5권씩 (2026-12-24) — 한글책·영어책 일반 목록 그리드는 그대로 4열 */
  if (grid) {
    grid.classList.toggle('search-grid', searching);
    grid.classList.toggle('video-grid', video && !searching);
  }
  if (moreWrap) moreWrap.hidden = weekly;
  /* 위클리·베스트 보기와 영어영상·수학문제집 탭에서는 책 전용 칸을 내려 둔다 (통합 검색 중에는 그 아래 온라인 결과까지 쓴다) */
  const libOnline = $('#libOnlineSec');
  if (libOnline && (math || (!searching && (weekly || best || video)))) { libOnline.hidden = true; libOnline.innerHTML = ''; }
  const legend = $('#libLegend');
  if (legend) legend.hidden = math || (video && !searching);
  const libBar = $('#btnLibBarcode');
  if (libBar) libBar.hidden = video || math;
  const qEl = $('#q');
  if (qEl) qEl.placeholder = math ? '수학 문제집·출판사 검색' : video ? '영상·책 제목 검색' : '제목·저자·ISBN 검색';
  /* 수학문제집 탭은 이 탭 안에서 수학 목록만 검색한다 */
  if (searching && !math) { renderUnifiedSearch(reset); return; }
  currentUnified = null;
  if (math) { renderLibMath(reset); return; }
  if (video) { renderLibVideos(reset); return; }
  if (weekly) { renderWeeklyPlan(); return; }
  if (best) { renderBest(reset); return; }
  if (reset) { ui.shown = 0; currentList = filteredBooks(); grid.innerHTML = ''; }
  const slice = currentList.slice(ui.shown, ui.shown + ui.pageSize);
  const frag = document.createDocumentFragment();
  for (const b of slice) frag.appendChild(bookCard(b));
  grid.appendChild(frag);
  ui.shown += slice.length;
  $('#btnMore').hidden = ui.shown >= currentList.length;
  /* 2027-01-02: 상단 권수는 시리즈 대표 카드(isSeriesEntry)를 빼고 실제 낱권만 센다 (카드 표시는 그대로) */
  const leafTotal = leafBookCount(currentList);
  const leafShown = leafBookCount(currentList.slice(0, ui.shown));
  if (enStageView) {
    /* 종류를 고르면 '영어책 그림책 · J3 — N권 중 M권 표시'처럼 종류 × 단계를 보여 준다 */
    const scope = ui.enStageKind ? `영어책 ${ui.enStageKind}`
      : (ui.cat && !ui.catAll) ? labelOfCat(ui.cat) : '영어책 전체';
    $('#libCount').textContent = `${scope}${ui.enStage ? ' · ' + ui.enStage : ''} — ${leafTotal.toLocaleString()}권 중 ${leafShown.toLocaleString()}권 표시`;
  } else if (koStageView) {
    $('#libCount').textContent = `한글책 전체${ui.koStage ? ' · ' + ui.koStage : ''} — ${leafTotal.toLocaleString()}권 중 ${leafShown.toLocaleString()}권 표시`;
  } else {
    $('#libCount').textContent = `${leafTotal.toLocaleString()}권 중 ${leafShown.toLocaleString()}권 표시`;
  }
  /* 목록에 없는 책은 책벌레처럼 온라인에서도 찾아본다 — 조회 전용(도서 정보 시트) */
  scheduleOnlineSearch(ui.q || '', false, 'libOnlineSec', 'lib', currentList);
}

/* ============================================================ 책나무 · 통합 검색 (2026-12-12)
   검색어가 있으면 보고 있는 탭(한글책·영어책·영어영상)이나 칩과 상관없이 모든 로컬 도서(BOOKS)·
   영상(VIDEOS + 직접 등록)·수학문제집(MATHBOOKS)을 찾는다. 순서는 한글책 → 영어책 →
   영어영상 → 수학문제집이고, 그 아래에 온라인 검색(카카오·Google Books·Open Library)이 이어진다. */
/* 통합 검색 매칭 — 검색어를 공백으로 나눠 단어 순서와 상관없이 모든 단어가 든 항목을 찾는다 (2026-12-22) */
function matchesBookQuery(b, q) {
  const tokens = Array.isArray(q) ? q : queryTokens(q);
  return hasAllTokens([b.title, b.author, b.titleEn, b.koTitle].concat(bookIsbnTokens(b)), tokens);
}
function matchesVideoQuery(v, q) {
  const tokens = Array.isArray(q) ? q : queryTokens(q);
  return hasAllTokens([v.title, v.titleEn, v.titleKo, (v.categories || []).join(' ')], tokens);
}
function matchesMathQuery(m, q) {
  const tokens = Array.isArray(q) ? q : queryTokens(q);
  return hasAllTokens([m.title, m.publisher, m.path, m.area, m.step, m.school], tokens);
}
/* 검색 결과에서 시리즈 대표(isSeriesEntry)를 낱권보다 맨 앞에 둔다 (2026-12-25)
   — 요청: "내가 검색을 하면 시리즈가 맨위로 나오게해줘 / 낱권들보다". 나머지 상대 순서는 유지. */
function seriesEntriesFirst(list) {
  const ser = [], rest = [];
  for (const b of list) (isSeriesEntry(b) ? ser : rest).push(b);
  return ser.concat(rest);
}
/* 영어영상도 검색 결과에서 시리즈 대표(isSeries)를 개별 편보다 맨 앞에 둔다 (2026-12-27) */
function videoSeriesEntriesFirst(list) {
  const ser = [], rest = [];
  for (const v of list) (isVideoSeriesEntry(v) ? ser : rest).push(v);
  return ser.concat(rest);
}
/* 2027-01-02: 상단 권수 문구용 — 시리즈 대표 카드(isSeriesEntry)는 권수로 세지 않고 실제 낱권만 센다.
   카드 자체(목록·그리드·검색)는 지금처럼 그대로 보여 준다. */
function leafBookCount(list) {
  let n = 0;
  for (const b of list || []) if (!isSeriesEntry(b)) n++;
  return n;
}
function unifiedSearchGroups() {
  const tokens = queryTokens(ui.q);
  const ko = [], en = [];
  for (const b of allBooks()) {
    if (!matchesBookQuery(b, tokens)) continue;
    (isKoBook(b) ? ko : en).push(b);
  }
  const vids = videoSeriesEntriesFirst(allVideos().filter(v => matchesVideoQuery(v, tokens)));
  const mathHits = MATHBOOKS.filter(m => matchesMathQuery(m, tokens));
  /* 시리즈 대표는 묶음 맨 위에 둔다 (2026-12-25) */
  const koItems = seriesEntriesFirst(ko), enItems = seriesEntriesFirst(en);
  const groups = [
    { label: '한글책', unit: '권', items: koItems.map(b => ({ type: 'book', b })) },
    { label: '영어책', unit: '권', items: enItems.map(b => ({ type: 'book', b })) },
    { label: '영어영상', unit: '편', items: vids.map(v => ({ type: 'video', v })) },
    { label: '수학문제집', unit: '권', items: mathHits.map(m => ({ type: 'math', m })) }
  ].filter(g => g.items.length);
  return { groups, books: [...koItems, ...enItems], mathCount: mathHits.length };
}

let currentUnified = null;
function renderUnifiedSearch(reset) {
  const grid = $('#bookGrid');
  if (!grid) return;
  if (reset || !currentUnified) { ui.shown = 0; currentUnified = unifiedSearchGroups(); grid.innerHTML = ''; }
  const { groups, books, mathCount } = currentUnified;
  const total = groups.reduce((n, g) => n + g.items.length, 0);
  const end = ui.shown + ui.pageSize;
  const frag = document.createDocumentFragment();
  let pos = 0, drawn = 0;
  for (const g of groups) {
    const gStart = pos, gEnd = pos + g.items.length;
    pos = gEnd;
    if (gEnd <= ui.shown || gStart >= end) continue;
    const head = document.createElement('div');
    head.className = 'search-group';
    const gCnt = (g.label === '한글책' || g.label === '영어책')
      ? g.items.filter(it => !isSeriesEntry(it.b)).length : g.items.length;
    head.innerHTML = `<span>${esc(g.label)}</span><span class="n">${gCnt.toLocaleString()}${g.unit}</span>`;
    frag.appendChild(head);
    for (let i = Math.max(gStart, ui.shown); i < Math.min(gEnd, end); i++) {
      const it = g.items[i - gStart];
      frag.appendChild(it.type === 'video' ? videoCard(it.v, { mark: true })
        : it.type === 'math' ? mathCard(it.m) : bookCard(it.b, { mark: true }));
      drawn++;
    }
  }
  if (!total) {
    const empty = document.createElement('div');
    empty.className = 'search-empty';
    empty.textContent = `‘${ui.q.trim()}’에 맞는 책·영상을 찾지 못했어요. 아래 온라인 검색 결과를 확인해 보세요.`;
    frag.appendChild(empty);
  }
  grid.appendChild(frag);
  ui.shown += drawn;
  $('#btnMore').hidden = ui.shown >= total;
  const nMath = mathCount || 0, nBookAll = books.length, nVid = total - nBookAll - nMath;
  /* 2027-01-02: 검색 결과 권수도 시리즈 대표 카드를 빼고 실제 낱권만 센다 */
  const nBook = leafBookCount(books);
  $('#libCount').textContent = `‘${ui.q.trim()}’ 통합 검색 — 책 ${nBook.toLocaleString()}권 · 영상 ${nVid.toLocaleString()}편` +
    (nMath ? ` · 수학문제집 ${nMath.toLocaleString()}권` : '');
  /* 목록에 없는 책은 온라인(카카오 · Google Books · Open Library)에서도 찾아 맨 아래에 잇는다 */
  scheduleOnlineSearch(ui.q || '', ui.libLang === 'en', 'libOnlineSec', 'lib', books);
}

/* ============================================================ 책나무 · 영어영상 탭
   잠수네 영어영상 DB(VIDEOS)와 직접 등록한 영상(customVideos)을 책과 같은 4열 그리드로 본다.
   카드를 누르면 도서 정보 시트와 같은 조회 전용 시트가 열리고, 거기서 책벌레 흘려듣기로 바로 갈 수 있다. */
function allVideos() { return VIDEOS.concat(customVideos()); }

/* ============================================================ 영어영상 시리즈 (2026-12-27)
   Home Alone 시리즈처럼 videos.json 에 isSeries:true 대표(v0278)가 있고 개별 편이 series:"<대표 id>"로
   묶인 영상을 책 시리즈처럼 다룬다. 영어영상 탭 기본 목록에서는 개별 편을 대표 카드 안으로 숨기고
   (통합검색에서는 개별 편도 찾는다), 대표를 누르면 상세 시트에 개별 영상 목록과 은우·지우 시청 현황을 보여 준다. */
function isVideoSeriesEntry(v) { return !!(v && v.isSeries && v.id); }
let VIDEO_SERIES_MEMBERS = null;
function videoSeriesMembers(v) {
  if (!v || !v.id) return [];
  if (!VIDEO_SERIES_MEMBERS) {
    VIDEO_SERIES_MEMBERS = new Map();
    for (const x of allVideos()) {
      if (!x || !x.series) continue;
      const arr = VIDEO_SERIES_MEMBERS.get(x.series) || [];
      arr.push(x);
      VIDEO_SERIES_MEMBERS.set(x.series, arr);
    }
    /* 구성원 정렬 (2026-12-29): 제목 속 편 번호(1, Part 1 …) 오름차순 → 없으면 한국어 자연 정렬 */
    for (const arr of VIDEO_SERIES_MEMBERS.values()) arr.sort(compareSeriesItems);
  }
  return VIDEO_SERIES_MEMBERS.get(v.id) || [];
}
let VIDEO_SERIES_HEAD_IDS = null;
function isVideoSeriesMember(v) {
  if (!VIDEO_SERIES_HEAD_IDS) {
    VIDEO_SERIES_HEAD_IDS = new Set(allVideos().filter(isVideoSeriesEntry).map(x => x.id));
  }
  return !!(v && v.series && VIDEO_SERIES_HEAD_IDS.has(v.series));
}
function videoSeriesHeadOf(v) {
  if (!v || !v.series) return null;
  const h = VIDEOS.find(x => x.id === v.series);
  return (h && isVideoSeriesEntry(h)) ? h : null;
}
/* 이 아이가 이 영상을 본 흘려듣기 기록 — 로그(id 또는 제목 일치), 로그가 없던 옛 기록(videos 합계)도 찾는다.
   기존 v0278 에 직접 남긴 기록(id v0278 · 제목 'Home Alone 시리즈(나홀로 집에)')도 그대로 찾아진다. */
function videoStreamLogs(who, v) {
  const out = [];
  if (!v) return out;
  const key = normTitle(v.title);
  const hit = e => !!e && ((e.id && e.id === v.id) || (key && normTitle(e.title) === key));
  for (const n of (Store.state.notes || [])) {
    if (who && n.who !== who) continue;
    const st = n.items && n.items.stream;
    if (!st) continue;
    const logs = Array.isArray(st.logs) ? st.logs : [];
    if (logs.length) {
      for (const lg of logs) if (hit(lg)) out.push({ who: n.who, date: lg.date || n.date, min: +lg.min || 0, rate: +lg.rate || 0, title: lg.title || '', rid: lg.rid || '' });
    } else if (Array.isArray(st.videos)) {
      for (const vv of st.videos) if (hit(vv)) out.push({ who: n.who, date: n.date, min: +vv.min || 0, rate: +vv.rate || 0, title: vv.title || '', rid: '' });
    }
  }
  out.sort((a, b) => String(b.date).localeCompare(String(a.date)));
  return out;
}
/* 한 아이의 시리즈 시청률 { members, read, total, pct } — 시리즈 자체(v0278)에만 남은 예전 기록도
   1편으로 치고(책 시리즈와 같은 규칙), 개별 편을 새로 기록하면 그만큼 더해진다 (최대 전체 편수) */
function videoSeriesProgress(v, who) {
  const members = videoSeriesMembers(v);
  if (members.length) {
    const total = members.length;
    let read = members.filter(m => videoStreamLogs(who, m).length > 0).length;
    if (videoStreamLogs(who, v).length > 0) read = Math.min(total, read + 1);
    const pct = read === 0 ? 0 : Math.max(12, Math.min(100, Math.round(read / total * 100)));
    return { members: true, read, total, pct };
  }
  const read = videoStreamLogs(who, v).length > 0 ? 1 : 0;
  return { members: false, read, total: 0, pct: read ? 28 : 0 };
}
function videoSeriesBars(v, inline) {
  const e = videoSeriesProgress(v, 'eunwoo'), j = videoSeriesProgress(v, 'jiu');
  const label = w => (w.members ? `${w.read}/${w.total}편` : (w.read ? '일부 시청' : '아직 안 봄'));
  const tip = `은우 ${label(e)} · 지우 ${label(j)} (시리즈)`;
  const track = (pct, cls) => `<span class="sb-track ${cls}"><i style="height:${pct}%"></i></span>`;
  return `<span class="sbars${inline ? ' inline' : ''}" role="img" title="${esc(tip)}" aria-label="${esc(tip)}">` +
    track(e.pct, 'eon') + track(j.pct, 'jiu') + '</span>';
}
/* 시리즈 개별 영상 목록(.sm-list) 안의 줄들 — 도서 시리즈의 개별 책 줄과 같은 모양 */
function videoSeriesMemberRowsHtml(members) {
  return members.map(m => {
    const e = videoStreamLogs('eunwoo', m).length > 0, j = videoStreamLogs('jiu', m).length > 0;
    return `<button type="button" class="sm-row" data-vid="${esc(m.id)}">
      <span class="sm-cov">${videoCoverImg(m)}</span>
      <span class="sm-main">
        <span class="sm-tt">${esc(m.title)}</span>
        <span class="sm-lv">${esc([m.stage || '', m.year ? m.year + '년' : '', m.minutes ? m.minutes + '분' : ''].filter(Boolean).join(' · '))}</span>
      </span>
      <span class="sm-read">${e ? '<span class="sm-dot eon" title="은우 시청"></span>' : ''}${j ? '<span class="sm-dot jiu" title="지우 시청"></span>' : ''}</span>
    </button>`;
  }).join('');
}
/* 영상 시트 제목 아래 — 시리즈에 속한 영상이면 시리즈 대표(전체 보기)로 가는 버튼 */
function videoSeriesLinkHtml(v, head) {
  if (!head || head.id === v.id) return '';
  return `<button type="button" class="bi-series-link" id="biVideoSeriesLink" data-head="${esc(head.id)}">` +
    `<span class="bsl-ico">🎬</span><span class="bsl-name">${esc(head.title)}</span><span class="bsl-go">전체 보기 ›</span></button>`;
}

function filteredVideos() {
  const q = queryTokens(ui.q);
  const out = [];
  for (const v of allVideos()) {
    /* 시리즈 개별 편은 기본 목록에서 빼고 대표 카드 안에 보여 준다 (검색어가 있으면 통합검색에서 그대로 찾는다) */
    if (!q.length && isVideoSeriesMember(v)) continue;
    /* 단계 칩·OTT 필터는 목록을 거르고(서로 조합), 검색어를 넣으면 고른 칩과 상관없이 전체 영상에서 찾는다 */
    if (!q.length && ui.cat && (v.stage || '') !== ui.cat) continue;
    if (!q.length && ui.videoOtt && !videoOttMatches(v, ui.videoOtt)) continue;
    if (q.length && !matchesVideoQuery(v, q)) continue;
    out.push(v);
  }
  return out;
}

function videoCard(v, opts) {
  const el = document.createElement('button');
  /* 영상 시리즈 대표(Home Alone·Harry Potter 등)도 최대 3편 포스터를 계단식으로 겹쳐 보여 준다.
     앞표지·겹침 포스터는 시리즈 상세 목차(videoSeriesMembers 순서)의 1·2·3번째 영상 포스터를 쓰고,
     구성원에 포스터가 없을 때만 대표 자신의 v.cover 로 폴백한다 (2026-12-30). */
  const vsFront = isVideoSeriesEntry(v) ? videoSeriesFrontCover(v) : '';
  const isVS = !!vsFront;
  el.className = 'book vid' + (isVS ? ' is-series' : '');
  el.onclick = () => openVideoInfo(v);
  const meta = [v.stage || '', v.minutes ? `${v.minutes}분` : ''].filter(Boolean).join(' · ');
  /* opts.mark — 통합 검색 카드: 장르까지 한 줄 더 */
  const extra = opts && opts.mark ? (v.categories || []).join(' · ') : '';
  const ottPills = videoOttPillsHtml(v);
  const covHtml = isVS
    ? seriesStackHtml(vsFront, videoSeriesBackCovers(v), seriesBadgeLabel(videoSeriesMembers(v).length, '편'), '')
    : `<div class="cov">${videoCoverImg(v)}</div>`;
  el.innerHTML = `
    ${covHtml}
    <div class="tt">${esc(v.title)}</div>
    <div class="lv${ottPills ? ' vmeta' : ''}">${ottPills ? `<span class="vmeta-t">${esc(meta || '영어영상')}</span>${ottPills}` : esc(meta || '영어영상')}</div>
    ${extra ? `<div class="lv lv2">${esc(extra)}</div>` : ''}`;
  return el;
}

let currentVideoList = [];
function renderLibVideos(reset) {
  const grid = $('#bookGrid');
  if (!grid) return;
  if (reset) { ui.shown = 0; currentVideoList = filteredVideos(); grid.innerHTML = ''; }
  const slice = currentVideoList.slice(ui.shown, ui.shown + ui.pageSize);
  const frag = document.createDocumentFragment();
  for (const v of slice) frag.appendChild(videoCard(v));
  grid.appendChild(frag);
  ui.shown += slice.length;
  $('#btnMore').hidden = ui.shown >= currentVideoList.length;
  const shown = Math.min(ui.shown, currentVideoList.length);
  const ottLabel = ui.videoOtt ? ((VIDEO_OTT_FILTERS.find(f => f.key === ui.videoOtt) || {}).label || '') : '';
  $('#libCount').textContent = `${ottLabel && !ui.q ? ottLabel + ' ' : ''}${ui.cat && !ui.q ? ui.cat + ' ' : ''}영어영상 ${currentVideoList.length.toLocaleString()}편 중 ${shown.toLocaleString()}편 표시`;
}

/* 영상 시트 포스터 — 못 불러오면 🎬 자리 표시로 바꾼다 */
function infoVideoCover(v) {
  /* 시리즈 대표 상세 시트도 카드와 같은 목차 첫 편 포스터를 쓴다 (없으면 v.cover 폴백) */
  const c = isVideoSeriesEntry(v) ? videoSeriesFrontCover(v) : (v && v.cover);
  if (c) return `<img loading="lazy" src="${esc(coverUrl(c))}" alt="" onerror="onInfoCoverError(this)">`;
  return '<div class="info-cov-ph">🎬</div>';
}

function openVideoInfo(v, opts) {
  if (!v) return;
  const isSeries = isVideoSeriesEntry(v);
  const members = isSeries ? videoSeriesMembers(v) : [];
  const canTapSeries = members.length > 0;
  const head = videoSeriesHeadOf(v);
  const sBars = isSeries ? { e: videoSeriesProgress(v, 'eunwoo'), j: videoSeriesProgress(v, 'jiu') } : null;
  const logsBy = { eunwoo: videoStreamLogs('eunwoo', v), jiu: videoStreamLogs('jiu', v) };
  const latestOf = (w) => {
    let best = (logsBy[w][0] || {}).date || '';
    if (canTapSeries) {
      for (const m of members) {
        const l = videoStreamLogs(w, m)[0];
        if (l && String(l.date) > String(best)) best = l.date;
      }
    }
    return best;
  };

  /* 은우·지우 시청 현황 — 시리즈 대표는 편수(N/6편), 개별 영상은 본 횟수 */
  const statusHtml = ['eunwoo', 'jiu'].map(w => {
    const list = logsBy[w];
    const s = sBars ? (w === 'eunwoo' ? sBars.e : sBars.j) : null;
    let state;
    if (s) {
      state = s.members ? `시청 ${s.read}/${s.total}편` : (s.read ? '일부 시청 (시리즈)' : '아직 안 봄');
    } else {
      state = list.length ? `시청 ${list.length}회` : '아직 안 봄';
    }
    const recent = latestOf(w);
    const hasAny = list.length > 0 || !!(s && s.read);
    return `<div class="bi-child${hasAny ? ' on' : ''}">
      <span class="bi-who ${w === 'eunwoo' ? 'eon' : 'jiu'}">${whoName(w)}</span>
      <span class="bi-state">${state}</span>
      ${recent ? `<span class="bi-last">최근 ${fmtDate(recent)}</span>` : ''}
    </div>`;
  }).join('');

  /* 이 영상 자체에 남긴 흘려듣기 기록(기존 v0278 직접 기록 포함) — 날짜 · 본 시간 · 별점 */
  const allLogs = [...logsBy.eunwoo, ...logsBy.jiu].sort((a, b) => String(b.date).localeCompare(String(a.date)));
  const logHtml = allLogs.length
    ? '<div class="log-items">' + allLogs.map(r => `
      <div class="log-item">
        <span class="w ${r.who === 'eunwoo' ? 'eon' : 'jiu'}">${whoName(r.who)}</span>
        <span>${fmtDate(r.date)} (${String(r.date).slice(0, 4)})</span>
        <span>${r.min ? r.min + '분' : ''}</span>
        <span style="color:#8a8a8a">${r.rate ? '★'.repeat(r.rate) : ''}</span>
      </div>`).join('') + '</div>'
    : (canTapSeries ? '' : '<p class="hint">아직 시청 기록이 없어요.</p>');

  /* 시리즈 대표 — 개별 영상 목록과 시리즈 전체 시청 현황(책 시리즈 상세 시트와 같은 모양) */
  const sMemberHtml = canTapSeries
    ? `<div id="biSeriesMembers" class="sm-wrap"><div class="sm-head">시리즈 개별 영상 <b>${members.length}편</b></div><div class="sm-list">${videoSeriesMemberRowsHtml(members)}</div></div>`
    : '';
  const seriesNote = sBars
    ? (sBars.e.members
      ? `<div class="bi-series">${videoSeriesBars(v, true)}<span>이 시리즈는 모두 <b>${sBars.e.total}편</b> — 은우 <b>${sBars.e.read}편</b> · 지우 <b>${sBars.j.read}편</b> 시청</span></div>${sMemberHtml}`
      : `<div class="bi-series">${videoSeriesBars(v, true)}<span>개별 편 목록이 없어 시청 비율은 알 수 없어요.</span></div>`)
    : '';

  const ottText = videoOttText(v);
  const rows = [
    ['단계', v.stage || ''],
    ['러닝타임', v.minutes ? `${v.minutes}분` : ''],
    ['등급', v.rating || ''],
    ['장르', (v.categories || []).join(', ')],
    ['공개 연도', v.year ? `${v.year}년` : '']
  ].filter(r => r[1]);
  const sub = v.titleKo && v.titleKo !== v.title ? v.titleKo : '';
  $('#sheet').innerHTML = `
    <div class="result-head">
      ${canTapSeries ? `<button type="button" class="bi-tap-cover" id="biSeriesTapCover" aria-label="시리즈 개별 영상 목록 보기">${infoVideoCover(v)}</button>` : infoVideoCover(v)}
      <div>
        ${canTapSeries
          ? `<button type="button" class="t bi-tap-title" id="biSeriesTapTitle" aria-label="${esc(v.title)} — 시리즈 개별 영상 목록 보기">${esc(v.title)}</button>`
          : `<div class="t">${esc(v.title)}</div>`}
        ${sub ? `<div class="a">${esc(sub)}</div>` : ''}
        <div class="badge">${esc([v.stage || '단계 없음', v.minutes ? `${v.minutes}분` : '', ottText].filter(Boolean).join(' · '))}</div>
      </div>
    </div>
    ${videoSeriesLinkHtml(v, head)}
    ${rows.length ? `<div class="bi-table">${rows.map(([k, val]) =>
      `<div class="bi-row"><span class="bi-k">${k}</span><span class="bi-v">${esc(val)}</span></div>`).join('')}</div>` : ''}
    <div class="bi-read">
      <div class="bi-read-title">시청 기록</div>
      ${statusHtml}
      ${seriesNote}
      ${logHtml}
    </div>
    <p class="bi-note">잠수네 영어영상 정보예요. 본 시간은 <b>책벌레 > 흘려듣기</b>에서 남길 수 있어요.</p>
    <div class="row gap" style="margin-top:16px">
      <button class="btn primary" id="dStreamGo" style="flex:2">흘려듣기에서 기록</button>
      <button class="btn" id="dClose" style="flex:1">닫기</button>
    </div>`;
  $('#modal').hidden = false;
  const sheetEl = $('#sheet'); if (sheetEl) sheetEl.scrollTop = 0;
  $('#dClose').onclick = closeDetail;
  $('#dStreamGo').onclick = () => goRecordStream(v.id);
  navPushSheet('video', v.id, v);
  const vsl = $('#sheet #biVideoSeriesLink');
  if (vsl) vsl.onclick = () => { const h = VIDEOS.find(x => x.id === vsl.dataset.head); if (h) openVideoInfo(h, { scrollSeries: true }); };
  $$('#sheet .sm-row').forEach(el => { el.onclick = () => { const m = VIDEOS.find(x => x.id === el.dataset.vid); if (m) openVideoInfo(m); }; });
  /* 시리즈 대표 영상: 표지나 제목을 다시 누르면 아래의 개별 영상 목록으로 스크롤 */
  if (canTapSeries) {
    const tapSeries = () => scrollSheetToSeries(true);
    const tc = $('#sheet #biSeriesTapCover'); if (tc) tc.onclick = tapSeries;
    const tt = $('#sheet #biSeriesTapTitle'); if (tt) tt.onclick = tapSeries;
    if (opts && opts.scrollSeries) requestAnimationFrame(() => scrollSheetToSeries(true));
  }
}

/* 영상 시트에서 바로 책벌레 > 흘려듣기 기록 카드로 이동 */
function streamDetailFrom(v) {
  return {
    id: v.id || '', title: v.title || '', stage: v.stage || '',
    cover: v.cover || '', rating: v.rating || '',
    minutes: v.minutes || 0, category: (v.categories && v.categories[0]) || '',
    year: v.year || '',
    date: ui.lastBugDate || todayStr(), rate: 0,
    min: (v.minutes || ui.lastStreamMin || 30)
  };
}
function goRecordStream(vid) {
  const v = findVideo(vid);
  if (!v) return;
  closeDetail();
  ui.bugTab = 'stream';
  ui.bugSub = 'input';
  ui.histEdit = null;
  ui.histPage = 1;
  ui.bookDetail = null;
  ui.chalEdit = false;
  ui.streamDetail = streamDetailFrom(v);
  showView('scan');
  try { window.scrollTo({ top: 0 }); } catch (e) {}
}

/* ============================================================ 책나무 · 수학문제집 탭 (2026-12-22)
   잠수네 수학문제집 단계표(MATHBOOKS, 초·중·고 281권)를 책과 같은 4열 그리드로 본다.
   칩은 초등·중등·고등·전체, 검색은 이 탭 안에서 수학 목록만 찾는다.
   카드를 누르면 문제집 정보 시트(openMathInfo)가 열리고, 풀이 기록은 책벌레와 같은
   읽음 기록 저장소(Store.state.reads, bid=m####)에 남겨 카드·시트의 빨강·초록 점으로 보인다. */
function mathSchoolOf(m) { return (m && (m.school || m.scope)) || ''; }
function mathAreaOf(m) { return (m && m.area) || ''; }

function filteredMathBooks() {
  const q = queryTokens(ui.q);
  const out = [];
  for (const m of MATHBOOKS) {
    /* 검색어가 있으면 고른 학교급과 상관없이 전체 문제집에서 찾는다 */
    if (!q.length && ui.cat && mathSchoolOf(m) !== ui.cat) continue;
    if (q.length && !matchesMathQuery(m, q)) continue;
    out.push(m);
  }
  return out;
}

function mathTextCoverHtml(m, cls) {
  return textCoverHtml({ title: m ? m.title : '' }, cls);
}
function mathCoverHtml(m, cls) {
  if (m && m.cover) return `<img loading="lazy" src="${esc(coverUrl(m.cover))}" alt="" data-mid="${esc(m.id || '')}"${cls ? ` data-cls="${esc(cls)}"` : ''} onerror="onMathCoverError(this)">`;
  return mathTextCoverHtml(m, cls);
}
window.onMathCoverError = function (img) {
  const m = MATH_BY_ID.get(img.dataset.mid || '');
  const d = document.createElement('div');
  d.innerHTML = mathTextCoverHtml(m || { title: '' }, img.dataset.cls || '');
  const tc = d.firstElementChild;
  if (tc && img.parentNode) img.parentNode.replaceChild(tc, img);
  else img.style.visibility = 'hidden';
};
function mathDots(m) {
  const e = hasRead(m.id, 'eunwoo'), j = hasRead(m.id, 'jiu');
  if (!e && !j) return '';
  return `<span class="dots">${e ? '<span class="dot eon"></span>' : ''}${j ? '<span class="dot jiu"></span>' : ''}</span>`;
}
function mathCard(m) {
  const el = document.createElement('button');
  el.className = 'book math';
  el.dataset.mid = m.id || '';
  el.onclick = () => openMathInfo(m);
  const area = mathAreaOf(m);
  const meta = [mathSchoolOf(m), area && area !== '기본' ? area : '', m.step || ''].filter(Boolean).join(' · ');
  el.innerHTML = `
    <div class="cov">${mathCoverHtml(m)}${mathDots(m)}</div>
    <div class="tt">${esc(m.title)}</div>
    <div class="lv">${esc(meta)}</div>
    <div class="lv lv2">${esc(m.publisher || '')}</div>`;
  return el;
}

/* 수학문제집 구역(단계) 정보 — math.json 의 section(예: '1단계'·'연산/1단계'·'개념/1단계')과 sec(PDF 순서) (2026-12-22) */
function mathSecInfo(m) {
  const school = mathSchoolOf(m) || '';
  let sec = m && m.section;
  if (!sec) {
    const path = (m && m.path) || '';
    sec = (school && path.indexOf(school + '/') === 0) ? path.slice(school.length + 1) : ((m && m.step) || '');
  }
  const parts = String(sec).split('/');
  return {
    order: (m && typeof m.sec === 'number') ? m.sec : 999,
    school,
    area: parts.length > 1 ? parts[0] : '',
    step: parts[parts.length - 1] || (m && m.step) || ''
  };
}

let currentMathList = [];
function renderLibMath(reset) {
  const grid = $('#bookGrid');
  if (!grid) return;
  const q = ui.q && ui.q.trim();
  if (reset) { ui.shown = 0; currentMathList = filteredMathBooks(); grid.innerHTML = ''; }
  const frag = document.createDocumentFragment();
  if (q) {
    /* 검색 중에는 구역 없이 검색 결과만 그리드로 */
    for (const m of currentMathList) frag.appendChild(mathCard(m));
  } else {
    /* 초등/중등/고등 — 단계(구역)마다 위클리 카드(.wk-week) 모양 하나로 묶는다 (2026-12-22)
       카드 위쪽에 표지 썸네일 가로 줄, 아래에 단계 배지 · 제목 · 출판사 한 줄씩 */
    const showSchool = !ui.cat;
    const groups = [];
    const gmap = new Map();
    for (const m of currentMathList) {
      const si = mathSecInfo(m);
      let g = gmap.get(si.order);
      if (!g) { g = { si, items: [] }; gmap.set(si.order, g); groups.push(g); }
      g.items.push(m);
    }
    for (const g of groups) {
      const si = g.si;
      const card = document.createElement('div');
      card.className = 'wk-week math-sec-card';
      card.dataset.sec = String(si.order);
      card.dataset.area = si.area;
      card.dataset.step = si.step;

      const head = document.createElement('div');
      head.className = 'wk-week-head math-card-head';
      head.innerHTML = (showSchool ? `<span class="msh-school">${esc(si.school)}</span>` : '') +
        (si.area ? `<span class="msh-area">${esc(si.area)}</span>` : '') +
        `<span class="msh-step">${esc(si.step)}</span>` +
        `<span class="wk-count">${g.items.length}권</span>`;
      card.appendChild(head);

      const covers = document.createElement('div');
      covers.className = 'wk-covers math-covers';
      for (const m of g.items) {
        const cb = document.createElement('button');
        cb.type = 'button';
        cb.className = 'wk-cover';
        cb.title = m.title;
        cb.innerHTML = mathCoverHtml(m) + mathDots(m);
        cb.onclick = () => openMathInfo(m);
        covers.appendChild(cb);
      }
      card.appendChild(covers);

      const rows = document.createElement('div');
      rows.className = 'wk-rows math-rows';
      for (const m of g.items) {
        const row = document.createElement('button');
        row.type = 'button';
        row.className = 'wk-row math-row';
        row.dataset.mid = m.id || '';
        const badge = si.area ? `${si.area} ${si.step}` : si.step;
        row.innerHTML = `<span class="math-badge">${esc(badge)}</span>` +
          `<span class="wk-title">${esc(m.title)}${mathDots(m)}</span>` +
          `<span class="math-pub">${esc(m.publisher || '')}</span>`;
        row.onclick = () => openMathInfo(m);
        rows.appendChild(row);
      }
      card.appendChild(rows);
      frag.appendChild(card);
    }
  }
  grid.appendChild(frag);
  ui.shown = currentMathList.length;
  $('#btnMore').hidden = true;
  const n = currentMathList.length;
  if (q) $('#libCount').textContent = `‘${q}’ 수학문제집 검색 — ${n.toLocaleString()}권`;
  else if (ui.cat) $('#libCount').textContent = `${ui.cat} 수학문제집 ${n.toLocaleString()}권`;
  else $('#libCount').textContent = `수학문제집 ${n.toLocaleString()}권`;
}

function mathReadStateHtml(m) {
  const rs = (m.id ? readsOf(m.id) : []).slice().sort(cmpReadDesc);
  return ['eunwoo', 'jiu'].map(w => {
    const list = rs.filter(r => r.who === w);
    const last = list.find(r => r.date);
    return `<div class="bi-child${list.length ? ' on' : ''}">
      <span class="bi-who ${w === 'eunwoo' ? 'eon' : 'jiu'}">${whoName(w)}</span>
      <span class="bi-state">${list.length ? `풀이 ${list.length}회` : '아직 기록 없음'}</span>
      ${last ? `<span class="bi-last">최근 ${fmtDate(last.date)}</span>` : ''}
    </div>`;
  }).join('');
}

function openMathInfo(m) {
  if (!m) return;
  const id = m.id || '';
  const school = mathSchoolOf(m), area = mathAreaOf(m);
  const rows = [
    ['학교급', school ? `${school} 수학문제집` : ''],
    ['영역', area],
    ['단계', m.step || ''],
    ['분류', m.path || ''],
    ['출판사', m.publisher || ''],
    ['ISBN', m.isbn13 || '']
  ].filter(r => r[1]);
  $('#sheet').innerHTML = `
    <div class="result-head">
      ${mathCoverHtml(m, 'big')}
      <div>
        <div class="t">${esc(m.title)}</div>
        <div class="a">${esc(m.publisher || '')}${area ? ' · ' + esc(area) : ''}</div>
        <div class="badge">${esc(school || '수학')} 수학문제집${m.step ? ' · ' + esc(m.step) : ''}</div>
      </div>
    </div>
    ${rows.length ? `<div class="bi-table">${rows.map(([k, val]) =>
      `<div class="bi-row"><span class="bi-k">${k}</span><span class="bi-v">${esc(val)}</span></div>`).join('')}</div>` : ''}
    <div class="bi-read">
      <div class="bi-read-title">풀이 기록</div>
      ${mathReadStateHtml(m)}
    </div>
    <p class="bi-note">잠수네 수학문제집 단계표 기준이에요. 풀이 기록은 책벌레의 읽음 기록과 같은 기록함에 남겨요.</p>
    <div class="row gap" style="margin-top:14px">
      <button class="btn primary" id="mSolveE" style="flex:1">은우 풀이</button>
      <button class="btn primary" id="mSolveJ" style="flex:1">지우 풀이</button>
    </div>
    <div class="row gap" style="margin-top:8px">
      <button class="btn" id="dClose" style="flex:1">닫기</button>
    </div>`;
  $('#modal').hidden = false;
  const sheetEl = $('#sheet'); if (sheetEl) sheetEl.scrollTop = 0;
  $('#dClose').onclick = closeDetail;
  navPushSheet('math', id, m);
  const mark = (who) => {
    if (!id) return;
    const res = addRead(id, who, todayStr());
    toast(res.dup ? `${whoName(who)} 오늘 ${m.title} 풀이 기록이 이미 있어요`
      : `${whoName(who)} ${m.title} 풀이 기록을 남겼어요`);
    refreshAfterChange();
    openMathInfo(m);
  };
  $('#mSolveE').onclick = () => mark('eunwoo');
  $('#mSolveJ').onclick = () => mark('jiu');
}

/* ---------- 책나무 바코드 스캔 (조회 전용) ----------
   찍은 ISBN 을 목록 → 온라인(카카오·Google Books·Open Library) 순으로 찾아
   도서 정보 시트(openBookInfo)를 바로 연다. 읽음 기록은 책벌레에서만 남긴다. */
let libScanToken = 0;
function libScanMsg(html, kind) {
  const el = $('#libScanMsg');
  if (!el) return;
  if (!html) { el.hidden = true; el.innerHTML = ''; return; }
  el.hidden = false;
  el.className = 'lib-scan-msg' + (kind ? ' ' + kind : '');
  el.innerHTML = html;
}
async function handleLibIsbn(isbn) {
  const token = ++libScanToken;
  const local = findBookByIsbn(isbn);
  if (local) {
    libScanMsg(`${esc(local.title)} — 목록에서 찾았어요.`, 'ok');
    openBookInfo(local.id || local);
    return;
  }
  libScanMsg(`<span class="online-spin"></span>ISBN ${esc(isbn)} 도서 정보를 찾는 중…`);
  let info = null;
  try { info = await lookupByIsbn(isbn); } catch (e) { console.warn(e); }
  if (token !== libScanToken) return;
  const match = info ? findSimilar(info.title, info.author) : null;
  if (match) {
    if (info.pages) rememberBookPages(match.id, info.pages);
    libScanMsg(`${esc(match.title)} — 잠수네 목록에서 찾았어요.`, 'ok');
    openBookInfo(match.id);
    return;
  }
  if (info && info.title) {
    libScanMsg(`${esc(info.title)} — 목록에 없는 책이에요. (${esc(info.source || '온라인')})`, 'warn');
    openBookInfo(onlineBookView({ ...info, isbn13: isbn }));
    return;
  }
  libScanMsg(`ISBN ${esc(isbn)} 정보를 찾지 못했어요. 책벌레 탭에서 새 책으로 등록할 수 있어요.`, 'warn');
}

/* ============================================================ 책나무 · 위클리 Plan/월/주차 보기 */
const WK_MONTH_EN = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];
const WK_SUB_RE = /^(\d{1,2})월\s*·\s*Plan\s*(\d+)\s*·\s*(\d)주차$/;
let WK_INDEX = null;

function weeklyIndex() {
  if (WK_INDEX) return WK_INDEX;
  const idx = new Map();
  for (const b of allBooks()) {
    for (const a of (b.appearances || [])) {
      if (!a || !a.category || a.category.indexOf('위클리') < 0) continue;
      const m = WK_SUB_RE.exec(a.substage || '');
      if (!m) continue;
      if (!idx.has(a.category)) idx.set(a.category, []);
      idx.get(a.category).push({ book: b, month: +m[1], plan: +m[2], week: +m[3] });
    }
  }
  WK_INDEX = idx;
  return idx;
}

function weeklyMode() {
  if (!ui.cat || ui.cat.indexOf('위클리') < 0) return false;
  if (ui.q && ui.q.trim()) return false;          // 검색 중에는 일반 목록
  return weeklyIndex().has(ui.cat);
}

function wkReadOk(b) {
  if (!ui.read) return true;
  const e = hasRead(b.id, 'eunwoo'), j = hasRead(b.id, 'jiu');
  if (ui.read === 'read') return e || j;
  if (ui.read === 'unread') return !e && !j;
  if (ui.read === 'eunwoo') return e;
  if (ui.read === 'jiu') return j;
  if (ui.read === 'both') return e && j;
  return true;
}

/* ============================================================ ~ 시리즈 진행 막대
 * 제목이 `~ 시리즈` 로 끝나는 책은 잠수네처럼 은우(빨강)·지우(초록) 세로 막대 두 개로 보여 준다.
 *  - 개별 권수가 목록에 있으면(Zack Files 처럼) 읽은 권수 / 전체 권수 비율로 채운다.
 *  - 개별 권수가 없으면 읽은 시리즈만 일부(28%)로 보여 주고, 다 읽은 것처럼 꽉 채우지 않는다.
 */
const SERIES_TAIL_RE = /\s*시리즈\s*$/;
/* '난 책읽기가 좋아 시리즈: 1단계', 'Branches 시리즈: Dragon Masters' 처럼
   제목 가운데에 '시리즈:' 로 단계·이름을 붙인 항목도 같은 시리즈 막대표로 본다. */
function isSeriesEntry(b) {
  if (!(b && b.title)) return false;
  const t = String(b.title).trim();
  if (SERIES_TAIL_RE.test(t)) return true;
  return /시리즈\s*:/.test(t.replace(/\s*[\(（].*$/, ''));
}

/* 시리즈 구성원 정렬 (2026-12-29) — 제목 속 권/편 번호(#01, 01권, 1편, Part 1, Vol.1, Book 1)를
   뽑아 숫자 오름차순으로 먼저 정렬하고, 번호가 없으면 한국어 자연 정렬(localeCompare numeric)한다. */
function seriesOrderNum(title) {
  const t = String(title || '');
  const m = t.match(/#\s*0*(\d+)/) ||
    t.match(/(?:^|[\s:])0*(\d{1,2})\s*[:\-–—(]/) ||
    t.match(/(?:^|[\s(,\[])(\d+)\s*(?:권|편|부)(?:[\s),\]·:]|$)/) ||
    t.match(/\bPart\s*0*(\d+)/i) || t.match(/\bVol(?:ume)?\.?\s*0*(\d+)/i) || t.match(/\bBook\s*0*(\d+)/i);
  return m ? parseInt(m[1], 10) : null;
}
function compareSeriesItems(a, b) {
  const ta = String((a && a.title) || ''), tb = String((b && b.title) || '');
  const na = seriesOrderNum(ta), nb = seriesOrderNum(tb);
  if (na !== null || nb !== null) {
    if (na === null) return 1;
    if (nb === null) return -1;
    if (na !== nb) return na - nb;
  }
  return ta.localeCompare(tb, 'ko', { numeric: true, sensitivity: 'base' });
}
function sortSeriesBookIds(ids) {
  return ids.slice().sort((ia, ib) => {
    const a = (typeof bookOf === 'function' && bookOf(ia)) || { title: String(ia) };
    const b = (typeof bookOf === 'function' && bookOf(ib)) || { title: String(ib) };
    return compareSeriesItems(a, b);
  });
}

let SERIES_MEMBERS = null;   // 시리즈 책 id -> 개별 권 id 배열
function seriesMembers(b) {
  if (!SERIES_MEMBERS) {
    SERIES_MEMBERS = new Map();
    const list = allBooks();
    const entries = list.filter(isSeriesEntry).map(s => ({
      id: s.id,
      base: normLoose(String(s.title).replace(SERIES_TAIL_RE, '')),
      /* seriesExact: 제목 앞글자 매칭 없이 series 로 직접 연결된 책만 그 시리즈 권으로 본다 (2026-12-28)
         — '해리포터 시리즈'(b19984)에 같은 앞글자의 다른 책 '해리포터 사이언스'(b08810)가 딸려 들어가지 않게 */
      exact: !!s.seriesExact
    })).filter(e => e.base && e.base.length >= 2);
    for (const e of entries) SERIES_MEMBERS.set(e.id, []);
    /* 같은 앞 두 글자를 가진 시리즈만 비교해서 빠르게 찾는다 */
    const byHead = new Map();
    for (const e of entries) {
      const h = e.base.slice(0, 2);
      if (!byHead.has(h)) byHead.set(h, []);
      byHead.get(h).push(e);
    }
    for (const x of list) {
      if (isSeriesEntry(x)) continue;
      /* books.json 의 series 로 시리즈에 직접 넣은 책은 제목 앞글자로 또 넣지 않는다
         (Horrid Henry 본편과 Early Reader 처럼 같은 앞글자를 쓰는 판본이 두 시리즈에 겹치지 않게, 2026-12-12) */
      if (x.series && SERIES_MEMBERS.has(x.series)) continue;
      const t = normLoose(x.title);
      if (t.length < 2) continue;
      const cands = byHead.get(t.slice(0, 2));
      if (!cands) continue;
      let best = null;
      for (const e of cands) {
        if (e.exact) continue;
        if (e.base.length > t.length || !t.startsWith(e.base)) continue;
        if (!best || e.base.length > best.base.length) best = e;
      }
      if (best && best.id !== x.id) SERIES_MEMBERS.get(best.id).push(x.id);
    }
    /* books.json 의 series 필드로 직접 연결한 개별 권 (예: Zack Files 31권) */
    for (const x of list) {
      if (!x.series || !SERIES_MEMBERS.has(x.series)) continue;
      const arr = SERIES_MEMBERS.get(x.series);
      if (arr.indexOf(x.id) === -1) arr.push(x.id);
    }
    /* 구성원 순서 정렬 (2026-12-29) */
    for (const [k, arr] of SERIES_MEMBERS) SERIES_MEMBERS.set(k, sortSeriesBookIds(arr));
  }
  return SERIES_MEMBERS.get(b.id) || [];
}

/* 책이 속한 시리즈 머리 찾기 — books.json 의 series 로 직접 연결됐거나,
   제목이 시리즈 앞글자로 시작해 seriesMembers 에 들어간 책 (2026-12-21). */
let SERIES_HEAD_OF = null;
function seriesHeadOf(b) {
  if (!b) return null;
  if (b.series) { const h = bookOf(b.series); if (h) return h; }
  if (!SERIES_HEAD_OF) {
    SERIES_HEAD_OF = new Map();
    for (const h of allBooks()) {
      if (!isSeriesEntry(h)) continue;
      for (const id of seriesMembers(h)) if (!SERIES_HEAD_OF.has(id)) SERIES_HEAD_OF.set(id, h.id);
    }
  }
  const hid = SERIES_HEAD_OF.get(b.id);
  return hid ? bookOf(hid) : null;
}

/* 책 정보 시트 제목 아래 — 시리즈에 속한 책이면 시리즈 이름 버튼을 눌러 시리즈 목록으로 간다 */
function seriesLinkHtml(b, head, btnId) {
  if (!head || head.id === b.id) return '';
  return `<button type="button" class="bi-series-link" id="${btnId || 'biSeriesLink'}" data-head="${esc(head.id)}">` +
    `<span class="bsl-ico">📚</span><span class="bsl-name">${esc(head.title)}</span><span class="bsl-go">전체 보기 ›</span></button>`;
}

/* 시리즈 개별 책 목록(.sm-list) 안의 줄들 — 도서 정보 시트와 책벌레 입력 카드가 함께 쓴다 */
function seriesMemberRowsHtml(memberIds) {
  return memberIds.map(id => {
    const m = bookOf(id);
    if (!m) return '';
    const e = hasRead(id, 'eunwoo'), j = hasRead(id, 'jiu');
    return `<button type="button" class="sm-row" data-mid="${esc(id)}">
      <span class="sm-cov">${coverImg(m)}</span>
      <span class="sm-main">
        <span class="sm-tt">${esc(m.title)}</span>
        <span class="sm-lv">${esc([formatLevel(m.level) || '', m.kind || ''].filter(Boolean).join(' · '))}</span>
      </span>
      <span class="sm-read">${e ? '<span class="sm-dot eon" title="은우 읽음"></span>' : ''}${j ? '<span class="sm-dot jiu" title="지우 읽음"></span>' : ''}</span>
    </button>`;
  }).join('');
}

/* 시리즈 대표 책 정보 시트에서 표지·제목을 다시 누르면 개별 책 목록으로 스크롤 */
function scrollSheetToSeries(flash) {
  const t = $('#sheet #biSeriesMembers');
  if (!t) return;
  try { t.scrollIntoView({ behavior: 'smooth', block: 'start' }); } catch (e) { t.scrollIntoView(); }
  if (flash) { t.classList.remove('sm-flash'); void t.offsetWidth; t.classList.add('sm-flash'); }
}

/* 한 아이의 시리즈 진행률 { members, read, total, pct } */
function seriesProgress(b, who) {
  const members = seriesMembers(b);
  if (members.length) {
    let read = members.filter(id => hasRead(id, who)).length;
    /* 시리즈 항목 자체에만 읽음 표시가 있으면 1권으로 친다 */
    if (!read && hasRead(b.id, who)) read = 1;
    const total = members.length;
    const pct = read === 0 ? 0 : Math.max(12, Math.min(100, Math.round(read / total * 100)));
    return { members: true, read, total, pct };
  }
  const read = hasRead(b.id, who) ? 1 : 0;
  return { members: false, read, total: 0, pct: read ? 28 : 0 };
}

function seriesBars(b, inline) {
  const e = seriesProgress(b, 'eunwoo'), j = seriesProgress(b, 'jiu');
  const label = w => (w.members ? `${w.read}/${w.total}권` : (w.read ? '일부 읽음' : '아직 안 읽음'));
  const tip = `은우 ${label(e)} · 지우 ${label(j)} (시리즈)`;
  const track = (pct, cls) => `<span class="sb-track ${cls}"><i style="height:${pct}%"></i></span>`;
  return `<span class="sbars${inline ? ' inline' : ''}" role="img" title="${esc(tip)}" aria-label="${esc(tip)}">` +
    track(e.pct, 'eon') + track(j.pct, 'jiu') + '</span>';
}

function wkDots(b, inline) {
  if (isSeriesEntry(b)) return seriesBars(b, inline);
  const e = hasRead(b.id, 'eunwoo'), j = hasRead(b.id, 'jiu');
  if (!e && !j) return '';
  return `<span class="dots">${e ? '<span class="dot eon"></span>' : ''}${j ? '<span class="dot jiu"></span>' : ''}</span>`;
}

/* ============================================================ 시리즈 카드 표지 — 최대 3권 계단식 겹침 + `시리즈 · N권` 배지 (2026-12-28)
   preview2 시안: 1권 표지가 왼쪽 위(front), 2·3권 표지가 오른쪽 아래로 계단식(back1·back2)으로 겹쳐 보인다.
   배지(.series-badge)는 왼쪽 위, 은우·지우 표시(.sbars/.dots)는 오른쪽 위에 두어 서로 겹치지 않게 한다. */
function seriesBadgeLabel(count, unit) {
  return count > 0 ? `시리즈 · ${count}${unit}` : '시리즈';
}
function stackImgHtml(cover) {
  if (!cover) return '';
  return `<img loading="lazy" src="${esc(coverUrl(cover))}" alt="" onerror="this.style.visibility='hidden'">`;
}
function seriesStackHtml(frontCover, backCovers, badge, marks) {
  const b1 = (backCovers && backCovers[0]) || '';
  const b2 = (backCovers && backCovers[1]) || '';
  return `<div class="cov-stack">` +
    (b2 ? `<div class="cov-layer back2">${stackImgHtml(b2)}</div>` : '') +
    (b1 ? `<div class="cov-layer back1">${stackImgHtml(b1)}</div>` : '') +
    `<div class="cov-layer front">${stackImgHtml(frontCover)}</div>` +
    `<span class="series-badge">${esc(badge)}</span>` + (marks || '') +
    `</div>`;
}
/* 시리즈 대표 표지 (2026-12-30) — 상세 시트의 시리즈 목차(seriesMemberRowsHtml)와 같은 seriesMembers(b) 순서에서
   표지가 있는 첫 번째 책(m.cover)을 앞표지로 쓴다. 구성원에 표지가 하나도 없을 때만 대표 자신의 b.cover 로 폴백. */
function seriesFrontCover(b) {
  if (!b) return '';
  if (!isSeriesEntry(b)) return b.cover || '';
  for (const id of seriesMembers(b)) {
    const m = bookOf(id);
    if (m && m.cover) return m.cover;
  }
  return b.cover || '';
}
/* 뒤에 겹칠 2·3권 — 같은 목차 순서에서 앞표지 다음으로 표지가 있는 책들 */
function seriesBackCovers(b) {
  const out = [];
  const front = seriesFrontCover(b);
  for (const id of seriesMembers(b)) {
    const m = bookOf(id);
    if (!m || !m.cover || m.cover === front) continue;
    if (out.indexOf(m.cover) === -1) out.push(m.cover);
    if (out.length >= 2) break;
  }
  return out;
}
/* 영어영상 시리즈 앞포스터 — 상세 시트 목차(videoSeriesMembers 순서)의 첫 번째 포스터 있는 편, 없으면 v.cover 폴백 */
function videoSeriesFrontCover(v) {
  if (!v) return '';
  if (!isVideoSeriesEntry(v)) return v.cover || '';
  for (const m of videoSeriesMembers(v)) {
    if (m && m.cover) return m.cover;
  }
  return v.cover || '';
}
function videoSeriesBackCovers(v) {
  const out = [];
  const front = videoSeriesFrontCover(v);
  for (const m of videoSeriesMembers(v)) {
    if (!m || !m.cover || m.cover === front) continue;
    if (out.indexOf(m.cover) === -1) out.push(m.cover);
    if (out.length >= 2) break;
  }
  return out;
}
/* .book 카드(책나무 목록·통합검색·영어영상): 시리즈면 .cov 대신 3권 겹침 .cov-stack
   대표 자신에 cover 가 없어도 구성원 표지가 있으면 겹침 카드로 보여 준다 */
function bookCoverHtml(b) {
  if (isSeriesEntry(b)) {
    const front = seriesFrontCover(b);
    if (front) {
      return { series: true, html: seriesStackHtml(front, seriesBackCovers(b),
        seriesBadgeLabel(seriesMembers(b).length, '권'), wkDots(b)) };
    }
    /* 표지 없는 시리즈 대표(2026-12-30): 텍스트 표지 위에도 총 권수 배지를 붙인다 */
    return { series: false, html: `<div class="cov has-series-badge">${coverImg(b)}${wkDots(b)}<span class="series-badge">${esc(seriesBadgeLabel(seriesMembers(b).length, '권'))}</span></div>` };
  }
  return { series: false, html: `<div class="cov">${coverImg(b)}${wkDots(b)}</div>` };
}
/* 위클리·베스트 카드 안 작은 표지(.wk-cover) */
function wkCoverHtml(b) {
  if (isSeriesEntry(b)) {
    const front = seriesFrontCover(b);
    if (front) {
      return { series: true, html: seriesStackHtml(front, seriesBackCovers(b),
        seriesBadgeLabel(seriesMembers(b).length, '권'), wkDots(b)) };
    }
    /* 표지 없는 시리즈 대표(2026-12-30): 텍스트 표지 위에도 총 권수 배지를 붙인다 */
    return { series: false, html: coverImg(b) + wkDots(b) +
      `<span class="series-badge">${esc(seriesBadgeLabel(seriesMembers(b).length, '권'))}</span>` };
  }
  return { series: false, html: coverImg(b) + wkDots(b) };
}

function renderWeeklyPlan() {
  const cat = ui.cat;
  const all = weeklyIndex().get(cat) || [];
  const months = [...new Set(all.map(e => e.month))].sort((a, b) => a - b);
  const plans = [...new Set(all.map(e => e.plan))].sort((a, b) => a - b);
  const curM = new Date().getMonth() + 1;
  if (months.indexOf(ui.wkMonth) < 0) ui.wkMonth = months.indexOf(curM) >= 0 ? curM : months[0];
  if (plans.indexOf(ui.wkPlan) < 0) ui.wkPlan = plans[0];

  // Plan 탭
  const pb = $('#wkPlans');
  pb.innerHTML = '';
  for (const p of plans) {
    const n = all.filter(e => e.plan === p && e.month === ui.wkMonth).length;
    const btn = document.createElement('button');
    btn.className = 'wk-plan' + (p === ui.wkPlan ? ' on' : '');
    btn.textContent = `Plan ${p}`;
    btn.setAttribute('aria-pressed', p === ui.wkPlan ? 'true' : 'false');
    btn.dataset.plan = p;
    btn.dataset.count = n;
    btn.onclick = () => { ui.wkPlan = p; renderWeeklyPlan(); };
    pb.appendChild(btn);
  }

  // 월 스트립
  const mb = $('#wkMonths');
  mb.innerHTML = '';
  for (const m of months) {
    const btn = document.createElement('button');
    btn.className = 'wk-month' + (m === ui.wkMonth ? ' on' : '');
    btn.innerHTML = `<b>${m}</b><span>${WK_MONTH_EN[m - 1] || ''}</span>`;
    btn.dataset.month = m;
    btn.onclick = () => { ui.wkMonth = m; renderWeeklyPlan(); };
    mb.appendChild(btn);
  }
  const onM = mb.querySelector('.wk-month.on');
  if (onM) mb.scrollLeft = Math.max(0, onM.offsetLeft - mb.clientWidth / 2 + onM.clientWidth / 2);

  // 선택한 (Plan · 월)의 책
  let entries = all.filter(e => e.plan === ui.wkPlan && e.month === ui.wkMonth);
  /* 2027-01-02: 상단 권수는 시리즈 대표 카드를 빼고 실제 낱권만 센다 (카드 표시는 그대로) */
  const total = entries.filter(e => !isSeriesEntry(e.book)).length;
  if (ui.level) entries = entries.filter(e => e.book.level === ui.level);
  entries = entries.filter(e => wkReadOk(e.book));
  const leafN = entries.filter(e => !isSeriesEntry(e.book)).length;

  const weekNums = [...new Set(entries.map(e => e.week))].sort((a, b) => a - b);
  const sortFn = (a, b) => {
    if (ui.sort === 'title') return a.book.title.localeCompare(b.book.title, 'ko');
    if (ui.sort === 'level') return cmpLevel(a.book.level || '', b.book.level || '');
    if (ui.sort === 'recent') {
      const last = x => { const rs = readsOf(x.book.id).filter(r => r.date); return rs.length ? rs[0].date : ''; };
      return last(b).localeCompare(last(a));
    }
    return 0;
  };

  const box = $('#wkWeeks');
  box.innerHTML = '';

  $('#libCount').textContent = `${labelOfCat(cat)} · Plan ${ui.wkPlan} · ${ui.wkMonth}월 — ${leafN}권` +
    (leafN !== total ? ` (전체 ${total}권 중)` : '');

  if (!entries.length) {
    const p = document.createElement('p');
    p.className = 'wk-empty';
    p.textContent = ui.level || ui.read
      ? '선택한 조건에 맞는 책이 이 달에는 없어요.'
      : `${ui.wkMonth}월 Plan ${ui.wkPlan}에는 등록된 책이 없어요.`;
    box.appendChild(p);
    return;
  }

  for (const w of weekNums) {
    const list = entries.filter(e => e.week === w).sort(sortFn);
    if (!list.length) continue;
    const card = document.createElement('div');
    card.className = 'wk-week';

    const head = document.createElement('div');
    head.className = 'wk-week-head';
    head.innerHTML = `<span class="wk-num">${w}</span><span class="wk-unit">주차</span>` +
      `<span class="wk-count">${list.length}권</span>`;
    head.setAttribute('aria-label', `${w}주차 ${list.length}권`);
    card.appendChild(head);

    const covers = document.createElement('div');
    covers.className = 'wk-covers';
    for (const e of list) {
      const cb = document.createElement('button');
      const cv = wkCoverHtml(e.book);
      cb.className = 'wk-cover' + (cv.series ? ' is-series' : '');
      cb.title = e.book.title;
      cb.innerHTML = cv.html;
      cb.onclick = () => openDetail(e.book.id);
      covers.appendChild(cb);
    }
    card.appendChild(covers);

    const rows = document.createElement('div');
    rows.className = 'wk-rows';
    for (const e of list) {
      const b = e.book;
      const row = document.createElement('button');
      row.className = 'wk-row';
      const meta = [b.level || '', b.field || ''].filter(Boolean).join(' ');
      row.innerHTML = `<span class="wk-meta">${esc(meta || '단계 미정')}</span>` +
        `<span class="wk-title">${esc(b.title)}</span>` + wkDots(b, true);
      row.onclick = () => openDetail(b.id);
      rows.appendChild(row);
    }
    card.appendChild(rows);
    box.appendChild(card);
  }
}

/* ============================================================ 책나무 · 베스트 5권씩 표지+목록 보기 */
const BEST_RANK_RE = /^베스트\s*(\d+)위$/;
const BEST_PER_PAGE = 10;            // 한 번에 10묶음(50권)씩 그린다
let BEST_INDEX = null;               // cat -> Map(bookId -> {rank, score})

function bestIndex(cat) {
  if (!BEST_INDEX) BEST_INDEX = new Map();
  if (BEST_INDEX.has(cat)) return BEST_INDEX.get(cat);
  const m = new Map();
  for (const b of allBooks()) {
    for (const a of (b.appearances || [])) {
      if (!a || a.category !== cat) continue;
      const r = BEST_RANK_RE.exec(a.substage || '');
      const sc = a.score != null && a.score !== '' ? +a.score : 0;
      m.set(b.id, { rank: r ? +r[1] : 0, score: isNaN(sc) ? 0 : sc });
    }
  }
  BEST_INDEX.set(cat, m);
  return m;
}

function bestMode() {
  if (!ui.cat || ui.cat.indexOf('베스트') < 0) return false;
  if (ui.q && ui.q.trim()) return false;        // 검색 중에는 일반 목록
  return true;
}

function bestCard(items, g, idx) {
  const card = document.createElement('div');
  card.className = 'wk-week bst-group';

  const first = idx.get(items[0].id) || {};
  const last = idx.get(items[items.length - 1].id) || {};
  const ranked = ui.sort === 'default' && first.rank && last.rank;
  const n0 = g * 5 + 1, n1 = g * 5 + items.length;
  const range = ranked
    ? (first.rank === last.rank ? `${first.rank}위` : `${first.rank}–${last.rank}위`)
    : (n0 === n1 ? `${n0}` : `${n0}–${n1}`);

  const head = document.createElement('div');
  head.className = 'wk-week-head bst-head';
  head.innerHTML = `<span class="bst-range">${range}</span><span class="wk-count">${items.length}권</span>`;
  card.appendChild(head);

  const covers = document.createElement('div');
  covers.className = 'wk-covers bst-covers';
  for (const b of items) {
    const cb = document.createElement('button');
    const cv = wkCoverHtml(b);
    cb.className = 'wk-cover' + (cv.series ? ' is-series' : '');
    cb.title = b.title;
    cb.innerHTML = cv.html;
    cb.onclick = () => openDetail(b.id);
    covers.appendChild(cb);
  }
  card.appendChild(covers);

  const rows = document.createElement('div');
  rows.className = 'wk-rows bst-rows';
  for (const b of items) {
    const m = idx.get(b.id) || {};
    const meta = [b.level || '', b.field || ''].filter(Boolean).join(' ');
    const score = m.score ? `<span class="bst-score">(${m.score})</span>` : '';
    /* 2027-01-02: 음원 배지(오더블·스토리텔·에픽)가 있는 책은 제목 아래에 배지 칩을 한 줄 더 둔다 */
    const aud = audioBadgesHtml(b);
    const title = `<span class="wk-title">${esc(b.title)}${score}</span>`;
    const row = document.createElement('button');
    row.className = 'wk-row bst-row' + (aud ? ' has-audio' : '');
    row.innerHTML = `<span class="wk-meta">${esc(meta || '단계 미정')}</span>` +
      (aud ? `<span class="wk-main">${title}${aud}</span>` : title) + wkDots(b, true);
    row.onclick = () => openDetail(b.id);
    rows.appendChild(row);
  }
  card.appendChild(rows);
  return card;
}

function renderBest(reset) {
  const cat = ui.cat;
  const idx = bestIndex(cat);
  const list = filteredBooks();
  const total = list.length;
  const groups = Math.ceil(total / 5);
  const box = $('#wkWeeks');

  if (reset) { ui.shown = 0; ui.bestShown = 0; box.innerHTML = ''; }
  if (!ui.bestShown) ui.bestShown = 0;

  if (!total) {
    ui.bestShown = 0;
    $('#btnMore').hidden = true;
    const p = document.createElement('p');
    p.className = 'wk-empty';
    p.textContent = ui.level || ui.read ? '선택한 조건에 맞는 책이 없어요.' : '등록된 책이 없어요.';
    box.appendChild(p);
    $('#libCount').textContent = `${labelOfCat(cat)} — 0권`;
    return;
  }

  const from = ui.bestShown;
  const to = Math.min(groups, from + BEST_PER_PAGE);
  const frag = document.createDocumentFragment();
  for (let g = from; g < to; g++) frag.appendChild(bestCard(list.slice(g * 5, g * 5 + 5), g, idx));
  box.appendChild(frag);
  ui.bestShown = to;

  $('#btnMore').hidden = to >= groups;
  /* 2027-01-02: 상단 권수는 시리즈 대표 카드(isSeriesEntry)를 빼고 실제 낱권만 센다 (카드·순위 표시는 그대로) */
  $('#libCount').textContent = `${labelOfCat(cat)} — ${leafBookCount(list).toLocaleString()}권 중 ` +
    `${leafBookCount(list.slice(0, to * 5)).toLocaleString()}권 표시`;
}

/* opts.mark — 통합 검색 카드: 종류·영역까지 한 줄 더 보여 준다 */
function bookCard(b, opts) {
  const el = document.createElement('button');
  const cov = bookCoverHtml(b);
  el.className = 'book' + (cov.series ? ' is-series' : '');
  el.onclick = () => openDetail(b.id);
  const extra = opts && opts.mark ? [b.kind, b.field].filter(Boolean).join(' · ') : '';
  el.innerHTML = `
    ${cov.html}
    <div class="tt">${esc(b.title)}</div>
    <div class="lv">${esc(formatLevel(b.level) || '')}${b.level && b.category ? ' · ' : ''}${esc(shortCat(b.category))}</div>
    ${extra ? `<div class="lv lv2">${esc(extra)}</div>` : ''}`;
  return el;
}
function shortCat(c) {
  if (!c) return '';
  if (c === '직접 등록') return '직접 등록';
  return labelOfCat(c);
}
/* 표지 없는 책 — 빨간 책 이모지 대신 제목이 바로 보이는 텍스트 표지 카드 (2026-12-21).
   제목이 `~ 시리즈` 면 '시리즈' 꼬리표를, `제목 (시리즈명)` 이면 괄호 안을 작은 줄로 나눠 담는다. */
function coverTitleParts(title) {
  let t = String(title == null ? '' : title).trim();
  let sub = '', tag = false;
  if (/\s*시리즈\s*$/.test(t)) {
    t = t.replace(/\s*시리즈\s*$/, '').trim(); sub = '시리즈'; tag = true;
  } else {
    const m = t.match(/^(.*?)\s*\(([^()]+)\)\s*$/);
    if (m && m[1].trim()) { t = m[1].trim(); sub = m[2].trim(); }
  }
  return { t: t || sub || '제목 없음', sub, tag };
}
function textCoverHtml(b, cls) {
  const p = coverTitleParts(b && b.title);
  const sub = !p.sub ? '' : (p.tag
    ? '<span class="tcov-s tcov-tag">시리즈</span>'
    : `<span class="tcov-s">${esc(p.sub)}</span>`);
  return `<div class="tcov${p.tag ? ' is-series' : ''}${cls ? ' ' + cls : ''}" aria-hidden="true"><span class="tcov-in">` +
    `<span class="tcov-t">${esc(p.t)}</span>${sub}</span></div>`;
}
function coverImg(b, cls) {
  /* 시리즈 대표는 어디에 보여도 시리즈 목차 첫 책 표지(없으면 b.cover 폴백) — bookCoverHtml·infoCover 와 같은 규칙 (2026-12-30) */
  const c = (b && isSeriesEntry(b)) ? seriesFrontCover(b) : (b && b.cover);
  if (c) return `<img loading="lazy" src="${esc(coverUrl(c))}" alt="" data-bid="${esc(b.id || '')}"${cls ? ` data-cls="${esc(cls)}"` : ''} onerror="onBookCoverError(this)">`;
  return textCoverHtml(b, cls);
}
/* 표지를 불러오지 못한 책도 제목 텍스트 표지로 바꾼다 */
window.onBookCoverError = function (img) {
  const b = bookOf(img.dataset.bid || '');
  const d = document.createElement('div');
  d.innerHTML = textCoverHtml(b || { title: '' }, img.dataset.cls || '');
  const tc = d.firstElementChild;
  if (tc && img.parentNode) img.parentNode.replaceChild(tc, img);
  else img.style.visibility = 'hidden';
};
function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

/* ============================================================ 상세 시트 */
/* 책나무·통계처럼 책벌레 밖에서 책을 눌렀을 때는 도서 정보만 보여 준다.
   읽음 기록(완독·읽는 중·횟수 추가) 입력은 책벌레 탭에서만 한다. */
function openDetail(id) {
  if (ui.view !== 'scan') { openBookInfo(id); return; }
  const b = bookOf(id);
  if (!b) return;
  const rs = readsOf(id);
  const rend = (r) => `
    <div class="log-item">
      <span class="w ${r.who === 'eunwoo' ? 'eon' : 'jiu'}">${whoName(r.who)}</span>
      <span>${r.seed && !r.date ? '기존 읽음 표시' : fmtDate(r.date) + (r.date ? ` (${r.date.slice(0, 4)})` : '')}</span>
      <span>${r.rating ? '★'.repeat(r.rating) : ''}</span>
      <span style="color:#8a8a8a">${esc(r.memo || '')}</span>
      <button class="rm" data-rid="${r.rid}" title="삭제">×</button>
    </div>`;
  const apps = (b.appearances || []).length > 1
    ? `<p class="hint">이 책은 ${b.appearances.map(a => esc(a.category)).filter((v, i, a) => a.indexOf(v) === i).join(', ')} 에 들어 있습니다.</p>` : '';
  const sHead = seriesHeadOf(b);

  $('#sheet').innerHTML = `
    <div class="result-head">
      ${coverImg(b, 'big')}
      <div>
        <div class="t">${esc(b.title)}</div>
        <div class="a">${esc(b.author || '저자 미상')}</div>
        <div class="badge">${esc(shortCat(b.category))}${b.level ? ' · ' + esc(formatLevel(b.level)) : ''}</div>
        ${b.substage ? `<div class="stage-line">${esc(b.substage)}</div>` : ''}
        ${b.isbn13 ? `<div class="stage-line" style="color:#8a8a8a">ISBN ${esc(b.isbn13)}</div>` : ''}
      </div>
    </div>
    ${seriesLinkHtml(b, sHead)}
    ${apps}
    <div class="read-form">
      <div class="who-row">
        <button class="who-btn ${hasRead(id, 'eunwoo') ? 'eon' : ''}" data-who="eunwoo">
          은우 읽음<span class="cnt">${rs.filter(r => r.who === 'eunwoo').length}회</span></button>
        <button class="who-btn ${hasRead(id, 'jiu') ? 'jiu' : ''}" data-who="jiu">
          지우 읽음<span class="cnt">${rs.filter(r => r.who === 'jiu').length}회</span></button>
      </div>
      <div class="field">
        <label>읽은 날짜 · 반복해서 읽었으면 여러 번 남겨 주세요</label>
        <div class="row gap">
          <input type="date" class="input" id="dDate" value="${todayStr()}" max="${todayStr()}">
          <button class="btn small" id="dAddBoth">둘 다</button>
        </div>
      </div>
      <div class="field">
        <label>별점</label>
        <div class="stars" id="dStars">${[1, 2, 3, 4, 5].map(i => `<span data-v="${i}">★</span>`).join('')}</div>
      </div>
      <div class="field">
        <label>한줄 메모</label>
        <input class="input" id="dMemo" placeholder="재밌었어요 / 어려워했어요 …">
      </div>
      ${rs.length ? '<div class="log-items">' + rs.map(rend).join('') + '</div>' : '<p class="hint">아직 읽은 기록이 없어요.</p>'}
    </div>
    <div class="row gap" style="margin-top:16px">
      <button class="btn" id="dClose" style="flex:1">닫기</button>
    </div>`;

  $('#modal').hidden = false;
  navPushSheet('detail', id, b);

  let stars = 0;
  $$('#dStars span').forEach(s => {
    s.onclick = () => {
      stars = +s.dataset.v;
      $$('#dStars span').forEach(x => x.classList.toggle('on', +x.dataset.v <= stars));
    };
  });

  const add = (who) => {
    const date = $('#dDate').value || todayStr();
    const memo = $('#dMemo').value.trim();
    const res = addRead(id, who, date, { rating: stars, memo });
    toast(readToast(res, who, date));
    refreshAfterChange();
    openDetail(id);
  };
  $$('#sheet .who-btn').forEach(btn => { btn.onclick = () => add(btn.dataset.who); });
  $('#dAddBoth').onclick = () => { const d = $('#dDate').value || todayStr(); addRead(id, 'eunwoo', d, { rating: stars, memo: $('#dMemo').value.trim() }); addRead(id, 'jiu', d, { rating: stars, memo: $('#dMemo').value.trim() }); toast('은우·지우 둘 다 남겼어요'); refreshAfterChange(); openDetail(id); };
  $$('#sheet .rm').forEach(b2 => {
    b2.onclick = (e) => { e.stopPropagation(); removeRead(b2.dataset.rid); refreshAfterChange(); openDetail(id); };
  });
  const dl1 = $('#sheet #biSeriesLink');
  if (dl1) dl1.onclick = () => openBookInfo(dl1.dataset.head, { scrollSeries: true });
  $('#dClose').onclick = closeDetail;
}
/* 책나무·통계용 도서 정보 시트 — 조회 전용(표지·제목·단계·저자·출판사·쪽수·코스/주차·읽은 여부)
   opts.scrollSeries: 시리즈 대표를 열자마자 개별 책 목록까지 스크롤한다 ('전체 보기'로 들어올 때) */
function openBookInfo(idOrBook, opts) {
  const b = (idOrBook && typeof idOrBook === 'object') ? idOrBook : bookOf(idOrBook);
  if (!b) return;
  const id = b.id || '';
  const rs = id ? readsOf(id) : [];
  const pagesNum = bookPagesNum(b);
  const apps = b.appearances || [];
  const cats = [...new Set([b.category, ...apps.map(a => a.category)].filter(Boolean))];
  const subs = [...new Set([b.substage, ...apps.map(a => a.substage)].filter(Boolean))];
  const sBars = isSeriesEntry(b) ? { e: seriesProgress(b, 'eunwoo'), j: seriesProgress(b, 'jiu') } : null;
  const sHead = seriesHeadOf(b);

  const statusHtml = ['eunwoo', 'jiu'].map(w => {
    const list = rs.filter(r => r.who === w).sort(cmpReadDesc);
    const last = list.find(r => r.date);
    let state;
    if (sBars) {
      const s = w === 'eunwoo' ? sBars.e : sBars.j;
      state = s.members ? `읽음 ${s.read}/${s.total}권`
        : (s.read ? '일부 읽음 (시리즈)' : '아직 안 읽음');
    } else {
      state = list.length ? `읽음 ${list.length}회` : '아직 안 읽음';
    }
    return `<div class="bi-child${(list.length || (sBars && (w === 'eunwoo' ? sBars.e : sBars.j).read)) ? ' on' : ''}">
      <span class="bi-who ${w === 'eunwoo' ? 'eon' : 'jiu'}">${whoName(w)}</span>
      <span class="bi-state">${state}</span>
      ${last ? `<span class="bi-last">최근 ${fmtDate(last.date)}</span>` : (list.length ? '<span class="bi-last">기존 읽음 표시</span>' : '')}
    </div>`;
  }).join('');

  // 날짜가 있는 기록만 아래 목록에 붙인다. 날짜 없는 '기존 읽음 표시'는 위 요약 줄이 이미 보여 주므로 중복 표시하지 않는다.
  const dated = rs.filter(r => r.date).sort(cmpReadDesc);
  const logHtml = dated.length
    ? '<div class="log-items">' + dated.map(r => `
      <div class="log-item">
        <span class="w ${r.who === 'eunwoo' ? 'eon' : 'jiu'}">${whoName(r.who)}</span>
        <span>${fmtDate(r.date)} (${r.date.slice(0, 4)})</span>
        <span>${r.rating ? '★'.repeat(r.rating) : ''}</span>
        <span style="color:#8a8a8a">${esc(r.memo || '')}</span>
      </div>`).join('') + '</div>'
    : (rs.length ? '' : '<p class="hint">아직 읽은 기록이 없어요.</p>');

  /* ~ 시리즈 — 개별 권수가 있으면 몇 권 중 몇 권인지, 없으면 일부 읽음으로만 안내.
     시리즈 표지를 누르면 시리즈에 묶인 개별 책 목록을 스크롤 리스트로 보여 주고, 누르면 그 책 정보가 열린다 (2026-12-21). */
  const sMemberIds = sBars ? seriesMembers(b) : [];
  const canTapSeries = !!(sBars && sMemberIds.length);
  const sMembersHtml = canTapSeries
    ? `<div id="biSeriesMembers" class="sm-wrap"><div class="sm-head">시리즈 개별 책 <b>${sMemberIds.length}권</b></div><div class="sm-list">${seriesMemberRowsHtml(sMemberIds)}</div></div>`
    : '';
  const seriesNote = sBars
    ? (sBars.e.members
      ? `<div class="bi-series">${seriesBars(b, true)}<span>이 시리즈는 모두 <b>${sBars.e.total}권</b> — 은우 <b>${sBars.e.read}권</b> · 지우 <b>${sBars.j.read}권</b> 읽음</span></div>${sMembersHtml}`
      : `<div class="bi-series">${seriesBars(b, true)}<span>개별 권수가 목록에 없어 읽은 비율은 알 수 없어요 — 읽은 시리즈는 <b>일부 읽음</b>으로만 표시합니다.</span></div>`)
    : '';

  /* 한글책의 영어 원서 제목(titleEn, 영어책 열)·영어책의 한글 번역 제목(koTitle, 번역서 열)을 상세 정보 맨 위에 눈에 띄게 표시 (2026-12-24) */
  const titleEnTxt = b.titleEn ? ((b.levelEn ? `[${b.levelEn}] ` : '') + b.titleEn) : '';
  /* 연결된 반대 언어 책이 목록에 있으면 제목을 눌러 그 책 정보로 넘어갈 수 있게 한다 (2026-12-30) */
  const linkKoBook = (b.koTitle && !isKoBook(b)) ? findLinkedLanguageBook(b, 'ko') : null;
  const linkEnBook = (b.titleEn && isKoBook(b)) ? findLinkedLanguageBook(b, 'en') : null;
  const rows = [
    ['한글책', b.koTitle || ''],
    ['영어책', titleEnTxt],
    ['단계', b.level ? formatLevel(b.level) : ''],
    ['종류', b.kind || cats.map(shortCat).join(', ')],
    ['주차', subs.join(' · ')],
    ['영역', b.field || ''],
    ['출판사', b.publisher || ''],
    ['쪽수', pagesNum ? `${pagesNum.toLocaleString()}쪽` : ''],
    ['ISBN', b.isbn13 || '']
  ].filter(r => r[1]);
  /* 2027-01-02: 음원 배지가 있는 책만 '음원' 행 — 오더블·스토리텔·에픽 링크(새 탭) */
  const audioLinks = audioLinksHtml(b);
  if (audioLinks) rows.push(['음원', '', audioLinks]);

  $('#sheet').innerHTML = `
    <div class="result-head">
      ${canTapSeries ? `<button type="button" class="bi-tap-cover" id="biSeriesTapCover" aria-label="시리즈 개별 책 목록 보기">${infoCover(b)}</button>` : infoCover(b)}
      <div>
        ${canTapSeries
          ? `<button type="button" class="t bi-tap-title" id="biSeriesTapTitle" aria-label="${esc(b.title)} — 시리즈 개별 책 목록 보기">${esc(b.title)}</button>`
          : `<div class="t">${esc(b.title)}</div>`}
        <div class="a">${esc(b.author || '저자 미상')}${b.publisher ? ' · ' + esc(b.publisher) : ''}</div>
        <div class="badge">${b.onlineSource ? `🌐 ${esc(b.onlineSource)}` : esc(shortCat(b.category))}</div>
      </div>
    </div>
    ${seriesLinkHtml(b, sHead)}
    ${rows.length ? `<div class="bi-table">${rows.map(([k, v, linkHtml]) => {
      const linked = k === '영어책' ? linkEnBook : (k === '한글책' ? linkKoBook : null);
      const valHtml = linkHtml
        ? linkHtml
        : linked
        ? `<button type="button" class="bi-link-book" data-link="${esc(linked.id)}" aria-label="${esc(v)} — ${k === '영어책' ? '영어책' : '한글책'} 상세 보기"><span class="blb-t">${esc(v)}</span><span class="blb-go" aria-hidden="true">›</span></button>`
        : esc(v);
      const rowCls = k === '영어책' ? ' bi-row-en' : (k === '한글책' ? ' bi-row-ko' : (k === '음원' ? ' bi-row-audio' : ''));
      return `<div class="bi-row${rowCls}"><span class="bi-k">${k}</span><span class="bi-v">${valHtml}</span></div>`;
    }).join('')}</div>` : ''}
    <div class="bi-read">
      <div class="bi-read-title">읽은 기록</div>
      ${statusHtml}
      ${seriesNote}
      ${logHtml}
    </div>
    ${b.onlineSource ? `<p class="bi-note">🌐 ${esc(b.onlineSource)}에서 찾은 책이에요 — 아직 우리 목록에는 없어요. 책벌레 탭에서 같은 검색어로 찾으면 이 책을 등록하고 읽은 기록을 남길 수 있어요.</p>` : ''}
    <p class="bi-note">도서 정보 조회 화면이에요. 읽음 기록 입력은 <b>책벌레</b> 탭에서 할 수 있어요.</p>
    ${isCustomBook(b) ? `<div class="bi-custom-actions" id="biCustomActions">
      <span class="bi-custom-tag">직접 등록한 책</span>
      <button type="button" class="btn small" id="biCustomEdit">정보 수정</button>
      <button type="button" class="btn small bi-custom-del" id="biCustomDel">삭제</button>
    </div>` : ''}
    <div class="row gap" style="margin-top:16px">
      <button class="btn" id="dClose" style="flex:1">닫기</button>
    </div>`;

  $('#modal').hidden = false;
  const sheetEl = $('#sheet'); if (sheetEl) sheetEl.scrollTop = 0;
  $('#dClose').onclick = closeDetail;
  navPushSheet('book', id || ('title:' + b.title), b);
  const sl = $('#sheet #biSeriesLink');
  if (sl) sl.onclick = () => openBookInfo(sl.dataset.head, { scrollSeries: true });
  $$('#sheet .sm-row').forEach(el => { el.onclick = () => openBookInfo(el.dataset.mid); });
  $$('#sheet .bi-link-book').forEach(el => { el.onclick = () => openBookInfo(el.dataset.link); });
  /* 직접 등록한 책 — 정보 수정 / 삭제 (2027-01-02) */
  const biCe = $('#sheet #biCustomEdit'); if (biCe) biCe.onclick = () => openCustomEdit(id, 'info');
  const biCd = $('#sheet #biCustomDel'); if (biCd) biCd.onclick = () => deleteCustomBook(id, 'info');
  /* 시리즈 대표 책: 표지나 제목을 다시 누르면 아래의 시리즈 개별 책 목록으로 스크롤 (2026-12-21) */
  if (canTapSeries) {
    const tapSeries = () => scrollSheetToSeries(true);
    const tc = $('#sheet #biSeriesTapCover'); if (tc) tc.onclick = tapSeries;
    const tt = $('#sheet #biSeriesTapTitle'); if (tt) tt.onclick = tapSeries;
    if (opts && opts.scrollSeries) requestAnimationFrame(() => scrollSheetToSeries(true));
  }
}

/* 도서 정보 시트 표지 — 못 불러오면 제목 텍스트 표지로 바꾼다(빈 칸이 남지 않게) */
window.onInfoCoverError = function (img) {
  const b = bookOf(img.dataset.bid || '');
  const d = document.createElement('div');
  d.innerHTML = textCoverHtml(b || { title: '' }, 'big');
  const tc = d.firstElementChild;
  if (tc && img.parentNode) img.parentNode.replaceChild(tc, img);
};
function infoCover(b) {
  /* 시리즈 대표 상세 시트 표지도 카드와 같은 목차 첫 책 표지(없으면 b.cover 폴백)로 통일 */
  const c = isSeriesEntry(b) ? seriesFrontCover(b) : (b && b.cover);
  if (c) return `<img loading="lazy" src="${esc(coverUrl(c))}" alt="" data-bid="${esc(b.id || '')}" onerror="onInfoCoverError(this)">`;
  return textCoverHtml(b, 'big');
}

/* ============================================================ 뒤로 가기 (2026-12-31)
   요청: 시트 안에서 다른 책·영상으로 넘어가거나 탭을 옮길 때마다 히스토리를 쌓아
   플로팅 ‹ 뒤로 버튼과 안드로이드 폰 뒤로가기(popstate)가 같은 스택으로 되돌아간다.
   - 시트가 열려 있고 이전 시트가 있으면 → 이전 시트 복귀 (시리즈 대표 ↔ 낱권, 한글책 ↔ 영어책)
   - 시트가 열려 있고 이전 시트가 없으면 → 시트 닫기
   - 시트가 닫혀 있고 탭/화면 히스토리가 있으면 → 이전 탭/화면 복귀
   - 돌아갈 곳이 없어도 플로팅 버튼은 첫 화면부터 항상 보인다(2026-12-31 "첫화면부터 보이게해줘").
     그때 navGoBack()은 아무 일도 하지 않는 안전한 no-op이고, 잠금 화면에서는 CSS가 숨긴다. */
const NAV = { ready: false, stack: [], restoring: false };

function updateBackBtn() {
  const btn = $('#floatingBackBtn');
  if (!btn) return;
  btn.hidden = false;
}

function navPushSheet(type, id, ref) {
  if (!NAV.ready || NAV.restoring) return;
  const cur = NAV.stack[NAV.stack.length - 1] || null;
  const sid = String(id == null ? '' : id);
  if (cur && cur.sheet && cur.sheet.type === type && cur.sheet.id === sid) { updateBackBtn(); return; }
  NAV.stack.push({ view: (cur && cur.view) || ui.view, sheet: { type, id: sid, ref } });
  try { history.pushState({ nj: NAV.stack.length }, ''); } catch (e) {}
  updateBackBtn();
}

function navAfterViewChange(name) {
  if (!NAV.ready || NAV.restoring) return;
  const cur = NAV.stack[NAV.stack.length - 1] || null;
  if (!cur) { NAV.stack.push({ view: name, sheet: null }); return; }
  if (cur.sheet) {
    /* 시트가 열린 채 다른 화면으로 넘어간 경우(예: 흘려듣기 기록) — 그 화면을 첫 기점으로 다시 쌓는다 */
    NAV.stack = [{ view: name, sheet: null }];
    try { history.replaceState({ nj: 1 }, ''); } catch (e) {}
    updateBackBtn();
    return;
  }
  if (cur.view === name) return;
  NAV.stack.push({ view: name, sheet: null });
  try { history.pushState({ nj: NAV.stack.length }, ''); } catch (e) {}
  updateBackBtn();
}

function navInitHistory() {
  try { history.replaceState({ nj: 1 }, ''); } catch (e) {}
  NAV.stack = [{ view: ui.view, sheet: null }];
  NAV.ready = true;
  updateBackBtn();
}

function hideSheetOnly() { $('#modal').hidden = true; }

function navRestoreLoc(loc) {
  if (!loc) return;
  NAV.restoring = true;
  try {
    if (loc.view && loc.view !== ui.view) showView(loc.view);
    const s = loc.sheet;
    if (!s) { hideSheetOnly(); return; }
    if (s.type === 'video' && s.ref) openVideoInfo(s.ref);
    else if (s.type === 'math' && s.ref) openMathInfo(s.ref);
    else if (s.type === 'detail' && s.ref) openDetail(s.id);
    else if (s.type === 'book') {
      const b = s.ref || bookOf(s.id);
      if (b) openBookInfo(b); else hideSheetOnly();
    }
  } finally { NAV.restoring = false; }
  updateBackBtn();
}

/* 플로팅 ‹ 뒤로 버튼·안드로이드 뒤로가기 → 같은 동작 */
function navGoBack() {
  if (NAV.stack.length > 1) { history.back(); return; }
  if ($('#modal') && !$('#modal').hidden) closeDetail();
  updateBackBtn();
}

window.addEventListener('popstate', () => {
  if (!NAV.ready) return;
  if (NAV.stack.length > 1) {
    NAV.stack.pop();
    navRestoreLoc(NAV.stack[NAV.stack.length - 1]);
  } else {
    hideSheetOnly();
  }
  updateBackBtn();
});

function closeDetail() {
  hideSheetOnly();
  /* 닫기 버튼·배경 탭으로 완전히 닫으면 시트 히스토리 스택을 비운다 */
  while (NAV.stack.length > 1 && NAV.stack[NAV.stack.length - 1].sheet) NAV.stack.pop();
  updateBackBtn();
}
$('#modal').addEventListener('click', e => { if (e.target.id === 'modal') closeDetail(); });
$('#floatingBackBtn') && ($('#floatingBackBtn').onclick = navGoBack);

function refreshAfterChange() {
  reindex();
  updateBookshelfCounts();
  if (ui.view === 'library') renderLibrary(true);
  if (ui.view === 'stats') renderStats();
}

function updateBookshelfCounts() {
  const reads = Store.state.reads || [];
  const koSet = new Set();
  const engSet = new Set();

  for (const r of reads) {
    const b = bookOf(r.bid);
    if (!b) continue;
    if (isKoBook(b)) koSet.add(b.id);
    else engSet.add(b.id);
  }

  const elKo = $('#shelfKoCount');
  if (elKo) elKo.textContent = koSet.size.toLocaleString();
  const elEng = $('#shelfEngCount');
  if (elEng) elEng.textContent = engSet.size.toLocaleString();
}

/* ============================================================ 통계 */
/* 통계 구분(전체·영어책·한글책)에 맞춰 읽은 기록을 고른다.
   집중듣기·흘려듣기는 읽은 기록이 아니라 학습노트에서 따로 모은다. */
function statsReads() {
  const rs = Store.state.reads.filter(r => ui.who === 'all' || r.who === ui.who);
  const wantKo = ui.statCat === 'korean';
  return rs.filter(r => { const b = bookOf(r.bid); return b && isKoBook(b) === wantKo; });
}

/* 단계별 '보유 권수' 분모 — 선택한 구분(영어책·한글책)의 도서만 센다 */
function statBooksPool() {
  if (ui.statCat === 'korean') return BOOKS.filter(b => isKoBook(b));
  return BOOKS.filter(b => !isKoBook(b));
}

function isListenCat() { return ui.statCat === 'listen' || ui.statCat === 'stream'; }

/* 통계 구분 탭(영어책·한글책·집중듣기·흘려듣기) 버튼 상태 */
function syncStatCatSwitch() {
  $$('#statCatSwitch button').forEach(b => {
    const on = (b.dataset.cat || '') === ui.statCat;
    b.classList.toggle('on', on);
    b.setAttribute('aria-selected', on ? 'true' : 'false');
  });
}

function renderStats() {
  /* 학습 시간 통계가 선택된 상태에서 다른 경로(아이 전환·기간 변경)로 다시 그릴 때 */
  if (ui.statKind === 'time') {
    syncStatTypeSwitch();
    syncStatUnits();
    renderTimeStats();
    return;
  }
  if (!ui.statCat) ui.statCat = 'english';
  /* 2027-01-01: 상단 권수|쪽수 토글 제거 — 책단계 분석의 쪽수|권수 값(ui.statStageUnit, 기본 쪽수)을 책 통계 전체가 함께 따른다 */
  ui.statUnit = ui.statStageUnit === 'books' ? 'books' : 'pages';
  const listen = isListenCat();
  const pagesMode = !listen && ui.statUnit === 'pages';
  syncStatCatSwitch();
  syncStatUnits();
  const bu = $('#statBooksUnit'), pu = $('#statPagesUnit'), lu = $('#statListenUnit');
  if (lu) lu.hidden = !listen;
  if (bu) bu.hidden = listen || pagesMode;
  if (pu) pu.hidden = listen || !pagesMode;
  const ana = $('#statAnalysis');
  if (ana) ana.hidden = listen || !(ui.statCat === 'english' || ui.statCat === 'korean');
  const knd = $('#statKindSection');
  if (knd) knd.hidden = listen || !(ui.statCat === 'english' || ui.statCat === 'korean');
  const stg = $('#statStageSection');
  if (stg) stg.hidden = listen;
  /* 2027-01-01: 한글책 탭에서는 '한글책 종류별 보기' 카드를 맨 아래로, 영어책 탭은 맨 위 그대로 */
  const sec = $('#statBooksSection');
  if (sec && knd && stg) {
    if (ui.statCat === 'korean') {
      if (sec.lastElementChild !== knd) sec.appendChild(knd);
    } else if (knd.nextElementSibling !== stg) {
      sec.insertBefore(knd, stg);
    }
  }
  if (listen) { renderListenStats(); return; }
  const rs = statsReads();
  const dated = rs.filter(r => r.date);
  /* 서브 탭 없이 한 화면: 종류별 보기 → 책단계분석 → 기존 통계 (위→아래로 쭉) */
  renderStatKindView(rs);
  renderBookStageAnalysis();
  if (pagesMode) { renderPageStats(); return; }

  renderYearChart(rs, dated);
  renderMonthChart(dated);
  renderWeekChart(dated);
  renderStageChart();
  renderStatAnalysis(rs);
  if (ui.period) {
    renderPeriodBooks(ui.period);
  } else {
    const t = $('#periodTitle');
    if (t) t.textContent = '선택한 기간의 책';
    const box = $('#periodBooks');
    if (box) box.innerHTML = '<p class="muted">막대를 누르면 그 기간에 읽은 책이 나옵니다.</p>';
  }
}

function barEl(label, value, max, on, cls, fmt) {
  const btn = document.createElement('button');
  btn.className = 'bar' + (on ? ' on' : '') + (cls ? ' ' + cls : '');
  const h = max ? Math.max(2, Math.round(value / max * 100)) : 2;
  const nTxt = value ? (fmt ? fmt(value) : value) : '';
  btn.innerHTML = `<div class="col"><div class="fill" style="height:${h}%"></div></div>
    <div class="n">${nTxt}</div><div class="l">${esc(label)}</div>`;
  return btn;
}

/* 권수·쪽수 막대 눈금 — 최댓값을 5칸 이하의 반듯한 눈금으로 (2027-01-01)
   쪽수: 월별·주별은 250쪽 단위 우선(250·500·1000·2000·2500·5000…), 연도별·총합은 5,000쪽 단위 우선 */
function niceCountAxis(maxVal, opts) {
  const raw = Math.max(1, Math.abs(maxVal || 0));
  const o = opts || {};
  let steps;
  if (o.kind === 'pages') {
    steps = o.scope === 'year'
      ? [5000, 10000, 20000, 25000, 50000, 100000, 200000, 250000, 500000, 1000000]
      : [250, 500, 1000, 2000, 2500, 5000, 10000, 20000, 25000, 50000, 100000, 250000, 500000, 1000000];
  } else {
    steps = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000, 20000, 25000, 50000, 100000, 200000, 250000, 500000, 1000000];
  }
  let step = steps[steps.length - 1];
  for (const s of steps) { if (raw <= s * 5) { step = s; break; } }
  const top = Math.max(step, Math.ceil(raw / step) * step);
  return { step, top, div: Math.round(top / step) };
}

/* 권수·쪽수 막대 그래프 — 집중듣기·흘려듣기처럼 가로 눈금 기준선 + 왼쪽 숫자 축 (직각 막대)
   cols: [{ label, value, on, fmt, onClick }] */
function renderAxisBars(box, cols, axisOpts) {
  if (!box) return;
  const axis = niceCountAxis(Math.max(0, ...cols.map(c => c.value || 0)), axisOpts);
  const ticks = []; for (let i = 0; i <= axis.div; i++) ticks.push(i * axis.step);
  const labels = ticks.map(t => t.toLocaleString());
  const yW = Math.max(22, Math.ceil(Math.max(...labels.map(s => s.length)) * 5.6 + 4));
  box.style.setProperty('--my-w', yW + 'px');
  const grid = ticks.map(t => `<i class="mc-gl" style="bottom:${(t / axis.top * 100).toFixed(2)}%"></i>`).join('');
  const ylabs = labels.slice().reverse().map(s => `<span>${s}</span>`).join('');
  const bars = cols.map((c, i) => {
    const v = c.value || 0;
    const pct = Math.min(100, v / axis.top * 100);
    const val = v ? (c.fmt ? c.fmt(v) : v.toLocaleString()) : '';
    return `<button type="button" class="mb-col${c.on ? ' on' : ''}" data-i="${i}"><span class="mb-val">${val}</span><i class="mb-bar" style="height:${Math.max(0, pct).toFixed(1)}%"></i></button>`;
  }).join('');
  const xlabs = cols.map(c => `<span>${esc(c.label)}</span>`).join('');
  box.innerHTML = `
    <div class="mchart-grid-area">
      <div class="mchart-y">${ylabs}</div>
      <div class="mchart-plot"><div class="mchart-gridlines">${grid}</div><div class="mchart-bars">${bars}</div></div>
    </div>
    <div class="mchart-x"><span class="mchart-ygap"></span><div class="mchart-xlabels">${xlabs}</div></div>`;
  $$('button.mb-col', box).forEach((b, i) => {
    const c = cols[i];
    if (c && c.onClick) b.onclick = c.onClick;
  });
}

function renderYearChart(rs, dated) {
  const counts = new Map();
  for (const r of dated) {
    const y = r.date.slice(0, 4);
    counts.set(y, (counts.get(y) || 0) + 1);
  }
  const undated = rs.filter(r => !r.date).length;
  const years = [...counts.keys()].sort();
  const max = Math.max(1, ...counts.values());
  const box = $('#chartYear');
  box.innerHTML = '';
  const note = $('#yearNote');
  if (!years.length) {
    box.innerHTML = '<p class="hint">아직 날짜가 있는 기록이 없어요. 책을 스캔해 읽음을 남겨 보세요.</p>';
  } else {
    renderAxisBars(box, years.map(y => ({
      label: y + '년', value: counts.get(y),
      on: !!(ui.period && ui.period.kind === 'year' && ui.period.key === y),
      onClick: () => { ui.period = { kind: 'year', key: y, label: y + '년' }; renderStats(); }
    })));
  }
  if (note) {
    note.innerHTML = undated
      ? `<button class="linklike" id="seedLink">스캔 전 읽음 표시 ${undated.toLocaleString()}권</button> — 날짜가 없어 연도 통계에서 뺔습니다. 단계별 통계에는 포함됩니다.`
      : '';
    const sl = $('#seedLink');
    if (sl) sl.onclick = () => { ui.period = { kind: 'seed', key: '', label: '스캔 전 읽음 표시' }; renderStats(); };
  }
}

function renderMonthChart(dated) {
  const nav = $('#monthYearNav'), lab = $('#monthYearLab');
  /* 2027-01-01: 기본 연도 = 조회 당일의 해(CUR_YEAR). 이전 해는 ‹ › 화살표로 오간다 (고른 값은 세션 동안 유지) */
  const years = [...new Set([String(CUR_YEAR), ...dated.map(r => r.date.slice(0, 4))])].sort();
  if (!years.includes(ui.statYear)) ui.statYear = String(CUR_YEAR);
  if (lab) lab.textContent = ui.statYear + '년';
  if (nav) {
    const yi = years.indexOf(ui.statYear);
    const pv = nav.querySelector('[data-year-nav="-1"]'), nx = nav.querySelector('[data-year-nav="1"]');
    if (pv) { pv.disabled = yi <= 0; pv.onclick = () => { if (yi > 0) { ui.statYear = years[yi - 1]; renderMonthChart(dated); } }; }
    if (nx) { nx.disabled = yi >= years.length - 1; nx.onclick = () => { if (yi < years.length - 1) { ui.statYear = years[yi + 1]; renderMonthChart(dated); } }; }
  }
  const counts = Array(12).fill(0);
  for (const r of dated) if (r.date.slice(0, 4) === ui.statYear) counts[+r.date.slice(5, 7) - 1]++;
  const max = Math.max(1, ...counts);
  const box = $('#chartMonth');
  renderAxisBars(box, counts.map((v, i) => {
    const key = `${ui.statYear}-${String(i + 1).padStart(2, '0')}`;
    return {
      label: (i + 1) + '월', value: v,
      on: !!(ui.period && ui.period.kind === 'month' && ui.period.key === key),
      onClick: () => { ui.period = { kind: 'month', key, label: `${ui.statYear}년 ${i + 1}월` }; renderStats(); }
    };
  }));
}

function renderWeekChart(dated) {
  const byWeek = new Map();
  for (const r of dated) {
    const w = weekStartOf(r.date);
    byWeek.set(w, (byWeek.get(w) || 0) + 1);
  }
  const weeks = [];
  let cur = weekStartOf(todayStr());
  for (let i = 0; i < 12; i++) {
    weeks.unshift(cur);
    const d = parseDate(cur); d.setDate(d.getDate() - 7); cur = todayStr(d);
  }
  const vals = weeks.map(w => byWeek.get(w) || 0);
  const max = Math.max(1, ...vals);
  const box = $('#chartWeek');
  renderAxisBars(box, weeks.map((w, i) => {
    const d = parseDate(w);
    const label = `${d.getMonth() + 1}/${d.getDate()}`;
    return {
      label, value: vals[i],
      on: !!(ui.period && ui.period.kind === 'week' && ui.period.key === w),
      onClick: () => { ui.period = { kind: 'week', key: w, label: `${label} 주 (${w} 시작)` }; renderStats(); }
    };
  }));
}

function renderStageChart() {
  const mode = ui.stageMode;
  const rs = statsReads();
  const groups = new Map();
  const seen = new Set();
  for (const r of rs) {
    const b = bookOf(r.bid); if (!b) continue;
    const key = mode === 'level' ? (b.level || '단계 없음') : (b.category || '기타');
    if (!groups.has(key)) groups.set(key, new Set());
    groups.get(key).add(r.bid);
  }
  const total = new Map();
  const pool = statBooksPool();
  for (const b of pool) {
    const key = mode === 'level' ? (b.level || '단계 없음') : (b.category || '기타');
    total.set(key, (total.get(key) || 0) + 1);
  }
  const keys = [...groups.keys()].sort((a, b) => mode === 'level' ? cmpLevel(a, b) : (total.get(b) || 0) - (total.get(a) || 0));
  const max = Math.max(1, ...[...groups.values()].map(s => s.size));
  const box = $('#chartStage');
  box.innerHTML = '';
  const note = $('#stageNote');
  if (note) {
    const readAll = new Set(rs.map(r => r.bid)).size;
    const pct = (readAll / (pool.length || 1) * 100).toFixed(1);
    note.textContent = `${ui.statCat === 'korean' ? '한글책' : '영어책'} ${pool.length.toLocaleString()}권 중 ${readAll.toLocaleString()}권(${pct}%)을 읽었어요 · 막대는 읽은 권수 / 보유 권수`;
  }
  if (!keys.length) { box.innerHTML = '<p class="hint">아직 기록이 없어요.</p>'; return; }
  for (const k of keys) {
    const n = groups.get(k).size;
    const el = document.createElement('div');
    el.className = 'hbar' + (ui.period && ui.period.kind === 'stage' && ui.period.key === k ? ' on' : '');
    el.innerHTML = `<div class="lb">${esc(mode === 'category' ? shortCat(k) : k)}</div>
      <div class="tr"><div class="fl" style="width:${Math.round(n / max * 100)}%"></div></div>
      <div class="nm">${n}<span>/${(total.get(k) || 0).toLocaleString()}</span></div>`;
    el.onclick = () => { ui.period = { kind: 'stage', key: k, label: mode === 'level' ? k + '단계' : shortCat(k) }; renderStats(); };
    box.appendChild(el);
  }
}

function readsForPeriod(p) {
  return statsReads().filter(r => {
    if (p.kind === 'year') return r.date && r.date.slice(0, 4) === p.key;
    if (p.kind === 'month') return r.date && r.date.slice(0, 7) === p.key;
    if (p.kind === 'week') return r.date && weekStartOf(r.date) === p.key;
    if (p.kind === 'seed') return !r.date;
    if (p.kind === 'stage') {
      const b = bookOf(r.bid); if (!b) return false;
      return ui.stageMode === 'level' ? (b.level || '단계 없음') === p.key : (b.category || '기타') === p.key;
    }
    return false;
  });
}

function renderPeriodBooks(p) {
  const rs = readsForPeriod(p);
  const byBook = new Map();
  for (const r of rs) {
    if (!byBook.has(r.bid)) byBook.set(r.bid, []);
    byBook.get(r.bid).push(r);
  }
  $('#periodTitle').textContent = p.label + ' · ' + byBook.size + '권';
  const box = $('#periodBooks');
  box.innerHTML = '';
  if (!byBook.size) { box.innerHTML = '<p class="hint">이 기간에 읽은 책이 없어요.</p>'; return; }
  const wrap = document.createElement('div');
  wrap.className = 'period-books';
  for (const [bid, list] of [...byBook].sort((a, b) => (b[1][0].date || '').localeCompare(a[1][0].date || ''))) {
    const b = bookOf(bid); if (!b) continue;
    const el = document.createElement('button');
    el.className = 'mini-item';
    const whoTxt = [...new Set(list.map(r => whoName(r.who)))].join('·');
    el.innerHTML = `${coverImg(b)}
      <div><div class="t">${esc(b.title)}</div>
      <div class="s">${whoTxt} · ${list.filter(r => r.date).map(r => fmtDate(r.date)).filter((v, i, a) => a.indexOf(v) === i).join(', ') || '기존'} · ${esc(b.level || '')}</div></div>`;
    el.onclick = () => openDetail(bid);
    wrap.appendChild(el);
  }
  box.appendChild(wrap);
}

/* ============================================================ 쪽수 통계 */
/* 한 기록의 쪽수: 시작~끝이 있으면 그 범위, 끝쪽만 있으면 끝쪽, 둘 다 없으면 책 전체 쪽수 */
function readPagesNum(r) {
  if (!r) return 0;
  const sp = parseInt(r.startPage, 10);
  const ep = parseInt(r.endPage, 10);
  if (!isNaN(sp) && !isNaN(ep) && sp > 0 && ep >= sp) return ep - sp + 1;
  if (!isNaN(ep) && ep > 0) return ep;
  return bookPagesNum(bookOf(r.bid));
}

/* 읽은 기록 여러 개의 쪽수 합계 (한글책·영어책 구분은 isKoBook 기준) */
function sumPages(rs) {
  let n = 0;
  for (const r of rs) n += readPagesNum(r);
  return n;
}

function pageFmt(v) { return v.toLocaleString(); }

function renderPageStats() {
  const rs = statsReads();
  const dated = rs.filter(r => r.date);
  /* 2026-12-22: 상단 요약 카드(총 읽은 쪽수 ~ 오늘 쪽수 · 영어책/한글책 칩 · 쪽수 안내)와
     연도별 읽은 쪽수 카드를 없애 쪽수 통계는 월별 읽은 쪽수부터 바로 보인다. */
  const psm = $('#pageStageMode');
  if (psm) psm.value = ui.stageMode;
  renderPageMonthChart(dated);
  renderPageWeekChart(dated);
  renderPageStageChart();
  renderStatAnalysis(rs);
  if (ui.period) {
    renderPagePeriodBooks(ui.period);
  } else {
    const t = $('#pagePeriodTitle');
    if (t) t.textContent = '선택한 기간의 책';
    const box = $('#pagePeriodBooks');
    if (box) box.innerHTML = '<p class="muted">막대를 누르면 그 기간에 읽은 책이 나옵니다.</p>';
  }
}

function renderPageMonthChart(dated) {
  const nav = $('#pageMonthYearNav'), lab = $('#pageMonthYearLab');
  if (!nav && !lab) return;
  /* 2027-01-01: 기본 연도 = 조회 당일의 해(CUR_YEAR), ‹ › 화살표로 이전 해 */
  const years = [...new Set([String(CUR_YEAR), ...dated.map(r => r.date.slice(0, 4))])].sort();
  if (!years.includes(ui.pageStatYear)) ui.pageStatYear = String(CUR_YEAR);
  if (lab) lab.textContent = ui.pageStatYear + '년';
  if (nav) {
    const yi = years.indexOf(ui.pageStatYear);
    const pv = nav.querySelector('[data-page-year-nav="-1"]'), nx = nav.querySelector('[data-page-year-nav="1"]');
    if (pv) { pv.disabled = yi <= 0; pv.onclick = () => { if (yi > 0) { ui.pageStatYear = years[yi - 1]; renderPageMonthChart(dated); } }; }
    if (nx) { nx.disabled = yi >= years.length - 1; nx.onclick = () => { if (yi < years.length - 1) { ui.pageStatYear = years[yi + 1]; renderPageMonthChart(dated); } }; }
  }
  const sums = Array(12).fill(0);
  for (const r of dated) {
    if (r.date.slice(0, 4) === ui.pageStatYear) sums[+r.date.slice(5, 7) - 1] += readPagesNum(r);
  }
  const max = Math.max(1, ...sums);
  const box = $('#chartPageMonth');
  renderAxisBars(box, sums.map((v, i) => {
    const key = `${ui.pageStatYear}-${String(i + 1).padStart(2, '0')}`;
    return {
      label: (i + 1) + '월', value: v, fmt: pageFmt,
      on: !!(ui.period && ui.period.kind === 'month' && ui.period.key === key),
      onClick: () => { ui.period = { kind: 'month', key, label: `${ui.pageStatYear}년 ${i + 1}월` }; renderStats(); }
    };
  }), { kind: 'pages', scope: 'month' });
}

function renderPageWeekChart(dated) {
  const box = $('#chartPageWeek');
  if (!box) return;
  const byWeek = new Map();
  for (const r of dated) {
    const w = weekStartOf(r.date);
    byWeek.set(w, (byWeek.get(w) || 0) + readPagesNum(r));
  }
  const weeks = [];
  let cur = weekStartOf(todayStr());
  for (let i = 0; i < 12; i++) {
    weeks.unshift(cur);
    const d = parseDate(cur); d.setDate(d.getDate() - 7); cur = todayStr(d);
  }
  const vals = weeks.map(w => byWeek.get(w) || 0);
  const max = Math.max(1, ...vals);
  box.innerHTML = '';
  weeks.forEach((w, i) => {
    const d = parseDate(w);
    const label = `${d.getMonth() + 1}/${d.getDate()}`;
    const el = barEl(label, vals[i], max,
      ui.period && ui.period.kind === 'week' && ui.period.key === w, 'pgs', pageFmt);
    el.onclick = () => { ui.period = { kind: 'week', key: w, label: `${label} 주 (${w} 시작)` }; renderStats(); };
    box.appendChild(el);
  });
}

function renderPageStageChart() {
  const box = $('#chartPageStage');
  if (!box) return;
  const mode = ui.stageMode;
  const rs = statsReads();
  const groups = new Map();
  for (const r of rs) {
    const b = bookOf(r.bid); if (!b) continue;
    const key = mode === 'level' ? (b.level || '단계 없음') : (b.category || '기타');
    groups.set(key, (groups.get(key) || 0) + readPagesNum(r));
  }
  const keys = [...groups.keys()].filter(k => groups.get(k) > 0)
    .sort((a, b) => mode === 'level' ? cmpLevel(a, b) : groups.get(b) - groups.get(a));
  const max = Math.max(1, ...groups.values());
  box.innerHTML = '';
  const note = $('#pageStageNote');
  if (note) {
    const readAll = new Set(rs.map(r => r.bid)).size;
    const pool = statBooksPool();
    note.textContent = `${ui.statCat === 'korean' ? '한글책' : '영어책'} ${pool.length.toLocaleString()}권 중 ${readAll.toLocaleString()}권을 읽었어요 · 막대는 단계별 읽은 쪽수`;
  }
  if (!keys.length) { box.innerHTML = '<p class="hint">쪽수가 기록된 책이 아직 없어요.</p>'; return; }
  for (const k of keys) {
    const n = groups.get(k);
    const el = document.createElement('div');
    el.className = 'hbar' + (ui.period && ui.period.kind === 'stage' && ui.period.key === k ? ' on' : '');
    el.innerHTML = `<div class="lb">${esc(mode === 'category' ? shortCat(k) : k)}</div>
      <div class="tr"><div class="fl" style="width:${Math.round(n / max * 100)}%"></div></div>
      <div class="nm">${n.toLocaleString()}<span>쪽</span></div>`;
    el.onclick = () => { ui.period = { kind: 'stage', key: k, label: mode === 'level' ? k + '단계' : shortCat(k) }; renderStats(); };
    box.appendChild(el);
  }
}

function renderPagePeriodBooks(p) {
  const rs = readsForPeriod(p);
  const byBook = new Map();
  for (const r of rs) {
    if (!byBook.has(r.bid)) byBook.set(r.bid, []);
    byBook.get(r.bid).push(r);
  }
  const total = sumPages(rs);
  const title = $('#pagePeriodTitle');
  if (title) title.textContent = `${p.label} · ${byBook.size.toLocaleString()}권 · ${total.toLocaleString()}쪽`;
  const box = $('#pagePeriodBooks');
  box.innerHTML = '';
  if (!byBook.size) { box.innerHTML = '<p class="hint">이 기간에 읽은 책이 없어요.</p>'; return; }
  const wrap = document.createElement('div');
  wrap.className = 'period-books';
  for (const [bid, list] of [...byBook].sort((a, b) => (b[1][0].date || '').localeCompare(a[1][0].date || ''))) {
    const b = bookOf(bid); if (!b) continue;
    const pg = sumPages(list);
    const el = document.createElement('button');
    el.className = 'mini-item';
    const whoTxt = [...new Set(list.map(r => whoName(r.who)))].join('·');
    const dateTxt = list.filter(r => r.date).map(r => fmtDate(r.date))
      .filter((v, i, a) => a.indexOf(v) === i).join(', ') || '기존';
    el.innerHTML = `${coverImg(b)}
      <div><div class="t">${esc(b.title)}</div>
      <div class="s">${whoTxt} · ${dateTxt} · ${pg ? pg.toLocaleString() + '쪽' : '쪽수 미기록'}${b.level ? ' · ' + esc(b.level) : ''}</div></div>`;
    el.onclick = () => openDetail(bid);
    wrap.appendChild(el);
  }
  box.appendChild(wrap);
}

/* ============================================================ 단계별 보기 · 종류별 보기
   잠수네 통계처럼 책 종류와 단계를 함께 보여 주는 분석표.
   - 단계별 보기: 선택한 연도의 월(1~12월) × 단계 표 (날짜 있는 기록만)
   - 종류별 보기: 기간(전체·1~12월)별 단계 × 책 종류 분석표 + 가로 누적 분포 막대
   권수·쪽수 단위(ui.statUnit)와 아이(ui.who)·구분(영어책/한글책)을 그대로 따른다. */
const STAT_KIND_ORDER = {
  english: ['그림책', '그림책같은리더스', '리더스', '챕터북', '지식책', '소설', '기타'],
  korean: ['그림책', '문학', '지식책', '만화', '기타']
};
/* 39734 캡처의 화사한 멀티 컬러 팔레트 (2027-01-01) */
const STAT_KIND_COLOR = {
  '챕터북': '#06b6d4', '그림책': '#f43f5e', '지식책': '#8b5cf6',
  '그림책같은리더스': '#f59e0b', '리더스': '#84cc16',
  '문학': '#06b6d4', '만화': '#f59e0b', '소설': '#94a3b8', '기타': '#cbd5e1'
};
/* 화면에 보이는 종류 이름 — 캡처처럼 '그림책같은리더스북' · '리더스북' */
const STAT_KIND_LABEL = { '그림책같은리더스': '그림책같은리더스북', '리더스': '리더스북' };
function statKindLabel(k) { return STAT_KIND_LABEL[k] || k; }

/* 책 한 권의 종류 — 영어책은 kind(비어 있으면 category에서 추론),
   한글책은 kind·field 기준. 이름이 조금 다르면 통일한다 */
function statKindOf(b) {
  if (!b) return '기타';
  const ko = isKoBook(b);
  let k = String(b.kind || '').replace(/\s+/g, '');
  if (/^그림책같은리더스(북)?$/.test(k)) k = '그림책같은리더스';
  else if (/^리더스(북)?$/.test(k)) k = '리더스';
  if (!ko) {
    if (STAT_KIND_ORDER.english.includes(k)) return k;
    const c = String(b.category || '').replace(/\s+/g, '');
    if (c.includes('그림책같은리더스')) return '그림책같은리더스';
    if (c.includes('리더스')) return '리더스';
    if (c.includes('챕터북')) return '챕터북';
    if (c.includes('지식책')) return '지식책';
    if (c.includes('소설')) return '소설';
    if (c.includes('그림책')) return '그림책';
    return '기타';
  }
  if (k === '그림책') return '그림책';
  if (k === '동화' || k === '소설' || k === '문학') return '문학';
  if (k === '지식책') return '지식책';
  const f = String(b.field || '').split('/')[0].trim();
  if (f === '그림책') return '그림책';
  if (f === '문학') return '문학';
  if (['과학', '사회', '수학', '학습', '예체능', '지식'].includes(f)) return '지식책';
  return '기타';
}

/* 단계 — 비어 있거나 'JK-'처럼 숫자가 없으면 '단계 미정' */
function statStageOf(b) {
  const lv = String((b && b.level) || '').trim();
  return /^(?:JK|J)\d+$/.test(lv) ? lv : '단계 미정';
}

/* 높은 단계 → 낮은 단계, '단계 미정'은 맨 아래 */
function statStageSortDesc(a, b) {
  const rank = s => s === '단계 미정' ? -1 : +((s.match(/\d+/) || [0])[0]);
  const ra = rank(a), rb = rank(b);
  if (ra !== rb) return rb - ra;
  return b.localeCompare(a);
}

/* 한 기록의 값 — 권수면 1, 쪽수면 읽은 쪽수 */
function statValOf(r) {
  return ui.statUnit === 'pages' ? readPagesNum(r) : 1;
}
function statUnitWord() { return ui.statUnit === 'pages' ? '쪽' : '권'; }
function statPct(n, d) { return d > 0 ? Math.round(n / d * 100) + '%' : '-'; }

function renderStatAnalysis(rs) {
  const box = $('#statAnalysis');
  if (!box) return;
  const on = ui.statCat === 'english' || ui.statCat === 'korean';
  box.hidden = !on;
  if (!on) return;
  renderStatMatrix(rs);
}

/* ---------- ① 단계별 보기 — 월 × 단계 표 ---------- */
function renderStatMatrix(rs) {
  const title = $('#statMatrixTitle'), lab = $('#statMatrixYearLab'), nav = $('#statMatrixYearNav'), wrap = $('#statMatrixWrap'), note = $('#statMatrixNote');
  if (!wrap) return;
  const catLabel = ui.statCat === 'korean' ? '한글책' : '영어책';
  if (title) title.textContent = catLabel + ' 단계별 보기';
  const dated = rs.filter(r => r.date);
  /* 2027-01-01: 기본 연도 = 조회 당일의 해(CUR_YEAR), ‹ › 화살표로 이전 해 */
  const years = [...new Set([String(CUR_YEAR), ...dated.map(r => r.date.slice(0, 4))])].sort();
  if (!years.includes(ui.statMatrixYear)) ui.statMatrixYear = String(CUR_YEAR);
  if (lab) lab.textContent = ui.statMatrixYear + '년';
  if (nav) {
    const yi = years.indexOf(ui.statMatrixYear);
    const pv = nav.querySelector('[data-matrix-year-nav="-1"]'), nx = nav.querySelector('[data-matrix-year-nav="1"]');
    if (pv) { pv.disabled = yi <= 0; pv.onclick = () => { if (yi > 0) { ui.statMatrixYear = years[yi - 1]; renderStats(); } }; }
    if (nx) { nx.disabled = yi >= years.length - 1; nx.onclick = () => { if (yi < years.length - 1) { ui.statMatrixYear = years[yi + 1]; renderStats(); } }; }
  }
  const grid = new Map();   // 단계 -> 12개월 값
  for (const r of dated) {
    if (r.date.slice(0, 4) !== ui.statMatrixYear) continue;
    const b = bookOf(r.bid); if (!b) continue;
    const v = statValOf(r);
    if (!(v > 0)) continue;
    const st = statStageOf(b);
    if (!grid.has(st)) grid.set(st, Array(12).fill(0));
    grid.get(st)[+r.date.slice(5, 7) - 1] += v;
  }
  const stages = [...grid.keys()].sort(statStageSortDesc);
  const undated = rs.filter(r => !r.date).length;
  if (!stages.length) {
    wrap.innerHTML = `<p class="hint">${ui.statMatrixYear}년에 기록이 없어요.</p>`;
    if (note) note.textContent = undated
      ? `날짜 없는 기존 읽음 표시 ${undated.toLocaleString()}건은 월별 표에 넣지 않아요.` : '';
    return;
  }
  const totals = Array(12).fill(0);
  const colMax = Array(12).fill(0);
  const stageSum = new Map();
  let grand = 0;
  for (const st of stages) {
    const arr = grid.get(st);
    let rowSum = 0;
    for (let i = 0; i < 12; i++) {
      totals[i] += arr[i];
      rowSum += arr[i];
      if (arr[i] > colMax[i]) colMax[i] = arr[i];
    }
    stageSum.set(st, rowSum);
    grand += rowSum;
  }
  let html = `<div class="stat-matrix-scroll"><table class="stat-matrix unit-${ui.statUnit}"><thead><tr><th class="sm-corner">단계</th>`;
  for (let i = 0; i < 12; i++) html += `<th>${i + 1}월</th>`;
  html += '<th class="sm-sum">계</th></tr></thead><tbody>';
  for (const st of stages) {
    const arr = grid.get(st);
    html += `<tr><th class="sm-corner">${esc(st)}</th>`;
    for (let i = 0; i < 12; i++) {
      const v = arr[i];
      if (!v) { html += '<td class="sm-z">-</td>'; continue; }
      html += `<td${v === colMax[i] ? ' class="sm-mx"' : ''}>${v.toLocaleString()}</td>`;
    }
    const rs0 = stageSum.get(st) || 0;
    html += `<td class="sm-sum">${rs0 ? rs0.toLocaleString() : '-'}</td>`;
    html += '</tr>';
  }
  html += '</tbody><tfoot><tr class="sm-total"><th class="sm-corner">총합</th>';
  for (let i = 0; i < 12; i++) {
    html += totals[i] ? `<td>${totals[i].toLocaleString()}</td>` : '<td class="sm-z">-</td>';
  }
  html += `<td class="sm-sum">${grand ? grand.toLocaleString() : '-'}</td>`;
  html += '</tr></tfoot></table></div>';
  wrap.innerHTML = html;
  if (note) {
    note.innerHTML = `${statUnitWord()} 기준 · 각 월에서 가장 큰 단계를 <b>강조</b>했어요` +
      (undated ? ` · 날짜 없는 기존 읽음 표시 ${undated.toLocaleString()}건은 월별에 넣지 않았어요.` : '.');
  }
}

/* ---------- ② 종류별 보기 — 연도 선택 · 기간 탭 + 단계 × 종류 분석표 + 가로 분포 막대 ----------
   연도 선택(오른쪽 위): 실제 읽음 기록이 있는 연도들(최신순) + '전체'(전체 기간 누적). 기본은 최신 연도.
   아래 월 칩(전체·1~12월)과 함께 동작한다.
   - 연도 전체 + 월 전체 → 전체 기간 누적(날짜 없는 기존 읽음 표시 포함)
   - 연도 전체 + N월    → 모든 연도의 N월 기록(날짜 있는 기록만)
   - 특정 연도 + 전체   → 그 연도의 전체 달(날짜 있는 기록만)
   - 특정 연도 + N월    → 그 연도의 N월 기록 */
function renderStatKindView(rs) {
  const title = $('#statKindTitle'), yearSel = $('#statKindYearNav'), tabs = $('#statKindTabs'), wrap = $('#statKindTableWrap');
  const bar = $('#statKindBar'), legend = $('#statKindLegend'), hint = $('#statKindHint');
  if (!wrap) return;
  const ko = ui.statCat === 'korean';
  const catLabel = ko ? '한글책' : '영어책';
  if (title) title.textContent = catLabel + ' 종류별 보기';

  /* 연도 선택 — 조회 당일이 속한 연도가 기본, 이전 연도는 선택으로 */
  const dated = rs.filter(r => r.date);
  const curSY = new Date().getFullYear();
  const syOpts = [...new Set([curSY, ...dated.map(r => syOf(r.date))])].sort((a, b) => a - b);
  let sy = +ui.statKindYear;
  if (!sy || !syOpts.includes(sy)) sy = curSY;
  ui.statKindYear = sy;
  if (yearSel) {
    const syi = syOpts.indexOf(sy);
    const syLab = $('#statKindYearLab');
    if (syLab) syLab.textContent = syNavLabel(ui.who === 'jiu' ? 'jiu' : 'eunwoo', sy);
    yearSel.setAttribute('aria-label', catLabel + ' 종류별 보기 학년도');
    const pv = $('#statKindYearPrev'), nx = $('#statKindYearNext');
    if (pv) { pv.disabled = syi <= 0; pv.onclick = () => { if (syi > 0) { ui.statKindYear = syOpts[syi - 1]; renderStatKindView(statsReads()); } }; }
    if (nx) { nx.disabled = syi >= syOpts.length - 1; nx.onclick = () => { if (syi < syOpts.length - 1) { ui.statKindYear = syOpts[syi + 1]; renderStatKindView(statsReads()); } }; }
  }

  const months = syMonths(sy);
  const allowed = ['all', ...months.map(m => String(m.m))];
  if (!allowed.includes(String(ui.statKindPeriod))) ui.statKindPeriod = 'all';
  const per = String(ui.statKindPeriod);
  if (tabs) {
    const prevLeft = tabs.scrollLeft;
    let th = `<button type="button" data-per="all" role="tab" aria-selected="${per === 'all'}" class="${per === 'all' ? 'on' : ''}">12개월 전체</button>`;
    for (const m of months) {
      const on = per === String(m.m);
      th += `<button type="button" data-per="${m.m}" role="tab" aria-selected="${on}" class="${on ? 'on' : ''}">${m.m}월</button>`;
    }
    tabs.innerHTML = th;
    tabs.scrollLeft = prevLeft;
    const onBtn = tabs.querySelector('button.on');
    if (onBtn) {
      const l = onBtn.offsetLeft, r = l + onBtn.offsetWidth;
      const vl = tabs.scrollLeft, vr = vl + tabs.clientWidth;
      if (l < vl || r > vr) tabs.scrollLeft = Math.max(0, l - Math.floor((tabs.clientWidth - onBtn.offsetWidth) / 2));
    }
  }

  const inSY = dated.filter(r => syOf(r.date) === sy);
  let filtered, periodLabel;
  if (per === 'all') {
    filtered = inSY;
    periodLabel = `${sy}년 (1월 ~ 12월)`;
  } else {
    const mm = +per;
    const y = sy;
    const prefix = `${y}-${String(mm).padStart(2, '0')}`;
    filtered = inSY.filter(r => r.date.slice(0, 7) === prefix);
    periodLabel = `${y}년 ${mm}월`;
  }

  const cells = new Map();       // 단계 -> Map(종류 -> 값)
  const stageTotal = new Map();
  const kindTotal = new Map();
  let grand = 0;
  for (const r of filtered) {
    const b = bookOf(r.bid); if (!b) continue;
    const v = statValOf(r); if (!(v > 0)) continue;
    const st = statStageOf(b), k = statKindOf(b);
    if (!cells.has(st)) cells.set(st, new Map());
    const mk = cells.get(st);
    mk.set(k, (mk.get(k) || 0) + v);
    stageTotal.set(st, (stageTotal.get(st) || 0) + v);
    kindTotal.set(k, (kindTotal.get(k) || 0) + v);
    grand += v;
  }
  if (!grand) {
    wrap.innerHTML = `<p class="hint">${periodLabel}에 기록이 없어요.</p>`;
    if (bar) { bar.hidden = true; bar.innerHTML = ''; }
    if (legend) legend.innerHTML = '';
    if (hint) hint.textContent = '';
    return;
  }
  const w = statUnitWord();
  const order = STAT_KIND_ORDER[ko ? 'korean' : 'english'];
  const stages = [...cells.keys()].sort(statStageSortDesc);
  const kinds = order.filter(k => (kindTotal.get(k) || 0) > 0);
  const colMax = {};
  let maxTotal = 0;
  for (const k of kinds) {
    let m = 0;
    for (const st of stages) m = Math.max(m, cells.get(st).get(k) || 0);
    colMax[k] = m;
  }
  for (const st of stages) maxTotal = Math.max(maxTotal, stageTotal.get(st));

  /* 39734 컬럼 순서: 단계 | 계(쪽) | 그림책 | 그림책같은리더스북 | 리더스북 | 챕터북 | 지식책 … */
  let html = `<div class="stat-matrix-scroll"><table class="stat-kind-table sg-table unit-${ui.statUnit}"><thead><tr><th class="sm-corner">단계</th><th>계(${w})</th>`;
  for (const k of kinds) html += `<th>${esc(statKindLabel(k))}</th>`;
  html += '</tr></thead><tbody>';
  for (const st of stages) {
    const mk = cells.get(st);
    const tot = stageTotal.get(st);
    html += `<tr><th class="sm-corner">${esc(st)}</th>`;
    html += `<td class="kt-cell${tot === maxTotal ? ' sm-mx' : ''}"><b>${tot.toLocaleString()}</b><i>${statPct(tot, grand)}</i></td>`;
    for (const k of kinds) {
      const v = mk.get(k) || 0;
      if (!v) { html += '<td class="kt-cell sm-z"><b>-</b><i>-</i></td>'; continue; }
      html += `<td class="kt-cell${v === colMax[k] ? ' sm-mx' : ''}"><b>${v.toLocaleString()}</b><i>${statPct(v, kindTotal.get(k))}</i></td>`;
    }
    html += '</tr>';
  }
  html += '</tbody><tfoot><tr class="sm-total"><th class="sm-corner">계</th>';
  html += `<td class="kt-cell"><b>${grand.toLocaleString()}</b><i>100%</i></td>`;
  for (const k of kinds) html += `<td class="kt-cell"><b>${kindTotal.get(k).toLocaleString()}</b><i>100%</i></td>`;
  html += '</tr></tfoot></table></div>';
  wrap.innerHTML = html;

  const byDesc = kinds.slice().sort((a, b) => kindTotal.get(b) - kindTotal.get(a));
  if (bar) {
    bar.hidden = false;
    bar.innerHTML = byDesc.map(k => {
      const pct = kindTotal.get(k) / grand * 100;
      return `<span class="kb-seg" style="width:${pct.toFixed(2)}%;background:${STAT_KIND_COLOR[k] || '#9ca3af'}" title="${esc(statKindLabel(k))} ${pct.toFixed(1)}%"></span>`;
    }).join('');
  }
  if (legend) {
    legend.innerHTML = byDesc.map(k => {
      const v = kindTotal.get(k);
      return `<div class="kl-item"><i style="background:${STAT_KIND_COLOR[k] || '#9ca3af'}"></i><span><b>${esc(statKindLabel(k))}</b> (${v.toLocaleString()}${w}/${statPct(v, grand)})</span></div>`;
    }).join('');
  }
  if (hint) hint.textContent = `${periodLabel} · 퍼센트는 각 종류·계 합계에서 차지하는 비율이에요.`;
}

/* ============================================================ 집중듣기 · 흘려듣기 통계 */
/* 집중듣기 기록 — 학습노트 items.listen ({ min, memo, books: [{ id, title, level, min }] }) */
function listenEntriesFor(who) {
  const rows = [];
  for (const n of (Store.state.notes || [])) {
    if (n.who !== who) continue;
    const it = n.items && n.items.listen;
    if (!it) continue;
    const min = +it.min || 0;
    const memo = (it.memo || '').trim();
    if (!min && !memo) continue;
    rows.push({ date: n.date, min, memo, books: Array.isArray(it.books) ? it.books : [] });
  }
  rows.sort((a, b) => String(b.date).localeCompare(String(a.date)));
  return rows;
}

/* 통계 한 줄 항목 — 날짜 · 시간 · 제목 · 분류(집중듣기는 책 단계, 흘려듣기는 단계/유형) */
function listenStatRows(who) {
  const rows = [];
  if (ui.statCat === 'stream') {
    /* 흘려듣기 — 항목별 묶음(streamHistoryEntriesFor)의 날짜별 logs 를 한 줄씩 펌친다 (2027-01-01) */
    for (const g of streamHistoryEntriesFor(who)) {
      for (const lg of (g.logs || [])) {
        const min = +lg.min || 0;
        if (!(min > 0)) continue;
        const date = lg.date || lg.noteDate || '';
        rows.push({
          date, min,
          title: g.title || '흘려듣기',
          key: g.stage || (g.kind === 'audio' ? '오디오 흘려듣기' : '영상'),
          kind: g.kind || 'video', memo: g.memo || ''
        });
      }
    }
  } else {
    for (const e of listenEntriesFor(who)) {
      const books = e.books || [];
      let rest = e.min;
      for (const bk of books) {
        const m = +bk.min || 0;
        if (!(m > 0)) continue;
        rest -= m;
        rows.push({
          date: e.date, min: m, title: bk.title || e.memo || '집중듣기',
          key: bk.level || '일반/직접입력', kind: 'listen', memo: e.memo || ''
        });
      }
      /* 책을 고르지 않고 시간만 적은 기록 */
      if (rest > 0) {
        rows.push({
          date: e.date, min: rest, title: e.memo || '집중듣기',
          key: '일반/직접입력', kind: 'listen', memo: e.memo || ''
        });
      }
    }
  }
  rows.sort((a, b) => String(b.date).localeCompare(String(a.date)));
  return rows;
}

function statCatLabel() {
  return ui.statCat === 'stream' ? '흘려듣기' : '집중듣기';
}

/* 막대 숫자 — 시간(1시간 = 1, 소수 첫째 자리까지) */
function hrsBar(v) {
  if (!v) return '';
  const h = v / 60;
  return String(h >= 10 ? Math.round(h) : Math.round(h * 10) / 10);
}

/* 오른쪽 값 — 40분 / 2시간 30분 */
function minShort(min) {
  const m = Math.round(min || 0);
  if (m < 60) return `${m}분`;
  const h = Math.floor(m / 60), r = m % 60;
  return r ? `${h}시간 ${r}분` : `${h}시간`;
}

/* ---------- 연도(1월~12월) 도우미 (2027-01-02: 학년도 3월~다음해 2월 → 달력 연도 1~12월) ---------- */
function syOf(ds) {
  const d = parseDate(ds);
  return isNaN(d.getTime()) ? new Date().getFullYear() : d.getFullYear();
}
function syMonths(sy) {
  const out = [];
  for (let i = 0; i < 12; i++) {
    const mm = i + 1;
    out.push({ y: sy, m: mm, key: `${sy}-${String(mm).padStart(2, '0')}`, label: `${mm}월` });
  }
  return out;
}
function syGradeTitle(who, sy) { return `${sy}년 1월 ~ ${sy}년 12월`; }
/* 2027-01-02: 통계 화살표 연도 라벨 — 학년을 빼고 연도만 (2025년 · 2026년 · 2027년) */
function syNavLabel(who, sy) { return `${sy}년`; }
function daysInMonth(y, m) { return new Date(y, m, 0).getDate(); }
/* 시간 표기 — 9m · 1h 21m · 4h 46m (캡처 39724·39732·39738 처럼 h/m 만) */
function fmtHMShort(min) {
  const m = Math.round(Math.abs(min || 0));
  if (!m) return '0m';
  const h = Math.floor(m / 60), r = m % 60;
  if (!h) return `${r}m`;
  return r ? `${h}h ${r}m` : `${h}h`;
}
function monthShift(mk, delta) {
  const [y, m] = mk.split('-').map(Number);
  const d = new Date(y, m - 1 + delta, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
}

/* 집중듣기(J1~J10) · 흘려듣기(JD1~JD10) 단계 키 — 단계가 없으면 'J-' */
function listenStageKey(r, isStream) {
  const k = String(r.key || '').trim();
  if (isStream) {
    const m = k.match(/^JD(\d+)$/);
    if (m && r.kind !== 'audio') return 'JD' + (+m[1]);
    return 'J-';
  }
  const m = k.match(/^J(\d+)$/);
  return m ? 'J' + (+m[1]) : 'J-';
}

/* 시간 축 — 최대 시간(시간 단위)을 5칸 이하의 반듯한 눈금으로 */
function hoursAxis(maxHours) {
  const steps = [1, 2, 3, 4, 5, 10, 15, 20, 25, 50, 100, 200, 500, 1000];
  let step = steps[steps.length - 1];
  for (const s of steps) { if (maxHours <= s * 5) { step = s; break; } }
  const top = Math.max(step, Math.ceil(maxHours / step) * step);
  return { step, top, div: Math.max(1, Math.round(top / step)) };
}

/* 달별 시간 직각 막대 + 가로 기준선(눈금선) — 39732 · 39738 */
function renderMonthBars(box, months, mins) {
  if (!box) return;
  const maxH = Math.max(0, ...mins) / 60;
  const axis = hoursAxis(Math.max(1, maxH));
  const ticks = []; for (let i = 0; i <= axis.div; i++) ticks.push(i * axis.step);
  const grid = ticks.map(t => `<i class="mc-gl" style="bottom:${(t / axis.top * 100).toFixed(2)}%"></i>`).join('');
  const cols = months.map((mo, i) => {
    const h = mins[i] / 60;
    const pct = Math.min(100, h / axis.top * 100);
    const val = mins[i] > 0 ? (h >= 10 ? Math.round(h) : Math.round(h * 10) / 10) : '';
    return `<div class="mb-col"><span class="mb-val">${val}</span><i class="mb-bar" style="height:${Math.max(0, pct).toFixed(1)}%"></i></div>`;
  }).join('');
  const labs = months.map(mo => `<span>${mo.label}</span>`).join('');
  const ylabs = ticks.slice().reverse().map(t => `<span>${t}</span>`).join('');
  box.innerHTML = `
    <div class="mchart-grid-area">
      <div class="mchart-y">${ylabs}</div>
      <div class="mchart-plot">${grid}<div class="mchart-bars">${cols}</div></div>
    </div>
    <div class="mchart-x"><span class="mchart-ygap"></span><div class="mchart-xlabels">${labs}</div></div>`;
}

/* 집중듣기 · 흘려듣기 — 연도별 조회 + 달별 시간 직각 막대·기준선 + 12개월 단계별 표 (39732 · 39738) */
function renderListenStats() {
  const label = statCatLabel();
  const isStream = ui.statCat === 'stream';
  const who = ui.who === 'jiu' ? 'jiu' : 'eunwoo';
  const rows = listenStatRows(who);
  const dated = rows.filter(r => r.date);
  const curSY = new Date().getFullYear();
  const dataSY = [...new Set(dated.map(r => syOf(r.date)))];
  let minSY = curSY, maxSY = curSY;
  for (const y of dataSY) { if (y < minSY) minSY = y; if (y > maxSY) maxSY = y; }
  let sy = +ui.statListenSY || curSY;
  if (sy < minSY) sy = minSY;
  if (sy > maxSY) sy = maxSY;
  ui.statListenSY = sy;

  const months = syMonths(sy);
  const sum = {}; months.forEach(mo => { sum[mo.key] = 0; });
  const stageMonth = new Map();
  for (const r of dated) {
    const key = String(r.date).slice(0, 7);
    if (!(key in sum)) continue;
    sum[key] += r.min;
    const stg = listenStageKey(r, isStream);
    if (!stageMonth.has(stg)) stageMonth.set(stg, {});
    const m = stageMonth.get(stg);
    m[key] = (m[key] || 0) + r.min;
  }
  const yearTotal = months.reduce((s, mo) => s + sum[mo.key], 0);

  const lab = $('#listenSyLab');
  if (lab) lab.textContent = syNavLabel(who, sy);
  const lab2 = $('#listenDistSyLab');
  if (lab2) lab2.textContent = syNavLabel(who, sy);
  $$('#statListenUnit .sy-btn[data-sy]').forEach(b => {
    const dir = +b.dataset.sy;
    b.disabled = dir < 0 ? sy <= minSY : sy >= maxSY;
  });
  const ty = $('#listenYearTitle'); if (ty) ty.textContent = `월별 ${label} 시간`;
  const td = $('#listenDistTitle'); if (td) td.textContent = `${label} 단계별 보기`;

  renderMonthBars($('#chartListenMonth'), months, months.map(mo => sum[mo.key]));

  /* 단계 줄: J10~J1(흘려듣기는 JD10~JD1) + 기록에만 있는 단계 + J- */
  const prefix = isStream ? 'JD' : 'J';
  const base = []; for (let i = 10; i >= 1; i--) base.push(prefix + i);
  const extra = [...stageMonth.keys()].filter(s => s !== 'J-' && !base.includes(s))
    .sort((a, b) => (+String(b).replace(/\D/g, '') || 0) - (+String(a).replace(/\D/g, '') || 0) || a.localeCompare(b));
  const stages = base.concat(extra, ['J-']);

  /* 연도 지난 날수 — 계 열의 일평균 = 연간 총시간 ÷ 지난 날수 */
  const start = parseDate(`${sy}-01-01`);
  const end = sy < curSY ? new Date(sy, 11, 31) : parseDate(todayStr());
  const elapsed = Math.max(1, Math.round((end - start) / 86400000) + 1);

  const cellOf = v => v > 0 ? fmtHMShort(v) : '<span class="smt-z">-</span>';

  /* 달별·계(시간) 열 최댓값(그 달 가장 많이 들은/본 단계) — 은우 파랑 · 지우 초록 굵게 */
  const monthMax = {}; months.forEach(mo => { monthMax[mo.key] = 0; });
  let annualMax = 0;
  for (const st of stages) {
    const m = stageMonth.get(st) || {};
    let tot = 0; for (const mo of months) { const v = m[mo.key] || 0; tot += v; if (v > monthMax[mo.key]) monthMax[mo.key] = v; }
    if (tot > annualMax) annualMax = tot;
  }
  let html = `<div class="stat-matrix-scroll"><table class="stat-sy-table lst-table">`;
  html += `<thead><tr><th class="smt-corner" rowspan="2">단계</th>`;
  html += `<th class="smt-yr" colspan="12">${sy}년</th>`;
  html += `<th class="smt-annual" rowspan="2">계<br><span>(시간)</span></th></tr><tr>`;
  for (const mo of months) html += `<th class="smt-mo">${mo.label}</th>`;
  html += `</tr></thead><tbody>`;
  for (const st of stages) {
    const m = stageMonth.get(st) || {};
    let tot = 0; for (const mo of months) tot += (m[mo.key] || 0);
    html += `<tr class="lst-stage${st === 'J-' ? ' lst-none' : ''}"><th class="smt-corner smt-rh">${esc(st)}</th>`;
    for (const mo of months) {
      const v = m[mo.key] || 0;
      html += `<td${v > 0 && v === monthMax[mo.key] ? ' class="lst-max"' : ''}>${cellOf(v)}</td>`;
    }
    html += `<td class="smt-annual${tot > 0 && tot === annualMax ? ' lst-max' : ''}">${cellOf(tot)}</td></tr>`;
  }
  html += `<tr class="lst-total"><th class="smt-corner smt-rh">총시간</th>`;
  for (const mo of months) html += `<td>${cellOf(sum[mo.key])}</td>`;
  html += `<td class="smt-annual">${cellOf(yearTotal)}</td></tr>`;
  html += `<tr class="lst-avg"><th class="smt-corner smt-rh">일평균</th>`;
  for (const mo of months) {
    html += `<td>${sum[mo.key] > 0 ? fmtHMShort(sum[mo.key] / daysInMonth(mo.y, mo.m)) : '<span class="smt-z">-</span>'}</td>`;
  }
  html += `<td class="smt-annual">${yearTotal > 0 ? fmtHMShort(yearTotal / elapsed) : '<span class="smt-z">-</span>'}</td></tr>`;
  html += `</tbody></table></div>`;
  const box = $('#chartListenDist');
  if (box) box.innerHTML = html;
  const dnote = $('#listenDistNote');
  if (dnote) dnote.textContent = `${sy}년 1월 ~ 12월 · 일평균은 그 달의 날수(계는 연도 지난 날수)로 나눈 값이에요 · 막대는 시간`;
}

/* ============================================================ 설정 */
function renderSettings() {
  const st = Store.state;
  const reads = st.reads.length;
  const dated = st.reads.filter(r => r.date).length;
  const custom = (st.custom || []).length;
  const ab = allBooks();
  const koCnt = ab.filter(b => isKoBook(b)).length;
  const enCnt = ab.length - koCnt;
  const vidCnt = allVideos().length;
  $('#dataInfo').innerHTML =
    `한글책 ${koCnt.toLocaleString()}권 · 영어책 ${enCnt.toLocaleString()}권 · 영어영상 ${vidCnt.toLocaleString()}편 · 수학문제집 ${MATHBOOKS.length.toLocaleString()}권<br>` +
    `도서 ${ab.length.toLocaleString()}권 (기본 ${BOOKS.length.toLocaleString()}권 + 직접 등록 ${custom}권)<br>` +
    `읽은 기록 ${reads.toLocaleString()}건 (날짜 있는 기록 ${dated.toLocaleString()}건)<br>` +
    `데이터 기준일 ${esc(DATA.generated || '')}`;
  const s = Store.getSettings();
  $('#syncKind').value = s.syncKind;
  $('#syncTarget').value = s.syncTarget;
  $('#syncToken').value = s.syncToken;
  $('#storeInfo').textContent = '현재 저장 위치: ' + (s.syncKind === 'local' ? '이 기기 브라우저 (localStorage)' :
    s.syncKind === 'gist' ? 'GitHub Gist' : 'Supabase');
  $('#syncInfo').textContent = Store.getSyncNote() || '';
  renderKakaoKeySettings(s);
  renderPfSubjectSettings();
}

/* 설정 탭 — 포트폴리오 과목(아이별 날짜 버전) 미리 보기. 수정은 포트폴리오 화면 위쪽 '과목 설정'에서 한다 */
function renderPfSubjectSettings() {
  const box = $('#pfSubjList');
  if (!box) return;
  const who = ui.who || 'eunwoo';
  const list = pfSubjectsOn(who, todayStr());
  box.innerHTML = list.map(s => `
    <div class="pf-subj-row pf-subj-view" data-id="${esc(s.id)}">
      <span class="pf-subj-name-txt">${esc(s.name)}</span>
      ${PF_LOCKED_SUBS.has(s.id) ? '<span class="pf-subj-locked">책벌레 연동</span>' : ''}
    </div>`).join('');
  const info = $('#pfSubjInfo');
  if (info) info.textContent = `${whoName(who)} 과목 ${list.length}개 · 아래 '과목 설정 열기'로 아이별로 추가·이름 변경·순서 변경·숨김을 할 수 있어요 (수정한 날부터 적용)`;
  const btn = $('#btnPfSubjOpen');
  if (btn) btn.onclick = () => {
    if (pfSubjPanelOpen && pfSubjDraft && pfSubjDraft.who === who) { pfCloseSubjPanel(); return; }
    pfOpenSubjPanel(who);
    const p = $('#pfSubjPanel');
    if (p) { try { p.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); } catch (e) {} }
  };
}

function wirePfSubjectSettings() {
  /* 설정 탭의 과목 카드는 미리 보기만 한다 — 편집은 포트폴리오의 과목 설정 패널 */
}

/* 설정 탭 — 카카오 책 검색 API 키 */
function renderKakaoKeySettings(s) {
  const input = $('#kakaoKey');
  const info = $('#kakaoKeyInfo');
  if (!input) return;
  const key = (s || Store.getSettings()).kakaoKey || '';
  if (document.activeElement !== input) input.value = key;
  if (info) {
    info.textContent = key
      ? '✅ 카카오 책 검색을 함께 사용합니다. (이 기기에만 저장됨)'
      : '아직 등록하지 않았어요. 지금은 Google Books · Open Library로만 검색합니다.';
  }
}

/* 카카오 책 검색 연결 확인 — 키로 한 권만 조회해 본다 */
async function testKakaoKey(key) {
  const r = await fetch(`https://dapi.kakao.com/v3/search/book?query=${encodeURIComponent('아몬드')}&size=1`,
    { headers: { Authorization: 'KakaoAK ' + key }, signal: AbortSignal.timeout(10000) });
  if (r.status === 401 || r.status === 403) throw new Error('키가 올바르지 않거나 사용할 수 없습니다 (HTTP ' + r.status + ')');
  if (!r.ok) throw new Error('카카오 응답 오류 (HTTP ' + r.status + ')');
  const j = await r.json();
  const n = (j.documents || []).length;
  return j.documents || [];
}

function exportJSON() {
  const blob = new Blob([JSON.stringify({ state: Store.state, exportedAt: new Date().toISOString() }, null, 1)],
    { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `책나무_백업_${todayStr()}.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  toast('백업 파일을 내려받았어요');
}

async function importJSON(file) {
  try {
    const text = await file.text();
    const j = JSON.parse(text);
    const st = j.state || j;
    if (!st || !Array.isArray(st.reads)) throw new Error('형식이 맞지 않습니다');
    if (!confirm('지금 기록에 백업 파일 내용을 합칠까요? (같은 책·같은 날짜는 하나만 남습니다)')) return;
    Store.setState(Store.mergeStates(Store.state, st));
    Store.save();
    reindex(); renderSettings(); renderLibrary(true);
    toast('가져왔어요 · 총 ' + Store.state.reads.length.toLocaleString() + '건');
  } catch (e) {
    alert('가져오지 못했어요: ' + e.message);
  }
}

/* ============================================================ 스캔 */
let scanner = null;
let html5qr = null;
let camStream = null;
let scanning = false;
let lastCode = '';
let lastCodeAt = 0;
/* 카메라 기본 확대 (2026-12-31) — 가까운 거리의 바코드를 더 크게 본다.
   하드웨어 zoom(센서/디지털 줌)을 지원하면 트랙 줌을 쓰고, 없으면 video 를 CSS 로 확대한다. */
const CAM_ZOOM_PRESETS = [1, 2, 3];
const CAM_ZOOM_DEFAULT = 2;
let camZoom = CAM_ZOOM_DEFAULT;
let camZoomMode = 'none';
let camZoomSeq = 0;

const ISBN_RE = /^(97[89]\d{10}|\d{9}[\dXx])$/;

function isbn10to13(s) {
  const core = '978' + s.slice(0, 9);
  if (!/^\d{12}$/.test(core)) return null;
  let sum = 0;
  for (let i = 0; i < 12; i++) sum += (+core[i]) * (i % 2 ? 3 : 1);
  return core + ((10 - (sum % 10)) % 10);
}
function cleanIsbn(raw) {
  const s = String(raw).replace(/[^0-9Xx]/g, '');
  if (s.length === 13) return s;
  if (s.length === 10) return isbn10to13(s);
  return null;
}

/* ---------- 카메라 스캔 (책벌레 · 책나무 · 집중듣기 공용) ----------
   책벌레는 #bugCamWrap, 책나무는 #libCamWrap, 집중듣기는 #listenCamWrap 안의 <video> 를 쓴다.
   찍은 ISBN 은 화면에 따라 handleIsbn / handleLibIsbn / handleListenIsbn 으로 보낸다. */
let camCtx = 'bug';
function camWrapEl(ctx) {
  const c = ctx || camCtx;
  return document.getElementById(c === 'lib' ? 'libCamWrap' : (c === 'listen' ? 'listenCamWrap' : 'bugCamWrap'));
}
function camRootEl() { return camWrapEl(camCtx); }
function camHint(txt) {
  const root = camRootEl();
  const h = root && root.querySelector('.cam-hint-overlay');
  if (h) h.textContent = txt;
}

function camZoomLabel(z) { return String(Math.round(z * 10) / 10) + '×'; }
function camZoomVideos(root) {
  const vp = root && root.querySelector('.cam-viewport');
  if (!vp) return [];
  const all = Array.from(vp.querySelectorAll('video'));
  const live = all.filter(v => v.srcObject);
  return live.length ? live : all;
}
function camZoomTrack(root) {
  if (camStream) { const t = camStream.getVideoTracks()[0]; if (t) return t; }
  const vids = camZoomVideos(root).reverse();
  for (const v of vids) {
    const s = v.srcObject;
    const t = s && s.getVideoTracks && s.getVideoTracks()[0];
    if (t) return t;
  }
  return null;
}
function ensureCamZoomBar(root) {
  const vp = root && root.querySelector('.cam-viewport');
  if (!vp) return null;
  let bar = vp.querySelector('.cam-zoom-bar');
  if (!bar) {
    bar = document.createElement('div');
    bar.className = 'cam-zoom-bar';
    bar.setAttribute('role', 'group');
    bar.setAttribute('aria-label', '카메라 배율');
    CAM_ZOOM_PRESETS.forEach(z => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'cam-zoom-btn';
      btn.dataset.zoom = String(z);
      btn.textContent = camZoomLabel(z);
      btn.setAttribute('aria-pressed', 'false');
      btn.addEventListener('click', (ev) => { ev.preventDefault(); ev.stopPropagation(); setCamZoom(z, root); });
      bar.appendChild(btn);
    });
    vp.appendChild(bar);
  }
  return bar;
}
function updateCamZoomUI(root) {
  root = root || camRootEl();
  const bar = root && root.querySelector('.cam-zoom-bar');
  if (!bar) return;
  bar.querySelectorAll('.cam-zoom-btn').forEach(btn => {
    const on = Math.abs(Number(btn.dataset.zoom) - camZoom) < 0.001;
    btn.classList.toggle('active', on);
    btn.setAttribute('aria-pressed', on ? 'true' : 'false');
  });
}
function setCamZoom(z, root) {
  root = root || camRootEl();
  const val = Number(z);
  camZoom = val > 0 ? val : 1;
  updateCamZoomUI(root);
  return applyCamZoom(root);
}
/* 하드웨어 줌이 되면 CSS scale 은 1로 두고(중복 확대 방지), 안 되면 video 를 중앙 확대한다 */
async function applyCamZoom(root) {
  root = root || camRootEl();
  if (!root) return 'none';
  const seq = ++camZoomSeq;
  const track = camZoomTrack(root);
  let hwOk = false;
  if (track && track.readyState !== 'ended' && typeof track.getCapabilities === 'function' && typeof track.applyConstraints === 'function') {
    let caps = null;
    try { caps = track.getCapabilities(); } catch (e) {}
    const zc = caps && caps.zoom;
    if (zc && typeof zc.min === 'number' && typeof zc.max === 'number' && zc.max > zc.min) {
      const target = Math.min(zc.max, Math.max(zc.min, camZoom));
      const adv = { zoom: target };
      if (Array.isArray(caps.focusMode) && caps.focusMode.includes('continuous')) adv.focusMode = 'continuous';
      try {
        await track.applyConstraints({ advanced: [adv] });
        hwOk = true;
      } catch (e) {
        if (adv.focusMode) {
          try { await track.applyConstraints({ advanced: [{ zoom: target }] }); hwOk = true; } catch (e2) {}
        }
      }
    }
  }
  if (seq !== camZoomSeq) return camZoomMode;   // 더 최신 요청이 있으면 그쪽 결과를 따른다
  camZoomMode = hwOk ? 'hw' : 'css';
  root.dataset.camZoomMode = camZoomMode;
  camZoomVideos(root).forEach(v => {
    if (hwOk || camZoom === 1) { v.style.transform = ''; v.style.transformOrigin = ''; }
    else { v.style.transformOrigin = 'center center'; v.style.transform = 'scale(' + camZoom + ')'; }
  });
  return camZoomMode;
}
function resetCamZoom() {
  camZoomSeq++;
  camZoom = CAM_ZOOM_DEFAULT;
  camZoomMode = 'none';
  $$('.bug-cam-container').forEach(w => { delete w.dataset.camZoomMode; });
  $$('.cam-viewport video').forEach(v => { v.style.transform = ''; v.style.transformOrigin = ''; });
  $$('.cam-zoom-bar .cam-zoom-btn').forEach(btn => { btn.classList.remove('active'); btn.setAttribute('aria-pressed', 'false'); });
}

async function startCamera(ctx) {
  if (ctx) camCtx = ctx;
  if (scanning) { stopCamera(); return; }
  const root = camRootEl();
  if (!root) return;
  const video = root.querySelector('video');
  camHint('바코드·QR코드를 사각형 안에 비춰 주세요');
  camZoom = CAM_ZOOM_DEFAULT;
  camZoomMode = 'none';
  try {
    camStream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: 'environment' }, width: { ideal: 1280 }, height: { ideal: 960 } }, audio: false
    });
    if (video) {
      video.srcObject = camStream;
      try { await video.play(); } catch (e) {}
    }
    const vp = root.querySelector('.cam-viewport');
    if (vp) vp.classList.add('live');
    scanning = true;
    const track = camStream.getVideoTracks()[0];
    const torchBtn = root.querySelector('.cam-torch');
    if (torchBtn) torchBtn.hidden = !(track && track.getCapabilities && track.getCapabilities().torch);
    ensureCamZoomBar(root);
    updateCamZoomUI(root);
    await applyCamZoom(root);
    if ($('#btnCam')) $('#btnCam').textContent = '카메라 끄기';
    runDetection();
  } catch (e) {
    console.warn(e);
    camHint('카메라를 열 수 없어요. 브라우저 권한을 확인하거나 ISBN을 직접 입력해 주세요.');
  }
}

function stopCamera() {
  scanning = false;
  if (camStream) { camStream.getTracks().forEach(t => t.stop()); camStream = null; }
  if (html5qr) { try { html5qr.stop().catch(() => {}); } catch (e) {} html5qr = null; }
  $$('.cam-viewport video').forEach(v => { try { v.srcObject = null; } catch (e) {} });
  resetCamZoom();
  $$('.cam-viewport').forEach(w => w.classList.remove('live'));
  $$('#qrReader').forEach(q => q.remove());
  $$('.cam-torch').forEach(t => { t.hidden = true; });
  const b = $('#btnCam'); if (b) b.textContent = '카메라 켜기';
}

async function runDetection() {
  const root = camRootEl();
  if (!root) return;
  const video = root.querySelector('video');
  if ('BarcodeDetector' in window) {
    try {
      const formats = await BarcodeDetector.getSupportedFormats();
      /* QR코드(잠수네 책벌레 QR)도 같이 인식한다 (2026-12-22) */
      const want = ['ean_13', 'ean_8', 'upc_a', 'code_128', 'qr_code'].filter(f => formats.includes(f));
      if (want.length) {
        const det = new BarcodeDetector({ formats: want });
        const loop = async () => {
          if (!scanning) return;
          try {
            const codes = await det.detect(video);
            if (codes && codes.length) onCode(codes[0].rawValue);
          } catch (e) {}
          setTimeout(loop, 260);
        };
        loop();
        camHint('바코드·QR코드를 사각형 안에 맞춰 주세요.');
        return;
      }
    } catch (e) { console.warn(e); }
  }
  // 폴백: html5-qrcode (CDN) — QR코드와 ISBN 바코드를 둘 다 읽는다
  camHint('바코드·QR 인식 모듈을 불러오는 중…');
  try {
    await loadScript('https://unpkg.com/html5-qrcode@2.3.8/html5-qrcode.min.js');
    stopCameraSilentVideo();
    const r2 = camRootEl();
    const vp2 = r2 && r2.querySelector('.cam-viewport');
    if (!vp2) return;
    const holder = document.createElement('div');
    holder.id = 'qrReader';
    holder.style.cssText = 'position:absolute;inset:0;';
    vp2.appendChild(holder);
    html5qr = new Html5Qrcode('qrReader', false);
    /* 사각형 QR코드도 ISBN 바코드도 들어오는 정사각형 스캔 영역 */
    const qb = Math.max(120, Math.min(vp2.clientWidth || 300, vp2.clientHeight || 220) - 24);
    await html5qr.start({ facingMode: 'environment' }, { fps: 10, qrbox: { width: qb, height: qb } },
      (text) => onCode(text), () => {});
    /* 폴백 스트림에도 같은 기본 확대·배율 버튼을 적용한다 */
    ensureCamZoomBar(r2);
    updateCamZoomUI(r2);
    await applyCamZoom(r2);
    camHint('바코드·QR코드를 사각형 안에 맞춰 주세요.');
  } catch (e) {
    console.warn(e);
    camHint('이 브라우저에서는 카메라 스캔이 어려워요. 검색창 입력을 사용해 주세요.');
  }
}
function stopCameraSilentVideo() {
  if (camStream) { camStream.getTracks().forEach(t => t.stop()); camStream = null; }
  const root = camRootEl();
  const v = root && root.querySelector('video'); if (v) v.srcObject = null;
  const qr = $('#qrReader'); if (qr) qr.remove();
  const w2 = root && root.querySelector('.cam-viewport'); if (w2) w2.classList.add('live');
}
function loadScript(src) {
  return new Promise((res, rej) => {
    if (document.querySelector(`script[src="${src}"]`)) return res();
    const s = document.createElement('script');
    s.src = src; s.onload = res; s.onerror = () => rej(new Error('스크립트 로드 실패'));
    document.head.appendChild(s);
  });
}

/* 잠수네 책벌레 QR코드로 책 찾기 — QR 원문은 책마다 달라 대소문자·공백만 맞춰 비교한다 (2026-12-22) */
function findBookByQr(raw) {
  const k = qrKeyOf(raw);
  if (!k) return null;
  const b = byQr.get(k);
  if (b) return b;
  return (Store.state.custom || []).find(x => x.qr && qrKeyOf(x.qr) === k) || null;
}

function onCode(raw) {
  const text = String(raw == null ? '' : raw).trim();
  if (!text) return;
  const qrBook = findBookByQr(text);
  const isbn = qrBook ? '' : cleanIsbn(text);
  if (!qrBook && !isbn) return;
  const key = qrBook ? 'qr:' + qrBook.id : isbn;
  const now = Date.now();
  if (key === lastCode && now - lastCodeAt < 3000) return;
  lastCode = key; lastCodeAt = now;
  if (navigator.vibrate) navigator.vibrate(40);
  const ctx = camCtx;
  const wrap = camWrapEl(ctx);
  if (wrap) wrap.hidden = true;
  if ($('#bugCamWrap')) $('#bugCamWrap').hidden = true;
  stopCamera();
  if (qrBook) {
    /* 잠수네 책벌레 QR코드 — 찍은 QR이 ORT 등 목록의 책과 맞으면 그 책을 바로 연다 */
    if (ctx === 'lib') {
      libScanMsg(`${esc(qrBook.title)} — QR코드로 목록에서 찾았어요.`, 'ok');
      openBookInfo(qrBook.id);
    } else if (ctx === 'listen') {
      const qEl = $('#bugListenQ');
      if (qEl) qEl.value = '';
      renderListenSearchResults();
      openListenPick(qrBook.id);
      toast(`${qrBook.title} — 몇 분 들었는지 적어 주세요`, 2400);
    } else {
      showResult(qrBook, { via: 'QR코드로 찾음' });
    }
    return;
  }
  if (ctx === 'lib') handleLibIsbn(isbn);
  else if (ctx === 'listen') handleListenIsbn(isbn);
  else handleIsbn(isbn);
}

/* ---------- ISBN → 책 찾기 ---------- */
/* ISBN 으로 목록(기본 9천여 권 + 직접 등록한 책)에서 책을 찾는다 */
function findBookByIsbn(isbn) {
  const code = isbn13Of(isbn) || String(isbn == null ? '' : isbn).replace(/[^0-9Xx]/g, '');
  if (!code) return null;
  const b = byIsbn.get(code);
  if (b) return b;
  return (Store.state.custom || []).find(x => isbn13Of(x.isbn13) === code) || null;
}

async function handleIsbn(isbn) {
  const local = byIsbn.get(isbn);
  if (local) { showResult(local, { via: '목록에서 찾음' }); return; }
  showResult(null, { loading: true, isbn });
  let info = null;
  try { info = await lookupByIsbn(isbn); } catch (e) { console.warn(e); }
  if (!info) {
    showResult(null, { notFound: true, isbn });
    return;
  }
  const match = findSimilar(info.title, info.author);
  if (match) {
    if (info.pages) rememberBookPages(match.id, info.pages);
    showResult(match, { via: '제목으로 잠수네 목록과 연결', api: info, isbn });
  } else showResult(null, { notFound: true, isbn, api: info });
}

/* 카카오 책 검색 — ISBN 조회 (설정 탭에 REST API 키가 있을 때만) */
async function lookupKakaoByIsbn(isbn) {
  const key = kakaoKeyOf();
  if (!key || !isbn) return null;
  try {
    const r = await fetch(`https://dapi.kakao.com/v3/search/book?target=isbn&query=${encodeURIComponent(isbn)}&size=1`,
      { headers: { Authorization: 'KakaoAK ' + key }, signal: AbortSignal.timeout(8000) });
    if (!r.ok) return null;
    const j = await r.json();
    const d = (j.documents || [])[0];
    if (!d || !d.title) return null;
    return {
      title: cleanApiText(d.title),
      author: (d.authors || []).map(cleanApiText).filter(Boolean).join(', '),
      publisher: cleanApiText(d.publisher),
      cover: httpsCover(d.thumbnail),
      pages: 0,                      // 카카오는 쪽수를 주지 않는다
      isbn13: String(d.isbn || '').split(/\s+/).map(isbn13Of).find(Boolean) || '',
      source: '카카오'
    };
  } catch (e) { return null; }
}

async function lookupByIsbn(isbn) {
  /* 1) 카카오 책 검색 — 한국 도서 ISBN 이 가장 잘 잡힌다 (키가 설정된 경우에만) */
  const kakao = await lookupKakaoByIsbn(isbn);
  if (kakao) return kakao;
  const urls = [
    `https://openlibrary.org/api/books?bibkeys=ISBN:${isbn}&format=json&jscmd=data`,
    `https://www.googleapis.com/books/v1/volumes?q=isbn:${isbn}`
  ];
  for (const u of urls) {
    try {
      /* Open Library가 느릴 때 바코드 조회가 길어지지 않게 OL만 4초로 끊는다 */
      const r = await fetch(u, { signal: AbortSignal.timeout(u.includes('openlibrary') ? 4000 : 8000) });
      if (!r.ok) continue;
      const j = await r.json();
      if (u.includes('openlibrary')) {
        const key = 'ISBN:' + isbn;
        if (j[key]) {
          const d = j[key];
          return {
            title: d.title, author: (d.authors || []).map(a => a.name).join(', '),
            publisher: (d.publishers || []).map(p => p.name).filter(Boolean).join(', '),
            cover: (d.cover && (d.cover.medium || d.cover.small)) || null,
            pages: parseInt(d.number_of_pages, 10) || 0, source: 'Open Library'
          };
        }
      } else if (j.items && j.items.length) {
        const v = j.items[0].volumeInfo;
        return {
          title: v.title, author: (v.authors || []).join(', '),
          publisher: v.publisher || '',
          cover: (v.imageLinks && (v.imageLinks.thumbnail || v.imageLinks.smallThumbnail)) || null,
          pages: parseInt(v.pageCount, 10) || 0, source: 'Google Books'
        };
      }
    } catch (e) { /* 다음 소스 */ }
  }
  return null;
}

async function searchBooks(q) {
  const out = [];
  const tokens = queryTokens(q);
  if (!tokens.length) return out;
  for (const b of allBooks()) {
    /* 2027-01-02: 책벌레 검색 결과에서는 시리즈 대표 카드(isSeriesEntry)를 빼고 실제 낱권만 보여 준다 */
    if (isSeriesEntry(b)) continue;
    if (hasAllTokens([b.title, b.author, b.titleEn, b.koTitle].concat(bookIsbnTokens(b)), tokens)) out.push(b);
    if (out.length > 30) break;
  }
  return out;
}

/* 제목 유사도: 정확 일치 → 포함 관계 → 바이그램 유사도 */
function findSimilar(title, author) {
  const k = normTitle(title);
  if (!k) return null;
  if (byNorm.has(k)) return byNorm.get(k)[0];
  let best = null, bestScore = 0;
  for (const b of BOOKS) {
    const bk = normTitle(b.title);
    if (!bk) continue;
    let score = 0;
    if (bk === k) score = 1;
    else if (bk.includes(k) || k.includes(bk)) score = Math.min(bk.length, k.length) / Math.max(bk.length, k.length) + 0.15;
    else score = bigram(k, bk);
    if (author) {
      const a = normLoose(author), ba = normLoose(b.author || '');
      if (ba && (ba.includes(a.split(',')[0].trim()) || a.includes(ba))) score += 0.12;
    }
    if (score > bestScore) { bestScore = score; best = b; }
  }
  return bestScore >= 0.62 ? best : null;
}
function bigram(a, b) {
  if (a.length < 2 || b.length < 2) return 0;
  const m = new Map();
  for (let i = 0; i < a.length - 1; i++) {
    const g = a.slice(i, i + 2); m.set(g, (m.get(g) || 0) + 1);
  }
  let hit = 0;
  for (let i = 0; i < b.length - 1; i++) {
    const g = b.slice(i, i + 2);
    if (m.get(g)) { hit++; m.set(g, m.get(g) - 1); }
  }
  return (2 * hit) / (a.length - 1 + b.length - 1);
}

/* ---------- 스캔 결과 카드 ---------- */
function showResult(book, opt) {
  const box = $('#bugSearchResults');
  if (!box) return;
  box.hidden = false;
  opt = opt || {};
  if (opt.loading) {
    box.innerHTML = `<h2 class="card-title">ISBN ${esc(opt.isbn)}</h2><p class="hint">도서 정보를 찾는 중…</p>`;
    return;
  }
  if (opt.notFound) {
    const api = opt.api;
    box.innerHTML = `
      <h2 class="card-title">${api ? '잠수네 목록에 없는 책' : '정보를 찾지 못했어요'}</h2>
      <div class="result-head" style="margin-top:10px">
        ${api && api.cover ? `<img src="${esc(api.cover)}" alt="" onerror="onResultCoverError(this)">` : textCoverHtml({ title: api ? api.title : 'ISBN ' + opt.isbn }, 'big')}
        <div>
          <div class="t">${esc(api ? api.title : 'ISBN ' + opt.isbn)}</div>
          <div class="a">${esc(api ? (api.author || '저자 미상') + ' · ' + api.source : '')}</div>
          <div class="badge warn">잠수네 목록에 없음</div>
          <div class="stage-line">그래도 새 책으로 등록해 읽은 기록을 남길 수 있어요.</div>
        </div>
      </div>
      <div class="read-form">
        ${api ? '' : `<div class="field"><label>잠수네 목록에서 제목으로 찾기</label>
          <div class="row gap">
            <input class="input" id="nSearch" placeholder="예: 구두 전쟁">
            <button class="btn small" id="nSearchBtn">찾기</button>
          </div>
          <div class="mini-list" id="nSearchList"></div>
        </div>
        <div class="field"><label>제목</label>
          <input class="input" id="nTitle" placeholder="책 제목"></div>
        <div class="field"><label>저자</label>
          <input class="input" id="nAuthor" placeholder="저자"></div>`}
        <div class="field">
          <label>잠수네 단계</label>
          <div class="lvl-pick" id="nLevelPick">
            <div class="lvl-group">
              <span class="lvl-group-t">영어책</span>
              <div class="lvl-chips">${[['J1', '유아'], ['J2', '취학전'], ['J3', '초1'], ['J4', '초2'], ['J5', '초3'], ['J6', '초4'], ['J7', '초5'], ['J8', '초6'], ['J9', '중등'], ['J10', '고수'], ['J11', '고등']].map(([lv, g]) => `<button type="button" class="chip" data-level="${lv}">${lv}<span class="lvl-g">${g}</span></button>`).join('')}</div>
            </div>
            <div class="lvl-group">
              <span class="lvl-group-t">한글책</span>
              <div class="lvl-chips">${[['JK1', '유아'], ['JK2', '취학전'], ['JK3', '초1'], ['JK4', '초2'], ['JK5', '초3'], ['JK6', '초4~6'], ['JK7', '초5'], ['JK8', '초6'], ['JK9', '중등'], ['JK10', '중3이상']].map(([lv, g]) => `<button type="button" class="chip" data-level="${lv}">${lv}<span class="lvl-g">${g}</span></button>`).join('')}</div>
            </div>
          </div>
        </div>
        <div class="who-row">
          <button class="who-btn" data-who="eunwoo">은우 읽음</button>
          <button class="who-btn" data-who="jiu">지우 읽음</button>
        </div>
        <div class="field"><label>읽은 날짜</label>
          <input type="date" class="input" id="nDate" value="${todayStr()}" max="${todayStr()}"></div>
        <div class="row gap" style="margin-top:12px">
          <button class="btn primary" id="nSave" style="flex:1">새 책으로 등록하고 기록</button>
          <button class="btn" id="nCancel">닫기</button>
        </div>
      </div>`;
    /* 단계는 칩으로 고른다 (영어책 J / 한글책 JK). 고르지 않으면 지금 보고 있는 탭을 따른다. */
    let pickedLevel = '';
    box.querySelectorAll('#nLevelPick .chip').forEach(b => {
      b.onclick = () => {
        pickedLevel = b.dataset.level;
        box.querySelectorAll('#nLevelPick .chip').forEach(x => x.classList.toggle('on', x === b));
      };
    });

    let pendingWho = null;
    $$('#bugSearchResults .who-btn').forEach(b => b.onclick = () => {
      pendingWho = b.dataset.who;
      $$('#bugSearchResults .who-btn').forEach(x => {
        x.classList.toggle('eon', x.dataset.who === 'eunwoo' && pendingWho === 'eunwoo');
        x.classList.toggle('jiu', x.dataset.who === 'jiu' && pendingWho === 'jiu');
      });
    });
    $('#nCancel').onclick = () => { box.hidden = true; };
    if ($('#nSearchBtn')) $('#nSearchBtn').onclick = async () => {
      const q = $('#nSearch').value.trim();
      if (!q) return;
      const list = await searchBooks(q);
      const box2 = $('#nSearchList');
      box2.innerHTML = list.length ? '' : '<p class="hint">목록에서 찾지 못했어요.</p>';
      for (const b of list.slice(0, 12)) {
        const el = document.createElement('button');
        el.className = 'mini-item';
        el.innerHTML = `${coverImg(b)}<div><div class="t">${esc(b.title)}</div>
          <div class="s">${esc(b.author || '')} · ${esc(shortCat(b.category))} ${esc(b.level || '')}</div></div>`;
        el.onclick = () => showResult(b, { via: '제목 검색' });
        box2.appendChild(el);
      }
    };
    if ($('#nSearch')) $('#nSearch').addEventListener('keydown', e => { if (e.key === 'Enter') $('#nSearchBtn').click(); });
    $('#nSave').onclick = () => {
      /* 목록에 없는 책(api 있음)은 위에 보이는 표지·제목·저자를 그대로 쓴다 */
      const title = (api ? (api.title || '') : ($('#nTitle') ? $('#nTitle').value : '')).trim();
      if (!title) return toast('제목을 적어 주세요');
      const id = 'c' + Date.now().toString(36);
      const chosenLevel = pickedLevel || '';
      const isEnglish = chosenLevel ? (chosenLevel.startsWith('J') && !chosenLevel.startsWith('JK')) : ui.bugTab !== 'korean';
      Store.state.custom.push({
        id, title, author: api ? (api.author || '') : ($('#nAuthor') ? $('#nAuthor').value.trim() : ''),
        isbn13: opt.isbn || (api && api.isbn13) || '', cover: api && api.cover ? api.cover : null,
        pages: api && api.pages ? api.pages : '',
        category: isEnglish ? '새 영어책' : '새 한글책',
        stage: chosenLevel ? chosenLevel : '직접 등록',
        substage: '', level: chosenLevel, ar: null,
        initialRead: { eunwoo: false, jiu: false }
      });
      if (pendingWho) addRead(id, pendingWho, $('#nDate').value || todayStr(), {});
      else Store.save();
      reindex();
      toast(`'${title}'을(를) ${chosenLevel ? chosenLevel + ' 단계로 ' : ''}등록했어요!`);
      const created = bookOf(id);
      showResult(created, { via: '방금 등록한 책' });
    };
    return;
  }

  // 목록에서 찾은 책 → '읽은책 입력' 카드 (검색 결과·바코드 모두)
  box.hidden = true;
  box.innerHTML = '';
  /* 바코드·ISBN·QR 로 찾은 책이 지금 탭과 다른 언어면 그 언어 탭으로 맞춘 뒤 연다 (2027-01-01) */
  const langTab = isKoBook(book) ? 'korean' : 'english';
  if ((ui.bugTab === 'korean' || ui.bugTab === 'english') && ui.bugTab !== langTab) {
    ui.bugTab = langTab;
    ui.bookDetail = null;
    ui.histEdit = null;
    saveUiMemory();
    renderBug();
    toast(langTab === 'english' ? '영어책 탭으로 전환했어요' : '한글책 탭으로 전환했어요');
  }
  openBookPick(book.id);
}

/* ---------- 수동 검색 ---------- */
async function manualSearch() {
  const raw = $('#manualInput').value.trim();
  const box = $('#manualResults');
  box.innerHTML = '';
  if (!raw) return;
  const isbn = cleanIsbn(raw);
  if (isbn) { if ($('#bugCamWrap')) $('#bugCamWrap').hidden = true;
  stopCamera();
  handleIsbn(isbn); return; }
  const list = await searchBooks(raw);
  if (!list.length) {
    box.innerHTML = `<p class="hint">목록에서 찾지 못했어요. ISBN으로 다시 찾아보시겠어요?</p>`;
    try {
      const api = await lookupByTitle(raw);
      if (api && api.length) {
        for (const it of api.slice(0, 5)) box.appendChild(apiItem(it));
      }
    } catch (e) {}
    return;
  }
  for (const b of list.slice(0, 20)) {
    const el = document.createElement('button');
    el.className = 'mini-item';
    el.innerHTML = `${coverImg(b)}<div><div class="t">${esc(b.title)}</div>
      <div class="s">${esc(b.author || '')} · ${esc(shortCat(b.category))} ${esc(b.level || '')}</div></div>`;
    el.onclick = () => showResult(b, { via: '검색' });
    box.appendChild(el);
  }
}

async function lookupByTitle(q) {
  try {
    const r = await fetch(`https://openlibrary.org/search.json?title=${encodeURIComponent(q)}&limit=5&fields=title,author_name,isbn,cover_i`, { signal: AbortSignal.timeout(8000) });
    if (!r.ok) return [];
    const j = await r.json();
    return (j.docs || []).map(d => ({
      title: d.title, author: (d.author_name || []).join(', '),
      cover: d.cover_i ? `https://covers.openlibrary.org/b/id/${d.cover_i}-M.jpg` : null,
      isbn13: (d.isbn || []).find(x => x.length === 13) || null, source: 'Open Library'
    }));
  } catch (e) { return []; }
}
function apiItem(it) {
  const el = document.createElement('button');
  el.className = 'mini-item';
  el.innerHTML = `${it.cover ? `<img src="${esc(it.cover)}" alt="">` : '<div style="width:40px;height:56px;border-radius:6px;background:#f6f1e9"></div>'}
    <div><div class="t">${esc(it.title)}</div><div class="s">${esc(it.author || '')} · ${esc(it.source || '')}</div></div>`;
  el.onclick = () => { if (it.isbn13) handleIsbn(it.isbn13); else showResult(null, { notFound: true, isbn: '', api: it }); };
  return el;
}

/* ============================================================ 학습노트 & 시간 기록 */
const NOTE_SUBJECTS = [
  // 영어 영역
  { id: 'video', name: '영어 > 흘려듣기', group: 'english', icon: '📺', desc: '애니메이션 · DVD · 유튜브', ph: '시청한 영상 (예: Miraculous Ladybug, Phineas and Ferb)' },
  { id: 'audio', name: '영어 > 오디오 흘려듣기', group: 'english', icon: '📻', desc: '영어 음원 · 동요 흘려듣기', ph: '오디오 음원 흘려듣기' },
  { id: 'engListen', name: '영어 > 집중듣기', group: 'english', icon: '🎧', desc: '책 보며 오디오 듣기 (집듣)', ph: '집중듣기 도서 (예: Treehouse 39-Storey 등)' },
  { id: 'engRead', name: '영어 > 영어책읽기', group: 'english', icon: '📖', desc: '오디오 없이 혼자 읽기', hasBooks: 'eng', ph: '혼자 읽은 영어책 메모' },
  { id: 'engWorkbook', name: '영어 > 영어 워크북', group: 'english', icon: '📝', desc: '워크북 · 그래머 · 문제풀이', ph: '워크북 몇 페이지 풀이' },

  // 영어 外 영역
  { id: 'koreanRead', name: '한글책읽기', group: 'other', icon: '🇰🇷', desc: '한글책 스스로 읽기', hasBooks: 'ko', ph: '읽은 한글책 메모 (예: 톰 소여의 모험 등)' },
  { id: 'math', name: '수학', group: 'other', icon: '📐', desc: '원리셈 · 연산 · 교과 수학 등', ph: '원리셈, 연산 문제집 등' },
  { id: 'exercise', name: '운동', group: 'other', icon: '🏊', desc: '수영 · 태권도 · 줄넘기 등', ph: '수영, 태권도 등' },
  { id: 'piano', name: '피아노 / 악기', group: 'other', icon: '🎹', desc: '피아노 연습 · 악기 레슨 등', ph: '피아노 연습 등' }
];

function fmtHM(m) {
  m = Math.max(0, Math.round(m || 0));
  if (m === 0) return '0분';
  const h = Math.floor(m / 60);
  const rem = m % 60;
  if (h > 0 && rem > 0) return `${h}시간 ${rem}분`;
  if (h > 0) return `${h}시간`;
  return `${rem}분`;
}

function fmtDateWithDay(dStr) {
  if (!dStr) return '';
  const days = ['일', '월', '화', '수', '목', '금', '토'];
  const d = new Date(dStr + 'T00:00:00');
  const y = d.getFullYear();
  const m = d.getMonth() + 1;
  const day = d.getDate();
  const dow = days[d.getDay()];
  return `${y}년 ${m}월 ${day}일 (${dow})`;
}

function getNoteBooks(who, date) {
  const reads = (Store.state.reads || []).filter(r => r.who === who && r.date === date);
  const eng = [];
  const ko = [];
  for (const r of reads) {
    const b = bookOf(r.bid);
    if (!b) continue;
    const isKo = (b.category && (b.category.includes('위클리') || b.category.includes('학년 베스트') || b.category === '새 한글책' || b.category === '한글책')) ||
                 (b.level && b.level.startsWith('JK'));
    if (isKo) ko.push(b);
    else eng.push(b);
  }
  return { eng, ko, total: eng.length + ko.length };
}

function renderNote() {
  ui.noteWho = ui.noteWho || (ui.who === 'jiu' ? 'jiu' : 'eunwoo');
  ui.noteDate = ui.noteDate || todayStr();

  $$('#noteChildTabs button').forEach(b => {
    b.classList.toggle('on', b.dataset.who === ui.noteWho);
  });

  const disp = $('#noteDateDisplay');
  if (disp) disp.textContent = fmtDateWithDay(ui.noteDate);

  const note = Store.getNote(ui.noteWho, ui.noteDate);
  const nb = getNoteBooks(ui.noteWho, ui.noteDate);

  const itemsBox = $('#noteItems');
  if (!itemsBox) return;
  itemsBox.innerHTML = '';

  const engSubs = NOTE_SUBJECTS.filter(s => s.group === 'english');
  const otherSubs = NOTE_SUBJECTS.filter(s => s.group === 'other');

  // 영어 영역
  const divEng = document.createElement('div');
  divEng.className = 'section-divider';
  divEng.textContent = '🔤 영어 영역';
  itemsBox.appendChild(divEng);

  engSubs.forEach(s => itemsBox.appendChild(buildSubjectCard(s, note, nb)));

  // 영어 총시간 소계
  const engBanner = document.createElement('div');
  engBanner.className = 'subtotal-banner english-subtotal';
  engBanner.innerHTML = `<span>영어 총시간</span><span class="subtotal-val" id="engSubtotal">0시간 0분</span>`;
  itemsBox.appendChild(engBanner);

  // 영어 외 영역
  const divOther = document.createElement('div');
  divOther.className = 'section-divider';
  divOther.textContent = '📚 영어 外 영역 (한글책 · 수학 · 예체능)';
  itemsBox.appendChild(divOther);

  otherSubs.forEach(s => itemsBox.appendChild(buildSubjectCard(s, note, nb)));

  // 영어 외 총시간 소계
  const otherBanner = document.createElement('div');
  otherBanner.className = 'subtotal-banner other-subtotal';
  otherBanner.innerHTML = `<span>영어 外 총시간</span><span class="subtotal-val" id="otherSubtotal">0시간 0분</span>`;
  itemsBox.appendChild(otherBanner);

  updateNoteTotals();
  renderMiniCalendar();
}

function buildSubjectCard(s, note, nb) {
  const item = (note.items && note.items[s.id]) || { min: 0, memo: '' };
  const card = document.createElement('div');
  card.className = 'note-item-card';
  card.dataset.sub = s.id;

  const h = Math.floor((item.min || 0) / 60);
  const m = (item.min || 0) % 60;

  let booksHtml = '';
  let countBadge = '';
  if (s.hasBooks === 'eng') {
    countBadge = `<span class="badge small">총 ${nb.eng.length}권</span>`;
    if (nb.eng.length > 0) {
      booksHtml = `
        <div class="read-books-strip">
          ${nb.eng.map(b => `
            <div class="mini-book-thumb" title="${esc(b.title)}">
              <div class="cov">${coverImg(b)}</div>
              <div class="thumb-t">${esc(b.level || '')} ${esc(b.title)}</div>
            </div>`).join('')}
        </div>`;
    }
  } else if (s.hasBooks === 'ko') {
    countBadge = `<span class="badge small">총 ${nb.ko.length}권</span>`;
    if (nb.ko.length > 0) {
      booksHtml = `
        <div class="read-books-strip">
          ${nb.ko.map(b => `
            <div class="mini-book-thumb" title="${esc(b.title)}">
              <div class="cov">${coverImg(b)}</div>
              <div class="thumb-t">${esc(b.level || '')} ${esc(b.title)}</div>
            </div>`).join('')}
        </div>`;
    }
  }

  let mathPicker = '';
  if (s.id === 'math') {
    mathPicker = `
    <div class="video-picker">
      <div class="vp-head">
        <span>📐 잠수네 수학 문제집 <b>${MATHBOOKS.length}</b>권</span>
        <span class="vp-hint">단계·제목으로 찾아 메모에 담기</span>
      </div>
      <input class="input vp-input" id="mathQ" type="search" autocomplete="off"
             placeholder="예: 쎈, 디딤돌, 개념+유형, 연산">
      <div class="vp-results" id="mathResults"></div>
    </div>`;
  }

  let videoPicker = '';
  if (s.id === 'video') {
    videoPicker = `
    <div class="video-picker">
      <div class="vp-head">
        <span>🎬 잠수네 영어영상 DB <b>${VIDEOS.length.toLocaleString()}</b>편</span>
        <span class="vp-hint">제목을 검색하면 JD단계·러닝타임이 나와요</span>
      </div>
      <input class="input vp-input" id="videoQ" type="search" autocomplete="off"
             placeholder="영상 검색 (한글·영문) 예: Peppa Pig, 페파피그, 토이스토리">
      <div class="vp-results" id="videoResults"></div>
      <div class="vp-stages">${Object.entries(VDATA.stages || {}).map(([k, v]) =>
        `<span class="vp-stage" title="${esc(v.desc)} · 추천 ${v.minutes}분">${k}</span>`).join('')}</div>
    </div>`;
  }

  card.innerHTML = `
    <div class="item-header">
      <div class="item-title-wrap">
        <span class="item-icon">${s.icon}</span>
        <div>
          <span class="item-title">${esc(s.name)}</span>
          ${countBadge}
        </div>
      </div>
      <div class="item-inputs">
        <input type="number" min="0" max="23" class="num-input in-h" data-sub="${s.id}" value="${h}">
        <span>시간</span>
        <input type="number" min="0" max="59" step="5" class="num-input in-m" data-sub="${s.id}" value="${m}">
        <span>분</span>
      </div>
    </div>
    ${videoPicker}
    ${mathPicker}
    ${booksHtml}
    <div class="time-btns" data-sub="${s.id}">
      <button class="time-btn" data-add="5">+5분</button>
      <button class="time-btn" data-add="15">+15분</button>
      <button class="time-btn" data-add="30">+30분</button>
      <button class="time-btn" data-add="60">+1시간</button>
      <button class="time-btn clear" data-set="0">정정</button>
    </div>
    <textarea class="note-memo" data-sub="${s.id}" placeholder="${esc(s.ph || '메모')}">${esc(item.memo || '')}</textarea>
  `;

  const inH = card.querySelector('.in-h');
  const inM = card.querySelector('.in-m');
  const memoEl = card.querySelector('.note-memo');

  const onValChange = () => {
    let hours = parseInt(inH.value, 10) || 0;
    let mins = parseInt(inM.value, 10) || 0;
    if (hours < 0) hours = 0;
    if (mins < 0) mins = 0;
    if (mins >= 60) {
      hours += Math.floor(mins / 60);
      mins = mins % 60;
      inH.value = hours;
      inM.value = mins;
    }
    const totalMin = hours * 60 + mins;
    saveCurrentNoteItem(s.id, totalMin, memoEl.value.trim());
    updateNoteTotals();
  };

  inH.onchange = onValChange;
  inM.onchange = onValChange;
  memoEl.onchange = onValChange;

  if (s.id === 'math') {
    const mq = card.querySelector('#mathQ');
    const mres = card.querySelector('#mathResults');
    let mtmr = null;
    mq.addEventListener('input', () => {
      clearTimeout(mtmr);
      mtmr = setTimeout(() => renderMathResults(mq.value, mres, card), 140);
    });
  }

  if (s.id === 'video') {
    const qEl = card.querySelector('#videoQ');
    const resEl = card.querySelector('#videoResults');
    let tmr = null;
    qEl.addEventListener('input', () => {
      clearTimeout(tmr);
      tmr = setTimeout(() => renderVideoResults(qEl.value, resEl), 140);
    });
    qEl.addEventListener('keydown', ev => {
      if (ev.key === 'Enter') {
        ev.preventDefault();
        const first = resEl.querySelector('.vp-item');
        if (first) first.click();
      }
    });
  }

  card.querySelectorAll('.time-btn').forEach(btn => {
    btn.onclick = () => {
      let curMin = (parseInt(inH.value, 10) || 0) * 60 + (parseInt(inM.value, 10) || 0);
      if (btn.dataset.add) {
        curMin += parseInt(btn.dataset.add, 10);
      } else if (btn.dataset.set !== undefined) {
        curMin = parseInt(btn.dataset.set, 10);
      }
      inH.value = Math.floor(curMin / 60);
      inM.value = curMin % 60;
      saveCurrentNoteItem(s.id, curMin, memoEl.value.trim());
      updateNoteTotals();
    };
  });

  return card;
}

/* ---------- 영어영상 DB 검색 (흘려듣기) ---------- */
function normVid(s) { return (s || '').toLowerCase().replace(/\s+/g, ' ').trim(); }

function searchVideos(q, limit) {
  const s = normVid(q);
  if (!s) return [];
  const sN = s.replace(/\s+/g, '');
  const words = s.split(' ').filter(Boolean);
  const hits = [];
  for (const v of VIDEOS) {
    const e = normVid(v.titleEn), k = normVid(v.titleKo), t = normVid(v.title);
    const eN = e.replace(/\s+/g, ''), kN = k.replace(/\s+/g, ''), tN = t.replace(/\s+/g, '');
    let sc = 0;
    if (e.startsWith(s) || k.startsWith(s) || eN.startsWith(sN) || kN.startsWith(sN)) sc = 5;
    else if (e.includes(s) || k.includes(s) || eN.includes(sN) || kN.includes(sN)) sc = 4;
    else if (t.includes(s) || tN.includes(sN)) sc = 3;
    else if (words.length > 1 && words.every(w => e.includes(w) || k.includes(w) || t.includes(w))) sc = 2;
    else if (s.length > 2 && words.some(w => w.length > 2 && (e.includes(w) || k.includes(w)))) sc = 1;
    if (sc) hits.push([sc, v]);
  }
  hits.sort((a, b) => b[0] - a[0] || a[1].title.localeCompare(b[1].title, 'ko'));
  return hits.slice(0, limit || 10).map(x => x[1]);
}

function renderVideoResults(q, box) {
  if (!box) return;
  if (!q.trim()) { box.innerHTML = ''; return; }
  const list = searchVideos(q, 10);
  if (!list.length) {
    box.innerHTML = '<p class="vp-empty">찾는 영상이 없어요. 영문 제목으로도 검색해 보세요.</p>';
    return;
  }
  box.innerHTML = list.map(v => `
    <button class="vp-item" data-vid="${v.id}">
      <div class="vp-cov">${v.cover ? `<img loading="lazy" src="${esc(coverUrl(v.cover))}" alt="">` : '🎬'}</div>
      <div class="vp-info">
        <div class="vp-title">${esc(v.title)}</div>
        <div class="vp-meta"><span class="vp-badge">${esc(v.stage)}</span>
          ${esc((v.categories || []).join('·'))}${v.rating ? ' · ' + esc(v.rating) : ''}${v.year ? ' · ' + esc(v.year) : ''}</div>
      </div>
      <div class="vp-min">러닝타임<b>${v.minutes}분</b></div>
    </button>`).join('');
  box.querySelectorAll('.vp-item').forEach(b => { b.onclick = () => applyVideo(b.dataset.vid); });
}

function applyVideo(vid) {
  const v = VIDEOS.find(x => x.id === vid);
  if (!v) return;
  const note = Store.getNote(ui.noteWho, ui.noteDate);
  if (!note.items) note.items = {};
  const cur = note.items.video || { min: 0, memo: '' };
  const line = `[${v.stage}] ${v.title} · ${v.minutes}분`;
  const memo = !cur.memo ? line : (cur.memo.includes(v.title) ? cur.memo : cur.memo + '\n' + line);
  note.items.video = { min: (cur.min || 0) + v.minutes, memo };
  Store.saveNote(ui.noteWho, ui.noteDate, note.items);
  renderNote();
  const card = document.querySelector('.note-item-card[data-sub="video"]');
  if (card) {
    card.scrollIntoView({ behavior: 'smooth', block: 'center' });
    card.style.outline = '2px solid var(--green)';
    setTimeout(() => { card.style.outline = ''; }, 1600);
  }
  toast(`${v.title} · ${v.stage} · ${v.minutes}분을 흘려듣기에 넣었어요`);
}

/* ---------- 수학 문제집 단계표 검색 ---------- */
function searchMath(q, limit) {
  const s = normVid(q);
  if (!s) return [];
  const sN = s.replace(/\s+/g, '');
  const words = s.split(' ').filter(Boolean);
  const hits = [];
  for (const m of MATHBOOKS) {
    const t = normVid(m.title), p = normVid(m.publisher || ''), path = normVid(m.path || '');
    const tN = t.replace(/\s+/g, '');
    let sc = 0;
    if (t.startsWith(s) || tN.startsWith(sN)) sc = 4;
    else if (t.includes(s) || tN.includes(sN)) sc = 3;
    else if (p.includes(s)) sc = 2;
    else if (path.includes(s)) sc = 1;
    else if (words.every(w => t.includes(w) || p.includes(w) || path.includes(w))) sc = 1;
    if (sc) hits.push([sc, m]);
  }
  hits.sort((a, b) => b[0] - a[0] || a[1].title.localeCompare(b[1].title, 'ko'));
  return hits.slice(0, limit || 12).map(x => x[1]);
}

function renderMathResults(q, box, card) {
  if (!box) return;
  if (!q.trim()) { box.innerHTML = ''; return; }
  const list = searchMath(q, 12);
  if (!list.length) {
    box.innerHTML = '<p class="vp-empty">찾는 문제집이 없어요. 다른 검색어로 시도해 보세요.</p>';
    return;
  }
  box.innerHTML = list.map((m, i) => `
    <button class="vp-item" data-mi="${i}">
      <div class="vp-info">
        <div class="vp-title">${esc(m.title)}</div>
        <div class="vp-meta"><span class="vp-badge">${esc(m.path || '')}</span>${esc(m.publisher || '')}</div>
      </div>
      <div class="vp-min">메모<b>+</b></div>
    </button>`).join('');
  box.querySelectorAll('.vp-item').forEach(b => {
    b.onclick = () => {
      const m = list[+b.dataset.mi];
      const memoEl2 = card.querySelector('.note-memo');
      const line = `[${m.path}] ${m.title}${m.publisher ? ' (' + m.publisher + ')' : ''}`;
      memoEl2.value = memoEl2.value ? (memoEl2.value.includes(m.title) ? memoEl2.value : memoEl2.value + '\n' + line) : line;
      saveCurrentNoteItem('math', (parseInt(card.querySelector('.in-h').value, 10) || 0) * 60 +
        (parseInt(card.querySelector('.in-m').value, 10) || 0), memoEl2.value.trim());
      toast(`${m.title} 을(를) 수학 메모에 담았어요`);
      box.innerHTML = '';
      card.querySelector('#mathQ').value = '';
    };
  });
}

function saveCurrentNoteItem(subId, min, memo) {
  const note = Store.getNote(ui.noteWho, ui.noteDate);
  if (!note.items) note.items = {};
  note.items[subId] = { min: Math.max(0, min), memo: memo || '' };
  Store.saveNote(ui.noteWho, ui.noteDate, note.items);
}

function updateNoteTotals() {
  const note = Store.getNote(ui.noteWho, ui.noteDate);
  let engMin = 0;
  let otherMin = 0;

  const chipsBox = $('#noteStatusChips');
  if (chipsBox) chipsBox.innerHTML = '';

  NOTE_SUBJECTS.forEach(s => {
    const it = (note.items && note.items[s.id]) || { min: 0 };
    const m = it.min || 0;
    if (s.group === 'english') engMin += m;
    else otherMin += m;

    if (chipsBox) {
      const shortName = s.name.replace('영어 > ', '');
      const chip = document.createElement('span');
      if (m > 0) {
        chip.className = 'status-chip done';
        chip.textContent = `☑️ ${shortName} ${fmtHM(m)}`;
      } else {
        chip.className = 'status-chip';
        chip.textContent = `◻️ ${shortName} 미입력`;
      }
      chipsBox.appendChild(chip);
    }
  });

  const totalMin = engMin + otherMin;

  const engEl = $('#engSubtotal');
  if (engEl) engEl.textContent = fmtHM(engMin);
  const otherEl = $('#otherSubtotal');
  if (otherEl) otherEl.textContent = fmtHM(otherMin);
  const totalEl = $('#noteTotalTime');
  if (totalEl) totalEl.textContent = fmtHM(totalMin);
  const topTotalEl = $('#noteDayTotalTop');
  if (topTotalEl) topTotalEl.textContent = '오늘 총 ' + fmtHM(totalMin);
}

function renderMiniCalendar() {
  const calGrid = $('#noteCalGrid');
  if (!calGrid) return;
  calGrid.innerHTML = '';

  const label = $('#calMonthLabel');
  if (label) label.textContent = `${ui.calYear}년 ${ui.calMonth}월`;

  const daysHead = ['일', '월', '화', '수', '목', '금', '토'];
  daysHead.forEach(d => {
    const h = document.createElement('div');
    h.className = 'cal-day-head';
    h.textContent = d;
    calGrid.appendChild(h);
  });

  const firstDay = new Date(ui.calYear, ui.calMonth - 1, 1).getDay();
  const lastDate = new Date(ui.calYear, ui.calMonth, 0).getDate();
  const prevLastDate = new Date(ui.calYear, ui.calMonth - 1, 0).getDate();

  const notes = Store.listNotes(ui.noteWho);
  const noteDates = new Set();
  notes.forEach(n => {
    let sum = 0;
    for (const k in (n.items || {})) sum += (n.items[k].min || 0);
    if (sum > 0) noteDates.add(n.date);
  });

  for (let i = firstDay - 1; i >= 0; i--) {
    const d = document.createElement('div');
    d.className = 'cal-day other-month';
    d.textContent = prevLastDate - i;
    calGrid.appendChild(d);
  }

  for (let i = 1; i <= lastDate; i++) {
    const dateStr = `${ui.calYear}-${String(ui.calMonth).padStart(2, '0')}-${String(i).padStart(2, '0')}`;
    const btn = document.createElement('button');
    btn.className = 'cal-day';
    btn.textContent = i;
    if (dateStr === todayStr()) btn.classList.add('today');
    if (dateStr === ui.noteDate) btn.classList.add('selected');
    if (noteDates.has(dateStr)) btn.classList.add('has-note');

    btn.onclick = () => {
      ui.noteDate = dateStr;
      renderNote();
    };
    calGrid.appendChild(btn);
  }
}

/* ============================================================ 학습 시간 통계 2차 (2027-01-01)
   일 평균(39724) · 월간(39726) · 그래프 — 학년도(3월~다음해 2월) 12개월, '분' 대신 h/m 표기 */
function statTimeWho() { return ui.who === 'jiu' ? 'jiu' : 'eunwoo'; }

/* 날짜별 과목 시간 색인 — pfSubjectMin(책벌레 연동·직접 수정 우선) + 날짜 버전 그룹 */
function statTimeIndex(who, notes) {
  const metas = pfStatsMeta(who, notes);
  const metaById = new Map(metas.map(s => [s.id, s]));
  const days = new Map();
  for (const n of (notes || [])) {
    if (!n || !n.date) continue;
    let total = 0, eng = 0; const byId = {};
    for (const s of metas) {
      const m = pfSubjectMin(n, s.id);
      if (!(m > 0)) continue;
      byId[s.id] = (byId[s.id] || 0) + m;
      total += m;
      if (pfGroupOn(who, n.date, s.id) === 'english') eng += m;
    }
    if (!total) continue;
    const cur = days.get(n.date);
    if (cur) { cur.total += total; cur.eng += eng; for (const k in byId) cur.byId[k] = (cur.byId[k] || 0) + byId[k]; }
    else days.set(n.date, { total, eng, byId });
  }
  return { metas, metaById, days };
}

/* 과목 표시 이름 — 39724 · 39726 캡처처럼 */
function statSubjectLabel(id) {
  const map = {
    video: '흘려듣기', engListen: '집중듣기', engRead: '영어책읽기', engWorkbook: '영어 워크북',
    koreanRead: '한글책읽기', math: '수학', exercise: '운동', piano: '피아노', violin: '바이올린'
  };
  return map[id] || null;
}
function statSubjectName(idx, id) {
  if (id === 'koreanRead') return '한글책읽기';
  const fixed = statSubjectLabel(id);
  if (fixed) return fixed;
  const m = idx.metaById.get(id);
  return m ? (pfShortName(m.name) || m.name || id) : id;
}

/* 일 평균 표의 과목 줄 — 39724 순서 */
function statDailyRows(who, idx) {
  const today = todayStr();
  const cur = pfSubjectsOn(who, today);
  const used = new Set();
  const rows = [];
  const hasRec = id => { for (const d of idx.days.values()) if (d.byId[id]) return true; return false; };
  const push = id => {
    if (used.has(id)) return;
    used.add(id);
    rows.push({ key: id, label: statSubjectName(idx, id), kind: 'sub', ids: [id] });
  };
  ['video', 'engListen', 'engRead', 'engWorkbook'].forEach(push);
  rows.push({ key: 'engSub', label: '영어 소계', kind: 'engSub', ids: [] });
  ['koreanRead', 'math', 'exercise'].forEach(push);
  /* 마지막 전용 과목(은우 피아노 · 지우 바이올린)과 그 밖의 현재 과목 — 영어 영역 과목은 소계에 들어간다 */
  for (const s of cur) {
    if (used.has(s.id)) continue;
    if (s.group === 'english') continue;
    push(s.id);
  }
  /* 지금 설정엔 없지만 옛 기록에 남은 과목(숨김·이름 변경 전) */
  for (const s of idx.metas) {
    if (used.has(s.id)) continue;
    if (pfGroupOn(who, today, s.id) === 'english') continue;
    if (!hasRec(s.id)) continue;
    push(s.id);
  }
  rows.push({ key: 'total', label: '총시간', kind: 'total', ids: [] });
  return rows;
}
function statRowMinOfDay(day, row) {
  if (row.kind === 'engSub') return day.eng;
  if (row.kind === 'total') return day.total;
  let s = 0;
  for (const id of row.ids) s += (day.byId[id] || 0);
  return s;
}

/* 일 평균 (39724) — 왼쪽 구분 고정 + 12개월(3월~다음해 2월) + 연간(총기록일) */
function renderTimeDaily(who, notes) {
  const box = $('#statTimeDaily');
  if (!box) return;
  const idx = statTimeIndex(who, notes);
  const curSY = new Date().getFullYear();
  const dataSY = [...new Set([...idx.days.keys()].map(d => syOf(d)))].sort((a, b) => a - b);
  const minSY = Math.min(curSY, ...(dataSY.length ? dataSY : [curSY]));
  const maxSY = curSY;
  let sy = +ui.statDailySY || curSY;
  if (sy < minSY) sy = minSY;
  if (sy > maxSY) sy = maxSY;
  ui.statDailySY = sy;
  const months = syMonths(sy);
  const rows = statDailyRows(who, idx);

  const monthAgg = months.map(mo => {
    const days = [];
    for (const [ds, obj] of idx.days) if (ds.slice(0, 7) === mo.key) days.push(obj);
    return { mo, n: days.length, byRow: rows.map(r => days.reduce((s, d) => s + statRowMinOfDay(d, r), 0)) };
  });
  const yearDays = monthAgg.reduce((s, m) => s + m.n, 0);
  const yearByRow = rows.map((r, i) => monthAgg.reduce((s, m) => s + m.byRow[i], 0));

  /* 2027-01-01: 학년도 이동을 풀폭 연초록 제목 띠 오른쪽으로 (영어 3종 · 학습 진행률과 같은 모양, 360px에서는 자동 줄바꿈) */
  let html = `<div class="card-head sy-head"><h2 class="card-title">일평균 학습 시간</h2>
    <div class="sy-nav">
      <button type="button" class="sy-btn" data-daily-sy="-1" aria-label="이전 학년도"${sy <= minSY ? ' disabled' : ''}>‹</button>
      <span class="sy-lab">${esc(syNavLabel(who, sy))}</span>
      <button type="button" class="sy-btn" data-daily-sy="1" aria-label="다음 학년도"${sy >= maxSY ? ' disabled' : ''}>›</button>
    </div>
  </div>
  <p class="hint">*월별 &lt;기록일수&gt;를 누르면 그 달 월간 보기로 이동합니다.</p>`;

  html += `<div class="stat-matrix-scroll"><table class="stat-sy-table smt-daily">`;
  html += `<thead><tr><th class="smt-corner" rowspan="2">구분</th><th class="smt-yr" colspan="12">${sy}년</th><th class="smt-annual" rowspan="2">연간<br><span>(총기록일)</span></th></tr><tr>`;
  for (const mo of months) html += `<th class="smt-mo">${mo.label}</th>`;
  html += `</tr></thead><tbody>`;
  html += `<tr class="smt-row-rec"><th class="smt-corner smt-rh">기록일수</th>`;
  monthAgg.forEach(m => {
    html += m.n
      ? `<td class="smt-days" data-month="${m.mo.key}" role="button" tabindex="0">${m.n}일</td>`
      : `<td class="smt-z" data-month="${m.mo.key}">-</td>`;
  });
  html += `<td class="smt-annual smt-days-tot">(${yearDays}일)</td></tr>`;

  rows.forEach((r, i) => {
    const cls = r.kind === 'total' ? 'smt-row-total' : r.kind === 'engSub' ? 'smt-row-engsub' : 'smt-row-sub';
    html += `<tr class="${cls}" data-row="${esc(r.key)}"><th class="smt-corner smt-rh">${esc(r.label)}</th>`;
    monthAgg.forEach(m => {
      const tot = m.byRow[i];
      if (!m.n || !tot) { html += '<td class="smt-z">-</td>'; return; }
      const v = Math.round(tot / m.n);
      html += `<td class="smt-val">${v > 0 ? fmtHMShort(v) : '&lt;1m'}</td>`;
    });
    const ytot = yearByRow[i];
    let ytxt = '-';
    if (yearDays && ytot) { const v = Math.round(ytot / yearDays); ytxt = v > 0 ? fmtHMShort(v) : '&lt;1m'; }
    html += `<td class="smt-annual smt-val">${ytxt}</td></tr>`;
  });
  html += `</tbody></table></div>`;
  html += `<p class="hint">일 평균 = 그 달 기록한 날 기준 과목별 하루 평균이에요. 연간은 1년 기록일수로 나눈 값 (예: 1h 21m · 4h 46m).</p>`;
  box.innerHTML = html;

  $$('#statTimeDaily .sy-btn[data-daily-sy]').forEach(b => {
    b.onclick = () => { ui.statDailySY = sy + (+b.dataset.dailySy); renderTimeStats(); };
  });
  $$('#statTimeDaily td[data-month]').forEach(td => {
    const go = () => { ui.statMonth = td.dataset.month; ui.statMonthFilter = 'all'; renderTimeStats(); const el = $('#statTimeMonth'); if (el) el.scrollIntoView({ block: 'start' }); };
    td.onclick = go;
    td.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } };
  });
}

/* 영어3종 (39740) — 학년도 12개월(3월~2월) 영어 3종 누적 직각 막대(가로 스크롤 · 가로 눈금 기준선).
   값 = 그 달 기록일 기준 일평균 시간. 위 체크박스로 흘려듣기 · 집중듣기 · 영어책읽기를 켜고 끈다. */
const ENG3_SERIES = [
  { key: 'video', label: '흘려듣기' },
  { key: 'listen', label: '집중듣기' },
  { key: 'read', label: '영어책읽기' }
];
/* 2027-01-01: 하단 탭바 아이콘 3색 — 흘려듣기 포트폴리오(#f87171) · 집중듣기 책벌레(#fde68a) · 영어책읽기 책나무(#7fd08f) */
/* 2027-01-01 (사용자 선택 '1' 모던 파스텔): 흘려듣기 스틸블루 · 집중듣기 살구 · 영어책읽기 세이지민트 — 은우·지우 공통 */
const ENG3_COLORS = {
  eunwoo: { video: '#2563eb', listen: '#f59e0b', read: '#84cc16' },
  jiu: { video: '#2563eb', listen: '#f59e0b', read: '#84cc16' }
};
/* 체크박스 라벨 글씨 — 사이트 원색(블루·앰버·라임)의 진한 짝 */
const ENG3_LABEL_COLORS = {
  eunwoo: { video: '#2563eb', listen: '#b45309', read: '#4d7c0f' },
  jiu: { video: '#2563eb', listen: '#b45309', read: '#4d7c0f' }
};
function eng3On(key) {
  if (!ui.eng3) ui.eng3 = { video: true, listen: true, read: true };
  return ui.eng3[key] !== false;
}
function renderTimeEnglish3(who, notes) {
  const box = $('#eng3Chart');
  if (!box) return;
  if (!ui.eng3) ui.eng3 = { video: true, listen: true, read: true };
  const idx = statTimeIndex(who, notes);
  const curSY = new Date().getFullYear();
  const dataSY = [...new Set([...idx.days.keys()].map(d => syOf(d)))].sort((a, b) => a - b);
  const minSY = Math.min(curSY, ...(dataSY.length ? dataSY : [curSY]));
  let sy = +ui.statEng3SY || +ui.statDailySY || curSY;
  if (sy < minSY) sy = minSY;
  if (sy > curSY) sy = curSY;
  ui.statEng3SY = sy;
  const months = syMonths(sy);
  const palette = ENG3_COLORS[who === 'jiu' ? 'jiu' : 'eunwoo'];
  const labPal = ENG3_LABEL_COLORS[who === 'jiu' ? 'jiu' : 'eunwoo'];

  /* 달별 합계(분) · 기록일수 — 기록일 = 그 달에 시간 기록이 있는 날(일평균 표의 기록일수와 같은 기준) */
  const sums = months.map(() => ({ video: 0, listen: 0, read: 0, days: 0 }));
  for (const [ds, day] of idx.days) {
    if (syOf(ds) !== sy) continue;
    const si = months.findIndex(mo => mo.key === ds.slice(0, 7));
    if (si < 0) continue;
    const o = sums[si];
    o.days += 1;
    o.video += day.byId['video'] || 0;
    o.listen += day.byId['engListen'] || 0;
    o.read += day.byId['engRead'] || 0;
  }
  const on = { video: eng3On('video'), listen: eng3On('listen'), read: eng3On('read') };
  const avgs = sums.map(o => {
    const d = Math.max(1, o.days);
    return {
      video: on.video ? o.video / d / 60 : 0,
      listen: on.listen ? o.listen / d / 60 : 0,
      read: on.read ? o.read / d / 60 : 0
    };
  });
  const totals = avgs.map(a => a.video + a.listen + a.read);
  const maxH = Math.max(0, ...totals);
  const steps = [1, 2, 5, 10, 20];
  let step = steps[steps.length - 1];
  for (const s of steps) { if (maxH <= s * 5) { step = s; break; } }
  const top = Math.max(step, Math.ceil(maxH / step) * step);
  const ticks = []; for (let t = 0; t <= top + 1e-9; t += step) ticks.push(Math.round(t * 100) / 100);
  const fmtTick = t => Number.isInteger(t) ? String(t) : t.toFixed(1);
  const ylabs = ticks.slice().reverse().map(t => `<span>${fmtTick(t)}</span>`).join('');
  const grid = ticks.map(t => `<i class="e3-gl" style="bottom:${(t / top * 100).toFixed(2)}%"></i>`).join('');
  const cols = avgs.map((a, i) => {
    const segs = ENG3_SERIES.map(s => {
      const v = a[s.key]; if (!(v > 0)) return '';
      const pct = Math.min(100, v / top * 100);
      return `<i class="e3-seg" data-k="${s.key}" style="height:${pct.toFixed(2)}%;background:${palette[s.key]}"></i>`;
    }).join('');
    const o = sums[i];
    const tip = `${months[i].label} · 기록 ${o.days}일 · 일평균 ${totals[i] ? totals[i].toFixed(1) : 0}시간`;
    return `<div class="e3-col" data-mi="${i}" title="${esc(tip)}"><div class="e3-stack">${segs}</div></div>`;
  }).join('');
  const xlabs = months.map(mo => `<span class="e3-xl" data-mi="${months.indexOf(mo)}">${mo.label}</span>`).join('');
  box.innerHTML = `<div class="e3-unit">(시간)</div>
    <div class="e3-body">
      <div class="e3-y">${ylabs}</div>
      <div class="e3-scroll"><div class="e3-inner">
        <div class="e3-plot"><div class="e3-grid">${grid}</div><div class="e3-cols">${cols}</div></div>
        <div class="e3-xlabs">${xlabs}</div>
      </div></div>
    </div>`;

  /* 전용 학년도 이동 줄 — 요소는 HTML에 있고, 글자·화살표 상태만 여기서 그린다 */
  const syT = $('#eng3SyTitle');
  if (syT) syT.textContent = syNavLabel(who, sy);
  $$('#statEng3Card .sy-btn[data-eng3-sy]').forEach(b => {
    const d = +b.dataset.eng3Sy;
    b.disabled = d < 0 ? sy <= minSY : sy >= curSY;
    b.onclick = () => { ui.statEng3SY = sy + d; renderTimeStats(); };
  });

  /* 체크박스 색·상태 동기화 + 클릭 시 누적 막대 즉시 갱신 */
  $$('#eng3Toggles input[data-e3]').forEach(inp => {
    const k = inp.dataset.e3;
    inp.checked = on[k];
    inp.style.accentColor = labPal[k] || palette[k] || '#2563eb';
    const lab = inp.closest('.eng3-tg');
    if (lab) { lab.style.color = labPal[k] || palette[k] || '#111827'; lab.classList.toggle('off', !on[k]); }
    inp.onchange = () => {
      if (!ui.eng3) ui.eng3 = { video: true, listen: true, read: true };
      ui.eng3[k] = inp.checked;
      renderTimeEnglish3(who, notes);
    };
  });
}

/* 2027-01-02: 학습 진행률 막대 아래 과목 이름 — 390px 한 화면에 9과목이 들어가며 칸이 좁아(≈34px)
   긴 이름은 두 줄로 접힌다. 끊는 자리를 '흘려|듣기 · 집중|듣기 · 영어책|읽기 · 한글책|읽기' 로 고르게 표시한다. */
function mpLabHtml(name) {
  const t = String(name == null ? '' : name);
  const m = t.match(/^(흘려|집중|영어책|한글책)(?=듣기|읽기)/);
  return esc(m ? m[1] + '\u200b' + t.slice(m[1].length) : t);
}
/* 월간 (39726) — 과목별 진행률 직각 막대(진행일수 · 안한 날 · %) — 2027-01-01 'N월 학습시간' 달력 카드 제거 */
function renderTimeMonth(who, notes) {
  const box = $('#statTimeMonth');
  if (!box) return;
  const idx = statTimeIndex(who, notes);
  const curM = todayStr().slice(0, 7);
  const dataMonths = [...new Set([...idx.days.keys()].map(d => d.slice(0, 7)))].sort();
  /* 2027-01-01: 처음 열 때는 조회 당일이 속한 달(오늘 2027년 1월). ‹ › 로 고른 달은 세션 동안 유지 */
  if (!ui.statMonth || !/^\d{4}-\d{2}$/.test(ui.statMonth)) {
    ui.statMonth = curM;
  }
  if (ui.statMonth > curM) ui.statMonth = curM;
  if (dataMonths.length && ui.statMonth < dataMonths[0]) ui.statMonth = dataMonths[0];
  const [Y, M] = ui.statMonth.split('-').map(Number);
  const dim = daysInMonth(Y, M);
  const isCurMonth = ui.statMonth === curM;
  const elapsedDays = isCurMonth ? new Date().getDate() : dim;
  const monthSubs = pfSubjectsOn(who, `${Y}-${String(M).padStart(2, '0')}-${String(dim).padStart(2, '0')}`);

  const monthDays = new Map();
  for (const [ds, obj] of idx.days) if (ds.slice(0, 7) === ui.statMonth) monthDays.set(+ds.slice(8, 10), obj);
  const doneOf = id => { let n = 0; for (const d of monthDays.values()) if (d.byId[id] > 0) n++; return n; };

  /* 진행률 과목: 그 달에 기록이 있거나 핵심 연동 과목(4개)은 0이어도 보여 준다 */
  const progSubs = [];
  const seen = new Set();
  for (const s of monthSubs) {
    if (seen.has(s.id)) continue;
    if (PF_LOCKED_SUBS.has(s.id) || doneOf(s.id) > 0) { progSubs.push(s); seen.add(s.id); }
  }
  for (const s of idx.metas) {
    if (seen.has(s.id)) continue;
    if (doneOf(s.id) > 0) { progSubs.push(s); seen.add(s.id); }
  }

  const prevM = monthShift(ui.statMonth, -1), nextM = monthShift(ui.statMonth, 1);
  const goal = Math.max(1, elapsedDays);
  let progHtml = '';
  for (const s of progSubs) {
    const done = doneOf(s.id);
    const miss = Math.max(0, goal - done);
    const pct = Math.round(done / goal * 100);
    const dh = done / goal * 100 * 0.84;
    const mh = miss / goal * 100 * 0.84;
    progHtml += `<div class="mp-col" data-sub="${esc(s.id)}">
      <div class="mp-plot">
        <div class="mp-pair">
          <div class="mp-bw"><span class="mp-cnt">${done}</span><i class="mp-bar done" style="height:${dh.toFixed(1)}%"></i></div>
          <div class="mp-bw"><span class="mp-cnt miss">${miss}</span><i class="mp-bar miss" style="height:${mh.toFixed(1)}%"></i></div>
        </div>
        <span class="mp-pct" style="bottom:${Math.max(1, dh - 14).toFixed(1)}%">${pct}%</span>
      </div>
      <div class="mp-lab">${mpLabHtml(statSubjectName(idx, s.id))}</div>
    </div>`;
  }

  /* 2027-01-01: 'N월 학습시간' 달력 카드 제거 · 제목 띠 [학습 진행률 | < 2027년 1월 >] — 월 이동은 띠 오른쪽(좌으면 아래로 접힘) */
  box.innerHTML = `
    <div class="card month-card">
      <div class="card-head month-head">
        <h2 class="card-title">학습 진행률</h2>
        <div class="month-nav">
          <button type="button" class="mn-btn" data-mn="-1" aria-label="이전 달"${prevM < (dataMonths[0] || prevM) ? ' disabled' : ''}>‹</button>
          <span class="mn-title" id="monthNavTitle">${Y}년 ${M}월</span>
          <button type="button" class="mn-btn" data-mn="1" aria-label="다음 달"${nextM > curM ? ' disabled' : ''}>›</button>
        </div>
      </div>
      <div class="mp-chart">${progHtml || '<p class="hint">이 달에는 진행 기록이 없어요.</p>'}</div>
      <div class="mp-legend"><span><i class="done"></i>진행일수</span><span><i class="miss"></i>안한 날</span></div>
    </div>`;

  $$('#statTimeMonth .mn-btn').forEach(b => {
    b.onclick = () => { ui.statMonth = monthShift(ui.statMonth, +b.dataset.mn); ui.statMonthFilter = 'all'; renderTimeStats(); };
  });
}

/* 학습 시간 통계 진입점 — 영어3종 → 일평균 12개월 표 → < N월 학습 진행률 > 막대 (2027-01-01) */
function renderTimeStats() {
  const who = statTimeWho();
  const notes = Store.listNotes(who);
  renderTimeDaily(who, notes);
  renderTimeEnglish3(who, notes);
  renderTimeMonth(who, notes);
}

function renderTimeWeekChart(notes) {
  const box = $('#chartTimeWeek');
  if (!box) return;
  box.innerHTML = '';

  const now = new Date();
  const weeks = [];
  for (let i = 11; i >= 0; i--) {
    const d = new Date(now.getTime() - i * 7 * 86400000);
    const wStart = weekStartOf(d.toISOString().slice(0, 10));
    if (!weeks.some(w => w.key === wStart)) {
      weeks.push({ key: wStart, label: wStart.slice(5).replace('-', '/') });
    }
  }

  const weekSums = new Map();
  weeks.forEach(w => weekSums.set(w.key, { total: 0, eng: 0, other: 0, subs: {} }));
  const who = statTimeWho();
  const metas = pfStatsMeta(who, notes);

  notes.forEach(n => {
    if (!n.date) return;
    const wStart = weekStartOf(n.date);
    if (!weekSums.has(wStart)) return;
    const st = weekSums.get(wStart);
    for (const s of metas) {
      const m = pfSubjectMin(n, s.id);
      if (!(m > 0)) continue;
      st.total += m;
      if (pfGroupOn(who, n.date, s.id) === 'english') st.eng += m;
      else st.other += m;
      st.subs[s.id] = (st.subs[s.id] || 0) + m;
    }
  });

  const maxTotal = Math.max(60, ...[...weekSums.values()].map(w => w.total));

  weeks.forEach(w => {
    const data = weekSums.get(w.key);
    const hours = Math.round(data.total / 60 * 10) / 10;
    const pct = Math.round(data.total / maxTotal * 100);

    const bar = document.createElement('button');
    bar.className = 'bar';
    bar.innerHTML = `
      <div class="n">${hours > 0 ? hours + 'h' : ''}</div>
      <div class="col"><div class="fill" style="height:${Math.max(2, pct)}%"></div></div>
      <div class="l">${w.label}</div>
    `;

    bar.onclick = () => {
      box.querySelectorAll('.bar').forEach(b => b.classList.remove('on'));
      bar.classList.add('on');
      showTimePeriodDetail(`${w.label} 주간 과목별 시간`, data);
    };

    box.appendChild(bar);
  });
}

function renderTimeMonthChart(notes) {
  const box = $('#chartTimeMonth');
  if (!box) return;
  box.innerHTML = '';

  const curYear = ui.timeStatYear || String(CUR_YEAR);
  const sel = $('#timeYearSel');
  if (sel) {
    sel.innerHTML = `<option value="${CUR_YEAR}">${CUR_YEAR}년</option><option value="${CUR_YEAR - 1}">${CUR_YEAR - 1}년</option>`;
    sel.value = curYear;
  }

  const months = [];
  for (let m = 1; m <= 12; m++) {
    const mStr = `${curYear}-${String(m).padStart(2, '0')}`;
    months.push({ key: mStr, label: `${m}월` });
  }

  const monthSums = new Map();
  months.forEach(m => monthSums.set(m.key, { total: 0, eng: 0, other: 0, subs: {} }));
  const who = statTimeWho();
  const metas = pfStatsMeta(who, notes);

  notes.forEach(n => {
    if (!n.date) return;
    const mKey = n.date.slice(0, 7);
    if (!monthSums.has(mKey)) return;
    const st = monthSums.get(mKey);
    for (const s of metas) {
      const m = pfSubjectMin(n, s.id);
      if (!(m > 0)) continue;
      st.total += m;
      if (pfGroupOn(who, n.date, s.id) === 'english') st.eng += m;
      else st.other += m;
      st.subs[s.id] = (st.subs[s.id] || 0) + m;
    }
  });

  const maxTotal = Math.max(60, ...[...monthSums.values()].map(m => m.total));

  months.forEach(m => {
    const data = monthSums.get(m.key);
    const hours = Math.round(data.total / 60 * 10) / 10;
    const pct = Math.round(data.total / maxTotal * 100);

    const bar = document.createElement('button');
    bar.className = 'bar';
    bar.innerHTML = `
      <div class="n">${hours > 0 ? hours + 'h' : ''}</div>
      <div class="col"><div class="fill" style="height:${Math.max(2, pct)}%"></div></div>
      <div class="l">${m.label}</div>
    `;

    bar.onclick = () => {
      box.querySelectorAll('.bar').forEach(b => b.classList.remove('on'));
      bar.classList.add('on');
      showTimePeriodDetail(`${m.label} 과목별 시간`, data);
    };

    box.appendChild(bar);
  });
}

function showTimePeriodDetail(title, data) {
  const card = $('#timeDetailCard');
  if (!card) return;
  card.hidden = false;
  $('#timeDetailTitle').textContent = title + ` · 총 ${fmtHMShort(data.total)}`;

  const content = $('#timeDetailContent');
  content.innerHTML = `
    <div class="td-row" style="background:#f4f4f5;border:1px solid #e8e1d4">
      <span class="tname">영어 총시간</span>
      <span class="tval">${fmtHMShort(data.eng)}</span>
    </div>
    <div class="td-row" style="background:#fdf6ec;border:1px solid #f5d39e">
      <span class="tname">영어 外 총시간</span>
      <span class="tval" style="color:#b86a04">${fmtHMShort(data.other)}</span>
    </div>
  `;

  const who = statTimeWho();
  const metas = pfStatsMeta(who, Store.listNotes(who));
  metas.forEach(s => {
    const m = (data.subs && data.subs[s.id]) || 0;
    if (m > 0) {
      const row = document.createElement('div');
      row.className = 'td-row';
      row.innerHTML = `<span class="tname">${esc(s.name)}</span><span class="tval">${fmtHMShort(m)}</span>`;
      content.appendChild(row);
    }
  });
  card.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

/* 책단계분석 (39728) — 학년도(3월~다음해 2월) · 분기별|연도별 · 쪽수|권수
   한글책(JK10~JK1 · 총 쪽수 · 한:영 비율) + 영어책(J10~J1) */
function renderBookStageAnalysis() {
  const wrap = $('#statStageWrap'), titleEl = $('#statStageTitle'), periodEl = $('#statStagePeriod'), noteEl = $('#statStageNote');
  if (!wrap) return;
  const who = ui.who === 'jiu' ? 'jiu' : (ui.who === 'all' ? 'all' : 'eunwoo');
  const mode = ui.statStageMode === 'year' ? 'year' : 'quarter';
  const unit = ui.statStageUnit === 'books' ? 'books' : 'pages';
  $$('#statStageModeSwitch button').forEach(b => {
    const on = (b.dataset.md || 'quarter') === mode;
    b.classList.toggle('on', on); b.setAttribute('aria-selected', on ? 'true' : 'false');
  });
  $$('#statStageUnitSwitch button').forEach(b => {
    const on = (b.dataset.un || 'pages') === unit;
    b.classList.toggle('on', on); b.setAttribute('aria-selected', on ? 'true' : 'false');
  });
  if (!ui.statStageUnit) ui.statStageUnit = unit;

  const reads = (Store.state.reads || []).filter(r => r.date && (who === 'all' || r.who === who));
  const curSY = new Date().getFullYear();
  const dataSY = [...new Set(reads.map(r => syOf(r.date)))].sort((a, b) => a - b);
  const minSY = Math.min(curSY, ...(dataSY.length ? dataSY : [curSY]));
  const maxSY = curSY;
  let sy = +ui.statStageSY || curSY;
  if (sy < minSY) sy = minSY;
  if (sy > maxSY) sy = maxSY;
  ui.statStageSY = sy;

  if (titleEl) titleEl.textContent = syNavLabel(who === 'all' ? 'eunwoo' : who, sy);
  const prevB = $('#statStagePrev'), nextB = $('#statStageNext');
  if (prevB) { prevB.disabled = sy <= minSY; prevB.onclick = () => { ui.statStageSY = sy - 1; renderBookStageAnalysis(); }; }
  if (nextB) { nextB.disabled = sy >= maxSY; nextB.onclick = () => { ui.statStageSY = sy + 1; renderBookStageAnalysis(); }; }
  if (periodEl) periodEl.textContent = mode === 'year' ? `연도별 · ${sy}년 1월 ~ 12월` : `${sy}년 1월 ~ 12월`;

  const unitVal = r => unit === 'pages' ? readPagesNum(r) : 1;
  const unitWord = unit === 'pages' ? '쪽' : '권';
  const koStg = b => { const lv = String((b && b.level) || '').trim(); return /^JK\d+$/.test(lv) ? lv : 'JK-'; };
  const enStg = b => { const lv = String((b && b.level) || '').trim(); return /^J\d+$/.test(lv) ? 'J' + (+lv.slice(1)) : 'J-'; };

  let cols, colKeys;
  if (mode === 'quarter') {
    cols = [
      { label: '1월~3월', q: 0 }, { label: '4월~6월', q: 1 }, { label: '7월~9월', q: 2 }, { label: '10월~12월', q: 3 }
    ];
    colKeys = [0, 1, 2, 3];
  } else {
    const ys = dataSY.length ? dataSY : [sy];
    cols = ys.map(y => ({ label: `${y}년`, y }));
    colKeys = ys;
  }
  const nCol = cols.length;
  const colOf = (r, syOfR) => {
    if (mode === 'year') return cols.findIndex(c => c.y === syOfR);
    const mm = +String(r.date).slice(5, 7);
    return Math.floor((mm - 1) / 3);
  };

  const koData = new Map(), enData = new Map();
  const koTot = Array(nCol).fill(0), enTot = Array(nCol).fill(0);
  for (const r of reads) {
    const b = bookOf(r.bid); if (!b) continue;
    const rsy = syOf(r.date);
    if (mode === 'quarter' && rsy !== sy) continue;
    const ci = colOf(r, rsy);
    if (ci < 0 || ci >= nCol) continue;
    const v = unitVal(r); if (!(v > 0)) continue;
    const ko = isKoBook(b);
    const map = ko ? koData : enData, tot = ko ? koTot : enTot;
    const st = ko ? koStg(b) : enStg(b);
    if (!map.has(st)) map.set(st, Array(nCol).fill(0));
    map.get(st)[ci] += v;
    tot[ci] += v;
  }

  /* 한글책 탭 → 한글책 표만(한:영 비율 행 포함), 영어책 탭 → 영어책 표만 */
  const koCat = ui.statCat === 'korean';
  const anyData = koCat ? koTot.some(v => v > 0) : enTot.some(v => v > 0);
  if (!anyData) {
    wrap.innerHTML = `<p class="hint">${sy}년에 ${koCat ? '한글책' : '영어책'} 읽은 기록이 없어요.</p>`;
    if (noteEl) noteEl.textContent = '';
    return;
  }

  const buildTable = (prefix, data, tot, headerCls, label) => {
    const base = []; for (let i = 10; i >= 1; i--) base.push(prefix + i);
    const extra = [...data.keys()].filter(s => s !== 'JK-' && s !== 'J-' && !base.includes(s)).sort(statStageSortDesc);
    const stages = base.concat(extra);
    const unknown = prefix === 'JK' ? 'JK-' : 'J-';
    let hasUnknown = false;
    const colMax = Array(nCol).fill(0);
    for (const v of data.values()) for (let i = 0; i < nCol; i++) if (v[i] > colMax[i]) colMax[i] = v[i];
    let html = `<div class="stat-matrix-scroll"><table class="stat-sy-table stg-table ${headerCls}">`;
    html += `<thead><tr><th class="smt-corner">${label}</th>`;
    cols.forEach(c => { html += `<th class="stg-h">${esc(c.label)}</th>`; });
    html += `</tr></thead><tbody>`;
    const emit = (st, arr) => {
      html += `<tr class="${st === unknown ? 'stg-none' : ''}"><th class="smt-corner smt-rh">${esc(st)}</th>`;
      for (let i = 0; i < nCol; i++) {
        const v = arr ? (arr[i] || 0) : 0;
        if (!v) { html += '<td class="stg-cell smt-z">-</td>'; continue; }
        const mx = v === colMax[i] && v > 0;
        html += `<td class="stg-cell${mx ? ' stg-mx' : ''}"><b>${v.toLocaleString()}</b><i>${statPct(v, tot[i])}</i></td>`;
      }
      html += '</tr>';
    };
    for (const st of stages) emit(st, data.get(st));
    /* 데이터에만 있는 기타 단계(있으면) */
    for (const st of data.keys()) if (!stages.includes(st) && st !== unknown) emit(st, data.get(st));
    emit(unknown, data.get(unknown));
    html += `</tbody><tfoot><tr class="stg-total"><th class="smt-corner smt-rh">총 ${unit === 'pages' ? '쪽수' : '권수'}</th>`;
    for (let i = 0; i < nCol; i++) html += `<td class="stg-cell"><b>${tot[i] ? tot[i].toLocaleString() : '-'}</b><i>${tot[i] ? '100%' : '-'}</i></td>`;
    html += `</tr>`;
    /* 한:영 비율 행 — 한글책·영어책 표 모두에 표시 (한글책 총량 : 영어책 총량 = 1 : x) */
    html += `<tr class="stg-ratio"><th class="smt-corner smt-rh">한:영</th>`;
    for (let i = 0; i < nCol; i++) {
      const ko = koTot[i], en = enTot[i];
      if (!ko && !en) { html += '<td class="stg-cell smt-z">-</td>'; continue; }
      const x = ko ? en / ko : 0;
      const cls = x > 1 ? 'rt-en' : 'rt-ko';
      html += `<td class="stg-cell stg-rt"><b class="${cls}">1 : ${x.toFixed(1)}</b></td>`;
    }
    html += `</tr>`;
    html += `</tfoot></table></div>`;
    return html;
  };

  /* 한글책 탭에서는 한글책 표만(한:영 비율 행 포함), 영어책 탭에서는 영어책 표만 */
  wrap.innerHTML = koCat
    ? buildTable('JK', koData, koTot, 'stg-ko', '한글책')
    : buildTable('J', enData, enTot, 'stg-en', '영어책');
  if (noteEl) noteEl.textContent = `${unitWord} 기준 · 각 칸에서 가장 큰 값을 강조했어요 · %는 그 기간 총합에서 차지하는 비율 · 한:영은 한글책 총${unitWord} 대 영어책 총${unitWord} 비율이에요`;
}

/* ============================================================ 이벤트 연결 */

/* ============================================================ 책벌레 모바일 UI */
ui.bugWho = ui.bugWho || 'jiu';
ui.bugTab = ui.bugTab || 'korean';
ui.bugSub = ui.bugSub || 'input';      // input | history
ui.histPage = ui.histPage || 1;
ui.histEdit = ui.histEdit || null;
ui.chalEdit = false;                 // (옛 필드 — 호환용)
ui.chalView = 'list';               // 도전! 영어책 화면 — apply(신청/수정) | list(My 목록) | mine(My 도전)
ui.chalSel = null;                  // My 목록에서 보고 있는 도전 id
ui.chalEditId = undefined;          // 신청/수정 폼이 고치는 도전 id (undefined = 아직 안 골랐음, null = 새 도전)
ui.chalPeriodId = null;             // 기간수정 팝업을 연 도전 id
ui.chalWho = null;                  // 도전 화면을 마지막으로 그린 아이(또는 글)
ui.chalLang = null;                 // 도전 화면을 마지막으로 그린 언어(english | korean)
ui.importOpen = false;              // 책벌레 > 한글책·영어책 입력 — 읽은책 가져오기 패널 열림
ui.importPeriod = 'today';          // 읽은책 가져오기 기간 — today | d1 | d2 | d3 | week
ui.rgiDate = '';                    // 읽은책 가져오기 입력 날짜
ui.rgiChecked = null;               // 읽은책 가져오기 체크한 책 id Set
ui.rgiSig = '';                     // 읽은책 가져오기 목록 서명(바뀌면 전체 체크로 초기화)
ui.lgiOpen = false;                 // 책벌레 > 집중듣기 입력 — 읽은책 가져오기 패널 열림
ui.lgiPeriod = 'today';             // 집중듣기 가져오기 기간 — today | d1 | d2 | d3 | week
ui.lgiDate = '';                    // 집중듣기 가져오기 입력 날짜
ui.lgiChecked = null;               // 집중듣기 가져오기 체크한 책 id Set
ui.lgiSig = '';                     // 집중듣기 가져오기 목록 서명(바뀌면 전체 체크로 초기화)

/* ============================================================ 책벌레 · 도전! 영어책 · 도전! 한글책 (잠수네 캡처 39748 · 39750)
   - 신청/수정: 도전 이름 · 목표 권수(100/300/500/1000 + 직접 입력) · 기간 → 저장
   - My 목록: 요약 · 응원 말풍선 · [🏆 상장 미리보기] · 나무(1그루 = 100권, 5그루 × 2줄) · 도전! 영어책/한글책 읽기 분석(단계 × 종류 표 + 누적 막대)
   - My 도전: 도전 목록(번호 · 권수(일수) · 기간/기간수정 · 제목 · 읽은 권수 · 상태 배지 · 완료 [🏆 상장] · 취소) → 행을 누르면 My 목록
   - 상장(2027-01-02 · 캡처 39752): 누쥬네엄마 Certificate of Completion 모달(이름·날짜 수정) + A4 인쇄
   - 한글책(2027-01-02): 같은 엔진 — Store.state.challenges[who].korean (기본 시드 없음 · 빈 상태 안내)
   저장: Store.state.challenges[who][lang] = [ { id, title, goal, start, end, created, updated } ] (lang: english | korean) */
const CHAL_PRESETS = [100, 300, 500, 1000];
const CHAL_STATUS_LABEL = { done: '완료', active: '진행중', fail: '미완료' };
const CHAL_LANG_META = {
  english: { label: '영어책', title: '도전! 영어책', certLine: '누쥬네도서관 도전! 영어책' },
  korean: { label: '한글책', title: '도전! 한글책', certLine: '누쥬네도서관 도전! 한글책' }
};
const CHAL_DEFAULT = {
  id: 'chal_jiu_1000', seed: 'jiu_1000', who: 'jiu', lang: 'english',
  title: '지우의 1000권읽기', goal: 1000, start: '2026-12-01', end: '2027-03-10'
};

function chalLangNow() { return ui.bugTab === 'korean' ? 'korean' : 'english'; }
function chalMeta(lang) { return CHAL_LANG_META[lang === 'korean' ? 'korean' : 'english']; }

function chalLists(who, lang) {
  lang = lang || chalLangNow();
  const st = Store.state;
  if (!st.challenges || typeof st.challenges !== 'object' || Array.isArray(st.challenges)) st.challenges = {};
  let w = st.challenges[who];
  if (!w || typeof w !== 'object' || Array.isArray(w)) w = st.challenges[who] = {};
  if (!Array.isArray(w[lang])) {
    if (w[lang] && typeof w[lang] === 'object' && +w[lang].target > 0) {
      const v = w[lang];
      w[lang] = [{
        id: 'legacy_' + who + '_' + lang,
        title: String(v.goal || '').trim() || `${whoName(who)}의 ${v.target}권읽기`,
        goal: +v.target, start: v.start || '', end: v.end || '',
        created: v.created || v.updated || Date.now(), updated: v.updated || v.created || Date.now()
      }];
    } else w[lang] = [];
  }
  return w[lang];
}

/* 지우의 기본 도전(지우의 1000권읽기 · 영어책 · 2026-12-01 ~ 2027-03-10) — 영어책만 한 번만 시드.
   사용자가 취소하거나 지워도 chalSeed 깃발이 남아 다시 생기지 않는다. 한글책은 기본 도전 없이 빈 상태. */
function seedChallengeDefaults() {
  const st = Store.state;
  if (!st.chalSeed || typeof st.chalSeed !== 'object' || Array.isArray(st.chalSeed)) st.chalSeed = {};
  if (st.chalSeed.jiuEnglish1000) return;
  st.chalSeed.jiuEnglish1000 = 1;
  const list = chalLists('jiu', 'english');
  if (list.length || list.some(c => c && c.seed === CHAL_DEFAULT.seed)) { Store.save(); return; }
  const now = Date.now();
  list.push({
    id: CHAL_DEFAULT.id, seed: CHAL_DEFAULT.seed, title: CHAL_DEFAULT.title,
    goal: CHAL_DEFAULT.goal, start: CHAL_DEFAULT.start, end: CHAL_DEFAULT.end,
    created: now, updated: now
  });
  Store.save();
}

function chalDaysBetween(a, b) { return Math.round((parseDate(b) - parseDate(a)) / 86400000); }
function chalDateAdd(s, n) { const d = parseDate(s); d.setDate(d.getDate() + n); return todayStr(d); }
/* '26.12.1 — 잠수네 캡처의 짧은 날짜 표기 */
function chalShortDate(s) {
  if (!s) return '';
  const d = parseDate(s);
  return `'${String(d.getFullYear()).slice(-2)}.${d.getMonth() + 1}.${d.getDate()}`;
}
function chalPeriodDays(ch) { return chalDaysBetween(ch.start, ch.end) + 1; }

/* 이 도전의 책인가? — 영어책 도전은 영어책만, 한글책 도전은 한글책만 */
function chalBookOk(b, lang) {
  if (!b) return false;
  return lang === 'korean' ? isKoBook(b) : !isKoBook(b);
}

/* 기간 안에 읽은 그 아이의 도전 책 기록 — 같은 날 중복이 아닌 실제 기록 건수 기준(통계와 같게) */
function chalCount(who, ch, lang) {
  lang = lang || chalLangNow();
  let n = 0;
  for (const r of (Store.state.reads || [])) {
    if (r.who !== who || !r.date) continue;
    if (ch.start && r.date < ch.start) continue;
    if (ch.end && r.date > ch.end) continue;
    if (!chalBookOk(bookOf(r.bid), lang)) continue;
    n++;
  }
  return n;
}

/* 상태 자동 판별 — 완료(목표 이상) · 진행중(오늘 <= 종료일, 목표 미만) · 미완료(종료일 지남, 목표 미만) */
function chalStatus(who, ch, lang) {
  if (chalCount(who, ch, lang) >= ch.goal) return 'done';
  if (todayStr() <= (ch.end || '')) return 'active';
  return 'fail';
}

/* 단계 × 종류 분석 — 종류별 보기(statKindOf · statStageOf)와 같은 규칙 */
function chalAnalyze(who, ch, lang) {
  lang = lang || chalLangNow();
  const cells = new Map(), stageTotal = new Map(), kindTotal = new Map();
  let grand = 0;
  for (const r of (Store.state.reads || [])) {
    if (r.who !== who || !r.date) continue;
    if (ch.start && r.date < ch.start) continue;
    if (ch.end && r.date > ch.end) continue;
    const b = bookOf(r.bid);
    if (!chalBookOk(b, lang)) continue;
    const st = statStageOf(b), k = statKindOf(b);
    if (!cells.has(st)) cells.set(st, new Map());
    const mk = cells.get(st);
    mk.set(k, (mk.get(k) || 0) + 1);
    stageTotal.set(st, (stageTotal.get(st) || 0) + 1);
    kindTotal.set(k, (kindTotal.get(k) || 0) + 1);
    grand++;
  }
  return { cells, stageTotal, kindTotal, grand };
}

/* ---------- 나무 10그루 (인라인 SVG · 2027-01-02 빵빵한 입체 나무로 업그레이드) ----------
   잠수네 39748 캡처처럼 가로로 꽉 찬 둥근 잎사귀 뭉치(lobes) + 방사형 그라디언트(radialGradient)
   + 은은한 하이라이트 + 열매·꽃 테마. 부분 채움은 위쪽부터 풍성하게 만개, 빈 나무는 같은 빵빵한 윤곽선. */
let chalSvgSeq = 0;

const CHAL_THEMES = [
  { key: 'apple', name: '사과나무', orb: 'apple', leaf: '#3f8f2b',
    light: '#cdeb8b', mid: '#84c341', dark: '#3e7c20', edge: '#417f24', tint: '#eaf6d8',
    lobes: [[50, 45, 28], [32, 33, 20], [68, 33, 20], [23, 50, 18], [77, 50, 18], [36, 64, 18], [64, 64, 18], [50, 23, 18]] },
  { key: 'lemon', name: '레몬나무', orb: 'lemon', leaf: '#3d8b2f',
    light: '#fff3a6', mid: '#fbd13f', dark: '#dd9f14', edge: '#c48d0d', tint: '#fff6cc',
    lobes: [[50, 44, 29], [34, 34, 18], [66, 34, 18], [25, 50, 17], [75, 50, 17], [37, 62, 17], [63, 62, 17], [50, 25, 17]] },
  { key: 'peach', name: '복숭아나무', orb: 'peach', leaf: '#3f8f2b',
    light: '#d3ed9c', mid: '#8fc65a', dark: '#4f8f2c', edge: '#4f8f2c', tint: '#edf7db',
    lobes: [[50, 45, 27], [31, 34, 20], [69, 34, 20], [23, 52, 17], [77, 52, 17], [36, 65, 18], [64, 65, 18], [50, 24, 17]] },
  { key: 'cherry', name: '벚꽃나무', orb: 'blossom', leaf: '#5aa94b',
    light: '#ffe4f1', mid: '#f9a8d4', dark: '#e26aa8', edge: '#d9649f', tint: '#fde6f2',
    lobes: [[50, 45, 29], [30, 36, 19], [70, 36, 19], [22, 52, 17], [78, 52, 17], [34, 66, 18], [66, 66, 18], [50, 24, 18]] },
  { key: 'tangerine', name: '귤나무', orb: 'tangerine', leaf: '#2e7d32',
    light: '#a9d97a', mid: '#6fae3d', dark: '#2f6b1e', edge: '#356f22', tint: '#e6f3d3',
    lobes: [[50, 45, 28], [33, 32, 19], [67, 32, 19], [24, 49, 18], [76, 49, 18], [37, 63, 18], [63, 63, 18], [50, 24, 17]] },
  { key: 'grape', name: '포도나무', orb: 'grape', leaf: '#4c9a2a',
    light: '#e0d8ff', mid: '#a78bfa', dark: '#6d4bd8', edge: '#6d4bd8', tint: '#f0ebff',
    lobes: [[50, 48, 27], [34, 38, 19], [66, 38, 19], [25, 56, 17], [75, 56, 17], [37, 68, 17], [63, 68, 17], [50, 28, 16]] },
  { key: 'mint', name: '민트나무', orb: 'mint', leaf: '#2fa37a',
    light: '#c9f7e3', mid: '#6fe3b5', dark: '#1fa97c', edge: '#1fa97c', tint: '#def9ee',
    lobes: [[50, 45, 28], [32, 35, 19], [68, 35, 19], [23, 51, 18], [77, 51, 18], [36, 64, 18], [64, 64, 18], [50, 25, 17]] },
  { key: 'blueberry', name: '블루베리나무', orb: 'blueberry', leaf: '#3f8f2b',
    light: '#bfe08a', mid: '#6fae46', dark: '#356e2c', edge: '#356e2c', tint: '#e6f2d8',
    lobes: [[50, 45, 28], [31, 34, 20], [69, 34, 20], [24, 50, 18], [76, 50, 18], [36, 64, 18], [64, 64, 18], [50, 24, 18]] },
  { key: 'strawberry', name: '딸기나무', orb: 'strawberry', leaf: '#16a34a',
    light: '#d3ec9e', mid: '#8cc152', dark: '#4a8228', edge: '#4a8228', tint: '#ecf7da',
    lobes: [[50, 46, 28], [30, 36, 20], [70, 36, 20], [23, 51, 19], [77, 51, 19], [36, 65, 18], [64, 65, 18], [50, 24, 18]] },
  { key: 'rainbow', name: '무지개꽃나무', orb: 'rainbow', leaf: '#7ab86a',
    light: '#f6fce0', mid: '#c8e8a4', dark: '#8fc27a', edge: '#86b872', tint: '#f4fbe2',
    lobes: [[50, 45, 29], [32, 36, 19], [68, 36, 19], [23, 53, 17], [77, 53, 17], [36, 67, 17], [64, 67, 17], [50, 25, 18]] }
];

function chalOrbSvg(kind, x, y, i) {
  const at = inner => `<g transform="translate(${x.toFixed(1)} ${y.toFixed(1)})">${inner}</g>`;
  switch (kind) {
    case 'apple':
      return at('<circle r="3.7" fill="#e53935"/><circle cx="0.5" cy="0.7" r="2.5" fill="#b71c1c" opacity=".32"/><circle cx="-1.2" cy="-1.2" r="1.2" fill="#ffb3b3"/><path d="M0.2 -3.3 Q1.2 -5.2 3.2 -4.8 Q2.6 -2.8 0.8 -2.8Z" fill="#3f8f2b"/>');
    case 'lemon':
      return at('<ellipse rx="3.9" ry="3.1" fill="#f59e0b"/><ellipse rx="2.9" ry="2.1" fill="#fbbf24" opacity=".75"/><circle cx="-1.2" cy="-1" r="1.05" fill="#fff7d6" opacity=".95"/><path d="M0 -3.1 Q1.2 -4.8 3.1 -4.3 Q2.3 -2.4 0.6 -2.6Z" fill="#2f7d32"/>');
    case 'peach':
      return at('<circle r="3.9" fill="#ffb59a"/><circle cx="1" cy="1" r="2.6" fill="#f472b6" opacity=".42"/><circle cx="-1.35" cy="-1.3" r="1.15" fill="#ffffff" opacity=".7"/><path d="M0 -3.6 Q0.5 -5.3 2.1 -5.2 Q1.8 -3.5 0.4 -3.1Z" fill="#3f8f2b"/>');
    case 'blossom': {
      const cols = ['#f472b6', '#ec4899', '#fb7fb9'];
      const petals = [0, 72, 144, 216, 288].map(d => {
        const r = d * Math.PI / 180;
        return `<circle cx="${(Math.cos(r) * 2.3).toFixed(1)}" cy="${(Math.sin(r) * 2.3).toFixed(1)}" r="1.95" fill="${cols[(i + d / 72) % 3 | 0]}"/>`;
      }).join('');
      return at(petals + '<circle r="1.3" fill="#fde047"/>');
    }
    case 'tangerine':
      return at('<circle r="3.7" fill="#fb8c00"/><circle cx="0.5" cy="0.7" r="2.5" fill="#e65100" opacity=".3"/><circle cx="-1.2" cy="-1.2" r="1.1" fill="#ffd180"/><circle cx="0" cy="-3.2" r="0.7" fill="#2e7d32"/><path d="M0.4 -3.2 Q2 -5.2 3.9 -4.4 Q3 -2.5 0.9 -2.7Z" fill="#2e7d32"/>');
    case 'grape':
      return at('<circle cx="-1.5" cy="1.2" r="2.3" fill="#7c3aed"/><circle cx="1.5" cy="1.2" r="2.3" fill="#7c3aed"/><circle cx="0" cy="-1.2" r="2.4" fill="#8b5cf6"/><circle cx="1.3" cy="-2.4" r="0.95" fill="#ddd6fe" opacity=".85"/><circle cx="-1.9" cy="-0.2" r="0.7" fill="#ede9fe" opacity=".8"/>');
    case 'mint': {
      const petals = [0, 72, 144, 216, 288].map(d => {
        const r = d * Math.PI / 180;
        return `<circle cx="${(Math.cos(r) * 2.0).toFixed(1)}" cy="${(Math.sin(r) * 2.0).toFixed(1)}" r="1.7" fill="#ffffff" opacity=".96"/>`;
      }).join('');
      return at(petals + '<circle r="1.25" fill="#34d399"/><circle cx="-0.4" cy="-0.4" r="0.45" fill="#ecfdf5"/>');
    }
    case 'blueberry':
      return at('<circle r="3.6" fill="#3b82f6"/><circle cx="0.4" cy="0.6" r="2.4" fill="#1d4ed8" opacity=".55"/><circle cx="-1.15" cy="-1.15" r="1.05" fill="#bfdbfe" opacity=".9"/><circle cx="0" cy="-3.1" r="0.8" fill="#1e3a8a" opacity=".8"/>');
    case 'strawberry':
      return at('<path d="M0 -3.6 C3.9 -3.6 4.6 0.8 0 4.3 C-4.6 0.8 -3.9 -3.6 0 -3.6Z" fill="#e11d48"/><path d="M-1.6 -1.6 C-2.6 -0.4 -2.4 1.4 -1.6 2.2 C-1.2 0.8 -1 -0.6 -1.6 -1.6Z" fill="#fb7185" opacity=".55"/><circle cx="-1.3" cy="0.5" r="0.55" fill="#fde68a"/><circle cx="1.1" cy="1.2" r="0.55" fill="#fde68a"/><circle cx="0.3" cy="-0.8" r="0.5" fill="#fde68a"/><circle cx="1.5" cy="-1.4" r="0.45" fill="#fde68a"/><path d="M-2.6 -3.1 Q0 -1.4 2.6 -3.1 Q1.6 -4.9 0 -3.9 Q-1.6 -4.9 -2.6 -3.1Z" fill="#16a34a"/>');
    case 'rainbow': {
      const cols = ['#ef4444', '#f97316', '#eab308', '#22c55e', '#3b82f6', '#a855f7'];
      const c = cols[i % cols.length];
      const petals = [0, 72, 144, 216, 288].map(d => {
        const r = d * Math.PI / 180;
        return `<circle cx="${(Math.cos(r) * 2.1).toFixed(1)}" cy="${(Math.sin(r) * 2.1).toFixed(1)}" r="1.75" fill="${c}"/>`;
      }).join('');
      return at(petals + '<circle r="1.25" fill="#fde047"/>');
    }
  }
  return '';
}

function chalTreeSvg(idx, frac) {
  const th = CHAL_THEMES[idx % CHAL_THEMES.length];
  const f = Math.max(0, Math.min(1, frac));
  const full = f >= 0.999, empty = f <= 0;
  const uid = 'ct' + (++chalSvgSeq);
  const topY = 4, botY = 86, span = botY - topY;
  const fillH = Math.max(0, span * f);
  const lobes = th.lobes;
  const circles = lobes.map(l => `<circle cx="${l[0]}" cy="${l[1]}" r="${l[2]}"/>`).join('');

  /* 열매·꽃 — 수관(lobes) 안쪽에 촘촘히 */
  const inCanopy = (x, y) => lobes.some(l => { const dx = x - l[0], dy = y - l[1]; return dx * dx + dy * dy <= (l[2] - 0.6) * (l[2] - 0.6); });
  let orbs = '', k = 0;
  if (!empty) {
    let row = 0;
    for (let y = 5; y <= 87; y += 7.7, row++) {
      const off = (row % 2) ? 4.3 : 0;
      for (let x = 6 + off; x <= 94; x += 8.6) {
        if (!inCanopy(x, y)) continue;
        orbs += chalOrbSvg(th.orb, x, y, k++);
      }
    }
  }

  const grad = `<radialGradient id="${uid}g" gradientUnits="userSpaceOnUse" cx="34" cy="24" r="76">
      <stop offset="0" stop-color="${th.light}"/><stop offset=".52" stop-color="${th.mid}"/><stop offset="1" stop-color="${th.dark}"/>
    </radialGradient>`;
  const trunkGrad = `<linearGradient id="${uid}t" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#ad7440"/><stop offset="1" stop-color="#6f4420"/>
    </linearGradient>`;
  const clipCanopy = `<clipPath id="${uid}c">${circles}</clipPath>`;
  const clipFill = (!full && !empty) ? `<clipPath id="${uid}f"><rect x="0" y="${topY}" width="100" height="${fillH.toFixed(1)}"/></clipPath>` : '';

  /* 줄기 — 빵빵한 갈색 몸통 + 뿌리 벌림 */
  const trunkFill = full ? `url(#${uid}t)` : '#d2d2d2';
  const trunkEdge = full ? '#5a3a1c' : '#bdbdbd';
  const trunkBranch = full ? '#5a3a1c' : '#c2c2c2';
  const trunk = `<path d="M42.5 66 C42.5 80 41.5 88 35 95 C33 97.5 32.5 100 33 104 L67 104 C67.5 100 67 97.5 65 95 C58.5 88 57.5 80 57.5 66 Z" fill="${trunkFill}" stroke="${trunkEdge}" stroke-width="1.4" stroke-linejoin="round"/>` +
    `<path d="M50 84 L42.5 76.5 M50 84 L57.5 76.5" stroke="${trunkBranch}" stroke-width="1.8" fill="none" stroke-linecap="round" opacity=".5"/>`;

  let canopyEl = '';
  if (full) {
    canopyEl = `<g fill="none" stroke="${th.edge}" stroke-width="4.6">${circles}</g>` +
      `<g fill="url(#${uid}g)">${circles}</g>` +
      `<g clip-path="url(#${uid}c)">` +
        `<ellipse cx="34" cy="27" rx="15" ry="9" fill="#ffffff" opacity=".3" transform="rotate(-25 34 27)"/>` +
        `<ellipse cx="24" cy="43" rx="4.5" ry="8" fill="#ffffff" opacity=".16" transform="rotate(14 24 43)"/>` +
        `<ellipse cx="64" cy="73" rx="29" ry="14" fill="#14330a" opacity=".15"/>` +
        orbs +
      `</g>`;
  } else if (empty) {
    canopyEl = `<g fill="none" stroke="#cbcbcb" stroke-width="4.2">${circles}</g>` +
      `<g fill="#ffffff">${circles}</g>`;
  } else {
    /* 부분 채움 — 위쪽부터 풍성하게 만개 (아래는 흰 바탕 + 연회색 윤곽선) */
    canopyEl = `<g fill="none" stroke="#cbcbcb" stroke-width="4.2">${circles}</g>` +
      `<g fill="#ffffff">${circles}</g>` +
      `<g clip-path="url(#${uid}c)"><g clip-path="url(#${uid}f)">` +
        `<rect x="0" y="${topY}" width="100" height="${fillH.toFixed(1)}" fill="url(#${uid}g)" opacity=".5"/>` +
        `<ellipse cx="34" cy="27" rx="15" ry="9" fill="#ffffff" opacity=".28" transform="rotate(-25 34 27)"/>` +
        orbs +
      `</g></g>`;
  }

  const label = empty ? '빈 나무' : full ? '다 채운 나무' : `${Math.round(f * 100)}% 핀 나무`;
  return `<svg class="chal-tree-svg" viewBox="0 0 100 110" role="img" aria-label="${th.name} ${label}"><defs>${grad}${trunkGrad}${clipCanopy}${clipFill}</defs>${trunk}${canopyEl}</svg>`;
}

/* ---------- My 목록 ---------- */
function chalPickDefault(who, list, lang) {
  const sorted = list.slice().sort((a, b) => (b.created || 0) - (a.created || 0));
  return sorted.find(c => chalStatus(who, c, lang) === 'active') || sorted[0];
}

function chalAnalysisHtml(an, lang) {
  const ko = lang === 'korean';
  const title = ko ? '도전! 한글책 읽기 분석' : '도전! 영어책 읽기 분석';
  const head = `<div class="chal-an-head"><div class="chal-an-title">${title}</div><div class="chal-an-unit">(단위:권수)</div></div>`;
  if (!an.grand) {
    return `<div class="chal-analysis">${head}<div class="chal-empty">기간 안에 읽은 ${ko ? '한글책' : '영어책'}이 아직 없어요. 책을 읽어 기록하면 바로 쌓여요.</div></div>`;
  }
  const keepAlways = ko ? ['그림책', '문학', '지식책', '만화'] : ['그림책', '그림책같은리더스', '리더스', '챕터북', '지식책', '소설'];
  const kinds = STAT_KIND_ORDER[ko ? 'korean' : 'english'].filter(k => keepAlways.includes(k) || (an.kindTotal.get(k) || 0) > 0);
  const stages = [...an.cells.keys()].sort(statStageSortDesc);
  const colMax = {};
  let maxTotal = 0;
  for (const k of kinds) {
    let m = 0;
    for (const st of stages) m = Math.max(m, an.cells.get(st).get(k) || 0);
    colMax[k] = m;
  }
  for (const st of stages) maxTotal = Math.max(maxTotal, an.stageTotal.get(st));

  let html = `<div class="stat-matrix-scroll chal-an-scroll"><table class="stat-kind-table sg-table chal-an-table"><thead><tr><th class="sm-corner">단계</th><th>계(권)</th>`;
  for (const k of kinds) html += `<th>${esc(statKindLabel(k))}</th>`;
  html += '</tr></thead><tbody>';
  for (const st of stages) {
    const mk = an.cells.get(st);
    const tot = an.stageTotal.get(st);
    html += `<tr><th class="sm-corner">${esc(st)}</th>`;
    html += `<td class="kt-cell${tot === maxTotal ? ' sm-mx' : ''}"><b>${tot.toLocaleString()}</b><i>${statPct(tot, an.grand)}</i></td>`;
    for (const k of kinds) {
      const v = mk.get(k) || 0;
      if (!v) { html += '<td class="kt-cell sm-z"><b>-</b><i>-</i></td>'; continue; }
      html += `<td class="kt-cell${v === colMax[k] ? ' sm-mx' : ''}"><b>${v.toLocaleString()}</b><i>${statPct(v, an.kindTotal.get(k))}</i></td>`;
    }
    html += '</tr>';
  }
  html += `</tbody><tfoot><tr class="sm-total"><th class="sm-corner">계</th><td class="kt-cell"><b>${an.grand.toLocaleString()}</b><i>100%</i></td>`;
  for (const k of kinds) {
    const v = an.kindTotal.get(k) || 0;
    html += v ? `<td class="kt-cell"><b>${v.toLocaleString()}</b><i>100%</i></td>` : '<td class="kt-cell"><b>-</b><i>-</i></td>';
  }
  html += '</tr></tfoot></table></div>';

  const byDesc = kinds.filter(k => (an.kindTotal.get(k) || 0) > 0).sort((a, b) => an.kindTotal.get(b) - an.kindTotal.get(a));
  html += `<div class="kind-bar chal-an-bar">` + byDesc.map(k => {
    const pct = an.kindTotal.get(k) / an.grand * 100;
    return `<span class="kb-seg" style="width:${pct.toFixed(2)}%;background:${STAT_KIND_COLOR[k] || '#9ca3af'}" title="${esc(statKindLabel(k))} ${pct.toFixed(1)}%"></span>`;
  }).join('') + '</div>';
  html += `<div class="kind-legend chal-an-legend">` + byDesc.map(k => {
    const v = an.kindTotal.get(k);
    return `<div class="kl-item"><i style="background:${STAT_KIND_COLOR[k] || '#9ca3af'}"></i><span><b>${esc(statKindLabel(k))}</b> (${v.toLocaleString()}권/${statPct(v, an.grand)})</span></div>`;
  }).join('') + '</div>';
  return `<div class="chal-analysis">${head}${html}</div>`;
}

function renderChalList(body, who) {
  const lang = chalLangNow();
  const meta = chalMeta(lang);
  const list = chalLists(who, lang);
  if (!list.length) {
    body.innerHTML = `<div class="chal-empty">아직 ${esc(whoName(who))}의 ${esc(meta.label)} 도전이 없어요.<br><button type="button" class="btn primary" id="chalGoApply">도전 신청하기</button></div>`;
    const go = $('#chalGoApply');
    if (go) go.onclick = () => { ui.chalView = 'apply'; ui.chalEditId = undefined; renderBugChallenge(); };
    return;
  }
  let ch = list.find(c => c.id === ui.chalSel) || chalPickDefault(who, list, lang);
  ui.chalSel = ch.id;

  const an = chalAnalyze(who, ch, lang);
  const read = an.grand;
  const pctTxt = ch.goal > 0 ? (read / ch.goal * 100).toFixed(1) : '0.0';
  const periodDays = chalPeriodDays(ch);
  const left = chalDaysBetween(todayStr(), ch.end);
  const leftHtml = left > 0 ? `<b class="cs-left">${left}일 남음</b>` : `<b class="cs-left over">종료</b>`;

  /* 나무 — 1그루 = 100권(목표 1000권이면 10그루 = 5그루 × 2줄). 큰 목표는 12그루까지 */
  const trees = Math.min(12, Math.max(1, Math.ceil(ch.goal / 100)));
  const perTree = Math.ceil(ch.goal / trees / 10) * 10 || 100;
  let treesHtml = '';
  for (let i = 0; i < trees; i++) {
    const got = Math.max(0, Math.min(perTree, read - i * perTree));
    const frac = perTree > 0 ? got / perTree : 0;
    const cls = got >= perTree ? ' full' : (got > 0 ? ' part' : ' empty');
    treesHtml += `<div class="chal-tree${cls}" data-tree="${i + 1}">${chalTreeSvg(i, frac)}<div class="chal-tree-num">${got > 0 ? got + '권' : ''}</div></div>`;
  }
  const pick = list.length > 1
    ? `<div class="chal-pick">${list.map(c => `<button type="button" data-pick="${esc(c.id)}" class="${c.id === ch.id ? 'on' : ''}">${esc(c.title || (c.goal + '권읽기'))}</button>`).join('')}</div>`
    : '';

  body.innerHTML = `
    ${pick}
    <div class="chal-sum">
      <div class="cs-top">
        <div class="cs-goal">${ch.goal}권 읽기</div>
        <button type="button" class="chal-cert-btn" id="chalCertBtn">🏆 상장 미리보기</button>
      </div>
      <div class="cs-period">${chalShortDate(ch.start)} ~ ${chalShortDate(ch.end)} <span class="cs-tot">(총${periodDays}일/</span>${leftHtml}<span class="cs-tot">)</span></div>
      <div class="cs-read">${read}권 읽음 (${pctTxt}%)</div>
      <div class="cs-title">${esc(ch.title || '')}</div>
    </div>
    <div class="chal-treebox">
      <div class="chal-bubble-row"><div class="chal-bubble">${esc(whoName(who))}야, 성공해서 상장 받자!</div></div>
      <div class="chal-forest"${trees < 5 ? ` style="width:${trees * 20}%;grid-template-columns:repeat(${trees}, minmax(0, 1fr))"` : ''}>${treesHtml}</div>
    </div>
    ${chalAnalysisHtml(an, lang)}`;

  $$('#bugChalBody .chal-pick button').forEach(b => {
    b.onclick = () => { ui.chalSel = b.dataset.pick; renderBugChallenge(); };
  });
  const certBtn = $('#chalCertBtn');
  if (certBtn) certBtn.onclick = () => openCertModal(who, ch, lang);
}

/* ---------- My 도전 ---------- */
function chalPeriodModalHtml(who, id) {
  const ch = chalLists(who).find(c => c.id === id);
  if (!ch) return '';
  return `<div class="chal-modal" id="chalPeriodModal">
    <div class="chal-modal-card" role="dialog" aria-modal="true" aria-label="기간수정">
      <div class="cm-title">기간수정</div>
      <div class="cm-sub">${esc(ch.title || '')}</div>
      <div class="cf-dates"><input type="date" id="cmStart" value="${esc(ch.start)}"><span>~</span><input type="date" id="cmEnd" value="${esc(ch.end)}"></div>
      <div class="cm-days" id="cmDays"></div>
      <div class="cm-btns"><button type="button" class="btn" id="cmClose">취소</button><button type="button" class="btn primary" id="cmSave">저장</button></div>
    </div>
  </div>`;
}

function wireChalPeriodModal(who) {
  const m = $('#chalPeriodModal');
  if (!m) return;
  const sI = $('#cmStart'), eI = $('#cmEnd'), dEl = $('#cmDays');
  const sync = () => {
    if (!sI.value || !eI.value) { dEl.textContent = ''; return; }
    if (eI.value < sI.value) { dEl.textContent = '종료일이 시작일보다 빠를 수 없어요'; return; }
    dEl.textContent = `총 ${chalDaysBetween(sI.value, eI.value) + 1}일`;
  };
  sync();
  sI.onchange = sync; eI.onchange = sync;
  m.onclick = e => { if (e.target === m) { ui.chalPeriodId = null; renderBugChallenge(); } };
  $('#cmClose').onclick = () => { ui.chalPeriodId = null; renderBugChallenge(); };
  $('#cmSave').onclick = () => {
    const ch = chalLists(who).find(c => c.id === ui.chalPeriodId);
    if (!ch) return;
    const s = sI.value, e = eI.value;
    if (!s || !e) { toast('시작일과 종료일을 넣어 주세요'); return; }
    if (e < s) { toast('종료일이 시작일보다 빠를 수 없어요'); return; }
    ch.start = s; ch.end = e; ch.updated = Date.now();
    Store.save();
    ui.chalPeriodId = null;
    renderBugChallenge();
    toast('기간을 수정했어요');
  };
}

function renderChalMine(body, who) {
  const lang = chalLangNow();
  const meta = chalMeta(lang);
  const list = chalLists(who, lang);
  if (!list.length) {
    body.innerHTML = `<div class="chal-empty">아직 ${esc(whoName(who))}의 ${esc(meta.label)} 도전이 없어요.<br><button type="button" class="btn primary" id="chalGoApply2">도전 신청하기</button></div>`;
    const go = $('#chalGoApply2');
    if (go) go.onclick = () => { ui.chalView = 'apply'; ui.chalEditId = undefined; renderBugChallenge(); };
    return;
  }
  const rows = list.map((ch, i) => {
    const read = chalCount(who, ch, lang);
    const st = chalStatus(who, ch, lang);
    return `<div class="chal-row" data-id="${esc(ch.id)}" tabindex="0" role="button" aria-label="${esc(ch.title || '')} My 목록 보기">
      <div class="cr-no">${i + 1}</div>
      <div class="cr-goal"><b>${ch.goal}권</b><span>(${chalPeriodDays(ch)}일)</span></div>
      <div class="cr-mid">
        <div class="cr-period"><span class="cr-date">${chalShortDate(ch.start)} ~ ${chalShortDate(ch.end)}</span><button type="button" class="cr-edit" data-edit="${esc(ch.id)}">기간수정</button></div>
        <div class="cr-title-line">
          <div class="cr-title">${esc(ch.title || '')}</div>
          ${st === 'done' ? `<button type="button" class="cr-cert" data-cert="${esc(ch.id)}">🏆 상장</button>` : ''}
        </div>
      </div>
      <div class="cr-read">${read}권</div>
      <div class="cr-st"><span class="cr-badge st-${st}">${CHAL_STATUS_LABEL[st]}</span><button type="button" class="cr-cancel" data-cancel="${esc(ch.id)}">취소</button></div>
    </div>`;
  }).join('');
  body.innerHTML = `<div class="chal-mine">${rows}</div>${ui.chalPeriodId ? chalPeriodModalHtml(who, ui.chalPeriodId) : ''}`;

  $$('#bugChalBody .chal-row').forEach(row => {
    row.onclick = e => {
      if (e.target.closest('button')) return;
      ui.chalSel = row.dataset.id;
      ui.chalView = 'list';
      ui.chalPeriodId = null;
      renderBugChallenge();
      window.scrollTo({ top: 0 });
    };
  });
  $$('#bugChalBody .cr-edit').forEach(b => {
    b.onclick = e => { e.stopPropagation(); ui.chalPeriodId = b.dataset.edit; renderBugChallenge(); };
  });
  $$('#bugChalBody .cr-cert').forEach(b => {
    b.onclick = e => {
      e.stopPropagation();
      const c = list.find(x => x.id === b.dataset.cert);
      if (c) openCertModal(who, c, lang);
    };
  });
  $$('#bugChalBody .cr-cancel').forEach(b => {
    b.onclick = e => {
      e.stopPropagation();
      const id = b.dataset.cancel;
      const ch = list.find(c => c.id === id);
      if (!ch) return;
      if (!window.confirm(`'${ch.title || (ch.goal + '권읽기')}' 도전을 취소할까요?`)) return;
      const arr = chalLists(who, lang);
      const idx = arr.findIndex(c => c.id === id);
      if (idx >= 0) arr.splice(idx, 1);
      if (ui.chalSel === id) ui.chalSel = null;
      if (ui.chalPeriodId === id) ui.chalPeriodId = null;
      Store.save();
      renderBugChallenge();
      toast('도전을 취소했어요');
    };
  });
  wireChalPeriodModal(who);
}

/* ---------- 신청/수정 ---------- */
function renderChalApply(body, who) {
  const lang = chalLangNow();
  const list = chalLists(who, lang);
  if (ui.chalEditId === undefined) {
    const recent = list.slice().sort((a, b) => (b.updated || b.created || 0) - (a.updated || a.created || 0))[0];
    ui.chalEditId = recent ? recent.id : null;
  }
  let ch = ui.chalEditId ? list.find(c => c.id === ui.chalEditId) : null;
  if (ui.chalEditId && !ch) { ui.chalEditId = null; ch = null; }
  const isEdit = !!ch;
  const today = todayStr();
  const start = ch ? ch.start : today;
  const end = ch ? ch.end : chalDateAdd(today, 99);
  const goal = ch ? ch.goal : 1000;
  const title = ch ? (ch.title || '') : `${whoName(who)}의 ${goal}권읽기`;

  body.innerHTML = `<div class="chal-form-card">
    <div class="cf-field">
      <label class="cf-label" for="cfTitle">도전 이름</label>
      <input id="cfTitle" class="cf-input" type="text" maxlength="40" value="${esc(title)}" placeholder="예: ${esc(whoName(who))}의 1000권읽기" autocomplete="off">
    </div>
    <div class="cf-field">
      <div class="cf-label">목표 권수</div>
      <div class="cf-presets" id="cfPresets">${CHAL_PRESETS.map(n => `<button type="button" data-goal="${n}" class="${n === goal ? 'on' : ''}">${n}권</button>`).join('')}</div>
      <div class="cf-custom">직접 입력 <input id="cfGoal" type="number" inputmode="numeric" min="1" max="9999" step="1" value="${goal}"> 권</div>
    </div>
    <div class="cf-field">
      <div class="cf-label">기간</div>
      <div class="cf-dates"><input type="date" id="cfStart" value="${start}"><span>~</span><input type="date" id="cfEnd" value="${end}"></div>
      <div class="cf-days" id="cfDays"></div>
    </div>
    <button type="button" class="btn primary cf-save" id="cfSave">${isEdit ? '수정 저장' : '도전 저장'}</button>
    ${isEdit ? '<button type="button" class="cf-new" id="cfNew">+ 새 도전으로 만들기</button>' : ''}
  </div>`;

  const titleI = $('#cfTitle'), goalI = $('#cfGoal'), startI = $('#cfStart'), endI = $('#cfEnd'), daysEl = $('#cfDays');
  let titleTouched = false;
  titleI.oninput = () => { titleTouched = true; };
  const syncGoal = () => {
    const v = Math.round(Number(goalI.value) || 0);
    $$('#cfPresets button').forEach(b => b.classList.toggle('on', Number(b.dataset.goal) === v));
    if (!titleTouched && v > 0) titleI.value = `${whoName(who)}의 ${v}권읽기`;
  };
  $$('#cfPresets button').forEach(b => { b.onclick = () => { goalI.value = b.dataset.goal; syncGoal(); }; });
  goalI.oninput = syncGoal;
  const syncDays = () => {
    if (!startI.value || !endI.value) { daysEl.textContent = ''; return; }
    if (endI.value < startI.value) { daysEl.textContent = '종료일이 시작일보다 빠를 수 없어요'; return; }
    daysEl.textContent = `총 ${chalDaysBetween(startI.value, endI.value) + 1}일`;
  };
  syncDays();
  startI.onchange = () => {
    if (startI.value && (!endI.value || endI.value < startI.value)) endI.value = chalDateAdd(startI.value, 99);
    syncDays();
  };
  endI.onchange = syncDays;

  $('#cfSave').onclick = () => {
    const g = Math.round(Number(goalI.value));
    const s = startI.value, e = endI.value;
    if (!g || g < 1) { toast('목표 권수를 넣어 주세요'); goalI.focus(); return; }
    if (!s || !e) { toast('시작일과 종료일을 넣어 주세요'); return; }
    if (e < s) { toast('종료일이 시작일보다 빠를 수 없어요'); return; }
    const arr = chalLists(who, lang);
    const t = (titleI.value || '').trim() || `${whoName(who)}의 ${g}권읽기`;
    const now = Date.now();
    if (isEdit && ch) {
      ch.title = t; ch.goal = g; ch.start = s; ch.end = e; ch.updated = now;
      ui.chalSel = ch.id;
      toast('도전을 수정했어요');
    } else {
      const item = { id: 'c' + now.toString(36) + Math.random().toString(36).slice(2, 5), title: t, goal: g, start: s, end: e, created: now, updated: now };
      arr.push(item);
      ui.chalSel = item.id;
      toast('도전을 시작했어요!');
    }
    Store.save();
    ui.chalEditId = undefined;
    ui.chalView = 'list';
    renderBugChallenge();
    window.scrollTo({ top: 0 });
  };
  const newBtn = $('#cfNew');
  if (newBtn) newBtn.onclick = () => { ui.chalEditId = null; renderBugChallenge(); window.scrollTo({ top: 0 }); };
}

/* ============================================================ 누쥬네엄마 상장 (Certificate of Completion · 잠수네 캡처 39752)
   - 이중 금/브론즈 테두리 상장지(#fdfcf8) · NUJU'S LIBRARY · 이탤릭 세리프 제목 · Presented To
   - 이름·날짜 입력칸(클릭해 자유 수정, 인쇄 시 테두리 없이) · 완료 문장(이름·목표 권수·도전 제목 동적)
   - 황금 월계관 메달 인라인 SVG + 필기체 '누쥬네엄마' 서명 · A4 세로 인쇄(@media print) */
const CERT_MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
let certSeq = 0;

function certChestSvg() {
  return `<svg class="cert-chest-svg" viewBox="0 0 44 44" aria-hidden="true">
    <defs>
      <linearGradient id="certChestWood" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#c2711c"/><stop offset="1" stop-color="#8a4a12"/></linearGradient>
      <linearGradient id="certChestGold" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffe066"/><stop offset="1" stop-color="#e0a100"/></linearGradient>
    </defs>
    <path d="M4 11 l1.4 2.8 2.8 1.4 -2.8 1.4 -1.4 2.8 -1.4 -2.8 -2.8 -1.4 2.8 -1.4Z" fill="#fcd34d" opacity=".9"/>
    <path d="M38 5 l1.2 2.4 2.4 1.2 -2.4 1.2 -1.2 2.4 -1.2 -2.4 -2.4 -1.2 2.4 -1.2Z" fill="#fcd34d" opacity=".95"/>
    <path d="M9 23 C9 10 19 6 22 6 C25 6 35 10 35 23 Z" fill="#a85b1a" stroke="#7a3f0e" stroke-width="1.2" stroke-linejoin="round"/>
    <path d="M12 21 C12 12 19 9 22 9 C25 9 32 12 32 21 Z" fill="#7f4310" opacity=".5"/>
    <circle cx="15.5" cy="21" r="3" fill="#fbbf24" stroke="#d18e00" stroke-width=".8"/>
    <circle cx="22" cy="19" r="3.3" fill="#fcd34d" stroke="#d18e00" stroke-width=".8"/>
    <circle cx="28.5" cy="21" r="3" fill="#fbbf24" stroke="#d18e00" stroke-width=".8"/>
    <rect x="7" y="22" width="30" height="4.5" rx="1.6" fill="url(#certChestGold)" stroke="#b97d00" stroke-width="1"/>
    <rect x="9" y="26" width="26" height="13" rx="2.4" fill="url(#certChestWood)" stroke="#7a3f0e" stroke-width="1.2"/>
    <rect x="19.5" y="26" width="5" height="13" fill="url(#certChestGold)" stroke="#b97d00" stroke-width=".8"/>
    <rect x="9" y="31" width="26" height="1.6" fill="#f59e0b" opacity=".45"/>
    <circle cx="22" cy="32.5" r="2.6" fill="#fde68a" stroke="#b97d00" stroke-width=".9"/>
    <circle cx="22" cy="32.5" r=".9" fill="#92400e"/>
  </svg>`;
}

function certMedalSvg() {
  const cx = 66, cy = 58;
  const leaf = (x, y, deg) => `<ellipse cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" rx="5.2" ry="2.5" transform="rotate(${deg.toFixed(0)} ${x.toFixed(1)} ${y.toFixed(1)})" fill="url(#certLeafGrad)" stroke="#a9791c" stroke-width=".5"/>`;
  let leaves = '';
  /* 왼쪽 월계수 가지 — 아래(110°)에서 위(250°)로 */
  for (let i = 0; i < 10; i++) {
    const t = i / 9;
    const th = (112 + t * 138) * Math.PI / 180;
    const deg = (th * 180 / Math.PI) + 90;
    leaves += leaf(cx + Math.cos(th) * 49, cy + Math.sin(th) * 49, deg + 16);
    leaves += leaf(cx + Math.cos(th + 0.05) * 43.5, cy + Math.sin(th + 0.05) * 43.5, deg - 16);
  }
  /* 오른쪽 월계수 가지 — 아래(68°)에서 위(-70°)로 */
  for (let i = 0; i < 10; i++) {
    const t = i / 9;
    const th = (68 - t * 138) * Math.PI / 180;
    const deg = (th * 180 / Math.PI) - 90;
    leaves += leaf(cx + Math.cos(th) * 49, cy + Math.sin(th) * 49, deg - 16);
    leaves += leaf(cx + Math.cos(th - 0.05) * 43.5, cy + Math.sin(th - 0.05) * 43.5, deg + 16);
  }
  /* 별 (중앙) */
  const starPts = [];
  for (let i = 0; i < 10; i++) {
    const r = i % 2 === 0 ? 11.5 : 4.9;
    const a = (-90 + i * 36) * Math.PI / 180;
    starPts.push((cx + Math.cos(a) * r).toFixed(1) + ',' + (cy + Math.sin(a) * r).toFixed(1));
  }
  return `<svg class="cert-medal-svg" viewBox="0 0 132 132" aria-hidden="true">
    <defs>
      <radialGradient id="certCoinGrad" cx="35%" cy="30%" r="78%">
        <stop offset="0" stop-color="#fff7c8"/><stop offset=".45" stop-color="#f6cd4a"/><stop offset="1" stop-color="#a8720f"/>
      </radialGradient>
      <linearGradient id="certLeafGrad" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#ffe680"/><stop offset="1" stop-color="#c9941d"/>
      </linearGradient>
    </defs>
    <path d="M50 92 L40 127 L52 121 L58 130 L67 100 Z" fill="#f0b429" stroke="#a5761b" stroke-width="1.2" stroke-linejoin="round"/>
    <path d="M82 92 L92 127 L80 121 L74 130 L65 100 Z" fill="#f7c948" stroke="#a5761b" stroke-width="1.2" stroke-linejoin="round"/>
    <path d="M${(cx + 49 * Math.cos(112 * Math.PI / 180)).toFixed(1)} ${(cy + 49 * Math.sin(112 * Math.PI / 180)).toFixed(1)} A 49 49 0 0 1 ${(cx + 49 * Math.cos(250 * Math.PI / 180)).toFixed(1)} ${(cy + 49 * Math.sin(250 * Math.PI / 180)).toFixed(1)}" fill="none" stroke="#b8860b" stroke-width="1.8" opacity=".8"/>
    <path d="M${(cx + 49 * Math.cos(68 * Math.PI / 180)).toFixed(1)} ${(cy + 49 * Math.sin(68 * Math.PI / 180)).toFixed(1)} A 49 49 0 0 0 ${(cx + 49 * Math.cos(-70 * Math.PI / 180)).toFixed(1)} ${(cy + 49 * Math.sin(-70 * Math.PI / 180)).toFixed(1)}" fill="none" stroke="#b8860b" stroke-width="1.8" opacity=".8"/>
    ${leaves}
    <circle cx="${cx}" cy="${cy}" r="34" fill="url(#certCoinGrad)" stroke="#a9791c" stroke-width="2"/>
    <circle cx="${cx}" cy="${cy}" r="29.3" fill="none" stroke="#a9791c" stroke-width="1.1" opacity=".55"/>
    <ellipse cx="51" cy="41" rx="11" ry="5.5" fill="#ffffff" opacity=".33" transform="rotate(-28 51 41)"/>
    <path id="certArcPath" d="M42.7 50.4 A 24.5 24.5 0 0 1 89.3 50.4" fill="none" stroke="none"/>
    <text font-size="5" font-weight="700" letter-spacing=".55" fill="#7a5208" font-family="Georgia, 'Times New Roman', serif"><textPath href="#certArcPath" startOffset="50%" text-anchor="middle">NUJU'S LIBRARY</textPath></text>
    <polygon points="${starPts.join(' ')}" fill="#fff6c2" stroke="#a9791c" stroke-width=".9" stroke-linejoin="round"/>
    <text x="${cx}" y="85" text-anchor="middle" font-size="5.4" font-weight="700" fill="#7a5208" font-family="'Noto Serif KR', Georgia, serif">누쥬네도서관</text>
  </svg>`;
}

function certDateParts(s) {
  const d = parseDate(s || todayStr());
  return { month: CERT_MONTHS[d.getMonth()] || '', day: String(d.getDate()), year: String(d.getFullYear()) };
}

/* 완료일 — 도전 기간 안에 목표 권수째를 읽은 날. 아직 못 채웠으면 오늘 날짜 */
function chalDoneDate(who, ch, lang) {
  const dates = [];
  for (const r of (Store.state.reads || [])) {
    if (r.who !== who || !r.date) continue;
    if (ch.start && r.date < ch.start) continue;
    if (ch.end && r.date > ch.end) continue;
    if (!chalBookOk(bookOf(r.bid), lang || chalLangNow())) continue;
    dates.push(r.date);
  }
  const goal = Math.max(1, Math.round(Number(ch.goal) || 0));
  if (dates.length >= goal) { dates.sort(); return dates[goal - 1]; }
  return todayStr();
}

function certModalHtml(who, ch, lang) {
  const meta = chalMeta(lang);
  const name = who === 'jiu' ? '천지우' : '천은우';
  const dd = certDateParts(chalDoneDate(who, ch, lang));
  const goalN = Math.max(1, Math.round(Number(ch.goal) || 0));
  const goalTxt = goalN.toLocaleString('en-US') + (goalN === 1 ? ' book' : ' books');
  const title = String(ch.title || '').trim() || meta.title;
  return `<div class="cert-modal" id="certModal" role="dialog" aria-modal="true" aria-label="누쥬네엄마 상장">
  <div class="cert-toolbar cert-noprint">
    <button type="button" class="cert-btn cert-btn-print" id="certPrint"><svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 9V4.5h11V9"/><rect x="3.5" y="9" width="17" height="8" rx="2"/><path d="M6.5 14h11v5.5h-11z"/></svg><span>인쇄</span></button>
    <button type="button" class="cert-btn cert-btn-close" id="certClose">닫기</button>
  </div>
  <div class="cert-paper" id="certPaper">
    <div class="cert-inner">
      <div class="cert-brand">NUJU'S LIBRARY</div>
      <div class="cert-title">Certificate <span class="cert-of">of</span><br>Completion</div>
      <div class="cert-presented">Presented To</div>
      <div class="cert-name-wrap"><span class="cert-grow cert-grow-name"><span class="cert-ghost" id="certNameGhost">${esc(name)}</span><input class="cert-name-in" id="certName" type="text" size="1" maxlength="30" value="${esc(name)}" aria-label="이름" autocomplete="off" autocapitalize="off" spellcheck="false"></span></div>
      <div class="cert-date">
        <span class="cert-grow cert-grow-date"><span class="cert-ghost" id="certMonthGhost">${esc(dd.month)}</span><input class="cert-date-in" id="certMonth" type="text" size="1" maxlength="12" value="${esc(dd.month)}" aria-label="월" autocomplete="off" spellcheck="false"></span>
        <span class="cert-grow cert-grow-date cert-grow-day"><span class="cert-ghost" id="certDayGhost">${esc(dd.day)}</span><input class="cert-date-in" id="certDay" type="text" size="1" maxlength="2" inputmode="numeric" value="${esc(dd.day)}" aria-label="일" autocomplete="off"></span><span class="cert-comma">,</span>
        <span class="cert-grow cert-grow-date"><span class="cert-ghost" id="certYearGhost">${esc(dd.year)}</span><input class="cert-date-in" id="certYear" type="text" size="1" maxlength="4" inputmode="numeric" value="${esc(dd.year)}" aria-label="연도" autocomplete="off"></span>
        <span class="cert-chest" aria-hidden="true">${certChestSvg()}</span>
      </div>
      <p class="cert-body">This certifies that <b class="cert-b-name" id="certBodyName">${esc(name)}</b> has successfully completed <b class="cert-b-goal">${esc(goalTxt)}</b> for "<b class="cert-b-title">${esc(title)}</b>" — ${esc(meta.certLine)}.</p>
      <div class="cert-foot">
        <div class="cert-medal">${certMedalSvg()}</div>
        <div class="cert-sign">
          <div class="cert-sign-script">누쥬네엄마</div>
          <div class="cert-sign-line"></div>
          <div class="cert-sign-name">누쥬네엄마</div>
          <div class="cert-sign-sub">Nuju's Mom · 누쥬네도서관</div>
        </div>
      </div>
    </div>
  </div>
</div>`;
}

function openCertModal(who, ch, lang) {
  const old = $('#certModal');
  if (old) old.remove();
  const holder = document.createElement('div');
  holder.innerHTML = certModalHtml(who, ch, lang);
  const modal = holder.firstElementChild;
  document.body.appendChild(modal);
  document.body.classList.add('cert-open');

  const close = () => {
    modal.remove();
    document.body.classList.remove('cert-open');
    document.removeEventListener('keydown', onKey);
  };
  const onKey = e => { if (e.key === 'Escape') close(); };
  document.addEventListener('keydown', onKey);
  $('#certClose').onclick = close;
  modal.addEventListener('click', e => { if (e.target === modal) close(); });
  $('#certPrint').onclick = () => {
    if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
    window.print();
  };

  /* 입력칸 너비를 글자 길이에 맞춰 늘이지는 ghost 동기화 */
  const bindGrow = (inputId, ghostId, after) => {
    const inp = $('#' + inputId), ghost = $('#' + ghostId);
    if (!inp || !ghost) return;
    const sync = () => {
      ghost.textContent = inp.value.length ? inp.value : '\u00a0';
      if (after) after(inp.value);
    };
    inp.addEventListener('input', sync);
    sync();
  };
  bindGrow('certName', 'certNameGhost', v => {
    const bn = $('#certBodyName');
    if (bn) bn.textContent = v.trim() ? v : (who === 'jiu' ? '천지우' : '천은우');
  });
  bindGrow('certMonth', 'certMonthGhost');
  bindGrow('certDay', 'certDayGhost');
  bindGrow('certYear', 'certYearGhost');
}

/* ---------- 도전! 영어책 / 한글책 화면 그리기 ---------- */
function renderBugChallenge() {
  const who = ui.bugWho === 'jiu' ? 'jiu' : 'eunwoo';
  const lang = chalLangNow();
  const meta = chalMeta(lang);
  if (ui.chalWho !== who || ui.chalLang !== lang) {
    ui.chalWho = who;
    ui.chalLang = lang;
    ui.chalSel = null;
    ui.chalEditId = undefined;
    ui.chalPeriodId = null;
  }
  const sec = $('#bugChallengeSection');
  if (sec) {
    sec.classList.toggle('who-jiu', who === 'jiu');
    sec.classList.toggle('who-eunwoo', who !== 'jiu');
    sec.classList.toggle('lang-korean', lang === 'korean');
    sec.classList.toggle('lang-english', lang !== 'korean');
  }
  const titleEl = $('#bugChalTitle');
  if (titleEl) titleEl.textContent = meta.title;
  const navEl = $('#chalNav');
  if (navEl) navEl.setAttribute('aria-label', meta.title + ' 메뉴');
  if (['apply', 'list', 'mine'].indexOf(ui.chalView) < 0) ui.chalView = 'list';
  $$('#chalNav button[data-cv]').forEach(b => {
    const on = b.dataset.cv === ui.chalView;
    b.classList.toggle('on', on);
    b.setAttribute('aria-selected', on ? 'true' : 'false');
    b.onclick = () => {
      const prev = ui.chalView;
      ui.chalView = b.dataset.cv;
      ui.chalPeriodId = null;
      if (prev !== 'apply' && ui.chalView === 'apply') ui.chalEditId = undefined;
      renderBugChallenge();
      window.scrollTo({ top: 0 });
    };
  });
  const body = $('#bugChalBody');
  if (!body) return;
  if (ui.chalView === 'apply') renderChalApply(body, who);
  else if (ui.chalView === 'mine') renderChalMine(body, who);
  else renderChalList(body, who);
}

function renderBug() {
  ui.bugWho = ui.bugWho || (ui.who === 'jiu' ? 'jiu' : 'eunwoo');
  ui.bugTab = ui.bugTab || 'korean';
  /* 예전에 저장돼 있던 탭 상태는 한글책으로 되돌린다 */
  if (ui.bugTab === 'shelf') ui.bugTab = 'korean';

  // 1. 아이 스위치
  const btnEunwoo = $('#btnBugEunwoo');
  const btnJiu = $('#btnBugJiu');
  if (btnEunwoo && btnJiu) {
    btnEunwoo.classList.toggle('on', ui.bugWho === 'eunwoo');
    btnJiu.classList.toggle('on', ui.bugWho === 'jiu');
  }

  // 2. 학년 배지
  const gradeBadge = $('#bugGradeBadge');
  if (gradeBadge) {
    gradeBadge.textContent = gradeTextNow(ui.bugWho);
  }

  // 3. 서브 탭바
  $$('#bugTabs .bug-tab').forEach(b => {
    b.classList.toggle('on', b.dataset.tab === ui.bugTab);
  });

  // 3-2. 서브 메뉴 (입력 / 읽은책목록 · 흘려듣기목록 / My기록 / 도전!)
  const histTab = ui.bugTab === 'korean' || ui.bugTab === 'english' || ui.bugTab === 'listen' || ui.bugTab === 'stream';
  const isStream = ui.bugTab === 'stream';
  const histLink = document.querySelector('.bug-subnav-bar .bug-sublink[data-subview="history"]');
  if (histLink) {
    histLink.textContent = isStream ? '흘려듣기목록'
      : ui.bugTab === 'listen' ? '집중듣기목록' : '읽은책목록';
  }
  $$('.bug-subnav-bar .bug-sublink').forEach(b => {
    const sv = b.dataset.subview;
    if (sv === 'input' || sv === 'history') {
      b.hidden = false;
      b.classList.toggle('on', histTab && ui.bugSub === sv);
    } else if (sv === 'myrecord') {
      b.hidden = !isStream;
      b.classList.toggle('on', isStream && ui.bugSub === 'myrecord');
    } else {
      // 도전! 영어책은 영어책 탭, 도전! 한글책은 한글책 탭에서만 보인다 (집중듣기·흘려듣기는 숨김)
      const lang = b.dataset.lang === 'korean' ? 'korean' : 'english';
      b.hidden = (lang === 'korean') ? (ui.bugTab !== 'korean') : (ui.bugTab !== 'english');
      b.classList.toggle('on', ui.bugSub === 'challenge' && !b.hidden);
    }
  });

  // 4. 서브링크 도전 텍스트
  const chalBtn = $('#bugChallengeBtn');
  if (chalBtn) chalBtn.textContent = '도전! 영어책';
  const chalKoBtn = $('#bugChallengeKoBtn');
  if (chalKoBtn) chalKoBtn.textContent = '도전! 한글책';

  // 5. 탭별 섹션 표시/숨김
  const secBook = $('#bugBookSection');
  const secListen = $('#bugListenSection');
  const secStream = $('#bugStreamSection');
  const secHist = $('#bugHistorySection');
  const secMyRec = $('#bugMyRecordSection');
  const secChal = $('#bugChallengeSection');
  const hist = ui.bugSub === 'history' &&
    (ui.bugTab === 'korean' || ui.bugTab === 'english' || ui.bugTab === 'listen' || ui.bugTab === 'stream');
  const myrec = ui.bugSub === 'myrecord' && isStream;
  const chal = ui.bugSub === 'challenge' && (ui.bugTab === 'english' || ui.bugTab === 'korean');

  if (secBook) secBook.hidden = hist || myrec || chal || (ui.bugTab !== 'korean' && ui.bugTab !== 'english');
  if (secListen) secListen.hidden = hist || myrec || chal || (ui.bugTab !== 'listen');
  if (secStream) secStream.hidden = hist || myrec || chal || (ui.bugTab !== 'stream');
  if (secHist) secHist.hidden = !hist;
  if (secMyRec) secMyRec.hidden = !myrec;
  if (secChal) secChal.hidden = !chal;

  if (chal) {
    renderBugChallenge();
  } else if (hist) {
    renderBugHistory();
  } else if (myrec) {
    renderBugMyRecord();
  } else if (ui.bugTab === 'korean' || ui.bugTab === 'english') {
    renderBugBookTab();
  } else if (ui.bugTab === 'listen') {
    renderBugListenTab();
  } else if (ui.bugTab === 'stream') {
    renderBugStreamTab();
  }
}

/* ============================================================ 책벌레 · 읽은책목록 / 읽은책 수정 */
const HIST_PER_PAGE = 20;

/* 한글책인가? — 영어 코스는 J1~J10 단계, 한글 코스는 JK 단계 */
function isKoBook(b) {
  if (!b) return false;
  const c = b.category || '';
  if (c === '새 영어책' || c === '영어책') return false;
  if (c === '새 한글책' || c === '직접 등록' || c === '한글책') return true;
  if (/^J\d+$/.test(b.level || '')) return false;
  return true;
}

function cmpReadDesc(a, b) {
  const ad = a.date || '', bd = b.date || '';
  if (!ad && bd) return 1;
  if (ad && !bd) return -1;
  const d = bd.localeCompare(ad);
  return d || (b.ts || 0) - (a.ts || 0);
}

const histBookReads = (bid, who) => readsOf(bid).filter(r => r.who === who).slice().sort(cmpReadDesc);

/* 목록에 보일 항목: 한글책·영어책은 책 한 줄씩(그 책의 읽은 날짜 전부), 집중·흘려듣기는 날짜별 기록 */
function bugHistEntries() {
  const who = ui.bugWho;
  if (ui.bugTab === 'korean' || ui.bugTab === 'english') {
    const wantKo = ui.bugTab === 'korean';
    const map = new Map();
    for (const r of (Store.state.reads || [])) {
      if (r.who !== who) continue;
      const b = bookOf(r.bid);
      if (!b || isKoBook(b) !== wantKo) continue;
      if (!map.has(b.id)) map.set(b.id, { book: b, reads: [] });
      map.get(b.id).reads.push(r);
    }
    const rows = [...map.values()];
    for (const row of rows) {
      row.reads.sort(cmpReadDesc);
      row.latest = row.reads.find(r => r.date) || row.reads[0] || null;
    }
    rows.sort((a, b) => cmpReadDesc(a.latest || {}, b.latest || {}));
    return rows;
  }

  if (ui.bugTab === 'stream') return streamHistoryEntries();
  /* 집중듣기목록 — 책별로 묶고, 그 책의 날짜별 기록(logs)을 안에 담는다 (2027-01-01) */
  const map = new Map();
  const extra = [];
  for (const n of (Store.state.notes || [])) {
    if (n.who !== who) continue;
    const it = n.items && n.items.listen;
    if (!it) continue;
    const min = +it.min || 0;
    const memo = (it.memo || '').trim();
    const books = Array.isArray(it.books) ? it.books : [];
    if (books.length) {
      for (const bk of books) {
        if (!bk) continue;
        const key = 'l|' + (bk.id || ('t:' + (bk.title || '')));
        if (!map.has(key)) map.set(key, {
          kind: 'listen', key, bookId: bk.id || '', title: bk.title || '집중듣기',
          level: bk.level || '', cover: bk.cover || null, logs: []
        });
        const g = map.get(key);
        if (!g.level && bk.level) g.level = bk.level;
        if (!g.cover && bk.cover) g.cover = bk.cover;
        g.logs.push({ date: n.date, noteDate: n.date, min: +bk.min || 0 });
      }
    } else if (min > 0 || memo) {
      /* 책 목록 없이 시간만 있던 예전 기록 — 날짜별 한 줄 */
      extra.push({ kind: 'time', date: n.date, min, memo, books: [] });
    }
  }
  const rows = [...map.values()];
  for (const r of rows) {
    r.logs.sort((a, b) => String(b.date).localeCompare(String(a.date)));
    r.totalMin = r.logs.reduce((a, x) => a + (x.min || 0), 0);
    r.latest = r.logs[0] || null;
  }
  rows.sort((a, b) => String((b.latest || {}).date || '').localeCompare(String((a.latest || {}).date || '')));
  extra.sort((a, b) => String(b.date || '').localeCompare(String(a.date || '')));
  return rows.concat(extra);
}

/* 흘려듣기목록 — 영상 기록(logs) + 오디오 흘려듣기 기록(records)을 날짜별로 한 줄씩 */
function streamHistoryEntries() { return streamHistoryEntriesFor(ui.bugWho); }

function streamHistoryEntriesFor(who) {
  /* 흘려듣기목록 — 영상·오디오 항목별로 묶고, 날짜별 기록(logs)을 안에 담는다 (2027-01-01) */
  const map = new Map();
  const getG = (key, base) => {
    if (!map.has(key)) map.set(key, Object.assign({ logs: [] }, base));
    return map.get(key);
  };
  for (const n of (Store.state.notes || [])) {
    if (n.who !== who) continue;
    const st = n.items && n.items.stream;
    if (st) {
      const logs = Array.isArray(st.logs) ? st.logs : [];
      if (logs.length) {
        for (const lg of logs) {
          const key = 's|' + (lg.id || ('t:' + (lg.title || '')));
          const g = getG(key, { kind: 'stream', key, id: lg.id || '', title: lg.title || '흘려듣기', stage: lg.stage || '', cover: lg.cover || null });
          if (!g.stage && lg.stage) g.stage = lg.stage;
          if (!g.cover && lg.cover) g.cover = lg.cover;
          g.logs.push({ rid: lg.rid || '', date: lg.date || n.date, noteDate: n.date, min: +lg.min || 0 });
        }
      } else if ((st.min || 0) > 0) {
        const vids = st.videos || [];
        if (vids.length) {
          for (const v of vids) {
            const key = 's|' + (v.id || ('t:' + (v.title || '')));
            const g = getG(key, { kind: 'stream', key, id: v.id || '', title: v.title || '흘려듣기', stage: v.stage || '', cover: v.cover || null });
            g.logs.push({ legacy: true, rid: '', date: n.date, noteDate: n.date, min: +v.min || 0 });
          }
        } else {
          const key = 'sl|' + n.date;
          const g = getG(key, { kind: 'stream', key, id: '', title: st.memo || '흘려듣기', stage: '', cover: null });
          g.logs.push({ legacy: true, rid: '', date: n.date, noteDate: n.date, min: +st.min || 0 });
        }
      }
    }
    const au = n.items && n.items.audio;
    if (au) {
      const recs = Array.isArray(au.records) ? au.records : [];
      if (recs.length) {
        for (const r of recs) {
          const key = 'a|' + (r.title || '') + '|' + (r.memo || '');
          const g = getG(key, { kind: 'audio', key, title: r.title || '오디오 흘려듣기', memo: r.memo || '' });
          g.logs.push({ rid: r.rid || '', date: r.date || n.date, noteDate: n.date, min: +r.min || 0 });
        }
      } else if ((au.min || 0) > 0) {
        const key = 'al|' + n.date;
        const g = getG(key, { kind: 'audio', key, title: '오디오 흘려듣기', memo: au.memo || '' });
        g.logs.push({ legacy: true, rid: '', date: n.date, noteDate: n.date, min: +au.min || 0 });
      }
    }
  }
  const rows = [...map.values()];
  for (const r of rows) {
    r.logs.sort((a, b) => String(b.date).localeCompare(String(a.date)));
    r.totalMin = r.logs.reduce((a, x) => a + (x.min || 0), 0);
    r.latest = r.logs[0] || null;
  }
  rows.sort((a, b) => String((b.latest || {}).date || '').localeCompare(String((a.latest || {}).date || '')));
  return rows;
}

/* 흘려듣기 기록 한 줄 지우기 (확인 후) */
function deleteStreamEntry(info) {
  const note = (Store.state.notes || []).find(n => n.who === ui.bugWho && n.date === info.noteDate);
  if (!note) return false;
  const items = note.items || {};

  if (info.kind === 'audio') {
    const it = items.audio;
    if (!it) return false;
    if (info.rid && Array.isArray(it.records)) {
      const rec = it.records.find(r => r.rid === info.rid);
      const m = rec ? (+rec.min || 0) : 0;
      it.records = it.records.filter(r => r.rid !== info.rid);
      it.min = Math.max(0, (it.min || 0) - m);
      it.memo = it.records.map(r => r.title || '오디오 흘려듣기').join(', ');
      if (!it.records.length) it.memo = '';
    } else {
      it.min = 0; it.records = []; it.memo = '';
    }
    Store.saveNote(ui.bugWho, note.date, items);
    return true;
  }

  const it = items.stream;
  if (!it) return false;
  if (info.rid && Array.isArray(it.logs)) {
    const lg = it.logs.find(l => l.rid === info.rid);
    const m = lg ? (+lg.min || 0) : 0;
    it.logs = it.logs.filter(l => l.rid !== info.rid);
    it.min = Math.max(0, (it.min || 0) - m);
    if (lg && Array.isArray(it.videos)) {
      const v = it.videos.find(x => (lg.id && x.id === lg.id) || x.title === lg.title);
      if (v) {
        v.min = Math.max(0, (v.min || 0) - m);
        if (!v.min) it.videos = it.videos.filter(x => x !== v);
      }
    }
  } else if (info.id || info.title) {
    const v = (it.videos || []).find(x => (info.id && x.id === info.id) || x.title === info.title);
    if (v) {
      it.min = Math.max(0, (it.min || 0) - (v.min || 0));
      it.videos = it.videos.filter(x => x !== v);
    } else {
      it.min = 0;
    }
  } else {
    it.min = 0;
  }
  if (!(it.min > 0)) it.memo = '';
  Store.saveNote(ui.bugWho, note.date, items);
  return true;
}

/* 집중듣기 기록 한 날짜 지우기 — 그 날 노트의 listen 에서 이 책(또는 예전 하루 기록)을 뺀다 */
function deleteListenLog(bookId, title, log) {
  const noteDate = (log && (log.noteDate || log.date)) || '';
  const note = (Store.state.notes || []).find(n => n.who === ui.bugWho && n.date === noteDate);
  if (!note) return false;
  const items = note.items || {};
  const it = items.listen;
  if (!it) return false;
  if (bookId) {
    const books = Array.isArray(it.books) ? it.books : [];
    const idx = books.findIndex(b => b && (b.id === bookId || (!b.id && b.title === title)));
    if (idx < 0) return false;
    const bk = books[idx];
    books.splice(idx, 1);
    it.books = books;
    it.min = Math.max(0, (it.min || 0) - (+bk.min || 0));
    it.memo = books.map(b => b.title).filter(Boolean).join(', ');
    if (!(it.min > 0) && !books.length) it.memo = '';
  } else {
    /* 책 목록 없이 시간만 있던 예전 기록 — 그 날 집중듣기를 지운다 */
    it.min = 0; it.memo = ''; it.books = [];
  }
  Store.saveNote(ui.bugWho, note.date, items);
  return true;
}

/* 흘려듣기·오디오 기록 한 날짜 지우기 (영상 로그·오디오 기록 모두 deleteStreamEntry 로 처리) */
function deleteStreamLog(row, log) {
  if (row.kind === 'audio') {
    return deleteStreamEntry({ kind: 'audio', rid: log.rid || '', id: '', title: row.title || '', noteDate: log.noteDate });
  }
  return deleteStreamEntry({ kind: 'video', rid: log.rid || '', id: row.id || '', title: row.title || '', noteDate: log.noteDate });
}

/* 읽은책목록 줄 — 누르면 그 책의 날짜 체크 수정 화면을 연다. */
function wireBookHistoryDelete(list) {
  if (!list) return;
  list.onclick = (e) => {
    const hit = e.target.closest('.hist-row[data-bid]');
    if (!hit) return;
    ui.histEdit = hit.dataset.bid; renderBugHistory(); window.scrollTo({ top: 0 });
  };
}

/* 집중듣기·흘려듣기 목록 줄 — 누르면 날짜 체크 수정 화면을 연다. */
function wireHistTimeList(list) {
  if (!list) return;
  list.onclick = (e) => {
    const hit = e.target.closest('.hist-row[data-idx]');
    const obj = hit ? lastHistSlice[+hit.dataset.idx] : null;
    if (obj) { ui.histEdit = obj; renderBugHistory(); window.scrollTo({ top: 0 }); }
  };
}

/* 흘려듣기 My기록 — 이번 해 월별 합계 */
function renderBugMyRecord() {
  const box = $('#bugMyRecordSection');
  if (!box) return;
  const year = String(CUR_YEAR);
  const rows = [];
  for (let m = 1; m <= 12; m++) rows.push({ m, video: 0, audio: 0, count: 0 });
  for (const n of (Store.state.notes || [])) {
    if (n.who !== ui.bugWho) continue;
    const ds = String(n.date || '');
    if (ds.slice(0, 4) !== year) continue;
    const mi = parseInt(ds.slice(5, 7), 10);
    if (!(mi >= 1 && mi <= 12)) continue;
    const row = rows[mi - 1];
    const st = n.items && n.items.stream;
    if (st) {
      row.video += +st.min || 0;
      row.count += (Array.isArray(st.logs) ? st.logs.length : ((st.min || 0) > 0 ? 1 : 0));
    }
    const au = n.items && n.items.audio;
    if (au) row.audio += +au.min || 0;
  }
  const sumV = rows.reduce((a, r) => a + r.video, 0);
  const sumA = rows.reduce((a, r) => a + r.audio, 0);
  const sumC = rows.reduce((a, r) => a + r.count, 0);

  const empty = !sumV && !sumA;
  box.innerHTML = `
    <div class="bug-title-row">
      <div class="bug-title"><span class="teal-sq">■</span> <b>My기록 · 흘려듣기</b></div>
      <div class="hist-total">${whoName(ui.bugWho)} · ${year}년</div>
    </div>
    ${empty ? '<p class="hist-empty">올해 흘려듣기 기록이 아직 없어요.</p>' : `<div class="card mr-card">
      <div class="mr-head"><span>월</span><span>영상</span><span>오디오</span><span>횟수</span></div>
      ${rows.map(r => `<div class="mr-row${r.video || r.audio ? ' has' : ''}">
        <span class="mr-m">${r.m}월</span>
        <span class="mr-v">${r.video ? fmtHM(r.video) : '-'}</span>
        <span class="mr-v">${r.audio ? fmtHM(r.audio) : '-'}</span>
        <span class="mr-c">${r.count ? r.count + '회' : '-'}</span>
      </div>`).join('')}
      <div class="mr-sum">
        <span>합계</span><span>${fmtHM(sumV)}</span><span>${fmtHM(sumA)}</span><span>${sumC}회</span>
      </div>
    </div>`}`;
}

function histDateTxt(s) {
  return s ? s.slice(2) : '';
}
function fmtKDate(s) {
  const [y, m, d] = String(s).split('-');
  return `${y}년 ${m}월 ${d}일`;
}

let lastHistSlice = [];   /* 읽은책/집중듣기/흘려듣기 목록에 지금 그린 줄들 — 줄을 누르면 이 항목의 수정 화면을 연다 */
function renderBugHistory() {
  const view = $('#bugHistListView'), edit = $('#bugHistEdit');
  if (!view || !edit) return;
  if (ui.histEdit) {
    if (typeof ui.histEdit === 'string') renderBugReadEdit();
    else renderBugTimeEdit(ui.histEdit);
    return;
  }
  view.hidden = false;
  edit.hidden = true;
  edit.innerHTML = '';

  const isTime = ui.bugTab === 'listen' || ui.bugTab === 'stream';
  const isStream = ui.bugTab === 'stream';
  const title = $('#bugHistTitle');
  if (title) {
    title.textContent = ui.bugTab === 'listen' ? '집중듣기 기록'
      : isStream ? '흘려듣기 기록'
      : `${ui.bugTab === 'english' ? '영어책' : '한글책'} 읽은책 목록`;
  }
  /* 엑셀(.xlsx) 버튼 — 한글책·영어책 읽은책 목록에서만 보인다 (2027-01-02) */
  const xlsxBtn = $('#btnHistXlsx');
  if (xlsxBtn) xlsxBtn.hidden = !(ui.bugTab === 'korean' || ui.bugTab === 'english');

  const rows = bugHistEntries();
  const totalPages = Math.max(1, Math.ceil(rows.length / HIST_PER_PAGE));
  if (!ui.histPage || ui.histPage < 1) ui.histPage = 1;
  if (ui.histPage > totalPages) ui.histPage = totalPages;
  const cur = ui.histPage;
  const slice = rows.slice((cur - 1) * HIST_PER_PAGE, cur * HIST_PER_PAGE);
  lastHistSlice = slice;

  const unit = ui.bugTab === 'stream' ? '개' : '권';
  const totalEl = $('#bugHistTotal');
  if (totalEl) {
    totalEl.textContent = rows.length
      ? `총 ${rows.length}${unit} · ${cur} / ${totalPages} 페이지`
      : `총 0${unit}`;
  }

  const list = $('#bugHistList');
  list.innerHTML = '';
  if (!rows.length) {
    const p = document.createElement('p');
    p.className = 'hist-empty';
    p.textContent = isTime ? '아직 기록이 없어요.' : '아직 읽은 책이 없어요.';
    list.appendChild(p);
  }

  for (let ri = 0; ri < slice.length; ri++) {
    const row = slice[ri];
    if (row.kind === 'stream' || row.kind === 'audio') {
      /* 흘려듣기 — 표지 없이 2줄 텍스트 줄 (2027-01-02 · 잠수네 흘려듣기목록 39758)
         1줄: 단계 + [종류] ........ YY-MM-DD / 2줄: 굵은 원제 + (한글명) 회색 */
      const el = document.createElement('div');
      el.className = 'hist-row hist-row-txt';
      el.dataset.idx = String(ri);
      el.dataset.kind = row.kind;
      el.dataset.title = row.title || '';
      const isAudio = row.kind === 'audio';
      const v = (!isAudio && row.id) ? findVideo(row.id) : null;
      const lv = row.stage || (v && v.stage) || '';
      const cat = isAudio ? '오디오'
        : ((v && Array.isArray(v.categories) && v.categories.length) ? v.categories.join('·') : '영어영상');
      const tEn = isAudio ? (row.title || '오디오 흘려듣기') : ((v && v.titleEn) || row.title || '흘려듣기');
      const tKo = isAudio ? (row.memo || '') : ((v && v.titleKo) || '');
      const latest = row.latest || {};
      el.innerHTML = `<div class="hrow-top">
          <span class="hrow-lv">${esc(lv)}</span><span class="hrow-cat">[${esc(cat)}]</span>
          <span class="hrow-date">${latest.date ? histDateTxt(latest.date) : ''}</span>
        </div>
        <div class="hrow-ttl"><b>${esc(tEn)}</b>${tKo ? ` <span class="hrow-ko">(${esc(tKo)})</span>` : ''}</div>`;
      list.appendChild(el);
      continue;
    }

    if (row.kind === 'listen') {
      /* 집중듣기 — 표지 없이 2줄 텍스트 줄 (누르면 날짜 체크 수정 화면) */
      const el = document.createElement('div');
      el.className = 'hist-row hist-row-txt';
      el.dataset.idx = String(ri);
      el.dataset.kind = 'listen';
      el.dataset.title = row.title || '';
      const b = (row.bookId && bookOf(row.bookId)) || { title: row.title || '집중듣기', level: row.level || '', cover: row.cover || null };
      const lv = row.level || b.level || '';
      const cat = b.field || b.kind || '';
      const latest = row.latest || {};
      el.innerHTML = `<div class="hrow-top">
          <span class="hrow-lv">${esc(lv)}</span>${cat ? `<span class="hrow-cat">[${esc(cat)}]</span>` : ''}
          <span class="hrow-date">${latest.date ? histDateTxt(latest.date) : ''}</span>
        </div>
        <div class="hrow-ttl"><b>${esc(row.title || b.title || '집중듣기')}</b></div>`;
      list.appendChild(el);
      continue;
    }

    if (row.kind === 'time') {
      const el = document.createElement('div');
      el.className = 'hist-row hist-row-txt';
      el.dataset.idx = String(ri);
      el.dataset.kind = 'time';
      el.dataset.title = row.memo || '집중듣기';
      el.innerHTML = `<div class="hrow-top">
          <span class="hrow-cat">[${ui.bugTab === 'listen' ? '집중듣기' : '흘려듣기'}]</span>
          <span class="hrow-date">${row.date ? histDateTxt(row.date) : ''}</span>
        </div>
        <div class="hrow-ttl"><b>${esc(row.memo || (ui.bugTab === 'listen' ? '집중듣기' : '흘려듣기'))}</b></div>`;
      list.appendChild(el);
      continue;
    }

    const b = row.book;
    const dated = row.reads.filter(r => r.date);
    const latest = dated[0] || null;
    const dateTxt = latest ? histDateTxt(latest.date) : '날짜 미상';
    const cat = b.field || b.kind || '';
    const el = document.createElement('div');
    el.className = 'hist-row hist-row-txt';
    el.dataset.bid = b.id;
    el.dataset.title = b.title || '';
    el.innerHTML = `<div class="hrow-top">
        <span class="hrow-lv">${esc(b.level || '')}</span>${cat ? `<span class="hrow-cat">[${esc(cat)}]</span>` : ''}
        <span class="hrow-date">${dateTxt}</span>
      </div>
      <div class="hrow-ttl"><b>${esc(b.title)}</b></div>`;
    list.appendChild(el);
  }

  if (isStream || ui.bugTab === 'listen') wireHistTimeList(list);
  else if (ui.bugTab === 'korean' || ui.bugTab === 'english') wireBookHistoryDelete(list);

  const pager = $('#bugHistPager');
  pager.innerHTML = histPagerHtml(cur, totalPages);
  pager.onclick = (e) => {
    const btn = e.target.closest('.hist-pg');
    if (!btn || btn.disabled) return;
    const p = +btn.dataset.p;
    if (!p || p === ui.histPage) return;
    ui.histPage = p;
    renderBugHistory();
    const top = $('#bugHistorySection');
    if (top) top.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };
}

function histPagerHtml(cur, total) {
  if (total <= 1) return '';
  let html = `<button class="hist-pg nav" data-p="${cur - 1}"${cur === 1 ? ' disabled' : ''}>이전</button>`;
  const nums = [...new Set([1, total, cur - 1, cur, cur + 1])]
    .filter(n => n >= 1 && n <= total).sort((a, b) => a - b);
  let prev = 0;
  for (const n of nums) {
    if (prev && n - prev > 1) html += '<span class="hist-pg-gap">…</span>';
    html += `<button class="hist-pg${n === cur ? ' on' : ''}" data-p="${n}">${n}</button>`;
    prev = n;
  }
  html += `<button class="hist-pg nav" data-p="${cur + 1}"${cur === total ? ' disabled' : ''}>다음</button>`;
  return html;
}

/* ============================================================ 읽은책 목록 엑셀(.xlsx) 내려받기 (2027-01-02)
   '책벌레 > 한글책/영어책 > 읽은책 목록'의 [엑셀] 버튼과 '설정 > 기록 백업'의 버튼이 함께 쓴다.
   이 브라우저 안에서 바로 .xlsx 를 만들어 저장한다(서버 전송 없음 · 외부 라이브러리 없음 → js/xlsx.js).
   - 완독: 읽은책 목록 화면과 같은 묶음 — 책 한 권에 한 줄, 날짜는 그 책의 가장 최근 읽은 날짜
   - 읽는 중: '읽는 중'에 담긴 책은 상태 '읽는 중', 날짜는 읽는 중에 담은 날, 읽은 쪽수는 지금 읽은 쪽수
   정렬: 날짜 최신순(날짜 없는 줄은 맨 아래) → 아이(은우·지우) → 제목 */
const READS_XLSX_COLS = [
  { key: 'who',       label: '아이',        wch: 6,  align: 'c' },
  { key: 'lang',      label: '구분',        wch: 7,  align: 'c' },
  { key: 'state',     label: '상태',        wch: 8,  align: 'c' },
  { key: 'date',      label: '날짜',        wch: 12, align: 'c' },
  { key: 'title',     label: '제목',        wch: 46, align: 'l' },
  { key: 'author',    label: '저자',        wch: 18, align: 'l' },
  { key: 'publisher', label: '출판사',      wch: 16, align: 'l' },
  { key: 'level',     label: '잠수네 단계', wch: 11, align: 'c' },
  { key: 'kind',      label: '종류',        wch: 12, align: 'c' },
  { key: 'pages',     label: '전체 쪽수',   wch: 9,  align: 'r' },
  { key: 'readPages', label: '읽은 쪽수',   wch: 9,  align: 'r' },
  { key: 'isbn',      label: 'ISBN',        wch: 15, align: 'c' },
];

/* 책 한 권의 '종류' 글자 — 통계 > 종류별 보기와 같은 규칙(statKindOf)으로 다듬은 이름
   (그림책 · 문학 · 지식책 · 리더스 · 그림책같은리더스 · 챕터북 · 소설 · 기타) */
function readBookKindTxt(b) {
  return b ? statKindOf(b) : '';
}

/* 한 아이의 읽은책 줄 — lang: 'korean' | 'english' | null(한글·영어 모두) */
function readsXlsxRows(who, lang) {
  const wantKo = lang === 'korean' ? true : lang === 'english' ? false : null;
  const rows = [];
  /* 완독 — 읽은책 목록 화면과 같은 묶음(책 한 권에 한 줄, 가장 최근 읽은 날짜) */
  const map = new Map();
  for (const r of (Store.state.reads || [])) {
    if (!r || r.who !== who) continue;
    const b = bookOf(r.bid);
    if (!b) continue;
    if (wantKo !== null && isKoBook(b) !== wantKo) continue;
    if (!map.has(b.id)) map.set(b.id, { book: b, reads: [] });
    map.get(b.id).reads.push(r);
  }
  for (const g of map.values()) {
    g.reads.sort(cmpReadDesc);
    const latest = g.reads.find(r => r.date) || null;
    const b = g.book;
    rows.push({
      date: latest ? latest.date : '', who, title: b.title || '', tone: '',
      cells: [
        whoName(who),
        isKoBook(b) ? '한글책' : '영어책',
        '완독',
        latest ? latest.date : '',
        b.title || '',
        b.author || '',
        b.publisher || '',
        b.level || '',
        readBookKindTxt(b),
        bookPagesNum(b) || '',
        readPagesNum(latest || g.reads[0]) || '',
        b.isbn13 || ''
      ]
    });
  }
  /* 읽는 중 — Store.state.reading */
  for (const r of (Store.state.reading || [])) {
    if (!r || r.who !== who) continue;
    const ko = readingItemIsKo(r);
    if (wantKo !== null && ko !== wantKo) continue;
    const b = bookOf(r.bid) || null;
    const pn = parseInt(r.pages, 10);
    const date = r.date || r.start || '';
    rows.push({
      date, who, title: (b ? b.title : (r.title || '도서')) || '', tone: 'read',
      cells: [
        whoName(who),
        ko ? '한글책' : '영어책',
        '읽는 중',
        date,
        b ? (b.title || '') : (r.title || '도서'),
        b ? (b.author || '') : (r.author || ''),
        b ? (b.publisher || '') : (r.publisher || ''),
        b ? (b.level || '') : (r.level || ''),
        b ? readBookKindTxt(b) : '',
        (b && bookPagesNum(b)) || '',
        (!isNaN(pn) && pn > 0) ? pn : '',
        b ? (b.isbn13 || '') : ''
      ]
    });
  }
  return rows;
}

function cmpReadsXlsxRow(a, b) {
  const ad = a.date || '', bd = b.date || '';
  if (!ad && bd) return 1;
  if (ad && !bd) return -1;
  const d = bd.localeCompare(ad);
  if (d) return d;
  const w = (a.who === 'eunwoo' ? 0 : 1) - (b.who === 'eunwoo' ? 0 : 1);
  if (w) return w;
  return String(a.title || '').localeCompare(String(b.title || ''), 'ko');
}

function readsXlsxSheet(name, rows) {
  rows.sort(cmpReadsXlsxRow);
  return {
    name,
    cols: READS_XLSX_COLS.map(c => ({ key: c.key, wch: c.wch, align: c.align })),
    header: READS_XLSX_COLS.map(c => c.label),
    rows: rows.map(r => ({ cells: r.cells, tone: r.tone || '' }))
  };
}

let readsXlsxBusy = false;
async function runReadsXlsxExport(btn, fn) {
  if (readsXlsxBusy) return;
  readsXlsxBusy = true;
  if (btn) btn.disabled = true;
  try { await fn(); }
  finally { readsXlsxBusy = false; if (btn) btn.disabled = false; }
}

async function saveReadsXlsx(sheets, fileName, okMsg) {
  if (!window.XLSXLite) { toast('엑셀 파일 도구를 불러오지 못했어요'); return; }
  try {
    const blob = await window.XLSXLite.build(sheets);
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = fileName;
    a.style.display = 'none';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => { try { URL.revokeObjectURL(url); } catch (e) {} }, 5000);
    toast(okMsg);
  } catch (e) {
    console.error('엑셀 저장 실패', e);
    toast('엑셀 파일을 만들지 못했어요');
  }
}

/* 책벌레 > 읽은책 목록의 [엑셀] — 그 아이 · 그 언어(한글책/영어책)만 한 시트로 */
async function downloadChildReadsXlsx(who, lang) {
  const langTxt = lang === 'english' ? '영어책' : '한글책';
  const rows = readsXlsxRows(who, lang);
  if (!rows.length) { toast('저장할 읽은책 기록이 없어요'); return; }
  await saveReadsXlsx([readsXlsxSheet(whoName(who), rows)],
    `누쥬네도서관_${whoName(who)}_${langTxt}_읽은책_${todayStr().replace(/-/g, '')}.xlsx`,
    `${whoName(who)} ${langTxt} 읽은 목록 ${rows.length.toLocaleString()}건 저장했어요`);
}

/* 설정 > 기록 백업 > [읽은책 목록 엑셀(.xlsx) 다운로드] — 전체 · 은우 · 지우 3시트 */
async function downloadAllReadsXlsx() {
  const all = ['eunwoo', 'jiu'].flatMap(w => readsXlsxRows(w, null));
  if (!all.length) { toast('저장할 읽은책 기록이 없어요'); return; }
  const sheets = [
    readsXlsxSheet('전체', all.slice()),
    readsXlsxSheet('은우', all.filter(r => r.who === 'eunwoo')),
    readsXlsxSheet('지우', all.filter(r => r.who === 'jiu')),
  ];
  await saveReadsXlsx(sheets,
    `누쥬네도서관_읽은책_전체_${todayStr().replace(/-/g, '')}.xlsx`,
    `읽은책 전체 ${all.length.toLocaleString()}건 저장했어요`);
}

function renderBugReadEdit() {
  const view = $('#bugHistListView'), box = $('#bugHistEdit');
  if (!view || !box) return;
  const b = ui.histEdit ? bookOf(ui.histEdit) : null;
  if (!b) { ui.histEdit = null; view.hidden = false; box.hidden = true; return; }
  view.hidden = true;
  box.hidden = false;

  const reads = histBookReads(b.id, ui.bugWho);
  const cut = recentYearCutoff();
  const inYear = reads.filter(r => (r.date || '') >= cut).length;
  const latest = reads.find(r => r.date);
  const sub = `책벌레기록 총 <b>${reads.length}회</b> (최근 1년 <b>${inYear}회</b>${latest ? `, 최근 ${latest.date.replace(/-/g, '.')}` : ''})`;

  box.innerHTML = `
    <div class="bug-title-row hist-edit-head">
      <div class="bug-title"><span class="teal-sq">■</span> <b>읽은책 수정</b></div>
      <button class="bug-action-btn" id="histEditBack">목록으로</button>
    </div>
    <p class="hist-edit-sub">${sub}</p>
    <div class="hist-edit-book">
      <div class="hist-edit-cov">${coverImg(b)}</div>
      <div class="hist-edit-info">
        <div class="hist-edit-t">${b.level ? `<span class="badge-level">${esc(b.level)}</span> ` : ''}<b>${esc(b.title)}</b></div>
        <div class="hist-edit-meta">${esc([b.author, shortCat(b.category), b.field].filter(Boolean).join(' | '))}</div>
        ${b.isbn13 ? `<div class="hist-edit-meta">ISBN ${esc(b.isbn13)}</div>` : ''}
      </div>
    </div>
    <div class="hist-dates">
      <div class="hist-dates-head">읽은날짜 <span>(삭제할 날짜에 체크하세요.)</span></div>
      ${reads.length ? reads.map(r => `
        <label class="hist-date-row">
          <input type="checkbox" class="hist-chk" value="${esc(r.rid)}">
          <span class="hist-date-txt">${r.date ? fmtKDate(r.date) : '기존 읽음 표시(날짜 미상)'}</span>
          ${r.rating ? `<span class="hist-rate">★${r.rating}</span>` : ''}
        </label>`).join('') : '<p class="hist-empty">남은 기록이 없어요.</p>'}
    </div>
    <div class="hist-edit-actions">
      <button class="btn" id="histEditCancel">취소</button>
      <button class="btn danger" id="histEditDelete">삭제</button>
    </div>`;

  $('#histEditBack').onclick = () => { ui.histEdit = null; renderBugHistory(); };
  $('#histEditCancel').onclick = () => { ui.histEdit = null; renderBugHistory(); };
  $('#histEditDelete').onclick = () => {
    const rids = [...box.querySelectorAll('.hist-chk:checked')].map(x => x.value);
    if (!rids.length) return toast('삭제할 날짜를 체크해 주세요');
    const set = new Set(rids);
    const before = Store.state.reads.length;
    Store.state.reads = Store.state.reads.filter(r => !set.has(r.rid));
    const removed = before - Store.state.reads.length;
    Store.save();
    reindex();
    if (!histBookReads(b.id, ui.bugWho).length) ui.histEdit = null;
    renderBug();
    updateBookshelfCounts();
    toast(`읽은 기록 ${removed}개를 지웠어요`);
  };
}

/* 집중듣기·흘려듣기 항목 수정 — 날짜별 체크박스로 고른 날짜 기록만 삭제 (읽은책 수정과 같은 형태) */
function renderBugTimeEdit(row) {
  const view = $('#bugHistListView'), box = $('#bugHistEdit');
  if (!view || !box) return;
  if (!row) { ui.histEdit = null; view.hidden = false; box.hidden = true; return; }
  view.hidden = true;
  box.hidden = false;
  const isListen = row.kind === 'listen' || row.kind === 'time';
  const kindName = isListen ? '집중듣기' : '흘려듣기';
  const logs = row.kind === 'time' ? [{ date: row.date, noteDate: row.date, min: row.min }] : (row.logs || []);
  const total = logs.reduce((a, l) => a + (+l.min || 0), 0);
  const latest = logs.find(l => l.date) || logs[0] || null;
  const sub = `${kindName}록 총 <b>${logs.length}회</b> (합계 <b>${fmtHM(total)}</b>${latest && latest.date ? `, 최근 ${latest.date.replace(/-/g, '.')}` : ''})`;
  const b = isListen ? ((row.bookId && bookOf(row.bookId)) || { title: row.title || '집중듣기', level: row.level || '', cover: row.cover || null }) : row;
  const covHtml = isListen ? coverImg(b) : (row.kind === 'audio' ? '📻' : videoCoverImg(row));
  const metaTxt = isListen ? '집중듣기' : (row.kind === 'audio' ? `오디오 흘려듣기${row.memo ? ' · ' + row.memo : ''}` : '흘려듣기');

  box.innerHTML = `
    <div class="bug-title-row hist-edit-head">
      <div class="bug-title"><span class="teal-sq">■</span> <b>${kindName} 수정</b></div>
      <button class="bug-action-btn" id="histEditBack">목록으로</button>
    </div>
    <p class="hist-edit-sub">${sub}</p>
    <div class="hist-edit-book">
      <div class="hist-edit-cov">${covHtml}</div>
      <div class="hist-edit-info">
        <div class="hist-edit-t">${(row.level || row.stage) ? `<span class="badge-level">${esc(row.level || row.stage)}</span> ` : ''}<b>${esc(row.title || kindName)}</b></div>
        <div class="hist-edit-meta">${esc(metaTxt)}</div>
      </div>
    </div>
    <div class="hist-dates">
      <div class="hist-dates-head">${kindName} 날짜 <span>(삭제할 날짜에 체크하세요.)</span></div>
      ${logs.length ? logs.map((lg, i) => `
        <label class="hist-date-row">
          <input type="checkbox" class="hist-chk" value="${i}">
          <span class="hist-date-txt">${lg.date ? fmtKDate(lg.date) : '기존 기록(날짜 미상)'}</span>
          <span class="hist-rate">${fmtHM(lg.min || 0)}</span>
        </label>`).join('') : '<p class="hist-empty">남은 기록이 없어요.</p>'}
    </div>
    <div class="hist-edit-actions">
      <button class="btn" id="histEditCancel">취소</button>
      <button class="btn danger" id="histEditDelete">삭제</button>
    </div>`;

  $('#histEditBack').onclick = () => { ui.histEdit = null; renderBugHistory(); };
  $('#histEditCancel').onclick = () => { ui.histEdit = null; renderBugHistory(); };
  $('#histEditDelete').onclick = () => {
    const idxs = [...box.querySelectorAll('.hist-chk:checked')].map(x => +x.value).filter(i => logs[i]);
    if (!idxs.length) return toast('삭제할 날짜를 체크해 주세요');
    let removed = 0;
    idxs.sort((a, b) => b - a).forEach(i => {
      const lg = logs[i];
      const ok = isListen
        ? deleteListenLog(row.kind === 'listen' ? (row.bookId || '') : '', row.title || '', lg)
        : deleteStreamLog(row, lg);
      if (ok) removed++;
    });
    if (!removed) { toast('지울 기록을 찾지 못했어요'); return; }
    ui.histEdit = null;
    renderBug();
    updateBookshelfCounts();
    toast(`${kindName} 기록 ${removed}개를 지웠어요`);
  };
}

function renderBugBookTab() {
  const isEng = ui.bugTab === 'english';
  const main = $('#bugBookMain');
  const detail = $('#bugBookDetail');

  /* 책을 고른 뒤에는 '읽은책 입력' 카드만 보여 준다 (흘려듣기 상세 카드와 같은 방식) */
  if (ui.bookDetail) {
    if (main) main.hidden = true;
    if (detail) { detail.hidden = false; renderBookDetail(); }
    return;
  }
  if (main) main.hidden = false;
  if (detail) { detail.hidden = true; detail.innerHTML = ''; }

  const title = $('#bugSectionTitle');
  if (title) title.textContent = isEng ? '영어 책벌레 입력' : '한글 책벌레 입력';

  const searchInput = $('#bugSearchInput');
  if (searchInput) {
    searchInput.placeholder = isEng ? '영어 원서 제목 또는 ISBN' : '책제목 또는 ISBN 입력';
  }

  renderBugReadingBox();
  renderBugTodayBooks();
  renderBookSearchResults();
  renderReadImportPanel();
}

/* ============================================================ 책벌레 · 읽은책 가져오기 (형제·자매가 읽은 책 한 번에)
   - 한글책/영어책 입력 제목 띠 오른쪽 [읽은책 가져오기] → 기간 바(오늘 | D-1 | D-2 | D-3 | 1주일)
   - 현재 아이의 반대쪽(지우 ↔ 은우)이 그 기간에 읽은 같은 언어 책 목록 — 체크박스 · 단계 · 제목 · 쪽수
   - 전체선택 · 입력할 날짜(기본 ui.lastBugDate / 오늘) · [선택입력] → 현재 아이의 읽은 기록으로 추가(같은 날 이미 있으면 건너뜀) */
const RGI_PERIODS = [
  { key: 'today', label: '오늘', days: [0, 0], hint: '오늘' },
  { key: 'd1', label: 'D-1', days: [1, 1], hint: '어제' },
  { key: 'd2', label: 'D-2', days: [2, 2], hint: '그저께' },
  { key: 'd3', label: 'D-3', days: [3, 3], hint: '3일 전' },
  { key: 'week', label: '1주일', days: [6, 0], hint: '최근 1주일' }
];
function rgiOther(who) { return who === 'jiu' ? 'eunwoo' : 'jiu'; }
function rgiPeriod() { return RGI_PERIODS.find(p => p.key === ui.importPeriod) || RGI_PERIODS[0]; }
function rgiItems() {
  const sib = rgiOther(ui.bugWho === 'jiu' ? 'jiu' : 'eunwoo');
  const wantKo = ui.bugTab !== 'english';
  const p = rgiPeriod();
  const from = daysAgoStr(p.days[0]), to = daysAgoStr(p.days[1]);
  const map = new Map();
  for (const r of (Store.state.reads || [])) {
    if (r.who !== sib || !r.date) continue;
    if (r.date < from || r.date > to) continue;
    const b = bookOf(r.bid);
    if (!b || isKoBook(b) !== wantKo) continue;
    let cur = map.get(b.id);
    if (!cur) { cur = { book: b, reads: [] }; map.set(b.id, cur); }
    cur.reads.push(r);
  }
  const rows = [...map.values()];
  rows.forEach(x => x.reads.sort((a, b) => (b.date || '').localeCompare(a.date || '')));
  rows.sort((a, b) => (b.reads[0].date || '').localeCompare(a.reads[0].date || '') || String(a.book.title || '').localeCompare(String(b.book.title || ''), 'ko'));
  return { sib, rows, from, to, label: p.hint };
}

function renderReadImportPanel() {
  const panel = $('#bugImportPanel');
  const btn = $('#btnReadImport');
  if (!panel) return;
  if (btn) {
    btn.classList.toggle('on', !!ui.importOpen);
    btn.setAttribute('aria-expanded', ui.importOpen ? 'true' : 'false');
  }
  if (!ui.importOpen) { panel.hidden = true; panel.innerHTML = ''; return; }
  const { sib, rows, from, to, label } = rgiItems();
  const ids = rows.map(x => x.book.id);
  const sig = [ui.bugTab, ui.bugWho, ui.importPeriod, from, to, ids.join(',')].join('|');
  if (ui.rgiSig !== sig || !(ui.rgiChecked instanceof Set)) {
    ui.rgiSig = sig;
    ui.rgiChecked = new Set(ids);
  } else {
    for (const id of [...ui.rgiChecked]) if (!ids.includes(id)) ui.rgiChecked.delete(id);
  }
  const allOn = ids.length > 0 && ids.every(id => ui.rgiChecked.has(id));
  const someOn = ids.some(id => ui.rgiChecked.has(id));
  const dateVal = ui.rgiDate || ui.lastBugDate || todayStr();
  const rangeTxt = label === '오늘' ? '오늘' : `${label}(${fmtDot(from)}${from === to ? '' : '~' + fmtDot(to)})`;

  const itemsHtml = rows.map(x => {
    const b = x.book;
    const ck = ui.rgiChecked.has(b.id);
    const pg = bookPagesNum(b) || lastPageOf(x.reads[0] && x.reads[0].pages);
    return `<label class="rgi-item${ck ? ' on' : ''}"><input type="checkbox" class="rgi-chk" data-bid="${esc(b.id)}"${ck ? ' checked' : ''}><span class="rgi-lv">${esc(b.level || '')}</span><span class="rgi-title">${esc(b.title || '')}</span><span class="rgi-pg">${pg ? pg + '쪽' : ''}</span></label>`;
  }).join('');

  panel.hidden = false;
  panel.innerHTML = `
    <div class="rgi-bar" role="tablist" aria-label="읽은책 가져오기 기간">${RGI_PERIODS.map(p => `<button type="button" class="rgi-period${p.key === ui.importPeriod ? ' on' : ''}" data-rgi="${p.key}" role="tab" aria-selected="${p.key === ui.importPeriod ? 'true' : 'false'}">${p.label}</button>`).join('')}</div>
    <div class="rgi-head">
      <label class="rgi-all"><input type="checkbox" id="rgiAll"${allOn ? ' checked' : ''}><span>전체선택</span></label>
      <div class="rgi-date"><input type="date" id="rgiDate" value="${esc(dateVal)}" aria-label="입력할 날짜"></div>
      <button type="button" class="rgi-apply" id="rgiApply"${someOn ? '' : ' disabled'}>선택입력</button>
    </div>
    <div class="rgi-note">${esc(whoName(sib))}가 <b>${esc(rangeTxt)}</b> 읽은 ${ui.bugTab === 'english' ? '영어책' : '한글책'} · ${rows.length}권</div>
    ${rows.length ? `<div class="rgi-list">${itemsHtml}</div>` : `<div class="rgi-empty">${esc(whoName(sib))}가 ${esc(rangeTxt)} 읽은 ${ui.bugTab === 'english' ? '영어책' : '한글책'}이 없어요.</div>`}
  `;

  const syncHead = () => {
    const allEl = $('#rgiAll'), apEl = $('#rgiApply');
    const chks = $$('#bugImportPanel .rgi-chk');
    const on = chks.filter(c => c.checked).length;
    if (allEl) { allEl.checked = chks.length > 0 && on === chks.length; allEl.indeterminate = on > 0 && on < chks.length; }
    if (apEl) apEl.disabled = on === 0;
  };
  $$('#bugImportPanel .rgi-period').forEach(b => {
    b.onclick = () => { ui.importPeriod = b.dataset.rgi || 'today'; ui.rgiChecked = null; ui.rgiSig = ''; renderReadImportPanel(); };
  });
  $$('#bugImportPanel .rgi-chk').forEach(c => {
    c.onchange = () => {
      const id = c.dataset.bid;
      if (c.checked) ui.rgiChecked.add(id); else ui.rgiChecked.delete(id);
      const lb = c.closest('.rgi-item');
      if (lb) lb.classList.toggle('on', c.checked);
      syncHead();
    };
  });
  const allEl = $('#rgiAll');
  if (allEl) allEl.onchange = () => {
    const on = allEl.checked;
    $$('#bugImportPanel .rgi-chk').forEach(c => {
      c.checked = on;
      const id = c.dataset.bid;
      if (on) ui.rgiChecked.add(id); else ui.rgiChecked.delete(id);
      const lb = c.closest('.rgi-item');
      if (lb) lb.classList.toggle('on', on);
    });
    syncHead();
  };
  const dateEl = $('#rgiDate');
  if (dateEl) dateEl.onchange = () => { ui.rgiDate = dateEl.value || todayStr(); };
  const apEl = $('#rgiApply');
  if (apEl) apEl.onclick = () => {
    const date = (dateEl && dateEl.value) || ui.rgiDate || ui.lastBugDate || todayStr();
    ui.rgiDate = date;
    const cur = ui.bugWho === 'jiu' ? 'jiu' : 'eunwoo';
    let added = 0, skipped = 0;
    for (const x of rows) {
      if (!ui.rgiChecked.has(x.book.id)) continue;
      if (readsOf(x.book.id).some(r => r.who === cur && r.date === date)) { skipped++; continue; }
      const src = x.reads[0] || {};
      const extra = { rating: 0, memo: '' };
      if (src.pages) extra.pages = src.pages;
      if (src.startPage) extra.startPage = src.startPage;
      if (src.endPage) extra.endPage = src.endPage;
      const res = addRead(x.book.id, cur, date, extra);
      if (res && res.dup) skipped++; else added++;
    }
    reindex();
    if (added && typeof updateBookshelfCounts === 'function') updateBookshelfCounts();
    if (added) toast(skipped ? `${added}권을 가져왔어요 (이미 있던 ${skipped}권은 건너뜀)` : `${added}권을 가져왔어요`);
    else if (skipped) toast(`이미 기록된 책이에요 (${skipped}권 건너뜀)`);
    else toast('가져올 책을 골라 주세요');
    renderBugBookTab();
  };
  syncHead();
}

/* ============================================================ 집중듣기 · 읽은책 가져오기 (형제·자매가 집중듣기한 책 한 번에)
   - 집중듣기 입력 제목 띠 오른쪽 [읽은책 가져오기] → 기간 바(오늘 | D-1 | D-2 | D-3 | 1주일)
   - 반대쪽(지우 ↔ 은우)이 그 기간에 집중듣기한 영어책을 책별로 묶어 — 체크박스 · 단계 · 제목 · 들은 시간(분)
   - 전체선택 · 입력할 날짜 · [선택입력] → 현재 아이의 그 날짜 집중듣기로 추가(같은 날 이미 그 책이 있으면 건너뜀) */
function lgiItems() {
  const sib = rgiOther(ui.bugWho === 'jiu' ? 'jiu' : 'eunwoo');
  const p = RGI_PERIODS.find(x => x.key === ui.lgiPeriod) || RGI_PERIODS[0];
  const from = daysAgoStr(p.days[0]), to = daysAgoStr(p.days[1]);
  const map = new Map();
  for (const n of (Store.state.notes || [])) {
    if (n.who !== sib || !n.date) continue;
    if (n.date < from || n.date > to) continue;
    const it = n.items && n.items.listen;
    if (!it) continue;
    const books = Array.isArray(it.books) ? it.books : [];
    for (const bk of books) {
      if (!bk || !bk.id) continue;
      const m = +bk.min || 0;
      if (!(m > 0)) continue;
      let cur = map.get(bk.id);
      if (!cur) {
        const known = bookOf(bk.id);
        cur = { book: known || { id: bk.id, title: bk.title || '', level: bk.level || '', cover: bk.cover || null }, logs: [], totalMin: 0 };
        map.set(bk.id, cur);
      }
      cur.logs.push({ date: n.date, min: m, bk });
      cur.totalMin += m;
    }
  }
  const rows = [...map.values()];
  rows.forEach(x => x.logs.sort((a, b) => (b.date || '').localeCompare(a.date || '')));
  rows.sort((a, b) => (b.logs[0].date || '').localeCompare(a.logs[0].date || '') || String(a.book.title || '').localeCompare(String(b.book.title || ''), 'ko'));
  return { sib, rows, from, to, label: p.hint };
}

function renderListenImportPanel() {
  const panel = $('#bugListenImportPanel');
  const btn = $('#btnListenImport');
  if (!panel) return;
  if (btn) {
    btn.classList.toggle('on', !!ui.lgiOpen);
    btn.setAttribute('aria-expanded', ui.lgiOpen ? 'true' : 'false');
  }
  if (!ui.lgiOpen) { panel.hidden = true; panel.innerHTML = ''; return; }
  const { sib, rows, from, to, label } = lgiItems();
  const ids = rows.map(x => x.book.id);
  const sig = [ui.bugWho, ui.lgiPeriod, from, to, ids.join(',')].join('|');
  if (ui.lgiSig !== sig || !(ui.lgiChecked instanceof Set)) {
    ui.lgiSig = sig;
    ui.lgiChecked = new Set(ids);
  } else {
    for (const id of [...ui.lgiChecked]) if (!ids.includes(id)) ui.lgiChecked.delete(id);
  }
  const allOn = ids.length > 0 && ids.every(id => ui.lgiChecked.has(id));
  const someOn = ids.some(id => ui.lgiChecked.has(id));
  const dateVal = ui.lgiDate || ui.lastBugDate || todayStr();
  const rangeTxt = label === '오늘' ? '오늘' : `${label}(${fmtDot(from)}${from === to ? '' : '~' + fmtDot(to)})`;

  const itemsHtml = rows.map(x => {
    const b = x.book;
    const ck = ui.lgiChecked.has(b.id);
    return `<label class="rgi-item${ck ? ' on' : ''}"><input type="checkbox" class="rgi-chk" data-bid="${esc(b.id)}"${ck ? ' checked' : ''}><span class="rgi-lv">${esc(b.level || '')}</span><span class="rgi-title">${esc(b.title || '')}</span><span class="rgi-pg">${x.totalMin ? x.totalMin + '분' : ''}</span></label>`;
  }).join('');

  panel.hidden = false;
  panel.innerHTML = `
    <div class="rgi-bar" role="tablist" aria-label="집중듣기 가져오기 기간">${RGI_PERIODS.map(p => `<button type="button" class="rgi-period${p.key === ui.lgiPeriod ? ' on' : ''}" data-rgi="${p.key}" role="tab" aria-selected="${p.key === ui.lgiPeriod ? 'true' : 'false'}">${p.label}</button>`).join('')}</div>
    <div class="rgi-head">
      <label class="rgi-all"><input type="checkbox" id="lgiAll"${allOn ? ' checked' : ''}><span>전체선택</span></label>
      <div class="rgi-date"><input type="date" id="lgiDate" value="${esc(dateVal)}" aria-label="입력할 날짜"></div>
      <button type="button" class="rgi-apply" id="lgiApply"${someOn ? '' : ' disabled'}>선택입력</button>
    </div>
    <div class="rgi-note">${esc(whoName(sib))}가 <b>${esc(rangeTxt)}</b> 집중듣기한 영어책 · ${rows.length}권</div>
    ${rows.length ? `<div class="rgi-list">${itemsHtml}</div>` : `<div class="rgi-empty">${esc(whoName(sib))}가 ${esc(rangeTxt)} 집중듣기한 책이 없어요.</div>`}
  `;

  const syncHead = () => {
    const allEl = $('#lgiAll'), apEl = $('#lgiApply');
    const chks = $$('#bugListenImportPanel .rgi-chk');
    const on = chks.filter(c => c.checked).length;
    if (allEl) { allEl.checked = chks.length > 0 && on === chks.length; allEl.indeterminate = on > 0 && on < chks.length; }
    if (apEl) apEl.disabled = on === 0;
  };
  $$('#bugListenImportPanel .rgi-period').forEach(b => {
    b.onclick = () => { ui.lgiPeriod = b.dataset.rgi || 'today'; ui.lgiChecked = null; ui.lgiSig = ''; renderListenImportPanel(); };
  });
  $$('#bugListenImportPanel .rgi-chk').forEach(c => {
    c.onchange = () => {
      const id = c.dataset.bid;
      if (c.checked) ui.lgiChecked.add(id); else ui.lgiChecked.delete(id);
      const lb = c.closest('.rgi-item');
      if (lb) lb.classList.toggle('on', c.checked);
      syncHead();
    };
  });
  const allEl = $('#lgiAll');
  if (allEl) allEl.onchange = () => {
    const on = allEl.checked;
    $$('#bugListenImportPanel .rgi-chk').forEach(c => {
      c.checked = on;
      const id = c.dataset.bid;
      if (on) ui.lgiChecked.add(id); else ui.lgiChecked.delete(id);
      const lb = c.closest('.rgi-item');
      if (lb) lb.classList.toggle('on', on);
    });
    syncHead();
  };
  const dateEl = $('#lgiDate');
  if (dateEl) dateEl.onchange = () => { ui.lgiDate = dateEl.value || todayStr(); };
  const apEl = $('#lgiApply');
  if (apEl) apEl.onclick = () => {
    const date = (dateEl && dateEl.value) || ui.lgiDate || ui.lastBugDate || todayStr();
    ui.lgiDate = date;
    const cur = ui.bugWho === 'jiu' ? 'jiu' : 'eunwoo';
    let added = 0, skipped = 0;
    for (const x of rows) {
      if (!ui.lgiChecked.has(x.book.id)) continue;
      const n = Store.getNote(cur, date);
      const its = (n && n.items && n.items.listen && Array.isArray(n.items.listen.books)) ? n.items.listen.books : [];
      if (its.some(bk => bk && bk.id === x.book.id)) { skipped++; continue; }
      const src = (x.logs[0] && x.logs[0].bk) || {};
      const opt = { done: true };
      if (src.startPage) opt.start = src.startPage;
      if (src.endPage) opt.end = src.endPage;
      addListenMinutes(x.book, x.totalMin, date, opt);
      added++;
    }
    if (added) toast(skipped ? `${added}권을 가져왔어요 (이미 있던 ${skipped}권은 건너뜀)` : `${added}권을 가져왔어요`);
    else if (skipped) toast(`이미 기록된 책이에요 (${skipped}권 건너뜀)`);
    else toast('가져올 책을 골라 주세요');
    renderBugListenTab();
  };
  syncHead();
}

/* ---------- 한글책·영어책: 고른 책의 '읽은책 입력' 카드 ---------- */
ui.bookDetail = ui.bookDetail || null;

/* 이 아이가 이 책을 몇 번 기록했는지 — '최근 1년'은 오늘 포함 365일(date >= cutoff) */
function bookReadStats(bid, who) {
  const rs = readsOf(bid).filter(r => r.who === who);
  const cut = recentYearCutoff();
  let thisYear = 0, recent = '';
  for (const r of rs) {
    if ((r.date || '') >= cut) thisYear++;
    if (r.date && r.date > recent) recent = r.date;
  }
  return { total: rs.length, year: thisYear, recent };
}

/* ---------- 책 전체 쪽수 ----------
   도서 DB의 pages / 새 책의 pages, 도서 API로 알아낸 값(Store.state.bookPages) 순서로 찾는다. */
function bookPagesNum(b) {
  if (!b) return 0;
  const map = Store.state.bookPages || {};
  for (const v of [b.pages, b.pageCount, map[b.id]]) {
    const n = parseInt(v, 10);
    if (!isNaN(n) && n > 0 && n <= 9999) return n;
  }
  return 0;
}

/* 전체 쪽수 기억 — 도서 API에서 알았거나 '1권 다 읽음'으로 끝까지 읽었다고 적었을 때 */
function rememberBookPages(bid, n) {
  n = parseInt(n, 10);
  if (!bid || isNaN(n) || n < 1 || n > 9999) return false;
  Store.state.bookPages = Store.state.bookPages || {};
  if (Store.state.bookPages[bid] === n) return false;
  Store.state.bookPages[bid] = n;
  Store.save();
  return true;
}

/* ISBN으로 도서 API에 물어 전체 쪽수를 얻는다 (못 찾으면 0) */
async function fetchPagesByIsbn(isbn) {
  const code = String(isbn || '').replace(/[^0-9Xx]/g, '');
  if (!/^(97[89]\d{10}|\d{9}[\dXx])$/.test(code)) return 0;
  const pick = v => { const n = parseInt(v, 10); return !isNaN(n) && n > 0 && n <= 9999 ? n : 0; };
  try {
    const r = await fetch(`https://www.googleapis.com/books/v1/volumes?q=isbn:${code}`, { signal: AbortSignal.timeout(8000) });
    if (r.ok) {
      const j = await r.json();
      const v = j.items && j.items[0] && j.items[0].volumeInfo;
      if (v) {
        const ids = (v.industryIdentifiers || []).map(x => String(x.identifier || '').replace(/[^0-9Xx]/g, ''));
        const n = pick(v.pageCount);
        if (n && (!ids.length || ids.includes(code))) return n;
      }
    }
  } catch (e) { /* 다음 소스 */ }
  try {
    const r = await fetch(`https://openlibrary.org/api/books?bibkeys=ISBN:${code}&format=json&jscmd=data`, { signal: AbortSignal.timeout(8000) });
    if (r.ok) {
      const j = await r.json();
      const n = pick(j['ISBN:' + code] && j['ISBN:' + code].number_of_pages);
      if (n) return n;
    }
  } catch (e) { /* 못 찾음 */ }
  return 0;
}

/* 카드가 열려 있는 책이면 쪽수 표시와 끝쪽 칸을 바로 채운다.
   2027-01-02: 읽은 쪽수 입력칸 왼쪽에 책 전체 쪽수를 '쪽수 : 52쪽' 라벨로 보여 준다 ([1 쪽] ~ [52 쪽]) */
function bdTotalLabelHtml(n) {
  return n ? `쪽수 : <b>${n}쪽</b>` : '쪽수';
}
function applyBookPagesUI(bid, n) {
  const d = ui.bookDetail;
  if (!d || d.bid !== bid || !n) return;
  const lab = $('#bdTotalPages');
  if (lab) lab.innerHTML = bdTotalLabelHtml(n);
  const endEl = $('#bdEndPage');
  if (endEl && !endEl.value) { endEl.value = String(n); d.end = String(n); }
}

/* 쪽수 문자열에서 마지막 쪽 ('1~15' → 15, '15' → 15, '' → 0) */
function lastPageOf(pages) {
  const m = String(pages == null ? '' : pages).match(/(\d+)\s*$/);
  return m ? parseInt(m[1], 10) : 0;
}

window.openBookPick = function(bid, opts) {
  const b = bookOf(bid);
  if (!b) return;
  const o = opts || {};
  const rs = readsOf(bid).filter(r => r.who === ui.bugWho);
  const last = rs[0] || null;
  const box = $('#bugSearchResults');
  if (box) { box.hidden = true; box.innerHTML = ''; }
  const bookPages = bookPagesNum(b);

  /* <읽는 중> 책을 누르면 그 전에 읽던 페이지 다음 쪽부터 시작,
     끝 쪽은 이 책의 전체 쪽수로 미리 채운다. (전체 쪽수를 넘겼으면 그 쪽에 맞춘다) */
  let start = 1;
  let resumeId = '';
  let prevEnd = 0;
  if (o.resumeId) {
    const item = (Store.state.reading || []).find(r => r.id === o.resumeId && r.who === ui.bugWho);
    if (item) {
      resumeId = item.id;
      prevEnd = parseInt(item.end, 10) || lastPageOf(item.pages);
      if (prevEnd > 0) {
        start = (bookPages && prevEnd >= bookPages) ? prevEnd : prevEnd + 1;
        if (start > 9999) start = 9999;
      }
    }
  }
  const endVal = bookPages ? String(Math.max(bookPages, start)) : '';

  ui.bookDetail = {
    bid: b.id,
    date: ui.lastBugDate || todayStr(),
    rate: (last && last.rating) || 0,
    start,
    end: endVal,
    resumeId,
    prevEnd
  };
  renderBugBookTab();
  try { window.scrollTo({ top: 0, behavior: 'smooth' }); } catch (e) {}
  /* 쪽수를 모르는 책은 ISBN으로 한 번 물어보고, 알게 되면 카드에 바로 채운다 */
  if (!bookPages && b.isbn13) {
    fetchPagesByIsbn(b.isbn13).then(n => {
      if (n && rememberBookPages(b.id, n)) applyBookPagesUI(b.id, n);
    }).catch(() => {});
  }
};

function renderBookDetail() {
  const box = $('#bugBookDetail');
  if (!box) return;
  const d = ui.bookDetail;
  const b = d ? bookOf(d.bid) : null;
  if (!d || !b) { box.hidden = true; box.innerHTML = ''; return; }

  const stats = bookReadStats(b.id, ui.bugWho);
  /* '최근 1년 N회'만 읽은책 입력 제목과 같은 크기·보통 굵기·책벌레 탭 노란색 바탕 (2026-12-22 · 2027-01-01 365일 기준) */
  const statTxt = stats.recent
    ? `(<span class="sd-year">최근 1년 ${stats.year}회</span><span class="sd-recent">, 최근 ${fmtDot(stats.recent)})</span>`
    : '';
  const pagesNum = bookPagesNum(b);
  const pageHint = (d.resumeId && d.prevEnd)
    ? `앞서 ${d.prevEnd}쪽까지 읽었어요. ${d.start}쪽부터 이어서 적어 주세요.`
    : '';
  const meta1 = [b.author || '저자 미상', shortCat(b.category)].filter(Boolean).join(' | ');
  const meta2 = [b.field, pagesNum ? `${pagesNum}쪽` : ''].filter(Boolean).join(' · ');
  /* 새로 등록한 책(또는 레벨이 비어 있던 책)만 레벨을 고를 수 있다 */
  const showLevelPick = !!(Store.state.custom || []).find(c => c.id === b.id) || !b.level;
  /* 시리즈 대표 책이면 표지·제목을 다시 눌러 시리즈 개별 책 목록을 펼친다 */
  const sHead = seriesHeadOf(b);
  const sMemberIds = isSeriesEntry(b) ? seriesMembers(b) : [];
  const canTapSeries = sMemberIds.length > 0;
  const seriesOpen = !!(canTapSeries && d.seriesOpen);
  const tapCls = canTapSeries ? ' series-tap' : '';

  box.hidden = false;
  box.innerHTML = `
    <div class="bug-title-row sd-head">
      <div class="bug-title"><span class="teal-sq">■</span> <b>읽은책 입력</b></div>
      <div class="sd-stats">책벌레기록 총 <b>${stats.total}회</b>${statTxt ? ` ${statTxt}` : ''}</div>
    </div>

    <div class="card sd-card bd-card">
      <div class="sd-video">
        <div class="sd-cover${tapCls}"${canTapSeries ? ' role="button" tabindex="0" aria-label="시리즈 개별 책 목록 보기"' : ''}>${coverImg(b)}</div>
        <div class="sd-info">
          <div class="sd-vtitle${tapCls}"${canTapSeries ? ' role="button" tabindex="0"' : ''}>${b.level ? `<span class="badge-level">${esc(b.level)}</span> ` : ''}<b>${esc(b.title)}</b></div>
          <div class="sd-meta">${esc(meta1)}</div>
          ${meta2 ? `<div class="sd-meta">${esc(meta2)}</div>` : ''}
        </div>
      </div>

      ${canTapSeries ? `<div class="bd-series-members" id="bdSeriesMembers"${seriesOpen ? '' : ' hidden'}>
        <div class="sm-head">시리즈 개별 책 <b>${sMemberIds.length}권</b></div>
        <div class="sm-list">${seriesMemberRowsHtml(sMemberIds)}</div>
      </div>` : ''}
      ${seriesLinkHtml(b, sHead, 'bdSeriesLink')}

      ${showLevelPick ? `
      <div class="sd-sec sd-stage-sec sd-level-sec" id="bdLevelSec">
        <span class="sd-label">레벨</span>
        <div class="sd-stage-row sd-level-row" id="bdLevelRow">${levelChipsHtml(b.level, isKoBook(b))}</div>
        <p class="sd-hint" id="bdLevelHint">${bdLevelHintHtml(b.level)}</p>
      </div>` : ''}

      <div class="sd-sec bd-page-sec">
        <div class="bd-page-row">
          <span class="sd-label bd-total" id="bdTotalPages">${bdTotalLabelHtml(pagesNum)}</span>
          <div class="min-field bd-page"><input type="number" id="bdStartPage" inputmode="numeric" min="1" max="9999" step="1" value="${d.start === '' || d.start == null ? '' : d.start}" placeholder="1"><span class="unit">쪽</span></div>
          <span class="bd-tilde">~</span>
          <div class="min-field bd-page"><input type="number" id="bdEndPage" inputmode="numeric" min="1" max="9999" step="1" value="${d.end == null ? '' : d.end}" placeholder="끝"><span class="unit">쪽</span></div>
        </div>
        ${pageHint ? `<p class="sd-hint">${esc(pageHint)}</p>` : ''}
      </div>

      <div class="sd-sec sd-date-sec">
        <span class="sd-label">읽은날짜</span>
        <input type="date" id="bdDate" class="input small sd-date" value="${d.date}" max="2099-12-31">
        <span class="sd-dow" id="bdDow">${dowTxt(d.date)}</span>
        <button type="button" class="sd-today" id="btnBdToday" aria-pressed="false">오늘</button>
      </div>

      <div class="bd-actions">
        <button type="button" class="btn bd-btn" id="btnBdCancel">취소</button>
        <button type="button" class="btn bd-btn bd-read" id="btnBdRead">1권 다 읽음</button>
        <button type="button" class="btn bd-btn bd-reading" id="btnBdReading">읽는 중</button>
      </div>
      ${isCustomBook(b) ? `<div class="bd-custom-actions" id="bdCustomActions">
        <span class="bd-custom-tag">직접 등록한 책</span>
        <button type="button" class="btn small" id="bdCustomEdit">정보 수정</button>
        <button type="button" class="btn small bd-custom-del" id="bdCustomDel">삭제</button>
      </div>` : ''}
    </div>`;

  wireBookDetail();
  syncBookDetailDateUI();
}

/* 읽은날짜 — 오늘 ↔ 어제 토긇 버튼 상태 맞추기 (흘려듣기와 같은 빨간 표시) */
/* 잠수네 방식 — 버튼에는 '누르면 바뀔 날짜'를 보여 준다: 오늘이면 '어제', 어제·다른 날짜면 '오늘'.
   어제가 선택된 동안만 날짜·요일·버튼을 빨간 .yday 로 표시한다 (2027-01-01 해림 님 확정) */
function syncBookDetailDateUI() {
  const d = ui.bookDetail;
  if (!d) return;
  const isToday = d.date === todayStr();
  const isYday = d.date === yesterdayStr();
  const dateEl = $('#bdDate');
  if (dateEl && dateEl.value !== d.date) dateEl.value = d.date;
  const sec = $('#bugBookDetail .sd-date-sec');
  if (sec) sec.classList.toggle('yday', isYday);
  const dow = $('#bdDow');
  if (dow) dow.textContent = dowTxt(d.date);
  const btn = $('#btnBdToday');
  if (btn) {
    btn.textContent = isToday ? '어제' : '오늘';
    btn.classList.toggle('yday', isYday);
    btn.setAttribute('aria-pressed', isYday ? 'true' : 'false');
    btn.title = isToday ? '누르면 어제 날짜로 바뀝니다' : '누르면 오늘로 돌아갑니다';
  }
}

function wireBookDetail() {
  const dateEl = $('#bdDate');
  if (dateEl) {
    dateEl.onchange = () => {
      if (!dateEl.value) return;
      ui.bookDetail.date = dateEl.value;
      ui.lastBugDate = ui.bookDetail.date;
      syncBookDetailDateUI();
    };
  }
  $('#btnBdToday') && ($('#btnBdToday').onclick = () => {
    const d = ui.bookDetail;
    if (!d) return;
    d.date = d.date === todayStr() ? yesterdayStr() : todayStr();
    ui.lastBugDate = d.date;
    syncBookDetailDateUI();
  });
  ['#bdStartPage', '#bdEndPage'].forEach(sel => {
    const el = $(sel);
    if (el) el.addEventListener('keydown', e => {
      if (e.key === 'Enter') { e.preventDefault(); saveBookRead(false); }
    });
  });
  const lvRow = $('#bdLevelRow');
  if (lvRow) lvRow.onclick = e => {
    const btn = e.target.closest && e.target.closest('button[data-level]');
    if (btn) setBookDetailLevel(btn.dataset.level || '');
  };
  $('#btnBdCancel') && ($('#btnBdCancel').onclick = () => closeBookPick());
  $('#btnBdRead') && ($('#btnBdRead').onclick = () => saveBookRead(false));
  $('#btnBdReading') && ($('#btnBdReading').onclick = () => saveBookReading());
  /* 시리즈 대표 책: 표지·제목을 다시 누르면 시리즈 개별 책 목록을 펼친다 (2026-12-21) */
  const seriesTaps = $$('#bugBookDetail .series-tap');
  if (seriesTaps.length) {
    const openSeries = () => {
      const box2 = $('#bdSeriesMembers');
      if (!box2) return;
      if (box2.hidden) { box2.hidden = false; if (ui.bookDetail) ui.bookDetail.seriesOpen = true; }
      try { box2.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); } catch (e) { box2.scrollIntoView(); }
    };
    seriesTaps.forEach(el => {
      el.onclick = openSeries;
      el.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); openSeries(); } };
    });
  }
  $$('#bugBookDetail .sm-row').forEach(el => { el.onclick = () => window.openBookPick(el.dataset.mid); });
  const bsl = $('#bdSeriesLink');
  if (bsl) bsl.onclick = () => openBookInfo(bsl.dataset.head, { scrollSeries: true });
  /* 직접 등록한 책 — 정보 수정 / 삭제 (2027-01-02) */
  const bdCe = $('#bdCustomEdit'); if (bdCe) bdCe.onclick = () => openCustomEdit(ui.bookDetail && ui.bookDetail.bid, 'detail');
  const bdCd = $('#bdCustomDel'); if (bdCd) bdCd.onclick = () => deleteCustomBook(ui.bookDetail && ui.bookDetail.bid, 'detail');
}

/* 책 레벨 저장 — 새로 등록한 책은 Store.state.custom 에, 목록에 있는 책은 이 기기 기억(levelFix)에 남긴다 */
function applyBookLevel(b, level) {
  const next = level || '';
  const custom = (Store.state.custom || []).find(c => c.id === b.id);
  if (custom) {
    custom.level = next;
    custom.stage = next || '직접 등록';
  } else {
    Store.state.levelFix = Store.state.levelFix || {};
    if (next) Store.state.levelFix[b.id] = next;
    else delete Store.state.levelFix[b.id];
    b.level = next;
  }
  reindex();
  Store.save();
  return next;
}

/* ============================================================ 직접 등록한 책 정보 수정·삭제 (2027-01-02)
   요청: "내가 없는책은 등록할수있잖아 / 수정할수도 있게해줘" — Store.state.custom 의 책만
   제목·저자·출판사·잠수네 단계·쪽수·ISBN 을 고치거나 삭제한다.
   책 ID 는 그대로 두므로 그동안 남긴 읽음·집중듣기 기록은 수정 뒤에도 그대로 남는다. */
const CUSTOM_EDIT_LEVELS_EN = ['J0', 'J1', 'J2', 'J3', 'J4', 'J5', 'J6', 'J7', 'J8', 'J9', 'J10'];
const CUSTOM_EDIT_LEVELS_KO = ['JK1', 'JK2', 'JK3', 'JK4', 'JK5', 'JK6', 'JK7', 'JK8', 'JK9', 'JK10'];
const CUSTOM_EDIT = { id: '', from: 'info' };

function customLevelOptionsHtml(current) {
  const cur = current || '';
  const opt = l => `<option value="${l}"${cur === l ? ' selected' : ''}>${esc(formatLevel(l))}</option>`;
  const extra = cur && CUSTOM_EDIT_LEVELS_EN.indexOf(cur) < 0 && CUSTOM_EDIT_LEVELS_KO.indexOf(cur) < 0 ? opt(cur) : '';
  return `<option value=""${cur ? '' : ' selected'}>단계 없음</option>` +
    `<optgroup label="영어책">${CUSTOM_EDIT_LEVELS_EN.map(opt).join('')}</optgroup>` +
    `<optgroup label="한글책">${CUSTOM_EDIT_LEVELS_KO.map(opt).join('')}</optgroup>` +
    (extra ? `<optgroup label="기타">${extra}</optgroup>` : '');
}

/* 정보 수정 시트 — from: 'info'(도서 정보 시트에서 열었음) | 'detail'(책벌레 읽은책 입력 카드에서 열었음) */
window.openCustomEdit = function(id, from) {
  const c = (Store.state.custom || []).find(x => x && x.id === id);
  if (!c) return;
  CUSTOM_EDIT.id = id; CUSTOM_EDIT.from = from || 'info';
  const pagesNum = bookPagesNum(c);
  $('#sheet').innerHTML = `
    <div class="ce-head">
      <div class="ce-cover">${infoCover(c)}</div>
      <div class="ce-headinfo">
        <div class="ce-title">책 정보 수정</div>
        <div class="ce-sub">직접 등록한 책 · 고쳐도 그동안 남긴 읽은 기록은 그대로 남아요</div>
      </div>
    </div>
    <div class="ce-form" id="ceForm">
      <div class="ce-field"><label class="ce-k" for="ceTitle">제목</label>
        <input class="input" id="ceTitle" type="text" value="${esc(c.title || '')}" placeholder="책 제목" autocomplete="off"></div>
      <div class="ce-field"><label class="ce-k" for="ceAuthor">저자</label>
        <input class="input" id="ceAuthor" type="text" value="${esc(c.author || '')}" placeholder="저자" autocomplete="off"></div>
      <div class="ce-field"><label class="ce-k" for="cePublisher">출판사</label>
        <input class="input" id="cePublisher" type="text" value="${esc(c.publisher || '')}" placeholder="출판사" autocomplete="off"></div>
      <div class="ce-field"><label class="ce-k" for="ceLevel">잠수네 단계</label>
        <select class="input select" id="ceLevel">${customLevelOptionsHtml(c.level || '')}</select></div>
      <div class="ce-field"><label class="ce-k" for="cePages">쪽수</label>
        <input class="input" id="cePages" type="number" inputmode="numeric" min="1" max="9999" step="1" value="${pagesNum || ''}" placeholder="쪽수"></div>
      <div class="ce-field"><label class="ce-k" for="ceIsbn">ISBN</label>
        <input class="input" id="ceIsbn" type="text" inputmode="numeric" value="${esc(c.isbn13 || '')}" placeholder="ISBN 13자리" autocomplete="off"></div>
      <div class="ce-actions">
        <button type="button" class="btn" id="ceCancel">취소</button>
        <button type="button" class="btn primary" id="ceSave">저장</button>
      </div>
    </div>`;
  $('#modal').hidden = false;
  const sheetEl = $('#sheet'); if (sheetEl) sheetEl.scrollTop = 0;
  $('#ceCancel').onclick = closeCustomEdit;
  $('#ceSave').onclick = () => saveCustomEdit();
  const formEl = $('#ceForm');
  if (formEl) formEl.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); saveCustomEdit(); } });
};

function closeCustomEdit() {
  hideSheetOnly();
  /* 도서 정보 시트에서 열었으면 그 시트로 돌아간다 */
  if (CUSTOM_EDIT.from === 'info' && CUSTOM_EDIT.id) {
    const c = (Store.state.custom || []).find(x => x && x.id === CUSTOM_EDIT.id);
    if (c) openBookInfo(CUSTOM_EDIT.id);
  }
}

/* 수정 저장 — custom 항목을 고치고 캐시·인덱스·화면을 다시 그린다 (ID 유지) */
function saveCustomEdit() {
  const id = CUSTOM_EDIT.id;
  const c = (Store.state.custom || []).find(x => x && x.id === id);
  if (!c) return;
  const title = (($('#ceTitle') || {}).value || '').trim();
  if (!title) { toast('제목을 적어 주세요'); try { $('#ceTitle').focus(); } catch (e) {} return; }
  const author = (($('#ceAuthor') || {}).value || '').trim();
  const publisher = (($('#cePublisher') || {}).value || '').trim();
  const level = ($('#ceLevel') || {}).value || '';
  const pagesRaw = (($('#cePages') || {}).value || '').trim();
  const pagesNum = parseInt(pagesRaw, 10);
  const pages = (!isNaN(pagesNum) && pagesNum > 0 && pagesNum <= 9999) ? pagesNum : '';
  const isbnRaw = (($('#ceIsbn') || {}).value || '').trim();
  const isbnOk = isbn13Of(isbnRaw);
  const isbn = isbnOk || isbnRaw.replace(/[^0-9Xx]/g, '').toUpperCase();

  c.title = title;
  c.author = author;
  c.publisher = publisher;
  c.pages = pages;
  c.isbn13 = isbn;
  c.level = level;
  c.stage = level || '직접 등록';
  /* 단계를 반대 언어(영어 J ↔ 한글 JK)로 바꿔 고르면 책 분류도 그 언어로 옷을 갈아입힌다 */
  if (/^JK/.test(level)) c.category = '새 한글책';
  else if (/^J\d+$/.test(level)) c.category = '새 영어책';
  /* 쪽수를 직접 적었으니 이 책 ID 에 예전에 기억해 둔 전체 쪽수는 지운다 */
  if (Store.state.bookPages && Object.prototype.hasOwnProperty.call(Store.state.bookPages, id)) delete Store.state.bookPages[id];

  invalidateBookCaches();
  reindex();
  Store.save();

  const from = CUSTOM_EDIT.from;
  hideSheetOnly();
  updateBookshelfCounts();
  if (ui.view === 'library') renderLibrary(true);
  else if (ui.view === 'stats') renderStats();
  if (from === 'detail' || ui.view === 'scan') {
    /* 책벌레 입력 카드가 열려 있으면 그 카드를 다시 그린다 */
    if (ui.view === 'scan') renderBug();
  }
  if (from === 'info') openBookInfo(id);

  if (isbnRaw && !isbnOk) toast('ISBN은 13자리(또는 10자리) 숫자예요 — 적은 값 그대로 저장했어요', 3000);
  else {
    const other = isbn && (Store.state.custom || []).find(x => x && x.id !== id && x.isbn13 === isbn);
    const dbHit = isbn && byIsbn.get(isbn);
    if (other) toast(`저장했어요 · 같은 ISBN의 책이 이미 있어요 (${other.title})`, 3200);
    else if (dbHit) toast(`저장했어요 · 이 ISBN은 목록에 있는 '${dbHit.title}' 책이에요`, 3400);
    else toast('책 정보를 수정했어요');
  }
}

/* 삭제 — 확인 뒤 custom 에서 빼고, 이 책 ID 로 남은 기록(읽음·읽는 중·집중듣기·보유·쪽수·학습노트)도 함께 정리한다 */
window.deleteCustomBook = function(id, from) {
  const c = (Store.state.custom || []).find(x => x && x.id === id);
  if (!c) return;
  const title = c.title || '이 책';
  const nReads = (Store.state.reads || []).filter(r => r && r.bid === id).length;
  const nReading = (Store.state.reading || []).filter(r => r && r.bid === id).length;
  const nListen = (Store.state.listening || []).filter(r => r && r.bid === id).length;
  const extra = [
    nReads ? `읽은 기록 ${nReads}건` : '',
    nReading ? '읽는 중 기록' : '',
    nListen ? `집중듣기 기록 ${nListen}건` : ''
  ].filter(Boolean);
  const msg = `'${title}'을(를) 직접 등록한 책에서 삭제할까요?` +
    (extra.length ? `\n이 책에 남긴 ${extra.join(' · ')}도 함께 지워지고 되돌릴 수 없어요.` : '\n되돌릴 수 없어요.');
  if (!window.confirm(msg)) return;

  Store.state.custom = (Store.state.custom || []).filter(x => !(x && x.id === id));
  Store.state.reads = (Store.state.reads || []).filter(r => !(r && r.bid === id));
  Store.state.reading = (Store.state.reading || []).filter(r => !(r && r.bid === id));
  Store.state.listening = (Store.state.listening || []).filter(r => !(r && r.bid === id));
  Store.state.owned = (Store.state.owned || []).filter(r => !(r && r.bid === id));
  if (Store.state.bookPages && Object.prototype.hasOwnProperty.call(Store.state.bookPages, id)) delete Store.state.bookPages[id];
  for (const n of (Store.state.notes || [])) {
    const list = n && n.items && n.items.listen && Array.isArray(n.items.listen.books) ? n.items.listen.books : null;
    if (list) n.items.listen.books = list.filter(bk => !(bk && bk.id === id));
  }
  if (ui.bookDetail && ui.bookDetail.bid === id) ui.bookDetail = null;

  invalidateBookCaches();
  reindex();
  Store.save();
  closeDetail();
  updateBookshelfCounts();
  if (ui.view === 'library') renderLibrary(true);
  else if (ui.view === 'stats') renderStats();
  if (ui.view === 'scan') renderBug();
  toast(`'${title}'을(를) 삭제했어요`);
};

/* 카드 제목 옆 레벨 배지 — 카드를 다시 그리지 않고 그 자리에서만 바꾼다 */
function syncBookDetailTitleLevel(b) {
  const titleEl = $('#bugBookDetail .sd-vtitle');
  if (!titleEl) return;
  const badge = titleEl.querySelector('.badge-level');
  const lv = (b && b.level) || '';
  if (lv) {
    if (badge) badge.textContent = lv;
    else {
      const el = document.createElement('span');
      el.className = 'badge-level';
      el.textContent = lv;
      titleEl.insertBefore(el, titleEl.firstChild);
      titleEl.insertBefore(document.createTextNode(' '), el.nextSibling);
    }
  } else if (badge) {
    const sib = badge.nextSibling;
    badge.remove();
    if (sib && sib.nodeType === 3 && !sib.textContent.trim()) sib.remove();
  }
}

/* 읽은책 입력 카드에서 레벨 칩을 누를 때 — 쪽수·날짜·메모 입력값은 그대로 두고 칩·배지·안내문만 바꾼다 */
function setBookDetailLevel(level) {
  const d = ui.bookDetail;
  if (!d) return;
  const b = bookOf(d.bid);
  if (!b) return;
  const next = applyBookLevel(b, level);

  const row = $('#bdLevelRow');
  if (row) $$('button[data-level]', row).forEach(x => x.classList.toggle('on', (x.dataset.level || '') === next));
  syncBookDetailTitleLevel(b);
  const hint = $('#bdLevelHint');
  if (hint) hint.innerHTML = bdLevelHintHtml(next);
  toast(next ? `레벨 ${next}로 저장했어요` : '레벨 없음으로 저장했어요');
}

function bdPageValues() {
  const s = parseInt(($('#bdStartPage') || {}).value, 10);
  const e = parseInt(($('#bdEndPage') || {}).value, 10);
  return {
    start: isNaN(s) || s < 1 ? 0 : s,
    end: isNaN(e) || e < 1 ? 0 : e
  };
}
function bdPagesTxt(start, end) {
  if (!start && !end) return '';
  if (start && end && end !== start) return `${start}~${end}`;
  return String(end || start);
}

window.closeBookPick = function() {
  ui.bookDetail = null;
  renderBugBookTab();
  try { window.scrollTo({ top: 0, behavior: 'smooth' }); } catch (e) {}
};

/* 1권 다 읽음 */
window.saveBookRead = function() {
  const d = ui.bookDetail;
  if (!d) return;
  const b = bookOf(d.bid);
  if (!b) return;
  const { start, end } = bdPageValues();
  if (start && end && end < start) {
    toast('끝 쪽수가 시작 쪽수보다 작아요');
    return;
  }
  /* <읽는 중>에서 이어 읽던 책이면, 그 상자에 적혀 있던 시작 쪽부터 이번 끝 쪽까지를 한 번에 기록한다 */
  let recStart = start;
  if (d.resumeId) {
    const item = (Store.state.reading || []).find(r => r.id === d.resumeId && r.who === ui.bugWho);
    const s0 = item ? (parseInt(item.start, 10) || 0) : 0;
    if (s0 > 0 && start > 0 && s0 < start) recStart = s0;
  }
  /* 1쪽부터 끝까지 다 읽었다고 적었는데 전체 쪽수를 아직 모르면, 이 값을 기억해 두었다가 다음부터 자동으로 채운다 */
  if (recStart === 1 && end > 0 && !bookPagesNum(b)) rememberBookPages(b.id, end);
  const date = d.date || todayStr();
  const pages = bdPagesTxt(recStart, end);
  const res = addRead(d.bid, ui.bugWho, date, {
    rating: d.rate || 0,
    startPage: recStart || '',
    endPage: end || '',
    pages
  });
  /* <읽는 중>에 있던 책을 다 읽었으면 그 상자에서 내린다 */
  Store.state.reading = Store.state.reading || [];
  const beforeLen = Store.state.reading.length;
  Store.state.reading = Store.state.reading.filter(r => !(r.bid === d.bid && r.who === ui.bugWho));
  if (Store.state.reading.length !== beforeLen) Store.save();
  reindex();
  ui.bookDetail = null;
  renderBugBookTab();
  updateBookshelfCounts();

  const who = whoName(ui.bugWho);
  const dateTxt = date === todayStr() ? '오늘' : (date === yesterdayStr() ? '어제' : fmtKDate(date));
  const bits = [who, dateTxt];
  if (pages) bits.push(`${pages}쪽`);
  const head = res.dup ? '이미 기록이 있어요' : (res.converted ? '읽음 표시에 날짜를 넣었어요' : '1권 다 읽음');
  toast(`📚 ${head} · ${bits.join(' · ')}`, 3200);
  try { window.scrollTo({ top: 0, behavior: 'smooth' }); } catch (e) {}
};

/* 읽는 중 — 쪽수를 넣어 <읽는 중> 상자에 올린다 (같은 책이면 마지막 쪽으로 갱신) */
window.saveBookReading = function() {
  const d = ui.bookDetail;
  if (!d) return;
  const b = bookOf(d.bid);
  if (!b) return;
  const { start, end } = bdPageValues();
  if (start && end && end < start) {
    toast('끝 쪽수가 시작 쪽수보다 작아요');
    return;
  }
  if (!end) {
    toast('몇 쪽까지 읽었는지 적어 주세요');
    const el = $('#bdEndPage');
    if (el) { try { el.focus(); el.select(); } catch (e) {} }
    return;
  }
  const pages = bdPagesTxt(start, end);
  const date = d.date || todayStr();
  ui.bookDetail = null;
  addReadingBook(d.bid, ui.bugWho, pages, { start: start || '', end: end || '', date });
  try { window.scrollTo({ top: 0, behavior: 'smooth' }); } catch (e) {}
};

/* '🍃 위클리 수록' 판정 — 카테고리·등장 목록에 '위클리'가 있거나,
   같은 제목·ISBN 의 위클리 책이 목록에 있으면 위클리 책으로 본다. */
let _wkTitleKeys = null, _wkIsbnSet = null;
function weeklyTitleKey(t) {
  return String(t || '').toLowerCase()
    .replace(/\([^)]*\)|\[[^\]]*\]/g, '')
    .replace(/[\s·,.;:!?'"“”‘’~#\-–—]/g, '');
}
function weeklyCatalogIndex() {
  if (_wkTitleKeys) return;
  _wkTitleKeys = new Set();
  _wkIsbnSet = new Set();
  for (const b of BOOKS) {
    if (!bookCats(b).some(c => String(c).indexOf('위클리') >= 0)) continue;
    const k = weeklyTitleKey(b.title);
    if (k) _wkTitleKeys.add(k);
    if (b.isbn13) _wkIsbnSet.add(String(b.isbn13));
    if (b.isbn) _wkIsbnSet.add(String(b.isbn));
  }
}
function isWeeklyBook(b) {
  if (!b) return false;
  if (bookCats(b).some(c => String(c).indexOf('위클리') >= 0)) return true;
  weeklyCatalogIndex();
  if (b.isbn13 && _wkIsbnSet.has(String(b.isbn13))) return true;
  if (b.isbn && _wkIsbnSet.has(String(b.isbn))) return true;
  const k = weeklyTitleKey(b.title);
  return !!(k && _wkTitleKeys.has(k));
}
/* 위클리 수록 도서 표시 — 나뭇잎 한 장 (아니면 빈 문자열) */
function weeklyLeafHtml(b) {
  if (!isWeeklyBook(b)) return '';
  return `<span class="wk-leaf" title="위클리 수록 도서" aria-label="위클리 수록 도서"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z"/><path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12"/></svg></span>`;
}

/* ---------- 책벌레 검색 결과 목록 (책을 누르면 읽은책 입력 카드) ---------- */
/* 검색 결과가 10건을 넘으면 '더 보기'로 펼친다 — 시리즈 이름으로 검색했을 때 개별 권을 끝까지 고를 수 있게 (2026-12-19) */
let bugSearchMore = false;
let bugSearchMoreKey = '';
function renderBookSearchResults(opts) {
  const input = $('#bugSearchInput');
  const resBox = $('#bugSearchResults');
  if (!input || !resBox) return;
  const rawQ = input.value.trim();
  const q = rawQ.toLowerCase();
  if (!q) { onlineSearch.pending = null; resBox.innerHTML = ''; resBox.hidden = true; return; }

  /* 검색어를 공백으로 나눠 단어 순서와 상관없이 모든 단어가 든 책을 찾는다 (2026-12-22) —
     '가방 들어주는 아이' ↔ '가방 들어 주는 아이', '마법 천자문' 같은 검색 */
  const tokens = queryTokens(rawQ);
  const matchInTab = (eng) => allBooks().filter(b => {
    const isKo = (b.category && (b.category.includes('위클리') || b.category.includes('학년 베스트') || b.category === '새 한글책' || b.category === '한글책')) ||
                 (b.level && b.level.startsWith('JK'));
    if (eng ? isKo : !isKo) return false;
    return hasAllTokens([b.title, b.author, b.titleEn, b.koTitle].concat(bookIsbnTokens(b)), tokens);
  });

  let isEng = ui.bugTab === 'english';
  let localFound = matchInTab(isEng);
  /* 지금 탭에 0건인데 반대 언어 탭에 있으면 그 탭으로 한 번만 옮겨 준다 (2027-01-01) —
     한글책 탭에서 영어책을, 영어책 탭에서 한글책을 검색한 경우. 검색어·포커스는 그대로 둔다. */
  if (opts && opts.autoSwitch && localFound.length === 0) {
    const otherFound = matchInTab(!isEng);
    if (otherFound.length > 0) {
      const hadFocus = document.activeElement === input;
      ui.bugTab = isEng ? 'korean' : 'english';
      ui.bookDetail = null;
      ui.histEdit = null;
      saveUiMemory();
      toast(ui.bugTab === 'english' ? '영어책 탭으로 전환했어요' : '한글책 탭으로 전환했어요');
      renderBug();
      if (hadFocus) {
        try {
          const inp = $('#bugSearchInput');
          if (inp) { inp.focus({ preventScroll: true }); const n = inp.value.length; inp.setSelectionRange(n, n); }
        } catch (e) {}
      }
      return;
    }
  }

  const moreKey = (isEng ? 'en|' : 'ko|') + rawQ;
  if (moreKey !== bugSearchMoreKey) { bugSearchMoreKey = moreKey; bugSearchMore = false; }
  /* 2027-01-02: 책벌레 검색 결과에서는 시리즈 대표 카드(isSeriesEntry)를 빼고 실제 낱권 도서만 보여 준다.
     (책나무 검색은 시리즈 대표를 맨 위에 두는 규칙 그대로) */
  const localMatch = localFound.filter(b => !isSeriesEntry(b));
  const hits = bugSearchMore ? localMatch : localMatch.slice(0, 10);
  const moreN = localMatch.length - hits.length;

  const customBoxHtml = `
    <div class="bug-custom-add-box" style="padding:10px;background:#faf7f1;border-top:1px solid #f2ede3">
      <div style="font-size:12px;color:#52525b;margin-bottom:6px">
        ${hits.length === 0 ? '목록에 없는 책이에요. 바로 새 책으로 등록할까요?' : '찾는 책이 목록에 없다면 바로 새 책으로 등록하세요:'}
      </div>
      <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
        <select id="quickCustomLevel" class="select" style="flex:1;min-width:100px;font-size:12px;padding:6px">
          ${levelOptionsHtml(!isEng)}
        </select>
        <div style="display:flex;gap:4px;flex-wrap:wrap">
          <button class="btn small primary" id="btnQuickCreateBook" style="background:#52525b;border-color:#52525b">
            + '${esc(rawQ)}' 새 책으로 등록
          </button>
        </div>
      </div>
    </div>
  `;

  resBox.hidden = false;
  resBox.innerHTML = hits.map(b => {
    const leaf = weeklyLeafHtml(b);
    return `
    <button type="button" class="bug-res-item book-pick-item" data-bid="${esc(b.id)}" onclick="openBookPick('${esc(b.id)}')">
      <span class="bug-res-cov">${coverImg(b)}</span>
      <span class="bug-res-info">
        <span class="bug-res-title${leaf ? ' has-leaf' : ''}"><span class="rt-ttl">${b.level ? `<span class="badge-level">${esc(b.level)}</span> ` : ''}${esc(b.title)}</span>${leaf}</span>
        <span class="bug-res-sub">${esc(b.author || '')} | ${esc(b.category || '')}</span>
      </span>
      <span class="vp-chev" aria-hidden="true">›</span>
    </button>`;
  }).join('')
    + (moreN > 0 ? `<button type="button" class="bug-res-more" id="btnBugSearchMore">더 보기 (${moreN}권 더)</button>` : '')
    + '<div class="bug-online-sec" id="bugOnlineSec" hidden></div>'
    + customBoxHtml;

  const btnCreate = document.getElementById('btnQuickCreateBook');
  if (btnCreate) btnCreate.onclick = () => quickCreateAndRead(rawQ, isEng);
  const btnMore = document.getElementById('btnBugSearchMore');
  if (btnMore) btnMore.onclick = () => { bugSearchMore = true; renderBookSearchResults(); };

  /* 잠수네 목록에 없는 책은 온라인(카카오 · Google Books · Open Library)에서도 찾아본다 */
  scheduleOnlineSearch(rawQ, isEng, 'bugOnlineSec', 'book', localFound);
}

/* ============================================================
   🌐 온라인 도서 검색 — 카카오 책 검색 · Google Books · Open Library
   ------------------------------------------------------------
   · 검색어가 2글자 이상이면 350ms 디바운스로 외부 API를 함께 부른다.
   · 새 검색이 시작되면 진행 중이던 요청은 AbortController로 취소한다.
   · 카카오 REST API 키는 설정 탭에서 넣고 이 기기(localStorage)에만 저장한다.
   ============================================================ */
const ONLINE_DEBOUNCE_MS = 350;
const ONLINE_CACHE_MS = 5 * 60 * 1000;
const ONLINE_MAX_ITEMS = 12;
/* 출처(카카오·Google Books·Open Library) 하나가 느려도 나머지 결과가 먼저 뜨도록
   출처 요청마다 거는 상한. 4초가 지나면 그 출처만 포기하고 결과를 그린다. */
const ONLINE_SOURCE_TIMEOUT_MS = 4000;

/* 출처 하나에만 거는 상한 시계.
   · 부모(새 검색·취소)가 끊기면 함께 끊긴다 → 위로 AbortError를 던져 검색 전체를 취소한다.
   · 시간이 다 되어 끊기면 isTimeout()이 true → 그 출처만 실패로 두고 나머지를 그린다. */
function sourceTimeoutSignal(parentSig, ms) {
  const ctrl = new AbortController();
  let timedOut = false;
  const abort = () => { try { ctrl.abort(); } catch (e) {} };
  if (parentSig) {
    if (parentSig.aborted) abort();
    else parentSig.addEventListener('abort', abort, { once: true });
  }
  const timer = setTimeout(() => { timedOut = true; abort(); }, ms || ONLINE_SOURCE_TIMEOUT_MS);
  return {
    signal: ctrl.signal,
    isTimeout: () => timedOut,
    clear: () => {
      clearTimeout(timer);
      if (parentSig) parentSig.removeEventListener('abort', abort);
    }
  };
}

const onlineSearch = {
  timer: null,
  ctrl: null,
  seq: 0,
  key: '',
  items: [],
  notes: [],
  loading: false,
  targetId: 'bugOnlineSec',
  mode: 'book',
  localKeys: { isbn: new Set(), title: new Set() },
  cache: new Map(),          // key → { items, notes, at }
  shown: [],
  lastPick: null,
  pending: null              // 온라인 결과 '새 책 등록' 확인 카드 { it, mode, isEng, targetId } (2027-01-02)
};

const kakaoKeyOf = () => String((Store.getSettings() || {}).kakaoKey || '').trim();
const hasKakaoKey = () => !!kakaoKeyOf();

/* ISBN-10 → 13자리로 바꾸고, 13자리는 검증해 돌려준다 (아니면 '') */
function isbn13Of(v) {
  const s = String(v == null ? '' : v).replace(/[^0-9Xx]/g, '').toUpperCase();
  if (s.length === 13) return /^(978|979)\d{10}$/.test(s) ? s : '';
  if (s.length === 10) {
    const core = '978' + s.slice(0, 9);
    let sum = 0;
    for (let i = 0; i < 12; i++) sum += parseInt(core[i], 10) * (i % 2 ? 3 : 1);
    return core + String((10 - (sum % 10)) % 10);
  }
  return '';
}

/* API가 준 제목에서 <b> 강조 태그·HTML 엔티티를 걷어낸다 */
function decodeEntities(s) {
  const t = String(s == null ? '' : s);
  if (!/[&<]/.test(t)) return t;
  const el = document.createElement('textarea');
  el.innerHTML = t;
  return el.value;
}
function cleanApiText(s) {
  return decodeEntities(String(s == null ? '' : s).replace(/<[^>]*>/g, '')).replace(/\s+/g, ' ').trim();
}
function httpsCover(u) {
  if (!u) return null;
  return String(u).replace(/^http:\/\//i, 'https://');
}

/* ---------- 카카오 책 검색 ---------- */
async function searchKakaoBooks(q, signal) {
  const key = kakaoKeyOf();
  if (!key) return [];
  const r = await fetch(`https://dapi.kakao.com/v3/search/book?query=${encodeURIComponent(q)}&size=8`,
    { headers: { Authorization: 'KakaoAK ' + key }, signal });
  if (!r.ok) { const e = new Error('카카오 HTTP ' + r.status); e.status = r.status; throw e; }
  const j = await r.json();
  return (j.documents || []).map(d => {
    /* kakao 의 isbn 은 'ISBN-10 ISBN-13' 처럼 공백으로 구분되어 온다 → 13자리 우선 */
    const isbn13 = String(d.isbn || '').split(/\s+/).map(isbn13Of).find(Boolean) || '';
    return {
      source: '카카오',
      title: cleanApiText(d.title),
      author: (d.authors || []).map(cleanApiText).filter(Boolean).join(', '),
      publisher: cleanApiText(d.publisher),
      pages: 0,                     // 카카오는 쪽수를 주지 않는다 → 고를 때 ISBN으로 보강
      isbn13,
      cover: httpsCover(d.thumbnail),
      url: d.url || ''
    };
  }).filter(it => it.title);
}

/* ---------- Google Books ---------- */
function googleVolumeToItem(v) {
  const ids = (v.industryIdentifiers || []).map(x => ({
    type: x.type, id: String(x.identifier || '').replace(/[^0-9Xx]/g, '')
  }));
  let isbn13 = (ids.find(x => x.type === 'ISBN_13') || {}).id || '';
  if (!isbn13) {
    const ten = (ids.find(x => x.type === 'ISBN_10') || {}).id;
    if (ten) isbn13 = isbn13Of(ten);
  }
  const title = cleanApiText(v.title);
  const sub = cleanApiText(v.subtitle);
  const links = v.imageLinks || {};
  return {
    source: 'Google Books',
    title: sub && !title.includes(sub) ? `${title} - ${sub}` : title,
    author: (v.authors || []).map(cleanApiText).filter(Boolean).join(', '),
    publisher: cleanApiText(v.publisher),
    pages: parseInt(v.pageCount, 10) || 0,
    isbn13,
    cover: httpsCover(links.thumbnail || links.smallThumbnail),
    url: (v.infoLink || '')
  };
}

async function searchGoogleBooks(q, lang, signal) {
  const url = new URL('https://www.googleapis.com/books/v1/volumes');
  url.searchParams.set('q', q);
  url.searchParams.set('maxResults', '8');
  if (lang) url.searchParams.set('langRestrict', lang);
  const r = await fetch(url.toString(), { signal });
  if (!r.ok) {
    const e = new Error('Google Books HTTP ' + r.status);
    e.status = r.status;
    throw e;
  }
  const j = await r.json();
  return (j.items || []).map(x => googleVolumeToItem(x.volumeInfo || {})).filter(it => it.title);
}

/* 일일 쿼터(429)로 막혔을 때 쓰는 예비 경로 — 책 정보는 같고 쪽수는 없다.
   제목(intitle:)으로 물어야 한글 검색어에서 엉뚱한 책이 섞이지 않는다. */
async function searchGoogleFeed(q, signal) {
  const run = async (query) => {
    const url = `https://books.google.com/books/feeds/volumes?q=${encodeURIComponent(query)}&alt=json&max-results=8`;
    const r = await fetch(url, { signal });
    if (!r.ok) throw new Error('Google feed HTTP ' + r.status);
    const j = await r.json();
    const entries = (j && j.feed && j.feed.entry) || [];
    return entries.map(e => {
      const ids = (e['dc$identifier'] || []).map(x => String((x && x.$t) || ''));
      const isbn13 = ids.filter(x => /^ISBN:/.test(x)).map(x => isbn13Of(x.replace(/^ISBN:/, ''))).find(Boolean) || '';
      const volId = ids.find(x => !/^ISBN:/.test(x)) || '';
      const thumb = (e.link || []).find(l => /books\/2008\/thumbnail/.test(l.rel || ''));
      /* Google 표지는 미리보기가 없는 책이면 회색 'image not available' 그림을 주므로,
         ISBN이 있으면 Open Library 표지를 먼저 쓰고 안 될 때만 Google 표지로 넘어간다. */
      const gcover = httpsCover(thumb && thumb.href)
        || (volId ? `https://books.google.com/books/content?id=${volId}&printsec=frontcover&img=1&zoom=1` : null);
      const cover = isbn13 ? null : gcover;
      return {
        source: 'Google Books',
        title: cleanApiText(((e['dc$title'] || [])[0] || {}).$t || ((e.title || {})[0] || {}).$t),
        author: (e['dc$creator'] || []).map(x => cleanApiText(x && x.$t)).filter(Boolean).join(', '),
        publisher: cleanApiText(((e['dc$publisher'] || [])[0] || {}).$t),
        pages: 0,
        isbn13,
        cover,
        url: ''
      };
    }).filter(it => it.title);
  };
  let list = await run('intitle:' + q);
  if (!list.length) list = await run(q);
  return list;
}

/* ---------- Open Library ---------- */
async function searchOpenLibraryBooks(q, signal) {
  const url = 'https://openlibrary.org/search.json?q=' + encodeURIComponent(q)
    + '&limit=6&fields=title,author_name,publisher,number_of_pages_median,isbn,cover_i';
  const r = await fetch(url, { signal });
  if (!r.ok) throw new Error('Open Library HTTP ' + r.status);
  const j = await r.json();
  return (j.docs || []).map(d => {
    const isbn13 = (d.isbn || []).map(isbn13Of).find(Boolean) || '';
    return {
      source: 'Open Library',
      title: cleanApiText(d.title),
      author: (d.author_name || []).slice(0, 3).map(cleanApiText).filter(Boolean).join(', '),
      publisher: cleanApiText((d.publisher || [])[0]),
      pages: parseInt(d.number_of_pages_median, 10) || 0,
      isbn13,
      cover: d.cover_i ? `https://covers.openlibrary.org/b/id/${d.cover_i}-M.jpg` : null,
      url: ''
    };
  }).filter(it => it.title);
}

/* 로컬 목록에 이미 있는 책은 온라인 결과에서 뺀다 (ISBN·제목 기준) */
function localKeysOf(books) {
  const isbn = new Set(), title = new Set();
  for (const b of books || []) {
    const code = isbn13Of(b.isbn13 || b.isbn);
    if (code) isbn.add(code);
    /* 2027-01-02: 보조 바코드(altIsbns)로 들어온 온라인 결과도 이미 목록에 있는 책으로 본다 */
    if (Array.isArray(b.altIsbns)) for (const a of b.altIsbns) { const ac = isbn13Of(a); if (ac) isbn.add(ac); }
    const k = normTitle(b.title);
    if (k) title.add(k);
  }
  return { isbn, title };
}

/* 제목이 검색어와 가까운 책을 각 출처 안에서 먼저 보여 준다 */
function rankOnlineItems(list, q) {
  const nq = normTitle(q);
  if (!nq) return list;
  const scoreOf = it => {
    const t = normTitle(it.title);
    if (!t) return 0;
    if (t === nq) return 100;
    if (t.startsWith(nq)) return 70;
    if (t.includes(nq)) return 50;
    return bigram(t, nq) * 40;
  };
  return list.map((it, i) => ({ it, i, s: scoreOf(it) }))
    .sort((a, b) => (b.s - a.s) || (a.i - b.i))
    .map(x => x.it);
}

/* 표지가 없는 결과는 ISBN으로 Open Library 표지를 빌려 본다 (없으면 화면에서 숨김) */
function withCoverFallback(it) {
  if (!it.cover) {
    const code = isbn13Of(it.isbn13);
    if (code) it.cover = `https://covers.openlibrary.org/b/isbn/${code}-M.jpg?default=false`;
  }
  return it;
}

function mergeOnlineItems(out, list, seen, localKeys, q) {
  for (const it of rankOnlineItems(list || [], q)) {
    const code = isbn13Of(it.isbn13);
    if (code && localKeys.isbn.has(code)) continue;
    const k = normTitle(it.title);
    if (k && localKeys.title.has(k)) continue;
    const dupKey = code ? 'i:' + code : 't:' + (k || it.title.toLowerCase());
    if (seen.has(dupKey)) continue;
    if (k && seen.has('t:' + k)) continue;
    seen.add(dupKey);
    if (k) seen.add('t:' + k);
    out.push(withCoverFallback(it));
    if (out.length >= ONLINE_MAX_ITEMS) return;
  }
}

/* 검색 예약 — 같은 검색어면 다시 부르지 않고 캐시/진행 상태를 그대로 그린다 */
function scheduleOnlineSearch(qRaw, isEng, targetId, mode, localBooks) {
  const st = onlineSearch;
  const q = String(qRaw == null ? '' : qRaw).trim();
  const key = [mode || 'book', q.toLowerCase(), isEng ? 'en' : 'ko'].join('|');
  st.targetId = targetId || 'bugOnlineSec';
  st.mode = mode || 'book';
  st.localKeys = localKeysOf(localBooks);
  /* 새 검색을 시작하면 떠 있던 확인 카드는 닫는다 (2027-01-02) */
  if (st.key !== key) st.pending = null;
  if (st.key === key) { renderOnlineSection(); return; }

  clearTimeout(st.timer);
  if (st.ctrl) { try { st.ctrl.abort(); } catch (e) {} st.ctrl = null; }
  st.key = key;
  st.seq++;
  st.items = [];
  st.notes = [];
  if (q.length < 2) { st.loading = false; renderOnlineSection(); return; }

  const cached = st.cache.get(key);
  if (cached && Date.now() - cached.at < ONLINE_CACHE_MS) {
    st.items = cached.items;
    st.notes = cached.notes.slice();
    st.loading = false;
    renderOnlineSection();
    return;
  }

  st.loading = true;
  renderOnlineSection();
  st.timer = setTimeout(() => { fetchOnlineInto(key, q, isEng); }, ONLINE_DEBOUNCE_MS);
}

async function fetchOnlineInto(key, q, isEng) {
  const st = onlineSearch;
  if (st.key !== key) return;
  if (st.ctrl) { try { st.ctrl.abort(); } catch (e) {} }
  const ctrl = new AbortController();
  st.ctrl = ctrl;
  const seq = st.seq;
  const sig = ctrl.signal;

  const kakaoTask = (async () => {
    if (!hasKakaoKey()) return { name: 'kakao', ok: false, off: true };
    const t = sourceTimeoutSignal(sig, ONLINE_SOURCE_TIMEOUT_MS);
    try { return { name: 'kakao', ok: true, items: await searchKakaoBooks(q, t.signal) }; }
    catch (e) {
      if (e.name === 'AbortError' && !t.isTimeout()) throw e;   /* 새 검색·취소만 위로 */
      return { name: 'kakao', ok: false, err: e, timedOut: t.isTimeout() };
    } finally { t.clear(); }
  })();

  const googleTask = (async () => {
    const t = sourceTimeoutSignal(sig, ONLINE_SOURCE_TIMEOUT_MS);
    try {
      let items;
      try {
        items = await searchGoogleBooks(q, isEng ? 'en' : 'ko', t.signal);
        /* 한글책 탭에서 한국어 제한 결과가 너무 적으면 제한 없이 한 번 더 */
        if (!isEng && items.length < 3) items = items.concat(await searchGoogleBooks(q, '', t.signal));
      } catch (e) {
        if (e.name === 'AbortError' && !t.isTimeout()) throw e;
        /* 429·일시 오류·4초 초과면 예비 경로(Google 피드)로 한 번만 더 */
        try { return { name: 'google', ok: true, items: await searchGoogleFeed(q, t.signal), fallback: true }; }
        catch (e2) {
          if (e2.name === 'AbortError' && !t.isTimeout()) throw e2;
          return { name: 'google', ok: false, err: e, timedOut: t.isTimeout() };
        }
      }
      return { name: 'google', ok: true, items };
    } finally { t.clear(); }
  })();

  const olTask = (async () => {
    const t = sourceTimeoutSignal(sig, ONLINE_SOURCE_TIMEOUT_MS);
    try { return { name: 'ol', ok: true, items: await searchOpenLibraryBooks(q, t.signal) }; }
    catch (e) {
      if (e.name === 'AbortError' && !t.isTimeout()) throw e;
      return { name: 'ol', ok: false, err: e, timedOut: t.isTimeout() };
    } finally { t.clear(); }
  })();

  let results;
  try {
    results = await Promise.all([kakaoTask, googleTask, olTask]);
  } catch (e) {
    return; /* 취소됨 */
  }
  if (seq !== st.seq || st.key !== key) return; /* 그 사이 새 검색이 시작됨 */

  const byName = {};
  for (const r of results) byName[r.name] = r;

  const items = [];
  const seen = new Set();
  const localKeys = st.localKeys;
  /* 카카오 키가 있으면 카카오 결과를 맨 위에 */
  if (byName.kakao && byName.kakao.ok) mergeOnlineItems(items, byName.kakao.items, seen, localKeys, q);
  if (byName.google && byName.google.ok) mergeOnlineItems(items, byName.google.items, seen, localKeys, q);
  if (byName.ol && byName.ol.ok) mergeOnlineItems(items, byName.ol.items, seen, localKeys, q);

  const notes = [];
  if (byName.kakao && byName.kakao.err) {
    const s = byName.kakao.err.status;
    notes.push(s === 401 || s === 403
      ? '카카오 키가 올바르지 않은 것 같아요. 설정 → 카카오 책 검색 API 키에서 확인해 주세요.'
      : '카카오 책 검색에 연결하지 못했어요. (' + (byName.kakao.err.message || '오류') + ')');
  }
  if (!hasKakaoKey()) {
    notes.push('한국 책을 더 많이 찾으려면 설정 → 카카오 책 검색 API 키를 등록하세요.');
  }
  if (byName.google && !byName.google.ok && !byName.google.timedOut) {
    notes.push('Google Books가 잠시 응답하지 않아 Open Library 결과만 보여요. 잠시 뒤 다시 검색해 보세요.');
  }
  /* 4초 안에 답하지 않은 출처는 이름을 밝혀 두고 나머지 결과를 그대로 보여 준다 */
  const srcName = { kakao: '카카오 책 검색', google: 'Google Books', ol: 'Open Library' };
  for (const r of results) {
    if (r && r.timedOut) notes.push(`${srcName[r.name] || r.name}가 4초 안에 응답하지 않아 나머지 결과만 보여 줘요.`);
  }

  st.items = items;
  st.notes = notes;
  st.loading = false;
  st.ctrl = null;
  if (items.length) st.cache.set(key, { items: items.slice(), notes: notes.slice(), at: Date.now() });
  renderOnlineSection();
}

/* 온라인 결과 표지가 없으면 제목 텍스트 표지로 바꾼다 */
window.onOnlineCoverError = function (img) {
  const t = img.getAttribute('data-title') || '';
  if (img.parentNode) img.parentNode.innerHTML = textCoverHtml({ title: t });
};
window.onResultCoverError = function (img) {
  const box = img.parentNode;
  const title = box ? (box.querySelector('.t') ? box.querySelector('.t').textContent : '') : '';
  const d = document.createElement('div');
  d.innerHTML = textCoverHtml({ title: title }, 'big');
  if (d.firstElementChild && img.parentNode) img.parentNode.replaceChild(d.firstElementChild, img);
};

function onlineItemHtml(it, idx) {
  const sub = [it.author, it.publisher, it.pages ? `${it.pages}쪽` : ''].filter(Boolean).map(esc).join(' · ');
  const cov = it.cover
    ? `<img src="${esc(it.cover)}" alt="" loading="lazy" data-title="${esc(it.title || '')}" onerror="onOnlineCoverError(this)">`
    : textCoverHtml({ title: it.title });
  return `<button type="button" class="bug-res-item online-item" data-idx="${idx}" onclick="pickOnlineResult(${idx})">
      <span class="bug-res-cov">${cov}</span>
      <span class="bug-res-info">
        <span class="bug-res-title">${esc(it.title)}</span>
        <span class="bug-res-sub">${sub || '정보 없음'}</span>
        <span class="bug-res-src">${esc(it.source)}</span>
      </span>
      <span class="vp-chev" aria-hidden="true">›</span>
    </button>`;
}

/* 지금 목록에 이미 있는 책(방금 외부에서 등록한 책 포함)은 온라인 목록에서 뺀다 */
function filterOnlineForLocal(items, localKeys) {
  const lk = localKeys || { isbn: new Set(), title: new Set() };
  return (items || []).filter(it => {
    const code = isbn13Of(it.isbn13);
    if (code && lk.isbn.has(code)) return false;
    const k = normTitle(it.title);
    if (k && lk.title.has(k)) return false;
    return true;
  });
}

function renderOnlineSection() {
  const st = onlineSearch;
  const box = document.getElementById(st.targetId || 'bugOnlineSec');
  /* 다른 탭의 온라인 칸은 비운다 — 화면에 남은 예전 결과를 눌러 엉뚱한 책이 열리지 않게 */
  const other = document.getElementById(st.targetId === 'libOnlineSec' ? 'bugOnlineSec' : 'libOnlineSec');
  if (other) { other.hidden = true; other.innerHTML = ''; }
  if (!box) return;
  const q = (st.key || '').split('|')[1] || '';
  st.shown = filterOnlineForLocal(st.items, st.localKeys);
  /* 2027-01-02: 새 책 등록 확인 카드가 떠 있는 동안에는 목록 대신 확인 카드를 그린다 */
  if (st.pending) {
    box.innerHTML = onlineConfirmHtml(st.pending);
    box.hidden = false;
    return;
  }
  if (!st.key || q.length < 2) {
    box.hidden = true;
    box.innerHTML = '';
    return;
  }
  const srcTags = ['카카오', 'Google Books', 'Open Library'].filter(s => s !== '카카오' || hasKakaoKey()).join(' · ');
  let html = `<div class="online-head"><span class="online-title">🌐 온라인 도서 검색</span><span class="online-src">${srcTags}</span></div>`;
  if (st.loading) {
    html += '<div class="online-loading"><span class="online-spin"></span>온라인에서 책 정보 찾는 중…</div>';
  } else if (!st.shown.length) {
    html += '<div class="online-empty">온라인에서 찾은 책이 없어요. 아래 <b>새 책으로 등록</b>으로 직접 넣을 수 있어요.</div>';
  } else {
    html += st.shown.map((it, i) => onlineItemHtml(it, i)).join('');
  }
  for (const n of st.notes || []) html += `<div class="online-note">${esc(n)}</div>`;
  box.innerHTML = html;
  box.hidden = false;
}

/* 외부 결과가 가리키는 책이 이미 목록(기본·직접 등록)에 있는지 */
function findExistingBookFor(it) {
  const code = isbn13Of(it.isbn13);
  if (code) {
    const b = byIsbn.get(code);
    if (b) return b;
    const c = (Store.state.custom || []).find(x => isbn13Of(x.isbn13) === code);
    if (c) return c;
  }
  const k = normTitle(it.title);
  if (!k) return null;
  const same = (byNorm.get(k) || [])[0];
  if (same) return same;
  return (Store.state.custom || []).find(x => normTitle(x.title) === k) || null;
}

/* 외부에서 찾은 책을 '직접 등록' 목록에 넣고 id를 돌려준다 — 사용자가 확인 카드에서 [등록]을 누를 때만 부른다 (2027-01-02) */
function addOnlineBookToStore(it, isEng, level) {
  const id = 'c' + Date.now().toString(36) + Math.random().toString(36).slice(2, 5);
  Store.state.custom = Store.state.custom || [];
  Store.state.custom.push({
    id,
    title: it.title,
    author: it.author || '',
    publisher: it.publisher || '',
    isbn13: isbn13Of(it.isbn13) || '',
    cover: it.cover || null,
    pages: it.pages || '',
    category: isEng ? '새 영어책' : '새 한글책',
    stage: level || '직접 등록',
    substage: '',
    level: level || '',
    onlineSource: it.source || '',
    initialRead: { eunwoo: false, jiu: false }
  });
  reindex();
  Store.save();
  return id;
}

/* ---------- 온라인에서 찾은 책 '새 책 등록' 확인 카드 (2027-01-02) ----------
   "내가 등록 안 누르면 등록 되면 안 되지" — 확인 카드에서 [등록]을 직접 누르기 전에는
   Store.state.custom 에 아무것도 저장하지 않는다. [취소]를 누르면 저장 없이 온라인 결과 목록으로 돌아간다. */
function onlineConfirmCoverHtml(it) {
  if (it && it.cover) return `<img src="${esc(it.cover)}" alt="" loading="lazy" data-title="${esc(it.title || '')}" onerror="onOnlineCoverError(this)">`;
  return textCoverHtml({ title: (it && it.title) || '' });
}
function onlineConfirmHtml(p) {
  const it = p.it || {};
  const code = isbn13Of(it.isbn13) || String(it.isbn13 || '').replace(/[^0-9Xx]/g, '');
  const meta = [it.author, it.publisher].filter(Boolean).map(esc).join(' · ');
  const extra = [code ? `ISBN ${code}` : '', it.pages ? `${it.pages}쪽` : ''].filter(Boolean).join(' · ');
  return `<div class="online-head"><span class="online-title">🌐 새 책으로 등록</span><span class="online-src">${esc(it.source || '온라인')}</span></div>
    <div class="oc-card" id="onlineConfirmCard">
      <div class="oc-top">
        <span class="oc-cov">${onlineConfirmCoverHtml(it)}</span>
        <div class="oc-info">
          <div class="oc-title">${esc(it.title || '')}</div>
          <div class="oc-sub">${meta || '저자·출판사 정보 없음'}</div>
          <div class="oc-sub">${extra || 'ISBN·쪽수 정보 없음'}</div>
        </div>
      </div>
      <div class="oc-level">
        <label for="onlineConfirmLevel">잠수네 단계</label>
        <select id="onlineConfirmLevel" class="select">${levelOptionsHtml(!p.isEng)}</select>
      </div>
      <div class="oc-actions">
        <button type="button" class="btn small" id="btnOnlineConfirmCancel" onclick="cancelOnlineRegister()">취소</button>
        <button type="button" class="btn small primary" id="btnOnlineConfirmRegister" onclick="confirmOnlineRegister()">등록</button>
      </div>
    </div>`;
}
function showOnlineConfirm(it, opt) {
  const p = Object.assign({ it, mode: 'book', isEng: false, targetId: 'bugOnlineSec' }, opt || {});
  onlineSearch.pending = p;
  onlineSearch.targetId = p.targetId;
  onlineSearch.mode = p.mode;
  renderOnlineSection();
}
window.cancelOnlineRegister = function () {
  onlineSearch.pending = null;
  renderOnlineSection();
};
window.confirmOnlineRegister = function () {
  const p = onlineSearch.pending;
  if (!p) return;
  const sel = document.getElementById('onlineConfirmLevel');
  const level = sel ? sel.value : '';
  onlineSearch.pending = null;
  const id = addOnlineBookToStore(p.it, p.isEng, level);
  if (p.mode === 'listen') {
    const res = document.getElementById(p.targetId || 'listenOnlineSec');
    if (res) { res.hidden = true; res.innerHTML = ''; }
    openListenPick(id);
    toast(`🌐 ${p.it.source || '온라인'}에서 찾은 '${p.it.title}' 등록 — 몇 분 들었는지 적어 주세요`, 3200);
  } else {
    openBookPick(id);
    toast(`🌐 ${p.it.source || '온라인'}에서 찾은 '${p.it.title}' 등록 — 쪽수를 적고 아래 버튼을 눌러 주세요`, 3600);
  }
};

/* 온라인 결과 선택 — 책벌레(한글책/영어책) */
window.pickOnlineResult = function (idx) {
  if (onlineSearch.mode === 'listen') return pickOnlineListenBook(idx);
  if (onlineSearch.mode === 'lib') return pickOnlineInfo(idx);
  return pickOnlineBook(idx);
};

function pickOnlineBook(idx) {
  const it = (onlineSearch.shown || onlineSearch.items)[idx];
  if (!it) return;
  const isEng = ui.bugTab === 'english';
  onlineSearch.lastPick = { idx, it, at: Date.now() };

  const hit = findExistingBookFor(it);
  if (hit) {
    /* 이미 있는 책 — 쪽수가 비어 있었으면 외부에서 찾은 쪽수를 보강한다 */
    if (it.pages && !bookPagesNum(hit)) rememberBookPages(hit.id, it.pages);
    toast(`이미 목록에 있는 책이에요 · ${hit.title}`, 2600);
    openBookPick(hit.id);
    return;
  }

  /* 2027-01-02: 온라인 결과는 [등록]을 눌러야만 저장한다 — 바로 등록하지 않고 확인 카드를 먼저 보여 준다 */
  showOnlineConfirm(it, { mode: 'book', isEng, targetId: onlineSearch.targetId || 'bugOnlineSec' });
}

/* 온라인 결과 선택 — 책나무(조회 전용). 목록에 있는 책이면 그 책의 정보 시트를,
   없으면 등록하지 않고 외부 정보 그대로 도서 정보 시트를 연다. */
function onlineBookView(it) {
  return {
    id: '',
    title: it.title || '',
    author: it.author || '',
    publisher: it.publisher || '',
    isbn13: isbn13Of(it.isbn13) || String(it.isbn13 || ''),
    cover: it.cover || null,
    pages: it.pages || '',
    level: '',
    category: '',
    substage: '',
    field: '',
    appearances: [],
    initialRead: { eunwoo: false, jiu: false },
    onlineSource: it.source || '온라인'
  };
}

function pickOnlineInfo(idx) {
  const it = (onlineSearch.shown || onlineSearch.items)[idx];
  if (!it) return;
  onlineSearch.lastPick = { idx, it, at: Date.now() };
  const hit = findExistingBookFor(it);
  openBookInfo(hit ? hit.id : onlineBookView(it));
}

/* 온라인 결과 선택 — 집중듣기 (목록에 있으면 바로 분 입력, 없으면 [등록] 확인을 거쳐 영어책으로 등록한 뒤 분 입력 패널을 연다) */
function pickOnlineListenBook(idx) {
  const it = (onlineSearch.shown || onlineSearch.items)[idx];
  if (!it) return;
  onlineSearch.lastPick = { idx, it, at: Date.now() };
  const hit = findExistingBookFor(it);
  if (hit) {
    if (it.pages && !bookPagesNum(hit)) rememberBookPages(hit.id, it.pages);
    const res = document.getElementById(onlineSearch.targetId);
    if (res) { res.hidden = true; res.innerHTML = ''; }
    openListenPick(hit.id);
    toast(`🌐 ${it.source}에서 찾은 '${it.title}' — 몇 분 들었는지 적어 주세요`, 3200);
    return;
  }
  /* 2027-01-02: 온라인 결과는 [등록]을 눌러야만 저장한다 — 확인 카드를 먼저 보여 준다 */
  showOnlineConfirm(it, { mode: 'listen', isEng: true, targetId: onlineSearch.targetId || 'listenOnlineSec' });
}

/* 설정에서 카카오 키를 바꾸면 다음 검색부터 새 키로 — 캐시를 비운다 */
function refreshOnlineSectionForKeyChange() {
  onlineSearch.cache.clear();
  onlineSearch.key = '';
  onlineSearch.items = [];
  onlineSearch.notes = [];
  onlineSearch.loading = false;
  onlineSearch.pending = null;
  if (onlineSearch.ctrl) { try { onlineSearch.ctrl.abort(); } catch (e) {} onlineSearch.ctrl = null; }
}

/* <읽는 중> 책이 한글책인지 영어책인지 — 책 목록에서 사라졌으면 저장해 둔 값으로 판단 */
function readingItemIsKo(r) {
  const b = bookOf(r.bid);
  if (b) return isKoBook(b);
  if (typeof r.ko === 'boolean') return r.ko;
  if (/^J\d+$/.test(r.level || '')) return false;
  return true;
}

function renderBugReadingBox() {
  const card = $('#bugReadingCard');
  if (!card) return;
  const box = $('#bugReadingBody');

  /* 지금 탭(한글책/영어책)에 맞는 <읽는 중> 책만 보여 준다 */
  const wantKo = ui.bugTab !== 'english';
  const readingList = (Store.state.reading || [])
    .filter(r => r.who === ui.bugWho && readingItemIsKo(r) === wantKo)
    .slice().reverse();

  if (readingList.length === 0) {
    card.hidden = true;
    if (box) box.innerHTML = '';
    return;
  }

  card.hidden = false;
  if (!box) return;

  /* 잠수네 캡처와 같은 한 줄 — 단계 · 제목 / 저자 | 출판사 | 읽은날짜 / 중지 */
  box.innerHTML = readingList.map(r => {
    const b = bookOf(r.bid);
    const title = b ? b.title : (r.title || '도서');
    const level = b ? b.level : (r.level || '');
    const author = b ? b.author : (r.author || '');
    const publisher = b ? (b.publisher || '') : (r.publisher || '');
    const dateStr = r.date ? r.date.slice(2) : todayStr().slice(2);
    const metaTxt = [author, publisher, `읽은날짜 : ${dateStr}`].filter(Boolean).join(' | ');
    return `
      <div class="reading-card-body rb-row" data-rid="${esc(r.id)}">
        <button type="button" class="reading-book-info rb-tap"
                onclick="openBookPick('${esc(r.bid)}', {resumeId:'${esc(r.id)}'})">
          <span class="rb-title">
            ${level ? `<span class="badge-level">${esc(level)}</span> ` : ''}<b>${esc(title)}</b>
          </span>
          <span class="rb-meta">${esc(metaTxt)}</span>
        </button>
        <div class="rb-action" style="display:flex;gap:4px;flex-shrink:0">
          <button class="btn-subtle danger rb-stop" onclick="stopReadingBook('${esc(r.id)}')">중지</button>
        </div>
      </div>
    `;
  }).join('');
}

function renderBugTodayBooks() {
  const today = todayStr();
  const reads = (Store.state.reads || []).filter(r => r.who === ui.bugWho && r.date === today);
  const countNum = $('#bugTodayCountNum');
  if (countNum) countNum.textContent = String(reads.length);

  const list = $('#bugTodayBooksList');
  if (!list) return;

  if (reads.length === 0) {
    list.innerHTML = '<div style="color:#888;padding:8px;font-size:12px">오늘 등록된 책이 없습니다.</div>';
    return;
  }

  list.innerHTML = reads.map(r => {
    const b = bookOf(r.bid);
    if (!b) return '';
    return `
      <div class="today-book-row">
        <div style="display:flex;align-items:center;gap:8px;min-width:0">
          <div style="width:28px;height:38px;border-radius:2px;overflow:hidden;background:#eee;flex-shrink:0">
            ${coverImg(b)}
          </div>
          <div style="font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">
            <span class="badge-level">${esc(b.level || '')}</span> <b>${esc(b.title)}</b>
          </div>
        </div>
        <button class="btn-subtle danger" onclick="cancelLatestRead('${r.rid}')">취소</button>
      </div>
    `;
  }).join('');
}

window.cancelLatestRead = function(rid) {
  removeRead(rid);
  renderBug();
  updateBookshelfCounts();
  toast('기록을 삭제했습니다');
};

function renderBugListenTab() {
  ui.bugDate = todayStr();
  const note = Store.getNote(ui.bugWho, ui.bugDate);
  const item = (note.items && note.items['listen']) || { min: 0, memo: '' };
  
  const disp = $('#bugListenTotalDisp');
  if (disp) disp.textContent = fmtHM(item.min || 0);

  const memoInput = $('#bugListenMemo');
  if (memoInput) {
    memoInput.value = item.memo || '';
    memoInput.onchange = () => {
      const n = Store.getNote(ui.bugWho, ui.bugDate);
      n.items = n.items || {};
      n.items['listen'] = n.items['listen'] || { min: 0, memo: '' };
      n.items['listen'].memo = memoInput.value.trim();
      Store.saveNote(ui.bugWho, ui.bugDate, n.items);
    };
  }

  // <듣는 중> 상자 렌더링
  renderBugListeningBox();

  // 선택한 책 시간 입력 패널 + 영어책 검색 + J1~J10 필터
  renderListenPickPanel();
  renderListenSearchResults();
  renderListenImportPanel();
}

function renderBugListeningBox() {
  const card = $('#bugListeningCard');
  if (!card) return;
  const list = (Store.state.listening || []).filter(r => r.who === ui.bugWho);
  if (list.length === 0) {
    card.hidden = true;
    return;
  }
  card.hidden = false;
  const body = $('#bugListeningBody');
  if (!body) return;
  /* 2027-01-01: ※ 최근 흘려듣기 목록처럼 표지 타일(위클리 표지와 같은 58×80)로 보여 주고,
     누르면 바로 그 책의 집중듣기 시간 입력 칸이 열린다 */
  body.innerHTML = `<div class="rv-strip li-strip">` + list.map(l => {
    const b = bookOf(l.bid);
    const title = b ? b.title : (l.title || '집중듣기');
    const level = (b ? b.level : l.level) || '';
    const cover = b ? coverImg(b) : `<span class="cov-ph">🎧</span>`;
    return `
      <div class="rv-tile li-tile" data-bid="${esc(l.bid)}">
        <button class="rv-x" type="button" title="듣는 중 중지" aria-label="듣는 중 중지" onclick="event.stopPropagation(); stopListeningBook('${esc(l.id)}')">✕</button>
        <button class="rv-thumb" type="button" title="${esc(title)}" aria-label="${esc(title)}" onclick="openListenPick('${esc(l.bid)}')">
          <span class="rv-img">${cover}</span>
        </button>
        <div class="rv-title" onclick="openListenPick('${esc(l.bid)}')">${level ? `<span class="rv-stage">${esc(level)}</span>` : ''}${esc(title)}</div>
      </div>
    `;
  }).join('') + `</div>`;
}

window.stopListeningBook = function(id) {
  Store.state.listening = (Store.state.listening || []).filter(r => r.id !== id);
  Store.save();
  renderBugListeningBox();
  toast('듣는 중 목록에서 뺐어요');
};

function renderListenSearchResults() {
  const res = $('#bugListenBookResults');
  if (!res) return;
  const rawQ = ($('#bugListenQ') ? $('#bugListenQ').value.trim() : '');
  const q = rawQ.toLowerCase();

  /* 검색어를 넣기 전에는 책 목록을 펼치지 않는다 — 찾는 책만 골라 기록한다 */
  if (!q) {
    onlineSearch.pending = null;
    res.hidden = true;
    res.innerHTML = '';
    return;
  }
  res.hidden = false;

  /* 2027-01-02: 책나무 검색과 같은 토큰 매칭 — 단어 순서 무관, 제목·저자·영문제목·한글제목·시리즈명·ISBN(보조 바코드 altIsbns 포함) */
  const tokens = queryTokens(rawQ);
  const localFound = allBooks().filter(b => {
    const isKo = (b.category && (b.category.includes('위클리') || b.category.includes('학년 베스트') || b.category === '새 한글책' || b.category === '한글책')) ||
                 (b.level && b.level.startsWith('JK'));
    if (isKo) return false;
    const head = seriesHeadOf(b);
    const seriesTitle = head ? head.title : '';
    return hasAllTokens([b.title, b.author, b.titleEn, b.koTitle, seriesTitle].concat(bookIsbnTokens(b)), tokens);
  });
  /* 2027-01-02: 책벌레 집중듣기 검색 결과에서도 시리즈 대표 카드(isSeriesEntry)는 빼고 실제 낱권만 —
     권 번호 순(compareSeriesItems)으로 정렬해 긴 시리즈(82권 Horrid Henry 등)도 뒤쪽 권이 잘리지 않게 50권까지 */
  const hits = localFound.filter(b => !isSeriesEntry(b)).sort(compareSeriesItems).slice(0, 50);

  const hitHtml = hits.length === 0
    ? '<div style="padding:12px;text-align:center;font-size:12px;color:#888">일치하는 영어책이 없습니다.<br>다른 제목이나 ISBN으로 다시 찾아보세요.</div>'
    : hits.map(b => `
    <div class="video-pick-item${ui.listenPick && ui.listenPick.bid === b.id ? ' on' : ''}" data-bid="${b.id}" onclick="openListenPick('${b.id}')">
      <div class="vp-poster">${coverImg(b)}</div>
      <div style="flex:1;min-width:0;font-size:12px">
        ${b.level ? `<span class="badge-level">${esc(b.level)}</span> ` : ''}<b>${esc(b.title)}</b>
        <div style="color:#595550;font-size:11px;margin-top:2px">${esc(b.author || '')}</div>
      </div>
      <button class="btn small primary" type="button">분 기록</button>
    </div>
  `).join('');

  res.innerHTML = hitHtml + '<div class="bug-online-sec" id="listenOnlineSec" hidden></div>';

  /* 목록에 없는 영어책은 온라인에서도 찾아본다 (고르면 새 영어책으로 등록 후 분 입력) */
  scheduleOnlineSearch(rawQ, true, 'listenOnlineSec', 'listen', localFound);
}

/* ---------- 집중듣기: ISBN·바코드로 영어책 찾아 바로 '몇 분' 입력 ----------
   목록에 있으면 그 책으로, 없으면 온라인에서 찾아 새 영어책으로 등록한 뒤 분 입력 패널을 연다. */
async function handleListenIsbn(isbn) {
  const code = isbn13Of(isbn) || cleanIsbn(isbn);
  if (!code) return;
  const qEl = $('#bugListenQ');
  if (qEl) qEl.value = '';
  renderListenSearchResults();

  const local = findBookByIsbn(code);
  if (local) {
    openListenPick(local.id || local);
    toast(`${local.title} — 몇 분 들었는지 적어 주세요`, 2400);
    return;
  }

  toast(`ISBN ${code} 도서 정보를 찾는 중…`, 1600);
  let info = null;
  try { info = await lookupByIsbn(code); } catch (e) { console.warn(e); }
  const match = info ? findExistingBookFor(info) : null;
  if (match) {
    if (info.pages && !bookPagesNum(match)) rememberBookPages(match.id, info.pages);
    openListenPick(match.id);
    toast(`${match.title} — 몇 분 들었는지 적어 주세요`, 2400);
    return;
  }
  if (info && info.title) {
    /* 2027-01-02: 온라인에서 찾은 책은 확인 카드에서 [등록]을 눌러야만 저장한다 (자동 등록 금지) —
       [취소]를 누르면 Store.state.custom 에 아무것도 남지 않는다. */
    const it = { ...info, isbn13: info.isbn13 || code };
    if (qEl) qEl.value = '';
    if (onlineSearch.ctrl) { try { onlineSearch.ctrl.abort(); } catch (e) {} onlineSearch.ctrl = null; }
    onlineSearch.key = '';
    onlineSearch.items = [];
    onlineSearch.notes = [];
    onlineSearch.loading = false;
    const resBox = document.getElementById('bugListenBookResults');
    if (resBox) { resBox.hidden = false; resBox.innerHTML = '<div class="bug-online-sec" id="listenOnlineSec" hidden></div>'; }
    showOnlineConfirm(it, { mode: 'listen', isEng: true, targetId: 'listenOnlineSec' });
    return;
  }

  if (qEl) qEl.value = code;
  renderListenSearchResults();
  toast(`ISBN ${code} 책을 찾지 못했어요 · 제목으로 다시 검색해 보세요`, 3600);
}

/* ---------- 집중듣기: 고른 책에 '몇 분' 바로 기록 ---------- */
ui.listenPick = ui.listenPick || null;
ui.lastListenMin = ui.lastListenMin || 20;

/* 2027-01-02: 시간 입력 줄 [ ]시간 [ ]분 공용 도우미 — 총 분 = 시간×60 + 분 */
function hmReadMin(hSel, mSel) {
  const hEl = $(hSel), mEl = $(mSel);
  const h = Math.max(0, parseInt(hEl ? hEl.value : '0', 10) || 0);
  const m = Math.max(0, parseInt(mEl ? mEl.value : '0', 10) || 0);
  return h * 60 + m;
}
function hmWriteMin(hSel, mSel, min) {
  const v = Math.max(0, parseInt(min, 10) || 0);
  const hEl = $(hSel), mEl = $(mSel);
  if (hEl) hEl.value = String(Math.floor(v / 60));
  if (mEl) mEl.value = String(v % 60);
}

function appendMemoOnce(memo, label) {
  const parts = (memo || '').split(',').map(s => s.trim()).filter(Boolean);
  if (label && !parts.includes(label)) parts.push(label);
  return parts.join(', ');
}

/* 이 아이가 이 책을 집중듣기한 기록 수 — 오늘 포함 최근 365일 포함 */
function listenBookStats(bid, who) {
  let total = 0, inYear = 0, recent = '';
  const cut = recentYearCutoff();
  for (const n of (Store.state.notes || [])) {
    if (n.who !== who) continue;
    const it = n.items && n.items.listen;
    if (!it) continue;
    const books = Array.isArray(it.books) ? it.books : [];
    if (!books.some(x => x && x.id === bid)) continue;
    total++;
    if ((n.date || '') >= cut) inYear++;
    if (n.date && n.date > recent) recent = n.date;
  }
  return { total, year: inYear, recent };
}

window.openListenPick = function(bid) {
  const b = bookOf(bid);
  if (!b) return;
  const who = ui.bugWho;
  /* <듣는 중>에 있던 책이면 이전 끝 쪽 다음 쪽부터 이어서 듣는다 (2027-01-01) */
  const ex = (Store.state.listening || []).find(r => r.bid === bid && r.who === who);
  const bookPages = bookPagesNum(b);
  let start = 1, prevEnd = 0;
  if (ex) {
    prevEnd = parseInt(ex.end, 10) || 0;
    if (prevEnd > 0) {
      start = (bookPages && prevEnd >= bookPages) ? prevEnd : prevEnd + 1;
      if (start > 9999) start = 9999;
    }
  }
  const endVal = bookPages ? String(Math.max(bookPages, start)) : (prevEnd ? String(prevEnd) : '');
  ui.listenPick = { bid, date: ui.lastBugDate || todayStr(), start, end: endVal, resumeId: ex ? ex.id : '', prevEnd };

  const panel = $('#bugListenPickPanel');
  if (!panel) return;

  const st = listenBookStats(bid, who);
  const stats = $('#bugListenPickStats');
  if (stats) stats.innerHTML = `집듣기록 총 <b>${st.total}회</b>${st.recent ? ` <span>(최근 1년 ${st.year}회, 최근 ${fmtDot(st.recent)})</span>` : ''}`;

  const cov = $('#bugListenPickCover');
  if (cov) cov.innerHTML = coverImg(b);
  const t = $('#bugListenPickTitle');
  if (t) t.innerHTML = `${b.level ? `<span class="badge-level">${esc(b.level)}</span> ` : ''}<b>${esc(b.title)}</b>`;
  const meta = $('#bugListenPickMeta');
  if (meta) meta.textContent = [b.author, b.publisher].filter(Boolean).join(' | ') || (b.author || b.category || '');
  const meta2 = $('#bugListenPickMeta2');
  if (meta2) meta2.textContent = [shortCat(b.category), bookPages ? `${bookPages}쪽` : ''].filter(Boolean).join(' · ');

  const totalEl = $('#bugListenTotalPages');
  if (totalEl) totalEl.innerHTML = bdTotalLabelHtml(bookPages);
  const spEl = $('#bugListenStartPage'); if (spEl) spEl.value = start ? String(start) : '';
  const epEl = $('#bugListenEndPage'); if (epEl) epEl.value = endVal || '';
  const pgHint = $('#bugListenPageHint');
  if (pgHint) {
    const pgTxt = (ex && prevEnd)
      ? `앞서 ${prevEnd}쪽까지 들었어요. ${start}쪽부터 이어서 적어 주세요.`
      : '';
    pgHint.textContent = pgTxt;
    pgHint.hidden = !pgTxt;
  }

  hmWriteMin('#bugListenHour', '#bugListenMinInput', ui.lastListenMin || 20);

  panel.hidden = false;
  syncListenPickMode();
  renderListenPickLevel(b);
  syncListenDateUI();
  updateListenPickHint();
  $$('#bugListenBookResults .video-pick-item').forEach(el => el.classList.toggle('on', el.dataset.bid === bid));
  try { panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); } catch (e) {}
};

function renderListenPickLevel(b) {
  const sec = $('#bugListenPickLevelSec');
  const row = $('#bugListenPickLevelRow');
  if (!sec || !row || !b) return;
  const isCustom = !!(Store.state.custom || []).find(c => c.id === b.id);
  if (!isCustom && b.level) { sec.hidden = true; row.innerHTML = ''; row.onclick = null; return; }
  sec.hidden = false;
  row.innerHTML = levelChipsHtml(b.level, false);
  row.onclick = e => {
    const btn = e.target.closest && e.target.closest('button[data-level]');
    if (btn) setListenPickLevel(btn.dataset.level || '');
  };
}

/* 집중듣기 시간 입력 카드에서 레벨 칩을 누를 때 — 고른 책 정보에 바로 저장하고 배지만 바꾼다 */
function setListenPickLevel(level) {
  const b = ui.listenPick ? bookOf(ui.listenPick.bid) : null;
  if (!b) return;
  const next = applyBookLevel(b, level);
  const row = $('#bugListenPickLevelRow');
  if (row) $$('button[data-level]', row).forEach(x => x.classList.toggle('on', (x.dataset.level || '') === next));
  const t = $('#bugListenPickTitle');
  if (t) t.innerHTML = `${next ? `<span class="badge-level">${esc(next)}</span> ` : ''}<b>${esc(b.title)}</b>`;
  toast(next ? `레벨 ${next}로 저장했어요` : '레벨 없음으로 저장했어요');
}

/* 집중듣기한 날짜 — 잠수네 방식: 버튼에는 '누르면 바뀔 날짜'를 보여 주고(오늘이면 '어제', 어제·다른 날짜면 '오늘'),
   어제가 선택된 동안만 날짜·요일·버튼을 빨간 .yday 로 표시한다 (읽은책·흘려듣기와 같음) */
function syncListenDateUI() {
  const d = ui.listenPick;
  if (!d) return;
  const date = d.date || todayStr();
  const isToday = date === todayStr();
  const isYday = date === yesterdayStr();
  const dateEl = $('#bugListenDate');
  if (dateEl && dateEl.value !== date) dateEl.value = date;
  const sec = $('#bugListenDateSec');
  if (sec) sec.classList.toggle('yday', isYday);
  const dow = $('#bugListenDow');
  if (dow) dow.textContent = dowTxt(date);
  const btn = $('#btnListenToday');
  if (btn) {
    btn.textContent = isToday ? '어제' : '오늘';
    btn.classList.toggle('yday', isYday);
    btn.setAttribute('aria-pressed', isYday ? 'true' : 'false');
    btn.title = isToday ? '누르면 어제 날짜로 바뀝니다' : '누르면 오늘로 돌아갑니다';
  }
}

function updateListenPickHint() {
  const hint = $('#bugListenPickHint');
  if (!hint || !$('#bugListenMinInput')) return;
  const date = (ui.listenPick && ui.listenPick.date) || todayStr();
  const note = Store.getNote(ui.bugWho, date);
  const cur = (note.items && note.items.listen && note.items.listen.min) || 0;
  const add = hmReadMin('#bugListenHour', '#bugListenMinInput');
  const dayTxt = date === todayStr() ? '오늘' : (date === yesterdayStr() ? '어제' : fmtKDate(date));
  hint.innerHTML = `${dayTxt} <b>${fmtHM(cur)}</b> → 기록하면 <b>${fmtHM(cur + add)}</b>`;
}

function renderListenPickPanel() {
  const panel = $('#bugListenPickPanel');
  if (!panel) return;
  if (!ui.listenPick || !bookOf(ui.listenPick.bid)) {
    ui.listenPick = null;
    panel.hidden = true;
    syncListenPickMode();
    return;
  }
  panel.hidden = false;
  syncListenPickMode();
  syncListenDateUI();
  updateListenPickHint();
}

/* 2027-01-02: 집중듣기 — 책을 골라 입력 폼이 열려 있는 동안에는
   위쪽 제목 띠(중복)·검색창·검색 결과·오늘 집중듣기 카드를 숨기고 폼의 제목 띠 하나만 남긴다 (잠수네 39760) */
function syncListenPickMode() {
  const sec = $('#bugListenSection');
  if (sec) sec.classList.toggle('pick-open', !!ui.listenPick);
}

window.closeListenPick = function() {
  ui.listenPick = null;
  renderListenPickPanel();
  $$('#bugListenBookResults .video-pick-item').forEach(el => el.classList.remove('on'));
};

/* 집중듣기 저장 — done=true '1권 다 들음'(쪽수까지 완독 기록, <듣는 중>에서 내림) /
   done=false '듣는 중'(진행 쪽수·시간을 <듣는 중>에 저장, 다음에 이어 듣기) */
window.saveListenPick = function(done) {
  const pick = ui.listenPick;
  const b = pick ? bookOf(pick.bid) : null;
  if (!b) return toast('책을 먼저 선택해 주세요');
  const isDone = done !== false;
  const addMin = hmReadMin('#bugListenHour', '#bugListenMinInput');
  if (!(addMin > 0)) {
    toast('몇 분 들었는지 적어 주세요');
    const tgt = $('#bugListenMinInput') || $('#bugListenHour');
    if (tgt) { try { tgt.focus(); tgt.select(); } catch (e) {} }
    return;
  }
  const sp = parseInt(($('#bugListenStartPage') || {}).value, 10);
  const ep = parseInt(($('#bugListenEndPage') || {}).value, 10);
  const start = isNaN(sp) || sp < 1 ? 0 : sp;
  const end = isNaN(ep) || ep < 1 ? 0 : ep;
  if (start && end && end < start) {
    toast('끝 쪽수가 시작 쪽수보다 작아요');
    return;
  }
  const dateStr = (pick && pick.date) || ui.lastBugDate || todayStr();
  const res = addListenMinutes(b, addMin, dateStr, { start, end, done: isDone });
  ui.lastListenMin = addMin;
  ui.listenPick = null;
  renderBugListenTab();
  const dateTxt = dateStr === todayStr() ? '오늘' : (dateStr === yesterdayStr() ? '어제' : fmtKDate(dateStr));
  if (isDone) toast(`🎧 ${addMin}분 기록 · ${dateTxt} ${fmtHM(res.total)}`);
  else toast(`🎧 ${b.title} 듣는 중 · ${addMin}분 저장했어요`);
};

function addListenMinutes(b, addMin, dateStr, opt) {
  const today = dateStr || todayStr();
  const o = opt || {};
  const note = Store.getNote(ui.bugWho, today);
  note.items = note.items || {};
  note.items['listen'] = note.items['listen'] || { min: 0, memo: '', books: [] };
  const it = note.items['listen'];
  it.min = (it.min || 0) + addMin;
  it.memo = appendMemoOnce(it.memo, b.title);
  it.books = it.books || [];
  const prev = it.books.find(x => x.id === b.id);
  /* 쪽수 — 기본 값(1~끝)만 그대로면 쪽수를 안 적은 것으로 본다 */
  const inS = parseInt(o.start, 10) || 0, inE = parseInt(o.end, 10) || 0;
  const hasPages = inE > 0 || inS > 1;
  const sp = hasPages ? inS : 0, ep = hasPages ? inE : 0;
  const pgt = bdPagesTxt(sp, ep);
  if (prev) {
    prev.min = (prev.min || 0) + addMin;
    prev.lastMin = addMin;
    prev.level = prev.level || b.level || '';
    prev.cover = prev.cover || b.cover || null;
    if (sp) prev.startPage = prev.startPage ? Math.min(prev.startPage, sp) : sp;
    if (ep) prev.endPage = Math.max(prev.endPage || 0, ep);
    const pt = bdPagesTxt(prev.startPage || 0, prev.endPage || 0);
    if (pt) prev.pages = pt;
    if (o.done) prev.done = true;
  } else {
    const rec = { id: b.id, title: b.title, level: b.level || '', cover: b.cover || null, min: addMin, lastMin: addMin };
    if (sp) rec.startPage = sp;
    if (ep) rec.endPage = ep;
    if (pgt) rec.pages = pgt;
    if (o.done) rec.done = true;
    it.books.push(rec);
  }
  Store.saveNote(ui.bugWho, today, note.items);

  // <듣는 중> 목록 — '1권 다 들음'이면 내리고, '듣는 중'이면 진행 쪽수·시간을 저장·갱신
  Store.state.listening = Store.state.listening || [];
  const ex = Store.state.listening.find(r => r.bid === b.id && r.who === ui.bugWho);
  if (o.done) {
    if (ex) Store.state.listening = Store.state.listening.filter(r => !(r.bid === b.id && r.who === ui.bugWho));
  } else if (ex) {
    ex.min = (ex.min || 0) + addMin;
    ex.date = today;
    const exS = parseInt(ex.start, 10) || 0, exE = parseInt(ex.end, 10) || 0;
    if (sp) ex.start = exS ? Math.min(exS, sp) : sp;
    if (ep) ex.end = Math.max(exE, ep);
    if (!ex.title) ex.title = b.title;
  } else {
    Store.state.listening.push({ id: 'lb_' + Date.now() + Math.random().toString(36).slice(2, 5), bid: b.id, who: ui.bugWho, date: today, min: addMin, start: sp || '', end: ep || '' });
  }
  Store.save();
  return { total: it.min };
}

window.selectListenBook = function(bid) { openListenPick(bid); };

function getStarterVideos() {
  const starters = ['Miraculous Ladybug', 'Phineas and Ferb', 'Bluey', 'Peppa Pig', 'SpongeBob', 'Hilda'];
  const found = [];
  for (const kw of starters) {
    const v = VIDEOS.find(x => x.title && x.title.toLowerCase().includes(kw.toLowerCase()));
    if (v) found.push(v);
  }
  return found;
}

function renderBugStreamTab() {
  ui.bugDate = todayStr();
  const main = $('#bugStreamMain'), detail = $('#bugStreamDetail');

  // 영상을 고른 뒤에는 상세 입력 카드만 보여 준다
  if (ui.streamDetail) {
    if (main) main.hidden = true;
    if (detail) { detail.hidden = false; renderStreamDetail(); }
    return;
  }
  if (main) main.hidden = false;
  if (detail) { detail.hidden = true; detail.innerHTML = ''; }

  const note = Store.getNote(ui.bugWho, ui.bugDate);
  const item = (note.items && note.items['stream']) || { min: 0, memo: '' };

  const disp = $('#bugStreamTotalDisp');
  if (disp) disp.textContent = fmtHM(item.min || 0);

  // ※ 최근 흘려듣기 목록 렌더링
  renderRecentVideosStrip();

  // 영상 검색 + JD1~JD9 결과 렌더링
  renderStreamSearchResults();

  // 내가 등록한 영상 관리 목록
  renderCustomVideoList();

  // 오디오 흘려듣기 입력 패널 힌트·합계
  renderAudioPanel();
}

function renderRecentVideosStrip() {
  const strip = $('#bugStreamRecentStrip');
  if (!strip) return;
  Store.state.recentVideos = Store.state.recentVideos || { eunwoo: [], jiu: [] };
  let list = Store.state.recentVideos[ui.bugWho] || [];
  if (list.length === 0) {
    list = getStarterVideos().map(v => ({ id: v.id, title: v.title, stage: v.stage, cover: v.cover, minutes: v.minutes || 30 }));
  }
  const selId = ui.streamDetail && ui.streamDetail.id;

  strip.innerHTML = list.map(v => `
    <div class="rv-tile${selId && selId === v.id ? ' sel' : ''}" data-vid="${esc(v.id)}">
      ${isCustomVideo(v) ? `<button class="rv-x" type="button" title="삭제" aria-label="삭제" onclick="event.stopPropagation(); removeCustomVideo('${esc(v.id)}')">✕</button>` : ''}
      <button class="rv-thumb" type="button" title="${esc(v.title)}" aria-label="${esc(v.title)}" onclick="openStreamPick('${esc(v.id)}')">
        <span class="rv-img">${videoCoverImg(v)}</span>
        <span class="rv-check" aria-hidden="true">✓</span>
      </button>
      <div class="rv-title" onclick="openStreamPick('${esc(v.id)}')">${v.stage ? `<span class="rv-stage">${esc(v.stage)}</span>` : ''}${esc(v.title)}</div>
    </div>
  `).join('');
}

/* '새 영상 등록'으로 올린 영상 관리 목록 (등록한 영상 삭제) */
function renderCustomVideoList() {
  const box = $('#bugCustomVideoList');
  if (!box) return;
  const list = customVideos();
  if (!list.length) {
    box.innerHTML = '<div class="cv-empty">내가 등록한 영상이 없어요.</div>';
    return;
  }
  box.innerHTML = `<div class="cv-head">내가 등록한 영상 <b>${list.length}</b>개</div>` +
    list.map(v => `
      <div class="cv-row">
        <div class="cv-name">${v.stage ? `<span class="badge" style="background:#52525b;color:#fff">${esc(v.stage)}</span> ` : ''}${esc(v.title)}</div>
        <button class="cv-del-btn" type="button" onclick="removeCustomVideo('${esc(v.id)}')">삭제</button>
      </div>
    `).join('');
}

function customVideos() { return Store.state.customVideos || []; }

/* '새 영상 등록'으로 내가 올린 영상인지 (id가 cv_… 이거나 customVideos에 있으면) */
function isCustomVideo(v) {
  if (!v) return false;
  const id = typeof v === 'string' ? v : v.id;
  if (!id) return false;
  if (String(id).indexOf('cv_') === 0) return true;
  return customVideos().some(x => x.id === id);
}

/* 등록만 지운다 — 이미 기록한 시청 시간(학습노트)은 그대로 남긴다.
   최근 흘려듣기 목록(은우·지우)에서도 같은 영상을 뺀다. */
function removeCustomVideoData(id, title) {
  const t = title || ((customVideos().find(v => v.id === id) || {}).title || '');
  Store.state.customVideos = customVideos().filter(v => v.id !== id);
  const rv = Store.state.recentVideos || { eunwoo: [], jiu: [] };
  for (const who of Object.keys(rv)) {
    rv[who] = (rv[who] || []).filter(x => x.id !== id && !(t && x.title === t));
  }
  Store.state.recentVideos = rv;
  if (ui.streamDetail && (ui.streamDetail.id === id || (t && ui.streamDetail.title === t))) ui.streamDetail = null;
  return t;
}

window.removeCustomVideo = function(id) {
  const rec = customVideos().find(v => v.id === id) || findVideo(id);
  if (!rec) return;
  const title = rec.title || '';
  if (!confirm(`'${title}' 영상을 흘려듣기 목록에서 지울까요?\n이미 기록한 시청 시간은 그대로 남습니다.`)) return;
  removeCustomVideoData(id, title);
  Store.save();
  const sec = $('#bugStreamSection');
  if (sec && !sec.hidden) renderBugStreamTab();
  toast(`'${title}' 영상을 삭제했어요`);
};

/* 2026-12-24 요청: 영상 목록에서 뺀 v0645(Gabby's Dollhouse: Makers and Bakers Holiday)가
   이미 기기에 시드된 학습노트·최근 흘려듣기에 남아 있으면 한 번만 정리한다. 다른 영상·도서 기록은 그대로 둔다. */
function cleanupRemovedVideoV0645Once() {
  const KEY = 'chaeknamu.cleanup.v0645.v1';
  try { if (localStorage.getItem(KEY)) return; } catch (e) { return; }
  const VID = 'v0645';
  const TITLE = "Gabby's Dollhouse: Makers and Bakers Holiday 시리즈 (개비의 매직 하우스: 만들고 굽는 신나는 홀리데이 시리즈)";
  const MEMO = '[JD-] ' + TITLE;
  const hitId = (x) => !!x && (x.id === VID || x.title === TITLE);
  let changed = false;
  for (const n of (Store.state.notes || [])) {
    const st = n.items && n.items.stream;
    if (!st) continue;
    const logs = Array.isArray(st.logs) ? st.logs : [];
    const vids = Array.isArray(st.videos) ? st.videos : [];
    const dropLogs = logs.filter(hitId), dropVids = vids.filter(hitId);
    if (!dropLogs.length && !dropVids.length) continue;
    const dropMin = dropLogs.length ? dropLogs.reduce((s, l) => s + (+l.min || 0), 0)
                                    : dropVids.reduce((s, v) => s + (+v.min || 0), 0);
    st.logs = logs.filter(x => !hitId(x));
    st.videos = vids.filter(x => !hitId(x));
    st.min = Math.max(0, (+st.min || 0) - dropMin);
    st.memo = String(st.memo || '').split(',').map(s => s.trim())
      .filter(s => s && s !== MEMO && s.indexOf(TITLE) < 0).join(', ');
    if (!st.logs.length && !st.videos.length && !(st.min > 0) && !st.memo) delete n.items.stream;
    changed = true;
  }
  const rv = Store.state.recentVideos || {};
  for (const who of Object.keys(rv)) {
    const arr = rv[who] || [];
    const left = arr.filter(x => !hitId(x));
    if (left.length !== arr.length) { rv[who] = left; changed = true; }
  }
  if (changed) Store.save();
  try { localStorage.setItem(KEY, '1'); } catch (e) {}
}

/* 2026-12-25 요청: 1권짜리 동일제목 시리즈 대표 4개(b06060 Dumb Bunnies, b06190 Baby Brains,
   b03396 만복이네 떡집, b06382 Biscuit)를 books.json 에서 지우고, 연결돼 있던 4권
   (b15534·b10779·b03125·b10371)은 series 를 비워 낱권으로 남겼다.
   이미 기기에 시드된 localStorage 에 삭제된 ID 의 읽음 표시·기록이 남아 있으면,
   그 낱권에 같은 아이 읽음이 없을 때만 낱권으로 옮기고 이미 있으면 삭제된 ID 쪽만 지운다.
   기기 상태에 남은 삭제 ID 참조(읽는 중·집중듣기·쪽수 기억·직접 등록)도 함께 정리한다. */
function cleanupRemovedSeriesBooksOnce() {
  const KEY = 'chaeknamu.cleanup.removedSeries1225.v1';
  try { if (localStorage.getItem(KEY)) return; } catch (e) { return; }
  /* 삭제한 시리즈 대표 → 낱권으로 남긴 책 */
  const MOVE = { b06060: 'b15534', b06190: 'b10779', b03396: 'b03125', b06382: 'b10371' };
  const MEMBERS = Object.keys(MOVE).map(k => MOVE[k]);
  let changed = false;

  /* 읽음 기록 — 낱권에 그 아이 읽음이 없으면 옮기고, 있으면 삭제된 대표 쪽만 지운다 */
  const reads = Array.isArray(Store.state.reads) ? Store.state.reads : [];
  const hasWho = (list, bid, who) => list.some(x => x && x.bid === bid && x.who === who);
  const nextReads = [];
  for (const r of reads) {
    if (!r || !MOVE[r.bid]) { nextReads.push(r); continue; }
    changed = true;
    const to = MOVE[r.bid];
    if (hasWho(nextReads, to, r.who) || hasWho(reads, to, r.who)) continue;
    nextReads.push(Object.assign({}, r, { bid: to }));
  }
  if (changed) Store.state.reads = nextReads;

  /* 목록형 상태에서 삭제된 대표 ID 를 낱권 ID 로 바꾼다 (keep 이 참이면 이미 있는 항목과 겹칠 때 뺀다) */
  const fixList = (arr, keep) => {
    if (!Array.isArray(arr) || !arr.some(x => x && MOVE[x.bid])) return arr;
    const out = [];
    for (const x of arr) {
      if (!x || !MOVE[x.bid]) { out.push(x); continue; }
      changed = true;
      const to = MOVE[x.bid];
      if (keep && arr.some(y => y && y.bid === to && keep(x, y))) continue;
      out.push(Object.assign({}, x, { bid: to }));
    }
    return out;
  };
  Store.state.reading = fixList(Store.state.reading, (x, y) => x.who === y.who);
  Store.state.listening = fixList(Store.state.listening, (x, y) => x.who === y.who && (x.date || '') === (y.date || ''));
  Store.state.owned = fixList(Store.state.owned, (x, y) => x.who === y.who);

  /* 쪽수 기억 — 삭제된 대표 ID 키를 낱권으로 옮긴다 */
  if (Store.state.bookPages && typeof Store.state.bookPages === 'object') {
    for (const old in MOVE) {
      if (!Object.prototype.hasOwnProperty.call(Store.state.bookPages, old)) continue;
      const to = MOVE[old];
      if (!Object.prototype.hasOwnProperty.call(Store.state.bookPages, to)) Store.state.bookPages[to] = Store.state.bookPages[old];
      delete Store.state.bookPages[old];
      changed = true;
    }
  }

  /* 직접 등록한 책에 남은 삭제 시리즈 연결(series)은 비운다 */
  for (const c of (Store.state.custom || [])) {
    if (c && c.series && (MOVE[c.series] || MEMBERS.indexOf(c.id) >= 0)) { delete c.series; changed = true; }
  }

  /* 집중듣기 목록에 삭제된 대표가 남아 있으면 낱권 정보로 바꾼다 */
  for (const n of (Store.state.notes || [])) {
    const list = n && n.items && n.items.listen && Array.isArray(n.items.listen.books) ? n.items.listen.books : null;
    if (!list) continue;
    for (const bk of list) {
      if (!bk || !MOVE[bk.id]) continue;
      const to = MOVE[bk.id];
      const dest = typeof bookOf === 'function' ? bookOf(to) : null;
      bk.id = to;
      if (dest) { bk.title = dest.title || bk.title; bk.level = dest.level || ''; bk.cover = dest.cover || null; }
      changed = true;
    }
  }

  if (changed) { reindex(); Store.save(); }
  try { localStorage.setItem(KEY, '1'); } catch (e) {}
}

/* 2026-12-03 요청: '새 영상 등록'으로 잘못 올린 '넷플릭스'를 한 번만 정리한다. */
function cleanupNetflixVideoOnce() {
  const KEY = 'chaeknamu.cleanup.netflix.v1';
  let done = false;
  try { done = !!localStorage.getItem(KEY); } catch (e) { return; }
  if (done) return;
  const hit = customVideos().filter(v => /넷플릭스|netflix/i.test(v.title || ''));
  if (hit.length) {
    hit.forEach(v => removeCustomVideoData(v.id, v.title));
    Store.save();
    toast(`'${hit.map(v => v.title).join("', '")}' 영상을 흘려듣기 목록에서 삭제했어요`);
  }
  try { localStorage.setItem(KEY, '1'); } catch (e) {}
}

function findVideo(id) {
  return VIDEOS.find(v => v.id === id) ||
    customVideos().find(v => v.id === id) ||
    (((Store.state.recentVideos || {})[ui.bugWho]) || []).find(v => v.id === id) ||
    null;
}

function renderStreamSearchResults() {
  const res = $('#bugStreamVideoResults');
  if (!res) return;
  const q = ($('#bugStreamQ') ? $('#bugStreamQ').value.trim() : '');

  if (!q) {
    if (streamOnlineTimer) { clearTimeout(streamOnlineTimer); streamOnlineTimer = null; }
    ui.streamOnline = null;
    res.classList.remove('ext-empty');
    res.innerHTML = '<div class="stream-hint">영상 제목을 입력하면 영상이 나와요.<br>영상을 고르면 <b>몇 분 봤는지</b> 바로 적을 수 있어요.</div>';
    return;
  }

  /* 검색어를 넣으면 버튼 없이 바로 온라인 조회까지 이어서 한다 */
  if (!ui.streamOnline || ui.streamOnline.q !== q) startStreamOnlineLookup(q);
  else paintStreamResults();
}

/* 목록(VIDEOS · 내가 등록한 영상)에서 먼저 찾기 */
function streamLocalHits(q) {
  const ql = q.toLowerCase();
  const hits = searchVideos(q, 40).slice(0, 20);
  for (const v of customVideos()) {
    if ((v.title || '').toLowerCase().includes(ql) && !hits.some(x => x.id === v.id)) hits.unshift(v);
  }
  return hits;
}

function streamLocalCardHTML(v) {
  const meta = [v.rating || '', v.minutes ? `러닝타임 ${v.minutes}분` : ''].filter(Boolean).join(' · ');
  return `
      <div class="video-pick-item${ui.streamDetail && ui.streamDetail.id === v.id ? ' on' : ''}" data-vid="${esc(v.id)}" onclick="openStreamPick('${esc(v.id)}')">
        <div class="vp-poster">${videoCoverImg(v)}</div>
        <div class="vp-info">
          ${v.stage ? `<span class="vp-stage">${esc(v.stage)}</span> ` : ''}<b>${esc(v.title)}</b>
          ${meta ? `<div class="vp-meta">${esc(meta)}</div>` : ''}
        </div>
        ${isCustomVideo(v) ? `<button class="vid-del-btn" type="button" title="삭제" onclick="event.stopPropagation(); removeCustomVideo('${esc(v.id)}')">✕</button>` : ''}
        <span class="vp-chev" aria-hidden="true">›</span>
      </div>`;
}

function streamOnlineCardHTML(it, i) {
  const on = ui.newVideoPickTitle && ui.newVideoPickTitle === it.title;
  return `
      <div class="video-pick-item online${on ? ' on' : ''}" data-i="${i}" onclick="streamRegisterOnline(${i})">
        <div class="vp-poster">${it.cover ? `<img src="${esc(it.cover)}" alt="" loading="lazy">` : '<div class="cov-ph">🎬</div>'}</div>
        <div class="vp-info">
          <b>${esc(it.title)}</b>
          ${it.meta ? `<div class="vp-meta">${esc(it.meta)}</div>` : ''}
        </div>
        <span class="vp-add" aria-hidden="true">＋</span>
      </div>`;
}

/* 결과 목록 = 목록 영상 + 온라인 영상 (온라인은 자동 조회) */
function paintStreamResults() {
  const res = $('#bugStreamVideoResults');
  if (!res) return;
  const q = ($('#bugStreamQ') ? $('#bugStreamQ').value.trim() : '');
  if (!q) return;
  const hits = streamLocalHits(q);
  const st = (ui.streamOnline && ui.streamOnline.q === q) ? ui.streamOnline : { state: 'loading', items: [] };

  const seen = new Set(hits.map(v => normTitle(v.title)).filter(Boolean));
  let online = '', nOnline = 0;
  if (st.state === 'done') {
    (st.items || []).forEach((it, i) => {
      const n = normTitle(it.title);
      if (!n || seen.has(n)) return;
      seen.add(n);
      online += streamOnlineCardHTML(it, i);
      nOnline++;
    });
  }

  res.classList.toggle('ext-empty', hits.length === 0);
  let html = hits.map(streamLocalCardHTML).join('') + online;

  if (st.state === 'loading') {
    html += '<div class="stream-finding">온라인에서 찾는 중…</div>';
  } else if (hits.length === 0 && nOnline === 0) {
    html += `
      <div class="stream-none">${st.state === 'error' ? '온라인 검색이 잠시 안 됐어요.' : `“${esc(q)}” 영상을 찾지 못했어요.`}</div>
      <div class="stream-bottom-row">
        <button class="stream-register-one" type="button" onclick="streamRegisterQuick()">＋ “${esc(q)}” 새 영상으로 등록</button>
        <a class="stream-yt-link" href="https://www.youtube.com/results?search_query=${encodeURIComponent(q)}" target="_blank" rel="noopener">유튜브에서 찾기</a>
      </div>`;
  }
  res.innerHTML = html;
}

/* ---------- 흘려듣기: 온라인 영상 찾기 — 검색어 입력만으로 자동 조회 (2026-12-11) ---------- */
ui.streamOnline = ui.streamOnline || null;   /* {q, state: loading|done|empty|error, items} */
let streamOnlineTimer = null;

function startStreamOnlineLookup(q) {
  if (!q) return;
  if (streamOnlineTimer) { clearTimeout(streamOnlineTimer); streamOnlineTimer = null; }
  ui.streamOnline = { q, state: 'loading', items: [] };
  paintStreamResults();
  streamOnlineTimer = setTimeout(() => { streamOnlineTimer = null; runStreamOnlineLookup(q); }, 400);
}

function fetchTvmazeItems(q) {
  return fetch(`https://api.tvmaze.com/search/shows?q=${encodeURIComponent(q)}`, { headers: { accept: 'application/json' } })
    .then(r => (r.ok ? r.json() : []))
    .then(list => (Array.isArray(list) ? list : []).map(x => x && x.show).filter(Boolean).slice(0, 6).map(s => ({
      title: s.name || '',
      cover: (s.image && (s.image.medium || s.image.original)) || '',
      meta: [s.premiered ? `${String(s.premiered).slice(0, 4)}년` : '',
             (s.network && s.network.name) || (s.webChannel && s.webChannel.name) || ''].filter(Boolean).join(' · ')
    })).filter(x => x.title));
}

/* iTunes 는 시즌(collectionName)으로 묶어 시리즈 제목만 남긴다 */
function itunesSeriesTitle(name) {
  return String(name || '')
    .replace(/,\s*(Season|Vol\.?|Volume|Pt\.?|Part)\s*\d+.*$/i, '')
    .replace(/\s*[-–]\s*(Season|Vol\.?|Volume)\s*\d+.*$/i, '')
    .trim();
}

function fetchItunesItems(q, country) {
  const url = `https://itunes.apple.com/search?term=${encodeURIComponent(q)}&media=tvShow&entity=tvEpisode&limit=12&country=${country || 'kr'}`;
  return fetch(url)
    .then(r => (r.ok ? r.json() : { results: [] }))
    .then(d => ((d && d.results) || []).map(x => {
      const title = itunesSeriesTitle(x.collectionName || x.trackName || '');
      const artist = String(x.artistName || '').trim();
      return {
        title,
        cover: (x.artworkUrl100 || x.artworkUrl60 || '').replace(/\/\d+x\d+bb/, '/300x300bb'),
        meta: [x.releaseDate ? `${String(x.releaseDate).slice(0, 4)}년` : '',
               artist && normTitle(artist) !== normTitle(title) ? artist : ''].filter(Boolean).join(' · ')
      };
    }).filter(x => x.title));
}

async function runStreamOnlineLookup(q) {
  if (!q) return;
  let items = [];
  try {
    const [tv, kr] = await Promise.all([
      fetchTvmazeItems(q).catch(() => []),
      fetchItunesItems(q, 'kr').catch(() => [])
    ]);
    let itunes = kr;
    if (!itunes.length) itunes = await fetchItunesItems(q, 'us').catch(() => []);
    if (!itunes.length) {
      /* 시즌·에피소드 목록이 없는 작품은 일반 tvShow 검색으로 한 번 더 */
      itunes = await fetch(`https://itunes.apple.com/search?term=${encodeURIComponent(q)}&media=tvShow&limit=8&country=us`)
        .then(r => (r.ok ? r.json() : { results: [] }))
        .then(d => ((d && d.results) || []).map(x => ({
          title: itunesSeriesTitle(x.collectionName || x.trackName || ''),
          cover: (x.artworkUrl100 || '').replace(/\/\d+x\d+bb/, '/300x300bb'),
          meta: [x.releaseDate ? `${String(x.releaseDate).slice(0, 4)}년` : '', x.artistName || ''].filter(Boolean).join(' · ')
        })).filter(x => x.title)).catch(() => []);
    }
    const seen = new Set();
    const qn = normTitle(q);
    const words = q.toLowerCase().split(/\s+/).map(normTitle).filter(w => w && w.length >= 2);
    const relevant = t => {
      const n = normTitle(t);
      if (!n) return false;
      if (qn && n.includes(qn)) return true;
      if (words.length) return words.every(w => n.includes(w));
      return false;
    };
    const all = tv.concat(itunes).filter(x => {
      const n = normTitle(x.title);
      if (!n || seen.has(n)) return false;
      seen.add(n);
      return true;
    });
    items = all.filter(x => relevant(x.title)).slice(0, 8);
    if (!items.length) items = all.slice(0, 3);   /* 번역된 제목 등으로 걸러졌으면 TVmaze 상위 결과라도 */
  } catch (e) { items = []; }
  if (!ui.streamOnline || ui.streamOnline.q !== q) return;   /* 그사이 검색어가 바뀜 */
  ui.streamOnline = { q, state: items.length ? 'done' : 'empty', items };
  paintStreamResults();
}

/* 제목·표지를 customVideos 에 등록하고 최근 목록에 올린다 (이미 있으면 재사용) */
function registerStreamVideo(title, cover, stage, extra) {
  const t = (title || '').trim();
  if (!t) return null;
  const o = extra || {};
  Store.state.customVideos = Store.state.customVideos || [];
  let rec = Store.state.customVideos.find(x => x.title === t);
  if (!rec) {
    rec = { id: 'cv_' + Date.now().toString(36), title: t, stage: stage || '', cover: cover || '', minutes: o.minutes || 30 };
    Store.state.customVideos.push(rec);
  } else {
    if (cover && !rec.cover) rec.cover = cover;
    if (stage) rec.stage = stage;
    if (o.minutes) rec.minutes = o.minutes;
  }
  if (o.kind != null) rec.categories = o.kind ? [o.kind] : (rec.categories || []);
  Store.state.recentVideos = Store.state.recentVideos || { eunwoo: [], jiu: [] };
  const rv = (Store.state.recentVideos[ui.bugWho] || []).filter(x => x.title !== t && x.id !== rec.id);
  rv.unshift({ id: rec.id, title: t, stage: rec.stage || '', cover: rec.cover || '', minutes: rec.minutes || 30 });
  Store.state.recentVideos[ui.bugWho] = rv.slice(0, 12);
  Store.save();
  return rec;
}

/* 2027-01-02: 검색으로 찾은 영상은 바로 등록되지 않는다 — 새 영상 등록 폼에 제목·표지만 채워 주고,
   단계(JD1~JD10)를 골라 [등록]을 눌러야 내 영상(customVideos)·최근 목록에 들어간다 */
ui.newVideoCover = '';
ui.newVideoPickTitle = '';
function syncNewVideoForm() {
  const titleEl = $('#bugNewVideoTitle'), stageEl = $('#bugNewVideoStage'), hint = $('#bugNewVideoHint'), btn = $('#btnAddCustomVideo');
  const t = titleEl ? titleEl.value.trim() : '';
  const stage = stageEl ? stageEl.value : '';
  if (btn) btn.classList.toggle('nv-ready', !!(t && stage));
  if (hint) {
    if (!t) hint.textContent = '영상 제목을 적어 주세요.';
    else if (!stage) hint.textContent = '단계(JD1~JD10)를 고르면 등록할 수 있어요.';
    else hint.textContent = `[${stage}] ${t} — [등록]을 누르면 내 영상으로 등록돼요.`;
  }
}
function openNewVideoForm(pre) {
  const box = $('#bugStreamNewVideoBox');
  if (!box) return;
  const p = pre || {};
  const titleEl = $('#bugNewVideoTitle');
  const stageEl = $('#bugNewVideoStage');
  const kindEl = $('#bugNewVideoKind');
  const minEl = $('#bugNewVideoMin');
  box.hidden = false;
  if (p.title != null && titleEl) titleEl.value = p.title;
  if (p.cover != null) ui.newVideoCover = p.cover || '';
  if (stageEl) stageEl.value = '';
  if (kindEl) kindEl.value = '';
  if (minEl) minEl.value = '';
  syncNewVideoForm();
  try { box.scrollIntoView({ behavior: 'smooth', block: 'center' }); } catch (e) {}
  try { (stageEl || titleEl).focus({ preventScroll: true }); } catch (e) {}
}
function closeNewVideoForm() {
  const box = $('#bugStreamNewVideoBox');
  if (box) box.hidden = true;
  ui.newVideoCover = '';
  if (ui.newVideoPickTitle) { ui.newVideoPickTitle = ''; paintStreamResults(); }
}

window.streamRegisterQuick = function() {
  const q = ($('#bugStreamQ') ? $('#bugStreamQ').value.trim() : '');
  if (!q) { toast('영상 제목을 적어 주세요'); return; }
  openNewVideoForm({ title: q, cover: '' });
};

/* 온라인 결과 카드를 누르면 등록하지 않고 — 새 영상 등록 폼에 제목·표지만 채운다 (단계 선택 + [등록] 필요) */
window.streamRegisterOnline = function(i) {
  const it = ui.streamOnline && ui.streamOnline.items && ui.streamOnline.items[i];
  if (!it) return;
  ui.newVideoPickTitle = it.title;
  paintStreamResults();
  openNewVideoForm({ title: it.title, cover: it.cover || '' });
};

/* ---------- 흘려듣기: 고른 영상의 상세 입력 카드 ---------- */
ui.streamDetail = ui.streamDetail || null;
ui.lastStreamMin = ui.lastStreamMin || 30;
/* 책벌레 입력 날짜 기억 — 한 번 고른 날짜를 다음 책·영상에도 유지한다.
   메모리에만 두므로 새로고침하면 todayStr()(오늘)로 돌아온다. localStorage 저장 금지! */
ui.lastBugDate = ui.lastBugDate || '';

/* 흘려듣기 단계 — 영상에 단계(JD1~JD10)가 없을 때 상세 카드에서 직접 고른다 */
const STREAM_STAGES = ['JD1', 'JD2', 'JD3', 'JD4', 'JD5', 'JD6', 'JD7', 'JD8', 'JD9', 'JD10'];

const STREAM_RATINGS = [
  { v: 5, emoji: '😍', label: '아주 재미있다' },
  { v: 4, emoji: '😊', label: '재미있다' },
  { v: 3, emoji: '🙂', label: '보통이다' },
  { v: 2, emoji: '😕', label: '재미없다' },
  { v: 1, emoji: '😞', label: '아주 재미없다' }
];

const DOW_KO = ['일요일', '월요일', '화요일', '수요일', '목요일', '금요일', '토요일'];
function dowTxt(dStr) {
  if (!dStr) return '';
  try { return DOW_KO[parseDate(dStr).getDay()]; } catch (e) { return ''; }
}
/* 2026. 12. 03 처럼 */
function fmtDot(dStr) {
  if (!dStr) return '';
  const [y, m, d] = String(dStr).split('-');
  return `${y}. ${m}. ${d}`;
}

/* 영상/오디오 제목 비교용 정규화 — 공백·대소문자·괄호(한글명)·문장부호를 무시 */
function normStreamTitle(s) {
  return String(s || '').toLowerCase()
    .replace(/\([^)]*\)|\[[^\]]*\]/g, ' ')
    .replace(/[\s_\-·:：,.!?'"“”‘’]/g, '');
}
function sameStreamTitle(a, b) {
  const na = normStreamTitle(a), nb = normStreamTitle(b);
  return !!na && !!nb && na === nb;
}

/* 이 아이의 흘려듣기 기록 횟수 (영상 기록 + 오디오 기록) — '최근 1년'은 오늘 포함 365일
   2027-01-02: target({id,title})을 주면 '그 영상/오디오'만 카운트한다 (한글책·영어책·집중듣기와 동일).
   같은 영상 id 우선, id가 없는 예전 기록은 정규화 제목으로 매칭한다. */
function streamLogStats(who, target) {
  let total = 0, thisYear = 0, recent = '';
  const cut = recentYearCutoff();
  const t = target || null;
  const tId = t ? (t.id || '') : '';
  const tTitle = t ? (t.title || '') : '';
  const sameTitle = (title) => sameStreamTitle(title, tTitle);
  const isTarget = (id, title) => {
    if (!t) return true;
    if (tId && id) return id === tId;
    return sameTitle(title);
  };
  const addRec = (d) => {
    const ds = d || '';
    total++;
    if (ds >= cut) thisYear++;
    if (ds && ds > recent) recent = ds;
  };
  for (const n of (Store.state.notes || [])) {
    if (n.who !== who) continue;
    const st = n.items && n.items.stream;
    if (st) {
      const logs = Array.isArray(st.logs) ? st.logs : [];
      if (logs.length) {
        logs.forEach(l => { if (isTarget(l.id, l.title)) addRec(l.date || n.date); });
      } else {
        const vids = Array.isArray(st.videos) ? st.videos : [];
        if (vids.length) {
          vids.forEach(v => { if (isTarget(v.id, v.title)) addRec(n.date); });
        } else if ((st.min || 0) > 0) {
          if (!t || sameTitle(st.memo)) addRec(n.date);
        }
      }
    }
    const au = n.items && n.items.audio;
    if (au) {
      const recs = Array.isArray(au.records) ? au.records : [];
      if (recs.length) {
        recs.forEach(r => { if (isTarget('', r.title || '오디오 흘려듣기')) addRec(r.date || n.date); });
      } else if ((au.min || 0) > 0) {
        if (!t || sameTitle(au.memo) || sameTitle('오디오 흘려듣기')) addRec(n.date);
      }
    }
  }
  return { total, year: thisYear, recent };
}

window.openStreamPick = function(id) {
  const v = findVideo(id);
  if (!v) return;
  ui.streamDetail = streamDetailFrom(v);
  renderBugStreamTab();
  try { window.scrollTo({ top: 0, behavior: 'smooth' }); } catch (e) {}
};

function streamDayTotal(dateStr) {
  const note = Store.getNote(ui.bugWho, dateStr);
  return (note.items && note.items.stream && note.items.stream.min) || 0;
}

function renderStreamDetail() {
  const box = $('#bugStreamDetail');
  if (!box) return;
  const d = ui.streamDetail;
  if (!d) { box.hidden = true; box.innerHTML = ''; return; }

  const stats = streamLogStats(ui.bugWho, { id: d.id, title: d.title });
  const dayTotal = streamDayTotal(d.date);
  const meta1 = [d.category, d.minutes ? `러닝타임 ${d.minutes}분` : ''].filter(Boolean).join(' | ') || '잠수네 영어영상';
  const meta2 = [d.rating ? `등급 ${d.rating}` : '', d.year ? `${d.year}년` : ''].filter(Boolean).join(' · ');

  box.hidden = false;
  box.innerHTML = `
    <div class="bug-title-row sd-head">
      <div class="bug-title"><span class="teal-sq">■</span> <b>흘려듣기 입력</b></div>
      <div class="sd-stats">흘듣기록 총 <b>${stats.total}회</b> <span>(최근 1년 ${stats.year}회${stats.recent ? `, 최근 ${fmtDot(stats.recent)}` : ''})</span></div>
    </div>

    <div class="card sd-card">
      <div class="sd-video">
        <div class="sd-cover">${videoCoverImg(d)}</div>
        <div class="sd-info">
          <div class="sd-vtitle">${d.stage ? `<span class="badge-level">${esc(d.stage)}</span> ` : ''}<b>${esc(d.title)}</b></div>
          <div class="sd-meta">${esc(meta1)}</div>
          ${meta2 ? `<div class="sd-meta">${esc(meta2)}</div>` : ''}
        </div>
      </div>

      ${(!d.stage || isCustomVideo(d)) ? `
      <div class="sd-sec sd-stage-sec" id="bugStreamDetailStageSec">
        <span class="sd-label">단계</span>
        <div class="sd-stage-row" id="bugStreamDetailStages">
          <button type="button" class="sd-stage-chip${d.stage ? '' : ' on'}" data-stage="">단계 없음</button>
          ${STREAM_STAGES.map(s => `<button type="button" class="sd-stage-chip${d.stage === s ? ' on' : ''}" data-stage="${s}">${s}</button>`).join('')}
        </div>
        <p class="sd-hint" id="bugStreamDetailStageHint">${d.stage
          ? '단계를 바꾸면 흘려듣기 목록·통계에도 그 단계로 남아요.'
          : '<b>이 영상은 단계가 없어요.</b> 고르면 흘려듣기 목록·통계에 그 단계로 남아요.'}</p>
      </div>` : ''}

      <div class="sd-sec">
        <div class="sd-time-row sd-hm-row">
          <div class="min-field sd-min sd-hm" role="group" aria-label="흘려듣기 시간">
            <input type="number" id="bugStreamDetailHour" inputmode="numeric" min="0" max="99" step="1" value="${Math.floor((d.min || 0) / 60)}" aria-label="흘려듣기 시간"><span class="unit">시간</span>
            <input type="number" id="bugStreamDetailMin" inputmode="numeric" min="0" max="59" step="1" value="${(d.min || 0) % 60}" aria-label="흘려듣기 분"><span class="unit">분</span>
          </div>
          <div class="sd-quick" id="bugStreamDetailQuick">
            <button type="button" data-add="1">1분</button>
            <button type="button" data-add="5">5분</button>
            <button type="button" data-add="15">15분</button>
            <button type="button" data-add="30">30분</button>
            <button type="button" data-add="60">1시간</button>
            <button type="button" class="sd-fix" id="btnStreamDetailFix">정정</button>
          </div>
        </div>
      </div>

      <div class="sd-sec sd-date-sec">
        <span class="sd-label">흘려듣기한 날짜</span>
        <input type="date" id="bugStreamDetailDate" class="input small sd-date" value="${d.date}" max="2099-12-31">
        <span class="sd-dow" id="bugStreamDetailDow">${dowTxt(d.date)}</span>
        <button type="button" class="sd-today" id="btnStreamDetailToday" aria-pressed="false">오늘</button>
      </div>
      <p class="sd-hint" id="bugStreamDetailHint"></p>

      <div class="sd-actions">
        <button class="btn" id="btnStreamDetailCancel">취소</button>
        <button class="btn primary" id="btnStreamDetailSave">입력하기</button>
      </div>
    </div>`;

  wireStreamDetail();
  syncStreamDetailDateUI();
  updateStreamDetailHint();
}

/* 상세 카드에서 고른 단계 — 등록 정보(customVideos)·최근 목록(recentVideos)에 바로 저장하고
   화면 배지도 그 자리에서 바꾼다. 입력하기를 누르면 기록(logs)·학습노트에도 이 단계가 들어간다. */
function setStreamDetailStage(stage) {
  const d = ui.streamDetail;
  if (!d) return;
  const next = stage || '';
  d.stage = next;

  // 내가 등록한 영상이면 등록 정보에도 남긴다
  const cv = customVideos().find(x => (d.id && x.id === d.id) || (d.title && x.title === d.title));
  if (cv) cv.stage = next;

  // 최근 흘려듣기 목록(은우·지우)에서 같은 영상의 단계도 함께 바꾼다
  const rv = Store.state.recentVideos = Store.state.recentVideos || { eunwoo: [], jiu: [] };
  for (const who of Object.keys(rv)) {
    for (const x of (rv[who] || [])) {
      if ((d.id && x.id === d.id) || (d.title && x.title === d.title)) x.stage = next;
    }
  }
  Store.save();

  const row = $('#bugStreamDetailStages');
  if (row) $$('button[data-stage]', row).forEach(b => b.classList.toggle('on', (b.dataset.stage || '') === next));

  const titleEl = $('.sd-vtitle');
  if (titleEl) {
    const badge = titleEl.querySelector('.badge-level');
    if (next) {
      if (badge) badge.textContent = next;
      else {
        const b = document.createElement('span');
        b.className = 'badge-level';
        b.textContent = next;
        titleEl.insertBefore(b, titleEl.firstChild);
        titleEl.insertBefore(document.createTextNode(' '), b.nextSibling);
      }
    } else if (badge) {
      const sib = badge.nextSibling;
      badge.remove();
      if (sib && sib.nodeType === 3 && !sib.textContent.trim()) sib.remove();
    }
  }

  const hint = $('#bugStreamDetailStageHint');
  if (hint) {
    hint.innerHTML = next
      ? '단계를 바꾸면 흘려듣기 목록·통계에도 그 단계로 남아요.'
      : '<b>이 영상은 단계가 없어요.</b> 고르면 흘려듣기 목록·통계에 그 단계로 남아요.';
  }
  toast(next ? `단계 ${next}로 저장했어요` : '단계 없음으로 저장했어요');
}

/* 흘려듣기한 날짜 — 오늘 ↔ 어제 토긇 버튼 상태 맞추기 */
function yesterdayStr() {
  const d = new Date();
  d.setDate(d.getDate() - 1);
  return todayStr(d);
}

/* 잠수네 방식 — 버튼에는 '누르면 바뀔 날짜': 오늘이면 '어제', 어제·다른 날짜면 '오늘' (2027-01-01) */
function syncStreamDetailDateUI() {
  const d = ui.streamDetail;
  if (!d) return;
  const isToday = d.date === todayStr();
  const isYday = d.date === yesterdayStr();
  const dateEl = $('#bugStreamDetailDate');
  if (dateEl && dateEl.value !== d.date) dateEl.value = d.date;
  const sec = $('#bugStreamDetail .sd-date-sec');
  if (sec) sec.classList.toggle('yday', isYday);
  const dow = $('#bugStreamDetailDow');
  if (dow) dow.textContent = dowTxt(d.date);
  const btn = $('#btnStreamDetailToday');
  if (btn) {
    btn.textContent = isToday ? '어제' : '오늘';
    btn.classList.toggle('yday', isYday);
    btn.setAttribute('aria-pressed', isYday ? 'true' : 'false');
    btn.title = isToday ? '누르면 어제 날짜로 바뀝니다' : '누르면 오늘로 돌아갑니다';
  }
}

function updateStreamDetailHint() {
  const d = ui.streamDetail;
  const hint = $('#bugStreamDetailHint');
  if (!d || !hint || !$('#bugStreamDetailMin')) return;
  const add = hmReadMin('#bugStreamDetailHour', '#bugStreamDetailMin');
  d.min = add;
  const dayTotal = streamDayTotal(d.date);
  const dayTxt = d.date === todayStr() ? '오늘' : (d.date === yesterdayStr() ? '어제' : fmtKDate(d.date));
  hint.innerHTML = `${dayTxt} <b>${fmtHM(dayTotal)}</b> → 입력하면 <b>${fmtHM(dayTotal + add)}</b>`;
}

function wireStreamDetail() {
  ['#bugStreamDetailHour', '#bugStreamDetailMin'].forEach(sel => {
    const el = $(sel);
    if (!el) return;
    el.oninput = () => updateStreamDetailHint();
    el.addEventListener('keydown', e => {
      if (e.key === 'Enter') { e.preventDefault(); saveStreamDetail(); }
    });
  });
  const quick = $('#bugStreamDetailQuick');
  if (quick) {
    quick.onclick = (e) => {
      const btn = e.target.closest('button');
      if (!btn) return;
      if (btn.id === 'btnStreamDetailFix') {
        hmWriteMin('#bugStreamDetailHour', '#bugStreamDetailMin', 0);
        updateStreamDetailHint();
        return;
      }
      const add = parseInt(btn.dataset.add, 10) || 0;
      const cur = hmReadMin('#bugStreamDetailHour', '#bugStreamDetailMin');
      hmWriteMin('#bugStreamDetailHour', '#bugStreamDetailMin', cur + add);
      updateStreamDetailHint();
    };
  }
  const stageRow = $('#bugStreamDetailStages');
  if (stageRow) {
    stageRow.onclick = (e) => {
      const btn = e.target.closest('button[data-stage]');
      if (!btn) return;
      setStreamDetailStage(btn.dataset.stage || '');
    };
  }
  const dateEl = $('#bugStreamDetailDate');
  if (dateEl) {
    dateEl.onchange = () => {
      if (!dateEl.value) return;
      ui.streamDetail.date = dateEl.value;
      ui.lastBugDate = ui.streamDetail.date;
      syncStreamDetailDateUI();
      updateStreamDetailHint();
    };
  }
  $('#btnStreamDetailToday') && ($('#btnStreamDetailToday').onclick = () => {
    const d = ui.streamDetail;
    if (!d) return;
    /* 오늘이면 → 어제, 그 밖(어제·다른 날짜)이면 → 오늘 */
    d.date = d.date === todayStr() ? yesterdayStr() : todayStr();
    ui.lastBugDate = d.date;
    syncStreamDetailDateUI();
    updateStreamDetailHint();
  });
  $('#btnStreamDetailCancel') && ($('#btnStreamDetailCancel').onclick = () => closeStreamPick());
  $('#btnStreamDetailSave') && ($('#btnStreamDetailSave').onclick = () => saveStreamDetail());
}

window.closeStreamPick = function() {
  ui.streamDetail = null;
  renderBugStreamTab();
  try { window.scrollTo({ top: 0, behavior: 'smooth' }); } catch (e) {}
};

window.saveStreamDetail = function() {
  const d = ui.streamDetail;
  if (!d) return;
  const min = hmReadMin('#bugStreamDetailHour', '#bugStreamDetailMin');
  if (!(min > 0)) {
    toast('몇 분 봤는지 적어 주세요');
    const tgt = $('#bugStreamDetailMin') || $('#bugStreamDetailHour');
    if (tgt) { try { tgt.focus(); tgt.select(); } catch (e) {} }
    return;
  }
  const rate = d.rate || 0;
  const dateStr = d.date || todayStr();
  const total = addStreamLog(d, min, dateStr, rate);
  ui.lastStreamMin = min;
  ui.streamDetail = null;
  renderBugStreamTab();
  const dateTxt = dateStr === todayStr() ? '오늘' : fmtKDate(dateStr);
  toast(`📺 ${d.title} ${min}분 기록 · ${dateTxt}`, 3400);
  try { window.scrollTo({ top: 0, behavior: 'smooth' }); } catch (e) {}
};

/* 영상 흘려듣기 기록 한 건 — 날짜별 note.items.stream 에 쌓는다 */
function addStreamLog(v, addMin, dateStr, rate) {
  const date = dateStr || todayStr();
  const note = Store.getNote(ui.bugWho, date);
  note.items = note.items || {};
  note.items['stream'] = note.items['stream'] || { min: 0, memo: '', videos: [] };
  const it = note.items['stream'];
  const label = v.stage ? `[${v.stage}] ${v.title}` : v.title;
  it.min = (it.min || 0) + addMin;
  it.memo = appendMemoOnce(it.memo, label);
  it.videos = it.videos || [];
  const prev = it.videos.find(x => (v.id && x.id === v.id) || x.title === v.title);
  if (prev) {
    prev.min = (prev.min || 0) + addMin;
    prev.lastMin = addMin;
    prev.cover = prev.cover || v.cover || null;
    prev.stage = prev.stage || v.stage || '';
    if (rate) prev.rate = rate;
  } else {
    it.videos.push({ id: v.id, title: v.title, stage: v.stage || '', cover: v.cover || '', min: addMin, lastMin: addMin, rate: rate || 0 });
  }
  it.logs = Array.isArray(it.logs) ? it.logs : [];
  it.logs.unshift({
    rid: 'sl_' + Date.now().toString(36) + Math.random().toString(36).slice(2, 5),
    date, id: v.id || '', title: v.title, stage: v.stage || '', cover: v.cover || '',
    min: addMin, rate: rate || 0, ts: Date.now()
  });
  Store.saveNote(ui.bugWho, date, note.items);

  // 최근 흘려듣기 목록 맨 앞으로 (커버도 함께 저장)
  Store.state.recentVideos = Store.state.recentVideos || { eunwoo: [], jiu: [] };
  let rv = Store.state.recentVideos[ui.bugWho] || [];
  rv = rv.filter(x => (v.id ? x.id !== v.id : x.title !== v.title));
  rv.unshift({ id: v.id, title: v.title, stage: v.stage || '', cover: v.cover || '', minutes: addMin });
  Store.state.recentVideos[ui.bugWho] = rv.slice(0, 12);
  Store.save();
  return it.min;
}

/* ---------- 오디오 흘려듣기 (영상 없이 분만 기록) ---------- */
function audioDayTotal(dateStr) {
  const note = Store.getNote(ui.bugWho, dateStr);
  return (note.items && note.items.audio && note.items.audio.min) || 0;
}

function renderAudioPanel() {
  const panel = $('#bugAudioPanel');
  if (!panel) return;
  const today = todayStr();
  const cur = audioDayTotal(today);
  const meta = $('#bugAudioPanelMeta');
  if (meta) meta.innerHTML = `${whoName(ui.bugWho)} · 오늘 오디오 흘려듣기 <b>${fmtHM(cur)}</b>`;
  const input = $('#bugAudioMinInput');
  const val = parseInt(input ? input.value : '', 10);
  const add = isNaN(val) || val < 0 ? 0 : val;
  const hint = $('#bugAudioHint');
  if (hint) hint.innerHTML = `오늘 <b>${fmtHM(cur)}</b> → 기록하면 <b>${fmtHM(cur + add)}</b>`;
  $$('#bugAudioPresets .min-preset').forEach(x => x.classList.toggle('on', parseInt(x.dataset.min, 10) === add));
}

window.openAudioPanel = function() {
  const panel = $('#bugAudioPanel');
  if (!panel) return;
  panel.hidden = false;
  renderAudioPanel();
  const input = $('#bugAudioMinInput');
  if (input) { try { input.focus({ preventScroll: true }); } catch (e) {} }
  try { panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); } catch (e) {}
};

window.closeAudioPanel = function() {
  const panel = $('#bugAudioPanel');
  if (panel) panel.hidden = true;
};

window.saveAudioStream = function() {
  const input = $('#bugAudioMinInput');
  const min = parseInt(input ? input.value : '', 10);
  if (!(min > 0)) {
    toast('몇 분 들었는지 적어 주세요');
    if (input) { try { input.focus(); input.select(); } catch (e) {} }
    return;
  }
  const titleEl = $('#bugAudioTitle');
  const memoEl = $('#bugAudioMemo');
  const title = titleEl ? titleEl.value.trim() : '';
  const memo = memoEl ? memoEl.value.trim() : '';
  const total = addAudioLog(min, title, memo, todayStr());
  if (titleEl) titleEl.value = '';
  if (memoEl) memoEl.value = '';
  renderBugStreamTab();
  toast(`📻 오디오 흘려듣기 ${min}분 기록 · 오늘 ${fmtHM(total)}`, 3200);
};

/* 오디오 흘려듣기 기록 한 건 — 학습노트의 '오디오 흘려듣기'와 같은 저장소(items.audio) */
function addAudioLog(min, title, memo, dateStr) {
  const date = dateStr || todayStr();
  const note = Store.getNote(ui.bugWho, date);
  note.items = note.items || {};
  note.items['audio'] = note.items['audio'] || { min: 0, memo: '' };
  const it = note.items['audio'];
  it.min = (it.min || 0) + min;
  it.memo = appendMemoOnce(it.memo, title || '오디오 흘려듣기');
  it.records = Array.isArray(it.records) ? it.records : [];
  it.records.unshift({
    rid: 'al_' + Date.now().toString(36) + Math.random().toString(36).slice(2, 5),
    date, title: title || '', memo: memo || '', min, ts: Date.now()
  });
  Store.saveNote(ui.bugWho, date, note.items);
  return it.min;
}

window.pickStreamVideoObj = function(id) { openStreamPick(id); };

window.addCustomVideo = function() {
  const titleEl = $('#bugNewVideoTitle');
  const title = titleEl ? titleEl.value.trim() : '';
  const stageEl = $('#bugNewVideoStage');
  const stage = stageEl ? stageEl.value : '';
  if (!title) {
    toast('영상 제목을 적어 주세요');
    if (titleEl) { try { titleEl.focus(); } catch (e) {} }
    return;
  }
  if (!stage) {
    toast('단계(JD1~JD10)를 선택해 주세요');
    if (stageEl) { try { stageEl.focus(); } catch (e) {} }
    return;
  }
  const kind = ($('#bugNewVideoKind') || {}).value || '';
  const mins = parseInt(($('#bugNewVideoMin') || {}).value, 10);
  const rec = registerStreamVideo(title, ui.newVideoCover || '', stage, { kind, minutes: mins > 0 ? mins : 0 });
  if (!rec) return;
  if (titleEl) titleEl.value = '';
  if (stageEl) stageEl.value = '';
  const kd = $('#bugNewVideoKind'); if (kd) kd.value = '';
  const mn = $('#bugNewVideoMin'); if (mn) mn.value = '';
  closeNewVideoForm();
  renderBugStreamTab();
  openStreamPick(rec.id);
  toast(`'${title}' 영상 등록 · 몇 분 봤는지 적어 주세요`);
};

/* ============================================================ 포트폴리오 학습노트 (달력 · 책벌레 자동 연동) */
/* 책벌레 기록과 자동으로 연동되는 핵심 과목 4개 — 어느 버전에나 들어가며 숨길 수 없다 */
/* 책·영상 입력은 책벌레 탭 전용 — 포트폴리오에서는 책벌레 기록을 보여 주기만 한다. */
const PF_LOCKED_SUBS = new Set(['video', 'engListen', 'engRead', 'koreanRead']);
const PF_FIXED_SUBJECTS = [
  { id: 'video',      name: '영어 > 흘려듣기',       short: '흘려듣기',      group: 'english', locked: true },
  { id: 'engListen',  name: '영어 > 집중듣기',       short: '집중듣기',      group: 'english', locked: true },
  { id: 'engRead',    name: '영어 > 영어책읽기',     short: '영어책',        group: 'english', locked: true, books: 'eng' },
  { id: 'koreanRead', name: '한글책읽기',            short: '한글책',        group: 'other',   locked: true, books: 'ko' }
];

/* 아이별 기본 과목 — 은우는 마지막이 피아노, 지우는 마지막이 바이올린 (2027-01-01) */
const PF_BASE_DIRECT = [
  { id: 'engWorkbook', name: '영어 > 영어워크북', group: 'english' },
  { id: 'math',        name: '수학',              group: 'other' },
  { id: 'exercise',    name: '운동',              group: 'other' }
];
const PF_DEFAULT_FIRST_DATE = '2000-01-01';   /* 첫 버전 — 모든 지난 날짜에 적용 */

function pfShortName(name) {
  return String(name || '').replace(/^영어\s*>\s*/, '').trim() || String(name || '').trim();
}

/* 아이별 기본 과목 목록 (기존 기록은 subId 로 남아 있어 그대로 보인다) */
function pfDefaultSubjectsFor(who) {
  const list = [
    { ...PF_FIXED_SUBJECTS[0] },
    { ...PF_FIXED_SUBJECTS[1] },
    { ...PF_FIXED_SUBJECTS[2] },
    { ...PF_BASE_DIRECT[0] },
    { ...PF_FIXED_SUBJECTS[3] },
    { ...PF_BASE_DIRECT[1] },
    { ...PF_BASE_DIRECT[2] },
    who === 'jiu' ? { id: 'violin', name: '바이올린', group: 'other' }
                  : { id: 'piano',  name: '피아노',   group: 'other' }
  ];
  /* 예전 설정 탭에서 직접 추가해 둔 과목(x_…)이 있으면 두 아이 모두 맨 뒤에 이어 둔다 */
  const legacy = Store.state && Array.isArray(Store.state.pfSubjects) ? Store.state.pfSubjects : [];
  const known = ['engWorkbook', 'math', 'exercise', 'piano', 'violin'];
  for (const s of legacy) {
    if (!s || !s.id || known.indexOf(s.id) >= 0) continue;
    if (list.some(x => x.id === s.id || x.name === s.name)) continue;
    list.push({ id: s.id, name: String(s.name || s.id), group: s.group === 'english' ? 'english' : 'other' });
  }
  return list;
}

/* 포트폴리오 과목 설정 저장소 — { eunwoo: [{ effectiveFrom, ts, subjects }], jiu: [...] }
   저장값이 없으면 기본 버전(2000-01-01)을 만들어 준다. */
function pfSubjectStore() {
  const st = Store.state;
  if (!st.pfSubjectVersions || typeof st.pfSubjectVersions !== 'object' || Array.isArray(st.pfSubjectVersions)) {
    st.pfSubjectVersions = {};
  }
  for (const who of ['eunwoo', 'jiu']) {
    let arr = st.pfSubjectVersions[who];
    if (!Array.isArray(arr)) arr = [];
    arr = arr.filter(v => v && v.effectiveFrom && Array.isArray(v.subjects));
    if (!arr.length) {
      arr = [{ effectiveFrom: PF_DEFAULT_FIRST_DATE, ts: 0, subjects: pfDefaultSubjectsFor(who) }];
    }
    arr.sort((a, b) => String(a.effectiveFrom).localeCompare(String(b.effectiveFrom)));
    st.pfSubjectVersions[who] = arr;
  }
  return st.pfSubjectVersions;
}

/* 고른 날짜에 적용되는 과목 목록 — effectiveFrom <= date 인 가장 최신 버전 */
function pfSubjectsOn(who, date) {
  const store = pfSubjectStore();
  const ds = date || todayStr();
  const vers = store[who] || [];
  let pick = null;
  for (const v of vers) {
    if (v.effectiveFrom <= ds && (!pick || v.effectiveFrom > pick.effectiveFrom)) pick = v;
  }
  if (!pick && vers.length) pick = vers[0];
  const subs = pick ? pick.subjects : pfDefaultSubjectsFor(who);
  return subs.map(s => ({
    ...s,
    name: String(s.name || '').trim() || s.id,
    short: pfShortName(s.name),
    group: s.group === 'english' ? 'english' : 'other',
    locked: PF_LOCKED_SUBS.has(s.id)
  }));
}

/* 지금 화면(ui.pfWho · ui.pfDate)에 적용되는 과목 */
function pfSubjects(date) {
  return pfSubjectsOn(ui.pfWho || 'eunwoo', date || ui.pfDate || todayStr());
}

/* 여러 날짜(주간 표 등)에 걸친 과목 합집합 — 날짜 오름차순으로 훑어 최신 이름·순서를 쓴다 */
function pfSubjectsForRange(who, days) {
  const map = new Map();
  const order = [];
  for (const ds of days) {
    for (const s of pfSubjectsOn(who, ds)) {
      if (!map.has(s.id)) { map.set(s.id, { ...s }); order.push(s.id); }
      else { const cur = map.get(s.id); cur.name = s.name; cur.short = s.short; cur.group = s.group; cur.books = s.books; }
    }
  }
  return order.map(id => map.get(id));
}

/* 그 날짜에 그 과목이 영어 영역인지 (날짜 버전 기준, 없으면 최신 정보) */
function pfGroupOn(who, date, subId) {
  const list = pfSubjectsOn(who, date);
  const hit = list.find(s => s.id === subId);
  if (hit) return hit.group;
  const meta = pfAllSubjectMeta(who).find(s => s.id === subId);
  return meta ? meta.group : 'other';
}

/* 통계용 — 아이의 모든 버전에 등장한 과목(최신 버전 순서 → 예전에만 있던 과목). 숨긴 과목도 옛 기록 합산용으로 남는다 */
function pfAllSubjectMeta(who) {
  const store = pfSubjectStore();
  const vers = (store[who] || []).slice().sort((a, b) => String(a.effectiveFrom).localeCompare(String(b.effectiveFrom)));
  const map = new Map();
  for (const v of vers) {
    for (const s of v.subjects) {
      if (!s || !s.id) continue;
      map.set(s.id, {
        id: s.id, name: String(s.name || '').trim() || s.id,
        short: pfShortName(s.name) || s.id,
        group: s.group === 'english' ? 'english' : 'other'
      });
    }
  }
  const out = [];
  const seen = new Set();
  const latest = vers.length ? vers[vers.length - 1].subjects : [];
  for (const s of latest) { if (map.has(s.id) && !seen.has(s.id)) { out.push({ ...map.get(s.id) }); seen.add(s.id); } }
  for (const v of vers) for (const s of v.subjects) {
    if (map.has(s.id) && !seen.has(s.id)) { out.push({ ...map.get(s.id) }); seen.add(s.id); }
  }
  return out;
}

/* 통계에서 쓰는 과목 목록 + 예전 기록에만 남은 과목(오디오 흘려듣기 등) */
function pfStatsMeta(who, notes) {
  const metas = pfAllSubjectMeta(who);
  const ids = new Set(metas.map(s => s.id));
  const extra = new Map();
  for (const n of (notes || [])) {
    const pf = (n && n.pfItems) || {};
    for (const k in pf) {
      if (ids.has(k) || extra.has(k)) continue;
      if (!(pfMinOf(pf[k]) > 0)) continue;
      const legacy = NOTE_SUBJECTS.find(s => s.id === k);
      extra.set(k, { id: k, name: legacy ? legacy.name : k, short: pfShortName(legacy ? legacy.name : k), group: legacy ? legacy.group : 'other' });
    }
  }
  return metas.concat([...extra.values()]);
}

/* 오늘 날짜로 새 과목 버전을 저장 — 그전 날짜 버전은 그대로 남는다 */
function pfSaveSubjectVersion(who, list) {
  const eff = todayStr();
  const clean = [];
  const seen = new Set();
  for (const s of (list || [])) {
    const id = String(s && s.id || '').trim();
    const name = String(s && s.name || '').trim();
    if (!id || !name || seen.has(id)) continue;
    seen.add(id);
    const item = { id, name, group: s.group === 'english' ? 'english' : 'other' };
    if (PF_LOCKED_SUBS.has(id)) item.locked = true;
    if (s.books) item.books = s.books;
    clean.push(item);
  }
  const store = pfSubjectStore();
  let vers = (store[who] || []).filter(v => v.effectiveFrom !== eff);
  vers.push({ effectiveFrom: eff, ts: Date.now(), subjects: clean });
  vers.sort((a, b) => String(a.effectiveFrom).localeCompare(String(b.effectiveFrom)));
  /* 직전 버전과 완전히 같으면 새 버전을 만들지 않는다 */
  if (vers.length >= 2) {
    const cur = vers[vers.length - 1], prev = vers[vers.length - 2];
    if (JSON.stringify(cur.subjects) === JSON.stringify(prev.subjects)) vers = vers.slice(0, -1);
  }
  store[who] = vers;
  Store.save();
  return vers;
}

/* 2027-01-01: 2027년 기준 학년 — 은우 초4 · 지우 초2 (실제 학년도는 2026학년도 초3/초1 → 2027학년도 초4/초2 로 gradeText() 가 계산) */
const PF_WHO = {
  eunwoo: { nick: '은우', grade: '초4', name: '천은우' },
  jiu: { nick: '지우', grade: '초2', name: '천지우' }
};

ui.pfMode = ui.pfMode || 'write';

let pfWorking = null;       /* 지금 입력 중인 학습노트 값 */
let pfDirty = false;        /* 임시저장에 아직 안 담긴 변경이 있는지 */
let pfDraftTimer = null;

function pfPad(n) { return String(n).padStart(2, '0'); }
function pfMonthDay(dStr) { const d = parseDate(dStr); return `${d.getMonth() + 1}/${d.getDate()}`; }
function pfBarDate(dStr) {
  const d = parseDate(dStr);
  const dow = ['일', '월', '화', '수', '목', '금', '토'][d.getDay()];
  return `${d.getMonth() + 1}/${d.getDate()}(${dow})`;
}
function pfClone(o) { return JSON.parse(JSON.stringify(o || {})); }
function pfMinOf(it) { return Math.max(0, Math.round((it && it.min) || 0)); }
function pfHasValue(it) {
  return !!it && (pfMinOf(it) > 0 || !!String(it.memo || '').trim() ||
    (it.books || []).length > 0 || (it.videos || []).length > 0);
}

/* 책벌레(note.items)에 기록된 과목별 분 */
function pfBugMinutes(note, subId) {
  const items = (note && note.items) || {};
  const pick = (...keys) => {
    for (const k of keys) {
      const it = items[k];
      if (it && pfMinOf(it) > 0) return pfMinOf(it);
    }
    return 0;
  };
  if (subId === 'video') return pick('stream', 'video');
  if (subId === 'audio') return pick('audio', 'streamAudio');
  if (subId === 'engListen') return pick('listen', 'engListen');
  return pick(subId);
}

/* 과목 시간 — 책벌레 연동 과목(흘려듣기·집중듣기·영어책·한글책)은
   사용자가 포트폴리오에서 직접 시간을 수정해 저장(minEdited)한 값이 있으면 그 값을 우선하고,
   아직 직접 수정한 적 없는 항목만 책벌레 기록을 자동으로 쓴다 (2027-01-01). */
function pfEffMin(note, items, subId) {
  const it = (items && items[subId]) || {};
  if (!PF_LOCKED_SUBS.has(subId)) return pfMinOf(it);
  if (it.minEdited) return pfMinOf(it);
  const bugMin = pfBugMinutes(note, subId);
  if (bugMin > 0) return bugMin;
  return pfMinOf(it);
}

/* 통계·보기에서 쓰는 과목별 분: 직접 수정·저장한 값 우선, 없으면 책벌레 기록 */
function pfSubjectMin(n, subId) {
  return pfEffMin(n, (n && n.pfItems) || {}, subId);
}

function pfDayHasRecord(n) {
  const pf = (n && n.pfItems) || {};
  for (const k in pf) if (pfHasValue(pf[k])) return true;
  const items = (n && n.items) || {};
  for (const k in items) if (pfMinOf(items[k]) > 0) return true;
  /* 책벌레에서 책만 읽고 시간 기록이 없는 날도 기록일로 본다 */
  if (n && n.who && n.date && getNoteBooks(n.who, n.date).total > 0) return true;
  return false;
}

/* 책벌레 기록을 포트폴리오 학습노트에 자동으로 합쳐 보여 준다 (2027-01-01 — '책벌레 불러오기' 버튼 없이).
   사용자가 직접 쓴 학습노트 값(pfItems: 과목 시간·메모·도서)은 그대로 두고, 책벌레 연동 과목
   (흘려듣기·집중듣기·영어책읽기·한글책읽기)의 빈 시간·메모·도서만 책벌레 기록으로 채운다.
   저장된 데이터는 바꾸지 않고 화면에 보여 줄 값만 계산한다. */
function pfMergedItems(note) {
  const pf = pfClone((note && note.pfItems) || {});
  const nb = getNoteBooks(note && note.who, note && note.date);
  const asBook = b => ({ id: b.id, title: b.title, level: b.level || '', cover: b.cover || null });
  for (const s of PF_FIXED_SUBJECTS) {
    const it = pf[s.id] || (pf[s.id] = { min: 0, memo: '' });
    const bug = pfBugItem(note, s.id);
    /* 시간: 직접 수정·저장한 값(minEdited)이 있으면 그 값, 없으면 책벌레 기록 */
    const eff = pfEffMin(note, pf, s.id);
    it.min = eff;
    if (!String(it.memo || '').trim() && bug && String(bug.memo || '').trim()) it.memo = bug.memo;
    if (s.id === 'video') {
      if (bug && (bug.videos || []).length) it.videos = pfClone(bug.videos);
    } else if (s.id === 'engListen') {
      if (bug && (bug.books || []).length) it.books = pfClone(bug.books);
    } else if (s.id === 'engRead') {
      if (nb.eng.length) it.books = nb.eng.map(asBook);
    } else if (s.id === 'koreanRead') {
      if (nb.ko.length) it.books = nb.ko.map(asBook);
    }
  }
  return pf;
}

function pfGetWorking(note) {
  if (pfWorking && pfWorking.who === ui.pfWho && pfWorking.date === ui.pfDate) return pfWorking.items;
  const base = (note.draftItems && Object.keys(note.draftItems).length) ? note.draftItems : (note.pfItems || {});
  pfWorking = { who: ui.pfWho, date: ui.pfDate, items: pfClone(base) };
  pfDirty = false;
  return pfWorking.items;
}

function pfScheduleDraftSave() {
  if (!pfWorking) return;
  pfDirty = true;
  const badge = $('#pfBarDraft');
  if (badge) badge.hidden = false;
  clearTimeout(pfDraftTimer);
  pfDraftTimer = setTimeout(pfFlushDraft, 600);
}

function pfFlushDraft() {
  clearTimeout(pfDraftTimer);
  pfDraftTimer = null;
  if (!pfWorking || !pfDirty) return;
  Store.savePfDraft(pfWorking.who, pfWorking.date, pfClone(pfWorking.items));
  pfDirty = false;
}

/* 포트폴리오 책·영상 목록 — 같은 단계(stage/level)끼리 묶어서
   위에는 표지만 가로로 나란히(42×58, 한 줄 6~7장) → 바로 아래에 제목만 한 줄씩 (2027-01-01) */
function pfCoverGroupsHtml(list, kind) {
  if (!list || !list.length) return '';
  const groups = [];
  const map = new Map();
  for (const it of list) {
    const st = String((kind === 'video' ? it.stage : it.level) || '').trim();
    if (!map.has(st)) { const g = { stage: st, items: [] }; map.set(st, g); groups.push(g); }
    map.get(st).items.push(it);
  }
  return `<div class="pf-bkgroups">` + groups.map(g => `
    <div class="pf-bkgroup" data-stage="${esc(g.stage)}">
      <div class="pf-bkcovers">${g.items.map(it => `<div class="pf-bkcov" title="${esc(it.title)}">${kind === 'video' ? videoCoverImg(it) : coverImg(it)}</div>`).join('')}</div>
      <div class="pf-bktitles">${g.items.map(it => `<div class="pf-bkttl">${g.stage ? `<span class="pf-booklv">[${esc(g.stage)}]</span> ` : ''}${esc(it.title)}</div>`).join('')}</div>
    </div>`).join('') + `</div>`;
}
function pfBookStripFromBooks(books) { return pfCoverGroupsHtml(books, 'book'); }
function pfVideoStrip(videos) { return pfCoverGroupsHtml(videos, 'video'); }

/* 책벌레(note.items)에서 이 과목에 해당하는 기록 가져오기 */
function pfBugItem(note, subId) {
  const items = (note && note.items) || {};
  const keys = subId === 'video' ? ['stream', 'video']
    : subId === 'audio' ? ['audio', 'streamAudio']
    : subId === 'engListen' ? ['listen', 'engListen']
    : [subId];
  for (const k of keys) {
    const it = items[k];
    if (it && (pfMinOf(it) > 0 || (it.books || []).length || (it.videos || []).length || String(it.memo || '').trim())) return it;
  }
  return null;
}

/* 포트폴리오 — 과목 하나(쓰기 화면)의 카드.
   풀폭 제목 띠 → 작은 빨간 숫자 시간칸 + 5m·15m·30m·1h·안함·정정 한 줄 → 메모(직접 과목) → 단계별 표지 묶음 + 제목 한 줄씩.
   시간은 책벌레 연동 과목도 여기서 직접 고칠 수 있다(직접 수정한 minEdited 우선, 없으면 책벌레 기록). */
function pfTimeRowHtml(s, h, mm) {
  return `
      <div class="pf-wtime">
        <span class="pf-tbox">
          <input class="pf-in pf-h" type="number" inputmode="numeric" min="0" max="99" value="${h}"
                 data-sub="${s.id}" data-unit="h" aria-label="${esc(s.short)} 시간">
          <span class="pf-unit">h</span>
          <input class="pf-in pf-m" type="number" inputmode="numeric" min="0" max="59" value="${mm}"
                 data-sub="${s.id}" data-unit="m" aria-label="${esc(s.short)} 분">
          <span class="pf-unit">m</span>
        </span>
        <span class="pf-quick">
          <button type="button" data-quick="5" data-sub="${s.id}">5m</button>
          <button type="button" data-quick="15" data-sub="${s.id}">15m</button>
          <button type="button" data-quick="30" data-sub="${s.id}">30m</button>
          <button type="button" data-quick="60" data-sub="${s.id}">1h</button>
          <button type="button" data-zero="1" data-sub="${s.id}" class="zero">안함</button>
          <button type="button" data-fix="1" data-sub="${s.id}" class="fix">정정</button>
        </span>
      </div>`;
}

/* 2027-01-01: 책벌레 메모가 그냥 표지 묶음의 제목들(쉼표로 이은 [단계] 제목…)과 똑같으면 중복 줄로 보고 감춘다 */
function pfMemoIsTitles(memo, list) {
  let rest = String(memo || '');
  if (!rest.trim() || !list || !list.length) return false;
  let hit = 0;
  for (const it of list) {
    const t = String(it.title || '').trim();
    if (!t) continue;
    if (rest.includes(t)) { rest = rest.split(t).join(' '); hit++; }
    const st = String(it.stage || it.level || '').trim();
    if (st) rest = rest.split(`[${st}]`).join(' ');
  }
  if (!hit) return false;
  return !/[A-Za-z0-9가-힣]/.test(rest);
}

function pfWriteBlockHtml(s, it, note, nb) {
  const locked = PF_LOCKED_SUBS.has(s.id);
  const min = pfEffMin(note, { [s.id]: it }, s.id);
  const h = Math.floor(min / 60), mm = min % 60;
  const bug = locked ? pfBugItem(note, s.id) : null;
  const books = s.books === 'eng' ? nb.eng : s.books === 'ko' ? nb.ko : null;
  let strip = '';
  let stripList = [];
  if (s.id === 'video') { stripList = (bug && bug.videos) || (it && it.videos) || []; strip = pfCoverGroupsHtml(stripList, 'video'); }
  else if (s.id === 'engListen') { stripList = (bug && bug.books) || (it && it.books) || []; strip = pfCoverGroupsHtml(stripList, 'book'); }
  else if (books && books.length) { stripList = books; strip = pfCoverGroupsHtml(books, 'book'); }
  let memo = locked ? String((bug && bug.memo) || it.memo || '').trim() : '';
  /* 2027-01-01: "포폴 흘듣집들에 제목이 위에 한번 더 뜨네" — 표지 묶음 제목과 겹치는 메모 줄은 감춘다 */
  if (memo && pfMemoIsTitles(memo, stripList)) memo = '';
  return `
    <div class="pf-wblock${locked ? ' pf-locked' : ''}" data-sub="${s.id}"${locked ? ' data-linked="1"' : ''}>
      <div class="pf-whead"><span class="pf-wtitle">${esc(s.name)}</span></div>
      ${pfTimeRowHtml(s, h, mm)}
      ${locked
        ? `<div class="pf-locked-body">${memo ? `<div class="pf-lock-memo">${esc(memo)}</div>` : ''}${strip}</div>`
        : `<textarea class="pf-memo" rows="2" data-sub="${s.id}" placeholder="<${esc(s.short)}> 내용을 입력해 주세요.">${esc(it.memo || '')}</textarea>`}
    </div>`;
}

/* ---------- 달력 ---------- */
/* ---------- 포트폴리오 달력 — 공휴일·연휴 (빨간 날) ----------
   고정 양력 공휴일은 매년 같은 날, 음력·대체공휴일·선거일은 연도별 표에 적는다. */
const PF_HOLIDAY_FIXED = {
  '01-01': '신정', '03-01': '삼일절', '05-05': '어린이날', '06-06': '현충일',
  '08-15': '광복절', '10-03': '개천절', '10-09': '한글날', '12-25': '성탄절'
};
const PF_HOLIDAYS_BY_YEAR = {
  '2025': {
    '01-27': '임시공휴일', '01-28': '설날 연휴', '01-29': '설날', '01-30': '설날 연휴',
    '03-03': '삼일절 대체공휴일', '05-05': '어린이날·부처님오신날', '05-06': '어린이날 대체공휴일',
    '06-03': '대통령선거일',
    '10-05': '추석 연휴', '10-06': '추석', '10-07': '추석 연휴', '10-08': '추석 대체공휴일'
  },
  '2026': {
    '02-16': '설날 연휴', '02-17': '설날', '02-18': '설날 연휴',
    '03-02': '삼일절 대체공휴일', '05-24': '부처님오신날', '05-25': '부처님오신날 대체공휴일',
    '06-03': '지방선거일', '08-17': '광복절 대체공휴일',
    '09-24': '추석 연휴', '09-25': '추석', '09-26': '추석 연휴', '10-05': '개천절 대체공휴일'
  },
  '2027': {
    '02-06': '설날 연휴', '02-07': '설날', '02-08': '설날 연휴', '02-09': '설날 대체공휴일',
    '05-13': '부처님오신날', '08-16': '광복절 대체공휴일',
    '09-14': '추석 연휴', '09-15': '추석', '09-16': '추석 연휴',
    '10-04': '개천절 대체공휴일', '10-11': '한글날 대체공휴일', '12-27': '성탄절 대체공휴일'
  }
};

function pfHolidayName(ds) {
  const byYear = PF_HOLIDAYS_BY_YEAR[ds.slice(0, 4)];
  const md = ds.slice(5);
  if (byYear && byYear[md]) return byYear[md];
  return PF_HOLIDAY_FIXED[md] || '';
}

function renderPfCalendar() {
  const grid = $('#pfCalGrid');
  if (!grid) return;
  const y = ui.pfCalY, m = ui.pfCalM;
  const lbl = $('#pfCalMonthLabel');
  if (lbl) lbl.textContent = `${y}년 ${m}월`;

  const noted = new Set();
  (Store.listNotes(ui.pfWho) || []).forEach(fill);
  function fill(n) { if (n.date && pfDayHasRecord(n)) noted.add(n.date); }
  /* 책벌레에서 읽은 책이 있는 날 — 학습노트가 따로 없어도 달력에 표시 */
  (Store.state.reads || []).forEach(r => { if (r.who === ui.pfWho && r.date) noted.add(r.date); });

  const first = new Date(y, m - 1, 1);
  const totalDays = new Date(y, m, 0).getDate();
  const gridStart = new Date(y, m - 1, 1 - first.getDay());
  const cellCount = Math.ceil((first.getDay() + totalDays) / 7) * 7;
  const today = todayStr();
  let html = '';
  for (let i = 0; i < cellCount; i++) {
    const d = new Date(gridStart.getFullYear(), gridStart.getMonth(), gridStart.getDate() + i);
    const ds = `${d.getFullYear()}-${pfPad(d.getMonth() + 1)}-${pfPad(d.getDate())}`;
    const dow = d.getDay();
    const cls = ['pf-cal-cell'];
    if (d.getMonth() !== m - 1) cls.push('other');
    if (dow === 0) cls.push('sun');
    if (dow === 6) cls.push('sat');
    if (ds === ui.pfDate) cls.push('sel');
    else if (noted.has(ds)) cls.push('rec');
    if (ds === today && ds !== ui.pfDate) cls.push('today');
    const hol = pfHolidayName(ds);
    if (hol) cls.push('holiday');
    html += `<button type="button" class="${cls.join(' ')}" data-date="${ds}" title="${esc(hol || '')}" aria-label="${d.getMonth() + 1}월 ${d.getDate()}일${hol ? ' ' + esc(hol) : ''}">
      <span class="pf-cal-num">${d.getDate()}</span></button>`;
  }
  grid.innerHTML = html;
}

/* ---------- 학습노트 쓰기 ---------- */
function renderPfWrite(note, working) {
  const box = $('#pfWriteBody');
  if (!box) return;
  const nb = getNoteBooks(ui.pfWho, ui.pfDate);
  box.innerHTML = pfSubjects(ui.pfDate).map(s => pfWriteBlockHtml(s, working[s.id] || {}, note, nb)).join('') + `
    <div class="pf-wblock pf-memo-block" data-sub="memo">
      <div class="pf-whead"><span class="pf-wtitle">MEMO</span></div>
      <textarea class="pf-memo pf-free-memo" rows="4" data-sub="memo" placeholder="메모를 자유롭게 적어 주세요.">${esc((working.memo && working.memo.memo) || '')}</textarea>
    </div>`;
}

function pfReadRow(subId) {
  const block = document.querySelector(`.pf-wblock[data-sub="${subId}"]`);
  if (!block) return null;
  const hEl = block.querySelector('.pf-h');
  const mEl = block.querySelector('.pf-m');
  const h = Math.max(0, parseInt(hEl ? hEl.value : '0', 10) || 0);
  const m = Math.max(0, parseInt(mEl ? mEl.value : '0', 10) || 0);
  return h * 60 + m;
}

function pfSetRowInputs(subId, min) {
  const block = document.querySelector(`.pf-wblock[data-sub="${subId}"]`);
  if (!block) return;
  const hEl = block.querySelector('.pf-h');
  const mEl = block.querySelector('.pf-m');
  if (hEl) hEl.value = String(Math.floor(min / 60));
  if (mEl) mEl.value = String(min % 60);
}

/* 예전에는 연동 과목 아래 큰 시간 표시가 따로 있었지만, 이제 시간은 바로 위 시간 줄에만 보여 준다 */
function pfSyncLockedRow(subId) { /* 남겨 둘 표시 없음 — 시간 줄의 빨간 숫자가 곧 그 값 */ }

/* ---------- 학습노트 보기 ---------- */
function renderPfView(note) {
  const box = $('#pfViewBody');
  if (!box) return;
  /* 책벌레 기록을 자동으로 합친 값 — 불러오기 버튼 없이 바로 보인다 */
  const pf = pfMergedItems(note);
  let engTotal = 0, otherTotal = 0;
  /* 2027-01-02: 시간·책/영상이 모두 비어 있는(미입력) 과목은 학습노트 보기에서 아예 그리지 않는다 */
  const rowParts = [];
  for (const s of pfSubjects(note.date)) {
    const min = pfMinOf(pf[s.id]);
    const books = s.books ? ((pf[s.id] && pf[s.id].books) || []) : null;
    let strip = '';
    if (s.id === 'video') strip = pfCoverGroupsHtml(pf.video && pf.video.videos, 'video');
    else if (s.id === 'engListen') strip = pfCoverGroupsHtml(pf.engListen && pf.engListen.books, 'book');
    else if (books && books.length) strip = pfCoverGroupsHtml(books, 'book');
    if (!(min > 0) && !strip) continue;
    if (s.group === 'english') engTotal += min;
    else otherTotal += min;
    const cnt = (books && books.length > 0) ? `<span class="pf-v-count">${books.length}권</span>` : '';
    rowParts.push(`<div class="pf-vrow" data-sub="${s.id}">
      <div class="pf-whead"><span class="pf-wtitle">${esc(s.name)}</span></div>
      <div class="pf-vline">
        <span class="pf-vtime">${min > 0 ? fmtHM(min) : '<span class="muted">미입력</span>'}</span>
        ${cnt}
      </div>
      ${strip ? `<div class="pf-vbooks">${strip}</div>` : ''}
    </div>`);
  }
  const rows = rowParts.join('');
  const memoText = String((pf.memo && pf.memo.memo) || '');
  /* 2027-01-02: 메모도 비어 있으면 MEMO 칸도 숨긴다 */
  const memoRow = memoText.trim()
    ? `<div class="pf-vrow pf-vmemo" data-sub="memo">
      <div class="pf-whead"><span class="pf-wtitle">MEMO</span></div>
      <div class="pf-vmemo-text">${esc(memoText)}</div>
    </div>`
    : '';
  const hasDraft = note.draftItems && Object.keys(note.draftItems).length;
  const draftNotice = hasDraft ? '<div class="pf-draft-notice">임시저장된 내용이 있어요. <b>학습노트 쓰기</b>에서 <b>입력</b>을 누르면 통계에 반영돼요.</div>' : '';
  if (!rows && !memoRow) {
    /* 그날 모든 과목·메모가 비어 있으면 빈 표 대신 한 줄 안내만 */
    box.innerHTML = `<div class="pf-table-card pf-empty-card">${draftNotice}<p class="pf-empty-note">학습노트 기록이 없습니다.</p></div>`;
    return;
  }
  box.innerHTML = `
    <div class="pf-table-card">
      ${draftNotice}
      ${rows}
      ${memoRow}
      <div class="pf-subtotal"><span>🕒 영어 총시간 : <b>${fmtHM(engTotal)}</b></span></div>
      <div class="pf-subtotal other"><span>🕒 영어 外 총시간 : <b>${fmtHM(otherTotal)}</b></span></div>
      <div class="pf-grand-total"><span>🕒 전체 총시간 : <b>${fmtHM(engTotal + otherTotal)}</b></span></div>
    </div>`;
}

/* ---------- 화면 그리기 ---------- */
function renderPortfolio() {
  ui.pfWho = ui.pfWho || (ui.who === 'jiu' ? 'jiu' : 'eunwoo');
  ui.pfDate = ui.pfDate || todayStr();
  ui.pfMode = ui.pfMode || 'write';
  if (!ui.pfCalY) {
    const d = parseDate(ui.pfDate);
    ui.pfCalY = d.getFullYear();
    ui.pfCalM = d.getMonth() + 1;
  }

  const btnE = $('#btnPfEunwoo'), btnJ = $('#btnPfJiu');
  if (btnE && btnJ) {
    btnE.classList.toggle('on', ui.pfWho === 'eunwoo');
    btnJ.classList.toggle('on', ui.pfWho === 'jiu');
  }
  // 아이 이름은 상단 공통 헤더 알약이 보여 준다 — 이 줄은 쓰기/보기 스위치만.
  const wBtn = $('#btnPfWrite'), vBtn = $('#btnPfView');
  if (wBtn && vBtn) {
    wBtn.classList.toggle('on', ui.pfMode === 'write');
    vBtn.classList.toggle('on', ui.pfMode === 'view');
  }
  /* 아이 색(은우 파랑 · 지우 초록)을 달력 점 등 포트폴리오 안에서도 쓰도록 */
  const pv = $('#view-portfolio');
  if (pv) {
    pv.classList.toggle('who-eunwoo', ui.pfWho === 'eunwoo');
    pv.classList.toggle('who-jiu', ui.pfWho === 'jiu');
  }

  const note = Store.getNote(ui.pfWho, ui.pfDate);
  const bd = $('#pfBarDate');
  if (bd) bd.textContent = pfBarDate(ui.pfDate);

  renderPfCalendar();

  const write = ui.pfMode === 'write';
  const writeBody = $('#pfWriteBody');
  const viewBody = $('#pfViewBody');
  if (writeBody) writeBody.hidden = !write;
  if (viewBody) viewBody.hidden = write;
  ['#btnPfCancel', '#btnPfCommit'].forEach(sel => {
    const el = $(sel);
    if (el) el.hidden = !write;
  });

  const totalEl = $('#pfBarTotal');
  if (write) {
    const working = pfGetWorking(note);
    renderPfWrite(note, working);
  } else {
    renderPfView(note);
  }
  if (totalEl) {
    totalEl.hidden = write;
    let t = 0;
    const pf = pfMergedItems(note);
    pfSubjects(ui.pfDate).forEach(s => { t += pfMinOf(pf[s.id]); });
    totalEl.textContent = '총 ' + fmtHM(t);
  }

  const draftBadge = $('#pfBarDraft');
  if (draftBadge) draftBadge.hidden = !(note.draftItems && Object.keys(note.draftItems).length);

  const topCollapsed = !!ui.pfTopCollapsed;
  const calCard = $('#pfCalCard'), colBtn = $('#btnPfCollapse');
  if (calCard) calCard.hidden = topCollapsed;
  if (colBtn) {
    colBtn.textContent = topCollapsed ? '⌄' : '⌃';
    colBtn.setAttribute('aria-label', topCollapsed ? '달력 펴기' : '달력 접기');
  }

  /* 과목 설정 패널 — 다른 아이로 바꿀 때만 그 아이 버전으로 다시 채운다 */
  if (pfSubjPanelOpen && pfSubjDraft) {
    if (pfSubjDraft.who !== ui.pfWho) {
      pfSubjDraft = { who: ui.pfWho, list: pfSubjectsOn(ui.pfWho, todayStr()).map(s => ({ id: s.id, name: s.name, group: s.group, locked: !!s.locked, books: s.books })) };
      renderPfSubjPanel();
    }
  }

  /* Weekly 결과분석 — 쓰기·보기 어느 모드에서나 학습노트 바로 아래에 그린다 */
  renderPfWeekly();
}

/* ---------- Weekly 결과분석 (월~일 주간 표) ---------- */
/* 표 안에서는 짧게 — 1h30m / 30m / 2h15m, 0분은 – */
function pfFmtShortHM(m) {
  m = Math.max(0, Math.round(m || 0));
  if (m <= 0) return '-';
  const h = Math.floor(m / 60), mm = m % 60;
  if (h <= 0) return `${mm}m`;
  return `${h}h${mm ? mm : '00'}m`;
}

/* 지금 표에 보이는 주의 월요일 (ui.pfDate가 속한 주가 기본, ◀▶로 옮긴 주는 그대로) */
function pfWeeklyStart() {
  if (!ui.pfWeekStart) ui.pfWeekStart = weekStartOf(ui.pfDate || todayStr());
  return ui.pfWeekStart;
}

function pfWeeklyDays() {
  const s = parseDate(pfWeeklyStart());
  const days = [];
  for (let i = 0; i < 7; i++) days.push(todayStr(new Date(s.getFullYear(), s.getMonth(), s.getDate() + i)));
  return days;
}

/* 그 날 그 과목의 분 — 보기 화면과 같은 기준(학습노트 입력 우선, 책벌레 기록도 합산) */
function pfMinuteOn(who, ds, subId) {
  const note = Store.getNote(who, ds);
  return pfEffMin(note, note.pfItems || {}, subId);
}

function pfShiftWeek(delta) {
  const s = parseDate(pfWeeklyStart());
  ui.pfWeekStart = todayStr(new Date(s.getFullYear(), s.getMonth(), s.getDate() + delta * 7));
  renderPfWeekly();
  const sc = $('#pfWeeklyScroll');
  if (sc) sc.scrollLeft = 0;
}

function renderPfWeekly() {
  const wrap = $('#pfWeeklyWrap');
  if (!wrap) return;
  const body = $('#pfWeeklyBody');
  if (!body) return;

  const who = ui.pfWho || (ui.who === 'jiu' ? 'jiu' : 'eunwoo');
  const days = pfWeeklyDays();
  const start = parseDate(days[0]), end = parseDate(days[6]);
  const today = todayStr();
  const todayIdx = days.indexOf(today);

  /* 일평균 나눗셈 일수 — 이번 주는 월~오늘, 지난 주는 7일, 앞으로의 주는 0 */
  let denom = 0;
  if (todayIdx >= 0) denom = todayIdx + 1;
  else if (days[6] < today) denom = 7;

  const rangeTxt = `${start.getMonth() + 1}.${start.getDate()} ~ ${end.getMonth() + 1}.${end.getDate()}`;
  const rEl = $('#pfWeeklyRange');
  if (rEl) rEl.textContent = rangeTxt;
  const corner = wrap.querySelector('th.pf-wk-corner');
  if (corner) corner.textContent = `${start.getMonth() + 1}.${start.getDate()}~${end.getMonth() + 1}.${end.getDate()}`;

  /* 헤더 날짜 — 12.7 / 월 두 줄, 토·일 색 구분, 오늘·고른 날 강조 */
  const dowTxt = ['일', '월', '화', '수', '목', '금', '토'];
  const headRow = wrap.querySelector('thead tr');
  if (headRow) {
    const cells = days.map((ds, i) => {
      const d = parseDate(ds);
      const dw = d.getDay();
      const cls = ['pf-wk-day'];
      if (dw === 6) cls.push('sat');
      if (dw === 0) cls.push('sun');
      if (ds === ui.pfDate) cls.push('sel');
      if (ds === today) cls.push('today');
      return `<th scope="col" class="${cls.join(' ')}"><span class="d">${d.getMonth() + 1}.${d.getDate()}</span><span class="w">${dowTxt[dw]}</span></th>`;
    }).join('');
    headRow.innerHTML = `<th class="pf-wk-corner" scope="col">${start.getMonth() + 1}.${start.getDate()}~${end.getMonth() + 1}.${end.getDate()}</th>${cells}
      <th scope="col" class="pf-wk-tc">주간합계</th><th scope="col" class="pf-wk-tc">일평균</th>`;
  }

  const subs = pfSubjectsForRange(who, days);
  const eng = subs.filter(s => s.group === 'english');
  const others = subs.filter(s => s.group !== 'english');
  const label = s => pfShortName(s.name) || s.short || s.id;

  const sumOf = arr => arr.reduce((a, b) => a + b, 0);
  const rowHtml = (name, arr, cls) => {
    const total = sumOf(arr);
    const avg = (denom > 0 && total > 0) ? Math.floor(total / denom) : 0;
    const cells = arr.map((v, i) => {
      const c = ['pf-wk-cell'];
      if (!(v > 0)) c.push('z');
      if (i === todayIdx) c.push('today');
      return `<td class="${c.join(' ')}">${pfFmtShortHM(v)}</td>`;
    }).join('');
    return `<tr class="${cls || ''}">
      <th scope="row" class="pf-wk-name">${esc(name)}</th>${cells}
      <td class="pf-wk-cell pf-wk-sum">${pfFmtShortHM(total)}</td>
      <td class="pf-wk-cell pf-wk-avg">${pfFmtShortHM(avg)}</td>
    </tr>`;
  };

  const engTotal = days.map(() => 0), otherTotal = days.map(() => 0), grand = days.map(() => 0);
  const bodyRows = [];
  const pushSubject = s => {
    const arr = days.map(ds => pfMinuteOn(who, ds, s.id));
    arr.forEach((v, i) => {
      if (s.group === 'english') engTotal[i] += v; else otherTotal[i] += v;
      grand[i] += v;
    });
    bodyRows.push(rowHtml(label(s), arr, ''));
  };
  eng.forEach(pushSubject);
  bodyRows.push(rowHtml('영어합계', engTotal, 'pf-wk-sub'));
  others.forEach(pushSubject);
  bodyRows.push(rowHtml('영어외합계', otherTotal, 'pf-wk-sub'));
  bodyRows.push(rowHtml('합계', grand, 'pf-wk-total'));

  body.innerHTML = bodyRows.join('');
}

/* ---------- 날짜·모드 이동 ---------- */
function pfSelectDate(ds) {
  pfFlushDraft();
  ui.pfDate = ds;
  ui.pfWeekStart = null;   /* 고른 날짜가 속한 주로 따라간다 */
  const d = parseDate(ds);
  ui.pfCalY = d.getFullYear();
  ui.pfCalM = d.getMonth() + 1;
  renderPortfolio();
}

function pfShiftMonth(delta) {
  let m = ui.pfCalM + delta;
  let y = ui.pfCalY;
  y += Math.floor((m - 1) / 12);
  m = ((m - 1) % 12 + 12) % 12 + 1;
  ui.pfCalY = y;
  ui.pfCalM = m;
  renderPfCalendar();
}

function pfSetMode(mode) {
  if (ui.pfMode === mode) return;
  pfFlushDraft();
  ui.pfMode = mode;
  renderPortfolio();
  saveUiMemory();
}

window.pfEditSubject = function(subId) {
  ui.pfMode = 'write';
  renderPortfolio();
  const block = document.querySelector(`.pf-wblock[data-sub="${subId}"]`);
  if (block) {
    try { block.scrollIntoView({ behavior: 'smooth', block: 'center' }); } catch (e) {}
    block.classList.add('pf-flash');
    setTimeout(() => block.classList.remove('pf-flash'), 1500);
  }
};

/* ---------- 입력 · 취소 (임시저장 버튼은 2027-01-01 제거 — 타이핑 중 자동 보관만 유지) ---------- */
window.pfCommitNote = function() {
  if (!pfWorking) return;
  clearTimeout(pfDraftTimer);
  pfDraftTimer = null;
  Store.savePfItems(pfWorking.who, pfWorking.date, pfClone(pfWorking.items));
  pfDirty = false;
  renderPortfolio();
  toast(`${pfMonthDay(ui.pfDate)} 학습노트를 저장했어요`);
};

window.pfCancelEdits = function() {
  const note = Store.getNote(ui.pfWho, ui.pfDate);
  const had = pfDirty || !!(note.draftItems && Object.keys(note.draftItems).length);
  Store.clearPfDraft(ui.pfWho, ui.pfDate);
  pfWorking = null;
  pfDirty = false;
  clearTimeout(pfDraftTimer);
  pfDraftTimer = null;
  renderPortfolio();
  toast(had ? '입력 중이던 내용을 취소했어요' : '이미 저장된 내용이에요');
};

window.selectPfDate = pfSelectDate;

/* ---------- 포트폴리오 과목 설정 (아이별 · 수정한 날부터 적용 · 그전 기록 보존) ---------- */
let pfSubjPanelOpen = false;
let pfSubjDraft = null;      /* { who, list: [{id,name,group,locked}] } */

function pfNewSubjectId() { return 'x_' + Date.now().toString(36) + Math.random().toString(36).slice(2, 5); }

window.pfOpenSubjPanel = function(whoOpt) {
  const who = whoOpt || ui.pfWho || 'eunwoo';
  pfSubjDraft = { who, list: pfSubjectsOn(who, todayStr()).map(s => ({ id: s.id, name: s.name, group: s.group, locked: !!s.locked, books: s.books })) };
  pfSubjPanelOpen = true;
  renderPfSubjPanel();
  const p = $('#pfSubjPanel');
  if (p) {
    p.hidden = false;
    try { p.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); } catch (e) {}
  }
};

function pfCloseSubjPanel() {
  pfSubjPanelOpen = false;
  pfSubjDraft = null;
  const p = $('#pfSubjPanel');
  if (p) p.hidden = true;
}

function renderPfSubjPanel() {
  const p = $('#pfSubjPanel');
  if (!p || !pfSubjDraft) return;
  const who = pfSubjDraft.who;
  const today = todayStr();
  const td = parseDate(today);
  const title = $('#pfSubjPanelTitle');
  if (title) title.textContent = `과목 설정 · ${whoName(who)}`;
  const note = $('#pfSubjPanelNote');
  if (note) {
    const vers = (pfSubjectStore()[who] || []);
    const past = vers.filter(v => v.effectiveFrom < today && v.effectiveFrom > PF_DEFAULT_FIRST_DATE).map(v => v.effectiveFrom.slice(0, 10));
    note.innerHTML = `저장하면 <b>${td.getMonth() + 1}월 ${td.getDate()}일부터</b> 바뀐 과목으로 적용돼요. ` +
      `그전 날짜${past.length ? ` (${past.map(d => d.slice(5).replace('-', '/')).join(' · ')})` : ''}는 예전 과목·이름·기록이 그대로 보여요.`;
  }
  const list = pfSubjDraft.list;
  const box = $('#pfSubjPanelList');
  if (box) {
    box.innerHTML = list.length ? list.map((s, i) => `
      <div class="pf-subj-row" data-idx="${i}" data-id="${esc(s.id)}">
        <input class="pf-subj-name" value="${esc(s.name)}" maxlength="24" aria-label="과목 이름">
        <button type="button" class="ps-move" data-move="-1" title="위로" aria-label="위로" ${i === 0 ? 'disabled' : ''}>↑</button>
        <button type="button" class="ps-move" data-move="1" title="아래로" aria-label="아래로" ${i === list.length - 1 ? 'disabled' : ''}>↓</button>
        ${s.locked
          ? '<span class="pf-sp-lock" title="책벌레 연동 과목은 숨길 수 없어요">연동</span>'
          : '<button type="button" class="ps-del" title="숨김" aria-label="숨김">✕</button>'}
      </div>`).join('')
      : '<p class="hint">과목이 없어요. 아래에서 추가해 주세요.</p>';
  }
}

function wirePfSubjPanel() {
  const p = $('#pfSubjPanel');
  if (!p) return;
  $('#btnPfSubjSet') && ($('#btnPfSubjSet').onclick = () => {
    if (pfSubjPanelOpen) pfCloseSubjPanel(); else window.pfOpenSubjPanel();
  });
  $('#btnPfSubjClose') && ($('#btnPfSubjClose').onclick = pfCloseSubjPanel);
  $('#btnPfSubjPanelCancel') && ($('#btnPfSubjPanelCancel').onclick = pfCloseSubjPanel);

  p.addEventListener('change', e => {
    const input = e.target.closest('.pf-subj-name');
    if (!input || !pfSubjDraft) return;
    const row = input.closest('.pf-subj-row');
    const it = pfSubjDraft.list[+row.dataset.idx];
    if (!it) return;
    const name = input.value.trim();
    if (!name) { input.value = it.name; toast('이름을 비울 수 없어요'); return; }
    it.name = name;
    /* '영어'로 시작하는 새 이름은 영어 영역으로 — 연동 과목은 원래 영역 유지 */
    if (!it.locked && !String(it.id).match(/^(video|engListen|engRead|koreanRead)$/)) {
      it.group = /^영어/.test(name) ? 'english' : 'other';
    }
  });

  const addSubj = () => {
    if (!pfSubjDraft) return;
    const input = $('#pfSubjPanelNew');
    const name = (input && input.value || '').trim();
    if (!name) { toast('과목 이름을 입력해 주세요'); if (input) input.focus(); return; }
    if (pfSubjDraft.list.some(s => String(s.name || '').replace(/\s/g, '') === name.replace(/\s/g, ''))) {
      toast('이미 있는 과목이에요'); return;
    }
    pfSubjDraft.list.push({ id: pfNewSubjectId(), name, group: /^영어/.test(name) ? 'english' : 'other' });
    if (input) input.value = '';
    renderPfSubjPanel();
    if (input) { try { input.focus({ preventScroll: true }); } catch (e) {} }
  };
  $('#btnPfSubjPanelAdd') && ($('#btnPfSubjPanelAdd').onclick = addSubj);
  const newIn = $('#pfSubjPanelNew');
  if (newIn) newIn.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); addSubj(); } };

  p.addEventListener('click', e => {
    if (!pfSubjDraft) return;
    const row = e.target.closest('.pf-subj-row');
    if (!row) return;
    const i = +row.dataset.idx;
    const list = pfSubjDraft.list;
    if (!list[i]) return;
    const move = e.target.closest('.ps-move');
    if (move) {
      const j = i + parseInt(move.dataset.move, 10);
      if (j < 0 || j >= list.length) return;
      const tmp = list[i]; list[i] = list[j]; list[j] = tmp;
      renderPfSubjPanel();
      return;
    }
    if (e.target.closest('.ps-del')) {
      if (list[i].locked) { toast('책벌레 연동 과목은 숨길 수 없어요'); return; }
      list.splice(i, 1);
      renderPfSubjPanel();
    }
  });

  $('#btnPfSubjPanelSave') && ($('#btnPfSubjPanelSave').onclick = () => {
    if (!pfSubjDraft) return;
    /* 지금 입력 중인 이름을 한 번 더 읽어 둔다 (change 이벤트 전에 누를 수 있어서) */
    const inputs = [...p.querySelectorAll('.pf-subj-name')];
    inputs.forEach(inp => {
      const row = inp.closest('.pf-subj-row');
      const it = pfSubjDraft.list[+row.dataset.idx];
      if (it && inp.value.trim()) it.name = inp.value.trim();
    });
    const who = pfSubjDraft.who;
    const name = whoName(who);
    const before = pfSubjectsOn(who, todayStr()).map(s => s.id + ':' + s.name).join('|');
    const vers = pfSaveSubjectVersion(who, pfSubjDraft.list);
    const after = pfSubjectsOn(who, todayStr()).map(s => s.id + ':' + s.name).join('|');
    pfCloseSubjPanel();
    if (ui.view === 'portfolio') renderPortfolio();
    if (ui.view === 'settings') renderSettings();
    toast(before === after ? '바뀜 내용이 없어요' : `${name} 과목을 오늘(${pfMonthDay(todayStr())})부터 적용했어요. 그전 기록은 그대로예요`);
  });
}

function wire() {
  wirePfSubjectSettings();
  wirePfSubjPanel();

  // 책벌레 서브 탭
  $$('#bugTabs .bug-tab').forEach(btn => {
    btn.onclick = () => {
      ui.bugTab = btn.dataset.tab;
      ui.histEdit = null;
      ui.histPage = 1;
      ui.streamDetail = null;
      ui.bookDetail = null;
      ui.chalEdit = false;
      ui.chalPeriodId = null;
      ui.importOpen = false;
      ui.lgiOpen = false;
      if (ui.bugTab !== 'stream' && ui.bugSub === 'myrecord') ui.bugSub = 'input';
      if (ui.bugTab !== 'english' && ui.bugTab !== 'korean' && ui.bugSub === 'challenge') ui.bugSub = 'input';
      renderBug();
      saveUiMemory();
    };
  });

  // 책벌레 서브 메뉴 (입력 / 읽은책목록·흘려듣기목록 / My기록 / 도전!)
  $$('.bug-subnav-bar .bug-sublink').forEach(btn => {
    const sv = btn.dataset.subview;
    if (sv !== 'input' && sv !== 'history' && sv !== 'myrecord' && sv !== 'challenge') return;
    btn.onclick = () => {
      if (sv === 'challenge') {
        if (ui.bugTab !== 'english' && ui.bugTab !== 'korean') return;
        ui.chalView = 'list'; ui.chalSel = null; ui.chalEditId = undefined; ui.chalPeriodId = null; ui.chalWho = null; ui.chalLang = null;
      }
      ui.bugSub = sv;
      ui.histEdit = null;
      ui.histPage = 1;
      ui.streamDetail = null;
      ui.bookDetail = null;
      ui.chalEdit = false;
      ui.chalPeriodId = null;
      if (sv === 'myrecord' && ui.bugTab !== 'stream') ui.bugSub = 'input';
      renderBug();
      window.scrollTo({ top: 0 });
    };
  });

  // 책벌레 카메라 토글
  $('#btnToggleBugCam') && ($('#btnToggleBugCam').onclick = () => {
    const wrap = $('#bugCamWrap');
    if (wrap.hidden) { wrap.hidden = false; startCamera('bug'); }
    else { wrap.hidden = true; stopCamera(); }
  });
  $('#btnBugBarcode') && ($('#btnBugBarcode').onclick = () => {
    const wrap = $('#bugCamWrap');
    if (wrap.hidden) { wrap.hidden = false; startCamera('bug'); }
    else { wrap.hidden = true; stopCamera(); }
  });
  $('#btnStopCam') && ($('#btnStopCam').onclick = () => {
    $('#bugCamWrap').hidden = true; stopCamera();
  });
  /* 책벌레 > 한글책·영어책 입력 — [읽은책 가져오기] 패널 열기/닫기 */
  $('#btnReadImport') && ($('#btnReadImport').onclick = () => {
    if (ui.bookDetail) { ui.bookDetail = null; renderBugBookTab(); }
    ui.importOpen = !ui.importOpen;
    if (ui.importOpen) { ui.rgiDate = ui.lastBugDate || todayStr(); ui.rgiChecked = null; ui.rgiSig = ''; }
    renderReadImportPanel();
  });
  /* 책벌레 > 집중듣기 입력 — [읽은책 가져오기] 패널 열기/닫기 */
  $('#btnListenImport') && ($('#btnListenImport').onclick = () => {
    if (ui.listenPick) closeListenPick();
    ui.lgiOpen = !ui.lgiOpen;
    if (ui.lgiOpen) { ui.lgiDate = ui.lastBugDate || todayStr(); ui.lgiChecked = null; ui.lgiSig = ''; }
    renderListenImportPanel();
  });

  // 책벌레 검색 버튼 & 엔터키 ISBN 조회 지원
  const runBugSearchAction = () => {
    const q = ($('#bugSearchInput') ? $('#bugSearchInput').value.trim() : '');
    if (!q) return;
    const isbn = cleanIsbn(q);
    if (isbn && (isbn.length === 10 || isbn.length === 13)) {
      handleIsbn(isbn);
    } else if ($('#bugSearchInput')) {
      $('#bugSearchInput').dispatchEvent(new Event('input'));
    }
  };
  if ($('#btnBugSearch')) $('#btnBugSearch').onclick = runBugSearchAction;
  if ($('#bugSearchInput')) {
    $('#bugSearchInput').addEventListener('keydown', e => {
      if (e.key === 'Enter') { e.preventDefault(); runBugSearchAction(); }
    });
  }

  // 책벌레 실시간 검색 인풋
  const bugSearch = $('#bugSearchInput');
  if (bugSearch) {
    bugSearch.oninput = () => {
      /* 다시 검색을 시작하면 열려 있던 읽은책 입력 카드를 닫는다 */
      if (ui.bookDetail) {
        ui.bookDetail = null;
        const main = $('#bugBookMain'), detail = $('#bugBookDetail');
        if (main) main.hidden = false;
        if (detail) { detail.hidden = true; detail.innerHTML = ''; }
      }
      renderBookSearchResults({ autoSwitch: true });
    };
  }

  // 집중듣기 시간 버튼들
  $$('#bugListenSection .btn-time').forEach(b => {
    b.onclick = () => {
      const min = parseInt(b.dataset.min, 10);
      const note = Store.getNote(ui.bugWho, todayStr());
      note.items = note.items || {};
      note.items['listen'] = note.items['listen'] || { min: 0, memo: '' };
      if (min === 0) note.items['listen'].min = 0;
      else note.items['listen'].min = (note.items['listen'].min || 0) + min;
      Store.saveNote(ui.bugWho, todayStr(), note.items);
      renderBugListenTab();
      toast(`집중듣기 ${fmtHM(note.items['listen'].min)}으로 저장되었어요`);
    };
  });

  // 흘려듣기 시간 버튼들
  $$('#bugStreamSection .btn-time').forEach(b => {
    b.onclick = () => {
      const min = parseInt(b.dataset.min, 10);
      const note = Store.getNote(ui.bugWho, todayStr());
      note.items = note.items || {};
      note.items['stream'] = note.items['stream'] || { min: 0, memo: '' };
      if (min === 0) note.items['stream'].min = 0;
      else note.items['stream'].min = (note.items['stream'].min || 0) + min;
      Store.saveNote(ui.bugWho, todayStr(), note.items);
      renderBugStreamTab();
      toast(`흘려듣기 ${fmtHM(note.items['stream'].min)}으로 저장되었어요`);
    };
  });


  // 집중듣기 검색 & 직접입력
  let listenQIsbnTimer = null;
  const listenQIsbn = (v) => {
    const digits = String(v || '').replace(/[^0-9Xx]/g, '');
    if (digits.length !== 10 && digits.length !== 13) return null;
    return cleanIsbn(digits);
  };
  $('#bugListenQ') && ($('#bugListenQ').oninput = () => {
    renderListenSearchResults();
    clearTimeout(listenQIsbnTimer);
    const isbn = listenQIsbn($('#bugListenQ').value.trim());
    if (isbn) listenQIsbnTimer = setTimeout(() => handleListenIsbn(isbn), 260);
  });
  $('#bugListenQ') && $('#bugListenQ').addEventListener('keydown', e => {
    if (e.key !== 'Enter') return;
    const isbn = listenQIsbn($('#bugListenQ').value.trim());
    if (isbn) { e.preventDefault(); clearTimeout(listenQIsbnTimer); handleListenIsbn(isbn); }
  });
  $('#btnListenSearch') && ($('#btnListenSearch').onclick = () => renderListenSearchResults());
  /* 집중듣기 — 바코드 스캔 버튼 (카메라 열기/닫기) */
  $('#btnListenBarcode') && ($('#btnListenBarcode').onclick = () => {
    const wrap = $('#listenCamWrap');
    if (wrap && !wrap.hidden) { wrap.hidden = true; stopCamera(); return; }
    if (wrap) wrap.hidden = false;
    startCamera('listen');
  });
  $('#btnListenStopCam') && ($('#btnListenStopCam').onclick = () => {
    const wrap = $('#listenCamWrap');
    if (wrap) wrap.hidden = true;
    stopCamera();
  });
  $('#btnCustomListen') && ($('#btnCustomListen').onclick = () => {
    const mStr = prompt('집중듣기 몇 분 입력할까요? (예: 25)');
    if (mStr === null) return;
    const m = parseInt(mStr, 10) || 0;
    const note = Store.getNote(ui.bugWho, todayStr());
    note.items = note.items || {};
    note.items['listen'] = note.items['listen'] || { min: 0, memo: '' };
    note.items['listen'].min = m;
    Store.saveNote(ui.bugWho, todayStr(), note.items);
    renderBugListenTab();
    toast(`집중듣기 ${fmtHM(m)}으로 저장되었어요`);
  });

  // 집중듣기: 고른 책의 '집중듣기 입력' 패널 (시간·쪽수·날짜 — 잠수네처럼, 평가 없음)
  ['#bugListenHour', '#bugListenMinInput'].forEach(sel => {
    const el = $(sel);
    if (!el) return;
    el.oninput = () => updateListenPickHint();
    el.addEventListener('keydown', e => {
      if (e.key === 'Enter') { e.preventDefault(); saveListenPick(true); }
    });
  });
  const listenQuick = $('#bugListenQuick');
  if (listenQuick) {
    listenQuick.onclick = (e) => {
      const btn = e.target.closest && e.target.closest('button');
      if (!btn) return;
      if (btn.id === 'btnListenQuickFix') {
        hmWriteMin('#bugListenHour', '#bugListenMinInput', 0);
        updateListenPickHint();
        return;
      }
      const add = parseInt(btn.dataset.add, 10) || 0;
      const cur = hmReadMin('#bugListenHour', '#bugListenMinInput');
      hmWriteMin('#bugListenHour', '#bugListenMinInput', cur + add);
      updateListenPickHint();
    };
  }
  ['#bugListenStartPage', '#bugListenEndPage'].forEach(sel => {
    const el = $(sel);
    if (el) el.addEventListener('keydown', e => {
      if (e.key === 'Enter') { e.preventDefault(); saveListenPick(true); }
    });
  });
  $('#btnListenDone') && ($('#btnListenDone').onclick = () => saveListenPick(true));
  $('#btnListenDoing') && ($('#btnListenDoing').onclick = () => saveListenPick(false));
  $('#btnListenCancel') && ($('#btnListenCancel').onclick = () => closeListenPick());
  $('#btnCloseListenPick') && ($('#btnCloseListenPick').onclick = () => closeListenPick());
  const listenDateEl = $('#bugListenDate');
  if (listenDateEl) {
    listenDateEl.onchange = () => {
      if (!listenDateEl.value || !ui.listenPick) return;
      ui.listenPick.date = listenDateEl.value;
      ui.lastBugDate = ui.listenPick.date;
      syncListenDateUI();
      updateListenPickHint();
    };
  }
  $('#btnListenToday') && ($('#btnListenToday').onclick = () => {
    const d = ui.listenPick;
    if (!d) return;
    d.date = (d.date || todayStr()) === todayStr() ? yesterdayStr() : todayStr();
    ui.lastBugDate = d.date;
    syncListenDateUI();
    updateListenPickHint();
  });

  // 흘려듣기 검색 & 직접입력 & 새 영상 등록
  $('#bugStreamQ') && ($('#bugStreamQ').oninput = () => renderStreamSearchResults());
  $('#btnStreamSearch') && ($('#btnStreamSearch').onclick = () => renderStreamSearchResults());
  $('#btnNewCustomVideo') && ($('#btnNewCustomVideo').onclick = () => openNewVideoForm({}));
  $('#btnCancelCustomVideo') && ($('#btnCancelCustomVideo').onclick = () => closeNewVideoForm());
  $('#bugNewVideoTitle') && ($('#bugNewVideoTitle').oninput = () => syncNewVideoForm());
  $('#bugNewVideoStage') && ($('#bugNewVideoStage').onchange = () => syncNewVideoForm());

  // 흘려듣기: 오디오 흘려듣기 입력 패널
  $('#btnOpenAudioStream') && ($('#btnOpenAudioStream').onclick = () => openAudioPanel());
  $('#btnCloseAudioPanel') && ($('#btnCloseAudioPanel').onclick = () => closeAudioPanel());
  $('#btnCancelAudioStream') && ($('#btnCancelAudioStream').onclick = () => closeAudioPanel());
  const audioMinInput = $('#bugAudioMinInput');
  if (audioMinInput) {
    audioMinInput.oninput = () => renderAudioPanel();
    audioMinInput.addEventListener('keydown', e => {
      if (e.key === 'Enter') { e.preventDefault(); saveAudioStream(); }
    });
  }
  $$('#bugAudioPresets .min-preset').forEach(b => {
    b.onclick = () => {
      if (audioMinInput) audioMinInput.value = b.dataset.min;
      renderAudioPanel();
    };
  });
  $('#btnSaveAudioStream') && ($('#btnSaveAudioStream').onclick = () => saveAudioStream());
  $('#btnAddCustomVideo') && ($('#btnAddCustomVideo').onclick = () => addCustomVideo());

  // 포트폴리오 — 달력 · 학습노트 쓰기/보기 (아이 선택은 공통 아이 스위치가 처리)
  $('#btnPfWrite') && ($('#btnPfWrite').onclick = () => pfSetMode('write'));
  $('#btnPfView') && ($('#btnPfView').onclick = () => pfSetMode('view'));
  $('#btnPfCalPrevYear') && ($('#btnPfCalPrevYear').onclick = () => pfShiftMonth(-12));
  $('#btnPfCalPrev') && ($('#btnPfCalPrev').onclick = () => pfShiftMonth(-1));
  $('#btnPfCalNext') && ($('#btnPfCalNext').onclick = () => pfShiftMonth(1));
  $('#btnPfCalNextYear') && ($('#btnPfCalNextYear').onclick = () => pfShiftMonth(12));
  $('#btnPfCollapse') && ($('#btnPfCollapse').onclick = () => {
    ui.pfTopCollapsed = !ui.pfTopCollapsed;
    renderPortfolio();
  });
  $('#btnPfCommit') && ($('#btnPfCommit').onclick = () => pfCommitNote());
  $('#btnPfCancel') && ($('#btnPfCancel').onclick = () => pfCancelEdits());
  $('#btnPfWeekPrev') && ($('#btnPfWeekPrev').onclick = () => pfShiftWeek(-1));
  $('#btnPfWeekNext') && ($('#btnPfWeekNext').onclick = () => pfShiftWeek(1));

  // 달력 날짜 선택
  $('#pfCalGrid') && $('#pfCalGrid').addEventListener('click', e => {
    const cell = e.target.closest('.pf-cal-cell');
    if (cell && cell.dataset.date) pfSelectDate(cell.dataset.date);
  });

  // 학습노트 쓰기 — 시간 입력 · 빠른 버튼 · 메모
  $('#pfWriteBody') && $('#pfWriteBody').addEventListener('input', e => {
    const t = e.target;
    const subId = t.dataset && t.dataset.sub;
    if (!subId || !pfWorking) return;
    const it = pfWorking.items[subId] || (pfWorking.items[subId] = { min: 0, memo: '' });
    if (t.classList.contains('pf-in')) {
      it.min = pfReadRow(subId) || 0;
      if (PF_LOCKED_SUBS.has(subId)) it.minEdited = true;
      pfSyncLockedRow(subId);
    } else if (t.classList.contains('pf-memo')) {
      it.memo = t.value;
    } else {
      return;
    }
    pfScheduleDraftSave();
  });
  $('#pfWriteBody') && $('#pfWriteBody').addEventListener('click', e => {
    const btn = e.target.closest('button[data-quick], button[data-zero], button[data-fix]');
    if (!btn || !pfWorking) return;
    const subId = btn.dataset.sub;
    const it = pfWorking.items[subId] || (pfWorking.items[subId] = { min: 0, memo: '' });
    if (PF_LOCKED_SUBS.has(subId) && btn.dataset.fix) {
      /* 책벌레 연동 과목의 정정: 직접 수정한 시간을 지우고 책벌레 기록으로 되돌린다 */
      const note = Store.getNote(ui.pfWho, ui.pfDate);
      const bugMin = pfBugMinutes(note, subId);
      delete it.minEdited;
      it.min = bugMin;
      pfSetRowInputs(subId, bugMin);
      pfSyncLockedRow(subId);
      pfScheduleDraftSave();
      toast(bugMin > 0 ? `책벌레 기록(${fmtHM(bugMin)})으로 되돌렸어요` : '책벌레 기록이 없어 0분으로 되돌렸어요');
      return;
    }
    if (btn.dataset.zero) {
      it.min = 0;
      if (PF_LOCKED_SUBS.has(subId)) it.minEdited = true;
    } else if (btn.dataset.fix) {
      const note = Store.getNote(ui.pfWho, ui.pfDate);
      const bugMin = pfBugMinutes(note, subId);
      if (!(bugMin > 0)) {
        toast('책벌레에 기록이 없어요');
        return;
      }
      it.min = bugMin;
      toast(`책벌레 기록(${fmtHM(bugMin)})으로 정정했어요`);
    } else {
      it.min = (it.min || 0) + (parseInt(btn.dataset.quick, 10) || 0);
      if (PF_LOCKED_SUBS.has(subId)) it.minEdited = true;
    }
    pfSetRowInputs(subId, it.min || 0);
    pfSyncLockedRow(subId);
    pfScheduleDraftSave();
  });
  $('#pfWriteBody') && $('#pfWriteBody').addEventListener('change', () => pfFlushDraft());

  // 학습노트 보기 — 과목 수정
  $('#pfViewBody') && $('#pfViewBody').addEventListener('click', e => {
    const row = e.target.closest('.pf-vrow');
    if (row && row.dataset.sub) pfEditSubject(row.dataset.sub);
  });

  $$('.tabbar button').forEach(b => b.onclick = () => showView(b.dataset.view));

  // 은우·지우 아이 선택 — 상단 알약 + (숨긴) 본문 스위치
  $$('.kid-switch .child-btn, .top-kid').forEach(b => {
    b.onclick = () => selectChild(b.dataset.who);
  });

  // 책벌레 입장하기 원터치 버튼 (한글책 / 영어책 / 집중듣기 / 흘려듣기)
  $$('.bug-btn').forEach(btn => {
    btn.onclick = () => {
      const who = btn.dataset.who;
      const mode = btn.dataset.mode;
      const whoLabel = who === 'eunwoo' ? '천은우' : '천지우';

      if (mode === 'engListen' || mode === 'video') {
        ui.noteWho = who;
        showView('note');
        setTimeout(() => {
          const targetCard = document.querySelector(`.note-item-card[data-sub="${mode}"]`);
          if (targetCard) {
            targetCard.scrollIntoView({ behavior: 'smooth', block: 'center' });
            targetCard.style.outline = '2px solid var(--green)';
            setTimeout(() => { targetCard.style.outline = ''; }, 1500);
            const vq = targetCard.querySelector('#videoQ');
            if (vq) { try { vq.focus({ preventScroll: true }); } catch (e) { } }
          }
        }, 300);
      } else {
        ui.targetWho = who;
        ui.targetMode = mode;
        const modeLabel = mode === 'koreanRead' ? '한글책' : '영어책';
        $('#bugTargetBanner').hidden = false;
        $('#bugTargetText').textContent = `🎯 ${whoLabel} / ${modeLabel} 기록 모드 (바코드를 찍으면 즉시 ${whoLabel} 읽음으로 기록돼요)`;
        toast(`${whoLabel} ${modeLabel} 기록 모드로 설정했어요`);
        const camBox = document.querySelector('.scan-card');
        if (camBox) camBox.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    };
  });

  const btnCancelTarget = $('#btnCancelTarget');
  if (btnCancelTarget) {
    if (btnCancelTarget) btnCancelTarget.onclick = () => {
      ui.targetWho = null;
      ui.targetMode = null;
      $('#bugTargetBanner').hidden = true;
      toast('기록 모드를 해제했어요');
    };
  }

  // 학습노트 이벤트
  $$('#noteChildTabs button').forEach(b => {
    b.onclick = () => {
      ui.noteWho = b.dataset.who;
      renderNote();
    };
  });

  const shiftNoteDate = (days) => {
    const d = new Date(ui.noteDate + 'T00:00:00');
    d.setDate(d.getDate() + days);
    ui.noteDate = d.toISOString().slice(0, 10);
    renderNote();
  };
  $('#btnNotePrevDay') && ($('#btnNotePrevDay').onclick = () => shiftNoteDate(-1));
  $('#btnNoteNextDay') && ($('#btnNoteNextDay').onclick = () => shiftNoteDate(1));
  $('#btnNoteToday') && ($('#btnNoteToday').onclick = () => { ui.noteDate = todayStr(); renderNote(); });

  if ($('#btnToggleCal')) $('#btnToggleCal').onclick = () => {
    const wrap = $('#noteCalendarWrap');
    wrap.hidden = !wrap.hidden;
  };
  if ($('#btnCalPrevMonth')) $('#btnCalPrevMonth').onclick = () => {
    ui.calMonth--;
    if (ui.calMonth < 1) { ui.calMonth = 12; ui.calYear--; }
    renderMiniCalendar();
  };
  if ($('#btnCalNextMonth')) $('#btnCalNextMonth').onclick = () => {
    ui.calMonth++;
    if (ui.calMonth > 12) { ui.calMonth = 1; ui.calYear++; }
    renderMiniCalendar();
  };

  if ($('#btnLoadBooks')) $('#btnLoadBooks').onclick = () => {
    const nb = getNoteBooks(ui.noteWho, ui.noteDate);
    if (nb.total === 0) {
      toast('이 날짜에 스캔하거나 서재에서 읽음 표시한 책이 없어요');
      return;
    }
    const note = Store.getNote(ui.noteWho, ui.noteDate);
    if (nb.eng.length > 0) {
      const engMemo = nb.eng.map(b => (b.level ? `[${b.level}] ` : '') + b.title).join('\n');
      if (!note.items.engRead.memo) note.items.engRead.memo = engMemo;
      else if (!note.items.engRead.memo.includes(nb.eng[0].title)) note.items.engRead.memo += '\n' + engMemo;
    }
    if (nb.ko.length > 0) {
      const koMemo = nb.ko.map(b => (b.level ? `[${b.level}] ` : '') + b.title).join('\n');
      if (!note.items.koreanRead.memo) note.items.koreanRead.memo = koMemo;
      else if (!note.items.koreanRead.memo.includes(nb.ko[0].title)) note.items.koreanRead.memo += '\n' + koMemo;
    }
    Store.saveNote(ui.noteWho, ui.noteDate, note.items);
    renderNote();
    toast(`오늘 읽은 책 ${nb.total}권을 불러왔어요!`);
  };

  if ($('#btnSaveNote')) $('#btnSaveNote').onclick = () => {
    toast('오늘의 학습노트를 저장했어요!');
  };

  // 통계 스위치
  $$('#statTypeSwitch button').forEach(b => {
    b.onclick = () => {
      ui.statKind = b.dataset.stat;
      syncStatTypeSwitch();
      syncStatUnits();
      if (ui.statKind === 'time') renderTimeStats();
      else renderStats();
      saveUiMemory();
    };
  });

  // 책단계분석 — 분기별|연도별 · 쪽수|권수
  $$('#statStageModeSwitch button').forEach(b => {
    b.onclick = () => { ui.statStageMode = b.dataset.md === 'year' ? 'year' : 'quarter'; renderBookStageAnalysis(); };
  });
  $$('#statStageUnitSwitch button').forEach(b => {
    b.onclick = () => { ui.statStageUnit = b.dataset.un === 'books' ? 'books' : 'pages'; ui.statUnit = ui.statStageUnit; renderStats(); };
  });

  // 집중듣기 · 흘려듣기 단계별 보기 — 학년도 이전·다음 (월별 카드·단계별 보기 카드 둘 다)
  $$('#statListenUnit .sy-btn[data-sy]').forEach(b => {
    b.onclick = () => {
      if (b.disabled) return;
      ui.statListenSY = (+ui.statListenSY || new Date().getFullYear()) + (+b.dataset.sy);
      renderStats();
    };
  });

  // 책나무 한글책 | 영어책 | 영어영상 스위치
  $$('#libLangSwitch button').forEach(b => {
    b.onclick = () => {
      const lang = normLibLang(b.dataset.libLang);
      if (lang === normLibLang(ui.libLang)) return;
      setLibLang(lang);
    };
  });

  // 통계 구분 탭 (영어책 · 한글책 · 집중듣기 · 흘려듣기)
  $$('#statCatSwitch button').forEach(b => {
    b.onclick = () => {
      const cat = b.dataset.cat || 'english';
      if (cat === ui.statCat) return;
      ui.statCat = cat;
      ui.period = null;          // 기간 선택은 구분마다 뜻이 달라서 초기화
      ui.statKindPeriod = 'all';
      const kindTabsEl = $('#statKindTabs');
      if (kindTabsEl) kindTabsEl.scrollLeft = 0;
      syncStatCatSwitch();
      syncStatUnits();
      renderStats();
      saveUiMemory();
    };
  });

  // (단계별 보기 연도 · 종류별 보기 학년도는 각 렌더 함수에서 ‹ › 버튼에 직접 연결한다)

  // 종류별 보기 기간 탭 (전체 · 1월~12월)
  const kindTabs = $('#statKindTabs');
  if (kindTabs) kindTabs.addEventListener('click', (e) => {
    const btn = e.target.closest('button[data-per]');
    if (!btn || btn.dataset.per === ui.statKindPeriod) return;
    ui.statKindPeriod = btn.dataset.per;
    renderStatKindView(statsReads());
  });

  // (집중듣기 · 흘려듣기 연도 선택은 #listenSyNav 버튼으로 처리한다)

  // 통계 오른쪽 위 권수 | 쪽수 단위 탭
  $$('#statUnitSwitch button').forEach(b => {
    b.onclick = () => {
      ui.statUnit = b.dataset.unit === 'pages' ? 'pages' : 'books';
      syncStatUnits();
      renderStats();
      saveUiMemory();
    };
  });
  if ($('#pageStageMode')) $('#pageStageMode').onchange = (e) => {
    ui.stageMode = e.target.value;
    if ($('#stageMode')) $('#stageMode').value = ui.stageMode;
    renderPageStageChart();
  };
  const timeYearSel = $('#timeYearSel');
  if (timeYearSel) {
    timeYearSel.onchange = (e) => {
      ui.timeStatYear = e.target.value;
      renderTimeStats();
    };
  }

  /* 책나무 — 바코드 스캔 (조회 전용: 도서 정보 시트만 연다) */
  $('#btnLibBarcode') && ($('#btnLibBarcode').onclick = () => {
    const wrap = $('#libCamWrap');
    if (wrap && !wrap.hidden) { wrap.hidden = true; stopCamera(); return; }
    if (wrap) wrap.hidden = false;
    startCamera('lib');
  });
  $('#btnLibStopCam') && ($('#btnLibStopCam').onclick = () => {
    const wrap = $('#libCamWrap');
    if (wrap) wrap.hidden = true;
    stopCamera();
  });

  let qTimer = null;
  const libQIsbn = (v) => {
    const digits = String(v || '').replace(/[^0-9Xx]/g, '');
    if (digits.length !== 10 && digits.length !== 13) return null;
    return cleanIsbn(digits);
  };
  $('#q').addEventListener('input', (e) => {
    const v = e.target.value.trim();
    clearTimeout(qTimer);
    /* 영어영상·수학문제집 탭에는 ISBN 조회가 없다 — 숫자도 그냥 검색어로 본다 */
    const isbn = (isVideoLib() || isMathLib()) ? null : libQIsbn(v);
    if (isbn) { qTimer = setTimeout(() => handleLibIsbn(isbn), 220); return; }
    libScanMsg('');
    qTimer = setTimeout(() => { ui.q = v; renderLibrary(true); }, 200);
  });
  $('#q').addEventListener('keydown', (e) => {
    if (e.key !== 'Enter') return;
    const isbn = (isVideoLib() || isMathLib()) ? null : libQIsbn(e.target.value.trim());
    if (isbn) { e.preventDefault(); clearTimeout(qTimer); handleLibIsbn(isbn); }
  });
  /* 책나무 — 돋보기 버튼: 지금 #q 값으로 바로 검색 (ISBN이면 도서 정보 시트) */
  $('#btnLibSearch') && ($('#btnLibSearch').onclick = () => {
    const el = $('#q');
    if (!el) return;
    const v = el.value.trim();
    if (!v) { el.focus(); return; }
    clearTimeout(qTimer);
    const isbn = (isVideoLib() || isMathLib()) ? null : libQIsbn(v);
    if (isbn) { handleLibIsbn(isbn); return; }
    libScanMsg('');
    ui.q = v;
    renderLibrary(true);
  });
  const elLevel = $('#levelSel'), elRead = $('#readSel'), elSort = $('#sortSel');
  if (elLevel) elLevel.onchange = (e) => { ui.level = e.target.value; renderLibrary(true); };
  if (elRead) elRead.onchange = (e) => { ui.read = e.target.value; renderLibrary(true); };
  if (elSort) elSort.onchange = (e) => { ui.sort = e.target.value; renderLibrary(true); };
  $('#btnMore').onclick = () => renderLibrary(false);

  // 위클리 보기 — 월 스트립 좌우 이동
  const wkShift = (dir) => {
    const strip = $('#wkMonths');
    if (strip) strip.scrollLeft += dir * Math.max(120, strip.clientWidth * 0.6);
  };
  if ($('#wkMonthPrev')) $('#wkMonthPrev').onclick = () => wkShift(-1);
  if ($('#wkMonthNext')) $('#wkMonthNext').onclick = () => wkShift(1);

  // (월별 읽은 책 연도는 renderMonthChart 에서 ‹ › 버튼에 직접 연결한다)
  $('#stageMode').onchange = (e) => {
    ui.stageMode = e.target.value;
    if ($('#pageStageMode')) $('#pageStageMode').value = ui.stageMode;
    renderStats();
  };

  if ($('#btnCam')) $('#btnCam').onclick = () => startCamera('bug');
  $$('.cam-torch').forEach(btn => {
    btn.onclick = async () => {
      const t = camStream && camStream.getVideoTracks()[0];
      if (!t) return;
      try { await t.applyConstraints({ advanced: [{ torch: !t.getSettings().torch }] }); } catch (e) {}
    };
  });
  if ($('#btnManual')) $('#btnManual').onclick = manualSearch;
  if ($('#manualInput')) $('#manualInput').addEventListener('keydown', e => { if (e.key === 'Enter') manualSearch(); });

  $('#btnExport').onclick = exportJSON;
  /* 읽은책 목록 엑셀(.xlsx) — 설정 탭 [다운로드] 와 책벌레 읽은책 목록 [엑셀] (2027-01-02) */
  if ($('#btnReadsXlsx')) $('#btnReadsXlsx').onclick = () => runReadsXlsxExport($('#btnReadsXlsx'), () => downloadAllReadsXlsx());
  if ($('#btnHistXlsx')) $('#btnHistXlsx').onclick = () => runReadsXlsxExport($('#btnHistXlsx'), () => downloadChildReadsXlsx(ui.bugWho, ui.bugTab === 'english' ? 'english' : 'korean'));
  $('#btnImport').onclick = () => $('#fileImport').click();
  $('#fileImport').onchange = (e) => { const f = e.target.files[0]; if (f) importJSON(f); e.target.value = ''; };
  $('#btnReset').onclick = () => {
    if (!confirm('이 기기의 읽은 기록을 모두 지울까요? 되돌릴 수 없습니다.')) return;
    Store.setState({ v: 1, seeded: true, reads: [], custom: [] });
    Store.save(); reindex(); renderSettings(); renderLibrary(true);
    toast('기록을 지웠어요');
  };
  // 카카오 책 검색 API 키 (설정 탭)
  if ($('#btnKakaoKeySave')) $('#btnKakaoKeySave').onclick = () => {
    const v = ($('#kakaoKey').value || '').trim();
    Store.saveSettings({ kakaoKey: v });
    refreshOnlineSectionForKeyChange();
    renderSettings();
    toast(v ? '카카오 책 검색 키를 저장했어요' : '카카오 키를 비웠어요 — Google Books · Open Library로만 검색합니다');
  };
  if ($('#btnKakaoKeyDelete')) $('#btnKakaoKeyDelete').onclick = () => {
    Store.saveSettings({ kakaoKey: '' });
    const el = $('#kakaoKey');
    if (el) el.value = '';
    refreshOnlineSectionForKeyChange();
    renderSettings();
    toast('카카오 키를 삭제했어요');
  };
  if ($('#btnKakaoKeyTest')) $('#btnKakaoKeyTest').onclick = async () => {
    const v = ($('#kakaoKey').value || '').trim();
    const info = $('#kakaoKeyInfo');
    if (!v) { if (info) info.textContent = '키를 먼저 넣어 주세요.'; return; }
    if (info) info.textContent = '카카오에 확인하는 중…';
    try {
      const docs = await testKakaoKey(v);
      if (info) info.textContent = `✅ 연결됨 — 테스트 검색 '아몬드' 결과 ${docs.length}건` + (docs[0] ? ` (${docs[0].title.replace(/<[^>]*>/g, '')})` : '');
    } catch (e) {
      if (info) info.textContent = '❌ ' + (e.message || '연결 실패') + ' — 키를 다시 확인해 주세요.';
    }
  };

  $('#syncKind').onchange = (e) => { Store.saveSettings({ syncKind: e.target.value }); renderSettings(); };
  $('#syncTarget').onchange = (e) => { Store.saveSettings({ syncTarget: e.target.value.trim() }); renderSettings(); };
  $('#syncToken').onchange = (e) => { Store.saveSettings({ syncToken: e.target.value.trim() }); renderSettings(); };
  $('#btnSyncNow').onclick = async () => {
    $('#syncInfo').textContent = '동기화 중…';
    try { await Store.syncNow(); reindex(); renderSettings(); renderLibrary(true); toast('동기화했어요'); }
    catch (e) { $('#syncInfo').textContent = '동기화 실패: ' + e.message; }
  };
  Store.onSync(msg => { const el = $('#syncInfo'); if (el) el.textContent = msg; });
}

/* ============================================================ 시작 */
/* 상단 헤더(.topbar) 높이를 CSS 변수로 알려 준다 — 책나무 고정 검색줄이 헤더 바로 아래에 붙도록 (2026-12-21) */
function syncTopbarHeightVar() {
  const tb = document.querySelector('.topbar');
  if (!tb) return;
  const h = tb.getBoundingClientRect().height;
  if (h > 0) document.documentElement.style.setProperty('--topbar-h', h + 'px');
  const nav = document.querySelector('.tabbar');
  if (nav) {
    const nh = nav.getBoundingClientRect().height;
    if (nh > 0) document.documentElement.style.setProperty('--tabbar-h', nh + 'px');
  }
}

/* 2026-12-29 요청: 솔루토이 위인·미니 3권(b09711·b09788·b09756)을 도서 목록에서 지웠다.
   이미 기기에 시드된 localStorage 에 삭제된 ID 참조가 남아 있으면 한 번만 정리한다. */
function cleanupDeletedSoluBooksOnce() {
  const KEY = 'chaeknamu.cleanup.deletedSolu1229.v1';
  try { if (localStorage.getItem(KEY)) return; } catch (e) { return; }
  const DEL = { b09711: 1, b09788: 1, b09756: 1 };
  const hit = x => !!x && (DEL[x.bid] || DEL[x.id]);
  let changed = false;
  for (const k of ['reads', 'reading', 'listening', 'owned']) {
    const arr = Store.state[k];
    if (!Array.isArray(arr)) continue;
    const left = arr.filter(x => !hit(x));
    if (left.length !== arr.length) { Store.state[k] = left; changed = true; }
  }
  if (Store.state.bookPages && typeof Store.state.bookPages === 'object') {
    for (const id in DEL) {
      if (Object.prototype.hasOwnProperty.call(Store.state.bookPages, id)) { delete Store.state.bookPages[id]; changed = true; }
    }
  }
  if (Array.isArray(Store.state.custom)) {
    const left = Store.state.custom.filter(c => !(c && DEL[c.id]));
    if (left.length !== Store.state.custom.length) { Store.state.custom = left; changed = true; }
  }
  if (Store.state.levelFix && typeof Store.state.levelFix === 'object') {
    for (const id in DEL) {
      if (Object.prototype.hasOwnProperty.call(Store.state.levelFix, id)) { delete Store.state.levelFix[id]; changed = true; }
    }
  }
  if (changed) { reindex(); Store.save(); }
  try { localStorage.setItem(KEY, '1'); } catch (e) {}
}

/* 2026-12-29 요청: 중복 항목 2권을 기존 책으로 병합했다 — b02742(얘야, 아무개야, 거시기야! : 삼백이의 칠일장 1 · 위클리 3학년) → b16537,
   b21472(Pickles to Pittsburgh: Cloudy with a Chance of Meatballs 2) → b06207.
   이미 기기에 시드된 localStorage 에 남은 삭제 ID 참조를 기존 책 ID 로 옮기고 한 번만 정리한다. */
function cleanupMergedBooks1229Once() {
  const KEY = 'chaeknamu.cleanup.mergedBooks1229.v1';
  try { if (localStorage.getItem(KEY)) return; } catch (e) { return; }
  const MOVE = { b02742: 'b16537', b21472: 'b06207' };
  let changed = false;

  /* 읽음 기록 — 기존 책에 같은 아이 읽음이 없으면 옮기고, 있으면 삭제된 ID 쪽만 지운다 */
  const reads = Array.isArray(Store.state.reads) ? Store.state.reads : [];
  const hasWho = (list, bid, who) => list.some(x => x && x.bid === bid && x.who === who);
  const nextReads = [];
  for (const r of reads) {
    if (!r || !MOVE[r.bid]) { nextReads.push(r); continue; }
    changed = true;
    const to = MOVE[r.bid];
    if (hasWho(nextReads, to, r.who) || hasWho(reads, to, r.who)) continue;
    nextReads.push(Object.assign({}, r, { bid: to }));
  }
  if (changed) Store.state.reads = nextReads;

  /* 목록형 상태에서 삭제된 ID 를 기존 책 ID 로 바꾼다 (같은 항목이 이미 있으면 뺀다) */
  const fixList = (arr, same) => {
    if (!Array.isArray(arr) || !arr.some(x => x && MOVE[x.bid])) return arr;
    const out = [];
    for (const x of arr) {
      if (!x || !MOVE[x.bid]) { out.push(x); continue; }
      changed = true;
      const to = MOVE[x.bid];
      if (same && arr.some(y => y && y.bid === to && same(x, y))) continue;
      out.push(Object.assign({}, x, { bid: to }));
    }
    return out;
  };
  Store.state.reading = fixList(Store.state.reading, (x, y) => x.who === y.who);
  Store.state.listening = fixList(Store.state.listening, (x, y) => x.who === y.who && (x.date || '') === (y.date || ''));
  Store.state.owned = fixList(Store.state.owned, (x, y) => x.who === y.who);

  /* 쪽수 기억 — 삭제된 ID 키를 기존 책으로 옮긴다 */
  if (Store.state.bookPages && typeof Store.state.bookPages === 'object') {
    for (const old in MOVE) {
      if (!Object.prototype.hasOwnProperty.call(Store.state.bookPages, old)) continue;
      const to = MOVE[old];
      if (!Object.prototype.hasOwnProperty.call(Store.state.bookPages, to)) Store.state.bookPages[to] = Store.state.bookPages[old];
      delete Store.state.bookPages[old];
      changed = true;
    }
  }

  /* 직접 등록한 책에 남은 삭제 ID 시리즈 연결은 기존 책으로 바꾼다 */
  for (const c of (Store.state.custom || [])) {
    if (c && c.series && MOVE[c.series]) { c.series = MOVE[c.series]; changed = true; }
  }

  /* 집중듣기 목록에 삭제된 ID 가 남아 있으면 기존 책 정보로 바꾼다 */
  for (const n of (Store.state.notes || [])) {
    const list = n && n.items && n.items.listen && Array.isArray(n.items.listen.books) ? n.items.listen.books : null;
    if (!list) continue;
    for (const bk of list) {
      if (!bk || !MOVE[bk.id]) continue;
      const to = MOVE[bk.id];
      const dest = typeof bookOf === 'function' ? bookOf(to) : null;
      bk.id = to;
      if (dest) { bk.title = dest.title || bk.title; bk.level = dest.level || ''; bk.cover = dest.cover || null; }
      changed = true;
    }
  }

  if (changed) { reindex(); Store.save(); }
  try { localStorage.setItem(KEY, '1'); } catch (e) {}
}

/* 2026-12-30 요청: Fancy Nancy 시리즈 정리 — 영책베스트 J1-J5 의 중복 스텁 b10700(Fancy Nancy: Just My Luck!)을
   b20885(Just My Luck · 영어책)로 병합했다. 이미 기기에 시드된 localStorage 에 남은 삭제 ID 참조를 기존 책 ID 로 옮기고 한 번만 정리한다. */
function cleanupMergedBooks1230Once() {
  const KEY = 'chaeknamu.cleanup.mergedBooks1230.v1';
  try { if (localStorage.getItem(KEY)) return; } catch (e) { return; }
  const MOVE = { b10700: 'b20885' };
  let changed = false;

  /* 읽음 기록 — 기존 책에 같은 아이 읽음이 없으면 옮기고, 있으면 삭제된 ID 쪽만 지운다 */
  const reads = Array.isArray(Store.state.reads) ? Store.state.reads : [];
  const hasWho = (list, bid, who) => list.some(x => x && x.bid === bid && x.who === who);
  const nextReads = [];
  for (const r of reads) {
    if (!r || !MOVE[r.bid]) { nextReads.push(r); continue; }
    changed = true;
    const to = MOVE[r.bid];
    if (hasWho(nextReads, to, r.who) || hasWho(reads, to, r.who)) continue;
    nextReads.push(Object.assign({}, r, { bid: to }));
  }
  if (changed) Store.state.reads = nextReads;

  /* 목록형 상태에서 삭제된 ID 를 기존 책 ID 로 바꾼다 (같은 항목이 이미 있으면 뺀다) */
  const fixList = (arr, same) => {
    if (!Array.isArray(arr) || !arr.some(x => x && MOVE[x.bid])) return arr;
    const out = [];
    for (const x of arr) {
      if (!x || !MOVE[x.bid]) { out.push(x); continue; }
      changed = true;
      const to = MOVE[x.bid];
      if (same && arr.some(y => y && y.bid === to && same(x, y))) continue;
      out.push(Object.assign({}, x, { bid: to }));
    }
    return out;
  };
  Store.state.reading = fixList(Store.state.reading, (x, y) => x.who === y.who);
  Store.state.listening = fixList(Store.state.listening, (x, y) => x.who === y.who && (x.date || '') === (y.date || ''));
  Store.state.owned = fixList(Store.state.owned, (x, y) => x.who === y.who);

  /* 쪽수 기억 — 삭제된 ID 키를 기존 책으로 옮긴다 */
  if (Store.state.bookPages && typeof Store.state.bookPages === 'object') {
    for (const old in MOVE) {
      if (!Object.prototype.hasOwnProperty.call(Store.state.bookPages, old)) continue;
      const to = MOVE[old];
      if (!Object.prototype.hasOwnProperty.call(Store.state.bookPages, to)) Store.state.bookPages[to] = Store.state.bookPages[old];
      delete Store.state.bookPages[old];
      changed = true;
    }
  }

  /* 직접 등록한 책에 남은 삭제 ID 시리즈 연결은 기존 책으로 바꾼다 */
  for (const c of (Store.state.custom || [])) {
    if (c && c.series && MOVE[c.series]) { c.series = MOVE[c.series]; changed = true; }
  }

  /* 집중듣기 목록에 삭제된 ID 가 남아 있으면 기존 책 정보로 바꾼다 */
  for (const n of (Store.state.notes || [])) {
    const list = n && n.items && n.items.listen && Array.isArray(n.items.listen.books) ? n.items.listen.books : null;
    if (!list) continue;
    for (const bk of list) {
      if (!bk || !MOVE[bk.id]) continue;
      const to = MOVE[bk.id];
      const dest = typeof bookOf === 'function' ? bookOf(to) : null;
      bk.id = to;
      if (dest) { bk.title = dest.title || bk.title; bk.level = dest.level || ''; bk.cover = dest.cover || null; }
      changed = true;
    }
  }

  if (changed) { reindex(); Store.save(); }
  try { localStorage.setItem(KEY, '1'); } catch (e) {}
}

/* 2026-12-31 정정: Peppa Pig 'Hide and Seek'(b15167) 에 잘못 붙어 시드된 은우 2026-12-17 읽음은
   Anthony Browne 'Hide and Seek'(b18711) 의 기록이었다. 시드된 기록(logSeeded 에 키가 있는 것)만
   한 번 걷어 낸다 — b18711 쪽은 seedReadLogs 가 새로 넣는다. */
function cleanupHideAndSeekFix1231Once() {
  const KEY = 'chaeknamu.cleanup.hideAndSeekFix1231.v1';
  try { if (localStorage.getItem(KEY)) return; } catch (e) { return; }
  const k = 'b15167|eunwoo|2026-12-17';
  const seeded = !!(Store.state.logSeeded && Store.state.logSeeded[k]);
  if (seeded && Array.isArray(Store.state.reads)) {
    const left = Store.state.reads.filter(r => !(r && r.bid === 'b15167' && r.who === 'eunwoo' && r.date === '2026-12-17'));
    if (left.length !== Store.state.reads.length) { Store.state.reads = left; reindex(); Store.save(); }
  }
  try { localStorage.setItem(KEY, '1'); } catch (e) {}
}

/* 2027-01-02: 온라인 검색 결과를 확인 없이 자동 등록하던 문제로 이 기기에 저장된 보조 바코드 책
   (9781510103597 → b11249, 9788958855828 → b14308)을 한 번만 정리한다. 읽음·읽는 중·집중듣기·보유·쪽수·
   학습노트에 남은 custom id 는 진짜 책 ID 로 옮겨 기록이 사라지지 않게 한 뒤, 잘못 등록된 책만 지운다. */
function cleanupBadCustomAltIsbn0102Once() {
  const KEY = 'rt_cleanup_bad_custom_20270102';
  try { if (localStorage.getItem(KEY)) return; } catch (e) { return; }
  const BY_ISBN = { '9781510103597': 'b11249', '9788958855828': 'b14308' };
  const customs = Array.isArray(Store.state.custom) ? Store.state.custom : [];
  const MOVE = {};
  for (const c of customs) {
    if (!c || !c.id) continue;
    const digits = String(c.isbn13 == null ? '' : c.isbn13).replace(/[^0-9Xx]/g, '');
    const to = BY_ISBN[digits] || BY_ISBN[isbn13Of(c.isbn13)];
    if (to) MOVE[c.id] = to;
  }
  if (!Object.keys(MOVE).length) { try { localStorage.setItem(KEY, '1'); } catch (e) {} return; }

  /* 읽음 기록 — 진짜 책 ID 로 옮긴다. 같은 아이·같은 날짜·같은 메모의 기록이 진짜 책에 이미 있을 때만 하나로 합치고,
     다른 날짜 기록은 하나도 잃지 않도록 모두 옮긴다. */
  const reads = Array.isArray(Store.state.reads) ? Store.state.reads : [];
  const readKeyOf = (r, bid) => [bid, r.who || '', r.date || '', r.note || ''].join('|');
  const keepReadKeys = new Set(reads.filter(r => r && !MOVE[r.bid]).map(r => readKeyOf(r, r.bid)));
  const movedReadKeys = new Set();
  const nextReads = [];
  for (const r of reads) {
    if (!r) continue;
    if (!MOVE[r.bid]) { nextReads.push(r); continue; }
    const to = MOVE[r.bid];
    const k = readKeyOf(r, to);
    if (keepReadKeys.has(k) || movedReadKeys.has(k)) continue;
    movedReadKeys.add(k);
    nextReads.push(Object.assign({}, r, { bid: to }));
  }
  Store.state.reads = nextReads;

  /* 목록형 상태(읽는 중·집중듣기·보유)의 책 ID 를 진짜 책으로 바꾼다 */
  const fixList = (arr, same) => {
    if (!Array.isArray(arr) || !arr.some(x => x && MOVE[x.bid])) return arr;
    const out = [];
    for (const x of arr) {
      if (!x || !MOVE[x.bid]) { out.push(x); continue; }
      const to = MOVE[x.bid];
      if (same && arr.some(y => y && y.bid === to && same(x, y))) continue;
      out.push(Object.assign({}, x, { bid: to }));
    }
    return out;
  };
  Store.state.reading = fixList(Store.state.reading, (x, y) => x.who === y.who);
  Store.state.listening = fixList(Store.state.listening, (x, y) => x.who === y.who && (x.date || '') === (y.date || ''));
  Store.state.owned = fixList(Store.state.owned, (x, y) => x.who === y.who);

  /* 쪽수 기억 — 잘못 등록된 ID 키를 진짜 책으로 옮긴다 */
  if (Store.state.bookPages && typeof Store.state.bookPages === 'object') {
    for (const old in MOVE) {
      if (!Object.prototype.hasOwnProperty.call(Store.state.bookPages, old)) continue;
      const to = MOVE[old];
      if (!Object.prototype.hasOwnProperty.call(Store.state.bookPages, to)) Store.state.bookPages[to] = Store.state.bookPages[old];
      delete Store.state.bookPages[old];
    }
  }

  /* 학습노트의 집중듣기 목록에 남은 책 ID */
  for (const n of (Store.state.notes || [])) {
    const list = n && n.items && n.items.listen && Array.isArray(n.items.listen.books) ? n.items.listen.books : null;
    if (!list) continue;
    for (const bk of list) {
      if (!bk || !MOVE[bk.id]) continue;
      const to = MOVE[bk.id];
      const dest = typeof bookOf === 'function' ? bookOf(to) : null;
      bk.id = to;
      if (dest) { bk.title = dest.title || bk.title; bk.level = dest.level || ''; bk.cover = dest.cover || null; }
    }
  }

  /* 잘못 등록된 책을 목록에서 지운다 */
  const before = customs.length;
  Store.state.custom = customs.filter(c => !(c && MOVE[c.id]));
  const removed = before - Store.state.custom.length;

  reindex();
  Store.save();
  if (removed > 0) toast(`잘못 등록된 바코드 책 ${removed}권을 정리했어요`);
  try { localStorage.setItem(KEY, '1'); } catch (e) {}
}

/* 2027-01-02 요청: 제목 중복 4건 병합 — b05287(비밀의 화원 · 호즈슨) → b16787(호지슨), b20902(Spaceships and rockets 낱권) → b23029(DK Readers b22964),
   b20786(Crayons Trick or Treat · Penguin) → b20787(HarperCollins, 보조 바코드 9780593621028), b20812(Penguin · Walker DVD판) → b20797(보조 바코드 9781406359121).
   이미 기기에 시드된 localStorage 에 남은 삭제 ID 참조를 기존 책 ID 로 옮기고 한 번만 정리한다. */
function cleanupMergedBooks0102Once() {
  const KEY = 'chaeknamu.cleanup.mergedBooks0102.v1';
  try { if (localStorage.getItem(KEY)) return; } catch (e) { return; }
  const MOVE = { b05287: 'b16787', b20902: 'b23029', b20786: 'b20787', b20812: 'b20797' };
  let changed = false;

  /* 읽음 기록 — 기존 책에 같은 아이 읽음이 없으면 옮기고, 있으면 삭제된 ID 쪽만 지운다 */
  const reads = Array.isArray(Store.state.reads) ? Store.state.reads : [];
  const hasWho = (list, bid, who) => list.some(x => x && x.bid === bid && x.who === who);
  const nextReads = [];
  for (const r of reads) {
    if (!r || !MOVE[r.bid]) { nextReads.push(r); continue; }
    changed = true;
    const to = MOVE[r.bid];
    if (hasWho(nextReads, to, r.who) || hasWho(reads, to, r.who)) continue;
    nextReads.push(Object.assign({}, r, { bid: to }));
  }
  if (changed) Store.state.reads = nextReads;

  /* 목록형 상태에서 삭제된 ID 를 기존 책 ID 로 바꾼다 (같은 항목이 이미 있으면 뺀다) */
  const fixList = (arr, same) => {
    if (!Array.isArray(arr) || !arr.some(x => x && MOVE[x.bid])) return arr;
    const out = [];
    for (const x of arr) {
      if (!x || !MOVE[x.bid]) { out.push(x); continue; }
      changed = true;
      const to = MOVE[x.bid];
      if (same && arr.some(y => y && y.bid === to && same(x, y))) continue;
      out.push(Object.assign({}, x, { bid: to }));
    }
    return out;
  };
  Store.state.reading = fixList(Store.state.reading, (x, y) => x.who === y.who);
  Store.state.listening = fixList(Store.state.listening, (x, y) => x.who === y.who && (x.date || '') === (y.date || ''));
  Store.state.owned = fixList(Store.state.owned, (x, y) => x.who === y.who);

  /* 쪽수 기억 — 삭제된 ID 키를 기존 책으로 옮긴다 */
  if (Store.state.bookPages && typeof Store.state.bookPages === 'object') {
    for (const old in MOVE) {
      if (!Object.prototype.hasOwnProperty.call(Store.state.bookPages, old)) continue;
      const to = MOVE[old];
      if (!Object.prototype.hasOwnProperty.call(Store.state.bookPages, to)) Store.state.bookPages[to] = Store.state.bookPages[old];
      delete Store.state.bookPages[old];
      changed = true;
    }
  }

  /* 직접 등록한 책에 남은 삭제 ID 시리즈 연결은 기존 책으로 바꾼다 */
  for (const c of (Store.state.custom || [])) {
    if (c && c.series && MOVE[c.series]) { c.series = MOVE[c.series]; changed = true; }
  }

  /* 집중듣기 목록에 삭제된 ID 가 남아 있으면 기존 책 정보로 바꾼다 */
  for (const n of (Store.state.notes || [])) {
    const list = n && n.items && n.items.listen && Array.isArray(n.items.listen.books) ? n.items.listen.books : null;
    if (!list) continue;
    for (const bk of list) {
      if (!bk || !MOVE[bk.id]) continue;
      const to = MOVE[bk.id];
      const dest = typeof bookOf === 'function' ? bookOf(to) : null;
      bk.id = to;
      if (dest) { bk.title = dest.title || bk.title; bk.level = dest.level || ''; bk.cover = dest.cover || null; }
      changed = true;
    }
  }

  if (changed) { reindex(); Store.save(); }
  try { localStorage.setItem(KEY, '1'); } catch (e) {}
}

/* 검색창 커스텀 × 지우기 버튼 (2026-12-31) — #q · #bugSearchInput · #bugListenQ · #bugStreamQ
   입력값이 있을 때만 .show 로 보이고, 누르면 값을 비운 뒤 input 이벤트로 기존 검색을 다시 돌린다. */
function initSearchClearButtons() {
  document.querySelectorAll('.search-clear-btn').forEach(btn => {
    const inp = document.getElementById(btn.getAttribute('data-clear-for') || '');
    if (!inp) return;
    const sync = () => btn.classList.toggle('show', !!inp.value);
    inp.addEventListener('input', sync);
    inp.addEventListener('change', sync);
    btn.addEventListener('mousedown', e => e.preventDefault());
    btn.addEventListener('click', () => {
      if (!inp.value) { sync(); return; }
      inp.value = '';
      inp.dispatchEvent(new Event('input', { bubbles: true }));
      try { inp.focus({ preventScroll: true }); } catch (e) { try { inp.focus(); } catch (e2) {} }
      sync();
    });
    sync();
  });
}
function init() {
  Store.load();
  cleanupNetflixVideoOnce();
  seedInitialReads();
  reindex();
  seedReadLogs();
  seedNotes();
  seedChallengeDefaults();
  cleanupRemovedVideoV0645Once();
  cleanupRemovedSeriesBooksOnce();
  cleanupDeletedSoluBooksOnce();
  cleanupMergedBooks1229Once();
  cleanupMergedBooks1230Once();
  cleanupHideAndSeekFix1231Once();
  cleanupBadCustomAltIsbn0102Once();
  cleanupMergedBooks0102Once();
  wire();
  initSearchClearButtons();
  buildCatChips();
  buildLevelOptions();
  updateBookshelfCounts();
  const elRead = $('#readSel');
  if (elRead) elRead.value = '';
  renderLibrary(true);

  /* 직전에 보던 화면·탭 상태 되살리기 (저장값이 없는 첫 방문이면 책벌레 · 은우) */
  const mem = loadUiMemory();
  let startView = 'scan';
  const hashView = (location.hash || '').replace(/^#/, '').trim();
  if (VALID_VIEWS.indexOf(hashView) >= 0) startView = hashView;
  else if (mem && VALID_VIEWS.indexOf(mem.view) >= 0) startView = mem.view;
  if (mem) {
    if (mem.who === 'eunwoo' || mem.who === 'jiu') {
      ui.who = mem.who; ui.bugWho = mem.who; ui.pfWho = mem.who; ui.noteWho = mem.who;
    }
    if (['korean', 'english', 'listen', 'stream'].indexOf(mem.bugTab) >= 0) ui.bugTab = mem.bugTab;
    if (['english', 'korean', 'listen', 'stream'].indexOf(mem.statCat) >= 0) ui.statCat = mem.statCat;
    if (mem.statKind === 'books' || mem.statKind === 'time') ui.statKind = mem.statKind;
    if (mem.unitV === 'pages' && (mem.statUnit === 'books' || mem.statUnit === 'pages')) { ui.statUnit = mem.statUnit; ui.statStageUnit = mem.statUnit; }
    if (mem.pfMode === 'write' || mem.pfMode === 'view') ui.pfMode = mem.pfMode;
    if (mem.libLang === 'ko' || mem.libLang === 'en' || mem.libLang === 'video' || mem.libLang === 'math') ui.libLang = mem.libLang;
  }
  resetStatsDatesToToday();
  /* 한글책이면 그 아이의 학년 위클리, 영어책이면 첫 분류, 영어영상이면 첫 단계(JD1), 수학문제집이면 첫 학교급(초등) */
  ui.cat = normLibLang(ui.libLang) === 'ko' ? weeklyCatFor(ui.who) : '';
  ui.catAll = false;
  ui.koSub = 'weekly'; ui.koStage = '';
  ui.enSub = 'best'; ui.enStage = ''; ui.enStageKind = ''; ui.enBestCat = '';
  buildCatChips();
  buildLevelOptions();
  syncChildSwitches();
  syncLibLangSwitch();
  syncTopbarHeightVar();
  window.addEventListener('resize', syncTopbarHeightVar);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(syncTopbarHeightVar);
  showView(startView);
  navInitHistory();
  $('#dataInfo') && (null);
  const s = Store.getSettings();
  if (s.syncKind !== 'local' && s.syncTarget) {
    Store.syncNow().then(() => { reindex(); renderLibrary(true); }).catch(() => {});
  }
}
/* 잠금 해제 뒤 js/auth.js 가 app.js 를 늦게 불러오는 경우가 있어, 이미
   문서가 준비돼 있으면 바로 시작한다. */
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
else init();


window.quickRegisterRead = function(bid) {
  addRead(bid, ui.bugWho, todayStr());
  toast(`${whoName(ui.bugWho)} 읽음으로 등록되었어요!`);
  const resBox = $('#bugSearchResults');
  if (resBox) { resBox.innerHTML = ''; resBox.hidden = true; }
  const searchInput = $('#bugSearchInput');
  if (searchInput) searchInput.value = '';
  renderBug();
  updateBookshelfCounts();
};


window.quickCreateAndRead = function(title, isEng) {
  const t = (title || '').trim();
  if (!t) return;
  const lvlEl = document.getElementById('quickCustomLevel');
  const level = lvlEl ? lvlEl.value : '';
  const id = 'c_' + Date.now();
  Store.state.custom = Store.state.custom || [];
  Store.state.custom.push({
    id,
    title: t,
    author: '',
    isbn13: '',
    cover: null,
    category: isEng ? '새 영어책' : '새 한글책',
    stage: level || '직접 등록',
    substage: '',
    level: level,
    initialRead: { eunwoo: false, jiu: false }
  });
  reindex();
  Store.save();
  const resBox = $('#bugSearchResults');
  if (resBox) { resBox.innerHTML = ''; resBox.hidden = true; }
  /* 새 책도 같은 '읽은책 입력' 카드로 들어간다 */
  openBookPick(id);
  toast(`'${t}' 새 책으로 등록했어요. 쪽수를 적고 아래 버튼을 눌러 주세요.`, 3200);
};


window.promptReadingPage = function(bid) {
  const p = prompt('몇 쪽까지 읽었나요? (예: 45)');
  if (p === null) return;
  const pages = p.trim();
  if (!pages) return;
  addReadingBook(bid, ui.bugWho, pages);
};

function addReadingBook(bid, who, pages, extra) {
  Store.state.reading = Store.state.reading || [];
  const ex = extra || {};
  const date = ex.date || todayStr();
  const b = bookOf(bid);
  const ko = b ? isKoBook(b) : true;
  const level = b ? (b.level || '') : '';
  // 기존 같은 책 읽는 중이 있으면 갱신, 없으면 추가
  const exist = Store.state.reading.find(r => r.bid === bid && r.who === who);
  if (exist) {
    exist.pages = pages;
    exist.start = ex.start !== undefined ? ex.start : (exist.start || '');
    exist.end = ex.end !== undefined ? ex.end : (exist.end || '');
    exist.date = date;
    exist.ko = ko;
    exist.level = level;
  } else {
    Store.state.reading.push({
      id: 'rb_' + Date.now(),
      bid,
      who,
      pages,
      start: ex.start || '',
      end: ex.end || '',
      date,
      ko,
      level
    });
  }
  Store.save();
  renderBug();
  toast(`🔖 '${pages}쪽까지 읽는 중'으로 등록했어요!`);
}

window.finishReadingBook = function(id) {
  Store.state.reading = Store.state.reading || [];
  const item = Store.state.reading.find(r => r.id === id);
  if (!item) return;

  // 완독 처리: reads에 추가 (읽던 쪽수도 함께 남긴다)
  addRead(item.bid, item.who, todayStr(), {
    startPage: item.start || '',
    endPage: item.end || '',
    pages: item.pages || ''
  });
  reindex();
  // reading에서 제거
  Store.state.reading = Store.state.reading.filter(r => r.id !== id);
  Store.save();
  renderBug();
  updateBookshelfCounts();
  toast('완독했습니다! 읽은 기록에 등록되었어요.');
};

window.editReadingPage = function(id) {
  Store.state.reading = Store.state.reading || [];
  const item = Store.state.reading.find(r => r.id === id);
  if (!item) return;
  const p = prompt('몇 쪽까지 읽었나요?', item.pages || '');
  if (p === null) return;
  item.pages = p.trim();
  Store.save();
  renderBug();
  toast('쪽수를 수정했어요');
};

window.stopReadingBook = function(id) {
  Store.state.reading = Store.state.reading || [];
  Store.state.reading = Store.state.reading.filter(r => r.id !== id);
  Store.save();
  renderBug();
  toast('읽는 중 목록에서 삭제했습니다');
};
