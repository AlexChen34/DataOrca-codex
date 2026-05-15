# DataWhale V4 Release Notes

V4 focuses on the data foundation instead of adding another strategy layer.

## Added

- Cache-backed universe layer in `market_data/providers/universe.py`.
- Manual refresh for SEC company tickers and Nasdaq Symbol Directory.
- Local coverage view so the app can separate full-market awareness from available price history.
- Social heat adapter in `market_data/providers/social.py` using ApeWisdom as the first lightweight source.
- Screener scoring now separates:
  - `volume_pressure_score`
  - `institutional_flow_score`
  - `social_heat_score`
- System page now shows V4 data-layer cache status and local coverage.

## Changed

- The old institutional-flow proxy wording was removed.
- Local parquet volume/price behavior is now explicitly called volume pressure.
- External provider calls remain manual to keep page navigation fast.

## Still Not Production Data

- Full-market universe does not mean full-market price history. Price coverage still depends on local parquet files or a future paid/authorized market-data provider.
- Social heat is noisy and should be treated as context, not a trading signal by itself.
- True institutional flow needs filings, short interest, options flow, or licensed market-flow data.
