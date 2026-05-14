# IBKR TWS API Setup — Stock & Options Data

> Official docs: https://www.interactivebrokers.com/campus/ibkr-api-page/twsapi-doc/

## 1. Install TWS (Trader Workstation) or IB Gateway

Download: https://www.interactivebrokers.com/en/trading/tws.php

## 2. Enable API in TWS

TWS → File → Global Configuration → API → Settings:
- ✅ Enable ActiveX and Socket Clients
- Port: `7496` (TWS paper) or `7497` (TWS live)
- ✅ Allow connections from localhost only
- Set a random Client ID (e.g. `10`)

## 3. Install Python library

```bash
pip install ib_insync --break-system-packages
```

## 4. Verify

```bash
python -c "from ib_insync import *; ib=IB(); ib.connect('127.0.0.1',7497,clientId=10); print('Connected'); ib.disconnect()"
```

## 5. In DataOrca

The `ibkr_client.py` auto-connects to TWS on `localhost:7497`.
Option Tab shows connection status.
Option List Tab can fetch options via IBKR.
