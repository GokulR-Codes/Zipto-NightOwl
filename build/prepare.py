"""Reconcile v1.1 and prepare the Power BI import tables and decision figures."""

import argparse
import json
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = HERE.parent
SOURCE = HOME / "analysis"
if not SOURCE.is_dir():
    SOURCE = HOME.parent / "zippto_night_owl_analysis"
sys.path.insert(0, str(SOURCE))

from economics import DETAIL, paid_pilot
from run_analysis import DEFAULT_INPUT, build_report, load_csv, load_inputs, validate_inputs

EXPECTED = [
    [(316981,)],
    [(1, "Bengaluru", 32123771.740), (2, "Mumbai", 29164027.49),
     (3, "Gurugram", 17017372.66), (4, "Hyderabad", 16815852.52)],
    [(29343, 173726, 16.89)],
    [("Night", 475.08), ("Day", 575.30)],
    [("Night", 23566, 29343, 80.31), ("Day", 96136, 144383, 66.58)],
    [("Night", 29343, -631513.43, -21.52), ("Day", 144383, 14030313.76, 97.17)],
    [("Hyderabad", -52.14)],
    [(7687, 8968, 85.72)],
    [("Night", 378998.28, 13940154.26, 2.72), ("Day", 1503782.75, 83063651.18, 1.81)],
    [(3702,)], [(102224,)],
    [("free_delivery", 21098, 15754, .746706, 14.85),
     ("control", 20902, 13589, .650129, None)],
]

def read_queries():
    sql = (SOURCE / "analysis.sql").read_text(encoding="utf8")
    setup, *parts = re.split(r"^-- Q(\d+)\. ([^\n]+)\n", sql, flags=re.MULTILINE)
    return setup, list(zip(parts[::3], parts[1::3], parts[2::3], strict=True))


def economics(db):
    query = """
        WITH orders AS (
            SELECT city, band, COUNT(*) AS n, SUM(gmv) gmv, SUM(discount) discount,
                   SUM(fee) fee, SUM(revenue) revenue, SUM(rider) rider, SUM(packaging) pack,
                   SUM(refund) refund
            FROM detail WHERE dt >= '2026-09-28' GROUP BY city, band
        ), fixed AS (
            SELECT city, SUM(store_cost) cost FROM night_store_costs GROUP BY city
        )
        SELECT o.*, COALESCE(f.cost,0)
        FROM orders o LEFT JOIN fixed f ON f.city=o.city AND o.band='Night'
        ORDER BY o.band DESC, o.city
    """
    keys = ("city", "band", "orders", "gross", "discount", "fee", "revenue", "rider", "pack", "refund", "fixed")
    rows = [dict(zip(keys, row, strict=True)) for row in db.execute(query)]
    for row in rows:
        row["margin"] = row["revenue"] - row["rider"] - row["pack"] - row["fixed"]

    for band, total, count, margins in [
        ("Night", -631513.43, 29343, [-1.77, -50.65, -52.14, -9.41]),
        ("Day", 14030313.76, 144383, [96.98, 97.63, 97.14, 97.14]),
    ]:
        subset = [row for row in rows if row["band"] == band]
        assert sum(row["orders"] for row in subset) == count
        assert round(sum(row["margin"] for row in subset), 2) == total
        assert [round(row["margin"] / row["orders"], 2) for row in subset] == margins

    stores = db.execute("""
        WITH fixed AS (
            SELECT store_id, city, COUNT(*) nights, SUM(store_cost) cost
            FROM night_store_costs GROUP BY store_id, city
        ), demand AS (
            SELECT store, COUNT(*) orders, SUM(variable) variable, SUM(refund) refunded,
                   SUM(CASE WHEN arm='control' THEN variable ELSE 0 END) paid,
                   SUM(CASE WHEN arm='control' THEN 1 ELSE 0 END) paid_orders
            FROM detail WHERE dt >= '2026-09-28' AND band='Night' GROUP BY store
        ), sizes AS (
            SELECT city, 1.0*SUM(users)/SUM(CASE WHEN arm='control' THEN users ELSE 0 END) factor
            FROM assigned GROUP BY city
        )
        SELECT f.city, f.store_id, f.nights, f.cost, COALESCE(d.orders,0), COALESCE(d.variable,0)-f.cost,
               COALESCE(d.paid_orders,0)*s.factor, COALESCE(d.paid,0)*s.factor-f.cost, COALESCE(d.refunded,0)
        FROM fixed f JOIN sizes s USING(city) LEFT JOIN demand d ON d.store=f.store_id
        ORDER BY f.city, f.store_id
    """).fetchall()
    assert len(stores) == 16 and sum(row[2] for row in stores) == 896
    assert round(next(row[5] for row in stores if row[1] == "SBEN01"), 2) == 636.62
    assert round(next(row[7] for row in stores if row[1] == "SMUM02"), 2) == 1748.71

    arms = db.execute("""
        SELECT arm, COUNT(*), AVG(fee), AVG(variable), 2300.0 / AVG(variable)
        FROM detail WHERE band='Night' AND dt >= '2026-09-28' GROUP BY arm ORDER BY arm
    """).fetchall()
    assert [round(row[4], 1) for row in arms] == [37.1, 61.7]
    for band, expected in (("Night", -24.36), ("Day", 94.88)):
        subset = [row for row in rows if row["band"] == band]
        adjusted = sum(row["margin"] - .22 * row["refund"] for row in subset) / sum(row["orders"] for row in subset)
        assert round(adjusted, 2) == expected
    return rows, stores, arms


def snapshot(db):
    tables = {}

    def add(name, sql):
        cursor = db.execute(sql)
        tables[name] = [[col[0] for col in cursor.description], cursor.fetchall()]

    add("DimStore", """SELECT store_id AS StoreID, city AS City,
                              CASE WHEN night_enabled='True' THEN 'Yes' ELSE 'No' END AS NightEnabled
                       FROM stores ORDER BY store_id""")
    add("DimDate", """WITH RECURSIVE days(dt, n) AS (
                          SELECT DATE(starts_ist), 0 FROM observation_window
                          UNION ALL SELECT DATE(dt, '+1 day'), n+1 FROM days WHERE n<111)
                     SELECT dt AS Date, DATE(dt, '-'||(n%7)||' days') AS WeekStarting,
                            n/7+1 AS WeekNum, printf('W%02d', n/7+1) AS Week,
                            CASE WHEN n>=56 THEN 'Since launch' ELSE 'Before launch' END AS IsLaunchPeriod
                     FROM days""")
    add("DimHour", """SELECT hour AS Hour, CASE WHEN hour<4 THEN 'Night' ELSE 'Day' END AS HourBand
                     FROM rider_cost_by_hour ORDER BY hour""")
    add("DimExperimentGroup", """SELECT DISTINCT arm AS ExperimentGroup,
                                       CASE WHEN arm='control' THEN 'Control' ELSE 'Free delivery' END AS Assignment
                                  FROM assigned ORDER BY arm""")
    add("FactAssignments", """SELECT city AS City, arm AS ExperimentGroup, users AS AssignedUsers
                              FROM assigned ORDER BY city, arm""")
    add("FactOrders", """
        SELECT dt AS Date, store AS StoreID, hour AS Hour, arm AS ExperimentGroup, COUNT(*) AS OrderCount,
               SUM(ontime) AS OnTimeCount, SUM(within10) AS Within10Count, ROUND(SUM(gmv),2) AS GMV,
               ROUND(SUM(refund),2) AS RefundedGMV, ROUND(SUM(discount),2) AS Discount,
               ROUND(SUM(fee),2) AS DeliveryFee, ROUND(SUM(revenue),4) AS NetRevenue,
               SUM(rider) AS RiderCost, SUM(packaging) AS PackagingCost
        FROM detail GROUP BY dt, store, hour, arm
    """)
    add("FactStoreNights", """SELECT night_date AS Date, store_id AS StoreID,
                                    store_cost AS StoreCost, night_orders AS NightOrders
                             FROM night_store_costs ORDER BY night_date, store_id""")
    add("FactCustomerFrequency", """
        WITH buyer_keys AS (SELECT customer_id, ROW_NUMBER() OVER (ORDER BY customer_id) AS BuyerKey FROM customers)
        SELECT dt AS Date, store AS StoreID, hour AS Hour, arm AS ExperimentGroup,
               BuyerKey, COUNT(*) AS Orders, ROUND(SUM(variable),4) AS VariableCM, ROUND(SUM(refund),2) AS RefundedGMV
        FROM detail JOIN buyer_keys USING(customer_id) GROUP BY dt, store, hour, arm, BuyerKey
    """)
    factors = [[f"{pct}%", pct/100] for pct in range(75, 121, 5)]
    tables["Demand"] = [["Volume", "Factor"], factors]
    tables["Curve"] = [["Level", "Multiplier"], factors]
    tables["Refund"] = [["Scenario", "Leakage"], [["0% · Cost sheet", 0], ["22% · Margin reversal", .22], ["100% · Full write-off", 1]]]
    assert sum(row[4] for row in tables["FactOrders"][1]) == 316981
    assert sum(row[5] for row in tables["FactCustomerFrequency"][1]) == 316981
    assert sum(row[2] for row in tables["FactStoreNights"][1]) == 2060800
    return tables


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_INPUT)
    args = parser.parse_args()
    setup, queries = read_queries()
    with closing(sqlite3.connect(":memory:")) as db:
        load_inputs(db, args.data_dir)
        load_csv(db, args.data_dir / "customers.csv", "customers")
        db.executescript(setup)
        validate_inputs(db)
        answers = [db.execute(query).fetchall() for _, _, query in queries]
        print(answers, flush=True)
        assert answers == EXPECTED, [(i+1, a, b) for i,(a,b) in enumerate(zip(answers,EXPECTED)) if a!=b]
        assert not db.execute("SELECT COUNT(*) FROM delivered_orders JOIN customers USING(customer_id) WHERE delivered_orders.city<>customers.city").fetchone()[0]
        db.executescript(DETAIL)
        rows, stores, arms = economics(db)
        pilot = paid_pilot(db)
        for city,level,expected in [
            ("Bengaluru",1.0,(37715,16499,21217,54214)),
            ("Bengaluru",.9,(8184,14849,-6665,23032)),
            ("Mumbai",1.0,(-3043,15407,-18450,12364)),
        ]:
            case = next(row for row in pilot[city]["scenarios"] if row["demand"]==level and row["leakage"]==0)
            assert tuple(round(case[key]) for key in ("margin","half_width","low","high")) == expected
        service = db.execute("SELECT band, SUM(within10), COUNT(*) FROM detail WHERE dt>='2026-09-28' GROUP BY band").fetchall()
        (HERE / "snapshot.json").write_text(json.dumps(snapshot(db), separators=(",", ":")), encoding="utf8")
        (HERE / "checks.json").write_text(json.dumps(dict(queries=queries, answers=answers, economics=rows,
            stores=stores, arms=arms, pilot=pilot, service=service), indent=2), encoding="utf8")
        report = build_report(db, queries, answers)
    (SOURCE / "answer_table.md").write_text(report, encoding="utf8")
    sql_link = f"../{SOURCE.name}/analysis.sql" if SOURCE.parent != HOME else "analysis/analysis.sql"
    (HOME / "Answers.md").write_text(report.replace("](analysis.sql)", f"]({sql_link})"), encoding="utf8")
    print("Reconciled 12 answers, both bands, 16 stores and the full Power BI snapshot.")


if __name__ == "__main__":
    main()
