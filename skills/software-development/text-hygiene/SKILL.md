---
name: text-hygiene
description: "Use when doing a final text-hygiene pass on data files."
version: 1.3.0
author: Vituvo
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [text-cleanup, dashes, unicode, watermarks, qa, data-hygiene]
    category: software-development
    related_skills: [scripts-python]
---

# text-hygiene

Final-pass, **deterministic** cleanup of prose and data files before they are treated as landed. Two mechanical tools, always in this order:

1. Strip hidden Unicode / AI-provenance watermark characters.
2. Collapse em/en dashes and ASCII `--` to a single ASCII hyphen; drop boundary ellipses.

This is **not** a rewriter. Wording is never paraphrased. If a character should not be in the file, it is removed or normalized. If a hyphenated compound is ambiguous (`him-mere` vs `only-begotten`), the dash tool **cannot** decide - that needs a human and a source.

Slash (after this skill is installed under `~/.hermes/skills/`): **`/text-hygiene`**

```text
/text-hygiene filename.md
/text-hygiene dry-run filename.md
/text-hygiene /absolute/path/notes.yaml
```

**One file = in-place. Directories never.** `/text-hygiene filename.md` (a single regular file with an allowed extension) **is** the authorization to `--in-place` **that file only**. Do not write siblings. Dry-run first, then both tools `--in-place` (watermarks, then dashes).

If the path is a **directory**, a glob, or more than one file: **do not `--in-place`**. Dry-run only (with `-r` if they asked to recurse) and stop. Ask before any write.

`dry-run` / `--dry-run` in the instruction: stop after the reports. Do not write.

No path: ask for **one file**. Do not guess.

## When to use

- The user asks for a final pass, "no em dashes", "no hidden Unicode", "no AI watermarks", or "make sure this is clean."
- Before treating generated, scraped, OCR'd, or merged text as shippable.
- After another model wrote markdown, JSON, YAML, CSV, or JSONL that will land in git.

## When NOT to use

- **Source code.** Never point `normalize-dashes.py` at `.py`, `.sh`, `.js`, etc. It will turn `"--dry-run"` into `" - dry-run"` and break the file. Confirmed against this skill's own scripts. Default extensions already exclude code.
- Protected upstream trees (`sources/`, vendor checkouts, checksummed originals). Do not `--in-place` those without an explicit yes.
- Stylistic rewrite, "make it sound human", or grammar. Different skills.
- Statistical watermark removal (rewriting prose until a detector is happy). This skill is Layer A only: character strip, not paraphrase.

## Locate the tools

Scripts ship **inside this skill**. Do not call host-only paths like `~/.hermes/scripts/normalize-dashes/` unless the user still has the old copies and asked for those.

```text
<skill-dir>/scripts/strip-unicode-watermarks.py
<skill-dir>/scripts/normalize-dashes.py
<skill-dir>/scripts/_terminal_style.py
```

Typical install:

```text
~/.hermes/skills/software-development/text-hygiene/scripts/
```

Resolve `<skill-dir>` from `skill_view(name='software-development/text-hygiene')` if the live path is unclear. Both tools need Python 3.10+ and the stdlib only.

Full CLI tables: [`references/cli.md`](references/cli.md). Unicode classes: [`references/unicode-classes.md`](references/unicode-classes.md).

## Workflow (law)

1. **Confirm the target is one regular file.** Allowed extensions: `.csv .json .jsonl .md .txt .yaml .yml`. If it is a directory, refuse `--in-place` (dry-run the tree only if they asked). Never pass `-r` together with `--in-place`.
2. **Dry-run watermarks first**, then **dry-run dashes**. Watermarks first so invisible characters cannot hide next to dashes.
   ```bash
   python3 <skill-dir>/scripts/strip-unicode-watermarks.py <target> [-r] --dry-run
   python3 <skill-dir>/scripts/normalize-dashes.py <target> [-r] --dry-run
   ```
3. **Read the Summary block.** Both tools print colored before/after per changed line and counts. Do not skip this. "Clean" without counts is a lie.
4. **Write mode: one file only.** After the dry-run Summary, `--in-place` that file (watermarks, then dashes). Never `--in-place` a directory. Never `--in-place` `sources/` / vendor / checksummed originals. Sibling writes only if they ask for siblings.
5. **Report exact numbers** to the user: files scanned, files changed, replacements by category, then confirm the original path was overwritten. Zero is a valid result; still report it.
6. **Do not claim source-verification** for collapsed-hyphen compounds. If `normalize-dashes.py` cannot tell a real compound from a smashed em dash, say so and stop.

Prefer passing `--dry-run` on the first pair of commands so the transcript shows intent, then `--in-place` for the write pair.

## What each tool does

**`strip-unicode-watermarks.py`** - Layer A character strip (taxonomy aligned with [watermarks-remover](https://github.com/guillaumemeyer/watermarks-remover); this skill does **not** implement that project's Layer B rewrite):

| Category | Default |
| --- | --- |
| Zero-width (ZWSP, Word Joiner, stray BOM, soft hyphen) | strip |
| Bidi controls (RLO/LRO, embedding/isolate) | strip |
| Unicode Tag block `U+E0000`-`U+E007F` | always strip, no exception |
| Variation selectors | strip, except VS15/16 next to emoji |
| ZWJ / ZWNJ | strip, except next to emoji |
| Exotic spaces (NBSP, en/em space, ideographic) | normalize to ASCII space |
| Windows or old Mac line ending (`\r\n` or `\r`) | one Unix line ending (`\n`), counted as carriage return |

`--strip-emoji-glue` also strips ZWJ/VS16 next to emoji. Only if the corpus should have **no** emoji.

**`normalize-dashes.py`**

- ASCII `--` and Unicode em/en dashes at value boundaries / touching punctuation become one ASCII hyphen.
- Leading/trailing `...` and ellipses before punctuation go away; mid-phrase ellipses stay.
- Numeric ranges like `51:1-17` stay closed up.
- Comment lines, horizontal rules, table delimiters, HTML comment markers skipped unless `--include-comments` / `--include-markup`.

## Hard gates

1. Stdlib only. No `pip install`.
2. `--in-place` only on **one regular file**. `/text-hygiene path/to/file.md` is the yes for that file. Never `-r --in-place`. Never in-place a directory. `dry-run` in the instruction cancels the write. `sources/` / vendor / checksummed originals: no write.
3. Never add `.py` / `.sh` / `.js` via `--extensions` for the dash pass.
4. No secrets in output. Do not copy live datasets into this skill repo.
5. Disk evidence after any write (path + size, or the tool Summary).

## Pitfalls

- Running dashes before watermarks (invisible chars can sit against a dash and confuse the pass).
- Treating sibling `*.normalized.md` as the original next time; exclude or delete siblings, or target the real file.
- Forcing `--extensions .py` "just to see."
- Host copies under `~/.hermes/scripts/` going stale after this skill ships. Prefer the skill-bundled scripts.
- Assuming `/text-hygiene` exists before `/reload-skills` in the current session.

## Verify

```bash
python3 -m py_compile \
  <skill-dir>/scripts/strip-unicode-watermarks.py \
  <skill-dir>/scripts/normalize-dashes.py \
  <skill-dir>/scripts/_terminal_style.py
```

Then a dry-run against a throwaway file that contains an em dash and a zero-width space. Summary counts must be non-zero on the dirty file and zero on a second pass after a real write.

## Version

- **1.3.0** - A Windows or old Mac line ending becomes one Unix line ending. The watermark summary counts each one as a carriage return. The dash pass does the same so it does not write the old ending back.
- **1.2.0** - `--in-place` is one file only. Directories are dry-run at most, never overwritten in place.
- **1.1.0** - `/text-hygiene filename.md` always in-place on that file (dry-run first, then `--in-place`). `dry-run` in the args skips the write.
- **1.0.0** - Public Hermes skill. Bundles the two CLIs plus `_terminal_style.py`. Import resolution is skill-local first.
