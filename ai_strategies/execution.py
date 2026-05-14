"""P0-1 + P1-1: Signal/Execution Separation + Transaction Cost Modeling.

P0-1 (Lookahead Fix):
  - Signal generated on bar T (close)
  - Execution occurs on bar T+1 (next open)
  - Pending orders stored between signal and execution

P1-1 (Transaction Costs):
  - Commission: 0.02%
  - Bid-ask spread: 0.03%
  - Slippage: 0.05%
  - Total round-trip: ~0.20%
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional
import pandas as pd


# ── P1-1 Cost Parameters ─────────────────────────────────────

COMMISSION = 0.0002    # 0.02%
SPREAD = 0.0003        # 0.03%
SLIPPAGE = 0.0005      # 0.05%
TOTAL_BUY_COST = COMMISSION + SPREAD + SLIPPAGE    # 0.10%
TOTAL_SELL_COST = COMMISSION + SPREAD + SLIPPAGE   # 0.10%
ROUND_TRIP_COST = TOTAL_BUY_COST + TOTAL_SELL_COST  # 0.20%


@dataclass
class PendingOrder:
    """P0-1: Order created at signal time, executed on next bar."""
    signal_date: str
    execution_date: str
    ticker: str
    side: str          # "BUY" or "SELL"
    shares: int
    signal_price: float
    reason: str
    momentum_score: float = 0.0
    execution_price: float = 0.0
    fee: float = 0.0
    executed: bool = False

    def execute(self, execution_px: float) -> Dict:
        """Execute at next-bar price with P1-1 cost model."""
        self.execution_price = execution_px
        if self.side == "BUY":
            fill_px = execution_px * (1 + SPREAD + SLIPPAGE)
        else:
            fill_px = execution_px * (1 - SPREAD - SLIPPAGE)
        gross = self.shares * fill_px
        self.fee = gross * COMMISSION
        self.executed = True
        return {
            "ticker": self.ticker,
            "side": self.side,
            "shares": self.shares,
            "signal_date": self.signal_date,
            "execution_date": self.execution_date,
            "signal_price": round(self.signal_price, 4),
            "execution_price": round(fill_px, 4),
            "gross": round(gross, 2),
            "fee": round(self.fee, 4),
            "slippage_pct": round(abs(fill_px - execution_px) / max(execution_px, 0.01) * 100, 4),
            "reason": self.reason,
            "momentum_score": round(self.momentum_score, 4),
        }

    def to_dict(self) -> dict:
        return {
            "signal_date": self.signal_date,
            "execution_date": self.execution_date,
            "ticker": self.ticker,
            "side": self.side,
            "shares": self.shares,
            "signal_price": round(self.signal_price, 4),
            "execution_price": round(self.execution_price, 4) if self.executed else None,
            "reason": self.reason,
            "momentum_score": round(self.momentum_score, 4),
            "executed": self.executed,
        }


def execute_order_book(pending: List[PendingOrder], close_series_map: dict,
                       current_date: str) -> List[Dict]:
    """
    Execute all pending orders whose execution_date matches current_date.
    close_series_map: {ticker: pd.Series} — extracts price at current_date.
    Returns list of filled trade dicts.
    """
    fills = []
    dt = pd.Timestamp(current_date) if not isinstance(current_date, pd.Timestamp) else current_date
    for order in pending:
        if order.executed:
            continue
        if order.execution_date == current_date:
            series = close_series_map.get(order.ticker)
            if series is None:
                continue
            px = series.asof(dt)
            if pd.isna(px) or px <= 0:
                continue
            px = float(px)
            fill = order.execute(px)
            fills.append(fill)
    return fills


def estimate_gap_cost(prev_close: float, open_px: float, cap: float = 0.01) -> float:
    """P1-1: Gap risk penalty capped at 1%."""
    gap = abs(open_px - prev_close) / max(prev_close, 0.01)
    return min(gap, cap)


def compute_execution_price(mid_price: float, side: str) -> float:
    """Compute realistic execution price per P1-1."""
    if side == "BUY":
        return mid_price * (1 + SPREAD + SLIPPAGE)
    else:
        return mid_price * (1 - SPREAD - SLIPPAGE)
