"""P0-3: Institutional Portfolio Accounting Engine.

Tracks: cash, holdings, market_value, realized_pnl, unrealized_pnl,
        fees_paid, slippage_paid, turnover, exposure, net_liquidation_value.

Every state change is explicit and auditable.
"""

import numpy as np
from dataclasses import dataclass, field
from typing import Dict, Optional


@dataclass
class Holding:
    ticker: str
    shares: int
    avg_cost: float
    market_price: float = 0.0
    market_value: float = 0.0
    weight: float = 0.0
    entry_date: str = ""

    def update_market(self, px: float):
        self.market_price = px
        self.market_value = self.shares * px

    def to_dict(self) -> dict:
        return {
            "ticker": self.ticker, "shares": self.shares,
            "avg_cost": round(self.avg_cost, 4),
            "market_price": round(self.market_price, 4),
            "market_value": round(self.market_value, 2),
            "weight": round(self.weight, 4),
            "entry_date": self.entry_date,
        }


@dataclass
class PortfolioState:
    cash: float = 0.0
    holdings: Dict[str, Holding] = field(default_factory=dict)
    realized_pnl: float = 0.0
    fees_paid: float = 0.0
    slippage_paid: float = 0.0
    turnover: float = 0.0
    exposure: float = 0.0
    nav: float = 0.0

    def update_nav(self):
        mv = sum(h.market_value for h in self.holdings.values())
        self.nav = self.cash + mv
        self.exposure = mv / max(self.nav, 1.0)
        return self.nav

    def get_holding(self, ticker: str) -> Optional[Holding]:
        return self.holdings.get(ticker)

    def add_holding(self, ticker: str, shares: int, avg_cost: float, px: float, date: str):
        h = Holding(ticker=ticker, shares=shares, avg_cost=avg_cost, entry_date=date)
        h.update_market(px)
        self.holdings[ticker] = h

    def remove_holding(self, ticker: str):
        if ticker in self.holdings:
            del self.holdings[ticker]

    def rebalance_weights(self, target_weights: Dict[str, float], prices: Dict[str, float],
                          date: str, execution_cost_pct: float = 0.001):
        """
        Full portfolio rebalance to target weights.
        Returns list of trades: [{ticker, side, shares, px, cost}].
        P0-3: Compute deltas, trade only what's needed.
        """
        self.update_nav()
        nav = max(self.nav, 1.0)
        trades = []

        # Step 1: Compute current weights
        current_weights = {}
        for tkr, h in self.holdings.items():
            current_weights[tkr] = h.market_value / nav

        # Step 2: Sell overweight / removed positions
        for tkr in list(self.holdings.keys()):
            target = target_weights.get(tkr, 0.0)
            current = current_weights.get(tkr, 0.0)
            delta = target - current
            if delta < -0.005:  # Sell if overweight > 0.5%
                sell_ratio = min(abs(delta), current)
                sell_value = nav * sell_ratio
                px = prices.get(tkr, 0)
                if px <= 0:
                    continue
                shares_to_sell = min(int(sell_value / px), self.holdings[tkr].shares)
                if shares_to_sell <= 0:
                    continue
                cost = shares_to_sell * px
                fee = cost * execution_cost_pct
                self.cash += cost - fee
                self.fees_paid += fee
                self.slippage_paid += cost * 0.0005  # P1-1
                self.turnover += cost
                h = self.holdings[tkr]
                pnl = (px - h.avg_cost) * shares_to_sell
                self.realized_pnl += pnl
                h.shares -= shares_to_sell
                if h.shares <= 0:
                    self.remove_holding(tkr)
                else:
                    h.update_market(px)
                trades.append({"ticker": tkr, "side": "SELL", "shares": shares_to_sell,
                               "px": round(px, 4), "cost": round(cost, 2), "fee": round(fee, 4),
                               "reason": "Rebalance", "pnl": round(pnl, 2)})

        # Step 3: Buy underweight / new positions
        self.update_nav()
        nav = max(self.nav, 1.0)
        for tkr, target in target_weights.items():
            if target <= 0.001:
                continue
            current = current_weights.get(tkr, 0.0)
            delta = target - current
            if delta > 0.005:  # Buy if underweight > 0.5%
                buy_value = nav * delta
                px = prices.get(tkr, 0)
                if px <= 0:
                    continue
                shares_to_buy = int(buy_value / px)
                if shares_to_buy <= 0:
                    continue
                cost = shares_to_buy * px
                fee = cost * execution_cost_pct
                if cost + fee > self.cash:
                    shares_to_buy = int(self.cash / (px * (1 + execution_cost_pct)))
                    if shares_to_buy <= 0:
                        continue
                    cost = shares_to_buy * px
                    fee = cost * execution_cost_pct
                self.cash -= cost + fee
                self.fees_paid += fee
                self.slippage_paid += cost * 0.0005
                self.turnover += cost
                if tkr in self.holdings:
                    h = self.holdings[tkr]
                    total_cost = h.avg_cost * h.shares + cost
                    h.shares += shares_to_buy
                    h.avg_cost = total_cost / max(h.shares, 1)
                    h.update_market(px)
                else:
                    self.add_holding(tkr, shares_to_buy, px, px, date)
                trades.append({"ticker": tkr, "side": "BUY", "shares": shares_to_buy,
                               "px": round(px, 4), "cost": round(cost, 2), "fee": round(fee, 4),
                               "reason": "Rebalance"})

        self.update_nav()
        return trades

    def to_dict(self) -> dict:
        self.update_nav()
        return {
            "cash": round(self.cash, 2),
            "nav": round(self.nav, 2),
            "exposure": round(self.exposure, 4),
            "holdings": {t: h.to_dict() for t, h in self.holdings.items()},
            "realized_pnl": round(self.realized_pnl, 2),
            "fees_paid": round(self.fees_paid, 4),
            "slippage_paid": round(self.slippage_paid, 4),
            "turnover": round(self.turnover, 2),
        }
