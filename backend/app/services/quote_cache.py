from datetime import datetime
import json
import uuid

import redis

from app.config import settings
from app.services.quotes import LatestQuote, QuoteProvider


class QuoteCacheService:
    """Short-TTL Redis cache keyed by canonical listing_id (or external symbol)."""

    def __init__(
        self,
        provider: QuoteProvider,
        redis_client: redis.Redis | None = None,
        ttl_seconds: int = settings.quote_cache_ttl_seconds,
    ) -> None:
        self._provider = provider
        self._redis = redis_client or redis.Redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=1.0,
            socket_timeout=1.0,
        )
        self._ttl = ttl_seconds

    @staticmethod
    def build_cache_key(
        listing_id: uuid.UUID | None, provider_symbol: str
    ) -> str:
        if listing_id is not None:
            return f"quote:listing:{listing_id}"
        return f"quote:ext:{provider_symbol.strip().upper()}"

    def get_quote(
        self,
        provider_symbol: str,
        listing_id: uuid.UUID | None = None,
    ) -> LatestQuote:
        key = self.build_cache_key(listing_id, provider_symbol)

        try:
            cached = self._redis.get(key)
            if cached:
                data = json.loads(cached)
                return LatestQuote(
                    provider_symbol=data["provider_symbol"],
                    status="ok",
                    price=data["price"],
                    currency=data["currency"],
                    as_of=datetime.fromisoformat(data["as_of"]),
                    source=data["source"],
                    is_delayed=data["is_delayed"],
                    is_stale=data["is_stale"],
                    cache_hit=True,
                )
        except (redis.RedisError, ValueError, KeyError, TypeError):
            pass

        quote = self._provider.get_quote(provider_symbol)
        if quote.status == "ok" and quote.as_of is not None:
            payload = json.dumps(
                {
                    "provider_symbol": quote.provider_symbol,
                    "price": quote.price,
                    "currency": quote.currency,
                    "as_of": quote.as_of.isoformat(),
                    "source": quote.source,
                    "is_delayed": quote.is_delayed,
                    "is_stale": quote.is_stale,
                }
            )
            try:
                self._redis.setex(key, self._ttl, payload)
            except redis.RedisError:
                pass

        return quote
