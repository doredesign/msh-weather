"""Add the reported depths on the Forest Service and Institute pages to the state log (plan 09).

Fetches each page in report_settings.REPORT_PAGES, reads its depth by fixed
patterns (reported_depth.py, never Claude), and merges what it read into
the log: one entry per source, sno-park and date, in date order. A repeat
with a different depth or phrase replaces the entry (the page was edited
without a new date). An entry the same page now shows was a SNOTEL station's
depth is removed. A page that fails to fetch or read is logged with the
text it saw and skipped; the others still count, and the run goes on.

    msh-reports --log state/reported_depths.json

The log must already exist (seeded as {"reports": []}); a missing or
unreadable log fails with exit 1 and writes nothing.
"""

import argparse
import datetime as dt
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from pipeline.json_shape import ShapeError, as_list, as_object, as_str, field, read_json
from pipeline.park_depth import Report, parse_report
from pipeline.report_settings import REPORT_PAGES, ReportField, ReportPage
from pipeline.reported_depth import Refusal, read_reported_depth
from pipeline.scrape import page_text
from pipeline.settings import PACIFIC
from pipeline.web import SourceError, fetch_bytes

log = logging.getLogger("reports")

type Fetch = Callable[[str], bytes]
type Clock = Callable[[], dt.datetime]
type EntryKey = tuple[str, str, dt.date]

UTC_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


@dataclass(frozen=True)
class LogEntry:
    report: Report
    seen_utc: str

    @property
    def key(self) -> EntryKey:
        return (self.report.source, self.report.park, self.report.date)


def _utc_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def read_log(path: Path) -> list[LogEntry]:
    where = str(path)
    entries = as_list(field(as_object(read_json(path), where), ReportField.REPORTS, where), where)
    return [_log_entry(entry, f"{where}[{index}]") for index, entry in enumerate(entries)]


def _log_entry(value: object, where: str) -> LogEntry:
    seen_utc = as_str(field(as_object(value, where), ReportField.SEEN_UTC, where), where)
    return LogEntry(parse_report(value, where), seen_utc)


def write_log(path: Path, entries: list[LogEntry]) -> None:
    reports = [
        {
            ReportField.SOURCE: entry.report.source,
            ReportField.PARK: entry.report.park,
            ReportField.DATE: entry.report.date.isoformat(),
            ReportField.DEPTH_IN: entry.report.depth_in,
            ReportField.PHRASE: entry.report.phrase,
            ReportField.URL: entry.report.url,
            ReportField.SEEN_UTC: entry.seen_utc,
        }
        for entry in entries
    ]
    text = json.dumps({ReportField.REPORTS: reports}, indent=2, ensure_ascii=False)
    _ = path.write_text(text + "\n", encoding="utf-8")


def read_page(page: ReportPage, fetch: Fetch, fetched_on: dt.date) -> Report | Refusal:
    try:
        body = fetch(page.url)
    except SourceError as error:
        return Refusal(page.url, f"could not fetch: {error}", "")
    return read_reported_depth(page, page_text(body.decode("utf-8", "replace")), fetched_on)


def merge(entries: list[LogEntry], reports: list[Report], seen_utc: str) -> list[LogEntry]:
    """The log with these reports added or replaced, in date order."""
    by_key = {entry.key: entry for entry in entries}
    for report in reports:
        entry = LogEntry(report, seen_utc)
        old = by_key.get(entry.key)
        if old is None:
            log.info("Added %s %s %s: %s in", *entry.key, report.depth_in)
        elif (old.report.depth_in, old.report.phrase) != (report.depth_in, report.phrase):
            log.warning(
                "Replaced %s %s %s: %s in (%r) is now %s in (%r); the page was edited",
                *entry.key,
                old.report.depth_in,
                old.report.phrase,
                report.depth_in,
                report.phrase,
            )
        else:
            log.info("Unchanged %s %s %s", *entry.key)
            continue
        by_key[entry.key] = entry
    return sorted(by_key.values(), key=lambda entry: (entry.report.date, entry.key))


def without_station_depths(entries: list[LogEntry], refusals: list[Refusal]) -> list[LogEntry]:
    """The log less each entry its own page shows was a SNOTEL station's depth."""
    misread = {(r.url, r.station_depth_on) for r in refusals if r.station_depth_on is not None}
    for entry in entries:
        if (entry.report.url, entry.report.date) in misread:
            log.warning(
                "Removed %s %s %s: %s in was a SNOTEL station's depth",
                *entry.key,
                entry.report.depth_in,
            )
    return [entry for entry in entries if (entry.report.url, entry.report.date) not in misread]


def main(argv: list[str] | None = None, clock: Clock = _utc_now, fetch: Fetch = fetch_bytes) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(prog="msh-reports", description=__doc__)
    _ = parser.add_argument("--log", type=Path, required=True, help="state/reported_depths.json")
    log_path = Path(str(parser.parse_args(argv).log))  # pyright: ignore[reportAny]
    try:
        entries = read_log(log_path)
    except (OSError, ShapeError) as error:
        log.error("Reading the reported depths log %s: %s", log_path, error)  # noqa: TRY400 (the error is the message)
        return 1
    now = clock().astimezone(dt.UTC)
    fetched_on = now.astimezone(PACIFIC).date()
    readings = [read_page(page, fetch, fetched_on) for page in REPORT_PAGES]
    refusals = [r for r in readings if isinstance(r, Refusal)]
    for refusal in refusals:
        log.warning("Skipped %s: %s. Text seen: %r", refusal.url, refusal.reason, refusal.window)
    reports = [r for r in readings if isinstance(r, Report)]
    kept = without_station_depths(entries, refusals)
    write_log(log_path, merge(kept, reports, now.strftime(UTC_FORMAT)))
    log.info(
        "Wrote %s: %d of %d pages read, %d skipped%s",
        log_path,
        len(reports),
        len(readings),
        len(readings) - len(reports),
        "; the run goes on" if len(reports) < len(readings) else "",
    )
    return 0
