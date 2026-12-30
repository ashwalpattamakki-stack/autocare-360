"""Sample data for mock mode. Never loaded when APP_MODE=aws."""

from datetime import date, timedelta
from decimal import Decimal

from . import jobs
from .auth import create_user
from .repository import garages, recalls, records, users, vehicles

PASSWORD = "autocare-demo"


def _ago(days: int) -> str:
    return (date.today() - timedelta(days=days)).isoformat()


def load() -> None:
    if users.all():
        return
    owner = create_user("Demo Owner", "owner@example.com", PASSWORD, "owner")
    garage = create_user("Hillside Motors", "garage@example.com", PASSWORD, "garage")
    create_user("Demo Admin", "admin@example.com", PASSWORD, "admin")
    garages.update(garage["id"], {
        "approved": True, "address": "1 Sample Street, Dublin", "services": "Servicing, brakes, tyres",
    })
    create_user("New Garage", "newgarage@example.com", PASSWORD, "garage")

    base = {"owner_id": owner["id"], "recalls_fixed": [], "service_km": 15000, "service_months": 12}
    corolla = vehicles.create({
        **base, "reg": "191-D-12345", "vin": "SB1ZZZ1JZXW000001", "make": "Toyota",
        "model": "Corolla", "year": 2019, "fuel": "petrol",
    })["id"]
    golf = vehicles.create({
        **base, "reg": "171-D-54321", "vin": "", "make": "Volkswagen", "model": "Golf",
        "year": 2017, "fuel": "diesel",
    })["id"]

    def add(kind: str, vehicle_id: str, **values) -> None:
        records[kind].create({"vehicle_id": vehicle_id, **values})

    add("services", corolla, on=_ago(200), km=61000, type="Full service", garage="Hillside Motors",
        cost=Decimal("240"), checklist=["Oil", "Filters", "Brakes"], notes="")
    for days, km, litres, cost in (
        (150, 63000, "41", "72.10"), (110, 63620, "39.5", "69.80"),
        (70, 64260, "40.2", "70.90"), (30, 64900, "41.1", "73.50"),
    ):
        add("fuel", corolla, on=_ago(days), km=km, litres=Decimal(litres), cost=Decimal(cost))
    add("mileage", corolla, on=_ago(3), km=65300)
    add("expenses", corolla, on=_ago(120), category="Insurance", amount=Decimal("520"), notes="", status="done")
    add("expenses", corolla, on=_ago(45), category="Tyres", amount=Decimal("180"), notes="Two front tyres", status="done")
    add("documents", corolla, name="NCT", expires=_ago(-12))
    add("documents", corolla, name="Insurance", expires=_ago(-245))
    add("services", golf, on=_ago(420), km=118000, type="Oil change", garage="", cost=Decimal("110"),
        checklist=["Oil"], notes="")
    add("documents", golf, name="Motor tax", expires=_ago(5))
    recalls.create({
        "make": "Volkswagen", "model": "Golf", "year_from": 2016, "year_to": 2018,
        "issue": "Demo recall, not a real one",
    })
    jobs.reminders_handler()
