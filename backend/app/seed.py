from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models.company import Company, CompanyAlias, CompanyListing


@dataclass(frozen=True)
class SeedListing:
    exchange: str
    ticker: str
    provider_symbol: str
    currency: str = "USD"
    is_primary: bool = False


@dataclass(frozen=True)
class SeedCompany:
    name: str
    description: str
    sector: str
    has_local_history: bool
    aliases: tuple[str, ...]
    listings: tuple[SeedListing, ...]


SEED_CATALOG: tuple[SeedCompany, ...] = (
    SeedCompany(
        name="Apple Inc.",
        description=(
            "Apple Inc. designs, manufactures, and markets smartphones, personal "
            "computers, tablets, wearables, and accessories, alongside services "
            "including the App Store, iCloud, and Apple Pay."
        ),
        sector="Technology",
        has_local_history=True,
        aliases=("Apple", "Apple Inc"),
        listings=(
            SeedListing(
                exchange="NASDAQ",
                ticker="AAPL",
                provider_symbol="AAPL",
                currency="USD",
                is_primary=True,
            ),
        ),
    ),
    SeedCompany(
        name="Microsoft Corporation",
        description=(
            "Microsoft Corporation develops software, cloud infrastructure (Azure), "
            "productivity tools (Microsoft 365), and enterprise AI platforms."
        ),
        sector="Technology",
        has_local_history=True,
        aliases=("Microsoft", "Microsoft Corp"),
        listings=(
            SeedListing(
                exchange="NASDAQ",
                ticker="MSFT",
                provider_symbol="MSFT",
                currency="USD",
                is_primary=True,
            ),
        ),
    ),
    SeedCompany(
        name="NVIDIA Corporation",
        description=(
            "NVIDIA Corporation designs graphics processing units (GPUs) and "
            "accelerated computing platforms for AI data centers, gaming, and "
            "autonomous systems."
        ),
        sector="Semiconductors",
        has_local_history=True,
        aliases=("Nvidia", "NVIDIA"),
        listings=(
            SeedListing(
                exchange="NASDAQ",
                ticker="NVDA",
                provider_symbol="NVDA",
                currency="USD",
                is_primary=True,
            ),
        ),
    ),
    SeedCompany(
        name="Tata Consultancy Services",
        description=(
            "Tata Consultancy Services (TCS) is a global IT services, consulting, "
            "and business solutions organization headquartered in Mumbai, India."
        ),
        sector="IT Services",
        has_local_history=True,
        aliases=("TCS", "Tata", "Tata Consultancy"),
        listings=(
            SeedListing(
                exchange="NSE",
                ticker="TCS",
                provider_symbol="TCS.NS",
                currency="INR",
                is_primary=True,
            ),
        ),
    ),
    SeedCompany(
        name="Tata Steel Limited",
        description=(
            "Tata Steel Limited is one of the world's largest steel-producing "
            "companies with operations across India, Europe, and Southeast Asia."
        ),
        sector="Materials",
        has_local_history=True,
        aliases=("Tata Steel", "Tata"),
        listings=(
            SeedListing(
                exchange="NSE",
                ticker="TATASTEEL",
                provider_symbol="TATASTEEL.NS",
                currency="INR",
                is_primary=True,
            ),
        ),
    ),
    SeedCompany(
        name="Tata Motors Limited",
        description=(
            "Tata Motors Limited is an Indian multinational automotive manufacturer "
            "producing passenger cars, electric vehicles, trucks, and Jaguar Land Rover."
        ),
        sector="Automotive",
        has_local_history=True,
        aliases=("Tata Motors", "Tata"),
        listings=(
            SeedListing(
                exchange="NSE",
                ticker="TATAMOTORS",
                provider_symbol="TATAMOTORS.NS",
                currency="INR",
                is_primary=True,
            ),
        ),
    ),
    SeedCompany(
        name="Shopify Inc.",
        description=(
            "Shopify Inc. provides a cloud-based commerce platform enabling "
            "merchants to build and scale online and retail storefronts."
        ),
        sector="Technology",
        has_local_history=False,
        aliases=("Shopify",),
        listings=(
            SeedListing(
                exchange="NYSE",
                ticker="SHOP",
                provider_symbol="SHOP",
                currency="USD",
                is_primary=False,
            ),
            SeedListing(
                exchange="TSX",
                ticker="SHOP",
                provider_symbol="SHOP.TO",
                currency="CAD",
                is_primary=False,
            ),
        ),
    ),
    SeedCompany(
        name="Infosys Limited",
        description=(
            "Infosys Limited is a global leader in next-generation digital "
            "services and consulting headquartered in Bengaluru, India."
        ),
        sector="IT Services",
        has_local_history=False,
        aliases=("Infosys",),
        listings=(
            SeedListing(
                exchange="NSE",
                ticker="INFY",
                provider_symbol="INFY.NS",
                currency="INR",
                is_primary=False,
            ),
            SeedListing(
                exchange="NYSE",
                ticker="INFY",
                provider_symbol="INFY",
                currency="USD",
                is_primary=False,
            ),
        ),
    ),
)


def seed_companies(db: Session) -> int:
    """Idempotently seed the company catalog; returns count of newly created companies."""
    created = 0
    for item in SEED_CATALOG:
        company = db.scalar(select(Company).where(Company.name == item.name))
        if company is None:
            company = Company(
                name=item.name,
                description=item.description,
                sector=item.sector,
                has_local_history=item.has_local_history,
            )
            db.add(company)
            db.flush()
            created += 1

        for listing in item.listings:
            existing_listing = db.scalar(
                select(CompanyListing).where(
                    CompanyListing.exchange == listing.exchange,
                    CompanyListing.ticker == listing.ticker,
                )
            )
            if existing_listing is None:
                db.add(
                    CompanyListing(
                        company_id=company.id,
                        exchange=listing.exchange,
                        ticker=listing.ticker,
                        provider_symbol=listing.provider_symbol,
                        currency=listing.currency,
                        is_primary=listing.is_primary,
                    )
                )

        for alias in item.aliases:
            existing_alias = db.scalar(
                select(CompanyAlias).where(
                    CompanyAlias.company_id == company.id,
                    CompanyAlias.alias == alias,
                )
            )
            if existing_alias is None:
                db.add(CompanyAlias(company_id=company.id, alias=alias))

    db.commit()
    return created


if __name__ == "__main__":
    with SessionLocal() as session:
        count = seed_companies(session)
        print(f"Seed complete. Newly created companies: {count}")
