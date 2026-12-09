from dataclasses import asdict
from typing import Any
import uuid

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from app.db import SessionLocal
from app.services.analytics import get_listing_history
from app.services.quote_cache import QuoteCacheService
from app.services.quotes import YahooQuoteProvider
from app.services.resolver import resolve_company
from app.services.symbol_search import YahooSymbolSearchProvider

mcp = MCPServer("MarketBrief")
_READ_ONLY = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    idempotentHint=True,
)
_quote_service = QuoteCacheService(provider=YahooQuoteProvider())


def _serialize_listing(item: Any) -> dict[str, Any]:
    data = asdict(item)
    if data.get("company_id") is not None:
        data["company_id"] = str(data["company_id"])
    if data.get("listing_id") is not None:
        data["listing_id"] = str(data["listing_id"])
    return data


@mcp.tool(annotations=_READ_ONLY)
def lookup_company(query: str) -> dict[str, Any]:
    """Resolve a company name, alias, or ticker against the Market Brief catalog."""
    with SessionLocal() as db:
        res = resolve_company(
            db=db,
            query=query,
            search_provider=YahooSymbolSearchProvider(),
        )
        return {
            "status": res.status,
            "query": res.query,
            "message": res.message,
            "match": _serialize_listing(res.match) if res.match else None,
            "candidates": [_serialize_listing(c) for c in res.candidates],
        }


@mcp.tool(annotations=_READ_ONLY)
def get_historical_prices(listing_id: str, days: int = 30) -> dict[str, Any]:
    """Read historical OHLCV analytics for a canonical listing_id using parameterized SQL."""
    try:
        parsed_id = uuid.UUID(listing_id)
    except ValueError:
        return {"found": False, "message": "Invalid listing_id UUID."}

    bounded_days = max(7, min(days, 365))
    with SessionLocal() as db:
        history = get_listing_history(db=db, listing_id=parsed_id, days=bounded_days)
        if history is None:
            return {"found": False, "message": "Listing not found."}
        return {
            "found": True,
            "listing_id": str(history.listing_id),
            "exchange": history.exchange,
            "ticker": history.ticker,
            "currency": history.currency,
            "has_local_history": history.has_local_history,
            "days_requested": history.days_requested,
            "start_date": history.start_date.isoformat() if history.start_date else None,
            "end_date": history.end_date.isoformat() if history.end_date else None,
            "return_pct": float(history.return_pct) if history.return_pct is not None else None,
            "period_high": float(history.period_high) if history.period_high is not None else None,
            "period_low": float(history.period_low) if history.period_low is not None else None,
            "latest_close": float(history.latest_close) if history.latest_close is not None else None,
            "points_count": len(history.points),
            "source": "postgresql_daily_prices",
        }


@mcp.tool(annotations=_READ_ONLY)
def get_latest_quote(
    provider_symbol: str, listing_id: str | None = None
) -> dict[str, Any]:
    """Fetch the latest quote via Redis cache and QuoteProvider interface."""
    parsed_id: uuid.UUID | None = None
    if listing_id:
        try:
            parsed_id = uuid.UUID(listing_id)
        except ValueError:
            parsed_id = None

    quote = _quote_service.get_quote(provider_symbol, listing_id=parsed_id)
    return {
        "provider_symbol": quote.provider_symbol,
        "status": quote.status,
        "price": quote.price,
        "currency": quote.currency,
        "as_of": quote.as_of.isoformat() if quote.as_of else None,
        "source": quote.source,
        "is_delayed": quote.is_delayed,
        "is_stale": quote.is_stale,
        "cache_hit": quote.cache_hit,
        "message": quote.message,
    }


if __name__ == "__main__":
    mcp.run()
