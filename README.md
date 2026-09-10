# text-hygiene

[![Hermes Skill](https://img.shields.io/badge/Hermes-Skill-7c3aed?style=flat-square)](https://github.com/NousResearch/hermes-agent)
[![Category](https://img.shields.io/badge/category-software--development-0ea5e9?style=flat-square)](#install)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg?style=flat-square)](LICENSE)

> Final-pass cleanup for prose and data files: strip hidden Unicode / AI watermarks, then collapse em/en dashes to ASCII hyphens.

**Current skill version: v1.2.0**

This is a **Hermes Agent skill**. It is a **mechanical** pass, not a rewriter. Wording is never paraphrased.

| You want | Use |
| --- | --- |
| Hidden Unicode, bidi overrides, Tag-block payloads, exotic spaces gone | `strip-unicode-watermarks.py` (pass 1) |
| Em/en dashes and `--` become `-`; boundary `...` dropped | `normalize-dashes.py` (pass 2) |
| Stylistic rewrite / "sound more human" | A different skill |

## Why this exists

Models and scrapers leave junk that a normal read-through will miss: zero-width spaces, bidi overrides, the Unicode Tag block (an entire invisible ASCII payload), and em dashes that violate a house style that wants ASCII hyphens. This skill is the last QA gate before a markdown, JSON, YAML, CSV, or JSONL file is treated as landed.

It does **not** guess whether `him-mere` was once `him—mere`. That class of defect needs a source, not a regex.

## Install (Hermes drop-in)

```bash
git clone https://github.com/Unix-Dev-Ops/text-hygiene.git
mkdir -p ~/.hermes/skills/software-development
cp -a text-hygiene/skills/software-development/text-hygiene \
  ~/.hermes/skills/software-development/
```

In a Hermes session:

```text
/reload-skills
/text-hygiene filename.md
```

A **single file** is in-place. A directory is never `--in-place` (`dry-run` at most). `dry-run` in the args reports only.

Requires **Python 3.10+**. Stdlib only. No pip.

## Quick start (CLI)

Scripts live **inside the skill**. After install:

```bash
SKILL=~/.hermes/skills/software-development/text-hygiene/scripts

# Always dry-run first, watermarks then dashes
python3 "$SKILL/strip-unicode-watermarks.py" path/to/file.md --dry-run
python3 "$SKILL/normalize-dashes.py" path/to/file.md --dry-run

# Sibling writes (default when you opt into a write without --in-place)
python3 "$SKILL/strip-unicode-watermarks.py" path/to/file.md
python3 "$SKILL/normalize-dashes.py" path/to/file.md
```

`--in-place` replaces the original. Do not use it on protected `sources/` trees.

**Never** pass `--extensions .py,.sh,.js` to the dash tool. It will smash CLI-looking strings inside code.

## What "clean" means here

| Pass | Touches | Does not touch |
| --- | --- | --- |
| Watermarks | Invisible / bidi / Tag-block / exotic spaces | Words, punctuation (except those spaces) |
| Dashes | Em/en dashes, `--`, boundary ellipses | Mid-phrase ellipses, numeric ranges, comment/markup lines (by default) |

Evidence is the **Summary** block both tools print (files scanned, files changed, counts by category). A pass with no Summary is not a pass.

## Package layout

```text
skills/software-development/text-hygiene/
  SKILL.md                          # law the agent follows
  scripts/strip-unicode-watermarks.py
  scripts/normalize-dashes.py
  scripts/_terminal_style.py        # colored CLI helper (vendored)
  references/cli.md
  references/unicode-classes.md
README.md
LICENSE                             # MIT
GITHUB-SETUP.md                     # first push to Unix-Dev-Ops/text-hygiene
CONTRIBUTING.md
```

Live path Hermes reads: `~/.hermes/skills/software-development/text-hygiene/SKILL.md`  
Staging path on the author machine: `~/.hermes/hermes-skills-manager/local/text-hygiene/`

## Related

| Project | Role |
| --- | --- |
| [Hermes Agent](https://github.com/NousResearch/hermes-agent) | The agent this skill serves |
| [watermarks-remover](https://github.com/guillaumemeyer/watermarks-remover) | Character taxonomy for Layer A (this skill does not implement Layer B) |

## Author

**Vituvo** ([@Unix-Dev-Ops](https://github.com/Unix-Dev-Ops))

## License

[MIT](LICENSE) - Copyright (c) 2026 Vituvo
