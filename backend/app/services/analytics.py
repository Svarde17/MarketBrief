from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.company import CompanyListing
from app.models.price import DailyPrice


@dataclass(frozen=True)
class PricePoint:
    date: date
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int


@dataclass(frozen=True)
class HistoryAnalytics:
    listing_id: uuid.UUID
    exchange: str
    ticker: str
    currency: str
    has_local_history: bool
    days_requested: int
    start_date: date | None
    end_date: date | None
    return_pct: Decimal | None
    period_high: Decimal | None
    period_low: Decimal | None
    latest_close: Decimal | None
    points: list[PricePoint]


def get_listing_history(
    db: Session, listing_id: uuid.UUID, days: int = 30
) -> HistoryAnalytics | None:
    """Compute historical price series and period analytics for a listing."""
    listing = db.scalar(
        select(CompanyListing)
        .options(joinedload(CompanyListing.company))
        .where(CompanyListing.id == listing_id)
    )
    if listing is None:
        return None

    max_date = db.scalar(
        select(func.max(DailyPrice.trade_date)).where(
            DailyPrice.listing_id == listing_id
        )
    )
    if max_date is None:
        return HistoryAnalytics(
            listing_id=listing.id,
            exchange=listing.exchange,
            ticker=listing.ticker,
            currency=listing.currency,
            has_local_history=False,
            days_requested=days,
            start_date=None,
            end_date=None,
            return_pct=None,
            period_high=None,
            period_low=None,
            latest_close=None,
            points=[],
        )

    cutoff = max_date - timedelta(days=days)
    bars = list(
        db.scalars(
            select(DailyPrice)
            .where(
                DailyPrice.listing_id == listing_id,
                DailyPrice.trade_date >= cutoff,
            )
            .order_by(DailyPrice.trade_date.asc())
        )
    )

    first_close = bars[0].close
    last_close = bars[-1].close
    return_pct = (
        ((last_close - first_close) / first_close) * Decimal("100")
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    period_high = max(b.high for b in bars)
    period_low = min(b.low for b in bars)

    return HistoryAnalytics(
        listing_id=listing.id,
        exchange=listing.exchange,
        ticker=listing.ticker,
        currency=listing.currency,
        has_local_history=True,
        days_requested=days,
        start_date=bars[0].trade_date,
        end_date=bars[-1].trade_date,
        return_pct=return_pct,
        period_high=period_high,
        period_low=period_low,
        latest_close=last_close,
        points=[
            PricePoint(
                date=b.trade_date,
                open=b.open,
                high=b.high,
                low=b.low,
                close=b.close,
                volume=b.volume,
            )
            for b in bars
        ],
    )
