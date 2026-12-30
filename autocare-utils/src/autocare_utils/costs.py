"""Running costs, fuel economy and invoice totals. Money is always Decimal."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

_CENT = Decimal("0.01")


def _money(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Expense:
    on: date
    category: str
    amount: Decimal

    def __post_init__(self) -> None:
        if self.amount < 0:
            raise ValueError("Expense amount cannot be negative")


class CostAnalyzer:
    def __init__(self, expenses: list[Expense]) -> None:
        self._expenses = list(expenses)

    @property
    def total(self) -> Decimal:
        return _money(sum((e.amount for e in self._expenses), Decimal(0)))

    def by_category(self) -> dict[str, Decimal]:
        return self._group(lambda e: e.category)

    def by_month(self) -> dict[str, Decimal]:
        """Totals keyed by month, such as '2027-01'."""
        return self._group(lambda e: e.on.strftime("%Y-%m"))

    def cost_per_km(self, km_driven: int) -> Decimal | None:
        return _money(self.total / km_driven) if km_driven > 0 else None

    def _group(self, key) -> dict[str, Decimal]:
        totals: dict[str, Decimal] = defaultdict(Decimal)
        for expense in self._expenses:
            totals[key(expense)] += expense.amount
        return {k: _money(v) for k, v in sorted(totals.items())}


@dataclass(frozen=True)
class FillUp:
    """A refuelling that filled the tank completely."""

    km: int
    litres: float


class FuelEconomyCalculator:
    # Approximate kg of CO2 released per litre burned.
    _CO2_PER_LITRE = {"petrol": 2.31, "diesel": 2.68}

    def __init__(self, fill_ups: list[FillUp], fuel: str) -> None:
        if fuel not in self._CO2_PER_LITRE:
            raise ValueError(f"Unsupported fuel: {fuel}")
        if any(f.litres <= 0 for f in fill_ups):
            raise ValueError("Litres must be positive")
        self._fill_ups = sorted(fill_ups, key=lambda f: f.km)
        self._fuel = fuel

    @property
    def _litres_used(self) -> float:
        # The first fill only sets the starting point: its fuel was burned earlier.
        return sum(f.litres for f in self._fill_ups[1:])

    @property
    def km_per_litre(self) -> float | None:
        if len(self._fill_ups) < 2:
            return None
        distance = self._fill_ups[-1].km - self._fill_ups[0].km
        return round(distance / self._litres_used, 2) if distance else None

    @property
    def co2_kg(self) -> float:
        return round(self._litres_used * self._CO2_PER_LITRE[self._fuel], 1)


@dataclass(frozen=True)
class InvoiceLine:
    """Parts or labour. unit_price excludes VAT; vat_rate is a percentage."""

    description: str
    quantity: Decimal
    unit_price: Decimal
    vat_rate: Decimal

    def __post_init__(self) -> None:
        if self.quantity <= 0 or self.unit_price < 0 or self.vat_rate < 0:
            raise ValueError("Invalid invoice line")

    @property
    def net(self) -> Decimal:
        return _money(self.quantity * self.unit_price)

    @property
    def vat(self) -> Decimal:
        return _money(self.net * self.vat_rate / 100)


@dataclass(frozen=True)
class Invoice:
    net: Decimal
    vat: Decimal

    @property
    def total(self) -> Decimal:
        return self.net + self.vat


class InvoiceCalculator:
    """Adds up lines that may each carry a different VAT rate."""

    def calculate(self, lines: list[InvoiceLine]) -> Invoice:
        if not lines:
            raise ValueError("An invoice needs at least one line")
        return Invoice(net=sum(l.net for l in lines), vat=sum(l.vat for l in lines))
