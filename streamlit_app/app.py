import os
from datetime import datetime, timezone

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import psycopg2
import streamlit as st
from plotly.subplots import make_subplots

# Timezone used to display timestamps. Data is stored in UTC; this only affects
# what the dashboard shows. Override with the DASHBOARD_TZ env var (IANA name).
LOCAL_TZ = os.getenv("DASHBOARD_TZ", "Europe/Riga")
LOCAL_TZ_LABEL = LOCAL_TZ.split("/")[-1].replace("_", " ")


def to_local(series):
    """Convert a UTC (or UTC-assumed) datetime series to local wall-clock time.

    Returns tz-naive local timestamps so Plotly axes, strftime, and Streamlit
    column formatters all render the local time directly.
    """
    parsed = pd.to_datetime(series, utc=True, errors="coerce")
    return parsed.dt.tz_convert(LOCAL_TZ).dt.tz_localize(None)


st.set_page_config(
    page_title="Crypto Price Dashboard",
    page_icon="📈",
    layout="wide",
)


# ---------------------------------------------------------------------------
# Themes
# ---------------------------------------------------------------------------
# Each theme is a set of design tokens. The active theme drives both the
# injected CSS (via CSS variables) and the Plotly chart styling, so switching
# theme restyles the entire page on rerun.
THEMES = {
    "Midnight Neon": {
        "bg": "#0b1020",
        "bg2": "#0f1730",
        "surface": "rgba(22, 30, 56, 0.7)",
        "surface_solid": "#161e38",
        "border": "rgba(120, 140, 200, 0.18)",
        "text": "#e6e9f0",
        "muted": "#8b94b3",
        "accent": "#22d3ee",
        "accent2": "#a855f7",
        "up": "#16c784",
        "down": "#ea3943",
        "success": "#34d399",
        "danger": "#fb7185",
        "warning": "#fbbf24",
        "grid": "rgba(120, 140, 200, 0.12)",
        "palette": ["#22d3ee", "#a855f7", "#34d399", "#fbbf24", "#fb7185",
                    "#60a5fa", "#f472b6"],
        "shadow": "0 8px 30px rgba(0, 0, 0, 0.45)",
        "title_grad": "linear-gradient(90deg, #22d3ee 0%, #a855f7 100%)",
    },
    "Graphite Minimal": {
        "bg": "#15171c",
        "bg2": "#1b1e25",
        "surface": "rgba(38, 42, 51, 0.65)",
        "surface_solid": "#23272f",
        "border": "rgba(160, 168, 184, 0.16)",
        "text": "#e7e9ee",
        "muted": "#9aa1ad",
        "accent": "#7dd3fc",
        "accent2": "#94a3b8",
        "up": "#34d399",
        "down": "#f87171",
        "success": "#86efac",
        "danger": "#fca5a5",
        "warning": "#fcd34d",
        "grid": "rgba(160, 168, 184, 0.10)",
        "palette": ["#7dd3fc", "#cbd5e1", "#86efac", "#fcd34d", "#fca5a5",
                    "#a5b4fc", "#f0abfc"],
        "shadow": "0 8px 28px rgba(0, 0, 0, 0.4)",
        "title_grad": "linear-gradient(90deg, #cbd5e1 0%, #7dd3fc 100%)",
    },
    "Daylight Glass": {
        "bg": "#eef2f9",
        "bg2": "#e3e9f4",
        "surface": "rgba(255, 255, 255, 0.75)",
        "surface_solid": "#ffffff",
        "border": "rgba(30, 50, 90, 0.10)",
        "text": "#1e293b",
        "muted": "#64748b",
        "accent": "#2563eb",
        "accent2": "#7c3aed",
        "up": "#16a34a",
        "down": "#dc2626",
        "success": "#16a34a",
        "danger": "#dc2626",
        "warning": "#d97706",
        "grid": "rgba(30, 50, 90, 0.08)",
        "palette": ["#2563eb", "#7c3aed", "#16a34a", "#d97706", "#dc2626",
                    "#0891b2", "#db2777"],
        "shadow": "0 10px 30px rgba(30, 50, 90, 0.12)",
        "title_grad": "linear-gradient(90deg, #2563eb 0%, #7c3aed 100%)",
    },
}


def inject_css(theme: dict) -> None:
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        :root {{
            --bg: {theme["bg"]};
            --bg2: {theme["bg2"]};
            --surface: {theme["surface"]};
            --surface-solid: {theme["surface_solid"]};
            --border: {theme["border"]};
            --text: {theme["text"]};
            --muted: {theme["muted"]};
            --accent: {theme["accent"]};
            --accent2: {theme["accent2"]};
            --up: {theme["up"]};
            --down: {theme["down"]};
            --success: {theme["success"]};
            --danger: {theme["danger"]};
            --warning: {theme["warning"]};
            --shadow: {theme["shadow"]};
        }}

        /* Base */
        .stApp {{
            background: radial-gradient(1200px 600px at 15% -10%, var(--bg2) 0%, var(--bg) 55%) fixed;
            color: var(--text);
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }}
        .block-container {{
            padding-top: 2.2rem;
            padding-bottom: 3rem;
            max-width: 1360px;
        }}

        /* Hide default Streamlit chrome */
        #MainMenu {{ visibility: hidden; }}
        footer {{ visibility: hidden; }}
        header[data-testid="stHeader"] {{ background: transparent; }}
        div[data-testid="stToolbar"] {{
            display: flex !important;
            visibility: visible !important;
            opacity: 1 !important;
            pointer-events: auto !important;
            z-index: 99999 !important;
        }}
        div[data-testid="stDecoration"] {{ display: none; }}

        /* Keep sidebar open/close controls available after the sidebar is collapsed. */
        button[data-testid="stSidebarCollapseButton"],
        button[data-testid="stSidebarExpandButton"],
        div[data-testid="stSidebarCollapsedControl"],
        div[data-testid="stSidebarCollapsedControl"] button,
        [data-testid="collapsedControl"],
        [data-testid="collapsedControl"] button {{
            display: flex !important;
            visibility: visible !important;
            opacity: 1 !important;
            pointer-events: auto !important;
            z-index: 100000 !important;
            color: var(--text) !important;
        }}
        div[data-testid="stSidebarCollapsedControl"],
        [data-testid="collapsedControl"] {{
            position: fixed !important;
            top: 0.85rem !important;
            left: 0.85rem !important;
        }}
        button[data-testid="stSidebarCollapseButton"]:hover,
        button[data-testid="stSidebarExpandButton"]:hover,
        div[data-testid="stSidebarCollapsedControl"] button:hover,
        [data-testid="collapsedControl"] button:hover {{
            color: var(--accent) !important;
        }}

        /* Typography */
        h1, h2, h3, h4 {{ color: var(--text); font-weight: 700; letter-spacing: -0.01em; }}
        p, span, label, div {{ color: var(--text); }}

        /* Hero header */
        .hero-title {{
            font-size: 2.5rem;
            font-weight: 800;
            line-height: 1.1;
            background: {theme["title_grad"]};
            -webkit-background-clip: text;
            background-clip: text;
            -webkit-text-fill-color: transparent;
            margin: 0;
        }}
        .hero-sub {{
            color: var(--muted);
            font-size: 0.98rem;
            font-weight: 500;
            margin-top: 0.35rem;
        }}

        /* KPI cards */
        .kpi-grid {{
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 16px;
            margin: 0.5rem 0 0.4rem 0;
        }}
        .kpi-card {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 18px;
            padding: 18px 20px;
            box-shadow: var(--shadow);
            backdrop-filter: blur(10px);
            -webkit-backdrop-filter: blur(10px);
            transition: transform 0.18s ease, border-color 0.18s ease;
        }}
        .kpi-card:hover {{
            transform: translateY(-3px);
            border-color: var(--accent);
        }}
        .kpi-label {{
            color: var(--muted);
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            display: flex;
            align-items: center;
            gap: 7px;
        }}
        .kpi-value {{
            font-size: 1.7rem;
            font-weight: 800;
            margin-top: 8px;
            line-height: 1.2;
            font-variant-numeric: tabular-nums;
        }}
        .kpi-accent {{ color: var(--accent); }}
        .kpi-success {{ color: var(--success); }}
        .kpi-danger {{ color: var(--danger); }}

        /* Freshness / status pills */
        .pill-row {{ display: flex; gap: 10px; flex-wrap: wrap; margin: 0.6rem 0 0.2rem 0; }}
        .pill {{
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 8px 16px;
            border-radius: 999px;
            font-size: 0.86rem;
            font-weight: 600;
            border: 1px solid var(--border);
        }}
        .pill-dot {{ width: 9px; height: 9px; border-radius: 50%; }}
        .pill-success {{ background: color-mix(in srgb, var(--success) 14%, transparent); color: var(--success); }}
        .pill-success .pill-dot {{ background: var(--success); box-shadow: 0 0 10px var(--success); }}
        .pill-danger {{ background: color-mix(in srgb, var(--danger) 14%, transparent); color: var(--danger); }}
        .pill-danger .pill-dot {{ background: var(--danger); box-shadow: 0 0 10px var(--danger); }}
        .pill-warning {{ background: color-mix(in srgb, var(--warning) 16%, transparent); color: var(--warning); }}
        .pill-warning .pill-dot {{ background: var(--warning); box-shadow: 0 0 10px var(--warning); }}
        .pill-muted {{ background: var(--surface); color: var(--muted); }}
        .pill-muted .pill-dot {{ background: var(--muted); }}

        /* Section headings */
        .section-head {{
            font-size: 1.15rem;
            font-weight: 700;
            margin: 1.7rem 0 0.6rem 0;
            display: flex;
            align-items: center;
            gap: 9px;
        }}
        .section-head::before {{
            content: "";
            width: 4px;
            height: 18px;
            border-radius: 4px;
            background: {theme["title_grad"]};
            display: inline-block;
        }}

        /* Market table */
        .mkt-card {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 18px;
            padding: 6px 8px;
            box-shadow: var(--shadow);
            backdrop-filter: blur(10px);
            -webkit-backdrop-filter: blur(10px);
            overflow-x: auto;
        }}
        .mkt-table {{ width: 100%; border-collapse: collapse; font-size: 0.92rem; }}
        .mkt-table thead th {{
            text-align: right;
            color: var(--muted);
            font-weight: 600;
            font-size: 0.72rem;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            padding: 12px 16px;
            border-bottom: 1px solid var(--border);
            white-space: nowrap;
        }}
        .mkt-table thead th.left {{ text-align: left; }}
        .mkt-table thead th.center {{ text-align: center; }}
        .mkt-table tbody td {{
            padding: 14px 16px;
            border-bottom: 1px solid var(--border);
            text-align: right;
            vertical-align: middle;
            white-space: nowrap;
        }}
        .mkt-table tbody tr:last-child td {{ border-bottom: none; }}
        .mkt-table tbody tr {{ transition: background 0.14s ease; }}
        .mkt-table tbody tr:hover {{ background: var(--surface); }}
        .mkt-rank {{ color: var(--muted); text-align: center; font-weight: 600; }}
        .coin-cell {{ display: flex; align-items: center; gap: 11px; text-align: left; }}
        .coin-avatar {{
            width: 32px; height: 32px; border-radius: 50%;
            display: flex; align-items: center; justify-content: center;
            font-size: 0.6rem; font-weight: 800; color: #fff; flex-shrink: 0;
            letter-spacing: 0.02em;
        }}
        .coin-name {{ font-weight: 700; }}
        .coin-pair {{ color: var(--muted); font-size: 0.74rem; font-weight: 500; }}
        .price-val {{ font-weight: 700; font-variant-numeric: tabular-nums; }}
        .num {{ font-variant-numeric: tabular-nums; }}
        .chg {{ font-weight: 700; font-variant-numeric: tabular-nums; }}
        .chg-up {{ color: var(--up); }}
        .chg-down {{ color: var(--down); }}
        .chg-flat {{ color: var(--muted); }}
        .spark-cell {{ text-align: right; }}

        /* Cards wrapping charts / dataframes */
        div[data-testid="stPlotlyChart"],
        div[data-testid="stDataFrame"] {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 18px;
            padding: 10px;
            box-shadow: var(--shadow);
            backdrop-filter: blur(10px);
            -webkit-backdrop-filter: blur(10px);
        }}

        /* Tabs */
        .stTabs [data-baseweb="tab-list"] {{ gap: 8px; }}
        .stTabs [data-baseweb="tab"] {{
            background: var(--surface-solid);
            border: 1px solid var(--border);
            border-radius: 11px;
            padding: 7px 18px;
            color: var(--muted);
        }}
        .stTabs [aria-selected="true"] {{ color: var(--text); border-color: var(--accent); }}
        .stTabs [data-baseweb="tab-highlight"] {{ background: transparent; }}

        /* Sidebar */
        section[data-testid="stSidebar"] {{
            background: var(--bg2);
            border-right: 1px solid var(--border);
        }}
        section[data-testid="stSidebar"] .block-container {{ padding-top: 1.5rem; }}

        /* Buttons */
        .stButton > button {{
            background: var(--surface-solid);
            color: var(--text);
            border: 1px solid var(--border);
            border-radius: 12px;
            font-weight: 600;
            padding: 0.5rem 1rem;
            transition: all 0.16s ease;
        }}
        .stButton > button:hover {{
            border-color: var(--accent);
            color: var(--accent);
            transform: translateY(-1px);
        }}

        /* Inputs */
        div[data-baseweb="select"] > div {{
            background: var(--surface-solid);
            border-color: var(--border);
            border-radius: 12px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Formatting + small visual helpers
# ---------------------------------------------------------------------------
def base_symbol(symbol: str) -> str:
    for quote in ("USDT", "USDC", "BUSD", "USD"):
        if symbol.endswith(quote):
            return symbol[: -len(quote)]
    return symbol


def fmt_price(value) -> str:
    if value is None or pd.isna(value):
        return "—"
    value = float(value)
    if value >= 1:
        return f"${value:,.2f}"
    if value >= 0.01:
        return f"${value:,.4f}"
    return f"${value:,.6f}"


def fmt_compact(value) -> str:
    if value is None or pd.isna(value):
        return "—"
    value = float(value)
    for unit, div in (("T", 1e12), ("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if abs(value) >= div:
            return f"${value / div:,.2f}{unit}"
    return f"${value:,.0f}"


def fmt_int(value) -> str:
    if value is None or pd.isna(value):
        return "—"
    return f"{int(value):,}"


def spark_svg(values, color: str, width: int = 132, height: int = 38) -> str:
    values = [float(v) for v in values if v is not None and not pd.isna(v)]
    if len(values) < 2:
        return ""
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1.0
    n = len(values)
    pad = 3
    points = []
    for i, v in enumerate(values):
        x = i / (n - 1) * width
        y = height - pad - ((v - lo) / span) * (height - 2 * pad)
        points.append(f"{x:.1f},{y:.1f}")
    line = " ".join(points)
    fill = f"0,{height} {line} {width},{height}"
    return (
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">'
        f'<polygon points="{fill}" fill="{color}" fill-opacity="0.10" stroke="none"/>'
        f'<polyline points="{line}" fill="none" stroke="{color}" stroke-width="1.7" '
        f'stroke-linejoin="round" stroke-linecap="round"/></svg>'
    )


def style_fig(fig, theme: dict, title: str):
    fig.update_layout(
        title=dict(text=title, font=dict(size=16, color=theme["text"])),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color=theme["muted"], size=12),
        colorway=theme["palette"],
        margin=dict(l=10, r=10, t=50, b=10),
        hovermode="x unified",
        legend=dict(
            orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1,
            bgcolor="rgba(0,0,0,0)", font=dict(color=theme["muted"]), title_text="",
        ),
    )
    fig.update_xaxes(showgrid=True, gridcolor=theme["grid"], zeroline=False,
                     linecolor=theme["grid"], title_font=dict(color=theme["muted"]),
                     tickfont=dict(color=theme["muted"]))
    fig.update_yaxes(showgrid=True, gridcolor=theme["grid"], zeroline=False,
                     linecolor=theme["grid"], title_font=dict(color=theme["muted"]),
                     tickfont=dict(color=theme["muted"]))
    return fig


def candlestick_fig(coin_df: pd.DataFrame, theme: dict, label: str):
    coin_df = coin_df.sort_values("open_hour")
    up, down = theme["up"], theme["down"]

    vol_colors = [
        up if (pd.notna(c) and pd.notna(o) and c >= o) else down
        for o, c in zip(coin_df["open_price"], coin_df["close_price"], strict=False)
    ]

    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True,
        vertical_spacing=0.04, row_heights=[0.72, 0.28],
    )

    fig.add_trace(
        go.Candlestick(
            x=coin_df["open_hour"],
            open=coin_df["open_price"], high=coin_df["high_price"],
            low=coin_df["low_price"], close=coin_df["close_price"],
            name=label,
            increasing_line_color=up, decreasing_line_color=down,
            increasing_fillcolor=up, decreasing_fillcolor=down,
            line=dict(width=1),
        ),
        row=1, col=1,
    )

    if "moving_avg_7d" in coin_df and coin_df["moving_avg_7d"].notna().any():
        fig.add_trace(
            go.Scatter(
                x=coin_df["open_hour"], y=coin_df["moving_avg_7d"],
                mode="lines", name="7d MA",
                line=dict(color=theme["accent"], width=1.6),
                opacity=0.9,
            ),
            row=1, col=1,
        )

    fig.add_trace(
        go.Bar(
            x=coin_df["open_hour"], y=coin_df["quote_asset_volume"],
            marker_color=vol_colors, marker_line_width=0,
            name="Volume", opacity=0.55, showlegend=False,
        ),
        row=2, col=1,
    )

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color=theme["muted"], size=12),
        margin=dict(l=10, r=10, t=20, b=10), height=540,
        hovermode="x unified",
        xaxis_rangeslider_visible=False,
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right",
                    x=1, bgcolor="rgba(0,0,0,0)", font=dict(color=theme["muted"])),
        bargap=0.1,
    )
    fig.update_xaxes(showgrid=True, gridcolor=theme["grid"], zeroline=False,
                     linecolor=theme["grid"], tickfont=dict(color=theme["muted"]))
    fig.update_yaxes(showgrid=True, gridcolor=theme["grid"], zeroline=False,
                     linecolor=theme["grid"], tickfont=dict(color=theme["muted"]))
    fig.update_yaxes(title_text="Price (USDT)", row=1, col=1,
                     title_font=dict(color=theme["muted"]))
    fig.update_yaxes(title_text="Volume", row=2, col=1,
                     title_font=dict(color=theme["muted"]))
    return fig


# ---------------------------------------------------------------------------
# Data access (unchanged query logic)
# ---------------------------------------------------------------------------
def get_connection():
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "postgres"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "crypto_prices"),
        user=os.getenv("POSTGRES_USER", "crypto_user"),
        password=os.getenv("POSTGRES_PASSWORD", "crypto_password"),
    )


@st.cache_data(ttl=60)
def load_coin_metrics():
    query = """
        SELECT
            symbol,
            coin_name,
            coingecko_id,
            open_hour,
            open_price,
            high_price,
            low_price,
            close_price,
            pct_change_24h,
            moving_avg_7d,
            volume,
            quote_asset_volume,
            number_of_trades,
            volume_rank,
            candle_count,
            coingecko_market_cap_rank,
            circulating_supply,
            total_supply,
            max_supply,
            ath,
            coingecko_last_updated,
            computed_market_cap,
            computed_market_cap_rank
        FROM public_marts.mart_coin_metrics
        ORDER BY open_hour DESC, symbol;
    """

    with get_connection() as conn:
        return pd.read_sql(query, conn)


@st.cache_data(ttl=60)
def load_anomalies():
    query = """
        SELECT
            symbol,
            open_hour,
            close_price,
            volume,
            avg_volume_7d,
            moving_avg_7d,
            pct_change_24h,
            is_volume_spike
        FROM public_marts.mart_anomalies
        ORDER BY open_hour DESC, symbol;
    """

    with get_connection() as conn:
        return pd.read_sql(query, conn)


@st.cache_data(ttl=60)
def load_pipeline_runs():
    query = """
        SELECT
            pipeline_name,
            run_status,
            started_at,
            finished_at,
            duration_seconds,
            rows_inserted,
            rows_skipped,
            api_response_ms,
            error_message
        FROM public.pipeline_run_log
        ORDER BY started_at DESC
        LIMIT 20;
    """

    with get_connection() as conn:
        return pd.read_sql(query, conn)


@st.cache_data(ttl=60)
def load_alerts():
    query = """
        SELECT
            rule_name,
            symbol,
            event_time,
            severity,
            message,
            metric_value,
            threshold_value,
            source_model,
            sent_to_webhook,
            created_at
        FROM public.alert_log
        ORDER BY created_at DESC
        LIMIT 50;
    """

    with get_connection() as conn:
        return pd.read_sql(query, conn)


# ---------------------------------------------------------------------------
# Theme selection + CSS injection
# ---------------------------------------------------------------------------
if "theme_name" not in st.session_state:
    st.session_state["theme_name"] = "Midnight Neon"

theme = THEMES[st.session_state["theme_name"]]
inject_css(theme)


# ---------------------------------------------------------------------------
# Header (title + theme picker + refresh)
# ---------------------------------------------------------------------------
head_left, head_right = st.columns([3, 1.25])

with head_left:
    st.markdown(
        """
        <div>
            <p class="hero-title">Crypto Price Dashboard</p>
            <p class="hero-sub">Live Binance OHLCV markets &middot; hourly transforms &middot; anomaly detection</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

with head_right:
    picker_col, refresh_col = st.columns([2, 1])
    with picker_col:
        selected_theme = st.selectbox(
            "Theme",
            options=list(THEMES.keys()),
            index=list(THEMES.keys()).index(st.session_state["theme_name"]),
            label_visibility="collapsed",
        )
        if selected_theme != st.session_state["theme_name"]:
            st.session_state["theme_name"] = selected_theme
            st.rerun()
    with refresh_col:
        if st.button("↻ Refresh", use_container_width=True):
            st.cache_data.clear()
            st.rerun()


# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------
metrics_df = load_coin_metrics()
anomalies_df = load_anomalies()
runs_df = load_pipeline_runs()
alerts_df = load_alerts()

if metrics_df.empty:
    st.warning("No mart data available yet. Run the Airflow pipeline first.")
    st.stop()

# UTC-aware copies for correct elapsed-time math (kept independent of display tz).
runs_finished_utc = pd.to_datetime(runs_df["finished_at"], utc=True, errors="coerce")
runs_started_utc = pd.to_datetime(runs_df["started_at"], utc=True, errors="coerce")

# Display columns converted to local wall-clock time.
metrics_df["open_hour"] = to_local(metrics_df["open_hour"])
anomalies_df["open_hour"] = to_local(anomalies_df["open_hour"])
runs_df["started_at"] = to_local(runs_df["started_at"])
runs_df["finished_at"] = to_local(runs_df["finished_at"])
alerts_df["event_time"] = to_local(alerts_df["event_time"])
alerts_df["created_at"] = to_local(alerts_df["created_at"])

latest_success = runs_df[runs_df["run_status"] == "success"].head(1)
latest_run = runs_df.head(1)

latest_candle_time = metrics_df["open_hour"].max()
coin_count = metrics_df["symbol"].nunique()
latest_per_coin = metrics_df.sort_values("open_hour").groupby("symbol", as_index=False).tail(1)
total_market_cap = latest_per_coin["computed_market_cap"].sum()

# Rolling 24h aggregates (per coin + global)
window_24h = latest_candle_time - pd.Timedelta(hours=23)
last24_df = metrics_df[metrics_df["open_hour"] >= window_24h]
agg_24h = (
    last24_df.groupby("symbol")
    .agg(vol24=("quote_asset_volume", "sum"), trades24=("number_of_trades", "sum"))
    .reset_index()
)

total_vol_24h = agg_24h["vol24"].sum()
total_trades_24h = agg_24h["trades24"].sum()
anomaly_count = len(anomalies_df)

if not latest_success.empty:
    success_idx = latest_success.index[0]
    latest_success_time_utc = runs_finished_utc.loc[success_idx]
    if pd.isna(latest_success_time_utc):
        latest_success_time_utc = runs_started_utc.loc[success_idx]
    now_utc = datetime.now(timezone.utc)
    freshness_minutes = (now_utc - latest_success_time_utc.to_pydatetime()).total_seconds() / 60
else:
    freshness_minutes = None


# ---------------------------------------------------------------------------
# Global stats bar (KPI cards)
# ---------------------------------------------------------------------------
st.markdown(
    f"""
    <div class="kpi-grid">
        <div class="kpi-card">
            <div class="kpi-label">🪙 Tracked Coins</div>
            <div class="kpi-value kpi-accent">{coin_count}</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">💵 Market Cap</div>
            <div class="kpi-value">{fmt_compact(total_market_cap)}</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">🔁 24h Trades</div>
            <div class="kpi-value">{fmt_int(total_trades_24h)}</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">🚨 Volume Spikes</div>
            <div class="kpi-value {'kpi-danger' if anomaly_count else 'kpi-success'}">{anomaly_count}</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Status pills (freshness + last run)
# ---------------------------------------------------------------------------
last_status = latest_run.iloc[0]["run_status"] if not latest_run.empty else "unknown"
status_pill_cls = {"success": "pill-success", "failed": "pill-danger"}.get(last_status, "pill-muted")

if freshness_minutes is None:
    fresh_html = ('<div class="pill pill-warning"><span class="pill-dot"></span>'
                  "No successful pipeline run found</div>")
elif freshness_minutes > 30:
    fresh_html = ('<div class="pill pill-danger"><span class="pill-dot"></span>'
                  f"Data may be stale &middot; {freshness_minutes:.0f} min since last success</div>")
else:
    fresh_html = ('<div class="pill pill-success"><span class="pill-dot"></span>'
                  f"Data is fresh &middot; updated {freshness_minutes:.0f} min ago</div>")

st.markdown(
    f"""
    <div class="pill-row">
        {fresh_html}
        <div class="pill {status_pill_cls}"><span class="pill-dot"></span>Last run: {last_status}</div>
        <div class="pill pill-muted"><span class="pill-dot"></span>Latest candle: {latest_candle_time.strftime("%Y-%m-%d %H:%M")} ({LOCAL_TZ_LABEL})</div>
    </div>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Sidebar filters
# ---------------------------------------------------------------------------
st.sidebar.header("Filters")

available_symbols = sorted(metrics_df["symbol"].unique())
selected_symbols = st.sidebar.multiselect(
    "Coins", options=available_symbols, default=available_symbols,
)

time_window = st.sidebar.selectbox(
    "Time Window",
    options=["Last 24 Hours", "Last 7 Days", "Last 30 Days", "All"],
    index=1,
)

if not selected_symbols:
    st.warning("Select at least one coin from the sidebar.")
    st.stop()

if time_window != "All":
    hours = {"Last 24 Hours": 24, "Last 7 Days": 24 * 7, "Last 30 Days": 24 * 30}[time_window]
    cutoff = latest_candle_time - pd.Timedelta(hours=hours)
    windowed_df = metrics_df[metrics_df["open_hour"] >= cutoff]
else:
    windowed_df = metrics_df


# ---------------------------------------------------------------------------
# Market overview table (CoinMarketCap-style)
# ---------------------------------------------------------------------------
st.markdown('<div class="section-head">Market Overview</div>', unsafe_allow_html=True)

spark_series = (
    metrics_df.sort_values("open_hour")
    .groupby("symbol")["close_price"]
    .apply(lambda s: s.tail(48).tolist())
)

summary = latest_per_coin.merge(agg_24h, on="symbol", how="left")
summary = summary[summary["symbol"].isin(selected_symbols)].copy()
summary["spark"] = summary["symbol"].map(spark_series)
summary = summary.sort_values("computed_market_cap", ascending=False).reset_index(drop=True)

palette = theme["palette"]
rows_html = ""
for rank, row in summary.iterrows():
    sym = row["symbol"]
    base = base_symbol(sym)
    avatar_color = palette[rank % len(palette)]
    chg = row["pct_change_24h"]

    if pd.isna(chg):
        chg_cls, arrow, chg_txt = "chg-flat", "", "—"
    elif chg >= 0:
        chg_cls, arrow, chg_txt = "chg-up", "▲", f"{chg:.2f}%"
    else:
        chg_cls, arrow, chg_txt = "chg-down", "▼", f"{abs(chg):.2f}%"

    spark_vals = row["spark"] if isinstance(row["spark"], list) else []
    if len(spark_vals) >= 2:
        spark_color = theme["up"] if spark_vals[-1] >= spark_vals[0] else theme["down"]
    else:
        spark_color = theme["muted"]
    spark = spark_svg(spark_vals, spark_color)

    rows_html += f"""
        <tr>
            <td class="mkt-rank">{fmt_int(row["computed_market_cap_rank"])}</td>
            <td>
                <div class="coin-cell">
                    <div class="coin-avatar" style="background:{avatar_color};">{base[:4]}</div>
                    <div>
                        <div class="coin-name">{base}</div>
                        <div class="coin-pair">{sym}</div>
                    </div>
                </div>
            </td>
            <td class="price-val">{fmt_price(row["close_price"])}</td>
            <td class="chg {chg_cls}">{arrow} {chg_txt}</td>
            <td class="num">{fmt_compact(row["computed_market_cap"])}</td>
            <td class="num">{fmt_compact(row["vol24"])}</td>
            <td class="num">{fmt_int(row["trades24"])}</td>
            <td class="spark-cell">{spark}</td>
        </tr>
    """

table_html = f"""
    <div class="mkt-card">
        <table class="mkt-table">
            <thead>
                <tr>
                    <th class="center">#</th>
                    <th class="left">Coin</th>
                    <th>Price</th>
                    <th>24h %</th>
                    <th>Market Cap</th>
                    <th>24h Volume</th>
                    <th>24h Trades</th>
                    <th>Last 48h</th>
                </tr>
            </thead>
            <tbody>{rows_html}</tbody>
        </table>
    </div>
"""
# Collapse indentation so Streamlit's markdown parser does not treat the
# HTML as an indented code block (which would render the tags as literal text).
table_html = "".join(line.strip() for line in table_html.splitlines())
st.markdown(table_html, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Coin detail: candlestick + indexed comparison
# ---------------------------------------------------------------------------
st.markdown('<div class="section-head">Coin Detail</div>', unsafe_allow_html=True)

detail_options = list(summary["symbol"])
detail_symbol = st.selectbox(
    "Inspect coin",
    options=detail_options,
    format_func=lambda s: f"{base_symbol(s)} · {s}",
    label_visibility="collapsed",
)

tab_candle, tab_compare = st.tabs(["📊 Candlestick", "📈 Compare (Indexed)"])

with tab_candle:
    coin_df = windowed_df[windowed_df["symbol"] == detail_symbol]
    if coin_df.empty or len(coin_df) < 2:
        st.info("Not enough data in this time window to draw a candlestick chart.")
    else:
        st.plotly_chart(
            candlestick_fig(coin_df, theme, base_symbol(detail_symbol)),
            use_container_width=True,
        )

with tab_compare:
    compare_df = windowed_df[windowed_df["symbol"].isin(selected_symbols)].copy()
    compare_df = compare_df.sort_values(["symbol", "open_hour"])
    if compare_df.empty:
        st.info("No data matches the selected filters.")
    else:
        compare_df["normalized_price"] = (
            compare_df.groupby("symbol")["close_price"]
            .transform(lambda series: series / series.iloc[0] * 100)
        )
        price_fig = px.line(
            compare_df.sort_values("open_hour"),
            x="open_hour", y="normalized_price", color="symbol",
            labels={"open_hour": "Time",
                    "normalized_price": "Indexed Price (First Point = 100)",
                    "symbol": "Coin"},
        )
        st.plotly_chart(
            style_fig(price_fig, theme, "Indexed price · first point = 100"),
            use_container_width=True,
        )


# ---------------------------------------------------------------------------
# Volume spike anomalies
# ---------------------------------------------------------------------------
st.markdown('<div class="section-head">Volume Spike Anomalies</div>', unsafe_allow_html=True)

if anomalies_df.empty:
    st.info("No volume spike anomalies detected.")
else:
    anomaly_view = anomalies_df[
        ["symbol", "open_hour", "close_price", "volume", "avg_volume_7d", "pct_change_24h"]
    ].copy()
    st.dataframe(
        anomaly_view,
        use_container_width=True,
        hide_index=True,
        column_config={
            "symbol": st.column_config.TextColumn("Coin"),
            "open_hour": st.column_config.DatetimeColumn(f"Hour ({LOCAL_TZ_LABEL})", format="YYYY-MM-DD HH:mm"),
            "close_price": st.column_config.NumberColumn("Close", format="$%.4f"),
            "volume": st.column_config.NumberColumn("Volume", format="%.2f"),
            "avg_volume_7d": st.column_config.NumberColumn("Avg Vol (7d)", format="%.2f"),
            "pct_change_24h": st.column_config.NumberColumn("24h %", format="%.2f%%"),
        },
    )


# ---------------------------------------------------------------------------
# Recent alerts
# ---------------------------------------------------------------------------
st.markdown('<div class="section-head">Recent Alerts</div>', unsafe_allow_html=True)

if alerts_df.empty:
    st.info("No alerts have been recorded yet.")
else:
    alert_view = alerts_df[
        [
            "created_at",
            "rule_name",
            "symbol",
            "severity",
            "event_time",
            "message",
            "sent_to_webhook",
        ]
    ].copy()

    st.dataframe(
        alert_view,
        use_container_width=True,
        hide_index=True,
        column_config={
            "created_at": st.column_config.DatetimeColumn(
                f"Created ({LOCAL_TZ_LABEL})",
                format="YYYY-MM-DD HH:mm",
            ),
            "rule_name": st.column_config.TextColumn("Rule"),
            "symbol": st.column_config.TextColumn("Coin"),
            "severity": st.column_config.TextColumn("Severity"),
            "event_time": st.column_config.DatetimeColumn(
                f"Event Time ({LOCAL_TZ_LABEL})",
                format="YYYY-MM-DD HH:mm",
            ),
            "message": st.column_config.TextColumn("Message"),
            "sent_to_webhook": st.column_config.CheckboxColumn("Webhook Sent"),
        },
    )


# ---------------------------------------------------------------------------
# Pipeline run history (ops)
# ---------------------------------------------------------------------------
with st.expander("⚙️ Pipeline run history", expanded=False):
    st.dataframe(
        runs_df[
            ["pipeline_name", "run_status", "started_at", "finished_at",
             "duration_seconds", "rows_inserted", "rows_skipped",
             "api_response_ms", "error_message"]
        ],
        use_container_width=True,
        hide_index=True,
        column_config={
            "pipeline_name": st.column_config.TextColumn("Pipeline"),
            "run_status": st.column_config.TextColumn("Status"),
            "started_at": st.column_config.DatetimeColumn(f"Started ({LOCAL_TZ_LABEL})", format="YYYY-MM-DD HH:mm"),
            "finished_at": st.column_config.DatetimeColumn(f"Finished ({LOCAL_TZ_LABEL})", format="YYYY-MM-DD HH:mm"),
            "duration_seconds": st.column_config.NumberColumn("Duration (s)", format="%.1f"),
            "rows_inserted": st.column_config.NumberColumn("Inserted"),
            "rows_skipped": st.column_config.NumberColumn("Skipped"),
            "api_response_ms": st.column_config.NumberColumn("API (ms)"),
            "error_message": st.column_config.TextColumn("Error"),
        },
    )
