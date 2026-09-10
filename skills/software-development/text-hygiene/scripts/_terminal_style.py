#!/usr/bin/env python3
"""ANSI terminal helpers matching bin/bash/fetch-creator-tweets.sh log style."""

from __future__ import annotations

import os
import sys
import time
from datetime import datetime

PAUSE_SEC = 0.1
VLABEL_WIDTH = 12


def title_label(label: str) -> str:
  """Capitalize the first letter of each word (verbose status labels)."""
  return " ".join(part[:1].upper() + part[1:] if part else part for part in label.split())


class Term:
  def __init__(self) -> None:
    self.enabled = sys.stdout.isatty() and not os.environ.get("NO_COLOR")

  def _c(self, code: str) -> str:
    return code if self.enabled else ""

  @property
  def rt(self) -> str:
    return self._c("\033[0m")

  @property
  def br(self) -> str:
    return self._c("\033[31m")

  @property
  def bg(self) -> str:
    return self._c("\033[32m")

  @property
  def by(self) -> str:
    return self._c("\033[33m")

  @property
  def bc(self) -> str:
    return self._c("\033[36m")

  @property
  def bb(self) -> str:
    return self._c("\033[34m")

  @property
  def b(self) -> str:
    return self._c("\033[1m")

  @property
  def rr(self) -> str:
    return self._c("\033[91m")

  def say(self, msg: str = "") -> None:
    print(msg)
    time.sleep(PAUSE_SEC)

  def ts(self) -> str:
    stamp = datetime.now().strftime("%m-%d-%Y %H:%M:%S")
    return f"{self.br}[{self.rt}{self.by}{stamp}{self.br}]{self.rt}"

  def _bar(self) -> str:
    return f"{self.br}#== ============================================================{self.rt}"

  def banner(self, title: str) -> None:
    bar = self._bar()
    self.say(f"\n{bar}")
    self.say(f"{self.br}#== {self.rt}{title}{self.rt}")
    self.say(bar)

  def rule(self, title: str) -> None:
    bar = self._bar()
    self.say(f"\n{bar}")
    self.say(f"{self.br}#== {self.rt}{title}{self.rt}")
    self.say(bar)

  def log(self, label: str, value: str, *, label_color: str = "bg", value_color: str = "bc", suffix: str = " ...") -> None:
    lc = getattr(self, label_color)
    vc = getattr(self, value_color)
    padded = f"{title_label(label):<{VLABEL_WIDTH}}"
    self.say(
      f"{self.ts()} - {lc}{padded}{self.rt}{self.bg}:{self.rt} "
      f"{vc}{value}{self.rt}{self.by}{suffix}{self.rt}"
    )

  def log_plain(self, label: str, value: str) -> None:
    self.log(label, value)

  def log_warn(self, label: str, value: str) -> None:
    self.log(label, value, label_color="by", value_color="bc")

  def log_ok(self, label: str, value: str) -> None:
    self.log(label, value, label_color="bg", value_color="bc")

  def log_fail(self, label: str, value: str) -> None:
    self.log(label, value, label_color="rr", value_color="bc")


_shared_term: Term | None = None


def shared_term() -> Term:
  global _shared_term
  if _shared_term is None:
    _shared_term = Term()
  return _shared_term


def verbose_kv(key: str, value: object, *, width: int = 14) -> None:
  """Colored key/value line for verbose blocks (green label, cyan value)."""
  t = shared_term()
  padded = f"{key:<{width}}"
  t.say(f"{t.bg}{padded}{t.rt}{t.bg}:{t.rt} {t.bc}{value}{t.rt}")


def verbose_section(title: str) -> None:
  """Colored #== section banner matching bash show_banner/rule style."""
  shared_term().rule(title)


def verbose_creator_section(creator: str, index: int, total: int) -> None:
  """Colored per-creator section header."""
  t = shared_term()
  t.rule(f"{t.by}@{creator}{t.rt} {t.bc}({index}/{total}){t.rt}")


def verbose_dry_run_header(label: str = "DRY_RUN=1") -> None:
  """Colored dry-run section banner."""
  t = shared_term()
  t.rule(f"{t.by}Dry Run{t.rt} {t.bc}({label}){t.rt}")


def verbose_config_header() -> None:
  """Colored banner before PROJECT_DIR / DATE_MODE key block."""
  t = shared_term()
  t.rule(f"{t.by}Fetch Context{t.rt}")


def verbose_summary_header() -> None:
  """Colored summary section banner."""
  t = shared_term()
  t.rule(f"{t.by}Summary{t.rt}")


def verbose_detail(msg: str, *, indent: int = 2) -> None:
  """Indented detail line (cyan)."""
  t = shared_term()
  t.say(f"{' ' * indent}{t.bc}{msg}{t.rt}")


def verbose_info(msg: str, *, indent: int = 0) -> None:
  """General info line (cyan value text)."""
  t = shared_term()
  pad = " " * indent
  t.say(f"{pad}{t.bc}{msg}{t.rt}")


def verbose_skip(detail: str) -> None:
  """Skipped day line (yellow SKIP, cyan detail)."""
  t = shared_term()
  t.say(f"    {t.by}SKIP{t.rt} {t.bc}{detail}{t.rt}")


def verbose_action(msg: str) -> None:
  """Action arrow line (cyan arrow, bold message)."""
  t = shared_term()
  t.say(f"  {t.bc}->{t.rt} {t.b}{msg}{t.rt}")


def verbose_page(page: int, batch: int, total: int) -> None:
  """Pagination progress (yellow page, green batch, cyan total)."""
  t = shared_term()
  t.say(
    f"  {t.by}page {page}{t.rt}{t.bg}:{t.rt} "
    f"{t.bg}+{batch} raw{t.rt}, {t.bc}kept {total} total{t.rt}"
  )


def verbose_saved(count: int, day: object, filename: str) -> None:
  """Saved day file line (green Saved, cyan path)."""
  t = shared_term()
  t.say(f"    {t.bg}Saved {count} tweets{t.rt} {t.bc}for {day} -> {filename}{t.rt}")


def verbose_warn_line(msg: str, *, indent: int = 4) -> None:
  """Warning detail line (yellow)."""
  t = shared_term()
  t.say(f"{' ' * indent}{t.by}{msg}{t.rt}")


def verbose_info_tag(msg: str) -> None:
  """[INFO] line: red brackets, blue tag, cyan message."""
  t = shared_term()
  t.say(f"{t.br}[{t.rt}{t.bb}INFO{t.rt}{t.br}]{t.rt} {t.bc}{msg}{t.rt}")


def verbose_ok_tag(msg: str) -> None:
  """[OK] line: red brackets, green tag, cyan message."""
  t = shared_term()
  t.say(f"{t.br}[{t.rt}{t.bg}OK{t.rt}{t.br}]{t.rt} {t.bc}{msg}{t.rt}")


def verbose_fetch_window(
  fetched_days: list,
  mode: str,
  *,
  days_back: int,
  width: int = 14,
) -> None:
  """Print active fetch window (MONTH/RANGE/WEEK or DAYS_BACK fallback)."""
  verbose_kv("DATE_MODE", mode, width=width)
  verbose_kv("DAY_COUNT", len(fetched_days), width=width)
  if fetched_days:
    verbose_kv("DATE_FROM", fetched_days[0], width=width)
    verbose_kv("DATE_TO", fetched_days[-1], width=width)
  if mode.startswith("days-"):
    verbose_kv("DAYS_BACK", days_back, width=width)
