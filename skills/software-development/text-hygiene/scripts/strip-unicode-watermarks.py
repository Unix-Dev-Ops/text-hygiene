#!/usr/bin/env python3
#
# Author: Claude ==========================================================
# Date  : Aug 14, 2026 ====================================================
# Ver   : 1.2 ==============================================================
# Name  : strip-unicode-watermarks.py =====================================
# Define: Detect and strip invisible Unicode characters used as AI ========
#         provenance/steganographic watermarks in text-based files ========
# =========================================================================
#
# Targets the same class of "Layer A" deterministic marks documented by
# https://github.com/guillaumemeyer/watermarks-remover: zero-width
# characters, bidirectional override controls, the Unicode Tag block
# (U+E0000-U+E007F - the block that can hide an entire invisible ASCII
# payload character by character), and homoglyph/exotic space variants.
# Unlike that project's "Layer B" (statistical watermark removal via
# rewriting), everything here is a mechanical, reversible-in-principle
# character strip - no wording is ever touched.
#
# By default, a zero-width joiner or emoji variation selector sitting next
# to an actual emoji is preserved (legitimate emoji sequences use them);
# pass --strip-emoji-glue to remove those too. The Unicode Tag block has no
# legitimate use in prose and is always stripped.
#
# Accepts one file or a directory. Directory processing is non-recursive
# unless --recursive is supplied. Dry-run prints colored before/after lines
# plus a per-category count. By default, changed files are written as
# *.dewatermarked.<extension>.
# Running with no arguments prints colored usage and exits 0.
#
# Credits:
#   *  Python standard library
#   *  Character taxonomy per https://github.com/guillaumemeyer/watermarks-remover
# =========================================================================

from __future__ import annotations

import argparse
import fnmatch
import os
import stat
import sys
import tempfile
from collections import Counter
from dataclasses import dataclass, field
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
TITLE = "Strip Unicode Watermarks"
DEFAULT_EXTENSIONS = frozenset(
    {".csv", ".json", ".jsonl", ".md", ".txt", ".yaml", ".yml"}
)
NORMALIZED_MARKER = ".dewatermarked"

# --- Character taxonomy -----------------------------------------------
# Zero-width / invisible formatting characters with no legitimate role in
# plain prose. ZWNJ and ZWJ are handled separately (see EMOJI_GLUE) since
# they have a real, visible-effect role in emoji sequences and some
# scripts' joining behavior.
ZERO_WIDTH_ALWAYS = {
    0x200B,  # ZERO WIDTH SPACE
    0x2060,  # WORD JOINER
    0xFEFF,  # ZERO WIDTH NO-BREAK SPACE (BOM used mid-text)
    0x180E,  # MONGOLIAN VOWEL SEPARATOR
    0x034F,  # COMBINING GRAPHEME JOINER
    0x00AD,  # SOFT HYPHEN
}
EMOJI_GLUE = {
    0x200C,  # ZERO WIDTH NON-JOINER
    0x200D,  # ZERO WIDTH JOINER
}

BIDI_CONTROLS = {
    0x200E, 0x200F,  # LRM, RLM
    0x202A, 0x202B, 0x202C, 0x202D, 0x202E,  # LRE RLE PDF LRO RLO
    0x2066, 0x2067, 0x2068, 0x2069,  # LRI RLI FSI PDI
    0x061C,  # ARABIC LETTER MARK
}

# Variation selectors. VS15/VS16 (text/emoji presentation) are treated as
# emoji glue when adjacent to an emoji-ish base character; every other
# variation selector (including the whole supplement block, used almost
# exclusively for Ideographic Variation Sequences and, notably, as a
# steganographic payload encoding) is always stripped.
VS_TEXT_PRESENTATION = 0xFE0E
VS_EMOJI_PRESENTATION = 0xFE0F
VARIATION_SELECTORS_ALWAYS = set(range(0xFE00, 0xFE10)) - {
    VS_TEXT_PRESENTATION,
    VS_EMOJI_PRESENTATION,
}
VARIATION_SELECTORS_SUPPLEMENT = set(range(0xE0100, 0xE01F0))

# Unicode Tag block. Originally for deprecated language tags; the only
# common modern use is emoji subdivision-flag sequences (e.g. England,
# Scotland) via TAG chars after U+1F3F4, and - the reason this exists here
# at all - hiding an entire invisible ASCII message, one tag character per
# byte. No exception: always stripped.
TAG_CHARACTERS = set(range(0xE0000, 0xE0080))

# Homoglyph / exotic space variants, normalized to a plain ASCII space
# rather than deleted (they occupy a real word-separator role).
EXOTIC_SPACES = {
    0x00A0,  # NO-BREAK SPACE
    0x1680,  # OGHAM SPACE MARK
    0x202F,  # NARROW NO-BREAK SPACE
    0x205F,  # MEDIUM MATHEMATICAL SPACE
    0x3000,  # IDEOGRAPHIC SPACE
    *range(0x2000, 0x200B),  # EN QUAD .. HAIR SPACE
}

CATEGORY_LABELS = {
    "zero_width": "zero-width",
    "bidi": "bidi control",
    "variation_selector": "variation selector",
    "tag_character": "Unicode Tag block",
    "exotic_space": "exotic space",
    "carriage_return": "carriage return",
}

EMOJI_ISH_RANGES = (
    (0x1F1E6, 0x1F1FF),  # regional indicators (flag letters)
    (0x1F300, 0x1FAFF),  # main emoji blocks
    (0x2600, 0x27BF),    # misc symbols and dingbats
    (0x2190, 0x21FF),    # arrows (some are emoji-eligible)
)


def is_emoji_ish(ch: str) -> bool:
    """Best-effort check for whether a character is an emoji base."""
    cp = ord(ch)
    return any(lo <= cp <= hi for lo, hi in EMOJI_ISH_RANGES)


@dataclass(frozen=True)
class FileResult:
    """Summary of one processed file."""

    path: Path
    changed_lines: int
    replacements: int
    category_counts: Counter
    output_path: Path | None


# === Show 'Usage' ===
def show_usage() -> None:
    """Print colored usage matching normalize-dashes.py's style."""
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
        f"{term.bc}- Write *.dewatermarked.* sibling files{term.rt}"
    )
    term.say(
        f"{term.br}#== {term.rt}{term.b}python3 {script} DIR --recursive --in-place{term.rt} "
        f"{term.bc}- Replace originals atomically{term.rt}"
    )
    term.say("")
    term.say(f"{term.br}#== {term.rt}{term.bc}Flags:{term.rt}")
    term.say(
        f"{term.br}#== {term.rt}{term.b}-r, --recursive{term.rt}       "
        f"{term.bc}- Include subdirectories{term.rt}"
    )
    term.say(
        f"{term.br}#== {term.rt}{term.b}-n, --dry-run{term.rt}          "
        f"{term.bc}- Show colored before/after, write nothing{term.rt}"
    )
    term.say(
        f"{term.br}#== {term.rt}{term.b}-i, --in-place{term.rt}         "
        f"{term.bc}- Overwrite source files{term.rt}"
    )
    term.say(
        f"{term.br}#== {term.rt}{term.b}--strip-emoji-glue{term.rt}     "
        f"{term.bc}- Also strip ZWJ/VS16 next to emoji (paranoid){term.rt}"
    )
    term.say(
        f"{term.br}#== {term.rt}{term.b}--extensions LIST{term.rt}     "
        f"{term.bc}- Directory scan filter "
        f"(default: {','.join(sorted(DEFAULT_EXTENSIONS))}){term.rt}"
    )
    term.say(
        f"{term.br}#== {term.rt}{term.b}--exclude GLOBS{term.rt}       "
        f"{term.bc}- Skip matching files, e.g. cache_*{term.rt}"
    )
    term.say(
        f"{term.br}#== {term.rt}{term.b}--encoding NAME{term.rt}       "
        f"{term.bc}- auto | utf-8 | latin-1 (default: auto){term.rt}"
    )
    term.say("")


# === Parse 'Command-Line' Arguments ===
def parse_args() -> argparse.Namespace:
    """Define and parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog=Path(__file__).name,
        description=(
            "Strip invisible Unicode watermark characters (zero-width, "
            "bidi controls, variation selectors, the Unicode Tag block) "
            "and normalize exotic space variants to a plain ASCII space."
        ),
        add_help=True,
    )
    parser.add_argument("path", type=Path, help="A text file or directory to process.")
    parser.add_argument(
        "-r", "--recursive", action="store_true",
        help="Process supported files in all subdirectories.",
    )
    output_group = parser.add_mutually_exclusive_group()
    output_group.add_argument(
        "-n", "--dry-run", action="store_true",
        help="Show colored changes without writing files.",
    )
    output_group.add_argument(
        "-i", "--in-place", action="store_true",
        help="Atomically replace each original file.",
    )
    parser.add_argument(
        "--strip-emoji-glue", action="store_true",
        help="Also strip ZWJ/VS16 adjacent to emoji (default: preserved).",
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
        "--exclude", default="",
        help="Comma-separated globs of files to skip, matched against name and path.",
    )
    parser.add_argument(
        "--encoding", choices=("auto", "utf-8", "latin-1"), default="auto",
        help="Input encoding. Auto tries UTF-8, then Latin-1. Default: auto.",
    )
    return parser.parse_args()


# === Text 'Normalization' ===
def classify(cp: int) -> str | None:
    """Return the watermark category for a code point, or None."""
    if cp in TAG_CHARACTERS:
        return "tag_character"
    if cp in BIDI_CONTROLS:
        return "bidi"
    if cp in ZERO_WIDTH_ALWAYS:
        return "zero_width"
    if cp in EMOJI_GLUE:
        return "zero_width"
    if cp in VARIATION_SELECTORS_ALWAYS or cp in VARIATION_SELECTORS_SUPPLEMENT:
        return "variation_selector"
    if cp in (VS_TEXT_PRESENTATION, VS_EMOJI_PRESENTATION):
        return "variation_selector"
    if cp in EXOTIC_SPACES:
        return "exotic_space"
    return None


def normalize_line(
    line: str, *, strip_emoji_glue: bool
) -> tuple[str, int, Counter]:
    """Strip watermark characters from one physical line."""
    if line.endswith("\r\n"):
        text, line_ending = line[:-2], "\r\n"
    elif line.endswith(("\r", "\n")):
        text, line_ending = line[:-1], line[-1]
    else:
        text, line_ending = line, ""

    out: list[str] = []
    counts: Counter = Counter()
    if line_ending in ("\r\n", "\r"):
        counts["carriage_return"] += 1
        line_ending = "\n"
    chars = list(text)
    for i, ch in enumerate(chars):
        cp = ord(ch)
        category = classify(cp)
        if category is None:
            out.append(ch)
            continue

        # Emoji glue: preserve by default when adjacent to an emoji base,
        # unless the caller asked to be paranoid about it.
        is_glue = cp in EMOJI_GLUE or cp in (VS_TEXT_PRESENTATION, VS_EMOJI_PRESENTATION)
        if is_glue and not strip_emoji_glue:
            prev_char = chars[i - 1] if i > 0 else ""
            next_char = chars[i + 1] if i + 1 < len(chars) else ""
            if is_emoji_ish(prev_char) or is_emoji_ish(next_char):
                out.append(ch)
                continue

        counts[category] += 1
        if category == "exotic_space":
            # Only append the replacement space if it would not sit next to
            # an already-adjacent space (either an original space or a prior
            # substitution) - avoids collapsing pre-existing, legitimate
            # double spaces (e.g. a 2-space indent) elsewhere in the line,
            # which is out of scope for a watermark stripper.
            if not out or out[-1] != " ":
                out.append(" ")
        # else: character is dropped entirely (zero-width/bidi/variation/tag)

    normalized = "".join(out)
    replacements = sum(counts.values())
    return f"{normalized}{line_ending}", replacements, counts


# === File 'Discovery' (shared shape with normalize-dashes.py) ===
def parse_extensions(raw: str) -> set[str]:
    extensions: set[str] = set()
    for item in raw.split(","):
        item = item.strip().lower()
        if not item:
            continue
        extensions.add(item if item.startswith(".") else f".{item}")
    return extensions


def parse_excludes(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def is_excluded(path: Path, patterns: list[str]) -> bool:
    return any(
        fnmatch.fnmatch(path.name, pattern) or fnmatch.fnmatch(str(path), pattern)
        for pattern in patterns
    )


def collect_files(
    path: Path, *, recursive: bool, extensions: set[str], excludes: list[str] | None = None
) -> list[Path]:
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
    if path.suffix:
        return path.with_name(f"{path.stem}{NORMALIZED_MARKER}{path.suffix}")
    return path.with_name(f"{path.name}{NORMALIZED_MARKER}")


# === File 'I/O' (shared shape with normalize-dashes.py) ===
def read_text_preserving_newlines(path: Path, encoding: str) -> tuple[str, str]:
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
    original_mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else None
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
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
def print_change(path: Path, line_number: int, before: str, after: str, counts: Counter) -> None:
    term = shared_term()
    before = before.rstrip("\r\n")
    after = after.rstrip("\r\n")
    label = ", ".join(f"{CATEGORY_LABELS[k]}x{v}" for k, v in counts.items())
    print(
        f"{term.br}#=={term.rt} "
        f"{term.bc}{path}:{line_number}{term.rt} "
        f"{term.by}[{label}]{term.rt} "
        f"{term.rr}{before}{term.rt} "
        f"{term.by}-->{term.rt} "
        f"{term.bg}{after}{term.rt}"
    )


# === Core 'Logic' ===
def process_file(
    path: Path, *, dry_run: bool, in_place: bool, encoding: str, strip_emoji_glue: bool
) -> FileResult:
    text, encoding_used = read_text_preserving_newlines(path, encoding)
    lines = text.splitlines(keepends=True)
    normalized_lines: list[str] = []
    changed_lines = 0
    replacements = 0
    total_counts: Counter = Counter()

    for line_number, line in enumerate(lines, start=1):
        normalized, line_replacements, counts = normalize_line(
            line, strip_emoji_glue=strip_emoji_glue
        )
        normalized_lines.append(normalized)
        if normalized != line:
            changed_lines += 1
            replacements += line_replacements
            total_counts.update(counts)
            print_change(path, line_number, line, normalized, counts)

    if changed_lines == 0 or dry_run:
        return FileResult(path, changed_lines, replacements, total_counts, None)

    output_path = path if in_place else normalized_output_path(path)
    write_text_atomically(output_path, "".join(normalized_lines), encoding_used)
    return FileResult(path, changed_lines, replacements, total_counts, output_path)


def run(args: argparse.Namespace) -> int:
    term = shared_term()
    target = args.path.expanduser().resolve()
    extensions = parse_extensions(args.extensions)

    try:
        files = collect_files(
            target, recursive=args.recursive, extensions=extensions,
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
                    strip_emoji_glue=args.strip_emoji_glue,
                )
            )
        except (OSError, UnicodeError) as err:
            failures += 1
            term.log_fail("failed", f"{path}: {err}")

    term.rule("Summary")
    term.log_ok("files scanned", str(len(files)))
    term.log_ok("files changed", str(sum(r.changed_lines > 0 for r in results)))
    term.log_ok("changed lines", str(sum(r.changed_lines for r in results)))
    term.log_ok("replacements", str(sum(r.replacements for r in results)))

    grand_total: Counter = Counter()
    for r in results:
        grand_total.update(r.category_counts)
    for category, count in grand_total.most_common():
        term.log_ok(f"  {CATEGORY_LABELS[category]}", str(count))

    if failures:
        term.log_fail("failures", str(failures))
    elif args.dry_run:
        term.log_warn("written", "0 (dry-run)")
    else:
        term.log_ok("files written", str(sum(r.output_path is not None for r in results)))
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
