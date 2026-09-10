# CLI reference

Both tools share the same shape. Neither requires extra packages.

Hermes slash `/text-hygiene filename.md` always follows with `--in-place` after dry-run (that is skill law, not the CLI default). The CLI default without `-n`/`-i` is still a **sibling** file if you invoke the scripts by hand:

- watermarks -> `*.dewatermarked.<ext>`
- dashes -> `*.normalized.<ext>`

With neither `-n` nor `-i`, the tools also treat the run as report-oriented. Always pass `--dry-run` on the first look.

## strip-unicode-watermarks.py

```text
usage: strip-unicode-watermarks.py [-h] [-r] [-n | -i] [--strip-emoji-glue]
                                    [--extensions EXTENSIONS]
                                    [--exclude EXCLUDE]
                                    [--encoding {auto,utf-8,latin-1}]
                                    path
```

| Flag | Purpose |
| --- | --- |
| `-r`, `--recursive` | Process supported files in all subdirectories. |
| `-n`, `--dry-run` | Show colored before/after without writing. |
| `-i`, `--in-place` | Atomically replace each original file. |
| `--strip-emoji-glue` | Also strip ZWJ/VS16 adjacent to emoji (default: preserved). |
| `--extensions` | Comma-separated allowlist. Default: `.csv,.json,.jsonl,.md,.txt,.yaml,.yml` |
| `--exclude` | Comma-separated globs against file name and full path. |
| `--encoding` | `auto` (UTF-8 then Latin-1), `utf-8`, or `latin-1`. |

`-n` and `-i` are mutually exclusive. No args prints colored usage and exits 0.

## normalize-dashes.py

```text
usage: normalize-dashes.py [-h] [-r] [-n | -i] [--extensions EXTENSIONS]
                            [--include-comments] [--include-markup]
                            [--keep-ellipsis] [--exclude EXCLUDE]
                            [--encoding {auto,utf-8,latin-1}]
                            path
```

| Flag | Purpose |
| --- | --- |
| `-r`, `--recursive` | Process supported files in all subdirectories. |
| `-n`, `--dry-run` | Show colored before/after without writing. |
| `-i`, `--in-place` | Atomically replace each original file. |
| `--extensions` | Comma-separated allowlist. Default: `.csv,.json,.jsonl,.md,.txt,.yaml,.yml` |
| `--include-comments` | Also process lines beginning with `#`. |
| `--include-markup` | Also process separator rules, table delimiters, HTML comment markers. |
| `--keep-ellipsis` | Normalize dashes without touching ellipses. |
| `--exclude` | Comma-separated globs against file name and full path. |
| `--encoding` | `auto`, `utf-8`, or `latin-1`. |

**Do not** add code extensions. `--extensions .py` will mangle strings like `"--dry-run"`.

## Order

Always watermarks, then dashes. Invisible characters next to a dash can hide from the second pass if you reverse them.
