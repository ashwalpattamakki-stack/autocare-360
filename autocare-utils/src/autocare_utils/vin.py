"""VIN validation and basic decoding."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class VinInfo:
    vin: str
    region: str
    manufacturer: str | None
    # True/False is only meaningful for markets that use the check digit.
    check_digit_matches: bool


class VinValidator:
    """Checks a VIN's format and, optionally, its check digit.

    The check digit is mandatory in North America but not in Europe, where
    many valid VINs fail it. It is therefore only enforced when
    ``require_check_digit`` is True.
    """

    # 17 characters; I, O and Q are never used because they look like 1 and 0.
    _FORMAT = re.compile(r"[A-HJ-NPR-Z0-9]{17}")
    _WEIGHTS = (8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2)
    _VALUES = {
        **{str(n): n for n in range(10)},
        **dict(zip("ABCDEFGH", range(1, 9))),
        **dict(zip("JKLMN", range(1, 6))),
        "P": 7, "R": 9,
        **dict(zip("STUVWXYZ", range(2, 10))),
    }
    _REGIONS = (
        ("ABC", "Africa"),
        ("JKLMNPR", "Asia"),
        ("STUVWXYZ", "Europe"),
        ("12345", "North America"),
        ("6", "Oceania"),
        ("89", "South America"),
    )
    # A small sample; pass extra_manufacturers to extend it.
    _MANUFACTURERS = {
        "1HG": "Honda", "JTD": "Toyota", "KMH": "Hyundai", "SB1": "Toyota",
        "TMB": "Skoda", "VF1": "Renault", "VF3": "Peugeot", "VSS": "SEAT",
        "WAU": "Audi", "WBA": "BMW", "WDB": "Mercedes-Benz", "WF0": "Ford",
        "WVW": "Volkswagen", "YV1": "Volvo", "ZFA": "Fiat",
    }

    def __init__(
        self,
        require_check_digit: bool = False,
        extra_manufacturers: dict[str, str] | None = None,
    ) -> None:
        self.require_check_digit = require_check_digit
        self._manufacturers = {**self._MANUFACTURERS, **(extra_manufacturers or {})}

    @staticmethod
    def normalise(vin: str) -> str:
        return re.sub(r"[\s-]", "", vin).upper()

    def is_valid(self, vin: str) -> bool:
        vin = self.normalise(vin)
        if not self._FORMAT.fullmatch(vin):
            return False
        return not self.require_check_digit or self._check_digit_matches(vin)

    def decode(self, vin: str) -> VinInfo:
        """Return what the VIN reveals, or raise ValueError if it is invalid."""
        if not self.is_valid(vin):
            raise ValueError("Invalid VIN")
        vin = self.normalise(vin)
        region = next((name for chars, name in self._REGIONS if vin[0] in chars), "Unknown")
        return VinInfo(
            vin=vin,
            region=region,
            manufacturer=self._manufacturers.get(vin[:3]),
            check_digit_matches=self._check_digit_matches(vin),
        )

    def _check_digit_matches(self, vin: str) -> bool:
        remainder = sum(self._VALUES[c] * w for c, w in zip(vin, self._WEIGHTS)) % 11
        return vin[8] == ("X" if remainder == 10 else str(remainder))
