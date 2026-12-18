"""Build the translation memory index work/tm-<lang>.sqlite from the TM sources listed in config.json.

Usage: python tools/build_tm.py

Supported sources (config.json "tm" list; order = tier priority, first tier wins):
  *.tmx      TMX exported from Trados or any CAT tool
  *.sdltm    Trados Studio translation memory (read directly, read-only)
  <folder>   Rhino localization folder (e.g. D:/GitHub/rhino_localization/Rhino or .../Rhino/de-de):
             English="..." / Localized="..." pairs from the language's XML files = Rhino UI strings
Only en-* -> <your language> pairs are imported; others are skipped.
"""
import html
import re
import sqlite3
import time
from pathlib import Path
from xml.etree import ElementTree as ET

from common import LANGS, WORK, language, load_config, tm_db, utf8_stdout

XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
TMX_SKIP = {"bpt", "ept", "ph", "it", "ut"}  # TMX inline tags: keep only their tail text
ID_RE = re.compile(r"\[\[\d+\]?\s*\]\]?")  # Rhino string ids such as [[97]] (also the malformed "[[1] ]")
WS_RE = re.compile(r"\s+")


def norm(s):
    return WS_RE.sub(" ", ID_RE.sub("", s)).strip()


class Target:
    """Language-code matcher for the configured target language."""

    def __init__(self, code):
        self.codes = {c.lower() for c in LANGS[code]["codes"]}

    def match(self, c):
        return (c or "").lower().replace("_", "-") in self.codes


def is_en(c):
    return (c or "").lower().startswith("en")


# ---------- TMX ----------
def tmx_text(seg):
    parts = [seg.text or ""]
    for child in seg:
        if child.tag not in TMX_SKIP:
            parts.append(tmx_text(child))
        parts.append(child.tail or "")
    return "".join(parts)


def read_tmx(path, target):
    for _, tu in ET.iterparse(path, events=("end",)):
        if tu.tag != "tu":
            continue
        src = tgt = None
        for tuv in tu.findall("tuv"):
            seg, code = tuv.find("seg"), tuv.get(XML_LANG) or tuv.get("lang")
            if seg is None:
                continue
            if is_en(code):
                src = tmx_text(seg)
            elif target.match(code):
                tgt = tmx_text(seg)
        date, uses = tu.get("changedate", ""), int(tu.get("usagecount") or 0)
        tu.clear()
        if src and tgt:
            yield src, tgt, date, uses


# ---------- SDLTM (SQLite) ----------
# Character references that XML 1.0 forbids (control chars other than tab/LF/CR); some TMs contain them.
BAD_CHARREF_RE = re.compile(r"&#(?:x0*(?:[0-8bcef]|1[0-9a-f])|0*(?:[0-8]|1[124-9]|2[0-9]|3[01]));", re.I)


def sdltm_text(xml):
    root = ET.fromstring(BAD_CHARREF_RE.sub("", xml))
    return "".join(v.text or "" for v in root.iter("Value"))


def read_sdltm(path, target):
    con = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        tms = {i: (s, t) for i, s, t in con.execute("SELECT id, source_language, target_language FROM translation_memories")}
        ok = [i for i, (s, t) in tms.items() if is_en(s) and target.match(t)]
        if not ok:
            print(f"  language pair does not match: {sorted(set(tms.values()))}")
            return
        q = ("SELECT source_segment, target_segment, change_date, usage_counter FROM translation_units"
             f" WHERE translation_memory_id IN ({','.join('?' * len(ok))})")
        for s, t, date, uses in con.execute(q, ok):
            if s and t:
                yield sdltm_text(s), sdltm_text(t), re.sub(r"\D", "", date or "")[:14], uses or 0
    finally:
        con.close()


# ---------- Rhino localization XML ----------
PAIR_RE = re.compile(r'\bEnglish="([^"]*)"[^>]*?\bLocalized="([^"]*)"', re.S)
ACCEL_RE = re.compile(r"\(&\w\)|&(?=\w)")  # menu accelerators: "文件(&F)", "&File"


def rhino_text(s):
    s = html.unescape(s).removeprefix("Command::")
    s = s.replace('\\"', '"').replace("\\n", " ").replace("\\t", " ").replace("\\r", " ")
    return ACCEL_RE.sub("", s).replace("&&", "&")


def read_rhino_xml(folder, code):
    folder = Path(folder)
    if (folder / code).is_dir():  # given the Rhino root that contains all language folders
        folder = folder / code
    files = sorted((folder / "XML").rglob("*.xml")) + sorted((folder / "Language Files").glob("*.xml"))
    if not files:
        print(f"  no XML files found under {folder}")
        return
    for f in files:
        raw = f.read_text(encoding="utf-8-sig", errors="replace")
        date = time.strftime("%Y%m%d", time.localtime(f.stat().st_mtime))
        for en, loc in PAIR_RE.findall(raw):
            en, loc = rhino_text(en), rhino_text(loc)
            if norm(en) != norm(loc):  # identical = untranslated (or command names kept in English)
                yield en, loc, date, 0


def read_source(entry, code, target):
    p = Path(entry["path"])
    if p.is_dir():
        return read_rhino_xml(p, code)
    if p.suffix.lower() == ".tmx":
        return read_tmx(p, target)
    if p.suffix.lower() == ".sdltm":
        return read_sdltm(p, target)
    raise ValueError(f"unsupported TM type: {p} (use .tmx, .sdltm or a Rhino localization folder)")


def main():
    cfg = load_config()
    code = language(cfg)
    sources = cfg.get("tm", [])
    if not sources:
        raise SystemExit("No TM sources in config.json. Add one: python tools/configure.py add-tm <path> --tier <name>")
    WORK.mkdir(exist_ok=True)
    db = tm_db(code)
    tmp = db.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    con.executescript(
        "CREATE TABLE tu(id INTEGER PRIMARY KEY, src TEXT, tgt TEXT, tier TEXT, changedate TEXT, usagecount INTEGER);"
        "CREATE TABLE tiers(name TEXT PRIMARY KEY, priority INTEGER);")
    target = Target(code)
    tiers = list(dict.fromkeys(e["tier"] for e in sources))
    con.executemany("INSERT INTO tiers VALUES (?,?)", [(t, i) for i, t in enumerate(tiers)])
    for e in sources:
        print(f"{e['path']} -> tier '{e['tier']}'")
        if not Path(e["path"]).exists():
            print("  SKIPPED: path does not exist")
            continue
        seen = {}  # (src, tgt) -> [date, uses]; de-duplicate within one source
        for src, tgt, date, uses in read_source(e, code, target):
            src, tgt = norm(src), norm(tgt)
            if src and tgt:
                d = seen.setdefault((src, tgt), [date, 0])
                d[0], d[1] = max(d[0], date), d[1] + uses
        con.executemany("INSERT INTO tu(src,tgt,tier,changedate,usagecount) VALUES (?,?,?,?,?)",
                        [(s, t, e["tier"], d, u) for (s, t), (d, u) in seen.items()])
        print(f"  {len(seen)} unique pairs")
    con.executescript(
        "CREATE INDEX tu_src ON tu(src COLLATE NOCASE); CREATE INDEX tu_tier ON tu(tier);"
        "CREATE VIRTUAL TABLE tu_fts USING fts5(src, content='tu', content_rowid='id');"
        "INSERT INTO tu_fts(rowid, src) SELECT id, src FROM tu;")
    con.commit()
    total = con.execute("SELECT COUNT(*) FROM tu").fetchone()[0]
    con.close()
    tmp.replace(db)
    print(f"Total {total} entries, tiers (high -> low): {' > '.join(tiers)}\n-> {db}")


if __name__ == "__main__":
    utf8_stdout()
    main()
