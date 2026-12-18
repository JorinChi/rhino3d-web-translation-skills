---
name: rhino-web-trados-translate
description: "Use when translating Trados Studio bilingual files (.sdlxliff) of the Rhino Web Localization project (rhino3d.com) into the translator's configured language (Czech, German, Spanish, French, Italian, Japanese, Korean, Polish, Portuguese, Russian, Chinese Simplified/Traditional): fill empty segments after pre-translation and write them back as Draft. Terminology comes from the rhino3d-web-translation-skills repo (glossary + Rhino UI translation memory), which overrides existing translations."
---

# Rhino website translation in Trados (any language)

- Glossary repo: this Git repository. First locate its root with `git rev-parse --show-toplevel`, then run every command below from that directory.
- Python: Python 3.9+ (`python` on Windows, commonly `python3` elsewhere); standard library only.
- Working files: `work/` (`todo.json`, `out.json`, TM database) — the tools use these by default.

Reply to the translator in the language they write in. Translate into the language from `config.json`, never guess it.

## 0. Load the configuration (always first)

`python tools/configure.py show`

It prints the target language, the glossary folder `langs/<lang>/`, the Trados target folder, the TM database and the TM tiers (high → low).
- `config.json not found` → ask the translator for their language, Trados project folder and (optional) Rhino localization folder, then run
  `python tools/configure.py init --lang <code> --trados "<project folder>" --rhino-loc "<folder>"`.
- `TM database ... NOT BUILT` → `python tools/build_tm.py`. If no TM is registered, ask the translator for their TM files and run `configure.py add-tm "<path>" --tier <name>` (`.tmx`, `.sdltm` or a Rhino localization folder).
- If `langs/<lang>/` is still the unfilled template, say so: there is no confirmed terminology yet, so rely on the `ui` tier and list every key term under "Suggested new terms".

## Workflow

1. **Pre-translate (optional)**: with the Trados PowerShell MCP, `studio_pretranslate` (`project_path` = project folder, `target_language` = the Trados folder name shown by `show`, e.g. `de-DE`). That MCP needs 32-bit PowerShell. `studio_get_project` currently fails with a null error; `studio_analyze` only returns the last (possibly stale) analysis.
2. **Read the language files** in `langs/<lang>/`: `glossary.md`, `ui-strings.md`, `do-not-translate.md`, `style.md` (and note `forbidden.txt`). Follow them strictly; `style.md` holds the language-specific rules (address, punctuation, spacing, fixed labels).
3. **Export the segments to translate**: `python tools/sdlxliff_tool.py extract`
   Only empty target segments are exported, deduplicated by source. Each item has `tags`: inline tag id → [start, end, placeholder] Markdown text (e.g. `**`, `` ``` ``, `{{< … >}}`) so you know whether a tag is bold, code or a link. Segments that already have a translation are not re-translated but are reviewed in step 6.
4. **Query the TM (mandatory)**:
   - `python tools/sdlxliff_tool.py tm` attaches 100% matches to every item (`tm.tier`, `tm.tgt`).
   - A 100% match without inline tags that does not conflict with the glossary can be used as is. With tags, reuse only the wording and place the tags as in the source.
   - Terms: `python tools/query_tm.py --term "word" --tier ui`; without `--tier` the tiers are searched in priority order. UI text (menus, buttons, command options, panel names, prompts) is always checked against `ui` first. Also: `--exact`, `--fuzzy "sentence" --min 75`, `--tgt "translation"` (reverse lookup).
   - **Priority: glossary > TM tiers in configured order (`ui` first) > existing translations (segments already in the project) > tier `web`.** Rhino UI terminology outranks existing translations: if the existing files disagree with the Rhino UI, use the UI term. The `web` tier (old website translations) is a fallback only. Resolve conflicts by this priority and list them under "TM conflicts" at the end of the reply.
5. **Translate** into `work/out.json`: `[{"id": 0, "tgt": "..."}]`. Rules:
   - Keep inline tags `<g id>…</g>`, `<x id/>`, `<mrk>` unchanged — same number and ids; they may move to fit the word order. Keep `&amp;`, `&lt;`, `&gt;` escaped (Hugo shortcodes appear as `{{&lt; … &gt;}}`).
   - **Markdown emphasis**: a `<g>` whose `tags` start/end is `**`, `*` or `_` is bold/italic. Per CommonMark, an opening `**` preceded by a letter and followed by punctuation (`` ` ``, `[`, `{{`, quotes, brackets…) does not render; nor does a closing `**` preceded by punctuation and followed by a letter. Fix with a space outside the tag, or move sentence punctuation outside the tag. This mostly affects languages without spaces between words — see `style.md`.
   - Hugo shortcodes: keep names and parameter names; translate only display text (`title`, `subtitle`, `action`, `description`, …); keep `type`, `link`, `url`, `page`, `image` as is.
   - TOML lines `key = "value"`: translate only display text inside the quotes; keep prices, URLs, code.
   - `%%New in 9%%` labels: as defined in `style.md`.
   - Rhino command names (FilletSrf, OneLayerOn…), product names, file names, URLs, e-mails stay in English (`do-not-translate.md`).
6. **Check**: `python tools/sdlxliff_tool.py check` must print `OK`. It validates tags, XML and Markdown emphasis; `MD` lines come with a `suggested =>` fix — apply it (or the rules above) and re-run until OK. `WARN TERM` lines mark terms from `forbidden.txt`: fix them unless the context clearly allows the term.
   **Review existing segments too**:
   - `python tools/sdlxliff_tool.py mdcheck` checks Markdown emphasis and forbidden terms in existing translations. For emphasis problems, run it with `--fix` (close the project in Studio first); confirmation status is kept.
   - Compare key terms of existing translations with the glossary and the `ui` tier. Correct those that disagree (status unchanged) and list the changes in the reply. Also check spacing, punctuation and form of address per `style.md`.
   - If you write your own script to edit the XML, **register the namespaces before serializing** — plain `ET.tostring` emits `ns0:` prefixes and Trados then refuses the file ("There is an error in XML document (1,2)"):
     ```python
     X = 'urn:oasis:names:tc:xliff:document:1.2'
     S = 'http://sdl.com/FileTypes/SdlXliff/1.0'
     ET.register_namespace('', X); ET.register_namespace('sdl', S)   # same as sdlxliff_tool.py
     raw = open(path,'rb').read(); head = raw[:raw.index(b'?>')+2]  # keep BOM + XML declaration
     body = ET.tostring(ET.parse(path).getroot(), encoding='unicode').encode('utf-8')
     ```
     Write only files that actually changed. Afterwards the root must be `<xliff xmlns="urn:oasis:…" xmlns:sdl=…>` with no `ns0:` / `ns1:` anywhere. A broken file is repaired by the same parse + tostring.
7. **Write back**: ask the translator to close the project in Studio, then run
   `python tools/sdlxliff_tool.py apply`.
   New segments get status Draft with origin `mt` / `Claude`, easy to filter in Studio. Remind the translator to reopen the project, review and confirm the segments, and update their TM (then `build_tm.py` picks up the changes from a `.sdltm`).
8. **New terms**: terms missing from the glossary and the TM go under "Suggested new terms" at the end of the reply (with TM source or other evidence). Append them to `langs/<lang>/glossary.md` **only after the translator confirms**. Never add them on your own.

## Parallel translation with subagents

Subagents do not inherit this skill. Do step 4 (TM) in the main agent, then split `todo.json` by id range. Each subagent prompt must include:
- the full paths of `glossary.md`, `ui-strings.md`, `do-not-translate.md`, `style.md` in `langs/<lang>/`;
- the priority rule of step 4 and the rules of step 5;
- its own output file (`--out work/out-<n>.json`) checked with `sdlxliff_tool.py check --out …` until OK;
- a report whose first line is: `TM used: yes, N segments with 100% match; TM conflicts: …; Suggested new terms: …`.

A report without that line counts as "TM not used": re-check or redo it. Merge all parts into `work/out.json`, run `check` once more on the whole file, then write back.
