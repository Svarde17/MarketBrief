from dataclasses import dataclass
from typing import Any, Protocol

import httpx

_SUFFIX_CURRENCY: dict[str, str] = {
    ".NS": "INR",
    ".BO": "INR",
    ".TO": "CAD",
    ".V": "CAD",
    ".L": "GBP",
    ".HK": "HKD",
    ".AX": "AUD",
    ".T": "JPY",
    ".PA": "EUR",
    ".DE": "EUR",
    ".AS": "EUR",
    ".SW": "CHF",
}

_US_EXCHANGES = frozenset(
    {"NASDAQ", "NYSE", "NMS", "NYQ", "NGM", "NCM", "ASE", "AMEX", "ARCA", "BATS", "PCX"}
)


def _infer_currency(quote: dict[str, Any], symbol: str, exchange: str) -> str:
    explicit = quote.get("currency")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip().upper()
    upper_sym = symbol.upper()
    for suffix, currency in _SUFFIX_CURRENCY.items():
        if upper_sym.endswith(suffix):
            return currency
    if exchange.upper() in _US_EXCHANGES and "." not in upper_sym:
        return "USD"
    return "UNKNOWN"


@dataclass(frozen=True)
class ExternalSymbolMatch:
    name: str
    ticker: str
    exchange: str
    provider_symbol: str
    currency: str = "UNKNOWN"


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
            exch_str = str(exchange).upper()
            matches.append(
                ExternalSymbolMatch(
                    name=name,
                    ticker=base_ticker,
                    exchange=exch_str,
                    provider_symbol=symbol,
                    currency=_infer_currency(quote, symbol, exch_str),
                )
            )
            if len(matches) >= limit:
                break
        return matches
