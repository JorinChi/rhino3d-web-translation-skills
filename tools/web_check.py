"""Check translated rhino3d.com pages (content/<web folder>/...) for the configured language.

  python tools/web_check.py <file.md> [<file.md> ...]

Reports, per file:
  ERROR LANG    the file is not under content/<web folder of your language>/
  ERROR SURVEY  the English survey link ID is left where your language has its own (content/<web>/surveyeval/index.md)
  WARN TERM     a term from langs/<lang>/forbidden.txt (review manually; some depend on context)
Prints OK when nothing is found. Exit code 1 on ERROR.
"""
import re
import sys
from pathlib import Path

from common import LANGS, forbidden_terms, language, load_config, utf8_stdout

SURVEY_RE = re.compile(r"survey\.mcneel\.com/e/(\w+)")


def survey_id(content, folder):
    f = content / folder / "surveyeval" / "index.md"
    m = SURVEY_RE.search(f.read_text(encoding="utf-8-sig")) if f.exists() else None
    return m.group(1) if m else None


def content_root(path):
    for p in path.parents:
        if p.name == "content":
            return p
    return None


def check(path, web, terms):
    errors, warns = [], []
    text = path.read_text(encoding="utf-8-sig")
    content = content_root(path)
    if content is None or path.relative_to(content).parts[0] != web:
        errors.append(f"ERROR LANG    not under content/{web}/")
    if content is not None:
        en_id, own_id = survey_id(content, "en"), survey_id(content, web)
        if en_id and own_id and own_id != en_id and en_id in text:
            errors.append(f"ERROR SURVEY  replace survey ID {en_id} with {own_id}")
    for n, line in enumerate(text.splitlines(), 1):
        for t in terms:
            if t in line:
                warns.append(f"WARN TERM     line {n}: '{t}': {line.strip()[:120]}")
    return errors, warns


def main():
    files = [Path(f).resolve() for f in sys.argv[1:]]
    if not files:
        sys.exit(__doc__)
    code = language(load_config())
    web, terms = LANGS[code]["web"], forbidden_terms(code)
    n_err = n_warn = 0
    for f in files:
        try:
            errors, warns = check(f, web, terms)
        except UnicodeDecodeError:
            print(f"{f}: SKIP (not UTF-8 text)")
            continue
        for msg in errors + warns:
            print(f"{f}: {msg}")
        n_err += len(errors); n_warn += len(warns)
    if n_err or n_warn:
        print(f"{n_err} errors, {n_warn} warnings")
    else:
        print("OK")
    sys.exit(1 if n_err else 0)


if __name__ == "__main__":
    utf8_stdout()
    main()
