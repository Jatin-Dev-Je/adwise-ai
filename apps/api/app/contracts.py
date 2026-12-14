from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .ingestion import ALIASES, KINDS

Money = Annotated[Decimal, Field(ge=0, le=1_000_000_000, decimal_places=2)]
Rate = Annotated[Decimal, Field(ge=0, le=1, decimal_places=4)]
Text = Annotated[str, Field(max_length=100)]


class Closed(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Profile(Closed):
    name: Annotated[str, Field(min_length=2, max_length=100)]
    industry: Text = ""
    website: Text = ""
    business_model: Text = ""
    country: Text = "India"
    currency: str = "INR"
    reporting_timezone: str = "Asia/Kolkata"
    platforms: list[Text] = Field(default_factory=list, max_length=12)
    objective: Literal["conversions", "revenue", "contribution"] = "conversions"

    @field_validator("currency")
    @classmethod
    def known_currency(cls, value):
        if value.upper() not in KINDS:
            raise ValueError("Unsupported currency code")
        return value.upper()

    @field_validator("reporting_timezone")
    @classmethod
    def timezone(cls, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Choose an IANA timezone, for example Asia/Kolkata") from exc
        return value


class Goals(Closed):
    target_cpa: Money | None = None
    target_roas: Annotated[Decimal, Field(gt=0, le=100, decimal_places=2)] | None = None
    maximum_cac: Money | None = None
    average_order_value: Money | None = None
    gross_margin: Rate | None = None
    customer_lifetime_value: Money | None = None
    maximum_return_rate: Rate | None = None
    monthly_budget: Money | None = None
    remaining_budget: Money | None = None
    minimum_conversions: Annotated[int, Field(ge=1, le=100_000)] = 15
    maximum_increase_pct: Annotated[int, Field(ge=0, le=100)] = 25
    requires_creative_approval: bool = False
    campaign_caps: dict[str, Money] = Field(default_factory=dict, max_length=100)
    channel_caps: dict[str, Money] = Field(default_factory=dict, max_length=10)
    blocked_campaigns: list[Text] = Field(default_factory=list, max_length=100)
    restrictions: Annotated[str, Field(max_length=1000)] = ""

    @model_validator(mode="after")
    def consistent_budget(self):
        if self.remaining_budget is not None and self.monthly_budget is not None and self.remaining_budget > self.monthly_budget:
            raise ValueError("Remaining budget cannot exceed monthly budget")
        return self


class WorkspaceInput(Closed):
    profile: Profile
    goals: Goals = Field(default_factory=Goals)


class ImportInput(Closed):
    mapping: dict[str, str] = Field(max_length=80)
    platform: Text = "other"
    currency: str | None = None
    date_format: Literal["iso", "dmy", "mdy"] = "iso"
    reporting_status: Literal["unverified", "settled", "pending"] = "unverified"
    conversion_event: Text = ""
    attribution_window: Text = ""

    @field_validator("mapping")
    @classmethod
    def maps_unique(cls, value):
        if set(value) - ALIASES.keys():
            raise ValueError("Unknown canonical field")
        used = [column for column in value.values() if column]
        if len(set(used)) != len(used):
            raise ValueError("A source column can only map to one field")
        return value


class SharedCeiling(Closed):
    name: Annotated[str,Field(min_length=1,max_length=65)]
    campaigns: list[str] = Field(min_length=1,max_length=80)
    limit: Money


class FixedPackage(Closed):
    key: Annotated[str,Field(min_length=1,max_length=60)]
    legs: dict[str,Money] = Field(min_length=1,max_length=20)
    exclusive_group: str | None = Field(None,max_length=60)

    @model_validator(mode="after")
    def positive(self):
        if any(value<=0 for value in self.legs.values()):
            raise ValueError("All fixed package legs require positive spend.")
        return self


class PortfolioRules(Closed):
    minimum_spend: dict[str,Money] = Field(default_factory=dict,max_length=80)
    shared_caps: list[SharedCeiling] = Field(default_factory=list,max_length=30)
    packages: list[FixedPackage] = Field(default_factory=list,max_length=24)
    minimum_roas: Annotated[Decimal,Field(gt=0,le=100)] | None = None
    maximum_cpa: Money | None = None

    @model_validator(mode="after")
    def identifiers(self):
        ids=[package.key for package in self.packages]
        names=[cap.name for cap in self.shared_caps]
        if len(set(ids))!=len(ids) or len(set(names))!=len(names):
            raise ValueError("Package keys and shared cap names must be unique.")
        return self


class PlanInput(Closed):
    budget: Money
    segment: str | None = Field(None, max_length=64)
    max_increase_pct: Annotated[int, Field(ge=0, le=100)] | None = None
    target_cpa: Money | None = None
    target_roas: Annotated[Decimal, Field(gt=0, le=100, decimal_places=2)] | None = None
    minimum_orders: Annotated[int, Field(ge=0, le=100_000)] = 0
    contribution_margin: Rate | None = None
    experiment_reserve: Money = Decimal(0)
    preset: Literal["conservative", "balanced", "growth", "custom"] = "balanced"
    portfolio: PortfolioRules | None = None


class SaveScenario(Closed):
    name: Annotated[str, Field(min_length=1, max_length=100)]
    plan: PlanInput


class ReviewInput(Closed):
    decision: Literal["approved", "rejected", "review", "implemented"]
    amount: Money | None = None
    reason: str = Field(default="",max_length=500)
    implemented_on: date | None = None
    external_conditions: str = Field(default="",max_length=500)

    @model_validator(mode="after")
    def require_implementation_date(self):
        if self.decision=="implemented" and not self.implemented_on:
            raise ValueError("Record the actual external implementation date.")
        if self.decision!="implemented" and self.implemented_on:
            raise ValueError("Only an externally implemented decision can include an implementation date.")
        return self


class CreativeCopy(Closed):
    name: Annotated[str, Field(min_length=1, max_length=150)]
    text: Annotated[str, Field(min_length=3, max_length=3000)]


class Question(Closed):
    question: Annotated[str, Field(min_length=3, max_length=500)]
    segment: str | None = Field(None, max_length=64)
    previous_run_id: str | None = Field(None, pattern=r"^[a-f0-9]{32}$")
