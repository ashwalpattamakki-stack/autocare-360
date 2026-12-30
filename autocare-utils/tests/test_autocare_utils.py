from datetime import date
from decimal import Decimal as D

import pytest

from autocare_utils import (
    CostAnalyzer, Expense, ExpiryChecker, FillUp, FuelEconomyCalculator,
    HealthScoreCalculator, InvoiceCalculator, InvoiceLine, MileagePredictor,
    OdometerReading, ServiceDue, ServiceInterval, ServiceScheduler,
    VehicleDocument, VinValidator,
)

US_VIN = "1HGCM82633A004352"
EU_VIN = "WVWZZZ1JZXW000001"  # valid format, no North American check digit


@pytest.mark.parametrize("vin", [US_VIN, "1M8GDM9AXKP042788"])
def test_check_digit_accepts_known_vins(vin):
    assert VinValidator(require_check_digit=True).is_valid(vin)


def test_european_vin_only_fails_in_strict_mode():
    assert VinValidator().is_valid(EU_VIN)
    assert not VinValidator(require_check_digit=True).is_valid(EU_VIN)


@pytest.mark.parametrize("vin", ["", US_VIN[:-1], US_VIN + "1", "I" + US_VIN[1:]])
def test_bad_format_is_rejected(vin):
    assert not VinValidator().is_valid(vin)
    with pytest.raises(ValueError):
        VinValidator().decode(vin)


def test_decode_normalises_and_identifies():
    info = VinValidator().decode(" wvwzzz-1jzxw000001 ")
    assert (info.vin, info.region, info.manufacturer) == (EU_VIN, "Europe", "Volkswagen")
    assert not info.check_digit_matches


def test_mileage_prediction():
    p = MileagePredictor([
        OdometerReading(date(2027, 1, 11), 10500),
        OdometerReading(date(2027, 1, 1), 10000),
    ])
    assert p.km_per_day == 50
    assert p.date_reaching(11000) == date(2027, 1, 21)


def test_mileage_needs_enough_consistent_data():
    one = OdometerReading(date(2027, 1, 1), 100)
    assert MileagePredictor([one]).date_reaching(200) is None
    parked = MileagePredictor([one, OdometerReading(date(2027, 2, 1), 100)])
    assert parked.date_reaching(200) is None
    with pytest.raises(ValueError):
        MileagePredictor([one, OdometerReading(date(2027, 2, 1), 50)])


def test_service_uses_whichever_comes_first():
    last = OdometerReading(date(2027, 1, 1), 10000)
    predictor = MileagePredictor([last, OdometerReading(date(2027, 1, 11), 11000)])
    due = ServiceScheduler(ServiceInterval(10000, 12)).next_service(last, predictor)
    assert due == ServiceDue(date(2027, 4, 11), 20000, "mileage")
    due = ServiceScheduler(ServiceInterval(10000, 1)).next_service(last, predictor)
    assert due == ServiceDue(date(2027, 2, 1), 20000, "time")


def test_service_month_end_and_overdue():
    last = OdometerReading(date(2026, 8, 31), 0)
    due = ServiceScheduler(ServiceInterval(10000, 6)).next_service(last)
    assert due.due_date == date(2027, 2, 28)
    assert not due.is_overdue(date(2027, 2, 28), 9999)
    assert due.is_overdue(date(2027, 3, 1), 0)
    assert due.is_overdue(date(2027, 1, 1), 10000)


def test_costs():
    c = CostAnalyzer([
        Expense(date(2027, 1, 5), "fuel", D("60.10")),
        Expense(date(2027, 1, 9), "tyres", D("200")),
        Expense(date(2027, 2, 1), "fuel", D("39.90")),
    ])
    assert c.total == D("300.00")
    assert c.by_category() == {"fuel": D("100.00"), "tyres": D("200.00")}
    assert c.by_month() == {"2027-01": D("260.10"), "2027-02": D("39.90")}
    assert c.cost_per_km(1000) == D("0.30")
    assert c.cost_per_km(0) is None


def test_fuel_ignores_first_fill():
    f = FuelEconomyCalculator([FillUp(1000, 45), FillUp(1600, 40)], "petrol")
    assert f.km_per_litre == 15
    assert f.co2_kg == 92.4
    assert FuelEconomyCalculator([FillUp(1000, 45)], "diesel").km_per_litre is None


def test_invoice_with_mixed_vat():
    invoice = InvoiceCalculator().calculate([
        InvoiceLine("Labour", D("2"), D("60"), D("10")),
        InvoiceLine("Brake pads", D("1"), D("45.50"), D("20")),
    ])
    assert (invoice.net, invoice.vat, invoice.total) == (D("165.50"), D("21.10"), D("186.60"))
    with pytest.raises(ValueError):
        InvoiceCalculator().calculate([])


def test_expiry_boundaries():
    today = date(2027, 1, 1)
    docs = [VehicleDocument("NCT", date(2027, 1, 15)), VehicleDocument("Tax", today),
            VehicleDocument("Insurance", date(2026, 12, 31))]
    checker = ExpiryChecker(docs)
    assert [d.name for d in checker.expired(today)] == ["Insurance"]
    assert [d.name for d in checker.expiring_within(14, today)] == ["Tax", "NCT"]


def test_health_score():
    calc = HealthScoreCalculator()
    assert calc.calculate().score == 100
    result = calc.calculate(overdue_services=1, expired_documents=1)
    assert result.score == 55
    assert len(result.reasons) == 2
    assert calc.calculate(open_recalls=9).score == 0
