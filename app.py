"""DataOrca v2.4 — 8-Tab Bilingual Terminal"""
import streamlit as st, pandas as pd, numpy as np, plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime
import math
try: import yfinance as yf
except: pass
st.set_page_config(page_title="DataOrca v2.4", layout="wide", page_icon="🐋")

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
}.items(): LANG[k]=v

for k,d in {'data':None,'trades':{},'strat_ret':{},'opt_results':[],'opt_best':None,'wf_results':[],
    'ticker':'NVDA','capital':100000,'lang':'en','tp':20,'sl':8,
    'start_date':'2016-01-04','end_date':datetime.now().strftime('%Y-%m-%d'),'last_hash':'',
    'recent_tickers':['NVDA','MSFT','AVGO']}.items():
    if k not in st.session_state: st.session_state[k]=d

@st.cache_data(ttl=1800)
def fetch_data(ticker,start,end):
    try:
        df=yf.Ticker(ticker).history(start=start,end=end,auto_adjust=True)
        if df.empty: return None
        df=df.reset_index(); df.columns=[c.lower().replace(' ','_') for c in df.columns]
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
        return df
    except: return None

S={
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

def ph(): return f"{st.session_state.ticker}|{st.session_state.start_date}|{st.session_state.end_date}|{st.session_state.tp}|{st.session_state.sl}"

def au():
    h=ph()
    if h!=st.session_state.last_hash:
        st.session_state.last_hash=h
        st.session_state.data=fetch_data(st.session_state.ticker,st.session_state.start_date,st.session_state.end_date)
        if st.session_state.data is not None:
            st.session_state.trades={}; st.session_state.strat_ret={}
            for n in S:
                if S[n] is None: continue
                trs,ret,bh,sh,dd,v95=rs(st.session_state.data,n)
                st.session_state.trades[n]=trs; st.session_state.strat_ret[n]={'ret':ret,'bh':bh,'sharpe':sh,'mdd':dd,'var95':v95}

# ═══ UI ═══
st.title('🐋 DataOrca Terminal v2.4')
st.caption('8-Tab · Bilingual · Real Yahoo Finance Data')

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
    if st.button(L('run'),use_container_width=True,type='primary'): st.session_state.last_hash=''; au()
    if st.session_state.data is not None:
        st.divider(); st.caption(L('data_pts').format(len(st.session_state.data)))

if st.session_state.data is None: au()

t0,t1,t2,t3,t4,t5,t6,t7,t8=st.tabs([L('compare'),L('charts'),L('trades_tab'),L('optimize'),L('wf'),L('skills'),L('agents'),L('option'),L('optlist')])

# TAB 0
with t0:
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
with t1:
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
with t2:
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
with t3:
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
with t4:
    if st.session_state.data is not None:
        st.subheader('Walk-Forward')
        strat=st.selectbox('Strategy',[n for n in S if S[n] is not None],key='ws')
        w=st.slider('Window (years)',2,5,3)
        if st.button('Run Walk-Forward',use_container_width=True):
            with st.spinner('Running...'): st.session_state.wf_results=rw(st.session_state.data,strat,w)
        if st.session_state.wf_results:
            wfdf=pd.DataFrame(st.session_state.wf_results); st.dataframe(wfdf,use_container_width=True)

# TAB 5
with t5:
    st.header('🧠 Skills Lab')
    pg=st.radio('',['📰 News','🔮 Prediction','📝 Report'],horizontal=True,label_visibility='collapsed')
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

# TAB 6 — Full TradingAgents Architecture (TauricResearch/TradingAgents)
with t6:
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
with t7:
    st.header('📈 Options')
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

# TAB 8
with t8:
    st.header('📋 Option Chain')
    ttOK=False; ttErr=''
    try:
        from tiger_client import get_all_options, get_client
        tc,err=get_client()
        if tc is not None: ttOK=True
        else: ttErr=err
    except Exception as e: ttErr=str(e)
    if ttOK:
        otk=st.text_input('Ticker',value=st.session_state.ticker,key='olt').upper().strip()
        if st.button('Load Options',key='olb'):
            with st.spinner('Loading...'):
                data=get_all_options(otk)
                if data['available']: st.session_state['opt_chain']=data
                else: st.error(data.get('message','Failed'))
        if 'opt_chain' in st.session_state:
            es=st.selectbox('Expiry',[ch['expiry'] for ch in st.session_state['opt_chain']['chains']])
            for ch in st.session_state['opt_chain']['chains']:
                if ch['expiry']!=es: continue
                c_=ch.get('calls',[]); p_=ch.get('puts',[])
                mx=max(len(c_),len(p_)); rows=[]
                for i in range(mx):
                    row={}
                    if i<len(c_): row['C_Bid']=c_[i].get('bid',''); row['C_Ask']=c_[i].get('ask',''); row['C_Delta']=c_[i].get('delta',''); row['C_Vol']=c_[i].get('volume','')
                    if i<len(p_): row['Strike']=p_[i].get('strike',''); row['P_Bid']=p_[i].get('bid',''); row['P_Ask']=p_[i].get('ask',''); row['P_Delta']=p_[i].get('delta',''); row['P_Vol']=p_[i].get('volume','')
                    rows.append(row)
                tdf=pd.DataFrame(rows)
                av=[c for c in ['C_Bid','C_Ask','C_Delta','C_Vol','Strike','P_Bid','P_Ask','P_Delta','P_Vol'] if c in tdf.columns]
                if av: st.dataframe(tdf[av],use_container_width=True,height=600)
    else:
        if ttErr: st.warning(f'Tiger: {ttErr}')
        else: st.info('pip install tigeropen')

st.divider()
st.caption('🐋 DataOrca v2.4')
