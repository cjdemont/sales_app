import numpy as np
import pandas as pd
from shiny import App, Inputs, Outputs, Session, reactive, render, ui
from shinywidgets import render_plotly
import plotly.graph_objects as go
from datetime import date

# ---------------------------------------------------------------------------
# Synthetic data generation
# ---------------------------------------------------------------------------

np.random.seed(42)

REGIONS = ["East", "North", "South", "West"]

# Base monthly sales per region (Jan-Dec pattern)
_base = {
    "East":  [218000, 212000, 222000, 228000, 238000, 232000, 242000, 248000, 245000, 240000, 235000, 230000],
    "North": [165000, 162000, 170000, 175000, 180000, 185000, 190000, 195000, 192000, 187000, 183000, 178000],
    "South": [82000,  80000,  85000,  87000,  89000,  92000,  94000,  97000,  95000,  91000,  88000,  84000],
    "West":  [185000, 182000, 190000, 195000, 200000, 205000, 210000, 215000, 213000, 208000, 204000, 198000],
}


def _build_historical() -> pd.DataFrame:
    rows = []
    for year in [2024, 2025]:
        for m_idx in range(12):
            d = date(year, m_idx + 1, 1)
            for region in REGIONS:
                base = _base[region][m_idx]
                # Add slight year-over-year decline for 2025 to get ~-7.3% YoY
                if year == 2025:
                    base = int(base * 0.924)
                noise = np.random.normal(0, base * 0.02)
                rows.append({"date": d, "region": region, "sales": round(base + noise)})
    return pd.DataFrame(rows)


HISTORICAL = _build_historical()


def _forecast(hist: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Simple linear-trend forecast per region."""
    rows = []
    last_date = hist["date"].max()
    for region in REGIONS:
        rdf = hist[hist["region"] == region].sort_values("date")
        recent = rdf["sales"].tail(6).values
        trend = (recent[-1] - recent[0]) / len(recent)
        last_val = recent[-1]
        for i in range(1, horizon + 1):
            m = last_date.month + i
            y = last_date.year + (m - 1) // 12
            m = ((m - 1) % 12) + 1
            val = last_val + trend * i + np.random.normal(0, last_val * 0.01)
            rows.append({"date": date(y, m, 1), "region": region, "sales": round(val)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Color palette (matches Posit Connect dashboard styling)
# ---------------------------------------------------------------------------
COLORS = {
    "East": "#2c6fbb",
    "North": "#e8833a",
    "South": "#3bb08f",
    "West": "#7f63b8",
}

# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

app_ui = ui.page_sidebar(
    ui.sidebar(
        ui.input_checkbox_group(
            "regions",
            "Regions",
            choices=REGIONS,
            selected=REGIONS,
        ),
        ui.input_slider(
            "horizon",
            "Forecast Horizon (months)",
            min=1,
            max=12,
            value=6,
        ),
        ui.input_date_range(
            "date_range",
            "Date Range",
            start="2025-01-01",
            end="2025-12-01",
            min="2024-01-01",
            max="2025-12-01",
        ),
        width=220,
    ),
    # KPI row
    ui.layout_columns(
        ui.value_box(
            "Total Sales",
            ui.output_text("total_sales"),
            showcase=ui.HTML('<svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="1" x2="12" y2="23"/><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/></svg>'),
            theme="light",
        ),
        ui.value_box(
            "Avg Monthly Sales",
            ui.output_text("avg_sales"),
            showcase=ui.HTML('<svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 20V10"/><path d="M12 20V4"/><path d="M6 20v-6"/></svg>'),
            theme="light",
        ),
        ui.value_box(
            "Top Region",
            ui.output_text("top_region"),
            showcase=ui.HTML('<svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 9H4.5a2.5 2.5 0 0 1 0-5C7 4 7 7 7 7s3-3 5.5-3A2.5 2.5 0 0 1 15 6.5c0 1.5-2 3.5-3 4.5"/><path d="M12 12v10"/><path d="M8 22h8"/></svg>'),
            theme="light",
        ),
        ui.value_box(
            "YoY Growth",
            ui.output_text("yoy_growth"),
            showcase=ui.HTML('<svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>'),
            theme="light",
        ),
        col_widths=(3, 3, 3, 3),
    ),
    # Trend chart
    ui.card(
        ui.card_header("Sales Trend & Forecast"),
        ui.output_ui("trend_chart_ui"),
    ),
    # Bottom row
    ui.layout_columns(
        ui.card(
            ui.card_header("Regional YTD Comparison"),
            ui.output_ui("ytd_chart_ui"),
        ),
        ui.card(
            ui.card_header("Forecast Summary"),
            ui.output_data_frame("forecast_table"),
        ),
        col_widths=(6, 6),
    ),
    title="Sales Forecasting Dashboard",
    fillable=True,
)


# ---------------------------------------------------------------------------
# Server
# ---------------------------------------------------------------------------


def server(input: Inputs, output: Outputs, session: Session):

    @reactive.calc
    def filtered_hist():
        dr = input.date_range()
        start = pd.Timestamp(dr[0])
        end = pd.Timestamp(dr[1])
        df = HISTORICAL.copy()
        df["dt"] = pd.to_datetime(df["date"])
        mask = (df["dt"] >= start) & (df["dt"] <= end) & (df["region"].isin(input.regions()))
        return df[mask].drop(columns=["dt"])

    @reactive.calc
    def forecast_df():
        return _forecast(filtered_hist(), input.horizon())

    # -- KPIs --
    @render.text
    def total_sales():
        total = filtered_hist()["sales"].sum()
        return f"${total:,.0f}"

    @render.text
    def avg_sales():
        df = filtered_hist()
        n_months = df["date"].nunique()
        avg = df["sales"].sum() / max(n_months, 1)
        return f"${avg:,.0f}"

    @render.text
    def top_region():
        df = filtered_hist()
        if df.empty:
            return "—"
        return df.groupby("region")["sales"].sum().idxmax()

    @render.text
    def yoy_growth():
        df = HISTORICAL.copy()
        df = df[df["region"].isin(input.regions())]
        s25 = df[df["date"].apply(lambda d: d.year) == 2025]["sales"].sum()
        s24 = df[df["date"].apply(lambda d: d.year) == 2024]["sales"].sum()
        if s24 == 0:
            return "N/A"
        pct = (s25 - s24) / s24 * 100
        return f"{pct:+.1f}%"

    # -- Trend chart --
    @render.ui
    def trend_chart_ui():
        from shinywidgets import output_widget
        return output_widget("trend_chart")

    @render_plotly
    def trend_chart():
        hist = filtered_hist()
        fcast = forecast_df()
        fig = go.Figure()
        for region in input.regions():
            rh = hist[hist["region"] == region].sort_values("date")
            rf = fcast[fcast["region"] == region].sort_values("date")
            # Historical solid line
            fig.add_trace(go.Scatter(
                x=rh["date"], y=rh["sales"],
                mode="lines", name=region,
                line=dict(color=COLORS[region], width=2),
                legendgroup=region,
            ))
            # Forecast dashed line (connect from last historical point)
            if not rf.empty and not rh.empty:
                fc_dates = [rh["date"].iloc[-1]] + rf["date"].tolist()
                fc_vals = [rh["sales"].iloc[-1]] + rf["sales"].tolist()
                fig.add_trace(go.Scatter(
                    x=fc_dates, y=fc_vals,
                    mode="lines", name=f"{region} (forecast)",
                    line=dict(color=COLORS[region], width=2, dash="dash"),
                    legendgroup=region,
                    showlegend=False,
                ))
        fig.update_layout(
            yaxis_title="Sales ($)",
            yaxis_tickprefix="$",
            yaxis_tickformat=",",
            xaxis_title="",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5),
            margin=dict(l=60, r=20, t=40, b=40),
            plot_bgcolor="white",
            height=350,
        )
        fig.update_xaxes(showgrid=True, gridcolor="#eee")
        fig.update_yaxes(showgrid=True, gridcolor="#eee")
        return fig

    # -- YTD bar chart --
    @render.ui
    def ytd_chart_ui():
        from shinywidgets import output_widget
        return output_widget("ytd_chart")

    @render_plotly
    def ytd_chart():
        df = filtered_hist()
        current_year = df["date"].max().year if not df.empty else 2025
        ytd = df[df["date"].apply(lambda d: d.year) == current_year]
        totals = ytd.groupby("region")["sales"].sum().reindex(
            [r for r in REGIONS if r in input.regions()]
        )
        fig = go.Figure(go.Bar(
            x=totals.index,
            y=totals.values,
            marker_color=[COLORS[r] for r in totals.index],
        ))
        fig.update_layout(
            yaxis_title="Sales ($)",
            yaxis_tickprefix="$",
            yaxis_tickformat=",",
            xaxis_title="",
            margin=dict(l=60, r=20, t=20, b=40),
            plot_bgcolor="white",
            height=300,
        )
        fig.update_xaxes(showgrid=False)
        fig.update_yaxes(showgrid=True, gridcolor="#eee")
        return fig

    # -- Forecast table --
    @render.data_frame
    def forecast_table():
        fcast = forecast_df()
        if fcast.empty:
            return pd.DataFrame()
        pivot = fcast.pivot_table(index="date", columns="region", values="sales")
        pivot.index = pd.to_datetime(pivot.index).strftime("%b %Y")
        pivot.index.name = "Month"
        # Format as currency
        for col in pivot.columns:
            pivot[col] = pivot[col].apply(lambda v: f"${v:,.0f}")
        pivot = pivot.reset_index()
        # Reorder columns
        cols = ["Month"] + [r for r in REGIONS if r in pivot.columns]
        return pivot[cols]


app = App(app_ui, server)
