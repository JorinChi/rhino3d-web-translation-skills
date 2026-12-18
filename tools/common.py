"""Shared paths and per-translator configuration (config.json at the repo root, not committed)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config.json"
WORK = ROOT / "work"  # generated files: TM databases, todo.json, out.json (not committed)
LANGS = json.loads((ROOT / "languages.json").read_text(encoding="utf-8"))


def utf8_stdout():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


def load_config(required=True):
    if not CONFIG.exists():
        if required:
            sys.exit("config.json not found. Run first: python tools/configure.py init")
        return {}
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def save_config(cfg):
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def language(cfg):
    code = cfg.get("language", "")
    if code not in LANGS:
        sys.exit(f"Unknown language '{code}' in config.json. Supported: {', '.join(LANGS)}")
    return code


def lang_dir(code):
    return ROOT / "langs" / code


def tm_db(code):
    return WORK / f"tm-{code}.sqlite"


def trados_target_dir(cfg):
    """<Trados project>/<target language folder>, e.g. .../Rhino Web Localization/de-DE"""
    if not cfg.get("trados_project"):
        sys.exit("trados_project is not set. Run: python tools/configure.py init --trados <project folder>")
    return Path(cfg["trados_project"]) / LANGS[language(cfg)]["trados"]


def forbidden_terms(code):
    """langs/<code>/forbidden.txt: one term per line, '#' starts a comment. Matched case-sensitively."""
    f = lang_dir(code) / "forbidden.txt"
    if not f.exists():
        return []
    terms = []
    for line in f.read_text(encoding="utf-8").splitlines():
        t = line.split("#", 1)[0].strip()
        if t:
            terms.append(t)
    return terms
