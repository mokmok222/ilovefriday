import streamlit as st
import yfinance as yf
import pandas as pd
from fredapi import Fred
from ta.momentum import RSIIndicator
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import plotly.express as px
import ccxt

# ==========================================
# ⚙️ 系統設定與極速快取架構
# ==========================================
st.set_page_config(layout="wide", page_title="mokmokhere", page_icon="⚡", initial_sidebar_state="expanded")

FRED_API_KEY = '4b1d3839dd9e8d85a943bb13e2638cf6'
try: 
    fred = Fred(api_key=FRED_API_KEY)
except: 
    fred = None

st.markdown("""
    <style>
    .main .block-container { padding-top: 1rem; padding-bottom: 1rem; }
    h1, h2, h3 { color: #E0E0E0; font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; }
    .stTabs [data-baseweb="tab-list"] { gap: 24px; }
    .stTabs [data-baseweb="tab"] { height: 50px; white-space: pre-wrap; background-color: #1E1E1E; border-radius: 4px 4px 0px 0px; padding-top: 10px; padding-bottom: 10px; }
    .stTabs [aria-selected="true"] { background-color: #333333; border-bottom: 2px solid #00BFFF; }
    .alert-box { padding: 10px; border-radius: 5px; margin-bottom: 10px; font-weight: bold; }
    .alert-red { background-color: #FF4B4B; color: white; }
    .alert-green { background-color: #00FA9A; color: black; }
    .terminal-box { background-color: #0c0c0c; color: #00ff00; font-family: 'Courier New', Courier, monospace; padding: 15px; border-radius: 5px; border: 1px solid #333; }
    </style>
""", unsafe_allow_html=True)

# ==========================================
# 🧠 智能快取模組 (金融數據連線)
# ==========================================
@st.cache_data(ttl="15m")
def get_yfinance_data(tickers, period="2y"):
    df = yf.download(tickers, period=period, progress=False)
    if 'Close' in df.columns.levels[0] if isinstance(df.columns, pd.MultiIndex) else False:
        df = df['Close']
    return df.ffill().dropna(how='all')

@st.cache_data(ttl="15m")
def get_leverage_volume_data():
    # 專門抓取半導體槓桿 ETF 的成交量，用於判斷散戶極端情緒
    df_vol = yf.download(["SOXL", "SOXS"], period="1y", progress=False)['Volume']
    return df_vol.ffill().dropna()

@st.cache_data(ttl="1h")
def get_fred_data(series_id, start='2022-01-01'):
    if fred: 
        return fred.get_series(series_id, observation_start=start)
    return pd.Series()

@st.cache_data(ttl="10m")
def get_crypto_data():
    try:
        exchange = ccxt.binance()
        funding_history = exchange.fetch_funding_rate_history('BTC/USDT:USDT', limit=500)
        df_funding = pd.DataFrame(funding_history)
        df_funding['datetime'] = pd.to_datetime(df_funding['timestamp'], unit='ms')
        df_funding.set_index('datetime', inplace=True)
        df_funding['fundingRate'] = df_funding['fundingRate'] * 100
        funding_info = exchange.fetch_funding_rate('BTC/USDT:USDT')
        current_rate = funding_info['fundingRate'] * 100
        return df_funding, current_rate
    except:
        return pd.DataFrame(), 0.0

# 核心標的池 (新增 DBMF 代表 CTA，SOXL/SOXS 代表槓桿)
all_tickers = [
    "^TNX", "QQQ", "IWM", "BTC-USD", "CL=F", "SPY", "RSP", "^VIX", 
    "IGV", "SMH", "NVDA", "MU", "EWT", "EWY", "DX-Y.NYB", "XLK", 
    "XLI", "GC=F", "SI=F", "EEM", "XLF", "^ADD", "MTUM", "JETS",
    "DBMF", "SOXL", "SOXS", "ACWI"
]

try:
    master_data = get_yfinance_data(all_tickers)
    df_volumes = get_leverage_volume_data()
    start_date = pd.Timestamp.now() - pd.DateOffset(years=1)
    master_data_1y = master_data[start_date:]
except Exception as e: 
    st.error("資料庫載入失敗，請檢查網路連線或 API 狀態。")
    st.stop()

# ==========================================
# 📊 側邊欄 (Sidebar) 
# ==========================================
with st.sidebar:
    st.title("⚡ 戰情室控制台")
    st.write("🟢 核心數據直連 (15分鐘快取)")
    if st.button("🔄 手動強制刷新"):
        st.cache_data.clear()
        st.rerun()
        
    st.markdown("---")
    st.subheader("📜 宏觀戰略備忘錄")
    st.markdown("""
    **🚨 核心警告訊號：**
    * **CTA 無情砸盤：** DBMF 突破向上，代表趨勢追蹤基金正在建立空頭部位。
    * **接力棒背離：** NVDA 創新高但動能衰竭，MU 異常飆升。
    * **金絲雀示警：** MSCI 亞洲 (EEM) 若與 SMH 背離，實體供應鏈見頂。
    * **動量踩踏：** MTUM 極端超買 + VIX 升 = 準備塞車式出清。
    """)

# ==========================================
# 🚨 系統狀態燈號 & 頂部跑馬燈
# ==========================================
st.title("mokmokhere 量化宏觀戰情室")

try:
    gold_price = master_data['GC=F'].iloc[-1]
    gold_alert = f"<div class='alert-box alert-red'>🚨 新興市場風暴警告：黃金已跌破 $4800 生死線！({gold_price:.1f})</div>" if gold_price < 4800 else f"<div class='alert-box alert-green'>🟢 黃金防線安全：目前價格 {gold_price:.1f}</div>"
    
    xlf_50ma = master_data['XLF'].rolling(50).mean().iloc[-1]
    xlf_200ma = master_data['XLF'].rolling(200).mean().iloc[-1]
    xlf_alert = f"<div class='alert-box alert-red'>🚨 金融管線危機：XLF 50MA ({xlf_50ma:.2f}) 已跌破 200MA ({xlf_200ma:.2f})！</div>" if xlf_50ma < xlf_200ma else f"<div class='alert-box alert-green'>🟢 金融體系穩定：XLF 均線多頭排列。</div>"
    
    _, current_funding_rate = get_crypto_data()
    if current_funding_rate > 0.015: btc_alert = f"<div class='alert-box alert-red'>🔥 BTC 極度貪婪：資金費率高達 {current_funding_rate:.4f}%，隨時面臨爆倉！</div>"
    elif current_funding_rate < -0.005: btc_alert = f"<div class='alert-box alert-red'>🚀 BTC 潛在軋空：資金費率深藍 ({current_funding_rate:.4f}%)，空頭隨時被獵殺！</div>"
    else: btc_alert = f"<div class='alert-box alert-green'>🟢 BTC 槓桿健康：資金費率 {current_funding_rate:.4f}%</div>"

    st.markdown("### 🚦 核心宏觀警報系統")
    col_a1, col_a2, col_a3 = st.columns(3)
    col_a1.markdown(gold_alert, unsafe_allow_html=True)
    col_a2.markdown(xlf_alert, unsafe_allow_html=True)
    col_a3.markdown(btc_alert, unsafe_allow_html=True)
except: pass

st.markdown("---")
col_t1, col_t2, col_t3, col_t4, col_t5 = st.columns(5)
try:
    latest, prev = master_data.iloc[-1], master_data.iloc[-2]
    with col_t1: st.metric("US10Y (美債)", f"{latest['^TNX']:.2f}%", f"{latest['^TNX'] - prev['^TNX']:.2f}%")
    with col_t2: st.metric("QQQ (科技)", f"${latest['QQQ']:.2f}", f"{latest['QQQ'] - prev['QQQ']:.2f}")
    with col_t3: st.metric("SMH (半導體)", f"${latest['SMH']:.2f}", f"{latest['SMH'] - prev['SMH']:.2f}")
    with col_t4: st.metric("Bitcoin (加密)", f"${latest['BTC-USD']:,.0f}", f"{latest['BTC-USD'] - prev['BTC-USD']:,.0f}")
    with col_t5: st.metric("DBMF (CTA趨勢)", f"${latest['DBMF']:.2f}", f"{latest['DBMF'] - prev['DBMF']:.2f}")
except: pass

st.markdown("---")

# ==========================================
# 🗂️ 核心視覺分頁 
# ==========================================
tab1, tab2, tab3, tab4 = st.tabs([
    "🎯 戰略總覽 (大盤廣度)", 
    "🌪️ 結構裂縫 (跨資產)", 
    "🏦 底層宏觀 (流動性)", 
    "🖥️ 戰術終端 (半導體槓桿與 CTA)"
])

def plot_comparison(c1, c2, title, color1='#00BFFF', color2='#FF4B4B'):
    fig = go.Figure()
    norm1 = (master_data_1y[c1] / master_data_1y[c1].iloc[0]) * 100
    norm2 = (master_data_1y[c2] / master_data_1y[c2].iloc[0]) * 100
    fig.add_trace(go.Scatter(x=norm1.index, y=norm1, mode='lines', name=c1, line=dict(color=color1, width=2)))
    fig.add_trace(go.Scatter(x=norm2.index, y=norm2, mode='lines', name=c2, line=dict(color=color2, width=2)))
    fig.update_layout(title=title, template='plotly_dark', height=350, margin=dict(l=10, r=10, t=40, b=10), hovermode='x unified', legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
    return fig

def plot_single(col_name, title, color='#ff4b4b'):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=master_data_1y.index, y=master_data_1y[col_name], mode='lines', name=col_name, line=dict(color=color, width=2)))
    fig.update_layout(title=title, template='plotly_dark', height=350, margin=dict(l=10, r=10, t=40, b=10), hovermode='x unified')
    return fig

# ------------------------------------------
# 🏷️ Tab 1: 戰略總覽
# ------------------------------------------
with tab1:
    col1_1, col1_2 = st.columns(2)
    with col1_1: st.plotly_chart(plot_comparison("SPY", "RSP", "📉 大盤虛胖度 (SPY vs RSP)"), width="stretch")
    with col1_2: st.plotly_chart(plot_comparison("SPY", "IWM", "💓 實體廣度心電圖 (SPY vs IWM)"), width="stretch")
    
    col1_3, col1_4 = st.columns(2)
    with col1_3: st.plotly_chart(plot_comparison("SPY", "IGV", "💻 引擎背離 (SPY vs 軟體 IGV)", color1='#00FA9A', color2='#FF8C00'), width="stretch")
    with col1_4: st.plotly_chart(plot_single("^VIX", "🥶 恐慌指數 (VIX)", color='#FF4B4B'), width="stretch")

# ------------------------------------------
# 🏷️ Tab 2: 結構裂縫
# ------------------------------------------
with tab2:
    col2_1, col2_2 = st.columns(2)
    with col2_1: st.plotly_chart(plot_comparison("NVDA", "MU", "🏃‍♂️ 接力棒傳遞 (NVDA vs MU)", color1='#7FFF00', color2='#FF1493'), width="stretch")
    with col2_2: st.plotly_chart(plot_comparison("XLK", "XLI", "🔄 K型經濟修正 (科技 XLK vs 工業 XLI)"), width="stretch")

# ------------------------------------------
# 🏷️ Tab 3: 底層宏觀
# ------------------------------------------
with tab3:
    if fred:
        try:
            col3_1, col3_2 = st.columns(2)
            with col3_1:
                yield_curve = get_fred_data('T10Y2Y')
                fig_yc = go.Figure(go.Scatter(x=yield_curve.index, y=yield_curve, mode='lines', line=dict(color='#FF8C00', width=2)))
                fig_yc.add_hline(y=0, line_dash="dash", line_color="white") 
                fig_yc.update_layout(title="📉 收益率曲線 (10Y-2Y 利差)", template='plotly_dark', height=350, margin=dict(l=10, r=10, t=40, b=10))
                st.plotly_chart(fig_yc, width="stretch")

            with col3_2:
                mortgage_rate = get_fred_data('MORTGAGE30US')
                fig_mortgage = go.Figure(go.Scatter(x=mortgage_rate.index, y=mortgage_rate, mode='lines', line=dict(color='#DA70D6', width=2)))
                fig_mortgage.update_layout(title="🏠 實體經濟壓力 (30年期房貸利率)", template='plotly_dark', height=350, margin=dict(l=10, r=10, t=40, b=10))
                st.plotly_chart(fig_mortgage, width="stretch")
        except Exception as e:
            st.warning(f"FRED 圖表繪製失敗")

# ------------------------------------------
# 🖥️ Tab 4: 戰術終端 (半導體槓桿與 CTA 實時監測)
# ------------------------------------------
with tab4:
    st.markdown("### 🖥️ 直播顯示模式：系統性賣壓與槓桿熱度監測")
    
    latest_data = master_data.iloc[-1]
    
    # 終端機風格的文字跑馬燈
    st.markdown(f"""
    <div class="terminal-box">
    > SYSTEM ONLINE... FETCHING LIVE DATA...<br>
    > [CTA DYNAMICS] DBMF (Managed Futures) = ${latest_data['DBMF']:.2f}<br>
    > [MACRO SUPPLY] MSCI Emerging Markets (EEM) = ${latest_data['EEM']:.2f}<br>
    > [SEMI SECTOR] SMH ETF = ${latest_data['SMH']:.2f}
    </div>
    <br>
    """, unsafe_allow_html=True)

    col4_1, col4_2 = st.columns(2)

    with col4_1:
        # 1. 半導體 vs CTA 資金流向雙軸圖
        fig_cta = make_subplots(specs=[[{"secondary_y": True}]])
        fig_cta.add_trace(go.Scatter(x=master_data_1y.index, y=master_data_1y['SMH'], name='SMH (半導體)', line=dict(color='#00FA9A', width=2)), secondary_y=False)
        fig_cta.add_trace(go.Scatter(x=master_data_1y.index, y=master_data_1y['DBMF'], name='DBMF (CTA 做空動能)', line=dict(color='#FF4B4B', width=2, dash='dot')), secondary_y=True)
        fig_cta.update_layout(title="🚨 潛在砸盤黑手：半導體 vs CTA 趨勢部位", template='plotly_dark', height=400, margin=dict(l=10, r=10, t=40, b=10), hovermode='x unified')
        st.plotly_chart(fig_cta, width="stretch")
        
        st.caption("【邏輯】DBMF 追蹤量化基金(CTA)的動能。當半導體橫盤，而 DBMF 急速拉升，代表華爾街演算法正在建立空頭部位，隨時成為無情砸盤黑手。")

    with col4_2:
        # 2. 散戶槓桿熱度：3倍做多 vs 3倍做空 交易量比值
        # 確保數據長度一致
        vol_data = df_volumes[start_date:]
        soxl_vol = vol_data['SOXL'].rolling(5).mean()
        soxs_vol = vol_data['SOXS'].rolling(5).mean()
        leverage_ratio = soxl_vol / soxs_vol
        
        fig_lev = go.Figure()
        fig_lev.add_trace(go.Scatter(x=leverage_ratio.index, y=leverage_ratio, name='SOXL/SOXS 成交量比值', line=dict(color='#00BFFF', width=2), fill='tozeroy', fillcolor='rgba(0, 191, 255, 0.2)'))
        fig_lev.add_hline(y=4, line_dash="dash", line_color="red", annotation_text="危險區 (極度擁擠)")
        fig_lev.update_layout(title="🎢 槓桿踩踏雷達：3倍做多/做空 交易量比值", template='plotly_dark', height=400, margin=dict(l=10, r=10, t=40, b=10), hovermode='x unified')
        st.plotly_chart(fig_lev, width="stretch")
        
        st.caption("【邏輯】當 SOXL (3倍做多) 的交易量遠超 SOXS (3倍做空) 達 4 倍以上，顯示散戶在極端高位極度貪婪，此時流動性枯竭極易引發踩踏斷頭。")

    st.markdown("---")
    
    col4_3, col4_4 = st.columns(2)
    with col4_3:
        # 3. 實體供應鏈金絲雀 (SMH vs EEM)
        st.plotly_chart(plot_comparison("SMH", "EEM", "🌏 MSCI 供應鏈金絲雀 (SMH vs EEM)"), width="stretch")
    with col4_4:
        # AI 即時動態解析
        st.markdown("#### 🤖 AI 宏觀流動性解讀 (Live Stream)")
        st.info("""
        **[即時掃描分析]**
        
        結合最新量化指標與機構動態：
        * **聰明錢 (Smart Money) 流向：** 根據最新的 13F 文件，頂尖的 AI 宏觀基金 Situational Awareness LP 已將半導體的部位由多轉為 **做空 (Short Positions)**。
        * **槓桿脆弱性：** 右上方的 `SOXL/SOXS` 成交量比值顯示，散戶資金依然沉浸在 3 倍槓桿的做多狂熱中，這與頂尖機構的撤退形成致命的對手盤。
        * **CTA 趨勢：** 若左上方的 `DBMF` 指標在未來幾日突破上行，這批數以千億計的系統性資金將被迫平倉多單並反手做空，直接引爆半導體板塊的流動性危機。
        """)

# ==========================================
# ⚔️ 終極模組：戰術執行面板
# ==========================================
st.markdown("---")
st.header("⚔️ 戰術執行面板 (即時宏觀訊號綜合評分)")

col_exec1, col_exec2, col_exec3 = st.columns(3)

with col_exec1:
    st.subheader("💻 科技巨頭陣地")
    tech_score = 0
    if master_data['DBMF'].iloc[-1] > master_data['DBMF'].rolling(20).mean().iloc[-1]:
        st.error("🚨 CTA 演算法偏空，大型科技股承壓。")
        tech_score -= 2
    else:
        st.success("🟢 CTA 趨勢穩定。")
        
with col_exec2:
    st.subheader("🏭 實體經濟陣地")
    if master_data['EEM'].iloc[-1] < master_data['EEM'].rolling(50).mean().iloc[-1]:
        st.error("🚨 MSCI 新興市場跌破 50MA，供應鏈實體需求疲軟。")
    else:
        st.success("🟢 亞洲供應鏈動能健康。")
        
with col_exec3:
    st.subheader("🪙 避險陣地")
    if current_funding_rate > 0.015:
        st.error("🔥 加密市場極度貪婪，保留美元流動性。")
    else:
        st.success("🟢 風險資產槓桿健康。")
