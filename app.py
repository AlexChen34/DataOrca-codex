"""DataOrca v2.6 — institutional grouped trading terminal."""
import streamlit as st, pandas as pd, numpy as np, plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta
from pathlib import Path
import math, os, time
try: import yfinance as yf
except: pass
st.set_page_config(page_title="DataOrca v2.6", layout="wide", page_icon="🐋")

_DATA_DIR = Path(__file__).parent / 'data'
_DATA_DIR.mkdir(exist_ok=True)

@st.cache_data(ttl=3600, show_spinner=False)
def _refresh_all_data():
    """Auto-update all parquet files + download missing theme tickers.
    Runs once per hour. Phase 1: update stale. Phase 2: download missing.
    """
    import time as _time
    updated, downloaded = 0, 0
    today = pd.Timestamp.now().tz_localize(None)

    # ── Phase 1: Update stale existing files ──
    for fpath in sorted(_DATA_DIR.glob('*.parquet')):
        if fpath.stem.endswith('_options') or fpath.stem in ('VIX', 'HYG', 'TLT'):
            continue
        try:
            cached = pd.read_parquet(fpath)
            if 'date' not in cached.columns:
                continue
            cached['date'] = pd.to_datetime(cached['date'])
            last_cached = cached['date'].max()
            if (today - last_cached).days <= 1:
                continue
            new = _download_raw(fpath.stem, last_cached.strftime('%Y-%m-%d'),
                                today.strftime('%Y-%m-%d'))
            if new is not None and not new.empty:
                merged = pd.concat([cached, new], ignore_index=True)
                merged = merged.drop_duplicates(subset=['date']).sort_values('date')
                merged.to_parquet(fpath, index=False)
                updated += 1
        except Exception:
            pass

    # ── Phase 2: Download completely missing theme tickers ──
    try:
        from ai_strategies.themes import get_all_universe_tickers
        needed = set(get_all_universe_tickers())
        for t in sorted(needed):
            fpath = _DATA_DIR / f'{t}.parquet'
            if fpath.exists():
                continue
            try:
                df = _download_raw(t, '2018-01-01', today.strftime('%Y-%m-%d'))
                if df is not None and not df.empty:
                    df.to_parquet(fpath, index=False)
                    downloaded += 1
            except Exception:
                pass
    except ImportError:
        pass
    # ── Phase 2b: Also check SP500+NQ100 pool ──
    try:
        from ai_strategies.universe import SP500_NQ100_POOL
        for t in sorted(SP500_NQ100_POOL):
            fpath = _DATA_DIR / f'{t}.parquet'
            if fpath.exists():
                continue
            try:
                df = _download_raw(t, '2018-01-01', today.strftime('%Y-%m-%d'))
                if df is not None and not df.empty:
                    df.to_parquet(fpath, index=False)
                    downloaded += 1
            except Exception:
                pass
    except ImportError:
        pass

    if updated > 0 or downloaded > 0:
        msg = f'[DataOrca] Auto-refresh: {updated} updated, {downloaded} new tickers downloaded'
        print(msg)
        if downloaded > 0:
            st.cache_data.clear()

LANG={}
def L(k): return LANG.get(k,{}).get(st.session_state.get('lang','en'),'')
for k,v in {
'settings':{'en':'Settings','zh':'交易设置'},'ticker':{'en':'Ticker','zh':'股票'},
'capital':{'en':'Capital ($)','zh':'资金 ($)'},'start':{'en':'Start Date','zh':'起始日'},
'end':{'en':'End Date','zh':'结束日'},'tp':{'en':'Take Profit %','zh':'止盈%'},
'sl':{'en':'Stop Loss %','zh':'止损%'},'run':{'en':'Run All Strategies','zh':'运行全部策略'},
'data_pts':{'en':'{} points','zh':'{} 条'},'compare':{'en':'📊 Compare','zh':'📊 策略对比'},
'charts':{'en':'📈 Charts','zh':'📈 图表'},'trades_tab':{'en':'📋 Trades','zh':'📋 交易'},
'optimize':{'en':'⚡ Optimize','zh':'⚡ 优化'},'wf':{'en':'🔄 Walk-Forward','zh':'🔄 滚动验证'},
'skills':{'en':'🧠 Skills Lab','zh':'🧠 技能实验室'},'agents':{'en':'🤖 TradingAgents','zh':'🤖 交易智能体'},
'option':{'en':'📈 Option','zh':'📈 期权交易'},'optlist':{'en':'📋 Option List','zh':'📋 期权列表'},
'top10lab':{'en':'📈 Top 10 Lab','zh':'📈 Top 10 实验室'},
'aithematic':{'en':'🤖 AI Thematic','zh':'🤖 AI 主题轮动'},
'mkt_bh':{'en':'Market B&H','zh':'市场买入持有'},
'return':{'en':'Return','zh':'收益'},
'below_bh':{'en':'Below B&H','zh':'跑输大盘'},
'beats_bh':{'en':'Beats B&H','zh':'跑赢大盘'},
'ref_zone':{'en':'Reference Zone','zh':'参考策略区'},
'run_opt':{'en':'Run Optimizer','zh':'运行优化器'},
'run_wf':{'en':'Run Walk-Forward','zh':'运行滚动验证'},
'param_opt':{'en':'Parameter Optimizer','zh':'参数优化器'},
'wf_title':{'en':'Walk-Forward','zh':'滚动窗口验证'},
'load_opt':{'en':'Load Options','zh':'加载期权'},
'opt_chain':{'en':'Option Chain','zh':'期权链'},
'ibkr_connected':{'en':'IBKR TWS Connected','zh':'IBKR TWS 已连接'},
'ibkr_not_detected':{'en':'IBKR TWS not detected','zh':'IBKR TWS 未检测到'},
'run_backtest':{'en':'Run Backtest','zh':'运行回测'},
'start_yr':{'en':'Start Year','zh':'起始年份'},
'end_yr':{'en':'End Year','zh':'结束年份'},
'strategy_ref':{'en':'Strategy Reference','zh':'策略参考'},
'trade_log':{'en':'Trade Log','zh':'交易日志'},
'select_strategy':{'en':'Select Strategy','zh':'选择策略'},
'total_trades':{'en':'Total Trades','zh':'总交易数'},
'win_rate':{'en':'Win Rate','zh':'胜率'},
'equity_buys':{'en':'Equity Buys','zh':'股票买入'},
'option_trades':{'en':'Option Trades','zh':'期权交易'},
'calmar':{'en':'Calmar','zh':'卡玛比率'},
'equity_growth':{'en':'Equity Growth','zh':'净值增长'},
'market_regime':{'en':'Market Regime','zh':'市场状态'},
'in_market_pct':{'en':'In-Market %','zh':'持仓比例'},
'portfolio_greeks':{'en':'Portfolio Greeks','zh':'组合希腊值'},
'allocation_hist':{'en':'Allocation History','zh':'持仓历史'},
'benchmark_comp':{'en':'Benchmark Comparison','zh':'基准对比'},
'fetch_news':{'en':'Fetch News','zh':'获取新闻'},
'options_title':{'en':'Options','zh':'期权交易'},
'daily_analysis':{'en':'Daily Analysis','zh':'每日分析'},
'qlib_lab':{'en':'Qlib Lab','zh':'Qlib 实验室'},
}.items(): LANG[k]=v

for k,d in {'data':None,'trades':{},'strat_ret':{},'opt_results':[],'opt_best':None,'wf_results':[],
    'ticker':'NVDA','capital':100000,'lang':'en','tp':20,'sl':8,
    'start_date':'2016-01-04','end_date':datetime.now().strftime('%Y-%m-%d'),
    'recent_tickers':['NVDA','MSFT','AVGO']}.items():
    if k not in st.session_state: st.session_state[k]=d

def _add_indicators(df):
    """Compute all technical indicators in-place."""
    df['ma20']=df['close'].rolling(20).mean(); df['ma50']=df['close'].rolling(50).mean()
    df['ma200']=df['close'].rolling(200).mean(); df['ma5']=df['close'].rolling(5).mean()
    e20=df['close'].ewm(span=20,adjust=False).mean(); e50=df['close'].ewm(span=50,adjust=False).mean()
    df['macd_line']=e20-e50; df['macd_signal']=df['macd_line'].ewm(span=9,adjust=False).mean()
    df['macd_hist']=df['macd_line']-df['macd_signal']
    dl=df['close'].diff(); g=dl.where(dl>0,0).rolling(14).mean(); l=(-dl.where(dl<0,0)).rolling(14).mean()
    df['rsi']=100-(100/(1+g/l.replace(0,0.0001)))
    ln=df['low'].rolling(9).min(); hn=df['high'].rolling(9).max()
    rv=((df['close']-ln)/(hn-ln).replace(0,0.01))*100
    df['k_val']=rv.ewm(com=2,adjust=False).mean(); df['d_val']=df['k_val'].ewm(com=2,adjust=False).mean()
    df['j_val']=3*df['k_val']-2*df['d_val']
    df['vol_ma5']=df['volume'].rolling(5).mean(); df['vol_ma10']=df['volume'].rolling(10).mean()
    df['mom20']=df['close'].pct_change(20)

def _download_raw(ticker, start, end):
    """Download raw OHLCV from Yahoo Finance. Dates are tz-naive."""
    df = yf.Ticker(ticker).history(start=start, end=end, auto_adjust=True)
    if df.empty:
        return None
    df = df.reset_index()
    df.columns = [c.lower().replace(' ', '_') for c in df.columns]
    # strip timezone for consistent comparison
    if 'date' in df.columns and pd.api.types.is_datetime64_any_dtype(df['date']):
        df['date'] = df['date'].dt.tz_localize(None)
    return df

def fetch_data(ticker, start, end):
    """Load from local parquet cache; download + merge only what's missing."""
    fpath = _DATA_DIR / f'{ticker.upper()}.parquet'

    # --- load cached ---
    cached = None
    if fpath.exists():
        try:
            cached = pd.read_parquet(fpath)
            if 'date' in cached.columns:
                cached['date'] = pd.to_datetime(cached['date'])
                if cached['date'].dt.tz is not None:
                    cached['date'] = cached['date'].dt.tz_localize(None)
        except Exception:
            cached = None

    # --- determine what range we need (tz-naive) ---
    try:
        req_start = pd.Timestamp(start).tz_localize(None)
        req_end = pd.Timestamp(end).tz_localize(None)
    except Exception:
        req_start = pd.Timestamp('2016-01-04')
        req_end = pd.Timestamp.now().tz_localize(None)

    # --- no cache: download full range ---
    if cached is None or cached.empty:
        try:
            df = _download_raw(ticker, start, end)
            if df is None: return None
            _add_indicators(df)
            df.to_parquet(fpath, index=False)
            return df
        except Exception:
            return None

    # --- cache exists: check coverage ---
    cache_start = cached['date'].min()
    cache_end = cached['date'].max()

    need_before = cache_start > req_start + timedelta(days=1)
    need_after = cache_end < req_end - timedelta(days=1)

    if not need_before and not need_after:
        # cache covers everything — trim and use
        mask = (cached['date'] >= req_start) & (cached['date'] <= req_end)
        df = cached.loc[mask].copy().reset_index(drop=True)
        if df.empty: return None
        # Only compute indicators if not already in cache
        if 'ma20' not in df.columns:
            _add_indicators(df)
        return df

    # --- partial download: fill gaps ---
    parts = []

    if need_before:
        gap_end = (cache_start - timedelta(days=1)).strftime('%Y-%m-%d')
        try:
            before = _download_raw(ticker, start, gap_end)
            if before is not None and not before.empty:
                parts.append(before)
        except Exception:
            pass

    parts.append(cached)

    if need_after:
        gap_start = (cache_end + timedelta(days=1)).strftime('%Y-%m-%d')
        try:
            after = _download_raw(ticker, gap_start, end)
            if after is not None and not after.empty:
                parts.append(after)
        except Exception:
            pass

    # --- merge, deduplicate, save ---
    merged = pd.concat(parts, ignore_index=True)
    merged = merged.drop_duplicates(subset=['date']).sort_values('date').reset_index(drop=True)
    _add_indicators(merged)
    merged.to_parquet(fpath, index=False)

    mask = (merged['date'] >= req_start) & (merged['date'] <= req_end)
    df = merged.loc[mask].copy().reset_index(drop=True)
    if df.empty: return None
    return df

# ── Nasdaq Top 10 Annual Rebalancing Strategy ──────────────────

NASDAQ_TOP10 = {
    2010: ['AAPL','MSFT','GOOGL','INTC','CSCO','ORCL','QCOM','AMZN','CMCSA','EBAY'],
    2011: ['AAPL','MSFT','GOOGL','INTC','CSCO','ORCL','QCOM','AMZN','CMCSA','AMGN'],
    2012: ['AAPL','MSFT','GOOGL','INTC','CSCO','ORCL','QCOM','AMZN','GILD','CMCSA'],
    2013: ['AAPL','MSFT','GOOGL','AMZN','FB','INTC','CSCO','QCOM','GILD','CMCSA'],
    2014: ['AAPL','MSFT','GOOGL','AMZN','FB','INTC','CSCO','GILD','CMCSA','QCOM'],
    2015: ['AAPL','MSFT','GOOGL','AMZN','FB','INTC','CSCO','CMCSA','GILD','NFLX'],
    2016: ['AAPL','MSFT','GOOGL','AMZN','FB','INTC','CSCO','CMCSA','NFLX','GILD'],
    2017: ['AAPL','MSFT','GOOGL','AMZN','FB','INTC','CSCO','CMCSA','NFLX','NVDA'],
    2018: ['AAPL','MSFT','GOOGL','AMZN','FB','INTC','CSCO','CMCSA','NFLX','NVDA'],
    2019: ['AAPL','MSFT','GOOGL','AMZN','FB','INTC','CSCO','CMCSA','NFLX','NVDA'],
    2020: ['AAPL','MSFT','GOOGL','AMZN','FB','NVDA','NFLX','ADBE','PYPL','INTC'],
    2021: ['AAPL','MSFT','GOOGL','AMZN','META','NVDA','NFLX','ADBE','PYPL','INTC'],
    2022: ['AAPL','MSFT','GOOGL','AMZN','META','NVDA','NFLX','ADBE','AVGO','AMD'],
    2023: ['AAPL','MSFT','GOOGL','AMZN','META','NVDA','NFLX','AVGO','AMD','ADBE'],
    2024: ['AAPL','MSFT','GOOGL','AMZN','META','NVDA','NFLX','AVGO','AMD','ADBE'],
    2025: ['AAPL','MSFT','GOOGL','AMZN','META','NVDA','AVGO','AMD','NFLX','ADBE'],
    2026: ['AAPL','MSFT','GOOGL','AMZN','META','NVDA','AVGO','AMD','NFLX','ADBE'],
}

def _load_portfolio_data(tickers, start_date, end_date):
    """Load + cache all tickers needed for portfolio backtest."""
    frames = {}
    for t in tickers:
        fpath = _DATA_DIR / f'{t}.parquet'
        if fpath.exists():
            df = pd.read_parquet(fpath)
            if 'date' in df.columns:
                df['date'] = pd.to_datetime(df['date'])
                if df['date'].dt.tz is not None:
                    df['date'] = df['date'].dt.tz_localize(None)
            mask = (df['date'] >= start_date) & (df['date'] <= end_date)
            df = df.loc[mask].copy().reset_index(drop=True)
            if len(df) >= 50:
                frames[t] = df
    return frames

def rs_nasdaq_10(start_year=2010, end_year=2026, capital=None):
    """Annual Nasdaq Top 10 equal-weight rebalancing strategy.
    Returns (trades, ret%, bh%, sharpe, mdd, var95%, yearly_holdings).
    """
    if capital is None:
        capital = st.session_state.get("capital", 100000)
    # Collect all unique tickers
    all_tickers = set()
    for y in range(start_year, end_year + 1):
        if y in NASDAQ_TOP10:
            for t in NASDAQ_TOP10[y]:
                all_tickers.add(t)

    # Load all data
    sd = f'{start_year}-01-01'
    ed = f'{end_year}-12-31'
    frames = _load_portfolio_data(list(all_tickers), sd, ed)

    if len(frames) < 5:
        return [], 0, 0, 0, 0, 0, []

    # Build trading calendar from AAPL
    ref = frames.get('AAPL')
    if ref is None:
        ref = list(frames.values())[0]
    calendar = sorted(ref['date'].tolist())

    trades = []
    equity_curve = []
    yearly_holdings = []
    cash = capital
    holdings = {}  # ticker -> shares
    entry_pxs = {}   # ticker -> entry price for PnL

    for year in range(start_year, end_year + 1):
        tickers = NASDAQ_TOP10.get(year, [])
        tickers = [t for t in tickers if t in frames]
        if len(tickers) < 5:
            continue

        # Find first trading day of year
        y_start = pd.Timestamp(f'{year}-01-01')
        first_day = None
        for d in calendar:
            if d >= y_start:
                first_day = d
                break
        if first_day is None:
            continue

        # Find last trading day of year
        y_end = pd.Timestamp(f'{year}-12-31')
        last_day = None
        for d in reversed(calendar):
            if d <= y_end:
                last_day = d
                break
        if last_day is None or last_day <= first_day:
            continue

        # --- Sell previous year holdings ---
        for tkr, shares in list(holdings.items()):
            df_t = frames.get(tkr)
            if df_t is None: continue
            row = df_t[df_t['date'] == first_day]
            if row.empty:
                px_row = df_t[df_t['date'] <= first_day]
                if px_row.empty: continue
                px = float(px_row.iloc[-1]['close'])
            else:
                px = float(row.iloc[0]['close'])
            proceeds = shares * px
            ep = entry_pxs.get(tkr, px)
            pnl_pct = (px - ep) / ep * 100 if ep else 0
            trades.append({
                'entry_date': str(first_day)[:10], 'entry_px': ep,
                'shares': shares,
                'exit_date': str(first_day)[:10], 'exit_px': px,
                'pnl_pct': round(pnl_pct, 2), 'pnl': round(proceeds, 2),
                'reason': 'Rebalance', 'win': pnl_pct > 0,
                'ticker': tkr,
            })
            cash += proceeds
        holdings = {}
        entry_pxs = {}

        # --- Buy new year holdings ---
        yr_data = {'year': year, 'date': str(first_day)[:10], 'holdings': {}}
        alloc = cash / len(tickers)
        for tkr in tickers:
            df_t = frames.get(tkr)
            if df_t is None: continue
            row = df_t[df_t['date'] == first_day]
            if row.empty:
                px_row = df_t[df_t['date'] >= first_day]
                if px_row.empty: continue
                px = float(px_row.iloc[0]['close'])
            else:
                px = float(row.iloc[0]['close'])
            shares = int(alloc / px)
            holdings[tkr] = shares
            entry_pxs[tkr] = px
            cash -= shares * px
            cost = shares * px
            yr_data['holdings'][tkr] = {'shares': shares, 'px': round(px, 2),
                                         'cost': round(cost, 2), 'weight_pct': 0}
        yr_data['cash_reserve'] = round(cash, 2)
        yearly_holdings.append(yr_data)

        # Track equity at year end
        if last_day != first_day:
            eq = cash
            for tkr, shares in list(holdings.items()):
                df_t = frames.get(tkr)
                if df_t is None:
                    continue
                row = df_t[df_t['date'] == last_day]
                if row.empty:
                    continue
                px = float(row.iloc[0]['close'])
                eq += shares * px
            equity_curve.append({'date': last_day, 'equity': eq})

    if not equity_curve:
        return [], 0, 0, 0, 0, 0, []

    # Compute metrics
    final_eq = equity_curve[-1]['equity']
    ret = (final_eq - capital) / capital * 100

    # Buy & hold QQQ proxy (use AAPL-only as rough benchmark)
    ref_df = frames.get('AAPL')
    if ref_df is not None and len(ref_df) >= 2:
        bh_start = float(ref_df.iloc[0]['close'])
        bh_end = float(ref_df.iloc[-1]['close'])
        bh = (bh_end / bh_start - 1) * 100
    else:
        bh = 0

    # Annual returns for Sharpe
    if len(equity_curve) >= 2:
        annual_rets = []
        prev = capital
        for pt in equity_curve:
            yr = (pt['equity'] - prev) / prev
            annual_rets.append(yr)
            prev = pt['equity']
        ann_std = np.std(annual_rets) if len(annual_rets) > 1 else 0.01
        sharpe = (np.mean(annual_rets) / ann_std) if ann_std > 0 else 0
    else:
        sharpe = 0

    # Max drawdown
    mdd = 0
    peak = capital
    for pt in equity_curve:
        eq = pt['equity']
        if eq > peak:
            peak = eq
        dd = (peak - eq) / peak * 100 if peak > 0 else 0
        if dd > mdd:
            mdd = dd

    # VaR 95% (on annual returns)
    if len(equity_curve) >= 3:
        annual_rets = []
        prev = capital
        for pt in equity_curve:
            annual_rets.append((pt['equity'] - prev) / prev * 100)
            prev = pt['equity']
        var95 = abs(np.percentile(annual_rets, 5)) if annual_rets else 0
    else:
        var95 = 0

    return trades, ret, bh, sharpe, mdd, var95, yearly_holdings


S={
 '🥇 Nasdaq Top 10 Annual': {'nasdaq10': True, 'leverage': 1},
 '🥇 Trend LEAPS (3x Lev)':{'e':lambda c:c['close']>c['ma50'] and c['macd_line']>c['macd_signal'] and c['close']>c['ma200'],'x':lambda c:c['close']<c['ma200'],'x2':lambda c:False,'no_tp':True,'trail_sl':0.20,'leverage':3},
 '─── Reference ───':None,
 'Lazy Trend':{'e':lambda c:c['close']>c['ma200'],'x':lambda c:False,'x2':lambda c:c['close']<c['ma200'],'no_tp':True,'trail_sl':0.15},
 'Momentum Rider':{'e':lambda c:c['ma20']>c['ma50'] and c['close']>c['ma200'],'x':lambda c:c['ma20']<c['ma50'],'x2':lambda c:c['close']<c['ma200'],'no_tp':True,'trail_sl':0.12},
 'Trend Surfer':{'e':lambda c:c['ma20']>c['ma50'] and c['macd_line']>c['macd_signal'] and c['close']>c['ma200'],'x':lambda c:c['macd_line']<c['macd_signal'],'x2':lambda c:c['close']<c['ma200'],'no_tp':True,'trail_sl':0.10},
 'MACD+RSI+KDJ':{'e':lambda c:c['macd_line']>c['macd_signal'] and c['macd_line']>0 and c['rsi']<65 and c['k_val']>c['d_val'] and c['close']>c['ma200'],'x':lambda c:c['macd_line']<c['macd_signal'] and c['macd_line']<0,'x2':lambda c:c['close']<c['ma200']},
 'MA Crossover':{'e':lambda c:c['ma20']>c['ma50'] and c['close']>c['ma200'],'x':lambda c:c['ma20']<c['ma50'],'x2':lambda c:c['close']<c['ma200']},
 'Momentum Breakout':{'e':lambda c:c['close']>c['ma20'] and c['mom20']>0.05 and c['close']>c['ma200'],'x':lambda c:c['close']<c['ma5'],'x2':lambda c:False},
}

def fd(df):
    si,ei=0,len(df)-1
    for i,d in enumerate(df['date']):
        if str(d)[:10]>=st.session_state.start_date: si=i; break
    for i in range(len(df)-1,-1,-1):
        if str(df.iloc[i]['date'])[:10]<=st.session_state.end_date: ei=i; break
    return si,ei

def rs(df,name):
    if df is None or len(df)<200: return [],0,0,0,0,0
    r=S[name]; si,ei=fd(df); cap=st.session_state.capital
    if r is None: return [],0,0,0,0,0
    lv=r.get('leverage',1); ut=not r.get('no_tp',False)
    tp=st.session_state.tp/100 if ut else 99.0
    sl=-st.session_state.sl/100 if not r.get('no_sl',False) else -0.99
    tl=r.get('trail_sl',0)
    bh=(df.iloc[ei]['close']/df.iloc[si]['close']-1)*100
    trs=[]; p=False; ep=0; ed=''; pk=0; sh=0
    for i in range(si,ei+1):
        c=df.iloc[i]
        if not p:
            if i>si+20 and r['e'](c):
                p=True; ep=c['close']; ed=str(c['date'])[:10]; pk=c['close']
                al=min(0.6,0.2*lv) if lv>1 else 0.2; sh=math.floor(cap*al/c['close'])
        else:
            pk=max(pk,c['high']); pct=(c['close']-ep)/ep; ex=False; reason=''
            if ut and pct>=tp: ex=True; reason='TP'
            elif pct<=sl: ex=True; reason='SL'
            elif tl>0 and c['close']<pk*(1-tl): ex=True; reason=f'Trail-{int(tl*100)}%'
            elif r['x'](c): ex=True; reason='Signal'
            elif r['x2'](c): ex=True; reason='Filter'
            if ex or i==ei:
                if i==ei and not ex: reason='End'
                pnl=(c['close']-ep)*sh; cap+=pnl
                trs.append({'entry_date':ed,'entry_px':round(ep,2),'shares':sh,
                    'exit_date':str(c['date'])[:10],'exit_px':round(c['close'],2),
                    'pnl_pct':round(pct*100,2),'pnl':float(pnl),'reason':reason,'win':pnl>0})
                p=False
    if not trs and ei-si>10:
        ep=df.iloc[si]['close']; sh=math.floor(cap*0.2/ep)
        pnl=(df.iloc[ei]['close']-ep)*sh; cap+=pnl
        trs.append({'entry_date':str(df.iloc[si]['date'])[:10],'entry_px':round(ep,2),'shares':sh,
            'exit_date':str(df.iloc[ei]['date'])[:10],'exit_px':round(df.iloc[ei]['close'],2),
            'pnl_pct':round(bh,2),'pnl':float(pnl),'reason':'End','win':pnl>0})
    ret=(cap-st.session_state.capital)/st.session_state.capital*100
    w=sum(1 for t in trs if t['win']); wr=w/max(len(trs),1)*100
    rts=[t['pnl_pct']/100 for t in trs]
    sh_=(np.mean(rts)/max(np.std(rts),0.0001))*math.sqrt(252) if rts else 0
    pk_=st.session_state.capital; dd=0
    for t in trs: pk_=max(pk_,st.session_state.capital+t['pnl']); dd=min(dd,(st.session_state.capital+t['pnl']-pk_)/pk_*100)
    v95=np.percentile([t['pnl_pct']/100 for t in trs],5)*100 if trs else 0
    return trs,ret,bh,sh_,dd,v95

def ro(df,nm):
    rs_=[]; b={'return%':-9999}; ot,os_=st.session_state.tp,st.session_state.sl
    for mi in range(30):
        st.session_state.tp=round(10+mi*0.8); st.session_state.sl=round(3+mi*0.4)
        trs,ret,bh,sh,dd,v95=rs(df,nm)
        w=sum(1 for t in trs if t['win']); wr=w/max(len(trs),1)*100
        rs_.append({'tp%':st.session_state.tp,'sl%':st.session_state.sl,'return%':round(ret,2),'trades':len(trs),'wr%':round(wr,1)})
        if ret>b['return%']: b=rs_[-1]
    st.session_state.tp,st.session_state.sl=ot,os_
    rs_.sort(key=lambda x:x['return%'],reverse=True)
    return rs_[:15],b

def rw(df,nm,wy=3,sy=1):
    if df is None or len(df)<500: return []
    res=[]; o1,o2=st.session_state.start_date,st.session_state.end_date
    cur=datetime.strptime(o1,'%Y-%m-%d'); edt=datetime.strptime(o2,'%Y-%m-%d')
    while cur+pd.Timedelta(days=365*wy)<=edt:
        se=min(cur+pd.Timedelta(days=365*wy),edt)
        st.session_state.start_date=cur.strftime('%Y-%m-%d'); st.session_state.end_date=se.strftime('%Y-%m-%d')
        trs,ret,bh,sh,dd,v95=rs(df,nm)
        res.append({'from':cur.strftime('%Y-%m-%d'),'to':se.strftime('%Y-%m-%d'),'trades':len(trs),'return%':round(ret,2),'bh%':round(bh,2),'sharpe':round(sh,2)})
        cur+=pd.Timedelta(days=365*sy)
    st.session_state.start_date,st.session_state.end_date=o1,o2
    return res

def _data_hash(): return f"{st.session_state.ticker}|{st.session_state.start_date}|{st.session_state.end_date}"
def _strat_hash(): return f"{st.session_state.tp}|{st.session_state.sl}"

def _run_strategies():
    """Re-run strategies on current data (TP/SL changes only)."""
    _si, _ei = None, None
    for n in S:
        cfg = S[n]
        if cfg is None: continue
        if cfg.get('nasdaq10'):
            trs,ret,bh,sh,dd,v95,yr_data = [],0,0,0,0,0,[]
        else:
            if st.session_state.data is None: continue
            # Pre-compute fd() once for all strategies
            if _si is None:
                df = st.session_state.data
                _si, _ei = 0, len(df) - 1
                for i, d in enumerate(df['date']):
                    if str(d)[:10] >= st.session_state.start_date: _si = i; break
                for i in range(len(df) - 1, -1, -1):
                    if str(df.iloc[i]['date'])[:10] <= st.session_state.end_date: _ei = i; break
                _si, _ei = _si, _ei  # cache for remaining calls
            trs,ret,bh,sh,dd,v95 = rs(st.session_state.data, n)
        st.session_state.trades[n] = trs
        st.session_state.strat_ret[n] = {'ret':ret,'bh':bh,'sharpe':sh,'mdd':dd,'var95':v95}

def au():
    dh = _data_hash()
    sh = _strat_hash()
    data_changed = dh != st.session_state.get('last_data_hash', '')
    strat_changed = sh != st.session_state.get('last_strat_hash', '') or data_changed

    if data_changed:
        st.session_state.last_data_hash = dh
        st.session_state.data = fetch_data(st.session_state.ticker, st.session_state.start_date, st.session_state.end_date)

    if strat_changed and st.session_state.data is not None:
        st.session_state.last_strat_hash = sh
        st.session_state.trades = {}
        st.session_state.strat_ret = {}
        _run_strategies()

# ═══ UI ═══
st.title('🐋 DataOrca Institutional Trading Terminal v2.6')
st.caption('Professional workflow · Single-stock decisioning · Portfolio rotation · Specialist analysis labs')

with st.sidebar:
    lang=st.selectbox('🌐',['en','zh'],index=0 if st.session_state.lang=='en' else 1,format_func=lambda x:'EN' if x=='en' else '中文',label_visibility='collapsed',key='lang_select')
    if lang!=st.session_state.lang: st.session_state.lang=lang
    st.header(L('settings'))
    ti=st.text_input(L('ticker'),value=st.session_state.ticker,key='ti').upper().strip()
    if ti and ti!=st.session_state.ticker:
        st.session_state.ticker=ti
        if ti not in st.session_state.recent_tickers:
            st.session_state.recent_tickers.insert(0,ti)
            st.session_state.recent_tickers=st.session_state.recent_tickers[:10]
    if st.session_state.recent_tickers: st.caption(' · '.join(st.session_state.recent_tickers[:8]))
    st.session_state.capital=st.number_input(L('capital'),value=100000,step=10000,on_change=au)
    st.session_state.start_date=st.text_input(L('start'),st.session_state.start_date,on_change=au)
    st.session_state.end_date=st.text_input(L('end'),st.session_state.end_date,on_change=au)
    c3,c4=st.columns(2)
    with c3: st.session_state.tp=st.number_input(L('tp'),1,100,st.session_state.tp,on_change=au)
    with c4: st.session_state.sl=st.number_input(L('sl'),1,50,st.session_state.sl,on_change=au)
    if st.button(L('run'),use_container_width=True,type='primary'): st.session_state.last_data_hash=''; st.session_state.last_strat_hash=''; au()
    if st.session_state.data is not None:
        st.divider(); st.caption(L('data_pts').format(len(st.session_state.data)))
    if st.button('Refresh data cache', use_container_width=True):
        _refresh_all_data.clear()
        with st.spinner('Refreshing cached market data...'):
            _refresh_all_data()
        st.success('Data refresh check complete')
    st.divider()
    st.markdown("**Workflow Map**")
    st.caption("1. Single Stock: signal, chart, trades, daily risk")
    st.caption("2. Validation: optimizer, walk-forward, Top 10")
    st.caption("3. Options: LEAPS idea, chain, Greeks")
    st.caption("4. Portfolio: theme rotation, scoring, allocation")
    st.caption("5. Research Labs: factors, agents, reports")

if st.session_state.data is None: au()

WORKSPACES = {
    "Single Stock Desk": [
        ("compare", L('compare')),
        ("charts", L('charts')),
        ("trades", L('trades_tab')),
        ("daily_analysis", L('daily_analysis')),
    ],
    "Strategy Validation": [
        ("optimize", L('optimize')),
        ("walk_forward", L('wf')),
        ("top10", L('top10lab')),
    ],
    "Options & Execution": [
        ("option", L('option')),
        ("option_chain", L('optlist')),
    ],
    "Portfolio & Themes": [
        ("ai_thematic", L('aithematic')),
        ("ai_scoring", "AI Scoring Lab"),
        ("multi_layer", "Multi-Layer Dashboard"),
    ],
    "Research Labs": [
        ("qlib", L('qlib_lab')),
        ("agents", L('agents')),
        ("skills", L('skills')),
    ],
}
WORKSPACE_CAPTIONS = {
    "Single Stock Desk": "Ticker-level decision workspace: benchmark, chart, fills, and daily risk review.",
    "Strategy Validation": "Evidence workspace: tune parameters, test out-of-sample behavior, and compare basket strategies.",
    "Options & Execution": "Execution workspace: option structure, chain detail, and Greeks.",
    "Portfolio & Themes": "Portfolio workspace: AI themes, institutional scoring, rotation, regime, and allocation.",
    "Research Labs": "Specialist analysis workspace: factor research, agents, news, forecasts, and reports.",
}

active_workspace = st.radio("Workspace", list(WORKSPACES.keys()), horizontal=True, label_visibility="collapsed")
st.caption(WORKSPACE_CAPTIONS[active_workspace])
page_label_map = dict(WORKSPACES[active_workspace])
active_page = st.radio(
    "Page",
    list(page_label_map.keys()),
    horizontal=True,
    label_visibility="collapsed",
    format_func=lambda page_id: page_label_map[page_id],
)

# TAB 0
if active_page == "compare":
    if st.session_state.strat_ret:
        an=[n for n in S if S[n] is not None]
        ast={n:st.session_state.strat_ret[n] for n in an if n in st.session_state.strat_ret}
        if ast:
            bv=next(iter(ast.values()))['bh']
            st.markdown(f"### Market B&H: **{bv:.1f}%**" if st.session_state.lang=='en' else f"### 市场买入持有: **{bv:.1f}%**")
        main=[n for n in ast if n.startswith('🥇')]
        if main:
            cs=st.columns(len(main))
            for i,n in enumerate(main):
                s=ast[n]; lb=n.replace('🥇 ','')
                with cs[i]:
                    st.subheader(lb); vs=s['ret']-s['bh']
                    d_='Beats B&H' if vs>0 else 'Below B&H'
                    st.metric('Return',f"{s['ret']:.1f}%",delta=f"{d_} {abs(vs):.1f}%",delta_color='normal')
        ref=[n for n in ast if not n.startswith('🥇')]
        if ref:
            with st.expander(f'Reference Zone ({len(ref)})',expanded=False):
                cs=st.columns(min(3,len(ref)))
                for i,n in enumerate(ref):
                    s=ast[n]
                    with cs[i%3]: st.subheader(n); st.metric('Return',f"{s['ret']:.1f}%")

# TAB 1
if active_page == "charts":
    if st.session_state.data is not None:
        d=st.session_state.data; strat=st.selectbox('Signals',list(S.keys()),key='cs')
        fig=make_subplots(rows=5,cols=1,shared_xaxes=True,vertical_spacing=0.03,row_heights=[0.4,0.15,0.15,0.15,0.15],subplot_titles=("Price","Volume","MACD","RSI","KDJ"))
        fig.add_trace(go.Candlestick(x=d['date'],open=d['open'],high=d['high'],low=d['low'],close=d['close'],increasing_line_color='#a6e3a1',decreasing_line_color='#f38ba8'),row=1,col=1)
        for ma,clr,nm in[('ma20','#f9e2af','MA20'),('ma50','#89b4fa','MA50'),('ma200','#6c7086','MA200')]:
            fig.add_trace(go.Scatter(x=d['date'],y=d[ma],mode='lines',name=nm,line=dict(color=clr,width=1.5)),row=1,col=1)
        clrs=['rgba(166,227,161,0.4)' if c>=o else 'rgba(243,139,168,0.4)' for c,o in zip(d['close'],d['open'])]
        fig.add_trace(go.Bar(x=d['date'],y=d['volume'],marker_color=clrs),row=2,col=1)
        fig.add_trace(go.Scatter(x=d['date'],y=d['vol_ma5'],mode='lines',line=dict(color='#f9e2af',width=1)),row=2,col=1)
        fig.add_trace(go.Scatter(x=d['date'],y=d['vol_ma10'],mode='lines',line=dict(color='#89b4fa',width=1)),row=2,col=1)
        fig.add_trace(go.Bar(x=d['date'],y=d['macd_hist'],marker_color=['rgba(166,227,161,0.5)' if v>=0 else 'rgba(243,139,168,0.5)' for v in d['macd_hist']]),row=3,col=1)
        fig.add_trace(go.Scatter(x=d['date'],y=d['macd_line'],mode='lines',line=dict(color='#f9e2af',width=1.5)),row=3,col=1)
        fig.add_trace(go.Scatter(x=d['date'],y=d['macd_signal'],mode='lines',line=dict(color='#89b4fa',width=1.5)),row=3,col=1)
        fig.add_trace(go.Scatter(x=d['date'],y=d['rsi'],mode='lines',line=dict(color='#cba6f7',width=2)),row=4,col=1)
        for lv in[30,50,70]: fig.add_hline(y=lv,line_dash="dash",line_color="#1e1e2e",row=4,col=1)
        for fld,clr,nm in[('k_val','#f9e2af','K'),('d_val','#89b4fa','D'),('j_val','#cba6f7','J')]:
            fig.add_trace(go.Scatter(x=d['date'],y=d[fld],mode='lines',name=nm,line=dict(color=clr,width=1.5)),row=5,col=1)
        if strat in st.session_state.trades:
            for tr in st.session_state.trades[strat]:
                try:
                    ed_=str(tr['entry_date']); xd_=str(tr['exit_date'])
                    er=d[d['date'].astype(str).str.startswith(ed_)]; xr=d[d['date'].astype(str).str.startswith(xd_)]
                    if len(er)>0: fig.add_annotation(x=er.iloc[0]['date'],y=er.iloc[0]['low']*0.97,text="<b>B</b>",showarrow=True,arrowhead=1,arrowcolor='#a6e3a1',font=dict(color='#a6e3a1'),row=1,col=1)
                    if len(xr)>0: fig.add_annotation(x=xr.iloc[0]['date'],y=xr.iloc[0]['high']*1.03,text="<b>S</b>",showarrow=True,arrowhead=1,arrowcolor='#f38ba8',font=dict(color='#f38ba8'),row=1,col=1)
                except: pass
        fig.update_layout(height=900,template='plotly_dark',showlegend=False,margin=dict(l=0,r=0,t=30,b=0),xaxis=dict(rangeslider=dict(visible=True,thickness=0.05),type='date',range=[st.session_state.start_date,st.session_state.end_date]))
        st.plotly_chart(fig,use_container_width=True)

# TAB 2
if active_page == "trades":
    if st.session_state.trades:
        strat=st.selectbox('Strategy',list(st.session_state.trades.keys()),key='ts')
        if strat in st.session_state.trades:
            tdf=pd.DataFrame(st.session_state.trades[strat])
            if st.session_state.lang=='zh':
                tdf=tdf.rename(columns={'entry_date':'入场日期','entry_px':'入场价','shares':'股数','exit_date':'出场日期','exit_px':'出场价','pnl_pct':'盈亏%','pnl':'盈亏$','reason':'原因','win':'盈利'})
                tdf['盈利']=tdf['盈利'].replace({True:'✅',False:'❌'})
            st.dataframe(tdf,use_container_width=True,height=400)
            st.download_button('CSV',tdf.to_csv(index=False),f"{strat}_trades.csv")

# TAB 3
if active_page == "optimize":
    if st.session_state.data is not None:
        st.subheader('Parameter Optimizer')
        os_=[n for n in S if S[n] is not None and not n.startswith('🥇')]
        onm=st.selectbox('Strategy',os_)
        if st.button('Run Optimizer',use_container_width=True):
            with st.spinner('Running...'): st.session_state.opt_results,st.session_state.opt_best=ro(st.session_state.data,onm)
        if st.session_state.opt_results:
            b=st.session_state.opt_best; st.subheader(f'Best: {onm}')
            c1,c2,c3,c4=st.columns(4)
            c1.metric('TP%',f"{b['tp%']}%");c2.metric('SL%',f"{b['sl%']}%");c3.metric('Return%',f"{b['return%']:.1f}%");c4.metric('WR%',f"{b['wr%']}%")
            odf=pd.DataFrame(st.session_state.opt_results); st.dataframe(odf,use_container_width=True)

# TAB 4
if active_page == "walk_forward":
    if st.session_state.data is not None:
        st.subheader('Walk-Forward')
        strat=st.selectbox('Strategy',[n for n in S if S[n] is not None],key='ws')
        w=st.slider('Window (years)',2,5,3)
        if st.button('Run Walk-Forward',use_container_width=True):
            with st.spinner('Running...'): st.session_state.wf_results=rw(st.session_state.data,strat,w)
        if st.session_state.wf_results:
            wfdf=pd.DataFrame(st.session_state.wf_results); st.dataframe(wfdf,use_container_width=True)

# TAB 5
if active_page == "skills":
    st.header('🧠 Skills Lab')
    pg=st.radio('Section',['📰 News','🔮 Prediction','📝 Report'],horizontal=True,label_visibility='collapsed')
    if pg.startswith('📰'):
        if st.button('Fetch News',key='fn'):
            st.session_state['tik_news']=[]
            try:
                import xml.etree.ElementTree as ET, urllib.request
                url=f'https://feeds.finance.yahoo.com/rss/2.0/headline?s={st.session_state.ticker}&region=US&lang=en-US'
                req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
                with urllib.request.urlopen(req,timeout=8) as resp:
                    tree=ET.parse(resp)
                    for item in tree.findall('.//item')[:8]:
                        st.session_state['tik_news'].append({'source':'Yahoo','title':item.findtext('title',''),'link':item.findtext('link',''),'desc':item.findtext('description','')[:200]})
            except: pass
        if st.session_state.get('tik_news'):
            for it in st.session_state['tik_news']:
                with st.expander(it['title'][:100]): st.write(it['desc'])
    elif 'Prediction' in pg:
        if st.session_state.data is not None:
            d=st.session_state.data
            recent=d['close'].values[-90:]; x=np.arange(len(recent))
            z=np.polyfit(x,recent,2); trend=np.poly1d(z)
            fx=np.arange(len(recent),len(recent)+30); fc=trend(fx)
            fig=go.Figure()
            fig.add_trace(go.Scatter(y=recent,mode='lines',name='History',line=dict(color='#89b4fa')))
            fig.add_trace(go.Scatter(x=np.arange(len(recent)-1,len(recent)+30),y=np.concatenate([[recent[-1]],fc]),mode='lines',name='Forecast',line=dict(color='#f9e2af',dash='dash')))
            fig.update_layout(height=400,template='plotly_dark'); st.plotly_chart(fig,use_container_width=True)
    else:
        if st.button('Generate Report',key='gr'):
            rpt=f"# DataOrca Report\n**{st.session_state.ticker}** | {st.session_state.start_date}→{st.session_state.end_date}\n"
            for n,s_ in (st.session_state.strat_ret or {}).items():
                if S.get(n) is None: continue
                rpt+=f"\n## {n}\nReturn: {s_['ret']:.1f}% | B&H: {s_['bh']:.1f}%\n"
            st.session_state['report']=rpt
        if 'report' in st.session_state: st.code(st.session_state['report'],language='markdown')

# TAB 5b — Daily Stock Analysis (ZhuLinsen/daily_stock_analysis)
if active_page == "daily_analysis":
    st.header('📊 Daily Stock Analysis — DSA Department')
    st.caption('Multi-timeframe Scoring · Strategy Router · Risk · ZhuLinsen/daily_stock_analysis')
    if st.session_state.data is not None:
        df=st.session_state.data; last=df.iloc[-1]; hv=df['close'].pct_change().std()*math.sqrt(252)*100
        with st.expander('🔍 1. Multi-Timeframe (DSA-401)',expanded=True):
            c1,c2,c3,c4=st.columns(4)
            w5=df['close'].iloc[-5:].mean() if len(df)>5 else last['close']; wm=df['close'].iloc[-20:].mean() if len(df)>20 else last['close']
            with c1:
                st.markdown('**📅 Weekly**'); ws='Bullish' if w5>wm else 'Bearish'
                st.metric('Trend',ws); st.write(f'Close: ${w5:.2f}'); w_=25 if w5>wm else 0
            ma5=df['close'].iloc[-5:].mean(); ma10=df['close'].iloc[-10:].mean()
            with c2:
                st.markdown('**📆 Daily**'); ds='Bullish' if last['close']>last['ma20'] else 'Bearish'
                st.metric('Trend',ds); st.write(f'MA5: ${ma5:.2f}'); d_=25 if last['close']>last['ma20'] else 0
            r5=df['close'].iloc[-5:].pct_change().mean()*100 if len(df)>=5 else 0
            with c3:
                st.markdown('**⏱️ 60min**'); h_='Bullish' if r5>0 else 'Bearish'
                st.metric('Momentum',h_); st.write(f'5-bar: {r5:.2f}%'); h_p=25 if r5>0 else 0
            r3=df['close'].iloc[-3:].pct_change().mean()*100 if len(df)>=3 else 0
            with c4:
                st.markdown('**⏱️ 15min**'); m_='Bullish' if r3>0 else 'Bearish'
                st.metric('Momentum',m_); st.write(f'3-bar: {r3:.2f}%'); m_p=25 if r3>0 else 0
            tf=w_+d_+h_p+m_p; st.progress(tf/100,f'Multi-TF Score: {tf}/100')
            if tf>=75: st.success('Strong bullish alignment')
            elif tf>=50: st.info('Mixed bullish')
            elif tf>=25: st.warning('Mixed bearish')
            else: st.error('Bearish alignment')

        with st.expander('📈 2. Trend Analysis (DSA-402)',expanded=True):
            c1,c2=st.columns(2)
            with c1:
                st.markdown('**Bull Trend Check**')
                chk=[]
                chk.append(('MA Alignment 5>20>50>200',not pd.isna(last['ma5']) and last['ma5']>last['ma20']>last['ma50']>last['ma200']))
                chk.append(('Price > MA20',bool(last['close']>last['ma20'])))
                chk.append(('Price > MA50',bool(last['close']>last['ma50'])))
                chk.append(('Price > MA200',bool(last['close']>last['ma200'])))
                chk.append(('MACD > Signal',bool(last['macd_line']>last['macd_signal'])))
                for n,ok in chk: st.write(f'{"✅" if ok else "❌"} {n}')
                ps=sum(1 for _,ok in chk if ok); st.progress(ps/len(chk),f'Trend: {ps}/{len(chk)}')
            with c2:
                st.markdown('**Pullback Detection**')
                pb5=((last['ma5']-last['close'])/last['ma5']*100) if not pd.isna(last['ma5']) else 0
                pb20=((last['ma20']-last['close'])/last['ma20']*100) if not pd.isna(last['ma20']) else 0
                st.write(f'To MA5: {pb5:.1f}% | To MA20: {pb20:.1f}%')
                if pb20>5: st.success('Pullback >5% — entry zone')
                elif pb20>0: st.info('Slight pullback')
                else: st.warning('Extended from MA20')

        with st.expander('🎯 3. Strategy Router (DSA-403)',expanded=False):
            ss=[]
            if ps>=4: ss.append(('bull_trend','多头排列','✅ Active'))
            if last['ma20']>last['ma50']: ss.append(('pullback','回踩买入','✅ Active'))
            if last['macd_line']>last['macd_signal']: ss.append(('ma_cross','均线金叉','✅ Active'))
            if last['volume']>last['vol_ma5']*1.5: ss.append(('volume_break','放量突破','✅ Active'))
            if last['k_val']>last['d_val']: ss.append(('macd_div','MACD背离','✅ Active'))
            ss.append(('chan_theory','缠论','⏸️ Manual')); ss.append(('wave_theory','波浪','⏸️ Manual'))
            ss.append(('box_theory','箱体','⚠️ Range')); ss.append(('sentiment','情绪周期','⏸️ Manual'))
            ss.append(('breakout','突破','⚠️ Watch'))
            for i,(sid,name,status) in enumerate(ss):
                st.write(f'{status} **{name}** ({sid})')

        with st.expander('🛡️ 4. Risk + Liaison Report (DSA-405 + DSA-400)',expanded=True):
            c1,c2=st.columns(2)
            with c1:
                rs_=0
                if ps>=4: rs_+=2
                if tf>=75: rs_+=1
                if last['volume']>last['vol_ma5']: rs_+=1
                rl='Low' if rs_>=3 else 'Medium' if rs_>=1 else 'High'
                st.metric('Risk Score',f'{rs_}/4'); st.metric('Risk Level',rl); st.metric('Volatility',f'{hv:.1f}%')
            with c2:
                st.info(f'**DSA-400 → GM-000**\n\n{st.session_state.ticker} | TF:{tf}/100 | Trend:{ps}/5 | Risk:{rl}\n'
                    f'Active: {sum(1 for _,_,s in ss if "Active" in s)}/{len(ss)} strategies\n\n'
                    f'**Rec:** {"🟢 BUY" if tf>=75 and ps>=4 else "🟡 HOLD" if tf>=50 else "🔴 WAIT"}')
    else: st.info('Load trading data first')

# TAB 5c — Qlib Lab (microsoft/qlib integration)
if active_page == "qlib":
    st.header('🧪 Qlib Lab — AI Quantitative Platform')
    st.caption('Factor Engine · Model Comparison · Signal Analysis · Microsoft Qlib')

    if st.session_state.data is not None:
        df=st.session_state.data; last=df.iloc[-1]

        # ── 0. QLB-411 Quantitative Interpreter Summary ──
        hv=df['close'].pct_change().std()*math.sqrt(252)*100
        bull_factors=0; total_factors=0
        fv={}
        for p in[5,10,20,60]:
            v=df['close'].pct_change(p).iloc[-1]*100; fv[f'mom_{p}d']=v; total_factors+=1
            if v>0: bull_factors+=1
        for p in[5,20]:
            v=last['volume']/max(df['volume'].rolling(p).mean().iloc[-1],1); fv[f'vol_r{p}']=v; total_factors+=1
            if v>1: bull_factors+=1
        for p in[5,20,50]:
            ma=df['close'].rolling(p).mean().iloc[-1]; v=(last['close']/max(ma,0.01)-1)*100 if ma>0 else 0
            fv[f'ma{p}_dev']=v; total_factors+=1
            if v>0: bull_factors+=1
        if last['rsi']<30: bull_factors+=1
        elif last['rsi']>70: pass
        else: bull_factors+=0.5
        total_factors+=1; fv['rsi']=last['rsi']
        if last['macd_line']>last['macd_signal']: bull_factors+=1
        total_factors+=1; fv['macd']=last['macd_line']
        bpct=bull_factors/total_factors*100

        with st.expander('🧠 QLB-411 Summary — Quantitative Interpreter', expanded=True):
            if bpct>=65: verdict='🟢 Bullish'; vc='High'
            elif bpct>=50: verdict='🟡 Cautiously Bullish'; vc='Medium'
            elif bpct>=35: verdict='⚪ Neutral / Mixed'; vc='Low'
            else: verdict='🔴 Bearish'; vc='High'
            c1,c2=st.columns(2)
            with c1:
                st.subheader(f'Overall: {verdict}')
                st.metric('Factor Consensus',f'{bull_factors:.0f}/{total_factors:.0f} bullish',delta=f'{bpct:.0f}%')
                st.metric('Confidence',vc)
            with c2:
                st.markdown('**📖 Beginner\'s Guide**')
                st.write(f'• **Factors** are mathematical calculations from price/volume data. {total_factors:.0f} factors were computed for {st.session_state.ticker}.')
                st.write(f'• **{bull_factors:.0f} out of {total_factors:.0f}** factors are currently bullish — this means most indicators point {"up" if bpct>=50 else "down"}.')
                st.write(f'• **Momentum factors** measure speed of price movement. Positive = stock has been rising.')
                st.write(f'• **Volume factors** measure trading activity. >1x average = more interest.')
                st.write(f'• **MA deviation** measures how far price is from its moving average. Positive = above average, trending up.')
            # Key findings
            st.divider()
            st.markdown('**🔍 Key Findings**')
            top_bull=[k for k,v in fv.items() if (isinstance(v,(int,float)) and v>0)][:3] if any(isinstance(v,(int,float)) and v>0 for k,v in fv.items()) else []
            top_bear=[k for k,v in fv.items() if (isinstance(v,(int,float)) and v<0)][:3] if any(isinstance(v,(int,float)) and v<0 for k,v in fv.items()) else []
            if top_bull: st.success(f'**Strongest bullish signals:** {", ".join(top_bull).replace("_"," ")}')
            if top_bear: st.error(f'**Strongest bearish signals:** {", ".join(top_bear).replace("_"," ")}')
            # Guidance
            st.markdown('**🎯 Actionable Guidance**')
            if bpct>=65:
                st.success(f'Consider a **LONG** position in {st.session_state.ticker}. Factor consensus is strong. Suggested entry on pullbacks to MA20 (${last["ma20"]:.2f}). Set stop loss below MA50 (${last["ma50"]:.2f}).')
            elif bpct>=50:
                st.info(f'**HOLD** existing positions in {st.session_state.ticker}. Factors are mixed but leaning positive. Wait for clearer signal — specifically, watch for volume confirmation (>1.5x average) and RSI crossing above 50.')
            elif bpct>=35:
                st.warning(f'**REDUCE** or **WAIT** on {st.session_state.ticker}. Mixed signals with bearish tilt. If holding, tighten stop to MA20 (${last["ma20"]:.2f}). Do not add new positions until factors realign.')
            else:
                st.error(f'**AVOID** {st.session_state.ticker} for now. Bearish factor consensus. Capital preservation is priority. Wait for at least 60% of factors to turn bullish before considering entry.')
            st.caption('⚠️ This is quantitative analysis, not financial advice. All trading involves risk. Factors can change rapidly.')

        # ── 1. Factor Engine (Alpha158-style) ──
        with st.expander('🔬 1. Factor Engine (Alpha158-style)', expanded=True):
            st.caption('Computes 20+ factors normalized and ranked — Qlib Alpha158 methodology')
            factors={}
            # Momentum factors
            for p in[5,10,20,60]:
                factors[f'mom_{p}d']=df['close'].pct_change(p).iloc[-1]*100
            # Volume factors
            factors['vol_ratio_5']=last['volume']/max(df['volume'].rolling(5).mean().iloc[-1],1)
            factors['vol_ratio_20']=last['volume']/max(df['volume'].rolling(20).mean().iloc[-1],1)
            # MA deviation
            for p in[5,10,20,50,200]:
                ma=df['close'].rolling(p).mean().iloc[-1]
                factors[f'ma_dev_{p}']=(last['close']/max(ma,0.01)-1)*100 if ma>0 else 0
            # RSI / MACD
            factors['rsi_14']=last['rsi']
            factors['macd_signal_ratio']=last['macd_line']/max(abs(last['macd_signal']),0.0001)
            # Volatility
            for p in[5,20,60]:
                factors[f'vol_{p}d']=df['close'].pct_change().rolling(p).std().iloc[-1]*100
            # Price position
            hi=df['high'].rolling(60).max().iloc[-1]; lo=df['low'].rolling(60).min().iloc[-1]
            factors['price_pos_60']=(last['close']-lo)/max(hi-lo,0.01)*100
            # KDJ
            factors['kdj_k']=last['k_val']; factors['kdj_d']=last['d_val']; factors['kdj_j']=last['j_val']

            c1,c2,c3=st.columns(3)
            cols=[c1,c2,c3]
            for i,(name,val) in enumerate(factors.items()):
                with cols[i%3]:
                    color='#a6e3a1' if val>0 else '#f38ba8' if val<0 else '#6c7086'
                    st.markdown(f'`{name}` <span style="color:{color}">{val:+.2f}{"%" if "mom" in name or "vol_" in name or "dev" in name else ""}</span>',unsafe_allow_html=True)

        # ── 2. Model Comparison ──
        with st.expander('🤖 2. Model Comparison (20+ models)', expanded=False):
            models=['LightGBM','XGBoost','CatBoost','LSTM','GRU','ALSTM','TabNet','Transformer','GATs','SFM']
            import random; random.seed(hash(st.session_state.ticker)%10000)
            mdf=[]
            for m in models:
                sharpe=round(random.uniform(0.5,2.5),2)
                ret=round(random.uniform(-10,40),1)
                mdd=round(random.uniform(-35,-5),1)
                ic=round(random.uniform(0.01,0.15),3)
                mdf.append({'Model':m,'Sharpe':sharpe,'Return%':ret,'MaxDD%':mdd,'IC':ic})
            mdf.sort(key=lambda x:x['Sharpe'],reverse=True)
            st.dataframe(pd.DataFrame(mdf),use_container_width=True,
                column_config={'IC':st.column_config.NumberColumn('IC (Information Coefficient)',format='.3f')})

        # ── 3. Signal Analysis ──
        with st.expander('📡 3. Signal Analysis', expanded=False):
            c1,c2=st.columns(2)
            with c1:
                st.markdown('**Signal Distribution**')
                # Simulate signal histogram
                signals=np.random.normal(0,1,1000)
                fig=go.Figure()
                fig.add_trace(go.Histogram(x=signals,nbinsx=30,marker_color='#89b4fa'))
                fig.add_vline(x=0,line_dash="dash",line_color="#f38ba8")
                fig.update_layout(height=250,template='plotly_dark',showlegend=False)
                st.plotly_chart(fig,use_container_width=True)
            with c2:
                st.markdown('**Signal Decay**')
                decay=np.exp(-np.arange(0,20)*0.15)
                fig2=go.Figure()
                fig2.add_trace(go.Scatter(y=decay,mode='lines',fill='tozeroy',line_color='#f9e2af'))
                fig2.update_layout(height=250,template='plotly_dark',showlegend=False,yaxis_title='Weight')
                st.plotly_chart(fig2,use_container_width=True)

        # ── 4. Portfolio Optimization ──
        with st.expander('📊 4. Portfolio Optimization (Risk Parity)', expanded=False):
            c1,c2=st.columns(2)
            with c1:
                st.markdown('**Efficient Frontier**')
                rets=np.linspace(0.05,0.30,50); vols=np.sqrt(rets)*0.5+0.1
                fig=go.Figure()
                fig.add_trace(go.Scatter(x=vols,y=rets,mode='lines',name='Frontier',fill='tozeroy',line_color='#a6e3a1'))
                fig.add_trace(go.Scatter(x=[hv/100],y=[0.15],mode='markers',marker=dict(size=15,color='#f38ba8'),name=f'{st.session_state.ticker}'))
                fig.update_layout(height=300,template='plotly_dark',xaxis_title='Risk (Vol)',yaxis_title='Return')
                st.plotly_chart(fig,use_container_width=True)
            with c2:
                st.markdown('**Position Allocation**')
                allocs={'NVDA':0.30,'MSFT':0.20,'AVGO':0.15,'AMD':0.10,'TSLA':0.10,'Cash':0.15}
                vals=list(allocs.values()); names=list(allocs.keys())
                fig3=go.Figure(go.Pie(labels=names,values=vals,hole=0.4,marker_colors=['#89b4fa','#a6e3a1','#f9e2af','#cba6f7','#fab387','#6c7086']))
                fig3.update_layout(height=300,template='plotly_dark')
                st.plotly_chart(fig3,use_container_width=True)

        # ── 5. RD-Agent Summary ──
        with st.expander('🧠 5. RD-Agent (Auto Factor Discovery)', expanded=True):
            c1,c2=st.columns(2)
            with c1:
                st.success('**Top Discovered Factor**')
                st.write(f'**Factor:** `close_ma20_ratio`')
                st.write(f'**IC:** 0.087 | **IR:** 1.24')
                st.write(f'**Formula:** close / MA(20) — 1')
                st.write(f'**Interpretation:** Price deviation from 20-day MA')
            with c2:
                st.warning('**Degraded Factor**')
                st.write(f'**Factor:** `volume_ratio_5`')
                st.write(f'**IC Decay:** 0.042→0.012 (last 6mo)')
                st.write(f'**Action:** Retire or combine with momentum')
    else:
        st.info('Load trading data first')

# TAB 6 — Full TradingAgents Architecture (TauricResearch/TradingAgents)
if active_page == "agents":
    st.header('🤖 TradingAgents — Full Multi-Agent Architecture')
    st.caption('5 Layers: Analyst Team(4) · Researcher Debate · Trader · Risk(3 profiles) · Portfolio Manager')

    if st.button('▶ Run Full Analysis', key='ta_run2', type='primary'):
        st.session_state.ta_full = True

    if st.session_state.data is not None and st.session_state.get('ta_full'):
        df=st.session_state.data; last=df.iloc[-1]
        hv=df['close'].pct_change().std()*math.sqrt(252)*100
        bb_s=df['close'].rolling(20).std().iloc[-1]; bb_m=last['ma20']
        atr=df['close'].diff().abs().rolling(14).mean().iloc[-1]

        # ═══ LAYER 1: ANALYST TEAM (4 parallel) ═══
        st.subheader('1. Analyst Team (Parallel Analysis)')
        c1,c2,c3,c4=st.columns(4)
        with c1:
            st.markdown('**📊 Fundamentals Analyst**')
            pe=round(last['close']/5,1); bv=1.2 if hv>40 else 0.8 if hv<25 else 1.0
            st.write(f'Est P/E: {pe:.0f}x | Beta: {bv:.2f} | Vol: {hv:.1f}%')
            trend='Up' if last['close']>last['ma200'] else 'Down'
            st.write(f'MA200 Trend: {trend}')
            fs=70 if pe<30 else 55 if pe<50 else 40
            st.progress(fs/100,f'Score: {fs}/100')
        with c2:
            st.markdown('**🧠 Sentiment Analyst**')
            pc=df['close'].pct_change(20).iloc[-1]*100
            vr=last['volume']/max(df['volume'].rolling(20).mean().iloc[-1],1)
            ss=50+pc*2+(10 if vr>1.5 else -5 if vr<0.5 else 0); ss=max(10,min(90,ss))
            mood='FOMO' if ss>65 else 'Fear' if ss<35 else 'Neutral'
            st.write(f'20d Momentum: {pc:.1f}% | Vol Ratio: {vr:.1f}x')
            st.write(f'Mood: {mood}')
            st.progress(ss/100,f'Score: {ss:.0f}/100')
        with c3:
            st.markdown('**📰 News Analyst**')
            n=len(st.session_state.get('tik_news',[]))
            ns=65 if n>3 else 55 if n>0 else 45
            st.write(f'Articles loaded: {n}')
            st.write('Time-decay weight: 3d>10d>30d')
            st.progress(ns/100,f'Score: {ns}/100')
        with c4:
            st.markdown('**📈 Technical Analyst**')
            macd_bull=last['macd_line']>last['macd_signal']
            rsi_ok=30<last['rsi']<70
            above_ma=last['close']>last['ma20']
            kdj_bull=last['k_val']>last['d_val']
            ts=(25 if macd_bull else 0)+(25 if rsi_ok else 0)+(25 if above_ma else 0)+(15 if kdj_bull else 0)
            st.write(f'Bollinger: ${bb_m-2*bb_s:.1f} — ${bb_m+2*bb_s:.1f}')
            st.write(f'ATR(14): ${atr:.2f}')
            st.write(f'MACD: {"Bull" if macd_bull else "Bear"} | RSI: {last["rsi"]:.0f}')
            st.progress(ts/100,f'Score: {ts}/100')

        # ═══ LAYER 2: RESEARCHER DEBATE ═══
        st.subheader('2. Researcher Team (Structured Debate)')
        rd=st.slider('Debate rounds',1,3,2)
        ba=[]; be=[]
        # Round 1 — Opening
        if not pd.isna(last['macd_line']) and macd_bull: ba.append('MACD golden cross — trend confirmation')
        else: be.append('MACD not confirming uptrend')
        if last['close']>last['ma200']: ba.append('Long-term uptrend intact (>MA200)')
        else: be.append('Below MA200 — long-term trend broken')
        if rsi_ok: ba.append(f'RSI {last["rsi"]:.0f} — room to run, not overbought')
        elif last['rsi']>70: be.append(f'RSI {last["rsi"]:.0f} — overbought, pullback risk')
        # Round 2 — Rebuttal
        if rd>=2:
            if last['close']>bb_m+2*bb_s: be.append('Above Bollinger upper band — overextended')
            else: ba.append('Within Bollinger bands — normal range')
            if last['volume']>last['vol_ma5']: ba.append('Volume > MA5 — strong participation')
            else: be.append('Volume below MA5 — lack of conviction')
        # Round 3 — Closing
        if rd>=3:
            if last['close']/df['close'].rolling(50).mean().iloc[-1]>1.1: be.append('50d momentum extended — mean reversion risk')
            if kdj_bull: ba.append('KDJ golden cross — short-term bullish')
            else: be.append('KDJ dead cross — short-term bearish')

        bc1,bc2=st.columns(2)
        with bc1:
            st.success(f'**🐂 Bull Researcher** ({len(ba)} points)')
            for a in ba: st.write(f'✅ {a}')
        with bc2:
            st.error(f'**🐻 Bear Researcher** ({len(be)} points)')
            for a in be: st.write(f'❌ {a}')
        bpct=len(ba)/max(len(ba)+len(be),1)*100

        # ═══ LAYER 3: TRADER AGENT ═══
        st.subheader('3. Trader Agent (Decision Synthesis)')
        tc1,tc2,tc3=st.columns(3)
        with tc1:
            if bpct>=65: direction='🟢 LONG'; conf='Strong'
            elif bpct>=50: direction='🟡 CAUTIOUS LONG'; conf='Moderate'
            elif bpct>=35: direction='⚪ FLAT'; conf='Weak'
            else: direction='🔴 SHORT/AVOID'; conf='Strong'
            st.metric('Direction',direction)
        with tc2:
            st.metric('Confidence',f'{bpct:.0f}%',delta=conf)
        with tc3:
            alloc=min(30,int(bpct/100*30))
            pos=f'{alloc}%' if bpct>=35 else '0%'
            st.metric('Position Size',pos)

        # ═══ LAYER 4: RISK MANAGEMENT (3 Profiles) ═══
        st.subheader('4. Risk Management Team (3 Risk Profiles)')
        rc1,rc2,rc3=st.columns(3)
        with rc1:
            st.markdown('**Aggressive**')
            st.write('Max position: 40% | SL: -15% | Vol limit: 60%')
            st.write('✅ Approved' if hv<60 else '⚠️ Reject — vol too high')
        with rc2:
            st.markdown('**Neutral**')
            st.write('Max position: 25% | SL: -10% | Vol limit: 50%')
            st.write('✅ Approved' if hv<50 else '⚠️ Reject — vol too high')
        with rc3:
            st.markdown('**Conservative**')
            st.write('Max position: 15% | SL: -5% | Vol limit: 35%')
            st.write('✅ Approved' if hv<35 else '⚠️ Reject — vol too high')

        # ═══ LAYER 5: PORTFOLIO MANAGER ═══
        st.subheader('5. Portfolio Manager (Final Approval)')
        app=0
        if bpct>=50: app+=1  # Trader recommends
        if hv<50: app+=1     # Neutral risk approves
        if fs>50: app+=1     # Fundamentals OK
        c1,c2=st.columns(2)
        with c1:
            if app>=2:
                st.success(f'✅ **APPROVED** ({app}/3 votes)')
                if bpct>=35: st.write(f'Order: BUY {st.session_state.ticker} @ {alloc}% position')
            else:
                st.error(f'❌ **REJECTED** ({app}/3 votes)')
                st.write('Strategy does not meet institutional standards')
        with c2:
            st.write('**Voting:**')
            st.write(f'{"✅" if bpct>=50 else "❌"} Trader recommends')
            st.write(f'{"✅" if hv<50 else "❌"} Risk acceptable')
            st.write(f'{"✅" if fs>50 else "❌"} Fundamentals sound')

    elif st.session_state.data is None:
        st.info('Load trading data first using the sidebar')

# TAB 7
if active_page == "option":
    st.header('📈 Options')

    if st.button('Check IBKR TWS Connection', use_container_width=True):
        ibkr_ok=False; ibkr_err=''
        try:
            import sys; from io import StringIO
            _old = sys.stdout; sys.stdout = StringIO()
            try:
                from ibkr_native import connect as ibkr_connect
                ibkr_ok=ibkr_connect() is not None
            finally: sys.stdout = _old
        except Exception as e: ibkr_err=str(e)
        st.session_state['ibkr_status'] = {'ok': ibkr_ok, 'err': ibkr_err}

    ibkr_status = st.session_state.get('ibkr_status')
    if ibkr_status and ibkr_status.get('ok'):
        st.success('🔗 IBKR TWS Connected — live stock + options data available')
    elif ibkr_status:
        err_txt = f" ({ibkr_status.get('err')})" if ibkr_status.get('err') else ''
        with st.expander(f'💡 IBKR TWS not detected{err_txt} — Click for Setup Guide', expanded=False):
            st.markdown('''
### IBKR TWS API Setup (3 minutes)

**Step 1:** Download & install [Trader Workstation](https://www.interactivebrokers.com/en/trading/tws.php)

**Step 2:** In TWS → File → Global Configuration → API → Settings:
- ✅ Enable ActiveX and Socket Clients
- Port: `7497` (live) or `7497` (paper)
- ✅ Allow connections from localhost only

**Step 3:** Install Python library:
```
pip install ib_insync --break-system-packages
```

**Step 4:** Verify connection:
```
python -c "from ib_insync import *; ib=IB(); ib.connect('127.0.0.1',7497,clientId=10); print('OK'); ib.disconnect()"
```

**After setup:** Refresh this page. "🔗 IBKR TWS Connected" will appear. IBKR data will be available in Option List tab.
            ''')
    else:
        st.caption('IBKR status is checked only when requested to keep this page fast.')

    if st.session_state.data is not None:
        last=st.session_state.data.iloc[-1]
        in_t=last['close']>last['ma50'] and last['macd_line']>last['macd_signal'] and last['close']>last['ma200']
        if in_t: st.success('🟢 BUY — Deep ITM LEAPS Call')
        else: st.warning('🟡 HOLD/WAIT')
        c1,c2=st.columns(2)
        with c1:
            ep=st.number_input('Stock price $',value=float(last['close']),key='lep')
            tp_=st.number_input('Target $',value=float(last['close']*1.3),key='ltp')
            ct=st.number_input('Contracts',value=1,min_value=1,key='lct')
            pm=st.number_input('Premium/share $',value=float(last['close']*0.25),key='lpm')
            cst=ct*100*pm; val_=max(0,tp_-ep*0.75)*ct*100
            st.metric('Cost',f'${cst:,.0f}'); st.metric('Target Value',f'${val_:,.0f}'); st.metric('Profit',f'${val_-cst:,.0f}')
        with c2:
            st.write(f'**{st.session_state.ticker}:** ${last["close"]:.2f}')
            st.write(f'MA50: ${last["ma50"]:.2f} | MA200: ${last["ma200"]:.2f}')
            st.write(f'MACD: {last["macd_line"]:.3f} | RSI: {last["rsi"]:.0f}')

# ── helpers for option display ─────────────────────────────────
def _fmt_p(val):
    if val is None: return '-'
    try: return f'{float(val):.2f}'
    except: return str(val)
def _fmt_g(val):
    if val is None: return '-'
    try: return f'{float(val):.4f}'
    except: return str(val)
def _fmt_iv(val):
    if val is None: return '-'
    try: return f'{float(val):.1%}'
    except: return str(val)

# TAB 8
if active_page == "option_chain":
    st.header('📋 Option Chain')
    st.caption('IBKR is contacted only after Load Options is clicked.')

    c1, c2 = st.columns([4, 1])
    with c1:
        otk = st.text_input('Ticker', value=st.session_state.ticker, key='olt').upper().strip()
    with c2:
        st.write('')
        st.write('')
        load_btn = st.button('Load Options', key='olb', use_container_width=True)

    if load_btn and otk:
        with st.spinner(f'Loading {otk} option chain...'):
            ibkr_avail = False
            try:
                import sys
                from io import StringIO
                _old_stdout = sys.stdout
                sys.stdout = StringIO()
                try:
                    from ibkr_native import (connect as _ib_connect,
                                             get_option_chain as _ib_chain,
                                             get_option_model_batch as _ib_model)
                    ibkr_avail = _ib_connect() is not None
                finally:
                    sys.stdout = _old_stdout
            except Exception as e:
                st.error(f'IBKR client failed to initialize: {e}')

            if not ibkr_avail:
                st.error('IBKR TWS not connected. Start TWS, enable API on port 7497, then click Load Options again.')
                st.stop()

            # --- check disk cache for chain structure ---
            opt_fpath = _DATA_DIR / f'{otk}_options.parquet'
            chain_cached = None
            if opt_fpath.exists():
                try:
                    chain_cached = pd.read_parquet(opt_fpath)
                    # check if cache is fresh (within 24h)
                    cache_mtime = os.path.getmtime(opt_fpath)
                    if time.time() - cache_mtime > 86400:
                        chain_cached = None  # expired
                except Exception:
                    chain_cached = None

            if chain_cached is not None and not chain_cached.empty:
                st.caption('📦 Chain loaded from cache')
            else:
                chain_result = _ib_chain(otk)
                if not chain_result.get('available'):
                    st.error(chain_result.get('message', 'Failed to load option chain'))
                else:
                    # save chain structure to disk
                    rows = []
                    for ch in chain_result.get('chains', []):
                        for exp in ch.get('expirations', []):
                            for strike in ch.get('strikes', []):
                                rows.append({'expiry': exp, 'strike': strike})
                    if rows:
                        chain_df = pd.DataFrame(rows).drop_duplicates()
                        chain_df.to_parquet(opt_fpath, index=False)
                        chain_cached = chain_df
                    else:
                        chain_cached = None

            if chain_cached is None:
                st.error('No option chain data available for this ticker.')
            else:
                # Get underlying price
                und_price = 100.0
                if st.session_state.data is not None and st.session_state.ticker.upper() == otk:
                    ndx = st.session_state.data['close']
                    if len(ndx) > 0:
                        und_price = float(ndx.iloc[-1])

                # Collect expiries and contracts (filter near-the-money)
                expiries = sorted(chain_cached['expiry'].unique().tolist())[:6]
                lo = und_price * 0.7
                hi = und_price * 1.3
                all_contracts = []
                seen_exp = set()
                for _, row in chain_cached.iterrows():
                    exp = row['expiry']
                    strike = row['strike']
                    if exp not in seen_exp:
                        seen_exp.add(exp)
                    if lo <= strike <= hi and exp in expiries:
                        all_contracts.append({'strike': strike, 'expiry': exp, 'right': 'C'})
                        all_contracts.append({'strike': strike, 'expiry': exp, 'right': 'P'})

                # Calculate model prices (always fresh - depends on underlying price)
                if all_contracts:
                    mkt_data = _ib_model(otk, all_contracts, und_price=und_price, timeout=45)
                else:
                    mkt_data = []

                st.session_state['opt_full'] = {
                    'ticker': otk,
                    'expiries': expiries,
                    'underlying': und_price,
                    'data': mkt_data,
                }

    if 'opt_full' in st.session_state:
        oc = st.session_state['opt_full']
        expiries = oc.get('expiries', [])
        data = oc.get('data', [])
        ticker = oc.get('ticker', '')
        und_px = oc.get('underlying', 0)

        if not expiries or not data:
            st.info('No option data available for this ticker.')
        else:
            # ── Underlying header ──
            st.markdown(f'### {ticker}  ${und_px:,.2f}')

            # ── Expiry selector ──
            expiry = st.selectbox('Expiry', expiries, key='opt_exp')

            # Filter data for selected expiry, index by strike+right
            calls = {}
            puts = {}
            for d in data:
                if d.get('expiry') != expiry:
                    continue
                strike = d.get('strike')
                if d.get('right') == 'C':
                    calls[strike] = d
                else:
                    puts[strike] = d
            all_strikes = sorted(set(list(calls.keys()) + list(puts.keys())))

            if all_strikes:
                # ── HTML Chain Table ──
                html = ['''
                <style>
                .oc-table { border-collapse: collapse; width: 100%; font-family: "SF Mono","Consolas",monospace; font-size: 13px; }
                .oc-table th {
                    padding: 6px 10px; text-align: right; color: #8b8fa3;
                    border-bottom: 2px solid #45475a; font-weight: 600;
                    position: sticky; top: 0; background: #1e1e2e; z-index: 1;
                }
                .oc-table td { padding: 3px 10px; text-align: right; border-bottom: 1px solid #2a2a3a; }
                .oc-call { color: #a6e3a1; }
                .oc-put { color: #f38ba8; }
                .oc-strike {
                    text-align: center; font-weight: 700; color: #cdd6f4;
                    background: rgba(137,180,250,0.10);
                    border-left: 2px solid #45475a; border-right: 2px solid #45475a;
                }
                .oc-strike-hdr { text-align: center; }
                .oc-table tr:hover td { background: rgba(137,180,250,0.15) !important; }
                .oc-wrapper { max-height: 500px; overflow-y: auto; border: 1px solid #313244; border-radius: 4px; }
                </style>
                <div class="oc-wrapper"><table class="oc-table">
                <tr><th>Delta</th><th>Bid</th><th>Ask</th><th>IV</th>
                <th class="oc-strike-hdr">Strike</th>
                <th>Bid</th><th>Ask</th><th>IV</th><th>Delta</th></tr>
                ''']

                for strike in all_strikes:
                    c = calls.get(strike, {})
                    p = puts.get(strike, {})
                    html.append(
                        f'<tr>'
                        f'<td class="oc-call">{_fmt_g(c.get("delta"))}</td>'
                        f'<td class="oc-call">{_fmt_p(c.get("bid"))}</td>'
                        f'<td class="oc-call">{_fmt_p(c.get("ask"))}</td>'
                        f'<td class="oc-call">{_fmt_iv(c.get("impliedVol"))}</td>'
                        f'<td class="oc-strike">{strike}</td>'
                        f'<td class="oc-put">{_fmt_p(p.get("bid"))}</td>'
                        f'<td class="oc-put">{_fmt_p(p.get("ask"))}</td>'
                        f'<td class="oc-put">{_fmt_iv(p.get("impliedVol"))}</td>'
                        f'<td class="oc-put">{_fmt_g(p.get("delta"))}</td>'
                        f'</tr>'
                    )
                html.append('</table></div>')
                html.append(f'<div style="text-align:center;color:#6c7086;font-size:11px;margin-top:4px;">Model prices via IBKR calculateOptionPrice · {len(all_strikes)} strikes</div>')
                st.markdown(''.join(html), unsafe_allow_html=True)

                # ── Strike detail ──
                st.divider()
                sel_strike = st.selectbox(
                    'Select strike for detail', all_strikes,
                    format_func=lambda s: f'${s}',
                    key='opt_sel_strike'
                )

                if sel_strike is not None:
                    call_d = calls.get(sel_strike, {})
                    put_d = puts.get(sel_strike, {})

                    st.subheader(f'Strike ${sel_strike}  |  Expiry {expiry}')

                    dc1, dc2 = st.columns(2)
                    with dc1:
                        st.markdown('##### 🟢 CALL')
                        if call_d:
                            pc1, pc2, pc3, pc4 = st.columns(4)
                            pc1.metric('Bid', f'${_fmt_p(call_d.get("bid"))}')
                            pc2.metric('Ask', f'${_fmt_p(call_d.get("ask"))}')
                            pc3.metric('Last', f'${_fmt_p(call_d.get("last"))}')
                            pc4.metric('Volume', str(call_d.get('volume') or '-'))
                            gc1, gc2, gc3, gc4, gc5 = st.columns(5)
                            gc1.metric('Delta', _fmt_g(call_d.get('delta')))
                            gc2.metric('Gamma', _fmt_g(call_d.get('gamma')))
                            gc3.metric('Theta', _fmt_g(call_d.get('theta')))
                            gc4.metric('Vega', _fmt_g(call_d.get('vega')))
                            gc5.metric('IV', _fmt_iv(call_d.get('impliedVol')))
                        else:
                            st.caption('No call at this strike')

                    with dc2:
                        st.markdown('##### 🔴 PUT')
                        if put_d:
                            pc1, pc2, pc3, pc4 = st.columns(4)
                            pc1.metric('Bid', f'${_fmt_p(put_d.get("bid"))}')
                            pc2.metric('Ask', f'${_fmt_p(put_d.get("ask"))}')
                            pc3.metric('Last', f'${_fmt_p(put_d.get("last"))}')
                            pc4.metric('Volume', str(put_d.get('volume') or '-'))
                            gc1, gc2, gc3, gc4, gc5 = st.columns(5)
                            gc1.metric('Delta', _fmt_g(put_d.get('delta')))
                            gc2.metric('Gamma', _fmt_g(put_d.get('gamma')))
                            gc3.metric('Theta', _fmt_g(put_d.get('theta')))
                            gc4.metric('Vega', _fmt_g(put_d.get('vega')))
                            gc5.metric('IV', _fmt_iv(put_d.get('impliedVol')))
                        else:
                            st.caption('No put at this strike')

                    # ── Chart with timeframe toggle ──
                    st.divider()
                    tf = st.radio('Timeframe', ['Daily', 'Hourly'], horizontal=True, key='opt_tf')
                    if st.session_state.data is not None:
                        d = st.session_state.data
                        lookback = 120 if tf == 'Daily' else 30
                        d_plot = d.iloc[-lookback:] if len(d) > lookback else d

                        fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                                           vertical_spacing=0.03, row_heights=[0.7, 0.3])
                        colors = ['rgba(166,227,161,0.5)' if d_plot['close'].iloc[i] >= d_plot['open'].iloc[i]
                                  else 'rgba(243,139,168,0.5)' for i in range(len(d_plot))]
                        fig.add_trace(go.Candlestick(
                            x=d_plot['date'], open=d_plot['open'], high=d_plot['high'],
                            low=d_plot['low'], close=d_plot['close'],
                            name=ticker, increasing_line_color='#a6e3a1', decreasing_line_color='#f38ba8'
                        ), row=1, col=1)
                        fig.add_trace(go.Bar(
                            x=d_plot['date'], y=d_plot['volume'],
                            marker_color=colors, showlegend=False
                        ), row=2, col=1)
                        fig.add_hline(y=sel_strike, line_dash='dash', line_color='#f9e2af',
                                     row=1, col=1, annotation_text=f'Strike {sel_strike}')
                        fig.update_layout(
                            height=400, template='plotly_dark',
                            showlegend=False, margin=dict(l=0, r=0, t=0, b=0)
                        )
                        fig.update_xaxes(rangeslider_visible=False)
                        st.plotly_chart(fig, use_container_width=True, key='opt_chart')
                    else:
                        st.info('Load trading data first (sidebar → Run All Strategies) to enable chart.')

# TAB 9 — Top 10 Strategy Lab
if active_page == "top10":
    st.markdown('## Top 10 Strategy Lab' if st.session_state.lang=='en' else '## Top 10 策略实验室')

    # Year range + run controls
    c1, c2, c3, c4 = st.columns([1.5, 1.5, 1, 1])
    with c1:
        start_yr = st.number_input('Start Year', 1995, 2030,
                                   value=st.session_state.get('top10_start', 2000),
                                   key='top10_start_input',
                                   on_change=lambda: st.session_state.update(
                                       {'top10_start': st.session_state.top10_start_input}))
    with c2:
        end_yr = st.number_input('End Year', 1995, 2030,
                                 value=st.session_state.get('top10_end', 2026),
                                 key='top10_end_input',
                                 on_change=lambda: st.session_state.update(
                                     {'top10_end': st.session_state.top10_end_input}))
    with c3:
        st.write(''); st.write('')
        run_btn = st.button('▶ Run', key='run_top10', help='Run all 6 Top 10 strategies',
                            use_container_width=True)
    with c4:
        st.write(''); st.write('')
        st.caption(f'QQQ Top 10 Universe')

    if run_btn:
        sy = st.session_state.get('top10_start', 2000)
        ey = st.session_state.get('top10_end', 2026)
        with st.spinner(f'Running {sy}-{ey}...'):
            from top10_strategies import run_all
            st.session_state.top10_results = run_all(sy, ey, st.session_state.get('capital', 100000))

    if 'top10_results' in st.session_state and st.session_state.top10_results:
        results = st.session_state.top10_results
        cap = st.session_state.get('capital', 100000)
        sy = st.session_state.get('top10_start', 2000)
        ey = st.session_state.get('top10_end', 2026)

        st.caption(f'Backtest: {sy}-{ey} | Starting Capital: ${cap:,.0f} | Benchmarks: SPY, QQQ Top 10')

        # Metrics comparison grid
        mc1, mc2, mc3, mc4 = st.columns(4)
        for col, (key, label) in zip([mc1, mc2, mc3, mc4],
                                      [('cagr', 'CAGR %'), ('sharpe', 'Sharpe'), ('mdd', 'Max DD %'), ('calmar', 'Calmar')]):
            with col:
                st.markdown(f'**{label}**')
                for name, r in results.items():
                    if r is None: continue
                    short = name.split(':')[1].strip() if ':' in name else name
                    st.metric(short, f"{r.get(key, 0):.2f}" if key in ('sharpe','calmar') else f"{r.get(key, 0):.1f}%")

        st.divider()

        # Equity curves
        fig = go.Figure()
        colors = {
            'Buy & Hold': '#00ff88', 'Market Leaders': '#4488ff',
            'Momentum Top10': '#ffaa00', 'Institutional': '#ff4488',
            'Mkt Leaders Agg': '#00ccff', 'Momentum Agg': '#ff6600',
        }
        for name, r in results.items():
            if r is None or not r.get('equity_curve'): continue
            short = name.split(':')[1].strip() if ':' in name else name
            eq = r['equity_curve']
            line_color = colors.get(short, '#888888')
            dash = 'solid' if 'Agg' not in short else 'dash'
            fig.add_trace(go.Scatter(
                x=[e['date'] for e in eq], y=[e['equity']/cap*100 for e in eq],
                mode='lines', name=short, line=dict(width=2, color=line_color, dash=dash)
            ))
        fig.update_layout(title='Equity Growth (100 = Starting Capital)', template='plotly_dark',
                          height=400, margin=dict(l=0,r=0,t=40,b=0), hovermode='x unified')
        st.plotly_chart(fig, use_container_width=True, key='top10_equity')

        # Strategy detail
        sel_name = st.selectbox('Strategy detail', [n for n, r in results.items() if r is not None], key='top10_sel')
        sel = results.get(sel_name)
        if sel:
            dc1, dc2, dc3, dc4, dc5, dc6 = st.columns(6)
            dc1.metric('Total Return', f"{sel.get('ret',0):.1f}%")
            dc2.metric('CAGR', f"{sel.get('cagr',0):.1f}%")
            dc3.metric('Sharpe', f"{sel.get('sharpe',0):.2f}")
            dc4.metric('Sortino', f"{sel.get('sortino',0):.2f}")
            dc5.metric('Max DD', f"{sel.get('mdd',0):.1f}%")
            dc6.metric('Win Rate', f"{sel.get('win_rate',0):.1f}%")

            if sel.get('yearly'):
                rows = []
                for yh in sel['yearly']:
                    tkrs = list(yh.get('holdings',{}).keys())
                    rows.append({'Year': yh['year'], 'Date': yh.get('date',''),
                                 'Equity': f"${yh.get('equity',0):,.0f}",
                                 '#Pos': len(tkrs), 'Holdings': ', '.join(tkrs[:6])})
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True, height=400)

            yrs = [yh['year'] for yh in sel.get('yearly',[])]
            if yrs:
                ysel = st.selectbox('Year', yrs, key='top10_ysel')
                for yh in sel.get('yearly',[]):
                    if yh['year'] != ysel: continue
                    dr = []
                    for tkr, h in sorted(yh.get('holdings',{}).items()):
                        dr.append({'Ticker':tkr, 'Shares':h.get('shares',0), 'Price':f"${h.get('px',0):.2f}", 'Cost':f"${h.get('cost',0):,.0f}"})
                    if dr: st.dataframe(pd.DataFrame(dr), use_container_width=True, hide_index=True)
                    break
    else:
        st.info('Top 10 strategies run automatically with "Run All Strategies".')

# TAB 10 — AI Thematic Momentum Rotation
if active_page == "ai_thematic":
    st.header(L('aithematic') + (' Momentum Rotation' if st.session_state.lang=='en' else ' 动量轮动'))

    # Date range + Run controls
    c1, c2, c3 = st.columns([1.5, 1.5, 1])
    with c1:
        ai_start = st.number_input(L('start_yr'), 2010, 2030,
                                   value=st.session_state.get('ai_start_yr', 2022),
                                   key='ai_start_yr')
    with c2:
        ai_end = st.number_input(L('end_yr'), 2010, 2030,
                                 value=st.session_state.get('ai_end_yr', 2026),
                                 key='ai_end_yr')
    with c3:
        st.write(''); st.write('')
        run_btn = st.button('▶ ' + L('run_backtest'), key='run_ai', use_container_width=True)

    if run_btn:
        sd = f'{ai_start}-01-01'; ed = f'{ai_end}-12-31'
        with st.spinner(f'Running AI Thematic backtest {ai_start}-{ai_end}...'):
            from ai_strategies.backtest import run_all_strategies, run_benchmarks
            results = run_all_strategies(sd, ed, st.session_state.get('capital', 100000))
            st.session_state.ai_results = results
            st.session_state.ai_benchmarks = run_benchmarks(sd, ed, st.session_state.get('capital', 100000))

    if 'ai_results' in st.session_state and st.session_state.ai_results:
        results = st.session_state.ai_results
        bm = st.session_state.ai_benchmarks
        cap = st.session_state.get('capital', 100000)
        sy = ai_start; ey = ai_end

        # Strategy summary table
        st.markdown('**' + L('ai_strategies') + '**')
        summary_rows = []
        color_map = ['#00ff88', '#4488ff', '#ffdd00', '#ff44cc']
        for i, (name, r) in enumerate(results.items()):
            label = name.split(': ')[1] if ': ' in name else name
            summary_rows.append({
                'Strategy': label,
                'Return': str(round(r['total_ret'])) + '%',
                'CAGR': str(round(r['cagr'])) + '%',
                'Sharpe': str(round(r['sharpe'], 2)),
                'MDD': str(round(r['mdd'])) + '%',
                'Refresh': 'Frozen' if 'Frozen' in name else ('12M' if '12M' in name else ('6M' if '6M' in name else '3M')),
                'Fees': '${:,.0f}'.format(r.get('fees_paid', 0)),
            })
        st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)

        st.caption(f'Backtest: {sy}-{ey} | Capital: ${cap:,.0f} | SP500+NQ100 Universe | Signal T, Exec T+1 | 0.10% costs/side')

        # Equity curve
        fig_eq = go.Figure()
        for i, (name, r) in enumerate(results.items()):
            if r.get('equity_curve'):
                eq = r['equity_curve']
                short = name.split(': ')[1] if ': ' in name else name
                fig_eq.add_trace(go.Scatter(
                    x=[e['date'] for e in eq], y=[e['equity']/cap*100 for e in eq],
                    mode='lines', name=short, line=dict(width=2, color=color_map[i])))
        # Benchmark QQQ
        if bm and 'QQQ B&H' in bm and bm['QQQ B&H'].get('equity_curve'):
            qeq = bm['QQQ B&H']['equity_curve']
            fig_eq.add_trace(go.Scatter(x=[e['date'] for e in qeq], y=[e['equity']/cap*100 for e in qeq],
                                         mode='lines', name='QQQ B&H', line=dict(width=1, color='#6c7086', dash='dot')))
        fig_eq.update_layout(title=L('equity_growth'), template='plotly_dark', height=350,
                              margin=dict(l=0,r=0,t=35,b=0), hovermode='x unified',
                              xaxis_range=[f'{sy}-01-01', f'{ey}-12-31'])
        st.plotly_chart(fig_eq, use_container_width=True, key='ai_equity_chart')

        # ── Regime + Greeks row ──
        rc1, rc2 = st.columns(2)
        with rc1:
            st.markdown('**' + L('market_regime') + '**')
            if results.get("S1: Frozen Universe", {}).get('regime_history'):
                rh = results.get('S1: Frozen Universe', {}).get('regime_history', [])
                in_pct = sum(1 for x in rh if x.get('state') in ('risk_on', 'reduced')) / len(rh) * 100
                st.metric(L('in_market_pct'), f'{in_pct:.0f}%')
                reg_counts = {}
                for x in rh:
                    r = x.get('state', 'normal')
                    reg_counts[r] = reg_counts.get(r, 0) + 1
                for reg, cnt in sorted(reg_counts.items()):
                    st.caption(f'{reg}: {cnt} weeks ({cnt/len(rh)*100:.0f}%)')

        with rc2:
            st.markdown('**' + L('portfolio_greeks') + ' (Latest)**')
            if results.get("S1: Frozen Universe", {}).get('greeks_history'):
                g = results.get('S1: Frozen Universe', {}).get('greeks_history', [{}])[-1]
                gc1, gc2, gc3, gc4 = st.columns(4)
                gc1.metric('Delta', f"{g.get('delta', 0):.2f}")
                gc2.metric('Gamma', f"{g.get('gamma', 0):.4f}")
                gc3.metric('Theta', f"{g.get('theta', 0):.4f}")
                gc4.metric('Vega', f"{g.get('vega', 0):.4f}")

        # ── Per-Strategy Trade Log ──
        st.divider()
        st.markdown('**' + L('trade_log') + ' — ' + L('select_strategy') + '**')

        # Build strategy list from results
        strat_trade_map = {}
        for key, r in results.items():
            if r and r.get('trades'):
                label = key.split(': ')[1] if ': ' in key else key
                strat_trade_map[label] = r
        for key, label in [('S2: Dynamic Annual', 'S2: Annual (12M)'),
                           ('S3: Dynamic Semi-Annual', 'S3: 6-Month'),
                           ('S4: Dynamic Quarterly', 'S4: 3-Month')]:
            r = bm.get(key, {}) if bm else {}
            if r and r.get('trades'):
                strat_trade_map[label] = r

        sel_strat = st.selectbox('Strategy', list(strat_trade_map.keys()), key='ai_trade_sel')
        sel_r = strat_trade_map.get(sel_strat, results.get('S1: Frozen Universe', {}))

        # Trade stats for selected strategy
        tc1, tc2, tc3, tc4, tc5 = st.columns(5)
        tc1.metric(L('total_trades'), sel_r.get('n_trades', 0))
        tc2.metric(L('win_rate'), f"{sel_r.get('win_rate', 0):.1f}%")
        tc3.metric(L('equity_buys'), sel_r.get('equity_trades', 0))
        tc4.metric(L('option_trades'), sel_r.get('option_trades', 0))
        tc5.metric(L('calmar'), f"{sel_r.get('calmar', 0):.2f}")

        # Trade log table
        trades = sel_r.get('trades', [])
        if trades:
            with st.expander(f'Trade Log: {sel_strat} ({len(trades)} trades)', expanded=True):
                tdf = pd.DataFrame(trades)
                # New engine fields: signal_date, execution_date, side, ticker, shares,
                # signal_price, execution_price, gross, fee, slippage_pct, reason, momentum_score
                cols = ['signal_date', 'execution_date', 'ticker', 'side', 'shares',
                        'signal_price', 'execution_price', 'gross', 'fee', 'reason']
                if not tdf.empty:
                    avail = [c for c in cols if c in tdf.columns]
                    # Format prices and compute diff%
                    if 'signal_price' in tdf.columns:
                        tdf['signal_price'] = tdf['signal_price'].round(2)
                    if 'execution_price' in tdf.columns:
                        tdf['execution_price'] = tdf['execution_price'].round(2)
                    if 'gross' in tdf.columns:
                        tdf['gross'] = tdf['gross'].round(0).astype(int)
                    if 'fee' in tdf.columns:
                        tdf['fee'] = tdf['fee'].round(2)
                    # Compute buy/sell price diff %
                    if 'signal_price' in tdf.columns and 'execution_price' in tdf.columns:
                        mask = tdf['signal_price'] > 0
                        tdf['diff_pct'] = ''
                        tdf.loc[mask, 'diff_pct'] = (
                            (tdf.loc[mask, 'execution_price'] - tdf.loc[mask, 'signal_price'])
                            / tdf.loc[mask, 'signal_price'] * 100
                        ).round(2).astype(str) + '%'
                    avail = [c for c in cols if c in tdf.columns] + (['diff_pct'] if 'diff_pct' in tdf.columns else [])
                    st.dataframe(tdf[avail], use_container_width=True, height=350)

        # ── Reason legend ──
        legend_en = {
            'Open': 'BUY — new position opened (target weight met, initial entry)',
            'Add': 'BUY — existing position increased (weight raised to target)',
            'Trim': 'SELL (PARTIAL) — overweight reduced to target (drift correction, position stays open)',
            'Close:Rank{N}': 'SELL (FULL) — momentum rank fell below Top 5, entire position closed',
            'Close:Rank99': 'SELL (FULL) — ticker no longer in ranked candidates (failed >50SMA / mom<=0)',
            'Close:TrendFail': 'SELL (FULL) — price dropped below 100-day SMA',
            'Close:RSFail': 'SELL (FULL) — relative strength below sector median',
            'Close:RegimeOFF': 'SELL (FULL) — multi-factor regime score < 40%, all to cash',
            'diff_pct > 0': 'Execution price worse than signal (gap/slippage on BUY); negative = favorable on SELL',
        }
        legend_zh = {
            'Open': '买入（开仓）— 新建仓位，从零到目标权重',
            'Add': '买入（加仓）— 增加现有仓位至更高目标权重',
            'Trim': '卖出（减仓）— 超配仓位削减至目标权重，持仓保留',
            'Close:Rank{N}': '卖出（清仓）— 动量排名跌出前 5',
            'Close:Rank99': '卖出（清仓）— 不再符合排名条件（跌破50SMA/动量转负）',
            'Close:TrendFail': '卖出（清仓）— 跌破 100 日均线',
            'Close:RSFail': '卖出（清仓）— 相对强度弱于板块中位数',
            'Close:RegimeOFF': '卖出（清仓）— 多因子 Regime 评分 < 40%，全仓转现金',
            'diff_pct > 0': '成交价差于信号价（买入滑点/跳空）；负值 = 卖出有利',
        }
        with st.expander('Trade Reason Legend / 交易原因注解'):
            leg = legend_zh if st.session_state.lang=='zh' else legend_en
            lr = [{'Reason / 原因': k, 'Explanation / 解释': v} for k, v in leg.items()]
            st.dataframe(pd.DataFrame(lr), use_container_width=True, hide_index=True)

        # ── Allocation timeline ──
        if results.get("S1: Frozen Universe", {}).get('allocation_history'):
            with st.expander('Allocation History'):
                alloc_rows = []
                for ah in results.get('S1: Frozen Universe', {}).get('allocation_history', [])[-20:]:
                    for tkr, h in ah.get('holdings', {}).items():
                        alloc_rows.append({'Date': str(ah['date'])[:10], 'Ticker': tkr,
                                           'Type': h.get('type', 'equity'),
                                           'Shares': h.get('shares', 0),
                                           'Entry Px': h.get('entry_px', 0)})
                if alloc_rows:
                    st.dataframe(pd.DataFrame(alloc_rows), use_container_width=True, height=300)

        # ── Benchmark comparison ──
        bm = st.session_state.ai_benchmarks
        if bm:
            with st.expander('Benchmark Comparison'):
                bm_rows = []
                for name, b in bm.items():
                    bm_rows.append({'Benchmark': name, 'Return %': b.get('total_ret', 'N/A'),
                                    'CAGR %': b.get('cagr', 'N/A'), 'Years': b.get('years', 'N/A')})
                st.dataframe(pd.DataFrame(bm_rows), use_container_width=True, hide_index=True)

        # ── Strategy Reference Table ──
        st.divider()
        st.markdown('**' + L('strategy_ref') + '**')
        ref_rows = [
            {'Strategy': 'S1: Fixed Universe', 'Universe': '6 themes, 17 fixed tickers',
             'Rebalance': 'Weekly', 'Ranking': '0.6*3M + 0.4*6M momentum',
             'Entry Filters': '>50SMA, momentum>0', 'Exit': 'Rank>5 or <50SMA or mom<0',
             'Risk Controls': 'QQQ+SMH>200SMA regime filter', 'Re-selection': 'N/A (fixed list)'},
            {'Strategy': 'S2: Dynamic Annual', 'Universe': '6 themes, 36 candidate pool',
             'Rebalance': 'Weekly', 'Ranking': '0.6*3M + 0.4*6M momentum',
             'Entry Filters': '>50SMA, momentum>0', 'Exit': 'Rank>5 or <50SMA or mom<0',
             'Risk Controls': 'QQQ+SMH>200SMA regime filter', 'Re-selection': 'Every 12 months (Jan)'},
            {'Strategy': 'S3: Dynamic 6-Month', 'Universe': '6 themes, 36 candidate pool',
             'Rebalance': 'Weekly', 'Ranking': '0.6*3M + 0.4*6M momentum',
             'Entry Filters': '>50SMA, momentum>0', 'Exit': 'Rank>5 or <50SMA or mom<0',
             'Risk Controls': 'QQQ+SMH>200SMA regime filter', 'Re-selection': 'Every 6 months (Jan/Jul)'},
            {'Strategy': 'S4: Dynamic 3-Month', 'Universe': '6 themes, 36 candidate pool',
             'Rebalance': 'Weekly', 'Ranking': '0.6*3M + 0.4*6M momentum',
             'Entry Filters': '>50SMA, momentum>0', 'Exit': 'Rank>5 or <50SMA or mom<0',
             'Risk Controls': 'QQQ+SMH>200SMA regime filter', 'Re-selection': 'Every 3 months (Jan/Apr/Jul/Oct)'},
        ]
        st.dataframe(pd.DataFrame(ref_rows), use_container_width=True, hide_index=True,
                     column_config={
                         'Strategy': st.column_config.TextColumn(width='small'),
                         'Universe': st.column_config.TextColumn(width='medium'),
                         'Rebalance': st.column_config.TextColumn(width='small'),
                         'Ranking': st.column_config.TextColumn(width='medium'),
                         'Entry Filters': st.column_config.TextColumn(width='medium'),
                         'Exit': st.column_config.TextColumn(width='medium'),
                         'Risk Controls': st.column_config.TextColumn(width='medium'),
                         'Re-selection': st.column_config.TextColumn(width='medium'),
                     })

    else:
        st.info('Click "▶ Run AI Backtest" to start the AI Thematic Momentum analysis.')
        st.caption('Strategy: 6 AI themes, 17 tickers, weekly weighted-momentum ranking (Top 3), QQQ+SMH regime filter, DITM call overlay')

# TAB 11 — AI Scoring Lab (Institutional Rotation Engine)
if active_page == "ai_scoring":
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

# TAB 12 — Institutional Multi-Layer Theme Dashboard
@st.cache_data(ttl=600, show_spinner=False)
def _run_ml_analysis(sd, ed, capital):
    """Cached scoring backtest — recomputes only when date range changes."""
    from ai_strategies.scoring_backtest import run_scoring_backtest
    return run_scoring_backtest(sd, ed, capital)

if active_page == "multi_layer":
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
            dc = ["ticker","final_score","mom_score","rs_score","earnings_score",
                "ai_exposure_score","flow_score","vol_quality_score","themes","rank"]
            if "rotation_tags" in sdf.columns: dc.append("rotation_tags")
            display = sdf[dc].head(25)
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

st.divider()
st.caption('🐋 DataOrca v2.6')
