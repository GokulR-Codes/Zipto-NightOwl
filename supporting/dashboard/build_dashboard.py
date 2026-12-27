"""Build the self-contained Night Owl dashboard from the supplied v1.1 files."""

import argparse
import base64
import json
import math
import sqlite3
import sys
from array import array
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path


HERE = Path(__file__).resolve().parent
ANALYSIS = HERE.parent / "analysis"
sys.path.insert(0, str(ANALYSIS if ANALYSIS.is_dir() else HERE.parent))
from run_analysis import DEFAULT_INPUT, load_csv, load_inputs, validate_inputs  # noqa: E402
from economics import DETAIL, paid_pilot  # noqa: E402
from bonus_analysis import calculate_bonus  # noqa: E402


def encode(values):
    if sys.byteorder != "little":
        values.byteswap()
    return base64.b64encode(values.tobytes()).decode("ascii")


def reconcile_pilot(pilot, data_dir):
    checks_path = HERE.parent / "build" / "checks.json"
    if not checks_path.exists():
        return pilot
    expected = json.loads(checks_path.read_text(encoding="utf-8")).get("pilot")
    if not expected:
        return pilot
    # Cross-check when building from the same dataset; raise on drift.
    if data_dir.resolve() != DEFAULT_INPUT.resolve() and not data_dir.name.startswith("1797833337810-"):
        return pilot
    if set(pilot) != set(expected):
        raise ValueError("Computed paid-pilot cities do not match build/checks.json")
    for city, actual in pilot.items():
        ref = expected[city]
        for key in ("orders", "variable", "cost", "floor", "refund_rate"):
            if not math.isclose(actual[key], ref[key], rel_tol=1e-9, abs_tol=1e-6):
                raise ValueError(f"Paid-pilot {city}.{key} differs from build/checks.json")
        if len(actual["scenarios"]) != len(ref["scenarios"]):
            raise ValueError(f"Paid-pilot {city} scenario count differs from build/checks.json")
        for row_a, row_b in zip(actual["scenarios"], ref["scenarios"]):
            for key in ("demand", "leakage", "margin", "half_width", "low", "high"):
                if not math.isclose(row_a[key], row_b[key], rel_tol=1e-9, abs_tol=1e-6):
                    raise ValueError(f"Paid-pilot {city} scenario {key} differs from build/checks.json")
    return expected


def dashboard_data(data_dir):
    setup = (Path(sys.path[0]) / "analysis.sql").read_text(encoding="utf-8").split("-- Q1.", 1)[0]
    with closing(sqlite3.connect(":memory:")) as db:
        load_inputs(db, data_dir)
        load_csv(db, data_dir / "customers.csv", "customers")
        db.executescript(setup)
        validate_inputs(db)
        db.execute("CREATE UNIQUE INDEX store_night_key ON night_store_costs(store_id, night_date)")
        db.execute("CREATE UNIQUE INDEX bonus_customer_key ON customers(customer_id)")
        bonus = calculate_bonus(db)
        db.executescript(DETAIL)
        pilot = reconcile_pilot(paid_pilot(db), data_dir)

        start, launch, end = (date.fromisoformat(value) for value in db.execute("""
            SELECT DATE(starts_ist), DATE(launch_ist), DATE(ends_ist) FROM observation_window
        """).fetchone())
        days = (end - start).days
        city_names = [city for (city,) in db.execute("SELECT DISTINCT city FROM stores ORDER BY city")]
        stores = [{"name": name, "city": city_names.index(city), "nightEnabled": night_enabled == "True"}
                  for name, city, night_enabled in db.execute("SELECT store_id, city, night_enabled FROM stores ORDER BY store_id")]
        store_indices = {store["name"]: index for index, store in enumerate(stores)}
        groups = ["free_delivery", "control"]
        assignment_counts = dict(db.execute("""
            SELECT experiment_group, COUNT(*) FROM experiment_assignment GROUP BY experiment_group
        """))
        if set(groups) != set(assignment_counts) or len(stores) > 32 or days > 128:
            raise ValueError("The input is outside the dashboard's supported date, store or assignment ranges")
        assigned_by_city = {city: dict.fromkeys(groups, 0) for city in city_names}
        for city, group, count in db.execute("""
            SELECT c.city, a.experiment_group, COUNT(*)
            FROM customers c JOIN experiment_assignment a USING(customer_id) GROUP BY 1,2
        """):
            assigned_by_city[city][group] = count
        assigned_by_city = [[assigned_by_city[city][group] for group in groups] for city in city_names]
        roster = db.execute("SELECT customer_id, city FROM customers ORDER BY customer_id").fetchall()
        customers = {customer: key for key, (customer, _) in enumerate(roster)}
        buyer_cities = array("B", (city_names.index(city) for _, city in roster))

        rows = db.execute("""
            SELECT o.customer_id, a.experiment_group, o.store_id,
                   CAST(JULIANDAY(DATE(o.placed_ist)) - JULIANDAY(DATE(w.starts_ist)) AS INTEGER) AS day,
                   o.ist_hour, o.delivered_minutes <= o.promised_minutes AS on_time,
                   o.gmv, o.refunded_gmv,
                   c.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee
                       - h.rider_cost_per_order - c.packaging_cost_per_order AS order_margin
            FROM delivered_orders AS o CROSS JOIN observation_window AS w CROSS JOIN cost_sheet AS c
            JOIN rider_cost_by_hour AS h ON h.hour = o.ist_hour
            LEFT JOIN experiment_assignment AS a ON a.customer_id = o.customer_id
        """)
        details, customer_keys = array("I"), array("I")
        gmv, refunds, margin = array("I"), array("I"), array("d")
        for customer, group, store, day, hour, on_time, gross, refund, variable_margin in rows:
            # Bits 0–6 day, 7–11 hour, 12–16 store, 17–18 assignment, 19 on time.
            arm = groups.index(group) if group in groups else 2
            details.append(day | hour << 7 | store_indices[store] << 12 | arm << 17 | on_time << 19)
            customer_keys.append(customers[customer])
            gmv.append(round(gross * 100))
            refunds.append(round(refund * 100))
            margin.append(variable_margin)

        store_nights = [{"store": store_indices[store], "day": (date.fromisoformat(night) - start).days,
                         "cost": cost, "idle": orders == 0} for store, night, cost, orders in db.execute("""
            SELECT store_id, night_date, store_cost, night_orders FROM night_store_costs
        """)]
        store_total, = db.execute("SELECT SUM(store_cost) FROM night_store_costs").fetchone()
        expected_orders, = db.execute("SELECT COUNT(*) FROM delivered_orders").fetchone()
        duplicates, utc = db.execute("""
            SELECT COUNT(*) - (SELECT COUNT(*) FROM canonical_orders),
                   SUM(SUBSTR(created_at, -1) = 'Z') FROM raw_orders
        """).fetchone()
        if len(details) != expected_orders or not math.isclose(
            sum(night["cost"] for night in store_nights), store_total, abs_tol=0.005
        ):
            raise ValueError("Dashboard order counts or store costs do not reconcile to the source analysis")

    return {
        "cities": city_names,
        "stores": stores,
        "customerCount": len(customers),
        "assignedByCity": assigned_by_city,
        "groupWeightsByCity": [[total / sum(row) for total in row] + [0] for row in assigned_by_city],
        "buyerCities": encode(buyer_cities),
        "cleanup": {"duplicates": duplicates, "utc": utc},
        "bonus": bonus,
        "pilot": pilot,
        "days": [(start + timedelta(days=index)).isoformat() for index in range(days)],
        "launchDay": (launch - start).days,
        "idleNights": [night for night in store_nights if night["idle"]],
        "occupiedNights": [night for night in store_nights if not night["idle"]],
        "details": encode(details),
        "customers": encode(customer_keys),
        "gmv": encode(gmv),
        "refunds": encode(refunds),
        "margins": encode(margin),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_INPUT)
    args = parser.parse_args()
    template = (HERE / "dashboard.template.html").read_text(encoding="utf-8")
    chat = (HERE / "ask_data.js").read_text(encoding="utf-8")
    data = json.dumps(dashboard_data(args.data_dir), ensure_ascii=False, separators=(",", ":"))
    # Keep the embedded JSON inside its script element if a future label contains '<'.
    output = HERE.parents[1] / "bonus" / "Ask the Data.html"
    output.parent.mkdir(exist_ok=True)
    document = template.replace("<!-- DASHBOARD_DATA -->", data.replace("<", r"\u003c"))
    output.write_text(document.replace("<!-- ASK_DATA_SCRIPT -->", chat), encoding="utf-8")
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
