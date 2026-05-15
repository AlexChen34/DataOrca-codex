from __future__ import annotations

import asyncio
from typing import Any


def ibkr_status() -> dict[str, Any]:
    try:
        import ib_insync  # noqa: F401
        ib_insync_available = True
    except Exception:
        ib_insync_available = False
    try:
        import ibapi  # noqa: F401
        ibapi_available = True
    except Exception:
        ibapi_available = False
    return {
        "ib_insync_available": ib_insync_available,
        "ibapi_available": ibapi_available,
        "mode": "manual_tws_provider",
        "requires": "TWS or IB Gateway running with API enabled on localhost:7497",
    }


def fetch_daily_bars(
    ticker: str,
    host: str = "127.0.0.1",
    port: int = 7497,
    client_id: int = 71,
    duration: str = "5 Y",
) -> dict[str, Any]:
    try:
        from ib_insync import IB, Stock
    except Exception as exc:
        return {"available": False, "message": f"ib_insync unavailable: {exc}"}
    try:
        _ensure_event_loop()
        ib = IB()
        ib.connect(host, port, clientId=client_id, timeout=8)
        contract = Stock(ticker.upper(), "SMART", "USD")
        bars = ib.reqHistoricalData(
            contract,
            endDateTime="",
            durationStr=duration,
            barSizeSetting="1 day",
            whatToShow="TRADES",
            useRTH=True,
            formatDate=1,
        )
        ib.disconnect()
    except Exception as exc:
        return {"available": False, "message": f"TWS historical request failed: {exc}"}
    data = [{
        "date": str(bar.date),
        "open": bar.open,
        "high": bar.high,
        "low": bar.low,
        "close": bar.close,
        "volume": bar.volume,
    } for bar in bars]
    return {"available": True, "ticker": ticker.upper(), "source": "ibkr", "data": data, "count": len(data)}


def _ensure_event_loop() -> None:
    try:
        asyncio.get_event_loop()
    except RuntimeError:
        asyncio.set_event_loop(asyncio.new_event_loop())
