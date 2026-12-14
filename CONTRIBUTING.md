# Contributing to text-hygiene

This repo ships a **Hermes skill** plus two stdlib Python CLIs. Keep `SKILL.md` as the law.

## Maintainer

| Role | GitHub |
| --- | --- |
| Author / primary maintainer | [@Unix-Dev-Ops](https://github.com/Unix-Dev-Ops) (Vituvo) |

## Ground rules

1. **Scope** - Deterministic Layer A cleanup of prose/data files (watermarks, then dashes). No statistical rewrite, no grammar, no "humanizer."
2. **Never target source code** with `normalize-dashes.py`. Default extension list stays code-free.
3. **Stdlib only.** No new PyPI dependency without an issue and an explicit maintainer yes.
4. **One concern per PR.**
5. **Verify** - `SKILL.md` stays valid YAML frontmatter (`name`, `description` starting with `Use when`, `version`, `license`). Description must fit Hermes' short index budget (one sentence, period at the end).
6. **No em dashes** in skill prose. Use a hyphen.
7. **Paths** - Write `~/.hermes`, never a home-directory username.
8. After editing Python: `python3 -m py_compile` on every touched `.py`. Prefer a dry-run against a fixture that contains an em dash and a zero-width space.

## Workflow

```bash
git clone https://github.com/Unix-Dev-Ops/text-hygiene.git
cd text-hygiene
git checkout -b feat/short-description
# edit skills/software-development/text-hygiene/...
python3 -m py_compile \
  skills/software-development/text-hygiene/scripts/*.py
git add -A
git commit -m "feat: short description"
git push -u origin HEAD
```

## Script versions vs skill version

| File | Current |
| --- | --- |
| Skill (`SKILL.md`) | 1.2.0 |
| `normalize-dashes.py` | 1.8 (skill-local import) |
| `strip-unicode-watermarks.py` | 1.1 (skill-local import) |

Bump the skill version when behavior or law changes. Bump a script banner `Ver` when that CLI changes.
