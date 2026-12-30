"""Mileage prediction and service scheduling."""

import calendar
import math
from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class OdometerReading:
    on: date
    km: int


@dataclass(frozen=True)
class ServiceInterval:
    """A service is due after this many km or months, whichever comes first."""

    km: int
    months: int

    def __post_init__(self) -> None:
        if self.km <= 0 or self.months <= 0:
            raise ValueError("Service intervals must be positive")


@dataclass(frozen=True)
class ServiceDue:
    due_date: date
    due_km: int
    reason: str  # "time" or "mileage"

    def is_overdue(self, today: date, current_km: int) -> bool:
        return today > self.due_date or current_km >= self.due_km


class MileagePredictor:
    """Estimates future mileage from the average between first and last readings."""

    def __init__(self, readings: list[OdometerReading]) -> None:
        self._readings = sorted(readings, key=lambda r: (r.on, r.km))
        if any(b.km < a.km for a, b in zip(self._readings, self._readings[1:])):
            raise ValueError("Odometer readings cannot go down over time")

    @property
    def km_per_day(self) -> float | None:
        """Average daily distance, or None when there is too little data."""
        if len(self._readings) < 2:
            return None
        first, last = self._readings[0], self._readings[-1]
        days = (last.on - first.on).days
        return (last.km - first.km) / days if days else None

    def date_reaching(self, target_km: int) -> date | None:
        """Predict when target_km is reached, or None if it can't be predicted."""
        rate = self.km_per_day
        if not rate:
            return None
        last = self._readings[-1]
        try:
            return last.on + timedelta(days=math.ceil((target_km - last.km) / rate))
        except OverflowError:
            return None


class ServiceScheduler:
    def __init__(self, interval: ServiceInterval) -> None:
        self.interval = interval

    def next_service(
        self,
        last_service: OdometerReading,
        predictor: MileagePredictor | None = None,
    ) -> ServiceDue:
        due_km = last_service.km + self.interval.km
        by_time = self._add_months(last_service.on, self.interval.months)
        by_mileage = predictor.date_reaching(due_km) if predictor else None
        if by_mileage and by_mileage < by_time:
            return ServiceDue(by_mileage, due_km, "mileage")
        return ServiceDue(by_time, due_km, "time")

    @staticmethod
    def _add_months(start: date, months: int) -> date:
        years, month_index = divmod(start.month - 1 + months, 12)
        year, month = start.year + years, month_index + 1
        # 31 Aug + 6 months becomes the last day of February.
        return date(year, month, min(start.day, calendar.monthrange(year, month)[1]))
