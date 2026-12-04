from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal, Protocol

import httpx

QuoteStatus = Literal["ok", "rate_limited", "unavailable"]
STALE_AFTER = timedelta(minutes=20)


@dataclass(frozen=True)
class LatestQuote:
    provider_symbol: str
    status: QuoteStatus
    price: float | None = None
    currency: str | None = None
    as_of: datetime | None = None
    source: str = "yahoo_finance"
    is_delayed: bool = False
    is_stale: bool = False
    cache_hit: bool = False
    message: str | None = None


class QuoteProvider(Protocol):
    """Interface for third-party latest quote providers."""

    def get_quote(self, provider_symbol: str) -> LatestQuote:
        ...


class YahooQuoteProvider:
    """Yahoo Finance quote provider with timeout, rate-limit, and staleness checks."""

    CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"

    def __init__(self, timeout: float = 5.0) -> None:
        self._timeout = timeout

    def get_quote(self, provider_symbol: str) -> LatestQuote:
        symbol = provider_symbol.strip()
        if not symbol:
            return LatestQuote(
                provider_symbol=provider_symbol,
                status="unavailable",
                message="Missing provider symbol.",
            )

        try:
            with httpx.Client(
                timeout=self._timeout,
                headers={"User-Agent": "MarketBrief/1.0"},
            ) as client:
                resp = client.get(
                    self.CHART_URL.format(symbol=symbol),
                    params={"range": "1d", "interval": "1m"},
                )
        except httpx.TimeoutException:
            return LatestQuote(
                provider_symbol=symbol,
                status="unavailable",
                message="Quote provider timed out.",
            )
        except httpx.HTTPError:
            return LatestQuote(
                provider_symbol=symbol,
                status="unavailable",
                message="Quote provider unreachable.",
            )

        if resp.status_code == 429:
            return LatestQuote(
                provider_symbol=symbol,
                status="rate_limited",
                message="Quote provider rate limit reached. Try again shortly.",
            )

        if resp.status_code >= 400:
            return LatestQuote(
                provider_symbol=symbol,
                status="unavailable",
                message=f"Quote provider returned HTTP {resp.status_code}.",
            )

        try:
            result = resp.json()["chart"]["result"][0]
            meta = result["meta"]
            price = meta.get("regularMarketPrice")
            market_ts = meta.get("regularMarketTime")
        except (KeyError, IndexError, TypeError, ValueError):
            return LatestQuote(
                provider_symbol=symbol,
                status="unavailable",
                message="Malformed quote response from provider.",
            )

        if price is None or market_ts is None:
            return LatestQuote(
                provider_symbol=symbol,
                status="unavailable",
                message="Quote price unavailable for this symbol.",
            )

        as_of = datetime.fromtimestamp(int(market_ts), tz=timezone.utc)
        now = datetime.now(timezone.utc)
        delayed_by = meta.get("exchangeDataDelayedBy") or 0

        return LatestQuote(
            provider_symbol=symbol,
            status="ok",
            price=float(price),
            currency=str(meta.get("currency") or "USD").upper(),
            as_of=as_of,
            source="yahoo_finance",
            is_delayed=int(delayed_by) > 0,
            is_stale=(now - as_of) > STALE_AFTER,
            cache_hit=False,
        )
