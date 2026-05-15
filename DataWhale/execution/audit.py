import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from core.config import ROOT
from core.models import OrderPreview


AUDIT_PATH = ROOT / "runs" / "paper_audit.jsonl"


def record_paper_intent(preview: OrderPreview) -> Path:
    AUDIT_PATH.parent.mkdir(exist_ok=True)
    row = asdict(preview)
    row["recorded_at"] = datetime.now(timezone.utc).isoformat()
    row["event"] = "paper_intent"
    with AUDIT_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return AUDIT_PATH


def read_audit(limit: int = 20) -> pd.DataFrame:
    if not AUDIT_PATH.exists():
        return pd.DataFrame()
    rows = []
    with AUDIT_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows[-limit:])
    cols = ["recorded_at", "symbol", "side", "quantity", "order_type", "estimated_notional", "approved_for_paper"]
    return df[[c for c in cols if c in df.columns]].sort_values("recorded_at", ascending=False)
