from dataclasses import dataclass, field
import difflib
from typing import Literal
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.company import Company, CompanyAlias, CompanyListing
from app.services.symbol_search import SymbolSearchProvider

ResolutionStatus = Literal[
    "resolved",
    "ambiguous_company",
    "ambiguous_exchange",
    "typo_suggestion",
    "not_found",
]

_FILLER_TOKENS = frozenset({"company", "co", "corp", "corporation", "inc", "ltd", "limited", "stock", "shares"})


@dataclass(frozen=True)
class ResolvedListing:
    company_id: uuid.UUID | None
    listing_id: uuid.UUID | None
    name: str
    description: str
    exchange: str
    ticker: str
    provider_symbol: str
    currency: str
    has_local_history: bool
    source: Literal["local", "external"] = "local"


@dataclass(frozen=True)
class ResolutionResult:
    status: ResolutionStatus
    query: str
    message: str
    match: ResolvedListing | None = None
    candidates: list[ResolvedListing] = field(default_factory=list)


def _to_resolved(company: Company, listing: CompanyListing) -> ResolvedListing:
    return ResolvedListing(
        company_id=company.id,
        listing_id=listing.id,
        name=company.name,
        description=company.description,
        exchange=listing.exchange,
        ticker=listing.ticker,
        provider_symbol=listing.provider_symbol,
        currency=listing.currency,
        has_local_history=company.has_local_history,
        source="local",
    )


def _pick_primary_or_clarify(
    query: str, company: Company
) -> ResolutionResult:
    listings = company.listings
    if len(listings) == 1:
        item = _to_resolved(company, listings[0])
        return ResolutionResult(
            status="resolved",
            query=query,
            message=f"Resolved to {item.name} ({item.exchange}:{item.ticker}).",
            match=item,
        )

    primary = [l for l in listings if l.is_primary]
    if len(primary) == 1:
        item = _to_resolved(company, primary[0])
        return ResolutionResult(
            status="resolved",
            query=query,
            message=f"Resolved to {item.name} ({item.exchange}:{item.ticker}).",
            match=item,
        )

    candidates = [_to_resolved(company, l) for l in listings]
    exchanges = ", ".join(c.exchange for c in candidates)
    return ResolutionResult(
        status="ambiguous_exchange",
        query=query,
        message=(
            f"{company.name} has multiple listings ({exchanges}). "
            "Which exchange do you want?"
        ),
        candidates=candidates,
    )


def _resolve_companies_list(
    query: str, companies: list[Company]
) -> ResolutionResult:
    if len(companies) == 1:
        return _pick_primary_or_clarify(query, companies[0])

    candidates: list[ResolvedListing] = []
    for comp in companies:
        primary = next((l for l in comp.listings if l.is_primary), comp.listings[0])
        candidates.append(_to_resolved(comp, primary))

    names = ", ".join(f"{c.name} ({c.ticker})" for c in candidates[:5])
    return ResolutionResult(
        status="ambiguous_company",
        query=query,
        message=f"Which company do you mean? {names}.",
        candidates=candidates,
    )


def _strip_filler_words(cleaned: str) -> str:
    tokens = [t for t in cleaned.split() if t.lower() not in _FILLER_TOKENS]
    return " ".join(tokens) if tokens else cleaned


def resolve_company(
    db: Session,
    query: str,
    search_provider: SymbolSearchProvider | None = None,
) -> ResolutionResult:
    """Resolve a user company name, alias, or ticker against the catalog."""
    cleaned = " ".join(query.strip().split())
    if not cleaned:
        return ResolutionResult(
            status="not_found",
            query=query,
            message="Please enter a company name or ticker symbol.",
        )

    # 1. Explicit EXCHANGE:TICKER syntax (e.g., "NYSE:SHOP")
    if ":" in cleaned:
        exch_part, tick_part = cleaned.split(":", 1)
        listing = db.scalar(
            select(CompanyListing)
            .options(selectinload(CompanyListing.company))
            .where(
                func.lower(CompanyListing.exchange) == exch_part.strip().lower(),
                func.lower(CompanyListing.ticker) == tick_part.strip().lower(),
            )
        )
        if listing is not None:
            item = _to_resolved(listing.company, listing)
            return ResolutionResult(
                status="resolved",
                query=cleaned,
                message=f"Resolved to {item.name} ({item.exchange}:{item.ticker}).",
                match=item,
            )

    lowered = cleaned.lower()

    # 2. Exact ticker match (case-insensitive)
    ticker_listings = list(
        db.scalars(
            select(CompanyListing)
            .options(selectinload(CompanyListing.company))
            .where(func.lower(CompanyListing.ticker) == lowered)
        )
    )
    if ticker_listings:
        if len(ticker_listings) == 1:
            item = _to_resolved(ticker_listings[0].company, ticker_listings[0])
            return ResolutionResult(
                status="resolved",
                query=cleaned,
                message=f"Resolved to {item.name} ({item.exchange}:{item.ticker}).",
                match=item,
            )
        distinct_companies = {l.company_id for l in ticker_listings}
        candidates = [_to_resolved(l.company, l) for l in ticker_listings]
        if len(distinct_companies) == 1:
            exchanges = ", ".join(c.exchange for c in candidates)
            return ResolutionResult(
                status="ambiguous_exchange",
                query=cleaned,
                message=(
                    f"Ticker {candidates[0].ticker} matches multiple exchanges "
                    f"({exchanges}). Which listing do you want?"
                ),
                candidates=candidates,
            )
        names = ", ".join(f"{c.name} ({c.exchange}:{c.ticker})" for c in candidates)
        return ResolutionResult(
            status="ambiguous_company",
            query=cleaned,
            message=f"Which company do you mean? {names}.",
            candidates=candidates,
        )

    # 3. Exact company name or alias match (case-insensitive)
    exact_companies = list(
        db.scalars(
            select(Company)
            .options(selectinload(Company.listings))
            .outerjoin(CompanyAlias)
            .where(
                (func.lower(Company.name) == lowered)
                | (func.lower(CompanyAlias.alias) == lowered)
            )
            .distinct()
        )
    )
    if exact_companies:
        return _resolve_companies_list(cleaned, exact_companies)

    # 4. Filler-stripped / partial match (e.g. "Tata company" -> "Tata")
    core_term = _strip_filler_words(cleaned).lower()
    partial_companies = list(
        db.scalars(
            select(Company)
            .options(selectinload(Company.listings))
            .outerjoin(CompanyAlias)
            .where(
                Company.name.ilike(f"%{core_term}%")
                | CompanyAlias.alias.ilike(f"%{core_term}%")
            )
            .distinct()
        )
    )
    if partial_companies:
        return _resolve_companies_list(cleaned, partial_companies)

    # 5. Fuzzy typo match against local catalog
    all_companies = list(
        db.scalars(
            select(Company).options(
                selectinload(Company.listings), selectinload(Company.aliases)
            )
        )
    )
    lookup_terms: dict[str, Company] = {}
    for comp in all_companies:
        lookup_terms[comp.name.lower()] = comp
        for alias in comp.aliases:
            lookup_terms[alias.alias.lower()] = comp
        for lst in comp.listings:
            lookup_terms[lst.ticker.lower()] = comp

    close = difflib.get_close_matches(lowered, lookup_terms.keys(), n=3, cutoff=0.65)
    if close:
        suggested: list[Company] = []
        seen_ids: set[uuid.UUID] = set()
        for term in close:
            comp = lookup_terms[term]
            if comp.id not in seen_ids:
                seen_ids.add(comp.id)
                suggested.append(comp)
        candidates = [
            _to_resolved(
                c, next((l for l in c.listings if l.is_primary), c.listings[0])
            )
            for c in suggested
        ]
        first = candidates[0]
        return ResolutionResult(
            status="typo_suggestion",
            query=cleaned,
            message=f"Did you mean {first.name} ({first.exchange}:{first.ticker})?",
            candidates=candidates,
        )

    # 6. Third-party symbol search fallback (e.g., Yahoo Finance)
    if search_provider is not None:
        ext_matches = search_provider.search(cleaned, limit=5)
        if ext_matches:
            ext_candidates = [
                ResolvedListing(
                    company_id=None,
                    listing_id=None,
                    name=m.name,
                    description=(
                        f"{m.name} ({m.exchange}:{m.ticker}) found via external "
                        "symbol search. Only latest quote is available (no local history)."
                    ),
                    exchange=m.exchange,
                    ticker=m.ticker,
                    provider_symbol=m.provider_symbol,
                    currency=m.currency,
                    has_local_history=False,
                    source="external",
                )
                for m in ext_matches
            ]
            if (
                len(ext_candidates) == 1
                and ext_candidates[0].ticker.lower() == lowered
            ):
                only = ext_candidates[0]
                return ResolutionResult(
                    status="resolved",
                    query=cleaned,
                    message=(
                        f"Resolved {only.name} ({only.exchange}:{only.ticker}) via "
                        "external search (quote-only; no local history)."
                    ),
                    match=only,
                )
            names = ", ".join(
                f"{c.name} ({c.exchange}:{c.ticker})" for c in ext_candidates[:3]
            )
            return ResolutionResult(
                status="ambiguous_company",
                query=cleaned,
                message=f"Found external matches (quote-only): {names}. Please select one.",
                candidates=ext_candidates,
            )

    return ResolutionResult(
        status="not_found",
        query=cleaned,
        message=(
            f"No company or ticker found for '{cleaned}'. "
            "Please provide the full company name or exchange."
        ),
    )
