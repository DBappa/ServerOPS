"""Investigation input parsing and validation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date as date_cls
from datetime import datetime, time
from typing import Optional


@dataclass
class InvestigationInput:
    """User-supplied investigation window and optional narrowing keys."""

    start_time: datetime
    end_time: datetime
    date: Optional[str] = None
    case_id: Optional[str] = None
    process_id: Optional[str] = None
    correlation_id: Optional[str] = None

    def __post_init__(self) -> None:
        """Validate the investigation window."""
        if self.start_time >= self.end_time:
            raise ValueError("start time must be before end time")


def _parse_time(value: str) -> time:
    for fmt in ("%H:%M:%S.%f", "%H:%M:%S"):
        try:
            return datetime.strptime(value, fmt).time()
        except ValueError:
            pass
    raise ValueError("time must use HH:MM:SS or HH:MM:SS.ffffff")


def parse_investigation_input(
    start: str,
    end: str,
    date: Optional[str] = None,
    case_id: Optional[str] = None,
    process_id: Optional[str] = None,
    correlation_id: Optional[str] = None,
) -> InvestigationInput:
    """Build an InvestigationInput from CLI/API strings."""
    if not start or not end:
        raise ValueError("start and end are required")
    if date:
        window_date = datetime.strptime(date, "%Y-%m-%d").date()
    else:
        window_date = date_cls.today()
    start_dt = datetime.combine(window_date, _parse_time(start))
    end_dt = datetime.combine(window_date, _parse_time(end))
    return InvestigationInput(
        start_time=start_dt,
        end_time=end_dt,
        date=date,
        case_id=case_id,
        process_id=process_id,
        correlation_id=correlation_id,
    )
