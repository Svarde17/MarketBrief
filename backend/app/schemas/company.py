from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.services.resolver import ResolutionStatus


class ResolvedListingResponse(BaseModel):
    company_id: uuid.UUID | None = None
    listing_id: uuid.UUID | None = None
    name: str
    description: str
    exchange: str
    ticker: str
    provider_symbol: str
    currency: str
    has_local_history: bool
    source: Literal["local", "external"] = "local"

    model_config = ConfigDict(from_attributes=True)


class ResolutionResponse(BaseModel):
    status: ResolutionStatus
    query: str
    message: str
    match: ResolvedListingResponse | None = None
    candidates: list[ResolvedListingResponse] = Field(default_factory=list)


class PricePointResponse(BaseModel):
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: int


class HistoryResponse(BaseModel):
    listing_id: uuid.UUID
    exchange: str
    ticker: str
    currency: str
    has_local_history: bool
    days_requested: int
    start_date: str | None = None
    end_date: str | None = None
    return_pct: float | None = None
    period_high: float | None = None
    period_low: float | None = None
    latest_close: float | None = None
    points: list[PricePointResponse] = Field(default_factory=list)


class QuoteResponse(BaseModel):
    provider_symbol: str
    status: Literal["ok", "rate_limited", "unavailable"]
    price: float | None = None
    currency: str | None = None
    as_of: str | None = None
    source: str
    is_delayed: bool = False
    is_stale: bool = False
    cache_hit: bool = False
    message: str | None = None
