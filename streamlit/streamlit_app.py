"""Public Night Owl dashboard for the India AI Open submission."""
import json
from pathlib import Path

import pandas as pd
import streamlit as st

HERE = Path(__file__).resolve().parent
st.set_page_config(page_title="Zippto Night Owl", layout="wide")


@st.cache_data
def load_data():
    return (
        pd.read_csv(HERE / "metrics.csv", keep_default_na=False),
        json.loads((HERE / "scenarios.json").read_text(encoding="utf-8")),
    )


def money(value):
    return "—" if pd.isna(value) else f"₹{value:,.2f}"


def percentage(numerator, denominator):
    return f"{numerator / denominator:.2%}" if denominator else "—"


metrics, scenarios = load_data()
st.title("Zippto Night Owl")
st.caption("India AI Open · Overnight delivery · August–November 2026 · IST")
performance, experiment, pilot = st.tabs(["Performance", "Experiment", "Paid pilot"])

with performance:
    filters = st.columns(4)
    cities = sorted(set(metrics["city"]) - {"All"})
    city = filters[0].selectbox("City", ["All", *cities])
    band = filters[1].selectbox("Hour band", ["Night", "Day", "All"])
    weeks = [f"W{week:02d}" for week in range(1, 17)]
    period = filters[2].selectbox("Week", ["Since launch", "All weeks", *weeks])
    group = filters[3].selectbox("Experiment group", ["All", "Free delivery", "Control", "Unassigned"])
    places = metrics.loc[(metrics["city"] == city) & (metrics["store"] != "All"), "store"].unique()
    store = st.selectbox("Drill into a store", ["All", *sorted(places)]) if city != "All" else "All"
    leakage = st.select_slider("Refund deducted from contribution", options=[0, 22, 100], format_func=lambda x: f"{x}%")

    selected = metrics[(metrics["band"] == band) & (metrics["group"] == group)]
    weekly = period in weeks
    week_number = weeks.index(period) + 1 if weekly else 0
    window = selected[(selected["period"] == ("Weekly" if weekly else period)) & (selected["week"] == week_number)]
    total = window[(window["city"] == city) & (window["store"] == store)]
    if total.empty or not total.iloc[0]["orders"]:
        st.info("No delivered orders for this selection.")
    else:
        row = total.iloc[0]
        orders = int(row["orders"])
        margin = row["margin"] - leakage / 100 * row["refund"]
        labels = [
            ("Delivered orders", f"{orders:,}"),
            ("Net GMV", money(row["gross"] - row["refund"])),
            ("Gross AOV", money(row["gross"] / orders)),
            ("CM / order", money(margin / orders)),
            ("Repeat rate", percentage(row["repeated"], row["buyers"])),
            ("On-time delivery", percentage(row["on_time"], orders)),
        ]
        for container, (label, value) in zip(st.columns(3) + st.columns(3), labels):
            container.metric(label, value)

        trend = selected[(selected["period"] == "Weekly") & (selected["city"] == city) & (selected["store"] == store)]
        trend = trend[trend["week"] >= 9] if period == "Since launch" else trend
        trend = trend[trend["week"] == week_number] if weekly else trend
        trend = trend.sort_values("week").assign(Week=lambda frame: frame["week"].map(lambda x: f"W{x:02d}"))
        st.subheader("Delivered orders by week")
        st.bar_chart(trend.set_index("Week")["orders"], y_label="Delivered orders")

        if city == "All":
            detail = window[(window["city"] != "All") & (window["store"] == "All")]
            level = "city"
        elif store == "All":
            detail = window[(window["city"] == city) & (window["store"] != "All")]
            level = "store"
        else:
            detail = trend
            level = "Week"
        st.subheader(f"Performance by {level.lower()}")
        detail = detail.copy()
        detail["Net GMV"] = (detail["gross"] - detail["refund"]).map(money)
        detail["CM / order"] = ((detail["margin"] - detail["refund"] * leakage / 100)
                                / detail["orders"].where(detail["orders"] > 0)).map(money)
        detail["Repeat rate"] = [percentage(a, b) for a, b in zip(detail["repeated"], detail["buyers"])]
        detail["On time"] = [percentage(a, b) for a, b in zip(detail["on_time"], detail["orders"])]
        table = detail[[level, "orders", "Net GMV", "CM / order", "Repeat rate", "On time"]]
        st.dataframe(table.rename(columns={level: level.title(), "orders": "Delivered orders"}), hide_index=True)
        st.caption("Repeat rate counts customers with at least two delivered orders in the selection. Overnight store costs are allocated by assignment share for arm-level filters.")

with experiment:
    st.subheader("Free delivery increased orders and reduced contribution")
    for box, label, value in zip(
        st.columns(3), ["Orders per assigned user", "Variable CM per assigned user", "Night conversion"],
        ["+14.85%", "−₹12.48", "+0.35 pp"],
    ):
        box.metric(label, value)
    st.dataframe(pd.DataFrame(scenarios["experiment"]), hide_index=True)
    st.caption("Intent-to-treat, post-launch night orders. Confidence intervals are 95%. P-values are Holm-adjusted.")

with pilot:
    st.subheader("Conditional four-week paid pilot in Bengaluru")
    st.write("Test a ₹25 night delivery fee in Bengaluru. Hold Mumbai and pause Gurugram and Hyderabad while confirming avoidable overnight store costs.")
    rows = pd.DataFrame([{"City": city, **row} for city, values in scenarios["pilot"].items() for row in values])
    demand = st.select_slider("Paid demand retained", options=sorted(rows["demand"].unique()), value=1.0, format_func=lambda x: f"{x:.0%}")
    refunds = st.select_slider("Refund deduction in pilot", options=sorted(rows["leakage"].unique()), format_func=lambda x: f"{x:.0%}")
    results = rows[(rows["demand"] == demand) & (rows["leakage"] == refunds)].copy()
    table = results.set_index("City")[["margin", "low", "high"]]
    st.bar_chart(table["margin"], y_label="Projected four-week contribution (₹)")
    st.dataframe(table.map(money).rename(columns={"margin": "Contribution", "low": "Lower 95%", "high": "Upper 95%"}))
    st.caption("Each scenario includes the full enabled overnight store footprint. Continue the pilot only if observed contribution remains positive after refunds and actual store costs.")
