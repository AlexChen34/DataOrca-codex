import importlib.util
import subprocess
from pathlib import Path


OPTIONAL_PACKAGES = {
    "vectorbt": "Fast vectorized backtests and parameter sweeps",
    "pypfopt": "PyPortfolioOpt efficient frontier workflows",
    "riskfolio": "Riskfolio-Lib advanced portfolio risk optimization",
    "talib": "TA-Lib technical indicator backend",
    "openbb": "OpenBB data/research adapter",
    "yahooquery": "Batch Yahoo Finance fundamentals adapter",
    "qlib": "Microsoft Qlib AI quant research adapter",
}


def optional_dependency_status() -> list[dict]:
    rows = []
    for package, purpose in OPTIONAL_PACKAGES.items():
        rows.append({
            "Package": package,
            "Installed": importlib.util.find_spec(package) is not None,
            "Role": purpose,
        })
    return rows


def git_commit(root: Path) -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        return result.stdout.strip() or "unknown"
    except Exception:
        return "unknown"
