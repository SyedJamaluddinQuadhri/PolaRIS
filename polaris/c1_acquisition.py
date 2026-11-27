"""Necessary track and forcing conditions for an issue-time joint verification case."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from polaris.data import Mode, SourceTime, eligible
from polaris.quality import EXCLUDED_EVIDENCE_REASONS, freshness_reason


@dataclass(frozen=True)
class Fix:
    berg: str
    day: date
    observed: datetime | None
    published: datetime | None
    lon: float
    lat: float

    def __post_init__(self) -> None:
        if not self.berg or not (-180 <= self.lon <= 180 and -90 <= self.lat <= 90):
            raise ValueError("Invalid identifier or coordinates")
        for t in (self.observed, self.published):
            if t is not None and t.utcoffset() is None:
                raise ValueError("Timezone required")
        if self.observed is not None:
            if self.observed.astimezone(UTC).date() != self.day:
                raise ValueError("Observation time conflicts with reported UTC day")
            if self.published is not None and self.published < self.observed:
                raise ValueError("Publication precedes observation")


def track_reasons(fixes: list[Fix], berg: str, issue: datetime, lead: int) -> list[str]:
    """Require a unique available recent origin and a distinct, same-ID timed target."""
    if issue.utcoffset() is None or lead <= 0:
        raise ValueError("Require a timezone-aware issue and positive forecast lead")
    same = [f for f in fixes if f.berg == berg]
    origins = [f for f in same if f.observed is not None and
               eligible(SourceTime(f.observed, f.published, "observation"), issue, Mode.REALISTIC)]
    reasons = []
    if not origins:
        reasons.append("NO_RELEASE_VERIFIED_TIMED_ORIGIN")
    else:
        latest = max(f.observed for f in origins if f.observed is not None)
        if len({(f.lon, f.lat) for f in origins if f.observed == latest}) != 1:
            reasons.append("CONFLICTING_ORIGIN")
        reason = freshness_reason("iceberg", (issue - latest).total_seconds() / 3600)
        if reason in EXCLUDED_EVIDENCE_REASONS:
            reasons.append(str(reason))
    targets = {(f.lon, f.lat) for f in same if f.observed == issue + timedelta(hours=lead)}
    if not targets:
        reasons.append("NO_SAME_ID_TIMED_TARGET")
    elif len(targets) > 1:
        reasons.append("CONFLICTING_TARGET")
    return reasons


def forecast_clock_ok(cycle: datetime, available: datetime | None, valid: datetime,
                      issue: datetime, lead: int) -> bool:
    if any(t.utcoffset() is None for t in (cycle, valid, issue)) or (
            available is not None and available.utcoffset() is None):
        raise ValueError("Timezone required")
    return (lead > 0 and available is not None and cycle <= available <= issue
            and valid == issue + timedelta(hours=lead))


def current_evidence_ok(kind: str, cycle: datetime | None, available: datetime | None,
                        valid: datetime, issue: datetime, lead: int, sample: dict) -> bool:
    """Admit a decoded native east/north vector (m/s) only at a verified near-surface level."""
    from math import isfinite

    return (kind == "forecast" and cycle is not None and forecast_clock_ok(cycle, available, valid, issue, lead)
            and 0 <= sample["depth_m"] <= 1
            and all(sample.get(k) is not None and isfinite(sample[k]) for k in ("uo", "vo")))
