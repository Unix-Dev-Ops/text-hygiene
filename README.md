# text-hygiene

[![Hermes Skill](https://img.shields.io/badge/Hermes-Skill-7c3aed?style=flat-square)](https://github.com/NousResearch/hermes-agent)
[![Category](https://img.shields.io/badge/category-software--development-0ea5e9?style=flat-square)](#install)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg?style=flat-square)](LICENSE)

**Version 1.3.0** - final text cleanup. It does not rewrite the words.

![text-hygiene hero - the last cleanup](docs/assets/text-hygiene-hero.png)

## What is in this repo

| File | What it is |
|------|------------|
| `skills/software-development/text-hygiene/SKILL.md` | The rules. `version: 1.2.0` in frontmatter. |
| `scripts/strip-unicode-watermarks.py` | Pass 1. Hidden Unicode. |
| `scripts/normalize-dashes.py` | Pass 2. Dashes and boundary ellipses. |

```text
skills/software-development/text-hygiene/
  SKILL.md
  scripts/
  references/
```

This repo is the skill plus two Python tools. It does not contain your files.

A made-up pass looks like this. The words stay. The junk goes.

```text
Before
The report is ready — ship it.​

After
The report is ready - ship it.
```

Pass 1 removes the invisible character. Pass 2 turns the em dash into a hyphen. A second pass prints zero changes.

## Install

```bash
git clone https://github.com/Unix-Dev-Ops/text-hygiene.git
mkdir -p ~/.hermes/skills/software-development
cp -a text-hygiene/skills/software-development/text-hygiene \
  ~/.hermes/skills/software-development/
```

That lands at `~/.hermes/skills/software-development/text-hygiene/`. Load it by name (`text-hygiene`). Do not also copy it into a Hermes profile. A second copy stops tracking this tree the day either one is edited.

In a Hermes session:

```text
/reload-skills
/text-hygiene filename.md
```

One file is written in place, after a dry-run. A directory is never written in place. `dry-run` in the args reports only.

Requires Python 3.10 or newer. Standard library only. No install step.

## What it does

| Pass | Touches | Leaves alone |
|------|---------|----------------|
| Watermarks | Invisible characters, bidi controls, Tag-block payloads, odd spaces, Windows line endings | Words |
| Dashes | Em dashes, en dashes, `--`, ellipses at the edge | Mid-phrase ellipses, number ranges, comments |

Never point the dash tool at source code. It will break strings like `"--dry-run"`.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Author

**Vituvo** ([@Unix-Dev-Ops](https://github.com/Unix-Dev-Ops))

## License

[MIT](LICENSE) - Copyright (c) 2026 Vituvo
