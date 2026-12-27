"""Generate the Night Owl cohort comparison and four-week demand forecast."""

import argparse
import json
import math
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from statistics import NormalDist, mean, variance

from run_analysis import DEFAULT_INPUT, HERE, load_csv, load_inputs, validate_inputs


COHORT_SQL = """
WITH per_customer AS (
    SELECT o.customer_id,
           COUNT(*) FILTER (WHERE o.placed_ist < w.launch_ist AND o.hour_band = 'Day') AS before_day,
           COUNT(*) FILTER (WHERE o.placed_ist >= w.launch_ist AND o.hour_band = 'Day') AS after_day,
           COUNT(*) FILTER (WHERE o.placed_ist >= w.launch_ist AND o.hour_band = 'Night') AS after_night
    FROM delivered_orders AS o CROSS JOIN observation_window AS w
    WHERE o.placed_ist >= w.starts_ist AND o.placed_ist < w.ends_ist
    GROUP BY o.customer_id
)
SELECT c.customer_id, COALESCE(p.before_day, 0), COALESCE(p.after_day, 0),
       COALESCE(p.after_night, 0), a.experiment_group
FROM customers AS c
LEFT JOIN per_customer AS p USING (customer_id)
LEFT JOIN experiment_assignment AS a USING (customer_id)
"""

WEEKLY_SQL = """
SELECT CAST((JULIANDAY(DATE(o.placed_ist)) - JULIANDAY(DATE(w.launch_ist))) / 7 AS INTEGER) AS week,
       o.city, COUNT(*) AS orders
FROM launch_orders AS o CROSS JOIN observation_window AS w
WHERE o.hour_band = 'Night'
GROUP BY week, o.city
ORDER BY week, o.city
"""


def difference(first, second):
    effect = mean(first) - mean(second)
    se = math.sqrt(variance(first) / len(first) + variance(second) / len(second))
    radius = NormalDist().inv_cdf(0.975) * se
    return {"value": effect, "low": effect - radius, "high": effect + radius}


def cohort_summary(db):
    records = db.execute(COHORT_SQL).fetchall()
    night = [(before, after) for _, before, after, nights, _ in records if nights > 0]
    no_night = [(before, after) for _, before, after, nights, _ in records if nights == 0]

    def stats(group):
        before, after = zip(*group)
        return {"users": len(group), "beforeOrders": sum(before), "afterOrders": sum(after),
                "beforePerUser": mean(before), "afterPerUser": mean(after),
                "afterActive": sum(value > 0 for value in after) / len(group)}

    night_summary, no_night_summary = stats(night), stats(no_night)
    day_total, night_total = db.execute("""
        SELECT SUM(hour_band = 'Day'), SUM(hour_band = 'Night') FROM launch_orders
    """).fetchone()
    if (night_summary["afterOrders"] + no_night_summary["afterOrders"] != day_total
            or sum(record[3] for record in records) != night_total):
        raise ValueError("The customer cohorts do not reconcile to the cleaned launch-period orders")
    free = [after for _, _, after, _, group in records if group == "free_delivery"]
    control = [after for _, _, after, _, group in records if group == "control"]
    return {
        "night": night_summary,
        "noNight": no_night_summary,
        "afterGap": difference([after for _, after in night], [after for _, after in no_night]),
        "changeGap": difference([after - before for before, after in night],
                                [after - before for before, after in no_night]),
        "assignmentDayGap": difference(free, control),
    }


def trailing_mean(history, horizon):
    return [mean(history[-4:])] * horizon


def last_week(history, horizon):
    return [history[-1]] * horizon


def damped_trend(history, horizon):
    recent = history[-4:]
    center = (len(recent) - 1) / 2
    slope = sum((index - center) * value for index, value in enumerate(recent)) / sum(
        (index - center)**2 for index in range(len(recent)))
    level = mean(recent) + center * slope
    return [max(0, level + slope * sum(0.8**step for step in range(1, h + 1)))
            for h in range(1, horizon + 1)]


MODELS = {"Trailing four-week mean": trailing_mean, "Last observed week": last_week,
          "Damped four-week trend": damped_trend}


def allocate_city_orders(total, city_totals):
    city_orders = sum(city_totals.values())
    shares = {city: total * actual / city_orders for city, actual in city_totals.items()}
    allocation = {city: math.floor(value) for city, value in shares.items()}
    remaining = total - sum(allocation.values())
    order = sorted(shares, key=lambda city: (-(shares[city] - allocation[city]), city))
    for city in order[:remaining]:
        allocation[city] += 1
    return allocation


def demand_forecast(db):
    launch, end = (date.fromisoformat(value) for value in db.execute("""
        SELECT DATE(launch_ist), DATE(ends_ist) FROM observation_window
    """).fetchone())
    weeks = (end - launch).days // 7
    city_names = [city for (city,) in db.execute("SELECT DISTINCT city FROM stores ORDER BY city")]
    history = [{city: 0 for city in city_names} for _ in range(weeks)]
    for week, city, count in db.execute(WEEKLY_SQL):
        history[week][city] = count
    weekly_totals = [sum(row.values()) for row in history]
    if len(weekly_totals) != 8 or sum(weekly_totals) != db.execute("""
        SELECT COUNT(*) FROM launch_orders WHERE hour_band = 'Night'
    """).fetchone()[0]:
        raise ValueError("The forecast expects eight complete post-launch weeks")

    errors = {name: [] for name in MODELS}
    actuals = []
    for origin in range(4, weeks):
        holdout = weekly_totals[origin:origin + 4]
        actuals.extend(holdout)
        for name, model in MODELS.items():
            fitted = model(weekly_totals[:origin], len(holdout))
            errors[name].extend(abs(actual - predicted)
                                for actual, predicted in zip(holdout, fitted, strict=True))

    winner = min(errors, key=lambda name: mean(errors[name]))
    radius = math.ceil(max(errors[winner]))
    recent = {city: sum(row[city] for row in history[-4:]) for city in city_names}
    forecast = []
    for index, predicted in enumerate(MODELS[winner](weekly_totals, 4)):
        count = round(predicted)
        week_start = end + timedelta(weeks=index)
        forecast.append({"start": week_start.isoformat(), "end": (week_start + timedelta(days=6)).isoformat(),
                         "orders": count, "low": max(0, count - radius), "high": count + radius,
                         "cities": allocate_city_orders(count, recent)})
    return {
        "method": winner,
        "radius": radius,
        "validationCount": len(actuals),
        "history": [{"start": (launch + timedelta(weeks=index)).isoformat(), "orders": count}
                    for index, count in enumerate(weekly_totals)],
        "validation": [{"method": name, "mae": mean(values), "wape": sum(values) / sum(actuals)}
                       for name, values in sorted(errors.items(), key=lambda item: mean(item[1]))],
        "weeks": forecast,
        "total": sum(row["orders"] for row in forecast),
    }


def calculate_bonus(db):
    return {"cohort": cohort_summary(db), "forecast": demand_forecast(db)}


def human_date(iso):
    value = date.fromisoformat(iso)
    return f"{value.day} {value:%b}"


def signed_gap(interval):
    return (f"{interval['value']:+.3f} orders per user "
            f"(95% CI {interval['low']:+.3f} to {interval['high']:+.3f})")


def markdown_report(results):
    cohort, forecast = results["cohort"], results["forecast"]
    before_gap = cohort["night"]["beforePerUser"] - cohort["noNight"]["beforePerUser"]
    after_gap = cohort["afterGap"]["value"]
    night_rate = cohort["night"]["afterPerUser"]
    other_rate = cohort["noNight"]["afterPerUser"]
    cities = list(forecast["weeks"][0]["cities"])
    lines = [
        "# Zippto Night Owl bonus analysis", "",
        "## Do night users order more during the day?", "",
        f"Night adopters averaged **{night_rate:.3f} daytime orders per customer** over the eight weeks since launch, compared with **{other_rate:.3f}** for customers with no night orders. "
        f"The descriptive gap was {before_gap:+.3f} before launch and {after_gap:+.3f} after launch. "
        "Adoption is defined from post-launch ordering, so the cohort comparison measures association.", "",
        "| Customer cohort | Customers | Pre-launch day orders per user | Launch-period day orders per user | Launch-period day orders | Ordered during the day since launch |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for label, key in (("At least one night order since launch", "night"), ("No night orders since launch", "noNight")):
        values = cohort[key]
        lines.append(f"| {label} | {values['users']:,} | {values['beforePerUser']:.3f} | {values['afterPerUser']:.3f} "
                     f"| {values['afterOrders']:,} | {values['afterActive']:.2%} |")
    lines.extend([
        "",
        f"- **Post-launch cohort gap.** {signed_gap(cohort['afterGap'])}. The gap changed by "
        f"{signed_gap(cohort['changeGap'])} between the two periods. The change compares each customer's post-launch and pre-launch daytime counts.",
        f"- **Randomized fee offer and daytime ordering.** Free delivery minus control was {signed_gap(cohort['assignmentDayGap'])} for daytime orders. "
        "This is an assignment-based check for a daytime effect of the night promotion.",
        "- **Scope.** The comparison uses the full customer roster, including customers with zero daytime orders. "
        "Pre-launch covers 3 August to 27 September 2026, and launch covers 28 September to 22 November 2026. "
        "Day runs from 04:00 through the end of the IST day. Intervals use customer-level differences in means.", "",
        "## Four-week night demand forecast", "",
        f"The selected model forecasts **{forecast['total']:,} delivered night orders** for 23 November to 20 December 2026 IST. "
        "This is a forecast as of the dataset cutoff on 22 November, assuming the observed service footprint and pricing mix continue.", "",
        "| Forecast week (IST) | Total orders | Planning range | " + " | ".join(cities) + " |",
        "| --- | " + " | ".join(["---:"] * (2 + len(cities))) + " |",
    ])
    for week in forecast["weeks"]:
        lines.append(f"| {human_date(week['start'])}–{human_date(week['end'])} | {week['orders']:,} "
                     f"| {week['low']:,}–{week['high']:,} | "
                     + " | ".join(f"{week['cities'][city]:,}" for city in cities) + " |")
    history = ", ".join(f"{human_date(row['start'])} {row['orders']:,}" for row in forecast["history"])
    lines.extend([
        "",
        f"**Observed weekly orders.** {history}.", "",
        f"**Model selection.** {forecast['method']} had the lowest mean absolute error. Rolling backtests trained on at least four "
        f"completed weeks and compared {forecast['validationCount']} overlapping origin–horizon predictions from one to four weeks ahead.", "",
        "| Forecast method | Mean absolute error (orders) | WAPE |", "| --- | ---: | ---: |",
    ])
    for model in forecast["validation"]:
        lines.append(f"| {model['method']} | {model['mae']:.1f} | {model['wape']:.2%} |")
    lines.extend([
        "", f"The planning range adds and subtracts {forecast['radius']:,} orders, the rounded-up largest absolute backtest error for the selected model. "
        "Eight observed weeks provide limited information about future volatility. The city estimates allocate each week's forecast using the last four weeks’ city shares. "
        "Changes in delivery fees, hours or the store footprint warrant a new forecast.",
        "", "## Ask the Data", "",
        "Open [the dashboard](../../bonus/Ask%20the%20Data.html#ask-data) and use **Ask the data**. It answers questions about orders, GMV, AOV, margin, repeat, "
        "on-time delivery, refunds, cleanup counts, experimental lift, daytime ordering and this forecast. Questions and follow-ups can specify a city, "
        "hour band, week or experiment group. It runs locally on the analyzed data.",
        "", "## Reproduce", "",
        "Run `python bonus_analysis.py` from the analysis folder. The cohort and forecast queries reuse the cleaned SQLite data from [analysis.sql](analysis.sql). "
        "From supporting, run `python dashboard/build_dashboard.py` to refresh the dashboard and chat data.", "",
    ])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--json", action="store_true", help="print metrics for verification")
    args = parser.parse_args()
    setup = (HERE / "analysis.sql").read_text(encoding="utf-8").split("-- Q1.", 1)[0]
    with closing(sqlite3.connect(":memory:")) as db:
        load_inputs(db, args.data_dir)
        load_csv(db, args.data_dir / "customers.csv", "customers")
        db.execute("CREATE UNIQUE INDEX bonus_customer_key ON customers(customer_id)")
        db.executescript(setup)
        validate_inputs(db)
        results = calculate_bonus(db)
    (HERE.parent / "build" / "bonus.json").write_text(json.dumps(results, indent=2), encoding="utf8")
    output = HERE / "bonus_analysis.md"
    output.write_text(markdown_report(results), encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False) if args.json else f"Wrote {output}")


if __name__ == "__main__":
    main()
