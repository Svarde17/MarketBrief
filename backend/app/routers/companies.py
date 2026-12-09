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
    QuoteResponse,
    ResolutionResponse,
    ResolvedListingResponse,
)
from app.services.analytics import get_listing_history
from app.services.quote_cache import QuoteCacheService
from app.services.quotes import YahooQuoteProvider
from app.services.resolver import resolve_company
from app.services.symbol_search import YahooSymbolSearchProvider

_quote_cache_service = QuoteCacheService(provider=YahooQuoteProvider())


def get_quote_service() -> QuoteCacheService:
    return _quote_cache_service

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


@router.get("/quote", response_model=QuoteResponse)
def get_company_quote(
    listing_id: uuid.UUID | None = None,
    provider_symbol: str | None = Query(default=None, max_length=64),
    db: Session = Depends(get_db),
    quote_service: QuoteCacheService = Depends(get_quote_service),
) -> QuoteResponse:
    symbol = provider_symbol.strip() if provider_symbol else ""
    if listing_id is not None:
        listing = db.scalar(
            select(CompanyListing).where(CompanyListing.id == listing_id)
        )
        if listing is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Listing not found.",
            )
        symbol = listing.provider_symbol
    elif not symbol:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide listing_id or provider_symbol.",
        )

    quote = quote_service.get_quote(symbol, listing_id=listing_id)
    return QuoteResponse(
        provider_symbol=quote.provider_symbol,
        status=quote.status,
        price=quote.price,
        currency=quote.currency,
        as_of=quote.as_of.isoformat() if quote.as_of else None,
        source=quote.source,
        is_delayed=quote.is_delayed,
        is_stale=quote.is_stale,
        cache_hit=quote.cache_hit,
        message=quote.message,
    )
