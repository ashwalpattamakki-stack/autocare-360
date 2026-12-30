"""Request bodies. Pydantic rejects bad input before any route code runs."""

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from autocare_utils import VinValidator
from pydantic import (
    BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator, model_validator,
)

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]
Km = Annotated[int, Field(ge=0, le=2_000_000)]
Money = Annotated[Decimal, Field(ge=0, le=1_000_000, decimal_places=2)]
Time = Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]
Year = Annotated[int, Field(ge=1900, le=2100)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    def item(self) -> dict:
        """The body as values DynamoDB can store."""
        return _storable(self.model_dump())


def _storable(value):
    if isinstance(value, dict):
        return {k: _storable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_storable(v) for v in value]
    return value.isoformat() if isinstance(value, date) else value


class Login(Body):
    email: EmailStr
    password: Annotated[str, Field(max_length=200)]


class Signup(Body):
    name: Text
    email: EmailStr
    password: Annotated[str, Field(min_length=8)]
    role: Literal["owner", "garage"]  # admins are never created through the website

    @field_validator("password")
    @classmethod
    def fits_bcrypt(cls, value: str) -> str:
        if len(value.encode()) > 72:
            raise ValueError("Password is too long")
        return value


class Vehicle(Body):
    reg: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=15)]
    vin: str = ""
    make: Text
    model: Text
    year: Year
    fuel: Literal["petrol", "diesel", "hybrid", "electric"]
    service_km: Annotated[int, Field(ge=1000, le=100_000)] = 15_000
    service_months: Annotated[int, Field(ge=1, le=60)] = 12

    @field_validator("vin")
    @classmethod
    def valid_vin(cls, value: str) -> str:
        if not value.strip():
            return ""
        if not VinValidator().is_valid(value):
            raise ValueError("A VIN has 17 letters and digits, without I, O or Q")
        return VinValidator.normalise(value)


class Service(Body):
    on: date
    km: Km
    type: Text
    garage: Notes = ""
    cost: Money = Decimal(0)
    checklist: Annotated[list[Text], Field(max_length=20)] = []
    notes: Notes = ""


class Mileage(Body):
    on: date
    km: Km


class Fuel(Body):
    on: date
    km: Km
    litres: Annotated[Decimal, Field(gt=0, le=500, decimal_places=2)]
    cost: Money


class Expense(Body):
    on: date
    category: Literal["Insurance", "Tax", "Repairs", "Tyres", "Parking", "Tolls", "Other"]
    amount: Money
    notes: Notes = ""


class Document(Body):
    name: Text
    expires: date


class GarageProfile(Body):
    name: Text
    address: Notes = ""
    services: Notes = ""


class Booking(Body):
    vehicle_id: str
    garage_id: str
    on: date
    time: Time
    type: Text
    notes: Notes = ""


class BookingAction(Body):
    action: Literal["accept", "reject", "propose", "cancel"]
    on: date | None = None
    time: Time | None = None

    @model_validator(mode="after")
    def proposal_has_a_slot(self):
        if self.action == "propose" and not (self.on and self.time):
            raise ValueError("Choose a new date and time")
        return self


class JobLine(Body):
    description: Text
    quantity: Annotated[Decimal, Field(gt=0, le=1000, decimal_places=2)]
    unit_price: Money
    vat_rate: Annotated[Decimal, Field(ge=0, le=100, decimal_places=2)]


class Job(Body):
    km: Km | None = None
    work: Notes = ""
    lines: Annotated[list[JobLine], Field(max_length=50)] = []


class JobStatus(Body):
    status: Literal["In Progress", "Ready", "Collected"]


class Paid(Body):
    paid: bool


class Approval(Body):
    approved: bool


class Review(Body):
    rating: Annotated[int, Field(ge=1, le=5)]
    comment: Notes = ""


class Recall(Body):
    make: Text
    model: Text
    year_from: Year
    year_to: Year
    issue: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]

    @model_validator(mode="after")
    def years_in_order(self):
        if self.year_to < self.year_from:
            raise ValueError("The last year is before the first year")
        return self
