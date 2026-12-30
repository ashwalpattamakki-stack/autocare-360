"""Document expiry checks and the vehicle health score."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class VehicleDocument:
    name: str  # e.g. "NCT", "Insurance", "Motor tax"
    expires: date


class ExpiryChecker:
    def __init__(self, documents: list[VehicleDocument]) -> None:
        self._documents = sorted(documents, key=lambda d: d.expires)

    def expired(self, today: date) -> list[VehicleDocument]:
        """A document is still valid on its expiry date."""
        return [d for d in self._documents if d.expires < today]

    def expiring_within(self, days: int, today: date) -> list[VehicleDocument]:
        return [d for d in self._documents if 0 <= (d.expires - today).days <= days]


@dataclass(frozen=True)
class HealthScore:
    score: int
    reasons: tuple[str, ...]


class HealthScoreCalculator:
    """Scores a vehicle from 0 to 100 and explains each deduction.

    The weights are design choices, not an industry standard. Override them
    through the constructor.
    """

    def __init__(
        self,
        overdue_service: int = 25,
        expired_document: int = 20,
        open_recall: int = 30,
    ) -> None:
        self._penalties = (
            ("overdue service", overdue_service),
            ("expired document", expired_document),
            ("open recall", open_recall),
        )

    def calculate(
        self, overdue_services: int = 0, expired_documents: int = 0, open_recalls: int = 0
    ) -> HealthScore:
        counts = (overdue_services, expired_documents, open_recalls)
        if any(c < 0 for c in counts):
            raise ValueError("Counts cannot be negative")
        score, reasons = 100, []
        for count, (label, penalty) in zip(counts, self._penalties):
            if count:
                score -= count * penalty
                reasons.append(f"{count} x {label} (-{count * penalty})")
        return HealthScore(max(score, 0), tuple(reasons))
