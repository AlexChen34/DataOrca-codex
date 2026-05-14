# TAB 12 — Institutional Multi-Layer Theme Dashboard
@st.cache_data(ttl=600, show_spinner=False)
def _run_ml_analysis(sd, ed, capital):
    """Cached scoring backtest — recomputes only when date range changes."""
    from ai_strategies.scoring_backtest import run_scoring_backtest
    return run_scoring_backtest(sd, ed, capital)

with t12:
    st.header("Institutional Multi-Layer Theme Dashboard")

    c1, c2, c3 = st.columns([1.5, 1.5, 1])
    with c1:
        ml_start = st.number_input("Start Year", 2010, 2030,
            value=st.session_state.get("ml_start", 2024), key="ml_start")
    with c2:
        ml_end = st.number_input("End Year", 2010, 2030,
            value=st.session_state.get("ml_end", 2026), key="ml_end")
    with c3:
        st.write(""); st.write("")
        run_ml = st.button("Run Analysis", key="run_ml", use_container_width=True)

    if run_ml:
        sd = f"{ml_start}-01-01"; ed = f"{ml_end}-12-31"
        with st.spinner(f"Running Multi-Layer Analysis {ml_start}-{ml_end}..."):
            r = _run_ml_analysis(sd, ed, st.session_state.get("capital", 100000))
            st.session_state.ml_result = r

    if "ml_result" in st.session_state and st.session_state.ml_result:
        r = st.session_state.ml_result
        r1 = r

        # ── LAYER 1: Theme Heatmap ──
        st.divider()
        st.markdown("### Layer 1-2: Theme Score Heatmap (23 AI Themes)")

        theme_scores = r1.get("latest_theme_scores", [])
        if isinstance(theme_scores, pd.DataFrame):
            theme_df = theme_scores
        elif theme_scores:
            theme_df = pd.DataFrame(theme_scores)
        else:
            theme_df = pd.DataFrame()

        if not theme_df.empty:
            # Color bars
            theme_df["color_bar"] = theme_df["avg_score"].apply(
                lambda s: f"background-color: rgba(0,255,136,{s:.2f})" if s > 0.5
                else f"background-color: rgba(255,170,0,{s:.2f})" if s > 0.3
                else f"background-color: rgba(255,68,68,{max(0.1,s):.2f})")
            display = theme_df[["theme","avg_score","top_stock","top_score","n_stocks","max_candidates"]]
            display["avg_score"] = display["avg_score"].apply(lambda x: f"{x:.3f}")
            display["top_score"] = display["top_score"].apply(lambda x: f"{x:.3f}")
            st.dataframe(display, use_container_width=True, hide_index=True, height=500)

        # ── Theme Trend Chart ──
        st.divider()
        st.markdown("### Theme Score Trend (Layer 1-2 Evolution)")

        theme_history = r1.get("theme_score_history", [])
        if theme_history and len(theme_history) >= 3:
            # Build DataFrame from history
            th_rows = []
            for snap in theme_history:
                d = snap.get("date","")
                for t in snap.get("themes",[]):
                    th_rows.append({"date": d, "theme": t["theme"], "score": t["avg_score"]})
            if th_rows:
                th_df = pd.DataFrame(th_rows)
                th_df["date"] = pd.to_datetime(th_df["date"])
                # Pivot to get theme x date matrix
                pivot = th_df.pivot_table(values="score", index="date", columns="theme", aggfunc="mean")
                # Fill missing with interpolation
                pivot = pivot.interpolate(method="linear", limit=3).fillna(method="bfill").fillna(method="ffill")

                # Show top 8 themes by latest score
                latest_scores = pivot.iloc[-1].sort_values(ascending=False)
                top8 = latest_scores.head(8).index.tolist()

                fig_th = go.Figure()
                from ai_strategies.themes import THEMES
                for theme_label in top8:
                    if theme_label not in pivot.columns:
                        continue
                    # Find theme key for color
                    color = "#888888"
                    for tk, td in THEMES.items():
                        if td["label"] == theme_label:
                            color = td.get("color", "#888888")
                            break
                    fig_th.add_trace(go.Scatter(
                        x=pivot.index, y=pivot[theme_label],
                        mode="lines", name=theme_label,
                        line=dict(width=2, color=color),
                        connectgaps=True,
                    ))
                fig_th.update_layout(
                    title="Top 8 Theme Scores Over Time",
                    template="plotly_dark", height=400,
                    margin=dict(l=0,r=0,t=35,b=0),
                    hovermode="x unified",
                    legend=dict(orientation="h", y=1.15),
                    xaxis_title="",
                    yaxis_title="Theme Avg Score (0-1)",
                )
                st.plotly_chart(fig_th, use_container_width=True, key="theme_trend_chart")
                st.caption("Shows how the average 6-factor composite score of each theme's top 3 stocks evolved week by week. Rising lines = theme gaining momentum. Falling = theme losing strength. Crossovers indicate rotation.")
        else:
            st.caption("Theme trend chart requires at least 3 weeks of data. Try a wider date range.")

        # ── LAYER 2: Rotation Detection ──
        st.divider()
        st.markdown("### Layer 3: Capital Rotation Detection")

        acc = r1.get("accelerating", [])
        dec = r1.get("decelerating", [])
        signals = r1.get("rotation_signals", [])

        if acc or dec:
            rc1, rc2 = st.columns(2)
            with rc1:
                st.markdown("**Accelerating Themes** (rank rising)")
                if acc:
                    adf = pd.DataFrame(acc)
                    st.dataframe(adf[["theme","rank_change","intensity","prev_rank","curr_rank"]],
                        use_container_width=True, hide_index=True)
                else:
                    st.caption("No accelerating themes detected")
            with rc2:
                st.markdown("**Decelerating Themes** (rank falling)")
                if dec:
                    ddf = pd.DataFrame(dec)
                    st.dataframe(ddf[["theme","rank_change","intensity","prev_rank","curr_rank"]],
                        use_container_width=True, hide_index=True)
                else:
                    st.caption("No decelerating themes detected")

            if signals:
                st.markdown("**Rotation Signals**")
                for s in signals:
                    st.info(s)
        else:
            st.caption("Rotation detection requires at least 2 weeks of data. Try a wider date range.")

        # ── LAYER 3: Multi-Layer Stock Universe ──
        st.divider()
        st.markdown("### Layer 4: Stock Universe with Multi-Theme Membership")

        latest = r1.get("latest_scored", [])
        if latest:
            sdf = pd.DataFrame(latest)
            # Color by final_score
            def score_color(val):
                if val >= 0.75: return "background-color: rgba(0,255,136,0.25); color: #00ff88; font-weight: bold"
                if val >= 0.60: return "background-color: rgba(68,136,255,0.2); color: #89b4fa"
                if val >= 0.45: return "background-color: rgba(255,221,0,0.15); color: #f9e2af"
                return "color: #6c7086"
            display = sdf[["ticker","final_score","mom_score","rs_score","earnings_score",
                "ai_exposure_score","flow_score","vol_quality_score","themes","rank","rotation_tags"]]
            display = display.head(25)
            styled = display.style.applymap(score_color, subset=["final_score"]).format({
                "final_score":"{:.3f}","mom_score":"{:.3f}","rs_score":"{:.3f}",
                "earnings_score":"{:.3f}","ai_exposure_score":"{:.3f}",
                "flow_score":"{:.3f}","vol_quality_score":"{:.3f}",
            })
            st.dataframe(styled, use_container_width=True, height=500)

        # ── LAYER 4: Regime + Allocation ──
        st.divider()
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("### Market Regime (4-Factor)")
            if r1.get("regime_history"):
                rh = r1["regime_history"]
                ip = sum(1 for x in rh if x.get("state") in ("FULL_RISK_ON","MODERATE_RISK"))/len(rh)*100
                st.metric("In-Market %", f"{ip:.0f}%")
                rc = {}
                for x in rh:
                    s = x.get("state","?")
                    rc[s] = rc.get(s,0)+1
                for s, c in sorted(rc.items()):
                    pct = c/len(rh)*100
                    color = "#00ff88" if s == "FULL_RISK_ON" else "#89b4fa" if s == "MODERATE_RISK" \
                        else "#f9e2af" if s == "DEFENSIVE" else "#f38ba8"
                    st.markdown(f"<span style='color:{color}'>●</span> {s}: {c} weeks ({pct:.0f}%)",
                        unsafe_allow_html=True)

        with c2:
            st.markdown("### Portfolio Allocation")
            st.markdown("**6-Factor Institutional Scoring System**")
            fw = [
                ["Momentum (12M-1M)", "35%", "close[t-21]/close[t-252]-1"],
                ["Relative Strength", "20%", "3M return vs cross-sectional median"],
                ["Earnings Revision", "15%", "4Q return as revenue growth proxy"],
                ["AI Exposure Score", "15%", "Theme-based 0.0-1.0"],
                ["Institutional Flow", "10%", "close/SMA_50"],
                ["Volatility Quality", "5%", "1 - percentile_rank(ATR_20/close)"],
            ]
            fwdf = pd.DataFrame(fw, columns=["Factor","Weight","Formula"])
            st.dataframe(fwdf, use_container_width=True, hide_index=True)

        # ── LAYER 5: Scoring Color Legend ──
        st.divider()
        st.markdown("### Scoring Color Legend")
        leg = [
            ["0.75 - 1.00", "Green (#00ff88)", "Elite: top-tier AI infrastructure leaders"],
            ["0.60 - 0.75", "Blue (#4488ff)", "Strong: solid AI exposure + momentum + fundamentals"],
            ["0.45 - 0.60", "Yellow (#ffdd00)", "Moderate: partial AI exposure or mixed signals"],
            ["0.00 - 0.45", "Gray (#6c7086)", "Weak: low AI exposure or negative momentum"],
        ]
        st.dataframe(pd.DataFrame(leg, columns=["Score Range","Color","Description"]),
            use_container_width=True, hide_index=True)

        # ── Trade log ──
        st.divider()
        st.markdown("### Trade Log")
        trade_map = {}
        for key, r in results.items():
            if r and r.get("trades"):
                label = key.split(": ")[1] if ": " in key else key
                trade_map[label] = r
        sel_s = st.selectbox("Strategy", list(trade_map.keys()), key="ml_trade_sel")
        sr = trade_map.get(sel_s, r1)
        trades = sr.get("trades", [])
        if trades:
            with st.expander(f"{len(trades)} trades", expanded=False):
                tdf = pd.DataFrame(trades)
                c = ["signal_date","execution_date","ticker","side","shares","signal_price","execution_price","gross","fee","reason"]
                av = [x for x in c if x in tdf.columns]
                if "signal_price" in tdf.columns: tdf["signal_price"] = tdf["signal_price"].round(2)
                if "execution_price" in tdf.columns: tdf["execution_price"] = tdf["execution_price"].round(2)
                if "gross" in tdf.columns: tdf["gross"] = tdf["gross"].round(0).astype(int)
                if "fee" in tdf.columns: tdf["fee"] = tdf["fee"].round(2)
                st.dataframe(tdf[av], use_container_width=True, height=250)

    else:
        st.info("Click Run Analysis to activate the Multi-Layer Theme Dashboard.")
        st.caption("23 AI Themes | 4-Layer Architecture | 4 Portfolio Types | Theme Discovery | Rotation Detection | 6-Factor Scoring | 4-Factor Regime")
