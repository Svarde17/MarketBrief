from dataclasses import asdict
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.deps import get_current_user
from app.models.company import Company, CompanyAlias, CompanyListing
from app.schemas.company import (
    HistoryResponse,
    PricePointResponse,
    ResolutionResponse,
    ResolvedListingResponse,
)
from app.services.analytics import get_listing_history
from app.services.resolver import resolve_company
from app.services.symbol_search import YahooSymbolSearchProvider

router = APIRouter(
    prefix="/companies",
    tags=["companies"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/suggest", response_model=list[ResolvedListingResponse])
def suggest_companies(
    q: str = Query(default="", max_length=100),
    db: Session = Depends(get_db),
) -> list[ResolvedListingResponse]:
    cleaned = q.strip()
    if not cleaned:
        return []

    pattern = f"%{cleaned}%"
    listings = list(
        db.scalars(
            select(CompanyListing)
            .join(Company)
            .outerjoin(CompanyAlias, CompanyAlias.company_id == Company.id)
            .options(joinedload(CompanyListing.company))
            .where(
                CompanyListing.ticker.ilike(pattern)
                | Company.name.ilike(pattern)
                | CompanyAlias.alias.ilike(pattern)
            )
            .distinct()
            .limit(8)
        )
    )

    return [
        ResolvedListingResponse(
            company_id=lst.company.id,
            listing_id=lst.id,
            name=lst.company.name,
            description=lst.company.description,
            exchange=lst.exchange,
            ticker=lst.ticker,
            provider_symbol=lst.provider_symbol,
            currency=lst.currency,
            has_local_history=lst.company.has_local_history,
            source="local",
        )
        for lst in listings
    ]


@router.get("/resolve", response_model=ResolutionResponse)
def resolve_company_endpoint(
    q: str = Query(min_length=1, max_length=100),
    db: Session = Depends(get_db),
) -> ResolutionResponse:
    result = resolve_company(
        db=db,
        query=q,
        search_provider=YahooSymbolSearchProvider(),
    )
    return ResolutionResponse(
        status=result.status,
        query=result.query,
        message=result.message,
        match=ResolvedListingResponse(**asdict(result.match))
        if result.match
        else None,
        candidates=[
            ResolvedListingResponse(**asdict(c)) for c in result.candidates
        ],
    )


@router.get("/{listing_id}/history", response_model=HistoryResponse)
def get_company_history(
    listing_id: uuid.UUID,
    days: int = Query(default=30, ge=7, le=365),
    db: Session = Depends(get_db),
) -> HistoryResponse:
    history = get_listing_history(db=db, listing_id=listing_id, days=days)
    if history is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Listing not found.",
        )

    return HistoryResponse(
        listing_id=history.listing_id,
        exchange=history.exchange,
        ticker=history.ticker,
        currency=history.currency,
        has_local_history=history.has_local_history,
        days_requested=history.days_requested,
        start_date=history.start_date.isoformat() if history.start_date else None,
        end_date=history.end_date.isoformat() if history.end_date else None,
        return_pct=float(history.return_pct) if history.return_pct is not None else None,
        period_high=float(history.period_high) if history.period_high is not None else None,
        period_low=float(history.period_low) if history.period_low is not None else None,
        latest_close=float(history.latest_close) if history.latest_close is not None else None,
        points=[
            PricePointResponse(
                date=p.date.isoformat(),
                open=float(p.open),
                high=float(p.high),
                low=float(p.low),
                close=float(p.close),
                volume=p.volume,
            )
            for p in history.points
        ],
    )
