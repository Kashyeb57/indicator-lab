"""Visual dashboard for indicator-lab.

Run:  .venv\\Scripts\\streamlit run app.py
"""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from lab import backtest, data, metrics, walkforward
from lab.indicators import REGISTRY

st.set_page_config(page_title="Indicator Lab", layout="wide")
st.title("Indicator Lab")
st.caption("Signals on a bar's close fill at the next bar's open · fees + slippage included · research only, not financial advice")

# ---------------- sidebar ----------------
with st.sidebar:
    st.header("Setup")
    name = st.selectbox("Indicator", list(REGISTRY))
    ind = REGISTRY[name]
    symbol = st.text_input("Symbol (Yahoo format)", "SPY", help="e.g. SPY, AAPL, NVDA, BTC-USD, EURUSD=X, ^GSPC").strip().upper()
    interval = st.selectbox("Timeframe", ["1d", "1wk", "1h", "30m", "15m", "5m"],
                            help="Yahoo keeps ~730 days of 1h and ~60 days of 15m/5m history")
    intraday = interval not in ("1d", "1wk")
    default_start = pd.Timestamp.today() - pd.Timedelta(days=700 if interval == "1h" else 55) if intraday else pd.Timestamp("2010-01-01")
    start = st.date_input("Start", default_start.date())
    mode = st.radio("Mode", ["Backtest", "Optimize (in-sample)", "Walk-forward (out-of-sample)"])

    st.header("Parameters")
    params = {}
    for k, v in ind.DEFAULTS.items():
        if isinstance(v, bool):
            params[k] = st.checkbox(k, v)
        elif isinstance(v, int):
            params[k] = int(st.number_input(k, value=v, step=1))
        elif isinstance(v, float):
            params[k] = float(st.number_input(k, value=v))
        else:
            params[k] = st.text_input(k, str(v))

    st.header("Costs")
    fee = st.number_input("Fee (bps per side)", 0.0, 100.0, 1.0, 0.5)
    slip = st.number_input("Slippage (bps per side)", 0.0, 100.0, 2.0, 0.5)
    if mode.startswith("Walk"):
        train = int(st.number_input("Train bars", 50, 5000, 756, 50))
        test = int(st.number_input("Test bars", 20, 2000, 252, 20))
    st.caption("Results update automatically when you change anything.")


@st.cache_data(show_spinner="Downloading prices…")
def get_bars(sym, itv, st_):
    return data.load(sym, itv, str(st_), None)


try:
    df = get_bars(symbol, interval, start)
except Exception as e:
    st.error(f"Couldn't load {symbol}: {e}")
    st.stop()

ppy = data.PERIODS_PER_YEAR.get(interval, 252) * (365 / 252 if symbol.endswith("-USD") else 1)
bt = dict(fee_bps=fee, slippage_bps=slip)
st.write(f"**{symbol}** · {interval} · {df.index[0]:%Y-%m-%d} → {df.index[-1]:%Y-%m-%d} · {len(df):,} bars")


def equity_chart(results: dict):
    fig = go.Figure()
    for label, res in results.items():
        fig.add_scatter(x=res.equity.index, y=res.equity / res.equity.iloc[0], name=label, mode="lines")
    fig.update_layout(height=380, yaxis_title="Growth of $1", margin=dict(t=30, b=10), legend=dict(orientation="h"))
    return fig


def drawdown_chart(res):
    dd = 100 * (res.equity / res.equity.cummax() - 1)
    fig = go.Figure(go.Scatter(x=dd.index, y=dd, fill="tozeroy", line=dict(color="#d62728"), name="drawdown"))
    fig.update_layout(height=200, yaxis_title="Drawdown %", margin=dict(t=10, b=10))
    return fig


def price_chart(df, lines, res):
    fig = make_subplots(rows=1, cols=1)
    fig.add_candlestick(x=df.index, open=df.open, high=df.high, low=df.low, close=df.close, name=symbol)
    for c in lines.columns:
        fig.add_scatter(x=lines.index, y=lines[c], name=c, mode="lines", line=dict(width=1.3))
    t = res.trades
    if len(t):
        longs = t[t.side == "long"]
        fig.add_scatter(x=longs.entry_time, y=longs.entry_price, mode="markers", name="buy",
                        marker=dict(symbol="triangle-up", size=10, color="#2ca02c"))
        fig.add_scatter(x=t.exit_time, y=t.exit_price, mode="markers", name="exit",
                        marker=dict(symbol="triangle-down", size=10, color="#d62728"))
    fig.update_layout(height=480, xaxis_rangeslider_visible=False, margin=dict(t=30, b=10), legend=dict(orientation="h"))
    return fig


def show_scorecard(results):
    table = metrics.compare(results, ppy)
    first = next(iter(results))
    s = table[first]
    c = st.columns(6)
    c[0].metric("Total return", f"{s['total_return_%']:.1f}%")
    c[1].metric("CAGR", f"{s['cagr_%']:.1f}%")
    c[2].metric("Sharpe", f"{s['sharpe']:.2f}")
    c[3].metric("Max drawdown", f"{s['max_drawdown_%']:.1f}%")
    c[4].metric("Win rate", f"{s['win_rate_%']:.0f}%")
    c[5].metric("Trades", f"{int(s['trades'])}")
    st.dataframe(table, use_container_width=True)


if mode == "Backtest":
    sig = ind.signal(df, **params)
    res = backtest.run(df, sig, params=params, **bt)
    bh = backtest.buy_and_hold(df, **bt)
    show_scorecard({name: res, "buy_and_hold": bh})
    tab1, tab2, tab3 = st.tabs(["Equity", "Price + signals", "Trades"])
    with tab1:
        st.plotly_chart(equity_chart({name: res, "buy_and_hold": bh}), use_container_width=True)
        st.plotly_chart(drawdown_chart(res), use_container_width=True)
    with tab2:
        st.plotly_chart(price_chart(df, ind.compute(df, **params), res), use_container_width=True)
    with tab3:
        st.dataframe(res.trades.assign(**{"return": res.trades["return"] * 100}).rename(columns={"return": "return_%"}),
                     use_container_width=True)

elif mode.startswith("Optimize"):
    st.warning("In-sample results are optimistic — the best combo was picked by looking at this same data. Confirm with walk-forward.")
    with st.spinner("Trying every parameter combination…"):
        table = walkforward.grid_search(df, ind, periods_per_year=ppy, **bt)
    st.dataframe(table.round(3), use_container_width=True)

else:
    with st.spinner("Walk-forward running…"):
        try:
            res, windows = walkforward.walk_forward(df, ind, train, test, periods_per_year=ppy, **bt)
        except ValueError as e:
            st.error(str(e)); st.stop()
    bh = backtest.buy_and_hold(df.loc[res.returns.index], **bt)
    st.info("Every number here comes from data the optimiser never saw — this is the honest result.")
    show_scorecard({name + "_walkforward": res, "buy_and_hold": bh})
    st.plotly_chart(equity_chart({name + "_walkforward": res, "buy_and_hold": bh}), use_container_width=True)
    st.subheader("Parameters chosen in each window")
    st.dataframe(windows.round(3), use_container_width=True)
