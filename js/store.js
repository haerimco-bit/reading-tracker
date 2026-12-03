/* 책나무 저장소 — localStorage 기본 + (Gist / Supabase) 어댑터 자리
 *
 * 화면 코드는 Store.load() / Store.save() / Store.mutate() 만 쓰면 되고,
 * 저장 위치를 바꾸려면 어댑터만 갈아 끼우면 됩니다.
 */
const Store = (() => {
  const LS_STATE = 'chaeknamu.state.v1';
  const LS_SET = 'chaeknamu.settings.v1';

  const empty = () => ({ v: 1, seeded: false, reads: [], custom: [], notes: [] });

  let state = empty();
  let settings = { syncKind: 'local', syncTarget: '', syncToken: '' };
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
    settings = Object.assign({ syncKind: 'local', syncTarget: '', syncToken: '' },
      readLS(LS_SET, {}));
    if (!Array.isArray(state.reads)) state.reads = [];
    if (!Array.isArray(state.custom)) state.custom = [];
    if (!Array.isArray(state.notes)) state.notes = [];
    if (!Array.isArray(state.reading)) state.reading = [];
    if (!state.recentVideos || typeof state.recentVideos !== 'object') state.recentVideos = { eunwoo: [], jiu: [] };
    if (!Array.isArray(state.listening)) state.listening = [];
    if (!Array.isArray(state.customVideos)) state.customVideos = [];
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
    const videoMap = new Map();
    [...(a.customVideos || []), ...(b.customVideos || [])].forEach(v => { if (!videoMap.has(v.id)) videoMap.set(v.id, v); });
    const noteMap = new Map();
    [...(a.notes || []), ...(b.notes || [])].forEach(n => {
      const k = n.who + '|' + n.date;
      if (!noteMap.has(k) || (n.ts || 0) > (noteMap.get(k).ts || 0)) {
        noteMap.set(k, n);
      }
    });
    return {
      v: 1,
      seeded: a.seeded || b.seeded,
      reads: [...map.values()],
      custom: [...customMap.values()],
      customVideos: [...videoMap.values()],
      notes: [...noteMap.values()]
    };
  }

  function rid() {
    return 'r' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  }

  const NOTE_KEYS = ['video', 'audio', 'engListen', 'engRead', 'engWorkbook', 'koreanRead', 'math', 'exercise', 'piano'];

  function emptyNote(who, date) {
    const items = {};
    for (const k of NOTE_KEYS) items[k] = { min: 0, memo: '' };
    return { id: 'n_' + who + '_' + date, who, date, items, ts: Date.now() };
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
      found = { id: 'n_' + who + '_' + date, who, date, items: {}, ts: Date.now() };
      state.notes.push(found);
    }
    found.items = items;
    found.ts = Date.now();
    save();
    return found;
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
    get state() { return state; },
    set setState(s) { state = s; },
    rid,
    mergeStates
  };
})();
