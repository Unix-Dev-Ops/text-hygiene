#!/usr/bin/env python3
#
# Author: Vituvo ==========================================================
# Date  : Jul 29, 2026 ====================================================
# Ver   : 1.9 ==============================================================
# Name  : normalize-dashes.py =============================================
# Define: Normalize dashes and boundary ellipses in text-based files ======
# =========================================================================
#
# Accepts one file or a directory. Directory processing is non-recursive
# unless --recursive is supplied. Dashes touching punctuation or a value
# boundary are removed. Ellipses are removed at value boundaries and before
# punctuation, while meaningful mid-phrase omissions remain unchanged.
# Numeric ranges stay closed up, and comment lines, horizontal rules, table
# delimiters, and HTML comment markers are skipped by default.
# Dry-run prints colored before/after lines.
# By default, changed files are written as *.normalized.<extension>.
# Running with no arguments prints colored usage and exits 0.
#
# Credits:
#   *  Python standard library
# =========================================================================

from __future__ import annotations

import argparse
import fnmatch
import os
import re
import stat
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

# === Import 'Workspace' Terminal Colors ===
# Skill-local first (this directory), then the host Hermes scripts helper.
_HERE = Path(__file__).resolve().parent
_CANDIDATES = (
    _HERE,
    _HERE / "lib",
    Path.home() / ".hermes" / "scripts" / "bin" / "python",
)
for _candidate in _CANDIDATES:
    if (_candidate / "_terminal_style.py").is_file():
        if str(_candidate) not in sys.path:
            sys.path.insert(0, str(_candidate))
        break

from _terminal_style import shared_term  # noqa: E402

# === Script 'Constants' ===
TITLE = "Normalize Dashes and Ellipses"
DEFAULT_EXTENSIONS = frozenset(
    {".csv", ".json", ".jsonl", ".md", ".txt", ".yaml", ".yml"}
)
_DASH_TOKEN = r"(?:-{2,}|\u2014|\u2013)"
DASH_PATTERN = re.compile(rf"[ \t]*{_DASH_TOKEN}(?:[ \t]*{_DASH_TOKEN})*[ \t]*")
ELLIPSIS_PATTERN = re.compile(r"[ \t]*(?P<dots>\.{3,})[ \t]*")
NORMALIZED_MARKER = ".normalized"
FIELD_PREFIX_PATTERN = re.compile(r"^(?:\d+,)+[\"']?$")
TRAILING_PUNCTUATION = frozenset(",.;:!?)]}")
LEADING_PUNCTUATION = frozenset("([{")
VALUE_END_PATTERN = re.compile(r"^[\"']+[,\]}]?$")
COMMENT_LINE_PATTERN = re.compile(r"^\s*#")
SEPARATOR_LINE_PATTERN = re.compile(
    r"^\s*(?:[-\u2013\u2014]+|\*{3,}|_{3,}|={3,})\s*$"
)
TABLE_DELIMITER_PATTERN = re.compile(r"^[\s|:-]+$")
MARKUP_MARKERS = ("<!--", "-->", "<--")


@dataclass(frozen=True)
class FileResult:
    """Summary of one processed file."""

    path: Path
    changed_lines: int
    replacements: int
    output_path: Path | None


# === Show 'Usage' ===
def show_usage() -> None:
    """Print colored usage matching the bash script style."""
    term = shared_term()
    script = Path(__file__).name
    term.banner(f"{term.by}{TITLE}{term.rt}  {term.br}[{term.rt}{term.b}usage{term.rt}{term.br}]{term.rt}")
    term.say(f"{term.br}#== {term.rt}{term.bc}Available Commands:{term.rt}")
    term.say(
        f"{term.br}#== {term.rt}{term.b}python3 {script} FILE --dry-run{term.rt}          "
        f"{term.bc}- Preview changes in one file{term.rt}"
    )
    term.say(
        f"{term.br}#== {term.rt}{term.b}python3 {script} DIR --dry-run{term.rt}           "
        f"{term.bc}- Preview changes in this folder only{term.rt}"
    )
    term.say(
        f"{term.br}#== {term.rt}{term.b}python3 {script} DIR --recursive --dry-run{term.rt} "
        f"{term.bc}- Preview changes in the full folder tree{term.rt}"
    )
    term.say(
        f"{term.br}#== {term.rt}{term.b}python3 {script} DIR --recursive{term.rt}          "
        f"{term.bc}- Write *.normalized.* sibling files{term.rt}"
    )
    term.say(
        f"{term.br}#== {term.rt}{term.b}python3 {script} DIR --recursive --in-place{term.rt} "
        f"{term.bc}- Replace originals atomically{term.rt}"
    )
    term.say("")
    term.say(f"{term.br}#== {term.rt}{term.bc}Flags:{term.rt}")
    term.say(
        f"{term.br}#== {term.rt}{term.b}-r, --recursive{term.rt}     "
        f"{term.bc}- Include subdirectories{term.rt}"
    )
    term.say(
        f"{term.br}#== {term.rt}{term.b}-n, --dry-run{term.rt}        "
        f"{term.bc}- Show colored before/after, write nothing{term.rt}"
    )
    term.say(
        f"{term.br}#== {term.rt}{term.b}-i, --in-place{term.rt}       "
        f"{term.bc}- Overwrite source files{term.rt}"
    )
    term.say(
        f"{term.br}#== {term.rt}{term.b}--extensions LIST{term.rt}   "
        f"{term.bc}- Directory scan filter "
        f"(default: {','.join(sorted(DEFAULT_EXTENSIONS))}){term.rt}"
    )
    term.say(
        f"{term.br}#== {term.rt}{term.b}--include-comments{term.rt}  "
        f"{term.bc}- Do not skip lines starting with a hash{term.rt}"
    )
    term.say(
        f"{term.br}#== {term.rt}{term.b}--include-markup{term.rt}    "
        f"{term.bc}- Do not skip rules, tables, HTML comments{term.rt}"
    )
    term.say(
        f"{term.br}#== {term.rt}{term.b}--keep-ellipsis{term.rt}     "
        f"{term.bc}- Normalize dashes without changing ellipses{term.rt}"
    )
    term.say(
        f"{term.br}#== {term.rt}{term.b}--exclude GLOBS{term.rt}     "
        f"{term.bc}- Skip matching files, e.g. cache_*{term.rt}"
    )
    term.say(
        f"{term.br}#== {term.rt}{term.b}--encoding NAME{term.rt}     "
        f"{term.bc}- auto | utf-8 | latin-1 (default: auto){term.rt}"
    )
    term.say("")


# === Parse 'Command-Line' Arguments ===
def parse_args() -> argparse.Namespace:
    """Define and parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog=Path(__file__).name,
        description=(
            "Normalize ASCII double hyphens, Unicode em dashes, and Unicode "
            "en dashes. Remove ellipses at value boundaries and before "
            "punctuation while retaining meaningful mid-phrase ellipses."
        ),
        add_help=True,
    )
    parser.add_argument(
        "path",
        type=Path,
        help="A text file or directory to process.",
    )
    parser.add_argument(
        "-r",
        "--recursive",
        action="store_true",
        help="Process supported files in all subdirectories.",
    )
    output_group = parser.add_mutually_exclusive_group()
    output_group.add_argument(
        "-n",
        "--dry-run",
        action="store_true",
        help="Show colored changes without writing files.",
    )
    output_group.add_argument(
        "-i",
        "--in-place",
        action="store_true",
        help="Atomically replace each original file.",
    )
    parser.add_argument(
        "--extensions",
        default=",".join(sorted(DEFAULT_EXTENSIONS)),
        help=(
            "Comma-separated extensions allowed during directory scans. "
            f"Default: {','.join(sorted(DEFAULT_EXTENSIONS))}"
        ),
    )
    parser.add_argument(
        "--include-comments",
        action="store_true",
        help="Also process lines that begin with a hash comment marker.",
    )
    parser.add_argument(
        "--include-markup",
        action="store_true",
        help=(
            "Also process separator rules, table delimiters, and HTML "
            "comment markers."
        ),
    )
    parser.add_argument(
        "--keep-ellipsis",
        action="store_true",
        help="Normalize dashes without changing any ellipses.",
    )
    parser.add_argument(
        "--exclude",
        default="",
        help=(
            "Comma-separated globs of files to skip, matched against the file "
            "name and full path. Example: cache_*,*_raw.json"
        ),
    )
    parser.add_argument(
        "--encoding",
        choices=("auto", "utf-8", "latin-1"),
        default="auto",
        help="Input encoding. Auto tries UTF-8, then Latin-1. Default: auto.",
    )
    return parser.parse_args()


# === Text 'Normalization' ===
def is_opening_quote(text: str, index: int) -> bool:
    """Return True when a quote appears to open a CSV or prose value."""
    if index < 0 or text[index] not in {'"', "'"}:
        return False
    return index == 0 or text[index - 1] in {",", ":", "[", "{", "("}


def is_closing_quote(text: str, index: int) -> bool:
    """Return True when a quote appears to close a CSV or prose value."""
    if index >= len(text) or text[index] not in {'"', "'"}:
        return False
    return index + 1 == len(text) or text[index + 1] in {",", ":", "]", "}", ")"}


def is_protected_line(text: str, *, skip_comments: bool, skip_markup: bool) -> bool:
    """Return True when a whole line must be left untouched."""
    if skip_comments and COMMENT_LINE_PATTERN.match(text) is not None:
        return True
    if not skip_markup:
        return False
    if SEPARATOR_LINE_PATTERN.match(text) is not None:
        return True
    if any(marker in text for marker in MARKUP_MARKERS):
        return True
    return (
        "|" in text
        and "--" in text
        and TABLE_DELIMITER_PATTERN.match(text) is not None
    )


def replacement_for_match(text: str, match: re.Match[str]) -> str:
    """Choose the replacement text for one matched dash run."""
    previous_index = match.start() - 1
    next_index = match.end()
    prefix = text[: match.start()]
    previous = text[previous_index] if previous_index >= 0 else ""
    following = text[next_index] if next_index < len(text) else ""

    # A dash between digits is a numeric range, which stays closed up.
    if previous.isdigit() and following.isdigit():
        return "-"

    at_value_start = (
        not prefix.strip()
        or FIELD_PREFIX_PATTERN.match(prefix) is not None
        or previous in LEADING_PUNCTUATION
        or is_opening_quote(text, previous_index)
    )
    at_value_end = (
        not following
        or following in TRAILING_PUNCTUATION
        or is_closing_quote(text, next_index)
    )

    # A dash opening or closing a value carries no meaning of its own.
    if at_value_start or at_value_end:
        return ""

    # A dash touching punctuation is not valid English, so the mark wins.
    if previous in TRAILING_PUNCTUATION:
        return " "

    return " - "


def replacement_for_ellipsis(text: str, match: re.Match[str]) -> str:
    """Remove a boundary ellipsis while preserving a fourth sentence dot."""
    prefix = text[: match.start()]
    suffix = text[match.end():]
    previous = prefix[-1] if prefix else ""
    following = suffix[0] if suffix else ""

    at_value_start = (
        not prefix.strip()
        or FIELD_PREFIX_PATTERN.match(prefix) is not None
        or previous in LEADING_PUNCTUATION
        or is_opening_quote(text, match.start() - 1)
    )
    at_value_end = not suffix or VALUE_END_PATTERN.match(suffix) is not None
    before_punctuation = following in TRAILING_PUNCTUATION

    if not (at_value_start or at_value_end or before_punctuation):
        return match.group(0)

    if at_value_start or before_punctuation:
        return ""

    # At a value boundary, retain existing punctuation or close a bare phrase
    # with one period. Four dots already encode that sentence period.
    if previous in TRAILING_PUNCTUATION:
        return ""
    return "."


def normalize_line(
    line: str,
    *,
    skip_comments: bool = True,
    skip_markup: bool = True,
    keep_ellipsis: bool = False,
) -> tuple[str, int]:
    """Normalize target dashes and boundary ellipses in one physical line."""
    replacements = 0
    if line.endswith("\r\n"):
        text, line_ending = line[:-2], "\r\n"
    elif line.endswith(("\r", "\n")):
        text, line_ending = line[:-1], line[-1]
    else:
        text, line_ending = line, ""
    carriage_returns = 0
    if line_ending in ("\r\n", "\r"):
        line_ending = "\n"
        carriage_returns = 1

    if is_protected_line(text, skip_comments=skip_comments, skip_markup=skip_markup):
        return f"{text}{line_ending}", carriage_returns

    def replace_dash(match: re.Match[str]) -> str:
        nonlocal replacements
        replacements += 1
        return replacement_for_match(text, match)

    normalized = DASH_PATTERN.sub(replace_dash, text)

    def replace_ellipsis(match: re.Match[str]) -> str:
        nonlocal replacements
        replacement = replacement_for_ellipsis(normalized, match)
        if replacement != match.group(0):
            replacements += 1
        return replacement

    if not keep_ellipsis:
        normalized = ELLIPSIS_PATTERN.sub(replace_ellipsis, normalized)
    return f"{normalized}{line_ending}", replacements + carriage_returns


# === File 'Discovery' ===
def parse_extensions(raw: str) -> set[str]:
    """Normalize a comma-separated extension list."""
    extensions: set[str] = set()
    for item in raw.split(","):
        item = item.strip().lower()
        if not item:
            continue
        extensions.add(item if item.startswith(".") else f".{item}")
    return extensions


def parse_excludes(raw: str) -> list[str]:
    """Normalize a comma-separated list of exclusion globs."""
    return [item.strip() for item in raw.split(",") if item.strip()]


def is_excluded(path: Path, patterns: list[str]) -> bool:
    """Return True when a path matches any exclusion glob."""
    return any(
        fnmatch.fnmatch(path.name, pattern) or fnmatch.fnmatch(str(path), pattern)
        for pattern in patterns
    )


def collect_files(
    path: Path,
    *,
    recursive: bool,
    extensions: set[str],
    excludes: list[str] | None = None,
) -> list[Path]:
    """Collect one file or supported files from a directory."""
    patterns = excludes or []
    if path.is_file():
        return [] if is_excluded(path, patterns) else [path]
    if not path.is_dir():
        raise FileNotFoundError(f"path does not exist: {path}")

    candidates = path.rglob("*") if recursive else path.iterdir()
    return sorted(
        candidate
        for candidate in candidates
        if candidate.is_file()
        and candidate.suffix.lower() in extensions
        and NORMALIZED_MARKER not in candidate.stem
        and not is_excluded(candidate, patterns)
    )


def normalized_output_path(path: Path) -> Path:
    """Build the safe sibling output path."""
    if path.suffix:
        return path.with_name(f"{path.stem}{NORMALIZED_MARKER}{path.suffix}")
    return path.with_name(f"{path.name}{NORMALIZED_MARKER}")


# === File 'I/O' ===
def read_text_preserving_newlines(path: Path, encoding: str) -> tuple[str, str]:
    """Read text while preserving line endings and report the encoding used."""
    encodings = ("utf-8", "latin-1") if encoding == "auto" else (encoding,)
    last_error: UnicodeDecodeError | None = None
    for candidate in encodings:
        try:
            with path.open("r", encoding=candidate, newline="") as handle:
                return handle.read(), candidate
        except UnicodeDecodeError as err:
            last_error = err
    if last_error is not None:
        raise last_error
    raise UnicodeError(f"could not decode {path}")


def write_text_atomically(path: Path, text: str, encoding: str) -> None:
    """Write text atomically while preserving original file permissions."""
    original_mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else None
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=path.parent,
    )
    temp_path = Path(temp_name)
    try:
        with os.fdopen(descriptor, "w", encoding=encoding, newline="") as handle:
            handle.write(text)
        if original_mode is not None:
            temp_path.chmod(original_mode)
        os.replace(temp_path, path)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise


# === Terminal 'Output' ===
def print_change(path: Path, line_number: int, before: str, after: str) -> None:
    """Print one colored before/after change."""
    term = shared_term()
    before = before.rstrip("\r\n")
    after = after.rstrip("\r\n")
    # Written with print, since the paced helper would sleep per changed line.
    print(
        f"{term.br}#=={term.rt} "
        f"{term.bc}{path}:{line_number}{term.rt} "
        f"{term.by}|{term.rt} "
        f"{term.rr}{before}{term.rt} "
        f"{term.by}-->{term.rt} "
        f"{term.bg}{after}{term.rt}"
    )


# === Core 'Logic' ===
def process_file(
    path: Path,
    *,
    dry_run: bool,
    in_place: bool,
    encoding: str,
    skip_comments: bool = True,
    skip_markup: bool = True,
    keep_ellipsis: bool = False,
) -> FileResult:
    """Normalize one file and optionally write the result."""
    text, encoding_used = read_text_preserving_newlines(path, encoding)
    lines = text.splitlines(keepends=True)
    normalized_lines: list[str] = []
    changed_lines = 0
    replacements = 0

    for line_number, line in enumerate(lines, start=1):
        normalized, line_replacements = normalize_line(
            line,
            skip_comments=skip_comments,
            skip_markup=skip_markup,
            keep_ellipsis=keep_ellipsis,
        )
        normalized_lines.append(normalized)
        if normalized != line:
            changed_lines += 1
            replacements += line_replacements
            print_change(path, line_number, line, normalized)

    if changed_lines == 0 or dry_run:
        return FileResult(path, changed_lines, replacements, None)

    output_path = path if in_place else normalized_output_path(path)
    write_text_atomically(output_path, "".join(normalized_lines), encoding_used)
    return FileResult(path, changed_lines, replacements, output_path)


def run(args: argparse.Namespace) -> int:
    """Process selected files and return a process exit code."""
    term = shared_term()
    target = args.path.expanduser().resolve()
    extensions = parse_extensions(args.extensions)

    try:
        files = collect_files(
            target,
            recursive=args.recursive,
            extensions=extensions,
            excludes=parse_excludes(args.exclude),
        )
    except (FileNotFoundError, PermissionError) as err:
        term.log_fail("path", str(err))
        return 1

    if not files:
        term.log_warn("files", "No supported files found")
        return 0

    term.banner(TITLE)
    term.log_ok("mode", "dry-run" if args.dry_run else "in-place" if args.in_place else "safe sibling")
    term.log_ok("files", str(len(files)))

    results: list[FileResult] = []
    failures = 0
    for path in files:
        try:
            results.append(
                process_file(
                    path,
                    dry_run=args.dry_run,
                    in_place=args.in_place,
                    encoding=args.encoding,
                    skip_comments=not args.include_comments,
                    skip_markup=not args.include_markup,
                    keep_ellipsis=args.keep_ellipsis,
                )
            )
        except (OSError, UnicodeError) as err:
            failures += 1
            term.log_fail("failed", f"{path}: {err}")

    term.rule("Summary")
    term.log_ok("files scanned", str(len(files)))
    term.log_ok("files changed", str(sum(result.changed_lines > 0 for result in results)))
    term.log_ok("changed lines", str(sum(result.changed_lines for result in results)))
    term.log_ok("replacements", str(sum(result.replacements for result in results)))
    if failures:
        term.log_fail("failures", str(failures))
    elif args.dry_run:
        term.log_warn("written", "0 (dry-run)")
    else:
        term.log_ok(
            "files written",
            str(sum(result.output_path is not None for result in results)),
        )
    return 1 if failures else 0


# === Main 'Entrypoint' ===
def main() -> int:
    if len(sys.argv) == 1:
        show_usage()
        return 0
    args = parse_args()
    try:
        return run(args)
    except KeyboardInterrupt:
        print("Interrupted by user - exiting cleanly", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
