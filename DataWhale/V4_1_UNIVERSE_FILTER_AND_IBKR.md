# DataWhale V4.1 Universe Filter and IBKR Provider

## Why

The full SEC/Nasdaq universe is useful as a reference list, but it should not be
the daily working universe. Downloading and scoring every symbol wastes disk,
network, and CPU, and it pulls in many low-quality securities.

## Working Universe Rules

The V4.1 filter keeps a compact working set:

- Minimum price: `5.0`
- Minimum 20-day average dollar volume: `5,000,000`
- Maximum stale days: `10`
- Exclude warrants, rights, units, preferred shares, acquisition shells, leveraged/inverse products.
- Keep local symbols that pass tradability checks.
- Allow exceptions when a symbol has high social heat or matches priority themes.

Priority theme examples include optical networking, photonics, transceivers,
datacenter infrastructure, semiconductors, and artificial intelligence.

## Exception Candidates

Symbols without local price history are not scored immediately. If they have
social or theme relevance, they appear as download candidates. The user can then
download price history manually through yfinance or IBKR/TWS.

This keeps the app fast while still allowing small stocks or emerging theme
winners to enter the system when evidence appears.

## IBKR/TWS

The original DataOrca project already included TWS integrations:

- `ibkr_client.py`: `ib_insync` wrapper.
- `ibkr_native.py`: direct official `ibapi` wrapper.

DataWhale V4.1 adds a manual IBKR provider adapter. It does not connect on page
load. TWS or IB Gateway must be running with API enabled before downloading.
