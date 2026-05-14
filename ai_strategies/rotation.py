"""Rotation Detection + Theme Aggregation + Multi-Portfolio Types.

Enhances the scoring engine with:
  1. Theme-level aggregation scoring
  2. Week-over-week rotation detection
  3. Rotation tags for individual stocks
  4. 4 portfolio construction variants
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple
from . import themes as th
from . import scoring


def compute_theme_scores(scored_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate individual stock scores into theme-level scores.
    For each theme, average the top 3 stocks' final_score.
    Returns DataFrame with theme_key, avg_score, top_stocks, n_stocks.
    """
    theme_data = []
    for theme_key, theme_def in th.THEMES.items():
        tickers = theme_def["tickers"]
        # Filter scored stocks that are in this theme
        theme_stocks = scored_df[scored_df["ticker"].isin(tickers)]
        if theme_stocks.empty:
            continue
        top3 = theme_stocks.head(3)
        avg_score = top3["final_score"].mean()
        theme_data.append({
            "theme": theme_def["label"],
            "theme_key": theme_key,
            "avg_score": round(avg_score, 4),
            "top_stock": top3.iloc[0]["ticker"] if len(top3) > 0 else "",
            "top_score": round(top3.iloc[0]["final_score"], 4) if len(top3) > 0 else 0,
            "n_stocks": len(theme_stocks),
            "color": theme_def["color"],
            "max_candidates": theme_def["max_candidates"],
        })
    return pd.DataFrame(theme_data).sort_values("avg_score", ascending=False).reset_index(drop=True)


def detect_rotation(prev_theme_scores: pd.DataFrame,
                    curr_theme_scores: pd.DataFrame) -> dict:
    """Detect theme rotation by comparing week-over-week theme rankings.
    Returns dict with accelerating themes, decelerating themes, and rotation signals.
    """
    if prev_theme_scores is None or prev_theme_scores.empty:
        return {"accelerating": [], "decelerating": [], "rotation_active": False,
                "rotation_signals": [], "stock_tags": {}}

    prev_ranks = {}
    for i, row in prev_theme_scores.iterrows():
        prev_ranks[row["theme_key"]] = i + 1

    curr_ranks = {}
    for i, row in curr_theme_scores.iterrows():
        curr_ranks[row["theme_key"]] = i + 1

    accelerating = []
    decelerating = []
    stock_tags = {}

    for theme_key in curr_ranks:
        prev_r = prev_ranks.get(theme_key, 99)
        curr_r = curr_ranks[theme_key]
        delta = prev_r - curr_r  # positive = moving UP in rank (accelerating)
        if delta >= 3:
            accelerating.append({
                "theme": th.THEMES[theme_key]["label"],
                "theme_key": theme_key,
                "rank_change": delta,
                "prev_rank": prev_r,
                "curr_rank": curr_r,
                "intensity": "strong" if delta >= 5 else "moderate",
            })
            # Tag all stocks in this theme
            for t in th.THEMES[theme_key]["tickers"]:
                stock_tags[t] = stock_tags.get(t, []) + [f"rotation_accelerating"]
        elif delta <= -3:
            decelerating.append({
                "theme": th.THEMES[theme_key]["label"],
                "theme_key": theme_key,
                "rank_change": delta,
                "prev_rank": prev_r,
                "curr_rank": curr_r,
                "intensity": "strong" if delta <= -5 else "moderate",
            })
            for t in th.THEMES[theme_key]["tickers"]:
                stock_tags[t] = stock_tags.get(t, []) + [f"rotation_decelerating"]

    # Rotation signals: detect multi-theme directional shifts
    signals = []
    if len(accelerating) >= 3:
        acc_themes = [a["theme"] for a in accelerating[:3]]
        signals.append(f"Rotation into: {', '.join(acc_themes)}")
    if len(decelerating) >= 3:
        dec_themes = [d["theme"] for d in decelerating[:3]]
        signals.append(f"Rotation out of: {', '.join(dec_themes)}")

    return {
        "accelerating": accelerating,
        "decelerating": decelerating,
        "rotation_active": len(accelerating) > 0 or len(decelerating) > 0,
        "rotation_signals": signals,
        "stock_tags": stock_tags,
    }


def apply_rotation_tags(scored_df: pd.DataFrame, stock_tags: dict) -> pd.DataFrame:
    """Apply rotation tags to scored DataFrame."""
    df = scored_df.copy()
    tags_col = []
    for _, row in df.iterrows():
        t = row["ticker"]
        tgs = stock_tags.get(t, [])
        tags_col.append(", ".join(tgs) if tgs else "")
    df["rotation_tags"] = tags_col
    return df


def build_portfolio(scored_df: pd.DataFrame, portfolio_type: str,
                    max_positions: int = 15) -> List[str]:
    """Build portfolio by type.

    Types:
      - "aggressive": Top momentum leaders, no theme cap, max 10 positions
      - "institutional": Hierarchical theme selection (current default), max 15
      - "ai_infra": Only core AI infrastructure themes (GPU, ASIC, HBM, Optical,
                    Networking, Datacenter, Power, Cooling), max 12
      - "compounders": High AI exposure (>0.5) + low volatility (vol_quality > 0.5),
                       max 8 positions
    """
    df = scored_df.copy()

    if portfolio_type == "aggressive":
        # Top N by pure momentum, no theme constraints
        df = df.sort_values("mom_score", ascending=False)
        return df["ticker"].head(max(10, max_positions)).tolist()

    elif portfolio_type == "ai_infra":
        # Only core infrastructure themes
        infra_themes = ["AI_GPU_COMPUTE", "AI_ASIC_CUSTOM_SILICON", "HBM_MEMORY_STORAGE",
                        "OPTICAL_NETWORKING", "AI_NETWORKING_SWITCHING",
                        "DATACENTER_INFRASTRUCTURE", "DATACENTER_POWER",
                        "COOLING_THERMAL", "CPO_SILICON_PHOTONICS"]
        infra_tickers = set()
        for tk in infra_themes:
            infra_tickers.update(th.get_theme_tickers(tk))
        df = df[df["ticker"].isin(infra_tickers)]
        return scoring.select_candidates(df, max(12, max_positions))

    elif portfolio_type == "compounders":
        # High AI exposure + quality (low vol)
        df = df[(df["ai_exposure_score"] > 0.5) & (df["vol_quality_score"] > 0.5)]
        df = df.sort_values("final_score", ascending=False)
        return df["ticker"].head(max(8, max_positions // 2)).tolist()

    else:  # "institutional" — default
        return scoring.select_candidates(df, max_positions)
