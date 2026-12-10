#!/usr/bin/env python3
"""본문 글자 대비 점검 — 배경 대비 3:1 미만인 글자를 찾는다."""
import json, os, sys, datetime
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8819/index.html'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
books = json.load(open('/workspace/reading-tracker/data/books.json'))['books']
ko = next(b for b in books if (b.get('level') or '').startswith('JK') and b.get('pages'))
STATE = {'v': 1, 'seeded': True,
         'reads': [{'id': 'r1', 'bid': ko['id'], 'who': 'eunwoo', 'date': '2026-12-07', 'startPage': '1', 'endPage': '20', 'ts': 1}],
         'custom': [], 'notes': [], 'bookPages': {}, 'owned': [], 'listening': [],
         'customVideos': [], 'challenges': {}, 'reading': []}

JS = r"""
() => {
  const parse = (c) => { const m = /rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([0-9.]+))?\)/.exec(c||''); return m ? [+m[1],+m[2],+m[3], m[4]===undefined?1:parseFloat(m[4])] : null; };
  const lum = ([r,g,b]) => { const f = v => { v/=255; return v<=0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055,2.4); }; return 0.2126*f(r)+0.7152*f(g)+0.0722*f(b); };
  const blend = (fg, bg) => { const a = fg[3]; return [0,1,2].map(i => Math.round(fg[i]*a + bg[i]*(1-a))); };
  const bgOf = (el) => {
    let e = el;
    while (e) { const c = parse(getComputedStyle(e).backgroundColor); if (c && c[3] > 0.5) return c.slice(0,3); e = e.parentElement; }
    return [255,255,255];
  };
  const out = [];
  document.querySelectorAll('*').forEach(el => {
    const t = [...el.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim().length > 1);
    if (!t.length) return;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || parseFloat(cs.opacity) < 0.5) return;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return;
    const fg = parse(cs.color); if (!fg) return;
    const bg = bgOf(el);
    const fc = blend(fg, bg);
    const L1 = Math.max(lum(fc), lum(bg)), L2 = Math.min(lum(fc), lum(bg));
    const ratio = (L1 + 0.05) / (L2 + 0.05);
    if (ratio < 3) out.push({text: t.map(n=>n.textContent.trim()).join(' ').slice(0,28), color: cs.color, bg: 'rgb('+bg.join(',')+')', ratio: Math.round(ratio*100)/100, cls: typeof el.className === 'string' ? el.className : ''});
  });
  return out;
}
"""

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1000)
    rows = []
    for view in ['scan', 'portfolio', 'library', 'stats', 'settings']:
        page.click(f'.tabbar button[data-view="{view}"]')
        page.wait_for_timeout(900)
        for r in page.evaluate(JS):
            rows.append((view, r))
    b.close()

seen = set()
for view, r in rows:
    k = (r['cls'], r['color'], r['bg'])
    if k in seen:
        continue
    seen.add(k)
    print(f"{view:10s} {r['ratio']:5}  {r['color']:22s} on {r['bg']:18s} {r['cls'][:34]:34s} {r['text']}")
print('총', len(seen))
