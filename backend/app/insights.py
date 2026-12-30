"""Turns stored records into health scores, due dates and spending, using autocare-utils."""

from datetime import date
from decimal import Decimal

from autocare_utils import (
    CostAnalyzer, Expense, ExpiryChecker, FillUp, FuelEconomyCalculator, HealthScoreCalculator,
    MileagePredictor, OdometerReading, ServiceInterval, ServiceScheduler, VehicleDocument,
)

from .repository import recalls, records

ODOMETER_KINDS = ("services", "mileage", "fuel")


def _reading(record: dict) -> OdometerReading:
    return OdometerReading(date.fromisoformat(record["on"]), int(record["km"]))


def load(vehicle_id: str) -> dict[str, list[dict]]:
    return {kind: repo.find("vehicle_id", vehicle_id) for kind, repo in records.items()}


def check_odometer(vehicle_id: str, new: dict, ignore_id: str | None = None) -> None:
    """Raise ValueError if a reading contradicts the vehicle's other records."""
    existing = [
        _reading(r)
        for kind in ODOMETER_KINDS
        for r in records[kind].find("vehicle_id", vehicle_id)
        if r["id"] != ignore_id
    ]
    MileagePredictor([*existing, _reading(new)])


def recall_matches(recall: dict, vehicle: dict) -> bool:
    return (
        recall["make"].casefold() == vehicle["make"].casefold()
        and recall["model"].casefold() == vehicle["model"].casefold()
        and recall["year_from"] <= vehicle["year"] <= recall["year_to"]
    )


def open_recalls(vehicle: dict, every_recall: list[dict]) -> list[dict]:
    fixed = vehicle.get("recalls_fixed", [])
    return [r for r in every_recall if r["id"] not in fixed and recall_matches(r, vehicle)]


def next_service(vehicle: dict, data: dict) -> dict | None:
    """The next service, or None until one service has been recorded."""
    if not data["services"]:
        return None
    readings = [_reading(r) for kind in ODOMETER_KINDS for r in data[kind]]
    last = max((_reading(s) for s in data["services"]), key=lambda r: (r.on, r.km))
    interval = ServiceInterval(int(vehicle["service_km"]), int(vehicle["service_months"]))
    due = ServiceScheduler(interval).next_service(last, MileagePredictor(readings))
    return {
        "date": due.due_date.isoformat(),
        "km": due.due_km,
        "reason": due.reason,
        "overdue": due.is_overdue(date.today(), max(r.km for r in readings)),
    }


def expenses(data: dict) -> list[Expense]:
    """All spending: fuel and service costs plus the other expenses."""
    rows = [(r["on"], "Fuel", r["cost"]) for r in data["fuel"]]
    rows += [(r["on"], "Services", r["cost"]) for r in data["services"]]
    rows += [
        (r["on"], r["category"], r["amount"])
        for r in data["expenses"] if r.get("status") != "processing"
    ]
    return [Expense(date.fromisoformat(on), cat, Decimal(cost)) for on, cat, cost in rows]


def summarise(vehicle: dict, data: dict, every_recall: list[dict]) -> dict:
    """The vehicle plus everything worked out from its records."""
    today = date.today()
    checker = ExpiryChecker(
        [VehicleDocument(d["name"], date.fromisoformat(d["expires"])) for d in data["documents"]]
    )
    expired = checker.expired(today)
    service = next_service(vehicle, data)
    recall_list = open_recalls(vehicle, every_recall)
    health = HealthScoreCalculator().calculate(
        overdue_services=int(bool(service and service["overdue"])),
        expired_documents=len(expired),
        open_recalls=len(recall_list),
    )
    kms = [int(r["km"]) for kind in ODOMETER_KINDS for r in data[kind]]
    km_driven = max(kms) - min(kms) if kms else 0
    cost_per_km = CostAnalyzer(expenses(data)).cost_per_km(km_driven)

    economy = None
    if vehicle["fuel"] != "electric":
        fuel = "diesel" if vehicle["fuel"] == "diesel" else "petrol"
        fills = [FillUp(int(f["km"]), float(f["litres"])) for f in data["fuel"]]
        calculator = FuelEconomyCalculator(fills, fuel)
        economy = {"km_per_litre": calculator.km_per_litre, "co2_kg": calculator.co2_kg}

    return {
        **vehicle,
        "km": max(kms) if kms else None,
        "health": {"score": health.score, "reasons": health.reasons},
        "next_service": service,
        "expired": [d.name for d in expired],
        "expiring": [
            {"name": d.name, "expires": d.expires.isoformat(), "days": (d.expires - today).days}
            for d in checker.expiring_within(30, today)
        ],
        "recalls": recall_list,
        "cost_per_km": cost_per_km,
        "economy": economy,
    }


def summary(vehicle: dict) -> dict:
    return summarise(vehicle, load(vehicle["id"]), recalls.all())
