# DataWhale V5.1 Market Data Pipeline

V5.1 turns the market refresh workflow into a repeatable app operation.

## Pipeline Steps

1. Optionally refresh SEC/Nasdaq universe.
2. Refresh social heat cache.
3. Build the filtered working universe.
4. Download or refresh local price parquet files.
5. Run the multi-factor screener.
6. Refresh fundamentals/news for the top candidates.
7. Re-run ranking with enriched factors.
8. Save a daily report.
9. Append a pipeline audit row to `runs/pipeline_runs.jsonl`.

## App Entry Points

- Today: `Market Data Pipeline` expander with `Run Market Refresh`.
- System: recent V5 pipeline runs and generated report paths.

## Latest Verified Full Run

- Requested price symbols: `165`
- Price success: `163`
- Failed: `SHILY`, `VEST` because Yahoo returned no price data.
- Scorable symbols after refresh: `163`
- Screener rows: `161`
- Latest report: `runs/reports/daily_report_20260515_161131.md`

## Current Top Candidates

1. NVDA
2. AVGO
3. AMAT
4. ADI
5. TSM
6. MRVL
7. CSCO
8. BIIB
9. GS
10. CDNS
