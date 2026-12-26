"""Run analysis.sql with Python's built-in SQLite and write the answer table."""

import argparse
import csv
import json
import re
import sqlite3
from pathlib import Path


HERE = Path(__file__).resolve().parent
DEFAULT_INPUT = HERE.parent / "data"
if not DEFAULT_INPUT.exists() and HERE.name != "analysis":
    DEFAULT_INPUT = HERE.parent / "1797833337810-zippto_night_owl_v1.1"


def load_csv(db, path, table):
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source)
        header = next(reader)
        if not all(re.fullmatch(r"[a-z_][a-z_0-9]*", name) for name in header):
            raise ValueError(f"Unexpected column name in {path.name}")
        db.execute(f"CREATE TABLE {table} ({', '.join(header)})")
        placeholders = ", ".join("?" for _ in header)
        db.executemany(f"INSERT INTO {table} VALUES ({placeholders})", reader)


def load_inputs(db, data):
    db.execute("PRAGMA temp_store = MEMORY")
    for filename, table in (
        ("orders.csv", "raw_orders"),
        ("stores.csv", "stores"),
        ("experiment_assignment.csv", "experiment_assignment"),
        ("cost_rider_by_hour.csv", "raw_rider_cost"),
    ):
        load_csv(db, data / filename, table)
    db.execute("CREATE UNIQUE INDEX store_key ON stores(store_id)")
    db.execute("CREATE UNIQUE INDEX assignment_key ON experiment_assignment(customer_id)")
    db.executescript("""
        CREATE UNIQUE INDEX rider_hour ON raw_rider_cost(CAST(hour AS INTEGER));
        CREATE VIEW rider_cost_by_hour AS
        SELECT CAST(hour AS INTEGER) AS hour,
               CAST(rider_cost_per_order AS REAL) AS rider_cost_per_order
        FROM raw_rider_cost;
        CREATE TABLE cost_sheet (
            gross_margin_on_goods REAL, packaging_cost_per_order REAL,
            night_store_cost_per_store_per_night_inr REAL
        );
    """)
    cost = json.loads((data / "cost_sheet.json").read_text(encoding="utf-8-sig"))
    db.execute("""
        INSERT INTO cost_sheet VALUES (
            :gross_margin_on_goods, :packaging_cost_per_order,
            :night_store_cost_per_store_per_night_inr
        )
    """, cost)


def validate_inputs(db):
    checks = {
        "UTC stamps and source labels disagree": """
            SELECT COUNT(*) FROM raw_orders
            WHERE NOT ((source_system = 'legacy_pos' AND SUBSTR(created_at, -1) = 'Z')
                    OR (source_system = 'app' AND SUBSTR(created_at, -1) <> 'Z'))
        """,
        "An order has an invalid timestamp or city": """
            SELECT COUNT(*) FROM normalized_orders
            WHERE placed_ist IS NULL OR city IS NULL
        """,
        "A repeated ID still conflicts after normalization": """
            SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM canonical_orders
        """,
        "A refund is invalid or missing an eligible original order": """
            SELECT COUNT(*) FROM canonical_orders AS r
            LEFT JOIN delivered_orders AS o ON o.order_id = SUBSTR(r.order_id, 1, LENGTH(r.order_id) - 2)
            WHERE r.status = 'REFUNDED' AND r.is_test = 0
              AND (SUBSTR(r.order_id, -2) <> '-R' OR o.order_id IS NULL
                   OR r.gmv >= 0 OR -r.gmv > o.gmv)
        """,
        "An eligible order is outside the observation period or missing SLA data": """
            SELECT COUNT(*) FROM delivered_orders CROSS JOIN observation_window
            WHERE placed_ist < starts_ist OR placed_ist >= ends_ist
               OR promised_minutes IS NULL OR delivered_minutes IS NULL OR customer_id = ''
        """,
        "A delivery is missing an experiment roster row": """
            SELECT COUNT(*) FROM delivered_orders o
            LEFT JOIN experiment_assignment a USING(customer_id)
            WHERE a.customer_id IS NULL
        """,
        "Some order cost inputs are missing": """
            SELECT COUNT(*) FROM order_economics
            WHERE rider_cost IS NULL OR net_revenue IS NULL OR packaging_cost IS NULL
        """,
        "The store-night grid does not reconcile to night orders": """
            SELECT ABS((SELECT COUNT(*) FROM launch_orders WHERE hour_band = 'Night')
                       - (SELECT SUM(night_orders) FROM night_store_costs))
        """,
        "A night order is missing its assignment or predates it": """
            SELECT COUNT(*) FROM launch_orders AS o
            LEFT JOIN experiment_assignment AS a USING (customer_id)
            WHERE o.hour_band = 'Night' AND (a.customer_id IS NULL OR
                  DATETIME(a.assigned_at) IS NULL OR o.placed_ist < DATETIME(a.assigned_at))
        """,
    }
    for message, sql in checks.items():
        affected = db.execute(sql).fetchone()[0]
        if affected != 0:
            raise ValueError(f"{message}: {affected}")


def result_text(answers):
    q1, q2, q3, q4, q5, q6, q7, q8, q9, q10, q11, q12 = answers

    def rupees(value):
        return f"{'−' if value < 0 else ''}₹{abs(value):,.2f}"

    return [
        f"{q1[0][0]:,}",
        "<br>".join(f"{rank}. {city} {rupees(gmv)}" for rank, city, gmv in q2),
        f"{q3[0][2]:.2f}% ({q3[0][0]:,} of {q3[0][1]:,})",
        "<br>".join(f"{band} {rupees(aov)}" for band, aov in q4),
        "<br>".join(f"{band} {pct:.2f}% ({on_time:,} of {n:,})" for band, on_time, n, pct in q5),
        "<br>".join(f"{band} {rupees(per_order)} per order" for band, _, _, per_order in q6),
        "<br>".join(f"{city}, {rupees(per_order)} per night order" for city, per_order in q7),
        f"{q8[0][2]:.2f}% ({q8[0][0]:,} of {q8[0][1]:,} customers)",
        "<br>".join(f"{band} {pct:.2f}%" for band, _, _, pct in q9),
        f"{q10[0][0]:,}",
        f"{q11[0][0]:,}",
        "<br>".join(
            f"{'Free delivery' if group == 'free_delivery' else 'Control'} {rate:.6f} "
            f"({orders:,} orders / {users:,} users)"
            for group, users, orders, rate, _ in q12
        ) + f"<br>Relative lift **{q12[0][4]:+.2f}%**",
    ]


def cleaning_audit(db):
    variant_rows = db.execute("""
        SELECT raw_city, COUNT(*)
        FROM normalized_orders WHERE raw_city <> city GROUP BY raw_city ORDER BY raw_city
    """).fetchall()
    city = db.execute("""
        WITH chosen AS (
            SELECT order_id, MIN(rowid) AS source_row FROM raw_orders GROUP BY order_id
        ), first_copy AS (
            SELECT raw_city, city, status, is_test FROM normalized_orders JOIN chosen USING(source_row)
        )
        SELECT (SELECT COUNT(*) FROM normalized_orders WHERE raw_city <> city),
               SUM(CASE WHEN raw_city <> city THEN 1 ELSE 0 END),
               SUM(CASE WHEN raw_city <> city AND status='DELIVERED' AND NOT is_test THEN 1 ELSE 0 END)
        FROM first_copy
    """).fetchone()
    bad_city = db.execute("SELECT COUNT(*) FROM normalized_orders WHERE city IS NULL").fetchone()[0]
    duplicates = dict(db.execute("""
        SELECT CASE WHEN is_test THEN 'test' ELSE status END, COUNT(*) - COUNT(DISTINCT order_id)
        FROM normalized_orders GROUP BY 1
    """))
    columns = [row[1] for row in db.execute("PRAGMA table_info(raw_orders)")]
    exact = db.execute(f"""
        SELECT (SELECT COUNT(*) FROM raw_orders) - COUNT(*)
        FROM (SELECT DISTINCT {', '.join(columns)} FROM raw_orders)
    """).fetchone()[0]
    blanks = dict(db.execute("""
        SELECT status, COUNT(*) FROM raw_orders WHERE NULLIF(delivered_minutes,'') IS NULL GROUP BY status
    """))
    timezone = db.execute("""
        WITH first_copy AS (
            SELECT order_id, MIN(source_row) AS source_row FROM normalized_orders
            WHERE status='DELIVERED' AND NOT is_test GROUP BY order_id
        ), paired AS (
            SELECT n.placed_ist AS actual, n.unshifted_time AS naive
            FROM first_copy f JOIN normalized_orders n USING(source_row)
        )
        SELECT SUM(CASE WHEN TIME(actual)<'04:00:00' AND TIME(naive)>='04:00:00' THEN 1 ELSE 0 END),
               SUM(CASE WHEN TIME(actual)>='04:00:00' AND TIME(naive)<'04:00:00' THEN 1 ELSE 0 END),
               SUM(CASE WHEN actual<launch_ist AND TIME(naive)<'04:00:00' THEN 1 ELSE 0 END),
               SUM(CASE WHEN actual>=launch_ist AND naive<launch_ist THEN 1 ELSE 0 END),
               SUM(CASE WHEN naive>=launch_ist THEN 1 ELSE 0 END),
               SUM(CASE WHEN naive>=launch_ist AND TIME(naive)<'04:00:00' THEN 1 ELSE 0 END),
               SUM(CASE WHEN actual>=launch_ist THEN 1 ELSE 0 END),
               SUM(CASE WHEN actual>=launch_ist AND TIME(actual)<'04:00:00' THEN 1 ELSE 0 END)
        FROM paired CROSS JOIN observation_window
    """).fetchone()
    early = dict(db.execute("""
        SELECT source_system, SUM(CASE WHEN TIME(placed_ist)<'06:00:00' THEN 1 ELSE 0 END)
        FROM normalized_orders CROSS JOIN observation_window
        WHERE placed_ist<launch_ist AND status='DELIVERED' AND NOT is_test GROUP BY source_system
    """))
    refunds = db.execute("""
        SELECT COUNT(*), SUM(CASE WHEN -r.gmv=o.gmv THEN 1 ELSE 0 END),
               SUM(CASE WHEN -r.gmv<o.gmv THEN 1 ELSE 0 END),
               SUM(CASE WHEN r.placed_ist=DATETIME(o.placed_ist,'+6 hours') THEN 1 ELSE 0 END),
               SUM(CASE WHEN (TIME(r.placed_ist)<'04:00:00')<>(TIME(o.placed_ist)<'04:00:00') THEN 1 ELSE 0 END),
               SUM(CASE WHEN (r.placed_ist>=launch_ist)<>(o.placed_ist>=launch_ist) THEN 1 ELSE 0 END),
               SUM(CASE WHEN r.placed_ist>=launch_ist AND TIME(r.placed_ist)<'04:00:00' THEN -r.gmv ELSE 0 END),
               SUM(CASE WHEN o.order_id IS NULL THEN 1 ELSE 0 END)
        FROM canonical_orders r
        LEFT JOIN delivered_orders o ON o.order_id=SUBSTR(r.order_id,1,LENGTH(r.order_id)-2)
        CROSS JOIN observation_window WHERE r.status='REFUNDED' AND NOT r.is_test
    """).fetchone()
    assert city == (102359, 101238, 95247) and bad_city == 0, (city, bad_city)
    assert duplicates == {"DELIVERED": 3461, "REFUNDED": 123, "CANCELLED": 101, "test": 17}
    assert exact == 1133 and blanks == {"CANCELLED": 8793, "REFUNDED": 10128}
    assert timezone == (8835, 6767, 3438, 171, 173555, 23837, 173726, 29343)
    assert early == {"app": 0, "legacy_pos": 0}
    assert (*refunds[:6], refunds[-1]) == (10005, 66, 9939, 10005, 4303, 33, 0)
    missed, entered, early_false, crossed, before_n, before_night, after_n, after_night = timezone
    variant_counts = dict(variant_rows)
    variant_groups = (
        ("Trailing whitespace (20,665 rows)", ("bengaluru ", "hyderabad ")),
        ("Case variants", ("mumbai", "gurugram")),
        ("Aliases", ("Bombay", "Bangalore", "BLR", "Gurgaon", "Hyd")),
    )
    variant_text = ". ".join(
        f"{label} accounted for " + ", ".join(f"'{name}' {variant_counts[name]:,}" for name in names)
        for label, names in variant_groups
    )
    gross_night = db.execute("SELECT SUM(gmv) FROM launch_orders WHERE hour_band='Night'").fetchone()[0]
    return [
        f"**Clock audit.** Apply +330 minutes to 102,224 raw UTC-stamped legacy_pos rows. Comparing each delivered order’s first raw copy with its cleaned timestamp, {missed:,} orders would falsely miss Night and {entered:,} would falsely enter it without the shift. Of these, {early_false:,} pre-launch orders would falsely appear at night. The shift also moves {crossed:,} orders across the launch cutoff. Night share changes from {before_night/before_n:.2%} ({before_night:,} / {before_n:,}) to {after_night/after_n:.2%} ({after_night:,} / {after_n:,}). Before launch between 00:00 and 05:59, app has 0 and UTC-adjusted legacy_pos has 0 delivered orders, corroborating the app clock as IST.",
        f"**City standardization.** {city[0]:,} raw rows have non-canonical spelling. On the first raw copy of each canonical ID, {city[1]:,} have non-canonical spelling, including {city[2]:,} eligible delivered IDs. {variant_text}. The normalized key agrees with the store-city dimension on all rows ({bad_city} mismatches).",
        f"**Duplicates and SLA nulls.** The 3,702 discarded rows include {duplicates['DELIVERED']:,} delivered non-test, {duplicates['REFUNDED']:,} refunded non-test, {duplicates['CANCELLED']:,} cancelled non-test and {duplicates['test']:,} test rows. There are {exact:,} exact copies and {sum(duplicates.values())-exact:,} additional cross-system/spelling copies. Blank delivered_minutes appears on {sum(blanks.values()):,} raw rows ({blanks['CANCELLED']:,} cancelled and {blanks['REFUNDED']:,} refunded), with 0 blanks on delivered rows.",
        f"**Refund attribution.** All {refunds[0]:,} canonical non-test refund IDs end in -R ({refunds[1]:,} full, {refunds[2]:,} partial, 0 orphans). Each refund is dated exactly six hours after the purchase. The offset moves {refunds[4]:,} refunds across Day/Night and {refunds[5]:,} across launch. Grouping refund amounts on the refund clock would report Night refund share of {refunds[6]/gross_night:.2%}. Linking by order_id to the purchase timestamp and store city gives 2.72%.",
    ]


def build_report(db, queries, answers):
    raw, fixed = db.execute("""
        SELECT COUNT(*), SUM(raw_city <> city) FROM normalized_orders
    """).fetchone()
    tests, cancelled, refunds = db.execute("""
        SELECT SUM(is_test), SUM(status = 'CANCELLED' AND is_test = 0),
               SUM(status = 'REFUNDED' AND is_test = 0)
        FROM canonical_orders
    """).fetchone()
    nights, store_nights, empty_nights, total_cost, empty_cost = db.execute("""
        SELECT COUNT(DISTINCT night_date), COUNT(*), SUM(night_orders = 0),
               SUM(store_cost), SUM(CASE WHEN night_orders = 0 THEN store_cost ELSE 0 END)
        FROM night_store_costs
    """).fetchone()
    lines = [
        "# Zippto Night Owl answer table",
        "",
        "The full 16-week observation window runs from 3 August through 22 November 2026 IST, inclusive. Since launch covers 28 September through 22 November 2026 IST. Night is 00:00 inclusive through 04:00 exclusive IST. Values use the cleaned delivered orders unless the question calls for a raw count.",
        "",
        "Queries below require the tables and views defined by the SQLite setup in analysis.sql. Their aggregations use standard SQL CASE expressions. Q6 follows the literal cost sheet. At 22% refund leakage, contribution per order is −₹24.36 Night and ₹94.88 Day.",
        "",
        "| # | Business question | Answer | SQL query |",
        "| --- | --- | --- | --- |",
    ]
    for (number, title, query), answer in zip(queries, result_text(answers), strict=True):
        inline_query = " ".join(query.split())
        lines.append(f"| {number} | {title} | {answer} | `{inline_query}` |")

    lines.extend([
        "",
        "## Definitions and checks",
        "",
        f"- **Row reconciliation.** The {raw:,} raw rows reconcile to {answers[0][0][0]:,} delivered orders after removing {answers[9][0][0]:,} duplicate rows, excluding {tests:,} deduplicated test rows and {cancelled:,} other cancelled rows, and keeping {refunds:,} refund rows as adjustments. Repeated IDs agreed after city and timestamp normalization.",
        *(f"- {note}" for note in cleaning_audit(db)),
        "- **Refunds and platform revenue.** The refund row’s `-R` suffix links it to the original order. Q2 and Q9 attribute its amount to the original purchase’s city and IST hour band. Q4 uses gross GMV. Q6 and Q7 use platform revenue, defined as 22% × (GMV − discount) + delivery fee. Night contribution includes the night-store charge. Day contribution has no night-store allocation.",
        "- **Service.** Q5 uses each period’s promised time (15 minutes at night and 10 minutes by day). The dashboard compares both periods at a common 10-minute cutoff.",
        f"- **Store costs.** The analysis charges ₹{total_cost:,.2f} across {store_nights:,} enabled store-nights over {nights} nights, including ₹{empty_cost:,.2f} for {empty_nights} store-nights with no delivered night orders. The full charge rolls up to the night and city contribution margins.",
        "- **Experiment.** Assignment was dated 28 September 2026 for both groups. The control group paid ₹25. Each denominator includes every assigned user in the group, including users with zero delivered night orders. Q12 pools all eight weeks and uses unrounded group rates. The dashboard shows weekly lift with 95% intervals.",
        "",
        "## Reproduce",
        "",
        "Run from the analysis folder with Python 3.10 or later. The runner loads the source files, runs the setup and all 12 queries in [analysis.sql](analysis.sql), validates the joins and reconciliations, and rewrites this table.",
        "",
        "```powershell",
        "python run_analysis.py",
        "```",
        "",
    ])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_INPUT)
    args = parser.parse_args()
    sql = (HERE / "analysis.sql").read_text(encoding="utf-8")
    setup, *question_parts = re.split(r"^-- Q(\d+)\. ([^\n]+)\n", sql, flags=re.MULTILINE)
    queries = list(zip(question_parts[::3], question_parts[1::3], question_parts[2::3], strict=True))
    if [number for number, _, _ in queries] != [str(i) for i in range(1, 13)]:
        raise ValueError("Expected exactly one query per question in numerical order")

    with sqlite3.connect(":memory:") as db:
        load_inputs(db, args.data_dir)
        db.executescript(setup)
        validate_inputs(db)
        answers = [db.execute(query).fetchall() for _, _, query in queries]
        report = build_report(db, queries, answers)
    output = HERE / "answer_table.md"
    output.write_text(report, encoding="utf-8")
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
