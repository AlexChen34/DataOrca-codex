from core.config import load_config
from core.models import OrderPreview


def preview_order(symbol: str, side: str, quantity: float, price: float, current_portfolio_value: float) -> OrderPreview:
    cfg = load_config()["execution"]
    notional = abs(quantity * price)
    max_order_notional = float(cfg.get("max_order_notional", 25_000))
    max_position_pct = float(cfg.get("max_position_pct", 0.15))

    checks = [
        {
            "check": "Max order notional",
            "passed": notional <= max_order_notional,
            "detail": f"${notional:,.0f} <= ${max_order_notional:,.0f}",
        },
        {
            "check": "Max position weight",
            "passed": notional <= current_portfolio_value * max_position_pct,
            "detail": f"{notional / max(current_portfolio_value, 1):.1%} <= {max_position_pct:.1%}",
        },
        {
            "check": "Paper-first workflow",
            "passed": cfg.get("mode", "paper") == "paper",
            "detail": "Live orders require explicit future implementation",
        },
    ]
    approved_for_paper = all(c["passed"] for c in checks[:2])
    return OrderPreview(
        symbol=symbol.upper(),
        side=side,
        quantity=quantity,
        order_type="MKT preview",
        estimated_notional=round(notional, 2),
        risk_checks=checks,
        approved_for_paper=approved_for_paper,
        approved_for_live=False,
    )
