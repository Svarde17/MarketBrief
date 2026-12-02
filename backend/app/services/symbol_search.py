from dataclasses import dataclass
from typing import Protocol

import httpx


@dataclass(frozen=True)
class ExternalSymbolMatch:
    name: str
    ticker: str
    exchange: str
    provider_symbol: str
    currency: str = "USD"


class SymbolSearchProvider(Protocol):
    """Interface for third-party company/ticker search providers."""

    def search(self, query: str, limit: int = 5) -> list[ExternalSymbolMatch]:
        ...


class YahooSymbolSearchProvider:
    """Yahoo Finance symbol search fallback (no API key required)."""

    SEARCH_URL = "https://query2.finance.yahoo.com/v1/finance/search"

    def __init__(self, timeout: float = 5.0) -> None:
        self._timeout = timeout

    def search(self, query: str, limit: int = 5) -> list[ExternalSymbolMatch]:
        cleaned = query.strip()
        if not cleaned:
            return []

        try:
            with httpx.Client(
                timeout=self._timeout,
                headers={"User-Agent": "MarketBrief/1.0"},
            ) as client:
                resp = client.get(
                    self.SEARCH_URL,
                    params={"q": cleaned, "quotesCount": limit, "newsCount": 0},
                )
                resp.raise_for_status()
                payload = resp.json()
        except (httpx.HTTPError, ValueError):
            return []

        matches: list[ExternalSymbolMatch] = []
        for quote in payload.get("quotes", []):
            if quote.get("quoteType") not in {"EQUITY", "ETF"}:
                continue
            symbol = quote.get("symbol")
            name = quote.get("longname") or quote.get("shortname")
            exchange = quote.get("exchDisp") or quote.get("exchange") or "UNKNOWN"
            if not symbol or not name:
                continue
            base_ticker = symbol.split(".", 1)[0].upper()
            matches.append(
                ExternalSymbolMatch(
                    name=name,
                    ticker=base_ticker,
                    exchange=str(exchange).upper(),
                    provider_symbol=symbol,
                    currency="INR" if symbol.endswith((".NS", ".BO")) else "USD",
                )
            )
            if len(matches) >= limit:
                break
        return matches
