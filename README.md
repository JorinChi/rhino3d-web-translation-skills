# rhino3d-web-translation-skills

Terminology and tools for translating Rhino / rhino3d.com into every Rhino UI language, with Claude Code and Codex
skills for Trados Studio projects (`.sdlxliff`) and for rhino3d.com Markdown pages (`content/en` → `content/<web>`).

Supported languages (the languages Rhino ships, see `languages.json`):
cs-cz · de-de · es-es · fr-fr · it-it · ja-jp · ko-kr · pl-pl · pt-pt · ru-ru · zh-cn · zh-tw

## Layout

```
languages.json          Supported languages (LCID, Trados folder name, rhino3d.com content folder, TM language codes)
langs/<lang>/           Per-language terminology (committed, shared by the translators of that language)
  glossary.md           Main glossary: English | Translation | Notes (forbidden alternatives, sources)
  ui-strings.md         Rhino UI strings (menus, buttons, dialogs) and their confirmation status
  do-not-translate.md   Names that stay in English
  style.md              Language-specific rules (address, punctuation, spacing, fixed labels)
  forbidden.txt         Rejected translations; the check tool warns when they appear
langs/_template/        Starting point for a new language
tools/                  Python scripts (standard library only, Python 3.9+)
skills/                 Agent-skill source used by configure.py install-skill
.agents/skills/         Codex repository skill (discovered automatically by Codex)
AGENTS.md               Instructions for AI coding agents (CLAUDE.md just imports it)
config.json             YOUR settings (created by configure.py, not committed)
work/                   Generated: TM database, todo.json, out.json (not committed)
```

## Quick setup: let your AI agent do it

Copy the prompt below and send it to Claude Code or Codex (in any folder). The agent asks you a few questions, then
clones this repo, configures it and installs the skills. You can answer in your own language.

```text
Set up the Rhino translation toolkit (https://github.com/JorinChi/rhino3d-web-translation-skills.git) for me. Follow these steps
and ask me before anything you cannot determine yourself. Reply in the language I write in.

1. Check that Python 3.9+ and git are available (on Windows `python`, elsewhere usually `python3`). If not, tell me
   how to install them and stop.
2. Ask me, in one message (show the defaults):
   a. My target language. Supported codes: cs-cz de-de es-es fr-fr it-it ja-jp ko-kr pl-pl pt-pt ru-ru zh-cn zh-tw.
   b. Where to put the toolkit (default: next to my rhino3d.com repo, or ~/rhino3d-web-translation-skills).
   c. The path of my local rhino3d.com repo (for translating website pages; may be empty).
   d. The Rhino localization folder that contains language subfolders like de-de/, ja-jp/ with Rhino's localized
      XML files (optional but recommended: it gives the official Rhino UI terms).
   e. My Trados project folder "Rhino Web Localization" (only if I translate in Trados Studio; may be empty).
   f. My translation memories (.sdltm or .tmx files, optional) and, for each, whether it is Rhino UI text (tier "ui")
      or old website translations (tier "web").
   g. Which agent(s) I use: Claude Code, Codex, or both.
3. Clone the repo into the chosen folder (if it already exists, run `git pull` there instead). Run every command
   below from the repo root.
4. `python tools/configure.py init --lang <a> --trados "<e or empty>" --rhino-loc "<d or empty>"`
   If it says the Rhino UI strings were not added, check the folder with me (it must contain a <lang> subfolder).
5. For each TM, in my priority order (ui first): `python tools/configure.py add-tm "<path>" --tier <ui|web>`.
   Then, if any TM or the Rhino localization folder is registered: `python tools/build_tm.py`.
6. `python tools/configure.py install-skill --target <claude|codex|all>` (from g).
7. Run `python tools/configure.py show` and verify: language, rhino3d.com folder, no [MISSING], and the TM database
   is built if any TM was registered (with no TM at all, [NOT BUILT] is expected: the skills then rely on the
   glossary and existing translations).
   If c was given, check that <c>/content/en exists.
8. Report to me in short:
   - what was configured, and the installed skill paths;
   - whether langs/<lang>/ is still the empty template (then glossary.md, style.md and forbidden.txt need filling;
     offer to help draft style.md, but write nothing without my confirmation);
   - how to use it: open the agent in the rhino3d.com repo, on a branch other than master, and ask
     "Translate content/en/<path>" (skill rhino-web-translate); for Trados: "Translate the empty segments of the
     Trados project" (skill rhino-web-trados-translate);
   - after every `git pull` of the toolkit, re-run the install-skill command; restart the agent after installing.
Do not commit config.json or work/; they are personal.
```

To change settings later, send the same prompt again or use the commands in the next section.

## Setup for a translator (manual)

1. **Choose your language and paths**

   ```bash
   python tools/configure.py init
   ```

   Asks for your language, the Trados project folder (e.g. `D:/WorkSpace/trados projects/Rhino Web Localization`) and,
   optionally, the Rhino localization folder (contains `cs-cz/`, `de-de/`, … with Rhino's localized XML files).
   Non-interactive: `python tools/configure.py init --lang de-de --trados "<folder>" --rhino-loc "<folder>"`.
   If your language has no `langs/<lang>/` yet, it is created from the template.

2. **Add your translation memories** — any number, in priority order (first = highest):

   ```bash
   python tools/configure.py add-tm "D:/TMs/Rhino UI EN-DE.sdltm" --tier ui
   python tools/configure.py add-tm "D:/TMs/Rhino Web.tmx" --tier web
   python tools/build_tm.py
   ```

   - `.sdltm` (Trados TM) is read directly, no export needed. Re-run `build_tm.py` after the TM changes.
   - `.tmx` from any CAT tool works. Only `en-*` → your language pairs are imported.
   - A Rhino localization folder gives the official Rhino UI strings; `init` adds it automatically as tier `ui`.
   - Tier names are free. Conventions used by the skill: **`ui`** = Rhino UI (authoritative, above existing
     translations), **`web`** = old website translations (fallback only, below existing translations).
   - To change priority, reorder the `"tm"` list in `config.json` and rebuild. `configure.py show` prints the current setup.

3. **Install the skill for your coding agent**

   Claude Code:

   ```bash
   python tools/configure.py install-skill
   ```

   Copies `skills/*/SKILL.md` into `~/.claude/skills/` with this repo's path filled in. Re-run after pulling updates.
   Skills: `rhino-web-trados-translate` (Trados projects) and `rhino-web-translate` (rhino3d.com pages, used while
   working in the rhino3d.com repo).

   Codex automatically discovers `.agents/skills/*/SKILL.md` (the Trados skill) while you work in this repository.
   For the rhino3d.com skill, which runs inside the rhino3d.com repo, and for use outside this repository, install the
   user-level copies:

   ```bash
   python tools/configure.py install-skill --target codex
   ```

4. **Fill in your language files** in `langs/<lang>/`, especially `style.md` and the key terms in `glossary.md`.

Then, in Claude Code or Codex: *"Translate the empty segments of the Trados project."*, or, in the rhino3d.com repo,
*"Translate content/en/features/index.md."* (the target folder, e.g. `content/jp/`, comes from your language).

## Tools

```bash
python tools/query_tm.py --exact "Cancel"
python tools/query_tm.py --fuzzy "Add licenses to your team" --min 75
python tools/query_tm.py --term "Cloud Zoo" --tier ui     # how a term is translated in the Rhino UI
python tools/query_tm.py --tgt "Lizenz"                   # reverse lookup

# Trados (paths default to config.json and work/; close the project in Studio before apply / mdcheck --fix)
python tools/sdlxliff_tool.py extract        # empty segments -> work/todo.json (with inline tag meaning)
python tools/sdlxliff_tool.py tm             # attach 100% TM matches
python tools/sdlxliff_tool.py check          # validate work/out.json: tags, XML, Markdown emphasis, forbidden terms
python tools/sdlxliff_tool.py apply          # write back as Draft (origin mt/Claude)
python tools/sdlxliff_tool.py mdcheck [--fix]  # review existing translations

# rhino3d.com pages (run from the rhino3d.com repo)
python <repo>/tools/query_tm.py --file content/en/x/index.md   # TM matches for every sentence of a page
python <repo>/tools/web_check.py content/jp/x/index.md         # wrong folder, leftover English survey ID, forbidden terms
```

## Rules

- Terminology priority (Trados): glossary > TM tiers in configured order (`ui` first) > existing translations > tier `web`.
- New terms are proposed by the translation agent at the end of a reply and added to `glossary.md` only after the translator confirms.
- TM files, the TM database and `config.json` are personal and never committed.
