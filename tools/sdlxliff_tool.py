"""Trados .sdlxliff helper for any target language. Standard library only.
Paths default to config.json (Trados target folder) and work/ (todo.json, out.json, TM database).

  python tools/sdlxliff_tool.py extract [--dir D] [--todo F]          # export empty target segments (deduplicated by source)
  python tools/sdlxliff_tool.py tm      [--todo F] [--db F]           # attach 100% TM matches (tier priority from the TM)
  python tools/sdlxliff_tool.py check   [--todo F] [--out F]          # validate tags, XML, Markdown emphasis; warn on forbidden terms
  python tools/sdlxliff_tool.py apply   [--dir D] [--todo F] [--out F]  # write translations back (status Draft, origin mt/Claude)
  python tools/sdlxliff_tool.py mdcheck [--dir D] [--fix]             # check existing translations for broken **/* and forbidden terms

out.json: [{"id": 0, "tgt": "..."}]; inline tags in tgt must match src exactly.
Close the project in Trados Studio before apply / mdcheck --fix.
"""
import argparse, collections, glob, html, json, os, re, sys, unicodedata
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

from common import WORK, forbidden_terms, language, load_config, tm_db, trados_target_dir, utf8_stdout

X = 'urn:oasis:names:tc:xliff:document:1.2'; S = 'http://sdl.com/FileTypes/SdlXliff/1.0'
NS = {'x': X, 'sdl': S}
ET.register_namespace('', X); ET.register_namespace('sdl', S)  # never serialize with ns0: prefixes (Trados cannot open them)

def inner(el):
    s = escape(el.text or '')
    for c in el:
        s += ET.tostring(c, encoding='unicode')  # includes tail
    return re.sub(r'\s+xmlns(:\w+)?="[^"]+"', '', s).replace('ns0:', '').replace('<x:', '<').replace('</x:', '</')

def segs(path):
    tree = ET.parse(path)
    for tu in tree.getroot().iter(f'{{{X}}}trans-unit'):
        if tu.get('translate') == 'no': continue
        ss = tu.find('x:seg-source', NS); tg = tu.find('x:target', NS)
        if ss is None or tg is None: continue
        defs = {d.get('id'): d for d in tu.iter(f'{{{S}}}seg')}
        tmrk = {m.get('mid'): m for m in tg.iter(f'{{{X}}}mrk') if m.get('mtype') == 'seg'}
        for m in ss.iter(f'{{{X}}}mrk'):
            if m.get('mtype') != 'seg': continue
            yield tree, tu, m, tmrk.get(m.get('mid')), defs.get(m.get('mid'))

def files(d):
    fs = sorted(glob.glob(os.path.join(d, '**', '*.sdlxliff'), recursive=True))
    if not fs: sys.exit(f'No .sdlxliff files under {d}')
    return fs

def extract(d, out):
    todo = collections.OrderedDict(); tagdefs = {}
    for f in files(d):
        defs = tag_defs(open(f, encoding='utf-8').read())
        for _, _, m, t, _ in segs(f):
            if t is not None and ''.join(t.itertext()).strip(): continue
            src = inner(m)
            todo.setdefault(src, []).append([os.path.relpath(f, d), m.get('mid')])
            if src not in tagdefs:
                ids = set(re.findall(r'<(?:g|x) id="([^"]+)"', src))
                tagdefs[src] = {k: v for k, v in defs.items() if k in ids}
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    json.dump([{'id': i, 'src': s, 'where': w, 'tags': tagdefs.get(s, {})} for i, (s, w) in enumerate(todo.items())],
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(len(todo), 'unique segments ->', out)

def tags(s): return collections.Counter(re.findall(r'<[^>]+>', s))

def check(todo, out, terms):
    T = json.load(open(todo, encoding='utf-8'))
    src = {x['id']: x['src'] for x in T}; tdefs = {x['id']: x.get('tags') for x in T}
    tgt = {int(x['id']): x['tgt'] for x in json.load(open(out, encoding='utf-8'))}
    bad = [i for i in src if i not in tgt]
    if bad: print(f'MISSING {len(bad)} ids, first: {bad[:20]}')
    for i, t in tgt.items():
        if i not in src: bad.append(i); print('UNKNOWN id', i); continue
        if tags(src[i]) != tags(t): bad.append(i); print('TAG', i, src[i], '=>', t); continue
        try: ET.fromstring(f'<r xmlns="{X}">{t}</r>')
        except ET.ParseError as e: bad.append(i); print('XML', i, e, t); continue
        if tdefs.get(i):
            probs = md_problems(t, tdefs[i])
            if probs:
                bad.append(i); fixed = md_fix(t, tdefs[i])
                print('MD', i, render(t, tdefs[i])[0], '|', '; '.join(probs))
                print('   suggested =>', fixed)
        warn_terms(f'#{i}', t, terms)
    print('OK' if not bad else f'{len(bad)} problems'); return not bad

def plain(s):
    s = re.sub(r'<[^>]+>', '', s).replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')
    return re.sub(r'\s+', ' ', s).strip()

def warn_terms(where, t, terms):
    hits = [w for w in terms if w in plain(t)]
    if hits: print('WARN TERM', where, '/'.join(hits), '|', plain(t))
    return bool(hits)

# ---------- Markdown emphasis (**, *, _) next to letters/punctuation: CommonMark flanking rules ----------
# Mostly bites CJK targets (no spaces between words), but the rule is language-independent.
def tag_defs(raw):
    """Read the file header <tag id> definitions -> {id: [bpt, ept, ph]} (unescaped)."""
    d = {}
    for m in re.finditer(r'<tag id="([^"]+)">(.*?)</tag>', raw, re.S):
        g = lambda n: (lambda r: html.unescape(r.group(1)) if r else '')(re.search(rf'<{n}\b[^>]*>(.*?)</{n}>', m.group(2), re.S))
        d[m.group(1)] = [g('bpt'), g('ept'), g('ph')]
    return d

TOK = re.compile(r'<g\b[^>]*\bid="([^"]+)"[^>]*>|(</g>)|<x\b[^>]*\bid="([^"]+)"[^>]*/>|<[^>]+>|&[#\w]+;|[^<&]', re.S)
def render(t, defs):
    """Render target XML back to Markdown. Returns (text, emphasis tags [(open_tok, close_tok, start, end, delim)], tokens)."""
    toks = []; out = ''; st = []; emph = []
    for m in TOK.finditer(t):
        a = len(out)
        if m.group(1):
            r = defs.get(m.group(1), ['', '', ''])[0]; st.append((len(toks), m.group(1), a))
        elif m.group(2):
            if st:
                oi, gid, oa = st.pop(); r = defs.get(gid, ['', '', ''])[1]; b = defs.get(gid, ['', '', ''])[0]
                if b and re.fullmatch(r'[*_]+', b): emph.append((oi, len(toks), oa, a, b))
            else: r = ''
        elif m.group(3): r = defs.get(m.group(3), ['', '', ''])[2]
        elif m.group(0).startswith('<'): r = ''
        elif m.group(0).startswith('&'): r = html.unescape(m.group(0))
        else: r = m.group(0)
        out += r; toks.append((m.start(), m.end(), a, len(out)))
    return out, emph, toks

def _cat(c):
    if c is None or c.isspace(): return 'ws'
    return 'p' if unicodedata.category(c)[0] in 'PS' else 'l'

def _around(s, a, b, ch):
    """Characters just outside the whole run of ch around s[a:b]."""
    while a > 0 and s[a-1] == ch: a -= 1
    while b < len(s) and s[b] == ch: b += 1
    return (s[a-1] if a else None), (s[b] if b < len(s) else None)

def _bad(s, emph):
    res = []
    for oi, ci, oa, ca, d in emph:
        p, n = _around(s, oa, oa + len(d), d[0])
        if _cat(p) == 'l' and _cat(n) == 'p': res.append(('open', oi, ci, f'opening {d} between "{p}" and "{n}"'))
        p, n = _around(s, ca, ca + len(d), d[0])
        if _cat(p) == 'p' and _cat(n) == 'l': res.append(('close', oi, ci, f'closing {d} between "{p}" and "{n}"'))
    return res

def md_problems(t, defs):
    s, emph, _ = render(t, defs)
    return [x[3] for x in _bad(s, emph)]

MOVE_OUT = '。！？；：，、'  # full-width sentence punctuation is moved outside the closing tag
def md_fix(t, defs, _depth=0):
    """Opening problem: add a space before <g>. Closing problem: move full-width punctuation out of </g>, else add a space after it."""
    s, emph, toks = render(t, defs)
    probs = _bad(s, emph)
    if not probs or _depth > 5: return t
    kind, oi, ci, _ = probs[0]
    if kind == 'open':
        pos = toks[oi][0]; t = t[:pos] + ' ' + t[pos:]
    else:
        cs, ce = toks[ci][0], toks[ci][1]
        prev = toks[ci-1] if ci > 0 else None
        if prev and t[prev[0]:prev[1]] in MOVE_OUT and ci - 1 > oi:
            ch = t[prev[0]:prev[1]]; t = t[:prev[0]] + t[cs:ce] + ch + t[ce:]
        else:
            t = t[:ce] + ' ' + t[ce:]
    return md_fix(t, defs, _depth + 1)

def seg_spans(raw):
    """(mid, content start, content end) of every mtype="seg" mrk inside <target>; supports nested mrk."""
    for tg in re.finditer(r'<target>(.*?)</target>', raw, re.S):
        base = tg.start(1); body = tg.group(1)
        for m in re.finditer(r'<mrk mtype="seg" mid="([^"]+)">', body):
            i = m.end(); depth = 1
            for mm in re.finditer(r'<mrk\b[^>]*?(/?)>|</mrk>', body[i:]):
                if mm.group(0) == '</mrk>': depth -= 1
                elif not mm.group(1): depth += 1
                if depth == 0: yield m.group(1), base + i, base + i + mm.start(); break

def mdcheck(d, terms, fix=False):
    nf = ns = nt = 0
    for f in files(d):
        raw = open(f, encoding='utf-8', newline='').read(); defs = tag_defs(raw); edits = []
        rel = os.path.relpath(f, d)
        for mid, a, b in seg_spans(raw):
            t = raw[a:b]
            nt += warn_terms(f'{rel} #{mid}', t, terms)
            probs = md_problems(t, defs)
            if not probs: continue
            new = md_fix(t, defs)
            print(f'{rel} #{mid}: {render(t, defs)[0]}')
            print('   ', '; '.join(probs)); print('   =>', render(new, defs)[0])
            if new != t and not md_problems(new, defs): edits.append((a, b, new))
            ns += 1
        if edits: nf += 1
        if fix and edits:
            for a, b, new in sorted(edits, reverse=True): raw = raw[:a] + new + raw[b:]
            open(f, 'w', encoding='utf-8', newline='').write(raw)
    print(f'{ns} segments with Markdown emphasis problems in {nf} files' + (' (fixed)' if fix else ''))
    print(f'{nt} segments contain forbidden terms (WARN TERM; review manually)')
    return ns

def apply(d, todo, out, terms):
    if not check(todo, out, terms): sys.exit(1)
    src2id = {x['src']: x['id'] for x in json.load(open(todo, encoding='utf-8'))}
    tgt = {int(x['id']): x['tgt'] for x in json.load(open(out, encoding='utf-8'))}
    n = 0
    for f in files(d):
        raw = open(f, 'rb').read(); head = raw[:raw.index(b'?>') + 2]  # keep BOM + XML declaration
        tree = None; ch = 0
        for tree, tu, m, t, sd in segs(f):
            if t is not None and ''.join(t.itertext()).strip(): continue
            i = src2id.get(inner(m))
            if i is None or i not in tgt: continue
            new = ET.fromstring(f'<mrk xmlns="{X}" mtype="seg" mid="{m.get("mid")}">{tgt[i]}</mrk>')
            if t is None:
                tu.find('x:target', NS).append(new)
            else:
                t.clear(); t.attrib.update(new.attrib); t.text = new.text; t.extend(list(new))
            if sd is not None:
                for a in ('percent', 'text-match', 'struct-match', 'locked'): sd.attrib.pop(a, None)
                sd.set('conf', 'Draft'); sd.set('origin', 'mt'); sd.set('origin-system', 'Claude')
            ch += 1
        if ch:  # only rewrite files that actually changed
            body = ET.tostring(tree.getroot(), encoding='unicode').encode('utf-8')
            open(f, 'wb').write(head + body); n += ch
    print(n, 'segments written')

def tm(todo, db):
    import sqlite3
    if not os.path.exists(db): sys.exit(f'{db} not found. Run: python tools/build_tm.py')
    con = sqlite3.connect(db); T = json.load(open(todo, encoding='utf-8')); hit = 0
    tiers = [r[0] for r in con.execute('SELECT name FROM tiers ORDER BY priority')]
    for x in T:
        p = plain(x['src']); x.pop('tm', None)
        for tier in tiers:
            rows = con.execute('SELECT tgt FROM tu WHERE src=? AND tier=? ORDER BY changedate DESC LIMIT 3', (p, tier)).fetchall()
            if rows:
                x['tm'] = {'tier': tier, 'tgt': [r[0] for r in rows], 'has_tags': '<' in x['src']}; hit += 1; break
    json.dump(T, open(todo, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(f'{hit}/{len(T)} segments have a 100% TM match (tiers: {" > ".join(tiers)})')

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['extract', 'tm', 'check', 'apply', 'mdcheck'])
    ap.add_argument('--dir', help='Trados target-language folder (default: from config.json)')
    ap.add_argument('--todo', default=str(WORK / 'todo.json'))
    ap.add_argument('--out', default=str(WORK / 'out.json'))
    ap.add_argument('--db', help='TM database (default: work/tm-<lang>.sqlite)')
    ap.add_argument('--fix', action='store_true', help='mdcheck: fix Markdown emphasis in place (confirmation status unchanged)')
    a = ap.parse_args()
    cfg = load_config(); lang = language(cfg); terms = forbidden_terms(lang)
    d = a.dir or (str(trados_target_dir(cfg)) if a.cmd in ('extract', 'apply', 'mdcheck') else None)
    if a.cmd == 'extract': extract(d, a.todo)
    elif a.cmd == 'tm': tm(a.todo, a.db or str(tm_db(lang)))
    elif a.cmd == 'check': sys.exit(0 if check(a.todo, a.out, terms) else 1)
    elif a.cmd == 'apply': apply(d, a.todo, a.out, terms)
    elif a.cmd == 'mdcheck': sys.exit(1 if mdcheck(d, terms, a.fix) and not a.fix else 0)

if __name__ == '__main__':
    utf8_stdout()
    main()
