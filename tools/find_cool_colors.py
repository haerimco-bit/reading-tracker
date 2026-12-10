#!/usr/bin/env python3
"""화면 전체에서 아직 차가운 색(파랑이 강한 색)을 쓰는 요소를 찾는다."""
import json, os, sys, datetime
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8819/index.html'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

books = json.load(open('/workspace/reading-tracker/data/books.json'))['books']
ko = next(b for b in books if (b.get('level') or '').startswith('JK') and b.get('pages'))
en = next(b for b in books if (b.get('level') or '').startswith('J') and not (b.get('level') or '').startswith('JK') and b.get('pages'))
today = datetime.date.today()
d = lambda n: (today - datetime.timedelta(days=n)).isoformat()
STATE = {'v': 1, 'seeded': True,
         'reads': [{'id': 'r1', 'bid': ko['id'], 'who': 'eunwoo', 'date': d(3), 'startPage': '1', 'endPage': '20', 'ts': 1}],
         'custom': [], 'notes': [], 'bookPages': {}, 'owned': [], 'listening': [],
         'customVideos': [], 'challenges': {}, 'reading': []}

JS = r"""
() => {
  const out = [];
  const seen = new Set();
  const grab = (el) => {
    const cs = getComputedStyle(el);
    const props = ['color','backgroundColor','borderTopColor','borderBottomColor','fill','stroke'];
    props.forEach(p => {
      const v = cs[p];
      const m = /rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([0-9.]+))?\)/.exec(v || '');
      if (!m) return;
      const [r,g,b] = [+m[1],+m[2],+m[3]];
      const a = m[4] === undefined ? 1 : parseFloat(m[4]);
      if (a === 0) return;
      if (b > r + 25 && b > 80) {
        const sel = el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).join('.') : '');
        const key = sel + '|' + p + '|' + v;
        if (seen.has(key)) return;
        seen.add(key);
        out.push({sel, prop: p, value: v, text: (el.textContent||'').trim().slice(0,30)});
      }
    });
  };
  document.querySelectorAll('*').forEach(grab);
  return out;
}
"""

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1200)
    all_cool = {}
    def scan(label):
        for it in page.evaluate(JS):
            all_cool.setdefault((it['sel'], it['prop'], it['value']), set()).add(label)
    scan('scan-input')
    page.fill('input[type="search"]', '마')
    page.wait_for_timeout(1500)
    scan('scan-result')
    for view in ['portfolio', 'library', 'stats', 'settings']:
        page.click(f'.tabbar button[data-view="{view}"]')
        page.wait_for_timeout(900)
        scan(view)
    # 모달(도서 정보 시트)도 확인
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(800)
    try:
        page.click('.bk-card, .book-card, .bst-card', timeout=3000)
        page.wait_for_timeout(900)
        scan('book-sheet')
    except Exception:
        pass
    b.close()

for (sel, prop, val), views in sorted(all_cool.items()):
    print(f"{val:28s} {prop:16s} {sel[:70]:70s} {','.join(sorted(views))}")
print('총', len(all_cool), '개')
