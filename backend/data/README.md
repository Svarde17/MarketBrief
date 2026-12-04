# Historical Market Price Data

## Dataset Source & License

- **Primary Reference Dataset:** [Huge Stock Market Dataset](https://www.kaggle.com/datasets/borismarjanovic/price-volume-data-for-all-us-stocks-etfs) (Boris Marjanovic, Kaggle)
- **License:** **CC0 1.0 Universal (Public Domain)** — permits copying, modification, and distribution for educational and portfolio projects without restriction.
- **Format:** Standard daily OHLCV CSV files (`Date,Open,High,Low,Close,Volume`) stored under `backend/data/prices/<EXCHANGE>_<TICKER>.csv`.

## Local Seeded Symbols

The `backend/data/prices/` directory contains recent daily OHLCV snapshots in the Kaggle OHLCV schema for the 6 local-history listings in our catalog:

- `NASDAQ_AAPL.csv` — Apple Inc.
- `NASDAQ_MSFT.csv` — Microsoft Corporation
- `NASDAQ_NVDA.csv` — NVIDIA Corporation
- `NSE_TCS.csv` — Tata Consultancy Services
- `NSE_TATASTEEL.csv` — Tata Steel Limited
- `NSE_TATAMOTORS.csv` — Tata Motors Limited

## Importing Into PostgreSQL

Run the idempotent importer from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m app.import_prices
```

It uses PostgreSQL `INSERT ... ON CONFLICT (listing_id, trade_date) DO NOTHING`, so re-running it never creates duplicate rows.
