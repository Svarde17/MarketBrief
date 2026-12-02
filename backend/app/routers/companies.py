from dataclasses import asdict

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.deps import get_current_user
from app.models.company import Company, CompanyAlias, CompanyListing
from app.schemas.company import ResolutionResponse, ResolvedListingResponse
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
