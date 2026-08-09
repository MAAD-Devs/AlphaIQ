"""
Page 2: Quantitative Analytics & Tail-Risk Diagnostics.
"""

import os
import sys

import numpy as np
import pandas as pd
import streamlit as st

from portfolio_optimizer.analytics.factor_models import MarcenkoPasturDenoiser
from portfolio_optimizer.analytics.risk_metrics import (
    SharpeRatio,
    SortinoRatio,
    compute_all_risk_metrics,
)
from portfolio_optimizer.analytics.tail_risk import (
    CalmarRatio,
    ConditionalVaR,
    MaximumDrawdown,
    UlcerIndex,
    ValueAtRisk,
)
from utils.state_management import (
    fetch_and_cache_market_data,
    init_session_state,
    inject_custom_css,
    require_auth,
    render_sidebar,
)

# Ensure project root directory is in sys.path
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)


@st.cache_data(show_spinner="Computing portfolio risk metrics...")
def compute_portfolio_risk_metrics(port_series, rf_rate):
    sharpe = SharpeRatio(port_series, risk_free_rate=rf_rate)
    sortino = SortinoRatio(port_series, risk_free_rate=rf_rate)
    max_dd = MaximumDrawdown(port_series)
    var_95 = ValueAtRisk(port_series, confidence_level=0.95)
    cvar_95 = ConditionalVaR(port_series, confidence_level=0.95)
    return {
        "sharpe": sharpe,
        "sortino": sortino,
        "max_dd": max_dd,
        "var_95": var_95,
        "cvar_95": cvar_95,
    }

def compute_asset_metrics(
    returns_df,
    portfolio_tickers,
    asset_classes,
    weights,
    benchmark_series,
    rf_rate,
):
    metrics_list = []

    for ticker in portfolio_tickers:
        s = returns_df[ticker]

        stats = compute_all_risk_metrics(
            s,
            benchmark_returns=benchmark_series,
            risk_free_rate=rf_rate,
        )

        stats["Ticker"] = ticker
        stats["Asset Class"] = asset_classes.get(ticker, "Unknown")
        stats["Portfolio Weight (%)"] = weights.get(ticker, 0.0) * 100

        metrics_list.append(stats)

    return pd.DataFrame(metrics_list)

@st.cache_data(show_spinner="Computing tail risk metrics...")
def compute_tail_risk_metrics(port_series):
    var_99 = ValueAtRisk(port_series, 0.99)
    cvar_99 = ConditionalVaR(port_series, 0.99)
    calmar = CalmarRatio(port_series)
    ulcer = UlcerIndex(port_series)
    return {
        "var_99": var_99,
        "cvar_99": cvar_99,
        "calmar": calmar,
        "ulcer": ulcer,
    }

@st.cache_data(show_spinner="Computing correlation matrix...")
def compute_correlation_matrix(returns_df):
    return returns_df.corr()

@st.cache_data(show_spinner="Computing denoised covariance...")
def compute_denoised_covariance(returns_df, portfolio_tickers):
    q_ratio = len(returns_df) / len(portfolio_tickers)
    denoiser = MarcenkoPasturDenoiser()
    denoised_cov = denoiser.denoise_covariance(returns_df.cov().values, q_ratio)
    return pd.DataFrame(
        denoised_cov, index=portfolio_tickers, columns=portfolio_tickers
    )

@st.cache_data(show_spinner="Computing drawdown series...")
def compute_drawdown_series(port_series):
    cum_ret = (1 + port_series).cumprod()
    peak = cum_ret.cummax()
    drawdown = (cum_ret - peak) / peak
    return drawdown

st.set_page_config(
    page_title="Analytics - Risk Diagnostics", page_icon="📊", layout="wide"
)
inject_custom_css()
init_session_state()
require_auth()
render_sidebar()


st.markdown(
    '<div class="gradient-header">Quantitative Risk & Diagnostics</div>',
    unsafe_allow_html=True,
)
st.markdown(
    '<div class="gradient-subtext">Deep-dive performance ratios, tail-risk metrics, correlation denoising, and drawdown analytics.</div>',
    unsafe_allow_html=True,
)

portfolio = st.session_state.portfolio
returns_df = st.session_state.returns_df
benchmark_series = st.session_state.benchmark_series
rf_rate = st.session_state.risk_free_rate

if returns_df.empty:
    st.warning("No market data available. Downloading latest market data...")
    fetch_and_cache_market_data()
    returns_df = st.session_state.returns_df

# Filter returns to portfolio tickers
portfolio_tickers = [col for col in portfolio.tickers if col in returns_df.columns]
if not portfolio_tickers:
    st.error("No valid ticker returns found in market data.")
    st.stop()

returns_df = returns_df[portfolio_tickers]
weights_arr = np.array([portfolio.weights.get(t, 0.0) for t in portfolio_tickers])
if np.sum(weights_arr) > 0:
    weights_arr /= np.sum(weights_arr)

# Compute portfolio daily return series
portfolio_daily_returns = returns_df.values @ weights_arr
port_series = pd.Series(
    portfolio_daily_returns, index=returns_df.index, name=portfolio.name
)

# --- Top  Performance Ratios ---
st.subheader("Executive Risk & Return Metrics")

col1, col2, col3, col4, col5 = st.columns(5)

risk_metrics = compute_portfolio_risk_metrics(port_series, rf_rate)

with col1:
    st.metric("Annualized Return", f"{port_series.mean() * 252 * 100:.2f}%")
with col2:
    st.metric("Annualized Volatility", f"{port_series.std() * np.sqrt(252) * 100:.2f}%")
with col3:
    st.metric("Sharpe Ratio", f"{risk_metrics['sharpe']:.2f}")
with col4:
    st.metric("Sortino Ratio", f"{risk_metrics['sortino']:.2f}")
with col5:
    st.metric("Max Drawdown", f"{risk_metrics['max_dd'] * 100:.2f}%")

st.markdown("---")

# --- Tab Layout ---
tab_breakdown, tab_tailrisk, tab_correlation, tab_denoise = st.tabs(
    [
        "Asset-Level Breakdown",
        "Tail Risk & Drawdowns",
        "Asset Correlation Matrix",
        "Random Matrix Denoising",
    ]
)

with tab_breakdown:
    st.subheader("Per-Asset Quantitative Diagnostics")

    # Extract asset classes and weights from portfolio
    asset_classes = {asset.ticker: asset.asset_class.value for asset in portfolio.asset_values.keys()}
    weights = portfolio.weights

    df_metrics = compute_asset_metrics(returns_df, portfolio_tickers, asset_classes, weights, benchmark_series, rf_rate)

    # Reorder columns
    cols_order = [
        "Ticker",
        "Asset Class",
        "Portfolio Weight (%)",
        "Annualized Return",
        "Annualized Volatility",
        "Sharpe Ratio",
        "Sortino Ratio",
        "Max Drawdown",
        "VaR 95%",
        "CVaR 95%",
    ]
    cols_present = [c for c in cols_order if c in df_metrics.columns]
    df_metrics = df_metrics[cols_present]

    st.dataframe(
        df_metrics.style.format(
            {
                "Portfolio Weight (%)": "{:.2f}%",
                "Annualized Return": "{:.2f}%",
                "Annualized Volatility": "{:.2f}%",
                "Sharpe Ratio": "{:.2f}",
                "Sortino Ratio": "{:.2f}",
                "Max Drawdown": "{:.2f}%",
                "VaR 95%": "{:.2f}%",
                "CVaR 95%": "{:.2f}%",
            }
        ),
        width="stretch",
    )

with tab_tailrisk:
    st.subheader("Tail Risk & Drawdown Profile")

    tail_metrics = compute_tail_risk_metrics(port_series)

    c_t1, c_t2, c_t3, c_t4 = st.columns(4)
    with c_t1:
        st.metric("Value at Risk (99%)", f"{tail_metrics['var_99'] * 100:.2f}%")
    with c_t2:
        st.metric(
            "Conditional VaR (99%)", f"{tail_metrics['cvar_99'] * 100:.2f}%"
        )
    with c_t3:
        st.metric("Calmar Ratio", f"{tail_metrics['calmar']:.2f}")
    with c_t4:
        st.metric("Ulcer Index", f"{tail_metrics['ulcer']:.2f}")

    st.markdown("### Cumulative Drawdown Underwater Chart")
    drawdown = compute_drawdown_series(port_series)

    try:
        import plotly.express as px

        fig_dd = px.area(
            drawdown,
            x=drawdown.index,
            y=drawdown.values,
            title="Portfolio Underwater Drawdown (%)",
            labels={"value": "Drawdown", "index": "Date"},
        )
        fig_dd.update_traces(fillcolor="rgba(239, 68, 68, 0.3)", line_color="#ef4444")
        fig_dd.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig_dd, width="stretch")
    except ImportError:
        st.area_chart(drawdown)

with tab_correlation:
    st.subheader("Asset Correlation Matrix")

    corr_matrix = compute_correlation_matrix(returns_df)
    try:
        import plotly.express as px

        fig_corr = px.imshow(
            corr_matrix,
            text_auto=".2f",
            color_continuous_scale="RdBu_r",
            zmin=-1,
            zmax=1,
            title="Historical Return Correlation Heatmap",
        )
        fig_corr.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig_corr, width="stretch")
    except ImportError:
        st.dataframe(
            corr_matrix.style.background_gradient(cmap="Blues"), width="stretch"
        )

with tab_denoise:
    st.subheader("Marcenko-Pastur Random Matrix Noise Denoising")
    st.write(
        "Filters out random sample noise from empirical covariance matrices using Random Matrix Theory (RMT)."
    )

    df_denoised_cov = compute_denoised_covariance(returns_df, portfolio_tickers)
    st.write("**Denoised Covariance Matrix (Annualized)**:")
    st.dataframe((df_denoised_cov * 252).style.format("{:.4f}"), width="stretch")

st.markdown("---")
st.markdown(
    '<div class="fred-disclaimer">Notice: This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis.</div>',
    unsafe_allow_html=True,
)
