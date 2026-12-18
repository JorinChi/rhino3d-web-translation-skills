---
name: rhino-web-translate
description: "Use when translating rhino3d.com pages (Hugo Markdown in the rhino3d.com repo) from content/en into the translator's configured language folder (content/cs, de, es, fr, it, jp, kr, pl, pt, ru, cn, tw), or updating an existing translated page after the English page changed. Terminology comes from the rhino3d-web-translation-skills repo (glossary + Rhino UI translation memory) so it matches existing pages and the Rhino UI."
---

# Translating rhino3d.com pages (any language)

- Glossary repo: `{{REPO}}` (tools in `{{REPO}}/tools/`, Python standard library only; run with `{{PY}}`)
- Pages: the rhino3d.com repo you are working in. Source `content/en/<path>`, target `content/<web>/<path>`.
- TM reports: `{{REPO}}/work/tm-report/` (create it with `mkdir -p` first).

Reply to the translator in the language they write in. Translate into the language from `config.json`, never guess it.
In prompts for subagents, always write the full paths above, never placeholders.

## 0. Load the configuration (always first)

`{{PY}} {{REPO}}/tools/configure.py show`

It prints the target language, its rhino3d.com folder (`content/<web>/`, e.g. `content/jp/` for ja-jp,
`content/cn/` for zh-cn), the glossary folder `langs/<lang>/`, the TM database and the TM tiers (high → low).
- `config.json not found` → ask the translator for their language and run
  `{{PY}} {{REPO}}/tools/configure.py init --lang <code>` (the Trados folder may stay empty for web translation).
- `TM database ... NOT BUILT` → `{{PY}} {{REPO}}/tools/build_tm.py`. If no TM is registered, ask for TM files and run
  `configure.py add-tm "<path>" --tier <name>`. Without a TM, say so and continue with glossary + existing pages.
- If `langs/<lang>/` is still the unfilled template, say so: there is no confirmed terminology yet, so rely on the `ui`
  tier and existing pages, and list every key term under "Suggested new terms".

## Workflow

1. **Read the language files** in `{{REPO}}/langs/<lang>/`: `glossary.md`, `ui-strings.md`, `do-not-translate.md`,
   `style.md` (and note `forbidden.txt`). Follow them strictly; `style.md` holds the language-specific rules
   (address, punctuation, spacing, fixed labels, Markdown emphasis next to CJK text). Some lines of `style.md` are
   about Trados inline tags; apply their meaning to the Markdown directly.
2. **Query the TM (mandatory)** for every page:
   `{{PY}} {{REPO}}/tools/query_tm.py --file content/en/<path> > {{REPO}}/work/tm-report/<page>.txt`
   - It lists, per sentence, the exact or ≥75% fuzzy matches (`--min N` to change). A 100% match that does not conflict
     with the glossary can be used as is.
   - Terms: `--term "word" --tier ui`; without `--tier` the tiers are searched in priority order. UI text (menus,
     buttons, command options, panel names, prompts) is always checked against `ui` first. Also `--exact`,
     `--fuzzy "sentence" --min 75`, `--tgt "translation"` (reverse lookup).
   - **Priority: glossary > TM tiers in configured order (`ui` first) > existing pages in `content/<web>/` > tier `web`.**
     The `web` tier (old website translations) may contain outdated terms; use it only as a fallback. Resolve conflicts
     by this priority and list them under "TM conflicts" at the end of the reply.
   - For key terms missing from the glossary, also grep `content/<web>/` for how existing pages translate them.
3. **Translate** `content/en/<path>` into `content/<web>/<path>`:
   - **Updating an existing page: edit incrementally, do not rewrite it.**
     - If there is history, look at the git diff of the English file to find added, removed and changed blocks; only
       touch those.
     - Locate the matching target blocks with Grep on content that stays in English (headings anchors, shortcodes,
       links, command names, code, numbers).
     - Read only the blocks to change plus the context needed. Reuse existing translations; translate anew only what
       has none, by the rules of this skill.
     - Do not retranslate or polish untouched text. Read the whole target page only if it is short, its structure can't
       be aligned reliably, the page was heavily rearranged, or a full retranslation is needed.
   - Front matter: keep the keys; translate only text values such as `title`, `description`, `lead`.
   - Headings referenced by in-page links or a feature-card `url` get an explicit `{#english-id}` so the English anchor
     keeps working.
   - Hugo shortcodes: keep names and parameter names; translate only display text (`title`, `subtitle`, `action`,
     `description`, …); keep `type`, `link`, `url`, `page`, `image` as is.
   - Code blocks, paths, registry keys, commands, URLs stay as in English (except the help and survey links below).
     Internal links keep the `en` paths.
   - Rhino command names, product names, file names, e-mails stay in English (`do-not-translate.md`).
   - **Survey link**: the survey ID differs per language. If `content/<web>/surveyeval/index.md` exists, replace the
     English ID from `content/en/surveyeval/index.md` (`survey.mcneel.com/e/<id>`) with the one in your language's page;
     otherwise keep the English link.
   - **Help links** (Rhino help on docs.mcneel.com): point them to the help in your language.
     - Links written by hand (Markdown links, `url=` of shortcodes such as `rhino-icon-link`, `unfurl`) like
       `https://docs.mcneel.com/rhino/<version>/help/en-us/...` or `.../usersguide/en-us/...`: replace `en-us` with your
       language's `docLang` from the rhino3d.com `config/_default/config.toml` (`[languages.<web>.params]`, e.g. cn →
       `zh-cn`, jp → `ja-jp`, cs → `cs`). Keep the version, path and `#anchor`.
     - Verify every new URL first: `curl -s -o /dev/null -w "%{http_code}" <url>`. `200` → use it; anything else
       (missing pages return `403`) → keep the `en-us` link and list it in the reply. Not every help exists in every
       language (e.g. `rhino/7/usersguide/zh-cn` is missing).
     - The `rhino-command` shortcode builds its help link from `docLang` on its own; leave it as is. `gh-component`
       links to this site's Grasshopper docs, not to docs.mcneel.com.
4. **Check** every written file:
   `{{PY}} {{REPO}}/tools/web_check.py content/<web>/<path> …`
   `ERROR LANG` (file outside `content/<web>/`) and `ERROR SURVEY` (English survey ID left) must be fixed.
   `WARN TERM` marks terms from `forbidden.txt`: fix them unless the context clearly allows the term (see `style.md`).
   Re-run until it prints `OK` or only warnings you have justified.
   Then look for help links still in English: `grep -nE "docs\.mcneel\.com/[^ \"]*/en-us/" content/<web>/<path> …`;
   each hit must be fixed or reported as "no help page in this language".
5. **New terms**: terms missing from the glossary, the TM and existing pages go under "Suggested new terms" at the end of
   the reply (with evidence). Append them to `{{REPO}}/langs/<lang>/glossary.md` **only after the translator confirms**.
   Never add them on your own.
6. Write only into `content/<web>/`; never create pages in other language folders. With perl on non-ASCII files use
   `use utf8` (otherwise the text is garbled). Never copy glossary or TM files into the rhino3d.com repo. Before
   committing, make sure you are not on `master`.

## Parallel translation with subagents

Subagents do not inherit this skill. Do step 0 and step 2 (TM reports) in the main agent, then give each subagent:
- the full paths of `glossary.md`, `ui-strings.md`, `do-not-translate.md`, `style.md` in `{{REPO}}/langs/<lang>/`, and
  the target folder `content/<web>/`;
- the full path of the TM report of each of its pages, and the priority rule of step 2;
- the rules of steps 3, 4 and 6, including the `web_check.py` command with the full path;
- a report whose first line is: `TM report read: yes, N sentences with matches; TM conflicts: …; Suggested new terms: …`.

A report without that line counts as "TM not used": re-check or redo it. Collect all "TM conflicts" and "Suggested new
terms" in the final reply; new terms still need the translator's confirmation.
