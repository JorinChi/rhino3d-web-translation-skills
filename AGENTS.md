# AGENTS.md

Guidance for AI coding agents (Codex, Claude Code, and others) in this repository. This is the single source of
project instructions: `CLAUDE.md` only imports this file, so edit here.

## What this is

Multilingual terminology and helper tools for translating Rhino / rhino3d.com, through Trados Studio (`.sdlxliff`)
and directly in the rhino3d.com repo (Hugo Markdown, `content/en` → `content/<web>`). This is not a software product:
Markdown glossaries plus Python scripts using only the standard library.

## Key facts

- The translator's language and paths live in `config.json` (not committed). `python tools/configure.py show` prints them.
- Per-language data: `langs/<lang>/` (`glossary.md`, `ui-strings.md`, `do-not-translate.md`, `style.md`, `forbidden.txt`).
  Generic rules go into the skills; language-specific rules go into that language's `style.md`.
- Language list: `languages.json` (mirrors the language folders of Rhino's localization export, e.g.
  `rhino_localization/Rhino`; `en-us` is the source). Its `"web"` field is the rhino3d.com content folder
  of each language (e.g. ja-jp → `content/jp`).
- TM sources (`.tmx`, `.sdltm`, Rhino localization folder) are registered in `config.json`; `tools/build_tm.py` writes
  `work/tm-<lang>.sqlite`. Tier priority is the order of the `"tm"` list.

## Skills

- `skills/` is the install-template source. `python tools/configure.py install-skill --target claude|codex|all`
  installs it to `~/.claude/skills/` or `~/.agents/skills/`, substituting `{{REPO}}` and `{{PY}}`. Reinstall after
  editing.
- `rhino-web-trados-translate` (Trados): also has a repository-local copy in `.agents/skills/`, discovered by Codex
  automatically; its commands are repository-relative instead of substituted. Keep
  `skills/rhino-web-trados-translate/SKILL.md` and `.agents/skills/rhino-web-trados-translate/SKILL.md` in sync.
- `rhino-web-translate` (rhino3d.com pages): runs inside the rhino3d.com repo, so it only exists in `skills/` and is
  used through `install-skill`.

## Rules

- Terminology priority: glossary > TM tiers in order (`ui` first) > existing translations > tier `web`.
- Never add new terms to a glossary on your own; propose them and wait for the translator's confirmation.
- When editing `.sdlxliff` XML, register the XLIFF/SDL namespaces before serializing (no `ns0:` prefixes).
- With perl on non-ASCII files use `use utf8`.
