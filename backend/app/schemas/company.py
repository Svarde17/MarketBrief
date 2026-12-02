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
