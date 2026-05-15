# DataWhale PM Review

Reviewed:

- `../SYSTEM_REBUILD_FRAMEWORK.md`
- `../DEVELOPMENT_UI_REVIEW.md`

## Decision

The direction is approved, but the first build must be an MVP, not a full platform rewrite.

DataWhale V1 should prove:

- The workflow is understandable.
- The app is fast.
- Local data works.
- Strategy results use one schema.
- Strategy approval/retirement is visible.
- Portfolio targets and execution previews are safe.
- Heavy frameworks are optional adapters, not startup dependencies.

## V1 Scope

Included:

- Today dashboard.
- Single-stock decision page.
- Portfolio target allocation page.
- Strategy registry and basic backtest.
- Paper execution preview with guardrails.
- System health and optional dependency checks.

Excluded from V1:

- Live trading.
- Full broker order routing.
- OpenBB data adapter.
- Qlib model training.
- Lean/vn.py runtime.
- FinRL live or paper strategy.
- Large asynchronous job queue.

## PM Acceptance Criteria

- First render should be fast from local cache.
- Every page must work without broker credentials.
- User should know what to do next from each page.
- No strategy appears as "approved" unless it has basic benchmark gates.
- No live order can be submitted.
- Optional dependencies are visible but not required.

## Next Product Milestone

Once V1 is accepted, build V2 around one complete workflow:

1. Select ticker/universe.
2. Score and rank.
3. Run approved strategy backtest.
4. Generate portfolio plan.
5. Record paper trade.
6. Produce daily report.
