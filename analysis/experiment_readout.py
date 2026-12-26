"""Print the M4 experiment readout as Markdown. Requires NumPy and SciPy."""

import argparse
import math
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy import stats

from economics import DETAIL, paid_pilot
from run_analysis import DEFAULT_INPUT, HERE, load_csv, load_inputs, validate_inputs


@dataclass(frozen=True)
class Effect:
    free: float
    control: float
    difference: float
    low: float
    high: float
    p_value: float


def normal_effect(free, control, variance):
    difference = free - control
    standard_error = math.sqrt(variance)
    radius = stats.norm.ppf(0.975) * standard_error
    p_value = 2 * stats.norm.sf(abs(difference) / standard_error) if standard_error else float(difference == 0)
    return Effect(free, control, difference, difference - radius, difference + radius, p_value)


def arm_ratio(numerator, denominator):
    ratio = numerator.mean() / denominator.mean()
    # Each observation is one customer. This preserves the within-customer
    # dependence between spending, contribution and count in a ratio per order.
    influence = (numerator - ratio * denominator) / denominator.mean()
    return ratio, influence.var(ddof=1) / len(numerator)


def estimate(values, free, denominator=None):
    if denominator is None:
        denominator = np.ones(len(values))
    treated_value, treated_variance = arm_ratio(values[free], denominator[free])
    control_value, control_variance = arm_ratio(values[~free], denominator[~free])
    return normal_effect(treated_value, control_value, treated_variance + control_variance)


def adjusted_estimate(values, free, covariates):
    centered = covariates - covariates.mean(axis=0)
    design = np.column_stack((np.ones(len(values)), centered))

    def adjusted_arm(mask):
        x, y = design[mask], values[mask]
        q, r = np.linalg.qr(x, mode="reduced")
        coefficients = np.linalg.solve(r, q.T @ y)
        residuals = y - x @ coefficients
        intercept_weights = q @ np.linalg.solve(r.T, np.eye(r.shape[0])[0])
        leverage = (q**2).sum(axis=1)
        variance = ((intercept_weights * residuals)**2 / (1 - leverage)).sum()
        return coefficients[0], variance

    free_mean, free_variance = adjusted_arm(free)
    control_mean, control_variance = adjusted_arm(~free)
    return normal_effect(free_mean, control_mean, free_variance + control_variance)


def holm(p_values):
    p_values = np.asarray(p_values)
    indices = np.argsort(p_values)
    adjusted = np.empty(len(p_values))
    adjusted[indices] = np.minimum(1, np.maximum.accumulate(p_values[indices] * np.arange(len(p_values), 0, -1)))
    return adjusted


def read_experiment(data_dir):
    sql = (HERE / "analysis.sql").read_text(encoding="utf-8")
    setup, _ = sql.split("-- Q1.", maxsplit=1)
    with closing(sqlite3.connect(":memory:")) as db:
        load_inputs(db, data_dir)
        load_csv(db, data_dir / "customers.csv", "customers")
        db.execute("CREATE UNIQUE INDEX customer_key ON customers(customer_id)")
        db.executescript(setup)
        validate_inputs(db)
        db.executescript("""
            CREATE TEMP TABLE night_economics AS
            SELECT * FROM order_economics WHERE hour_band = 'Night';
            CREATE UNIQUE INDEX night_economics_order ON night_economics(order_id);
            CREATE UNIQUE INDEX store_night_key ON night_store_costs(store_id, night_date);
        """)

        roster = db.execute("""
            WITH pre AS (
                SELECT customer_id, COUNT(*) AS orders, SUM(gmv) AS gmv
                FROM delivered_orders CROSS JOIN observation_window
                WHERE placed_ist >= starts_ist AND placed_ist < launch_ist
                GROUP BY customer_id
            )
            SELECT a.customer_id, a.experiment_group, a.assigned_at, c.city,
                   JULIANDAY(a.assigned_at) - JULIANDAY(c.signup_date) AS tenure,
                   COALESCE(pre.orders, 0) AS pre_orders, COALESCE(pre.gmv, 0) AS pre_gmv
            FROM experiment_assignment AS a
            LEFT JOIN customers AS c USING (customer_id)
            LEFT JOIN pre USING (customer_id)
            ORDER BY a.customer_id
        """).fetchall()
        weekly_orders = db.execute("""
            SELECT o.customer_id,
                   CAST((JULIANDAY(DATE(o.placed_ist)) - JULIANDAY(DATE(w.launch_ist))) / 7 AS INTEGER) AS week,
                   COUNT(*) AS orders, SUM(o.gmv) AS gmv,
                   SUM(e.net_revenue - e.rider_cost - e.packaging_cost) AS variable_margin,
                   SUM(s.store_cost / s.night_orders) AS allocated_store_cost,
                   SUM(o.delivery_fee = 0) AS zero_fees, SUM(o.delivery_fee) AS fees
            FROM launch_orders AS o CROSS JOIN observation_window AS w
            JOIN night_economics AS e USING (order_id)
            JOIN night_store_costs AS s ON s.store_id = o.store_id AND s.night_date = DATE(o.placed_ist)
            WHERE o.hour_band = 'Night'
            GROUP BY o.customer_id, week
        """).fetchall()
        count, cost, empty_count = db.execute("""
            SELECT (SELECT COUNT(*) FROM launch_orders WHERE hour_band = 'Night'),
                   SUM(store_cost), SUM(night_orders = 0) FROM night_store_costs
        """).fetchone()
        db.executescript(DETAIL)
        pilot = paid_pilot(db)
        customer_count = db.execute("SELECT COUNT(*) FROM customers").fetchone()[0]

    group_labels = np.array([row[1] for row in roster])
    dates = {row[2] for row in roster}
    if set(group_labels) != {"control", "free_delivery"} or dates != {"2026-09-28"}:
        raise ValueError("Expected the two experiment groups with a common launch-date assignment")
    if any(row[3] is None or row[4] is None for row in roster):
        raise ValueError("The assignment roster contains users with missing baseline demographics")
    user_index = {row[0]: index for index, row in enumerate(roster)}
    launch_data = np.zeros((len(roster), 8, 6))
    for customer, week, *metrics in weekly_orders:
        launch_data[user_index[customer], week] = metrics
    if launch_data[:, :, 0].sum() != count:
        raise ValueError("The experiment order count does not reconcile to the answer table scope")
    if not math.isclose(launch_data[:, :, 3].sum(), cost):
        idle_store_cost = empty_count * 2300
        if not math.isclose(launch_data[:, :, 3].sum() + idle_store_cost, cost):
            raise ValueError("Occupied and idle night costs do not reconcile")
    return roster, group_labels == "free_delivery", launch_data, cost, customer_count, pilot


def signed(value, unit, decimals=2):
    if round(value, decimals) == 0:
        return f"{'₹' if unit == 'inr' else ''}{0:.{decimals}f}{'' if unit == 'inr' else unit}"
    sign = "+" if value >= 0 else "−"
    if unit == "inr":
        return f"{sign}₹{abs(value):,.{decimals}f}"
    return f"{sign}{abs(value):,.{decimals}f}{unit}"


def rupees(value):
    return f"{'−' if value < 0 else ''}₹{abs(value):,.2f}"


def interval(effect, unit="", decimals=2, scale=1):
    return f"{signed(scale * effect.low, unit, decimals)} to {signed(scale * effect.high, unit, decimals)}"


def p_text(p_value):
    if p_value < 1e-300:
        return "< 1e-300"
    return f"{p_value:.3g}"


def row(label, effect, measure, test):
    if measure == "percent":
        levels = [f"{v:.2%}" for v in (effect.free, effect.control)]
        difference = signed(100 * effect.difference, " pp")
        ci = interval(effect, " pp", scale=100)
    elif measure == "inr":
        levels = [rupees(v) for v in (effect.free, effect.control)]
        difference = signed(effect.difference, "inr")
        ci = interval(effect, "inr")
    else:
        levels = [f"{v:.4f}" for v in (effect.free, effect.control)]
        difference = signed(effect.difference, "", 4)
        ci = interval(effect, decimals=4)
    return "| " + " | ".join([label, *levels, f"{difference} ({ci})", p_text(test)]) + " |"


def report(roster, free, launch, store_cost, customer_count, pilot):
    n_free, n_control = int(free.sum()), int((~free).sum())
    orders, gmv, margin, allocated_cost, zero_fees, fees = launch.sum(axis=1).T
    conversion = estimate(orders > 0, free)
    frequency = estimate(orders, free)
    free_rate, free_rate_var = arm_ratio(orders[free], np.ones(n_free))
    control_rate, control_rate_var = arm_ratio(orders[~free], np.ones(n_control))
    log_rate_ratio = normal_effect(math.log(free_rate), math.log(control_rate),
                                   free_rate_var / free_rate**2 + control_rate_var / control_rate**2)
    aov = estimate(gmv, free, orders)
    margin_per_user = estimate(margin, free)
    margin_per_order = estimate(margin, free, orders)
    margin_order_p = p_text(margin_per_order.p_value)
    if not margin_order_p.startswith("<"):
        margin_order_p = "= " + margin_order_p
    loaded_margin = estimate(margin - allocated_cost, free, orders)
    allocated_total = allocated_cost.sum()
    family = [conversion, frequency, aov, margin_per_user]
    adjusted = holm([effect.p_value for effect in family])

    srm = stats.chisquare([n_free, n_control])
    cities = np.array([user[3] for user in roster])
    city_names = sorted(set(cities))
    city_counts = np.array([[(mask & (cities == city)).sum() for city in city_names] for mask in (free, ~free)])
    city_test = stats.chi2_contingency(city_counts)
    pre_tenure, pre_orders, pre_gmv = np.array([user[4:] for user in roster]).T
    baseline = np.column_stack((pre_tenure, pre_orders > 0, pre_orders, pre_gmv,
                                *[cities == city for city in city_names[1:]]))
    adjusted_conversion = adjusted_estimate(orders > 0, free, baseline)
    adjusted_frequency = adjusted_estimate(orders, free, baseline)
    adjusted_margin = adjusted_estimate(margin, free, baseline)

    weekly = launch[:, :, 0]
    weekly_effects = [estimate(column, free) for column in weekly.T]
    age_contrast = weekly[:, :2].mean(axis=1) - weekly[:, -2:].mean(axis=1)
    early_minus_late = estimate(age_contrast, free)
    # Use each customer's vector of differences from launch week 1 to keep
    # the covariance across repeat observations in the omnibus test.
    week_differences = weekly[:, 1:] - weekly[:, [0]]
    free_differences = week_differences[free]
    control_differences = week_differences[~free]
    week_diff = free_differences.mean(axis=0) - control_differences.mean(axis=0)
    covariance = (np.cov(free_differences, rowvar=False) / n_free
                  + np.cov(control_differences, rowvar=False) / n_control)
    novelty_wald = week_diff @ np.linalg.solve(covariance, week_diff)
    novelty_p = stats.chi2.sf(novelty_wald, len(week_diff))

    lines = ["# Zippto Night Owl experiment readout", "",
             f"Free delivery raised delivered night orders per assigned user by **{math.expm1(log_rate_ratio.difference):.2%}** "
             f"and reduced contribution before store costs by **{rupees(abs(margin_per_user.difference))} per assigned user**. "
             "The frequency lift was strongest in the first two weeks and faded toward zero by week eight. "
             "The conversion and AOV intervals both include zero.",
             "", "## Assignment and randomization checks", ""]
    lines.append(
        f"All {len(roster):,} assigned users joined to the {customer_count:,}-row customer table. "
        f"Each user had one assignment dated 28 September 2026. Free delivery had {n_free:,} users "
        f"({n_free / len(roster):.2%}) and control had {n_control:,}. Against an assumed 50:50 allocation, "
        f"the sample-ratio test was χ² = {srm.statistic:.3f}, p = {p_text(srm.pvalue)}. "
        "The dataset does not document the target allocation or assignment mechanism."
    )
    lines.append("")
    lines.append(f"City mix gave χ²({city_test.dof}) = {city_test.statistic:.3f}, p = {p_text(city_test.pvalue)}. "
                 + ", ".join(f"{city} {city_counts[0, i] / n_free:.2%} vs {city_counts[1, i] / n_control:.2%}"
                             for i, city in enumerate(city_names)) + " (free delivery vs control).")
    lines += ["", "| Baseline, 3 Aug–27 Sep IST | Free delivery | Control | Standardized difference | p |",
              "| --- | ---: | ---: | ---: | ---: |"]
    baseline_metrics = (
        ("Account age at assignment, days", pre_tenure, lambda value: f"{value:.2f}"),
        ("Users with a delivered order", (pre_orders > 0).astype(float), lambda value: f"{value:.2%}"),
        ("Delivered orders per user", pre_orders, lambda value: f"{value:.3f}"),
        ("Gross GMV per user", pre_gmv, rupees),
    )
    for label, values, format_value in baseline_metrics:
        effect = estimate(values, free)
        within_sd = math.sqrt((values[free].var(ddof=1) + values[~free].var(ddof=1)) / 2)
        lines.append(f"| {label} | {format_value(effect.free)} | {format_value(effect.control)} "
                     f"| {effect.difference / within_sd:+.3f} | {p_text(effect.p_value)} |")

    lines += ["", "### Within-city baseline balance", "",
              "The two-sided p-values below are descriptive and unadjusted. Participation was the main baseline imbalance in Bengaluru.",
              "", "| City | Baseline metric | Free delivery | Control | Std. difference | p |",
              "| --- | --- | ---: | ---: | ---: | ---: |"]
    city_effects = []
    for city in city_names:
        selected = cities == city
        city_free = free[selected]
        for label, values, format_value in baseline_metrics:
            v = values[selected]
            effect = estimate(v, city_free)
            within_sd = math.sqrt((v[city_free].var(ddof=1) + v[~city_free].var(ddof=1)) / 2)
            lines.append(f"| {city} | {label} | {format_value(effect.free)} | {format_value(effect.control)} "
                         f"| {effect.difference / within_sd:+.3f} | {p_text(effect.p_value)} |")
        raw_city = estimate(orders[selected], city_free)
        covariates = np.column_stack((pre_tenure[selected], pre_orders[selected] > 0,
                                      pre_orders[selected], pre_gmv[selected]))
        adjusted_city = adjusted_estimate(orders[selected], city_free, covariates)
        adjusted_city_margin = adjusted_estimate(margin[selected], city_free, covariates)
        city_effects.append((city, raw_city, adjusted_city, adjusted_city_margin))

    lines += ["", "### Within-city adjusted treatment effects", "",
              "| City | Raw frequency lift | Adjusted frequency lift | Adjusted orders / user (95% CI) | Adjusted CM / user |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for city, raw_city, adjusted_city, adjusted_city_margin in city_effects:
        lines.append(f"| {city} | {raw_city.free / raw_city.control - 1:+.2%} | "
                     f"{adjusted_city.free / adjusted_city.control - 1:+.2%} | "
                     f"{signed(adjusted_city.difference, '', 4)} ({interval(adjusted_city, decimals=4)}) | "
                     f"{signed(adjusted_city_margin.difference, 'inr')} |")
    _, raw_bengaluru, adjusted_bengaluru, _ = city_effects[0]
    lines += ["", f"Bengaluru’s {raw_bengaluru.free / raw_bengaluru.control - 1:+.2%} raw lift remains positive "
              f"at {adjusted_bengaluru.free / adjusted_bengaluru.control - 1:+.2%} after adjustment "
              f"(adjusted absolute difference 95% CI {interval(adjusted_bengaluru, decimals=4)} orders per assigned user)."]

    fee_checks = []
    for mask in (free, ~free):
        paid_orders = orders[mask].sum()
        fee_checks.append(f"{zero_fees[mask].sum() / paid_orders:.2%} at ₹0, "
                          f"mean fee {rupees(fees[mask].sum() / paid_orders)}")
    lines += ["", f"**Delivery fees on delivered night orders.** Free delivery recorded {fee_checks[0]}. "
              f"Control recorded {fee_checks[1]}. Analysis follows the original assignment.",
              "", "Pre-launch purchase participation and account age differed slightly between arms. "
              "The observed baseline differences were all small in standardized units. The sensitivity check below adjusts for them.",
              "", "## Treatment effects", "",
              "Outcomes use delivered orders placed from 00:00 through 03:59:59 IST from 28 September to 22 November. "
              "Conversion is the share of assigned users with at least one delivered night order. Frequency and margin per user include everyone assigned. "
              "AOV is gross GMV divided by orders within each arm.", "",
              "| Outcome | Free delivery | Control | Difference (95% CI) | Holm p |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for label, effect, measure, p_value in zip(
        ("Conversion", "Orders per assigned user", "AOV", "Contribution before store cost per assigned user"),
        family, ("percent", "number", "inr", "inr"), adjusted, strict=True,
    ):
        lines.append(row(label, effect, measure, p_value))

    lines += ["", f"Conversion counts were {int((orders[free] > 0).sum()):,}/{n_free:,} vs "
              f"{int((orders[~free] > 0).sum()):,}/{n_control:,}. Free delivery produced {int(orders[free].sum()):,} "
              f"orders vs {int(orders[~free].sum()):,}, a **{math.expm1(log_rate_ratio.difference):+.2%}** relative frequency lift "
              f"(95% CI {math.expm1(log_rate_ratio.low):+.2%} to {math.expm1(log_rate_ratio.high):+.2%}).",
              "", "**Margin per order.** Before store costs, free delivery averaged "
              f"{rupees(margin_per_order.free)} vs {rupees(margin_per_order.control)}, a difference of "
              f"{signed(margin_per_order.difference, 'inr')} (95% CI {interval(margin_per_order, 'inr')}, "
              f"unadjusted p {margin_order_p}). Allocating the shared {rupees(allocated_total)} "
              f"occupied night store cost by orders on each store-night gives {rupees(loaded_margin.free)} per order "
              f"for free delivery and {rupees(loaded_margin.control)} for control. The arm values describe observed shared capacity. Any idle-night cost remains in the full store-night ledger.",
              "", "**Baseline-adjusted sensitivity.** Separate regressions by arm control for city, account age and pre-launch purchase "
              "participation, order count and GMV. Predictions are standardized to the full roster’s baseline averages. "
              f"Effects were {signed(100 * adjusted_conversion.difference, ' pp')} on conversion "
              f"(95% CI {interval(adjusted_conversion, ' pp', scale=100)}), "
              f"{signed(adjusted_frequency.difference, '', 4)} orders per user "
              f"(95% CI {interval(adjusted_frequency, decimals=4)}), and "
              f"{signed(adjusted_margin.difference, 'inr')} contribution per user "
              f"(95% CI {interval(adjusted_margin, 'inr')}).",
              "", "## Weekly novelty check", "",
              "Weekly frequency uses all assigned users in each arm every week. The 95% intervals in this table are pointwise.", "",
              "| Launch week starting IST | Free delivery | Control | Difference (95% CI) | Relative lift |",
              "| --- | ---: | ---: | ---: | ---: |"]
    starts = ("28 Sep", "5 Oct", "12 Oct", "19 Oct", "26 Oct", "2 Nov", "9 Nov", "16 Nov")
    for date, effect in zip(starts, weekly_effects, strict=True):
        relative_lift_pct = 100 * (effect.free / effect.control - 1)
        lines.append(f"| {date} | {effect.free:.4f} | {effect.control:.4f} | "
                     f"{signed(effect.difference, '', 4)} ({interval(effect, decimals=4)}) | "
                     f"{signed(relative_lift_pct, '%', 2)} |")
    lines += ["", f"The omnibus test of equal effects across weeks gave Wald χ²(7) = {novelty_wald:.2f}, "
              f"p = {p_text(novelty_p)}. The average effect in weeks 1–2 minus weeks 7–8 was "
              f"{signed(early_minus_late.difference, '', 4)} orders per user per week "
              f"(95% CI {interval(early_minus_late, decimals=4)}, p = {p_text(early_minus_late.p_value)}). "
              "Both tests account for the same customers contributing across weeks. The decline is consistent with a launch novelty effect. "
              "Other changes over time could produce the same pattern.",
              "", "## Inference and limits", "",
              "- Two-sided Wald tests use customer-level observations. AOV and contribution per order use the ratio of arm totals with delta-method standard errors clustered by customer. "
              "The four headline p-values use Holm correction. The baseline-adjusted intervals use HC2 standard errors.",
              "- Contribution uses 22% of GMV after discounts plus delivery fees, less rider and packaging costs. The per-user effect measures the change in order economics for the observed, shared store schedule.",
              "- The assignment roster supports user-level conversion. No session or offer-view data are available. "
              "AOV uses orders generated under each policy, so a change can reflect which customers ordered or which orders they placed.",
              "- The two arms share stores and riders. The uncertainty estimates treat customer outcomes as independent across users. "
              "Shared capacity effects could change the impact of an all-user rollout.", ""]
    lines += ["## Four-week paid-pilot uncertainty and refund sensitivity", "",
              "Paid control variable contribution per assigned user includes non-buyers. Project its mean to the whole city for four weeks, multiply by the demand factor and subtract all 112 store-nights per city. The 95% intervals propagate customer-level sampling error in variable contribution and refunds, allowing their covariance. Demand and fixed costs are held fixed.", "",
              "| City | Paid demand | Refund deduction | Contribution | 95% half-width | 95% interval |",
              "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for city, values in pilot.items():
        for case in values["scenarios"]:
            display = lambda key: signed(case[key], "inr", 0)
            lines.append(f"| {city} | {case['demand']:.0%} | {case['leakage']:.0%} | {display('margin')} | "
                         f"±₹{case['half_width']:,.0f} | {display('low')} to {display('high')} |")
    lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_INPUT)
    args = parser.parse_args()
    print(report(*read_experiment(args.data_dir)).rstrip())


if __name__ == "__main__":
    main()
