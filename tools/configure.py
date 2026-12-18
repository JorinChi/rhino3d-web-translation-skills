"""Per-translator setup. Writes config.json (not committed).

  python tools/configure.py init [--lang de-de] [--trados <project folder>] [--rhino-loc <Rhino localization folder>]
        Choose your language and paths (asks interactively for anything not given).
        Creates langs/<lang>/ from langs/_template/ if your language has no glossary yet.
  python tools/configure.py add-tm <path> [--tier NAME]
        Register a TM source: .tmx, .sdltm (Trados TM) or a Rhino localization folder.
        Tier order in config.json = priority (first = highest). Then run: python tools/build_tm.py
  python tools/configure.py remove-tm <path>
  python tools/configure.py show
        Print the current language, paths and TM sources (the translation skill runs this first).
  python tools/configure.py install-skill [--target claude|codex|all] [--dest <skills folder>]
        Install the translation skills (skills/*: Trados, rhino3d.com pages) for Claude Code (~/.claude/skills)
        or Codex (~/.agents/skills) with this repo's path filled in. The default target is claude for backward compatibility.
"""
import argparse
import os
import shutil
import sys
from pathlib import Path

from common import CONFIG, LANGS, ROOT, lang_dir, language, load_config, save_config, tm_db, trados_target_dir, utf8_stdout

SKILL_SOURCES = ROOT / "skills"


def ask(prompt, default=""):
    if not sys.stdin.isatty():
        return default
    try:
        v = input(f"{prompt}{f' [{default}]' if default else ''}: ").strip()
    except EOFError:  # e.g. stdin redirected from NUL on Windows
        return default
    return v or default


def pick_language(current):
    codes = list(LANGS)
    for i, c in enumerate(codes, 1):
        print(f"  {i:2}. {c}  {LANGS[c]['name']} / {LANGS[c]['native']}")
    v = ask("Your target language (number or code)", current).lower()
    if v.isdigit() and 1 <= int(v) <= len(codes):
        return codes[int(v) - 1]
    if v not in LANGS:
        sys.exit(f"Unknown language '{v}'. Supported: {', '.join(codes)}")
    return v


def init(a):
    cfg = load_config(required=False)
    code = (a.lang or "").lower() or pick_language(cfg.get("language", ""))
    if code not in LANGS:
        sys.exit(f"Unknown language '{code}'. Supported: {', '.join(LANGS)}")
    cfg["language"] = code
    cfg["trados_project"] = a.trados if a.trados is not None else ask(
        "Trados project folder (contains the .sdlproj)", cfg.get("trados_project", ""))
    cfg["rhino_localization"] = a.rhino_loc if a.rhino_loc is not None else ask(
        "Rhino localization folder (contains cs-cz, de-de, ... ; optional)", cfg.get("rhino_localization", ""))
    tms = cfg.setdefault("tm", [])
    loc = cfg["rhino_localization"]
    if loc and (Path(loc) / code).is_dir() and not any(e["path"] == loc for e in tms):
        tms.insert(0, {"path": loc, "tier": "ui"})
        print(f"Added Rhino UI strings ({loc}/{code}) as TM tier 'ui' (highest priority).")
    elif loc:
        print(f"Note: {Path(loc) / code} not found; Rhino UI strings were not added as a TM.")
    save_config(cfg)

    d = lang_dir(code)
    if not d.exists():
        shutil.copytree(ROOT / "langs" / "_template", d)
        print(f"Created {d.relative_to(ROOT)}/ from the template. Fill in style.md and start your glossary.")
    print(f"Saved {CONFIG.name}.")
    print("Next: python tools/configure.py add-tm <your .tmx/.sdltm> --tier web  ->  python tools/build_tm.py"
          "  ->  python tools/configure.py install-skill")


def add_tm(a):
    cfg = load_config()
    p = str(Path(a.path).expanduser().resolve())
    if not Path(p).exists():
        sys.exit(f"Not found: {p}")
    if not (Path(p).is_dir() or Path(p).suffix.lower() in (".tmx", ".sdltm")):
        sys.exit("Use a .tmx file, a .sdltm file or a Rhino localization folder.")
    tier = a.tier or ("ui" if Path(p).is_dir() else ask("Tier name (e.g. ui, ui-help, web)", "web"))
    tms = [e for e in cfg.get("tm", []) if e["path"] != p]
    tms.append({"path": p, "tier": tier})
    cfg["tm"] = tms
    save_config(cfg)
    print(f"Added '{p}' as tier '{tier}'.")
    show_tm(cfg)
    print("Edit the order of the \"tm\" list in config.json to change priority, then run: python tools/build_tm.py")


def remove_tm(a):
    cfg = load_config()
    p = str(Path(a.path).expanduser().resolve())
    before = len(cfg.get("tm", []))
    cfg["tm"] = [e for e in cfg.get("tm", []) if e["path"] not in (p, a.path)]
    save_config(cfg)
    print("Removed." if len(cfg["tm"]) < before else "Not registered; nothing removed.")
    show_tm(cfg)


def show_tm(cfg):
    tiers = list(dict.fromkeys(e["tier"] for e in cfg.get("tm", [])))
    print(f"TM tiers (high -> low): {' > '.join(tiers) or '(none)'}")
    for e in cfg.get("tm", []):
        mark = "" if Path(e["path"]).exists() else "   [MISSING]"
        print(f"  [{e['tier']}] {e['path']}{mark}")


def show(_):
    cfg = load_config()
    code = language(cfg)
    info = LANGS[code]
    d = lang_dir(code)
    db = tm_db(code)
    print(f"language:      {code} ({info['name']} / {info['native']}), Trados folder name {info['trados']},"
          f" rhino3d.com folder content/{info['web']}/")
    print(f"glossary dir:  {d}" + ("" if d.exists() else "   [MISSING: run configure.py init]"))
    for f in ("glossary.md", "ui-strings.md", "do-not-translate.md", "style.md", "forbidden.txt"):
        if (d / f).exists():
            print(f"  {d / f}")
    if cfg.get("trados_project"):
        t = trados_target_dir(cfg)
        print(f"trados target: {t}" + ("" if t.exists() else "   [MISSING]"))
    else:
        print("trados target: (not set)")
    print(f"TM database:   {db}" + ("" if db.exists() else "   [NOT BUILT: run python tools/build_tm.py]"))
    show_tm(cfg)


def install_skill(a):
    if a.dest and a.target == "all":
        sys.exit("Use --dest with exactly one --target (claude or codex).")

    targets = ("claude", "codex") if a.target == "all" else (a.target,)
    default_roots = {
        "claude": Path.home() / ".claude" / "skills",
        "codex": Path.home() / ".agents" / "skills",
    }
    py = "python" if os.name == "nt" else "python3"
    for target in targets:
        dest_root = Path(a.dest).expanduser() if a.dest else default_roots[target]
        for src in sorted(SKILL_SOURCES.glob("*/SKILL.md")):
            text = src.read_text(encoding="utf-8").replace("{{REPO}}", ROOT.as_posix()).replace("{{PY}}", py)
            dest = dest_root / src.parent.name / "SKILL.md"
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8")
            print(f"Installed {target} skill: {dest}")
    print("Re-run this command after pulling skill updates. Codex also discovers .agents/skills/ in this repository automatically.")

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init")
    p.add_argument("--lang"); p.add_argument("--trados"); p.add_argument("--rhino-loc")
    p = sub.add_parser("add-tm"); p.add_argument("path"); p.add_argument("--tier")
    p = sub.add_parser("remove-tm"); p.add_argument("path")
    sub.add_parser("show")
    p = sub.add_parser("install-skill"); p.add_argument("--target", choices=("claude", "codex", "all"), default="claude", help="agent to install for (default claude)"); p.add_argument("--dest", help="skills folder (default depends on --target)")
    a = ap.parse_args()
    {"init": init, "add-tm": add_tm, "remove-tm": remove_tm, "show": show, "install-skill": install_skill}[a.cmd](a)


if __name__ == "__main__":
    utf8_stdout()
    main()
