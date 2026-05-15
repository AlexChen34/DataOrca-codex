from datetime import datetime
from pathlib import Path

import pandas as pd

from core.config import ROOT


REPORT_DIR = ROOT / "runs" / "reports"


def build_daily_report(regime: dict, ranked: pd.DataFrame, portfolio_summary: dict) -> str:
    top = ranked.head(8) if not ranked.empty else pd.DataFrame()
    lines = [
        "# DataWhale Daily Report",
        "",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "## Market Regime",
        "",
        f"- State: **{regime.get('state', 'Unknown')}**",
        f"- Checks: {regime.get('risk_points', 0)}/{regime.get('max_points', 0)}",
        "",
        "## Top Opportunities",
        "",
    ]
    if top.empty:
        lines.append("No ranked opportunities.")
    else:
        for _, row in top.iterrows():
            score = row.get("composite_score", row.get("score", 0))
            gate = row.get("decision_gate", "UNGATED")
            confidence = row.get("confidence_score", "-")
            lines.append(
                f"- {row['rank']}. **{row['ticker']}** score {score:.1f} "
                f"| confidence {confidence} | {gate}: {row['trend']} | {row['thesis']}"
            )
    lines += [
        "",
        "## Portfolio",
        "",
        f"- Holdings: {portfolio_summary.get('holdings', 0)}",
        f"- Estimated annual volatility: {portfolio_summary.get('annual_volatility', 0):.1f}%",
        f"- Average correlation: {portfolio_summary.get('avg_correlation', 0):.2f}",
        "",
    ]
    weights = portfolio_summary.get("target_weights", {})
    if weights:
        lines += ["### Target Weights", ""]
        for ticker, weight in weights.items():
            lines.append(f"- **{ticker}**: {weight * 100:.1f}%")
        lines.append("")
    backtest = portfolio_summary.get("backtest", [])
    if backtest:
        lines += ["### Portfolio Backtest", ""]
        for row in backtest:
            lines.append(
                f"- **{row.get('Name')}**: CAGR {row.get('CAGR %')}%, "
                f"Sharpe {row.get('Sharpe')}, Max DD {row.get('Max DD %')}%"
            )
        lines.append("")
    lines += [
        "## Notes",
        "",
        "- This report is for research and paper-trading workflow only.",
        "- Live orders remain disabled in DataWhale V2.",
    ]
    return "\n".join(lines)


def save_daily_report(markdown: str) -> Path:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORT_DIR / f"daily_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
    path.write_text(markdown, encoding="utf-8")
    return path


def list_reports() -> list[Path]:
    if not REPORT_DIR.exists():
        return []
    return sorted(REPORT_DIR.glob("daily_report_*.md"), reverse=True)
