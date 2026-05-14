"""Section 1-2: Master Theme Taxonomy + AI Exposure Scoring.

23 AI supercycle themes, multi-theme membership, AI exposure scores (0.0-1.0).
"""

# ── Theme Definitions ─────────────────────────────────────────

THEMES = {
    "AI_GPU_COMPUTE": {
        "label": "AI GPU/Compute",
        "tickers": ["NVDA", "AMD", "AVGO", "INTC", "QCOM", "TXN", "ADI", "MCHP",
                    "AMAT", "LRCX", "KLAC", "MU"],
        "max_candidates": 2,
        "color": "#ff4444",
    },
    "AI_ASIC_CUSTOM_SILICON": {
        "label": "AI ASIC/Custom Silicon",
        "tickers": ["AVGO", "MRVL", "AMD", "NVDA", "ADI"],
        "max_candidates": 2,
        "color": "#ff8844",
    },
    "HBM_MEMORY_STORAGE": {
        "label": "HBM/Memory/Storage",
        "tickers": ["MU", "WDC", "STX", "TXN", "ADI", "MCHP"],
        "max_candidates": 2,
        "color": "#ffaa44",
    },
    "OPTICAL_NETWORKING": {
        "label": "Optical/Interconnect",
        "tickers": ["LITE", "COHR", "CIEN", "FN", "IPGP", "GLW"],
        "max_candidates": 2,
        "color": "#ffcc44",
    },
    "CPO_SILICON_PHOTONICS": {
        "label": "CPO/Silicon Photonics",
        "tickers": ["LITE", "COHR", "GLW", "AVGO", "MRVL", "CIEN"],
        "max_candidates": 1,
        "color": "#ffee44",
    },
    "AI_NETWORKING_SWITCHING": {
        "label": "AI Networking/Switching",
        "tickers": ["ANET", "CSCO", "FFIV", "CIEN", "AVGO", "MRVL", "HPE", "DELL"],
        "max_candidates": 2,
        "color": "#88ff44",
    },
    "DATACENTER_INFRASTRUCTURE": {
        "label": "Datacenter Infrastructure",
        "tickers": ["DELL", "HPE", "VRT", "ETN", "JCI", "TT", "CARR", "EMR"],
        "max_candidates": 2,
        "color": "#44ff44",
    },
    "COOLING_THERMAL": {
        "label": "Cooling/Thermal",
        "tickers": ["VRT", "TT", "CARR", "JCI", "IR", "EMR", "ETN"],
        "max_candidates": 1,
        "color": "#44ff88",
    },
    "DATACENTER_POWER": {
        "label": "Datacenter Power",
        "tickers": ["VRT", "ETN", "GEV", "EMR", "JCI", "IR", "HON"],
        "max_candidates": 2,
        "color": "#44ffcc",
    },
    "GRID_UTILITIES": {
        "label": "Grid/Utilities",
        "tickers": ["SO", "DUK", "NEE", "D", "CEG", "VST"],
        "max_candidates": 1,
        "color": "#44ccff",
    },
    "NUCLEAR_AI": {
        "label": "Nuclear AI",
        "tickers": ["CEG", "VST", "BWXT"],
        "max_candidates": 1,
        "color": "#4488ff",
    },
    "DATACENTER_REITS": {
        "label": "Datacenter REITs",
        "tickers": ["AMT", "CCI", "PLD", "SPG", "EQIX", "DLR"],
        "max_candidates": 1,
        "color": "#4444ff",
    },
    "AI_SOFTWARE_PLATFORM": {
        "label": "AI Software Platform",
        "tickers": ["MSFT", "ORCL", "CRM", "NOW", "SNOW", "PLTR", "PANW", "CRWD", "ADBE"],
        "max_candidates": 2,
        "color": "#8844ff",
    },
    "AI_AGENT_APPLICATION": {
        "label": "AI Agent/Application",
        "tickers": ["MSFT", "NOW", "CRM", "PLTR", "SNOW"],
        "max_candidates": 1,
        "color": "#cc44ff",
    },
    "CYBERSECURITY_AI": {
        "label": "Cybersecurity AI",
        "tickers": ["PANW", "CRWD", "FTNT"],
        "max_candidates": 1,
        "color": "#ff44ff",
    },
    "HYPERSCALER_AI_CAPEX": {
        "label": "Hyperscaler AI Capex",
        "tickers": ["MSFT", "AMZN", "META", "GOOGL", "ORCL", "IBM", "TSLA", "NFLX"],
        "max_candidates": 2,
        "color": "#ff44cc",
    },
    "INDUSTRIAL_AI": {
        "label": "Industrial AI",
        "tickers": ["GE", "HON", "CAT", "DE", "EMR", "IR", "JCI", "ETN", "RTX", "BA"],
        "max_candidates": 1,
        "color": "#ff4488",
    },
    "AI_TELECOM_FIBER": {
        "label": "AI Telecom/Fiber",
        "tickers": ["CIEN", "VZ", "T", "TMUS", "GLW", "CCI"],
        "max_candidates": 1,
        "color": "#ff4466",
    },
    "EDGE_AI_CONSUMER": {
        "label": "Edge AI/Consumer",
        "tickers": ["AAPL", "QCOM", "TSLA", "AMZN", "META", "GOOGL", "NFLX"],
        "max_candidates": 1,
        "color": "#ff6644",
    },
    "FINANCIAL_AI": {
        "label": "Financial AI",
        "tickers": ["V", "MA", "JPM", "GS", "MS", "BLK", "SCHW", "BAC"],
        "max_candidates": 1,
        "color": "#44ff66",
    },
    "AI_HEALTHCARE": {
        "label": "AI Healthcare",
        "tickers": ["LLY", "ISRG", "TMO", "DHR", "SYK", "ABT", "REGN", "VRTX", "UNH", "BSX", "MDT", "EW"],
        "max_candidates": 1,
        "color": "#66ff44",
    },
    "DEFENSE_SOVEREIGN_AI": {
        "label": "Defense/Sovereign AI",
        "tickers": ["RTX", "LMT", "BA", "BWXT", "GE", "PLTR"],
        "max_candidates": 1,
        "color": "#44ffaa",
    },
    "ENERGY_AI_SUPERCYCLE": {
        "label": "Energy AI Supercycle",
        "tickers": ["XOM", "CVX", "COP", "EOG", "SLB", "CEG", "VST", "NEE"],
        "max_candidates": 1,
        "color": "#aaff44",
    },
}

# ── AI Exposure Scores (Section 2) ────────────────────────────

# Score definitions:
#   1.00 = Direct AI compute infrastructure core
#   0.90 = Major AI beneficiary
#   0.80 = Strong AI infrastructure exposure
#   0.70 = Significant AI platform exposure
#   0.50 = Partial AI ecosystem exposure
#   0.30 = Indirect AI exposure
#   0.00 = Non-AI defensive exposure

AI_EXPOSURE = {
    "NVDA": 1.00, "AVGO": 0.95, "ANET": 0.93, "VRT": 0.92,
    "MRVL": 0.88, "AMD": 0.87, "MU": 0.85, "AMAT": 0.83,
    "LRCX": 0.82, "PLTR": 0.82, "KLAC": 0.80, "SNOW": 0.78,
    "LITE": 0.78, "COHR": 0.77, "MSFT": 0.75, "SMCI": 0.75,
    "AMZN": 0.72, "GOOGL": 0.70, "META": 0.68, "CRM": 0.68,
    "NOW": 0.67, "PANW": 0.65, "CRWD": 0.65, "ORCL": 0.63,
    "ETN": 0.62, "GEV": 0.62, "TT": 0.60, "CARR": 0.58,
    "CIEN": 0.57, "FFIV": 0.55, "CSCO": 0.53, "DELL": 0.52,
    "HPE": 0.50, "ADBE": 0.50, "QCOM": 0.50, "TXN": 0.48,
    "ADI": 0.48, "MCHP": 0.45, "IBM": 0.45, "GLW": 0.43,
    "FN": 0.42, "IPGP": 0.40, "AAPL": 0.40, "TSLA": 0.38,
    "NFLX": 0.35, "CEG": 0.35, "VST": 0.33, "BWXT": 0.30,
    "SO": 0.25, "DUK": 0.25, "NEE": 0.25, "D": 0.22,
    "AMT": 0.20, "CCI": 0.20, "PLD": 0.18, "SPG": 0.15,
    "GE": 0.30, "HON": 0.28, "CAT": 0.25, "DE": 0.22,
    "EMR": 0.35, "IR": 0.30, "JCI": 0.30, "BA": 0.22,
    "LMT": 0.20, "RTX": 0.25, "LLY": 0.20, "ISRG": 0.22,
    "TMO": 0.20, "UNH": 0.18, "V": 0.10, "MA": 0.10,
    "JPM": 0.08, "GS": 0.08,
}


def get_ai_exposure(ticker: str) -> float:
    """Get AI exposure score for a ticker (0.0-1.0)."""
    return AI_EXPOSURE.get(ticker, 0.0)


def get_ticker_themes(ticker: str) -> list:
    """Get all themes a ticker belongs to."""
    themes = []
    for theme_key, theme_def in THEMES.items():
        if ticker in theme_def["tickers"]:
            themes.append(theme_key)
    return themes


def get_theme_tickers(theme_key: str) -> list:
    """Get all tickers in a theme."""
    return THEMES.get(theme_key, {}).get("tickers", [])


def get_all_universe_tickers() -> list:
    """All unique tickers across all 23 themes."""
    tickers = set()
    for theme_def in THEMES.values():
        tickers.update(theme_def["tickers"])
    return sorted(tickers)


def get_theme_color(ticker: str) -> str:
    """Get color for a ticker's primary theme."""
    themes = get_ticker_themes(ticker)
    if themes:
        return THEMES.get(themes[0], {}).get("color", "#888888")
    return "#888888"


def ticker_to_theme_map() -> dict:
    """Build ticker -> [themes] mapping."""
    m = {}
    for t in get_all_universe_tickers():
        m[t] = get_ticker_themes(t)
    return m
