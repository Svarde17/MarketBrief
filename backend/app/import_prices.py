import csv
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models.company import CompanyListing
from app.models.price import DailyPrice

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "prices"


def _parse_row(listing_id: uuid.UUID, row: dict[str, str]) -> dict | None:
    try:
        trade_date = date.fromisoformat(row["Date"].strip()[:10])
        open_p = Decimal(row["Open"].strip())
        high_p = Decimal(row["High"].strip())
        low_p = Decimal(row["Low"].strip())
        close_p = Decimal(row["Close"].strip())
        volume = int(float(row["Volume"].strip()))
    except (KeyError, ValueError, InvalidOperation):
        return None

    if min(open_p, high_p, low_p, close_p) <= 0 or high_p < low_p or volume < 0:
        return None

    return {
        "id": uuid.uuid4(),
        "listing_id": listing_id,
        "trade_date": trade_date,
        "open": open_p,
        "high": high_p,
        "low": low_p,
        "close": close_p,
        "volume": volume,
    }


def import_csv_for_listing(
    db: Session, listing_id: uuid.UUID, csv_path: Path
) -> int:
    """Idempotently bulk-insert daily OHLCV rows for a listing."""
    rows: list[dict] = []
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for raw in reader:
            parsed = _parse_row(listing_id, raw)
            if parsed is not None:
                rows.append(parsed)

    if not rows:
        return 0

    stmt = (
        insert(DailyPrice)
        .values(rows)
        .on_conflict_do_nothing(index_elements=["listing_id", "trade_date"])
        .returning(DailyPrice.id)
    )
    inserted_ids = db.scalars(stmt).all()
    db.commit()
    return len(inserted_ids)


def import_all_price_files(db: Session, data_dir: Path = DATA_DIR) -> dict[str, int]:
    """Import all <EXCHANGE>_<TICKER>.csv files found in data_dir."""
    summary: dict[str, int] = {}
    if not data_dir.exists():
        return summary

    for csv_path in sorted(data_dir.glob("*.csv")):
        parts = csv_path.stem.split("_", 1)
        if len(parts) != 2:
            continue
        exchange, ticker = parts[0].upper(), parts[1].upper()
        listing = db.scalar(
            select(CompanyListing).where(
                CompanyListing.exchange == exchange,
                CompanyListing.ticker == ticker,
            )
        )
        if listing is None:
            continue
        inserted = import_csv_for_listing(db, listing.id, csv_path)
        summary[f"{exchange}:{ticker}"] = inserted
    return summary


if __name__ == "__main__":
    with SessionLocal() as session:
        counts = import_all_price_files(session)
        for key, inserted in counts.items():
            print(f"{key}: inserted {inserted} rows")
