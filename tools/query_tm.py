"""Query the translation memory work/tm-<lang>.sqlite (build it first: python tools/build_tm.py).

  python tools/query_tm.py --exact "Cancel"
  python tools/query_tm.py --fuzzy "Add licenses to your team" [--min 75]
  python tools/query_tm.py --term "Cloud Zoo" [--tier ui]   # source segments containing the term + their translations
  python tools/query_tm.py --tgt "Lizenz"                   # reverse lookup: translations containing the text
  python tools/query_tm.py --file content/en/x/index.md [--min 75]  # every sentence of a Markdown page
Without --tier, tiers are searched in priority order (config.json "tm" order); the first tier with results wins.
Options: --tier NAME  --limit N
"""
import argparse
import re
import sqlite3
import sys
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

from common import language, load_config, tm_db, utf8_stdout

WORD_RE = re.compile(r"\w{2,}")


def connect():
    db = tm_db(language(load_config()))
    if not db.exists():
        sys.exit(f"{db} not found. Run: python tools/build_tm.py")
    return sqlite3.connect(db)


def all_tiers(con):
    return [r[0] for r in con.execute("SELECT name FROM tiers ORDER BY priority")]


def first_hit(con, tier, fn):
    """Run fn(tier) for the given tier, or for each tier by priority until one returns results."""
    for t in ([tier] if tier else all_tiers(con)):
        rows = fn(t)
        if rows:
            return rows
    return []


def exact(con, text, tier, limit):
    return first_hit(con, tier, lambda t: con.execute(
        "SELECT src,tgt,tier,changedate,usagecount FROM tu WHERE src=? COLLATE NOCASE AND tier=?"
        " ORDER BY changedate DESC LIMIT ?", (text, t, limit)).fetchall())


def fuzzy(con, text, tier, minscore, limit):
    words = list(dict.fromkeys(WORD_RE.findall(text)))
    if not words:
        return []
    q = " OR ".join('"' + w.replace('"', '""') + '"' for w in words)
    low = text.lower()

    def one(t):
        rows = con.execute(
            "SELECT t.src,t.tgt,t.tier,t.changedate,t.usagecount FROM tu_fts f JOIN tu t ON t.id=f.rowid"
            " WHERE tu_fts MATCH ? AND t.tier=? ORDER BY bm25(tu_fts) LIMIT 300", (q, t)).fetchall()
        scored = [(SequenceMatcher(None, low, r[0].lower()).ratio() * 100, r) for r in rows]
        scored = [x for x in scored if x[0] >= minscore]
        scored.sort(key=lambda x: (x[0], x[1][3]), reverse=True)  # best score, then newest
        return scored[:limit]
    return first_hit(con, tier, one)


def like(con, column, text, tier):
    return first_hit(con, tier, lambda t: con.execute(
        f"SELECT src,tgt,tier FROM tu WHERE {column} LIKE ? AND tier=? LIMIT 5000", (f"%{text}%", t)).fetchall())


def split_page(path):
    """Plain-text sentences of a Hugo Markdown page (front matter, code blocks, shortcodes and markup removed)."""
    text = Path(path).read_text(encoding="utf-8-sig")
    text = re.sub(r"\A(\+\+\+|---).*?\n\1\n", "", text, flags=re.S)
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"\{\{[<%].*?[>%]\}\}", " ", text, flags=re.S)
    segs = []
    for line in text.splitlines():
        line = re.sub(r"^[#>*\-\s\d.]+", "", line)
        line = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", line)
        line = re.sub(r"[*_`]|\{#[^}]*\}", "", line).strip()
        segs += [s.strip() for s in re.split(r"(?<=[.!?])\s+", line) if WORD_RE.search(s)]
    return list(dict.fromkeys(segs))


def page(con, path, tier, minscore, limit):
    segs, hits = split_page(path), 0
    for s in segs:
        ex = exact(con, s, tier, 1)
        rows = [(100, ex[0])] if ex else fuzzy(con, s, tier, minscore, limit)
        if rows:
            hits += 1
            print(f"\nSOURCE: {s}")
            for score, r in rows:
                show(*r, prefix=f"  {score:.0f}% ")
    print(f"\n{len(segs)} sentences, {hits} with a match >= {minscore}%")


def show(src, tgt, tier, date, uses, prefix=""):
    print(f"{prefix}[{tier}] {src}\n    => {tgt}   ({date[:8]}, used {uses}x)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--exact"); g.add_argument("--fuzzy"); g.add_argument("--term"); g.add_argument("--tgt")
    g.add_argument("--file")
    ap.add_argument("--min", type=int, default=75)
    ap.add_argument("--tier")
    ap.add_argument("--limit", type=int, default=10)
    a = ap.parse_args()
    con = connect()
    if a.tier and a.tier not in all_tiers(con):
        sys.exit(f"Unknown tier '{a.tier}'. Tiers: {', '.join(all_tiers(con))}")
    if a.exact:
        for r in exact(con, a.exact, a.tier, a.limit):
            show(*r)
    elif a.file:
        page(con, a.file, a.tier, a.min, min(a.limit, 2))
    elif a.fuzzy:
        for score, r in fuzzy(con, a.fuzzy, a.tier, a.min, a.limit):
            show(*r, prefix=f"{score:.0f}% ")
    else:
        text, col = (a.term, "src") if a.term else (a.tgt, "tgt")
        rows = like(con, col, text, a.tier)
        print(f"{len(rows)} entries whose {'source' if a.term else 'translation'} contains \"{text}\""
              f" (max 5000). Most frequent {a.limit}:")
        for (s, t, tier), c in Counter(rows).most_common(a.limit):
            print(f"[{tier}] {s}\n    => {t}" + (f"   x{c}" if c > 1 else ""))


if __name__ == "__main__":
    utf8_stdout()
    main()
