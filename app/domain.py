from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]


class Quote(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    supplier: str = Field(min_length=1, max_length=80)
    unit_price_inr: Money
    freight_inr: Money
    delivery_days: int = Field(ge=0, le=365)
    terms: str = Field(min_length=1, max_length=1600)


class Comparison(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    item: str = Field(min_length=1, max_length=120)
    quantity: int = Field(ge=1, le=100000)
    deadline_days: int = Field(ge=0, le=365)
    quotes: list[Quote] = Field(min_length=2, max_length=4)

    @model_validator(mode="after")
    def distinct_suppliers(self):
        names = {q.supplier.casefold() for q in self.quotes}
        if len(names) != len(self.quotes):
            raise ValueError("Each supplier must have a distinct name.")
        return self


class Offer(BaseModel):
    supplier: str
    total_inr: Decimal
    meets_deadline: bool


class Report(BaseModel):
    offers: list[Offer]
    lowest_on_time: list[str]
    supplier_reviews: dict[str, str]
    buyer_brief: str


def rank(request: Comparison) -> list[Offer]:
    offers = [
        Offer(supplier=q.supplier,
              total_inr=q.unit_price_inr * request.quantity + q.freight_inr,
              meets_deadline=q.delivery_days <= request.deadline_days)
        for q in request.quotes
    ]
    return sorted(offers, key=lambda x: (not x.meets_deadline, x.total_inr, x.supplier.casefold()))
