# autocare-utils

Domain logic for vehicle ownership apps, with no runtime dependencies.

| Class | What it does |
|---|---|
| `VinValidator` | Checks VIN format, optionally enforces the North American check digit, decodes region and maker |
| `MileagePredictor` | Estimates when a car reaches a given mileage |
| `ServiceScheduler` | Finds the next service by time or mileage, whichever comes first |
| `CostAnalyzer` | Totals by month and category, cost per km |
| `FuelEconomyCalculator` | km per litre and approximate CO2 |
| `InvoiceCalculator` | Net, VAT and total, with a VAT rate per line |
| `ExpiryChecker` | Expired and soon-to-expire documents |
| `HealthScoreCalculator` | 0-100 score with the reasons for each deduction |

## Example

```python
from datetime import date
from autocare_utils import OdometerReading, ServiceInterval, ServiceScheduler

scheduler = ServiceScheduler(ServiceInterval(km=15000, months=12))
due = scheduler.next_service(OdometerReading(date(2027, 1, 10), 42000))
print(due.due_date, due.due_km)  # 2028-01-10 57000
```

## Development

Requires Python 3.11 or later.

```bash
pip install -e ".[dev]"
pytest
```

## Publish

Choose a package name that is free on PyPI, set it in `pyproject.toml`, then:

```bash
python -m build
twine upload dist/*
```

## Limits

- Maker names cover a small sample; pass `extra_manufacturers` to add more.
- VAT rates are supplied by the caller. Check the current rates for parts and labour.
- Health score weights are design choices and can be changed in the constructor.
