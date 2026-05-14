# TAB 11 — AI Scoring Lab (Institutional Rotation Engine)
with t11:
    st.header("AI Scoring Lab")

    c1, c2, c3 = st.columns([1.5, 1.5, 1])
    with c1:
        s_start = st.number_input("Start Year", 2010, 2030,
            value=st.session_state.get("scoring_start", 2022), key="scoring_start")
    with c2:
        s_end = st.number_input("End Year", 2010, 2030,
            value=st.session_state.get("scoring_end", 2026), key="scoring_end")
    with c3:
        st.write(""); st.write("")
        run_scoring = st.button("Run Scoring", key="run_scoring", use_container_width=True)

    if run_scoring:
        sd = f"{s_start}-01-01"; ed = f"{s_end}-12-31"
        with st.spinner(f"Running Institutional Scoring Engine {s_start}-{s_end}..."):
            from ai_strategies.scoring_backtest import run_all_scoring
            results = run_all_scoring(sd, ed, st.session_state.get("capital", 100000))
            st.session_state.scoring_results = results

    if "scoring_results" in st.session_state and st.session_state.scoring_results:
        results = st.session_state.scoring_results
        cap = st.session_state.get("capital", 100000)

        rows = []
        for name, r in results.items():
            label = name.split(": ")[1] if ": " in name else name
            rows.append({"Strategy": label,
                "Return": str(round(r["total_ret"])) + "%",
                "CAGR": str(round(r["cagr"])) + "%",
                "Sharpe": str(round(r["sharpe"], 2)),
                "MDD": str(round(r["mdd"])) + "%",
                "Refresh": "Frozen" if "Frozen" in name else ("12M" if "Annual" in name else ("6M" if "6-Month" in name else "3M")),
                "Universe": r.get("universe_size", "?"),
                "Trades": r["n_trades"],
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        st.caption(f"Backtest: {s_start}-{s_end} | 23 AI Themes | 6-Factor Composite | Hierarchical Theme Ranking | 4-Factor Regime | Signal T / Exec T+1 | 0.10% costs/side")

        # Equity curve
        fig_eq = go.Figure()
        colors = ["#00ff88", "#4488ff", "#ffdd00", "#ff44cc"]
        for i, (name, r) in enumerate(results.items()):
            if r.get("equity_curve"):
                eq = r["equity_curve"]
                short = name.split(": ")[1] if ": " in name else name
                fig_eq.add_trace(go.Scatter(
                    x=[e["date"] for e in eq], y=[e["equity"]/cap*100 for e in eq],
                    mode="lines", name=short, line=dict(width=2, color=colors[i])))
        fig_eq.update_layout(title="Equity Growth", template="plotly_dark", height=350,
            margin=dict(l=0,r=0,t=35,b=0), hovermode="x unified",
            xaxis_range=[f"{s_start}-01-01", f"{s_end}-12-31"])
        st.plotly_chart(fig_eq, use_container_width=True, key="scoring_equity_chart")

        # Scoring Dashboard
        st.divider()
        st.markdown("### Factor Scoring Dashboard (Latest Week)")
        r1 = results.get(list(results.keys())[0], {})
        latest = r1.get("latest_scored", [])
        if latest:
            scored_df = pd.DataFrame(latest)
            def score_color(val):
                if val >= 0.75: return "background-color: rgba(0,255,136,0.25); color: #00ff88; font-weight: bold"
                if val >= 0.60: return "background-color: rgba(68,136,255,0.2); color: #89b4fa"
                if val >= 0.45: return "background-color: rgba(255,221,0,0.15); color: #f9e2af"
                return "color: #6c7086"
            display_cols = ["ticker","final_score","mom_score","rs_score","earnings_score",
                "ai_exposure_score","flow_score","vol_quality_score","themes","rank"]
            avail = [c for c in display_cols if c in scored_df.columns]
            styled = scored_df[avail].head(30).style.applymap(
                score_color, subset=["final_score"]).format({
                "final_score": "{:.3f}","mom_score": "{:.3f}","rs_score": "{:.3f}",
                "earnings_score": "{:.3f}","ai_exposure_score": "{:.3f}",
                "flow_score": "{:.3f}","vol_quality_score": "{:.3f}",
            })
            st.dataframe(styled, use_container_width=True, height=600)

        # Scoring Legend
        st.divider()
        st.markdown("### Scoring Color Legend")
        leg = [
            ["0.75 - 1.00", "Green", "Elite: top-tier AI infrastructure leaders"],
            ["0.60 - 0.75", "Blue", "Strong: solid AI exposure + momentum + fundamentals"],
            ["0.45 - 0.60", "Yellow", "Moderate: partial AI exposure or mixed signals"],
            ["0.00 - 0.45", "Gray", "Weak: low AI exposure or negative momentum"],
        ]
        st.dataframe(pd.DataFrame(leg, columns=["Score Range","Color","Description"]),
            use_container_width=True, hide_index=True)

        # Factor Weights
        st.divider()
        st.markdown("### Factor Weights (Section 5)")
        fw = [
            ["Momentum (12M-1M)", "35%", "close[t-21]/close[t-252]-1, percentile-ranked"],
            ["Relative Strength", "20%", "3M return minus cross-sectional median"],
            ["Earnings Revision", "15%", "4Q return as revenue growth proxy"],
            ["AI Exposure Score", "15%", "Theme-based 0.0-1.0 exposure score"],
            ["Institutional Flow", "10%", "close/SMA_50, percentile-ranked"],
            ["Volatility Quality", "5%", "1 - percentile_rank(ATR_20/close)"],
        ]
        st.dataframe(pd.DataFrame(fw, columns=["Factor","Weight","Formula"]),
            use_container_width=True, hide_index=True)

        # Trade Log
        st.divider()
        st.markdown("### Trade Log")
        trade_map = {}
        for key, r in results.items():
            if r and r.get("trades"):
                label = key.split(": ")[1] if ": " in key else key
                trade_map[label] = r
        sel_strat = st.selectbox("Strategy", list(trade_map.keys()), key="scoring_trade_sel")
        sel_r = trade_map.get(sel_strat, r1)
        trades = sel_r.get("trades", [])
        if trades:
            with st.expander(f"Trade Log: {sel_strat} ({len(trades)} trades)", expanded=False):
                tdf = pd.DataFrame(trades)
                c = ["signal_date","execution_date","ticker","side","shares","signal_price","execution_price","gross","fee","reason"]
                av = [x for x in c if x in tdf.columns]
                if "signal_price" in tdf.columns: tdf["signal_price"] = tdf["signal_price"].round(2)
                if "execution_price" in tdf.columns: tdf["execution_price"] = tdf["execution_price"].round(2)
                if "gross" in tdf.columns: tdf["gross"] = tdf["gross"].round(0).astype(int)
                if "fee" in tdf.columns: tdf["fee"] = tdf["fee"].round(2)
                if "signal_price" in tdf.columns and "execution_price" in tdf.columns:
                    m = tdf["signal_price"] > 0
                    tdf["diff_pct"] = ""
                    tdf.loc[m, "diff_pct"] = ((tdf.loc[m,"execution_price"]-tdf.loc[m,"signal_price"])/tdf.loc[m,"signal_price"]*100).round(2).astype(str)+"%"
                st.dataframe(tdf[av+(["diff_pct"] if "diff_pct" in tdf.columns else [])], use_container_width=True, height=300)

        # Regime
        st.divider()
        if r1.get("regime_history"):
            rh = r1["regime_history"]
            ip = sum(1 for x in rh if x.get("state") in ("FULL_RISK_ON","MODERATE_RISK"))/len(rh)*100
            st.metric("In-Market % (Section 4 Regime)", f"{ip:.0f}%")
            rc = {}
            for x in rh:
                s = x.get("state","?")
                rc[s] = rc.get(s,0)+1
            for s, c in sorted(rc.items()):
                st.caption(f"{s}: {c} weeks ({c/len(rh)*100:.0f}%)")

    else:
        st.info("Click Run Scoring to start the full institutional 6-factor composite scoring engine.")
        st.caption("23 AI Themes | 6-Factor Composite | Hierarchical Theme Ranking | 4-Factor Equal-Weight Regime | Signal T / Exec T+1 | 0.10% costs/side")
