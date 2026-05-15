# DataWhale V2 Release Notes

## PM Goal

Fill the practical gaps from V1 without making the app heavy or unsafe.

## Added

- Daily report generation from the Today page.
- Single-stock benchmark context against configured benchmarks.
- Portfolio rebalance table from editable current weights to target weights.
- Strategy Lab workflow modes:
  - Registry
  - Backtest
  - Walk-Forward
  - Parameter Sensitivity
- Approval gates for backtest results:
  - Beat buy-and-hold
  - Sharpe >= 0.60
  - Max drawdown <= 35%
- Persistent paper audit log in `runs/paper_audit.jsonl`.
- Recent paper audit and report files in System.

## Still Intentionally Disabled

- Live order submission.
- Automatic broker trading.
- Heavy framework imports at startup.
- OpenBB/Qlib/Lean/vn.py/FinRL integration in the main runtime.

## Performance Standard

Smoke-test page timings on local cache:

- Today: about 1.5s
- Single Stock: about 1.2s
- Portfolio: about 0.2s
- Strategy Lab: about 0.01s initial render
- Execution: about 0.03s
- System: about 0.08s

## Next Best Step

Build V3 around a real strategy validation pipeline:

1. Add VectorBT adapter behind optional import.
2. Batch test approved/probation strategies across the default universe.
3. Produce a strategy retirement report.
4. Promote only robust strategies into Today and Portfolio recommendations.
