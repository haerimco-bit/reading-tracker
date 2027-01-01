/* 책나무 저장소 — localStorage 기본 + (Gist / Supabase) 어댑터 자리
 *
 * 화면 코드는 Store.load() / Store.save() / Store.mutate() 만 쓰면 되고,
 * 저장 위치를 바꾸려면 어댑터만 갈아 끼우면 됩니다.
 */
const Store = (() => {
  const LS_STATE = 'chaeknamu.state.v1';
  const LS_SET = 'chaeknamu.settings.v1';

  const empty = () => ({ v: 1, seeded: false, reads: [], custom: [], notes: [], bookPages: {}, challenges: {}, chalSeed: {} });

  let state = empty();
  /* kakaoKey — 설정 탭에서 넣는 카카오 책 검색 REST API 키.
     이 기기 브라우저에만 저장되고 저장소(GitHub)에는 올라가지 않는다. */
  let settings = { syncKind: 'local', syncTarget: '', syncToken: '', kakaoKey: '' };
  let pushTimer = null;
  let onChange = () => {};

  function readLS(key, fb) {
    try { const s = localStorage.getItem(key); return s ? JSON.parse(s) : fb; }
    catch (e) { return fb; }
  }
  function writeLS(key, val) {
    try { localStorage.setItem(key, JSON.stringify(val)); return true; }
    catch (e) { console.warn('저장 실패', e); return false; }
  }

  /* ---------- cloud adapters (같은 인터페이스: pull()/push(state)) ---------- */
  const gist = {
    headers() {
      const h = { 'Accept': 'application/vnd.github+json' };
      if (settings.syncToken) h['Authorization'] = 'Bearer ' + settings.syncToken;
      return h;
    },
    async pull() {
      const id = settings.syncTarget.trim();
      if (!id) return null;
      const r = await fetch(`https://api.github.com/gists/${id}`, { headers: this.headers() });
      if (!r.ok) throw new Error('Gist 읽기 실패 ' + r.status);
      const j = await r.json();
      const f = j.files && (j.files['chaeknamu.json'] || Object.values(j.files)[0]);
      if (!f || !f.content) return null;
      return JSON.parse(f.content);
    },
    async push(data) {
      const id = settings.syncTarget.trim();
      if (!id) throw new Error('Gist ID가 없습니다');
      const body = {
        files: { 'chaeknamu.json': { content: JSON.stringify(data) } }
      };
      const r = await fetch(`https://api.github.com/gists/${id}`, {
        method: 'PATCH', headers: { ...this.headers(), 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      });
      if (!r.ok) throw new Error('Gist 저장 실패 ' + r.status);
    }
  };

  const supabase = {
    url() {
      const base = settings.syncTarget.trim().replace(/\/+$/, '');
      if (!base) throw new Error('Supabase URL이 없습니다');
      return base;
    },
    headers() {
      const h = { 'Content-Type': 'application/json' };
      const key = settings.syncToken.trim();
      if (key) { h['apikey'] = key; h['Authorization'] = 'Bearer ' + key; }
      return h;
    },
    async pull() {
      const r = await fetch(`${this.url()}/rest/v1/reading_state?id=eq.main&select=data`,
        { headers: this.headers() });
      if (!r.ok) throw new Error('Supabase 읽기 실패 ' + r.status);
      const rows = await r.json();
      return (rows && rows[0] && rows[0].data) || null;
    },
    async push(data) {
      const r = await fetch(`${this.url()}/rest/v1/reading_state?on_conflict=id`, {
        method: 'POST',
        headers: { ...this.headers(), 'Prefer': 'resolution=merge-duplicates' },
        body: JSON.stringify([{ id: 'main', data, updated_at: new Date().toISOString() }])
      });
      if (!r.ok) throw new Error('Supabase 저장 실패 ' + r.status);
    }
  };

  const cloud = () => settings.syncKind === 'gist' ? gist
    : settings.syncKind === 'supabase' ? supabase : null;

  /* ---------- public ---------- */
  function load() {
    state = readLS(LS_STATE, null) || empty();
    settings = Object.assign({ syncKind: 'local', syncTarget: '', syncToken: '', kakaoKey: '' },
      readLS(LS_SET, {}));
    if (typeof settings.kakaoKey !== 'string') settings.kakaoKey = '';
    if (!Array.isArray(state.reads)) state.reads = [];
    if (!Array.isArray(state.custom)) state.custom = [];
    if (!Array.isArray(state.notes)) state.notes = [];
    if (!Array.isArray(state.reading)) state.reading = [];
    if (!Array.isArray(state.owned)) state.owned = [];
    if (!state.recentVideos || typeof state.recentVideos !== 'object') state.recentVideos = { eunwoo: [], jiu: [] };
    if (!Array.isArray(state.listening)) state.listening = [];
    if (!Array.isArray(state.customVideos)) state.customVideos = [];
    if (!state.bookPages || typeof state.bookPages !== 'object') state.bookPages = {};
    /* 도전! 영어책 — { [who]: { english: [ {id,title,goal,start,end,created,updated} ] } }
       예전 단일 목표({ target, start, end, ... })가 있으면 목록 1건으로 옮겨 담는다. */
    if (!state.challenges || typeof state.challenges !== 'object' || Array.isArray(state.challenges)) state.challenges = {};
    if (!state.chalSeed || typeof state.chalSeed !== 'object' || Array.isArray(state.chalSeed)) state.chalSeed = {};
    {
      const c = state.challenges;
      for (const who of Object.keys(c)) {
        const w = c[who];
        if (!w || typeof w !== 'object' || Array.isArray(w)) { delete c[who]; continue; }
        for (const lang of ['korean', 'english']) {
          const v = w[lang];
          if (v == null || Array.isArray(v)) continue;
          if (typeof v === 'object' && +v.target > 0) {
            const nm = who === 'jiu' ? '지우' : '은우';
            w[lang] = [{
              id: 'legacy_' + who + '_' + lang,
              title: String(v.goal || '').trim() || (nm + '의 ' + v.target + '권읽기'),
              goal: +v.target, start: v.start || '', end: v.end || '',
              created: v.created || v.updated || Date.now(), updated: v.updated || v.created || Date.now()
            }];
          } else {
            delete w[lang];
          }
        }
      }
    }
    /* 포트폴리오 과목 설정 — 아이별 날짜 버전 { eunwoo: [{ effectiveFrom, ts, subjects }], jiu: [...] }
       기본값 생성·정리는 app.js 의 pfSubjectStore() 가 맡는다. */
    if (!state.pfSubjectVersions || typeof state.pfSubjectVersions !== 'object' || Array.isArray(state.pfSubjectVersions)) {
      state.pfSubjectVersions = {};
    }
    if (normalizeNotes()) writeLS(LS_STATE, state);
    return state;
  }

  function save() {
    writeLS(LS_STATE, state);
    schedulePush();
    onChange(state);
  }

  function saveSettings(s) {
    settings = Object.assign(settings, s);
    writeLS(LS_SET, settings);
  }

  function getSettings() { return { ...settings }; }

  function schedulePush() {
    const c = cloud();
    if (!c) return;
    clearTimeout(pushTimer);
    pushTimer = setTimeout(async () => {
      try { await c.push(state); markSync('동기화됨 ' + new Date().toLocaleTimeString('ko-KR')); }
      catch (e) { markSync('동기화 실패: ' + e.message); }
    }, 1500);
  }

  let syncNote = '';
  const syncListeners = [];
  function markSync(msg) { syncNote = msg; syncListeners.forEach(f => f(msg)); }
  function onSync(f) { syncListeners.push(f); }
  function getSyncNote() { return syncNote; }

  async function syncNow() {
    const c = cloud();
    if (!c) throw new Error('동기화 방식을 먼저 고르세요');
    const remote = await c.pull();
    let merged = state;
    if (remote && Array.isArray(remote.reads)) {
      merged = mergeStates(state, remote);
    }
    state = merged;
    normalizeNotes();
    writeLS(LS_STATE, state);
    await c.push(state);
    markSync('동기화 완료 ' + new Date().toLocaleTimeString('ko-KR'));
    onChange(state);
    return state;
  }

  /* 같은 책·같은 사람·같은 날짜 기록은 한 번만 남기고, 나머지는 그대로 합칩니다. */
  function mergeStates(a, b) {
    const key = r => [r.bid, r.who, r.date || '', r.note || ''].join('|');
    const map = new Map();
    [...(a.reads || []), ...(b.reads || [])].forEach(r => {
      const k = key(r);
      if (!map.has(k)) map.set(k, r);
      else {
        const cur = map.get(k);
        if (!cur.rating && r.rating) cur.rating = r.rating;
        if (!cur.memo && r.memo) cur.memo = r.memo;
      }
    });
    const customMap = new Map();
    [...(a.custom || []), ...(b.custom || [])].forEach(c => { if (!customMap.has(c.id)) customMap.set(c.id, c); });
    const ownedMap = new Map();
    [...(a.owned || []), ...(b.owned || [])].forEach(o => {
      const k = o.bid + '|' + o.who;
      if (!ownedMap.has(k) || (o.ts || 0) > (ownedMap.get(k).ts || 0)) ownedMap.set(k, o);
    });
    const videoMap = new Map();
    [...(a.customVideos || []), ...(b.customVideos || [])].forEach(v => { if (!videoMap.has(v.id)) videoMap.set(v.id, v); });
    const noteMap = new Map();
    [...(a.notes || []), ...(b.notes || [])].forEach(n => {
      const k = n.who + '|' + n.date;
      if (!noteMap.has(k) || (n.ts || 0) > (noteMap.get(k).ts || 0)) {
        noteMap.set(k, n);
      }
    });
    const bookPages = Object.assign({}, b.bookPages || {}, a.bookPages || {});
    /* 포트폴리오 과목 설정(아이별 날짜 버전) — 같은 아이·같은 적용일이면 최근에 고친 쪽, 나머지는 모두 합친다 */
    const pfSubjectVersions = {};
    for (const who of ['eunwoo', 'jiu']) {
      const map = new Map();
      const va = ((a.pfSubjectVersions || {})[who]) || [];
      const vb = ((b.pfSubjectVersions || {})[who]) || [];
      [...(Array.isArray(va) ? va : []), ...(Array.isArray(vb) ? vb : [])].forEach(v => {
        if (!v || !v.effectiveFrom) return;
        const k = v.effectiveFrom;
        if (!map.has(k) || (v.ts || 0) > (map.get(k).ts || 0)) map.set(k, v);
      });
      const arr = [...map.values()].sort((x, y) => String(x.effectiveFrom).localeCompare(String(y.effectiveFrom)));
      if (arr.length) pfSubjectVersions[who] = arr;
    }
    /* 도전! 영어책 — 아이·언어별 목록을 id 로 합치고 같은 id 는 최근에 고친 쪽을 남긴다 */
    const challenges = {};
    for (const who of ['eunwoo', 'jiu']) {
      const ca = (a.challenges || {})[who] || {}, cb = (b.challenges || {})[who] || {};
      const one = {};
      const asArr = (v, lang) => Array.isArray(v) ? v
        : (v && typeof v === 'object' && +v.target > 0 ? [{
          id: 'legacy_' + who + '_' + lang, goal: +v.target, start: v.start || '', end: v.end || '',
          title: String(v.goal || '').trim(), created: v.created || 0, updated: v.updated || 0
        }] : []);
      for (const lang of ['korean', 'english']) {
        const cmap = new Map();
        [...asArr(ca[lang], lang), ...asArr(cb[lang], lang)].forEach(it => {
          if (!it || !it.id) return;
          const cur = cmap.get(it.id);
          if (!cur || (it.updated || 0) > (cur.updated || 0)) cmap.set(it.id, it);
        });
        if (cmap.size) one[lang] = [...cmap.values()];
      }
      if (Object.keys(one).length) challenges[who] = one;
    }
    const chalSeed = Object.assign({}, b.chalSeed || {}, a.chalSeed || {});
    return {
      v: 1,
      seeded: a.seeded || b.seeded,
      reads: [...map.values()],
      custom: [...customMap.values()],
      owned: [...ownedMap.values()],
      customVideos: [...videoMap.values()],
      notes: [...noteMap.values()],
      bookPages,
      pfSubjectVersions,
      challenges,
      chalSeed
    };
  }

  function rid() {
    return 'r' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  }

  const NOTE_KEYS = ['video', 'audio', 'engListen', 'engRead', 'engWorkbook', 'koreanRead', 'math', 'exercise', 'piano'];

  /* 예전 포트폴리오·학습노트에서 쓰던 키 → 표준 과목 키 */
  const PF_LEGACY = { stream: 'video', streamAudio: 'audio', listen: 'engListen', engWb: 'engWorkbook', sports: 'exercise', music: 'piano' };

  /* 책벌레 기록(note.items)에서 포트폴리오 학습노트(note.pfItems)의 첫 값을 만든다.
     한 번만 옮겨 담고, 이후에는 '책벌레 불러오기'를 눌렀을 때만 넘어간다. */
  function derivePfItems(items) {
    const out = {};
    for (const k in (items || {})) {
      const dest = PF_LEGACY[k] || k;
      if (NOTE_KEYS.indexOf(dest) === -1) continue;
      const src = items[k] || {};
      const cur = out[dest] || { min: 0, memo: '' };
      out[dest] = {
        min: Math.max(cur.min || 0, src.min || 0),
        memo: cur.memo || src.memo || ''
      };
    }
    return out;
  }

  function normalizeNotes() {
    if (!Array.isArray(state.notes)) state.notes = [];
    let changed = false;
    for (const n of state.notes) {
      if (!n.items) { n.items = {}; changed = true; }
      for (const k of NOTE_KEYS) {
        if (!n.items[k]) { n.items[k] = { min: 0, memo: '' }; changed = true; }
      }
      if (n.pfItems === undefined || n.pfItems === null) {
        n.pfItems = derivePfItems(n.items);
        changed = true;
      }
      if (n.draftItems && typeof n.draftItems !== 'object') { n.draftItems = null; changed = true; }
    }
    return changed;
  }

  function emptyNote(who, date) {
    const items = {};
    for (const k of NOTE_KEYS) items[k] = { min: 0, memo: '' };
    return { id: 'n_' + who + '_' + date, who, date, items, pfItems: {}, draftItems: null, ts: Date.now() };
  }

  function getNote(who, date) {
    if (!Array.isArray(state.notes)) state.notes = [];
    if (!Array.isArray(state.reading)) state.reading = [];
    if (!state.recentVideos || typeof state.recentVideos !== 'object') state.recentVideos = { eunwoo: [], jiu: [] };
    if (!Array.isArray(state.listening)) state.listening = [];
    if (!Array.isArray(state.customVideos)) state.customVideos = [];
    const found = state.notes.find(n => n.who === who && n.date === date);
    if (!found) return emptyNote(who, date);
    const copy = JSON.parse(JSON.stringify(found));
    if (!copy.items) copy.items = {};
    for (const k of NOTE_KEYS) {
      if (!copy.items[k]) copy.items[k] = { min: 0, memo: '' };
    }
    if (!copy.pfItems) copy.pfItems = derivePfItems(copy.items);
    if (!copy.draftItems) copy.draftItems = null;
    return copy;
  }

  function saveNote(who, date, items) {
    if (!Array.isArray(state.notes)) state.notes = [];
    if (!Array.isArray(state.reading)) state.reading = [];
    if (!state.recentVideos || typeof state.recentVideos !== 'object') state.recentVideos = { eunwoo: [], jiu: [] };
    if (!Array.isArray(state.listening)) state.listening = [];
    if (!Array.isArray(state.customVideos)) state.customVideos = [];
    let found = state.notes.find(n => n.who === who && n.date === date);
    if (!found) {
      found = { id: 'n_' + who + '_' + date, who, date, items: {}, pfItems: {}, draftItems: null, ts: Date.now() };
      state.notes.push(found);
    }
    found.items = items;
    if (found.pfItems === undefined || found.pfItems === null) found.pfItems = {};
    found.ts = Date.now();
    save();
    return found;
  }

  /* ---------- 포트폴리오 학습노트 (책벌레 기록과 분리 저장) ---------- */
  function getPfItems(who, date) {
    const n = getNote(who, date);
    return { items: n.pfItems || {}, draft: n.draftItems || null };
  }

  function ensureNote(who, date) {
    if (!Array.isArray(state.notes)) state.notes = [];
    let found = state.notes.find(n => n.who === who && n.date === date);
    if (!found) {
      found = { id: 'n_' + who + '_' + date, who, date, items: {}, pfItems: {}, draftItems: null, ts: Date.now() };
      for (const k of NOTE_KEYS) found.items[k] = { min: 0, memo: '' };
      state.notes.push(found);
    }
    if (!found.items) found.items = {};
    if (!found.pfItems) found.pfItems = {};
    return found;
  }

  /* 입력(확정) — 통계에 반영되고 임시저장은 지운다 */
  function savePfItems(who, date, items) {
    const found = ensureNote(who, date);
    found.pfItems = items;
    found.draftItems = null;
    found.ts = Date.now();
    save();
    return found;
  }

  /* 임시저장 — 통계에는 아직 반영되지 않는다 */
  function savePfDraft(who, date, items) {
    const found = ensureNote(who, date);
    found.draftItems = items;
    found.ts = Date.now();
    save();
    return found;
  }

  function clearPfDraft(who, date) {
    const found = state.notes.find(n => n.who === who && n.date === date);
    if (!found || !found.draftItems) return false;
    found.draftItems = null;
    save();
    return true;
  }

  function listNotes(who) {
    if (!Array.isArray(state.notes)) state.notes = [];
    if (!Array.isArray(state.reading)) state.reading = [];
    if (!state.recentVideos || typeof state.recentVideos !== 'object') state.recentVideos = { eunwoo: [], jiu: [] };
    if (!Array.isArray(state.listening)) state.listening = [];
    if (!Array.isArray(state.customVideos)) state.customVideos = [];
    const arr = who && who !== 'all' ? state.notes.filter(n => n.who === who) : state.notes;
    return arr.slice().sort((a, b) => (b.date || '').localeCompare(a.date || ''));
  }

  return {
    load, save, saveSettings, getSettings, syncNow, onSync, getSyncNote,
    NOTE_KEYS, getNote, saveNote, listNotes,
    getPfItems, savePfItems, savePfDraft, clearPfDraft,
    get state() { return state; },
    set setState(s) { state = s; },
    rid,
    mergeStates
  };
})();
