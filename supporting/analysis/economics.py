"""Shared order ledger and four-week paid-pilot projections."""

import math

DETAIL = """
CREATE TEMP TABLE detail AS
SELECT o.city, o.store_id AS store, o.hour_band AS band, o.customer_id, DATE(o.placed_ist) AS dt,
       o.ist_hour AS hour, a.experiment_group AS arm, o.gmv, o.refunded_gmv AS refund,
       o.discount, o.delivery_fee AS fee, o.delivered_minutes <= o.promised_minutes AS ontime,
       o.delivered_minutes <= 10 AS within10,
       c.gross_margin_on_goods*(o.gmv-o.discount)+o.delivery_fee AS revenue,
       h.rider_cost_per_order AS rider, c.packaging_cost_per_order AS packaging,
       c.gross_margin_on_goods*(o.gmv-o.discount)+o.delivery_fee
           - h.rider_cost_per_order - c.packaging_cost_per_order AS variable
FROM delivered_orders o
JOIN experiment_assignment a USING(customer_id)
CROSS JOIN cost_sheet c JOIN rider_cost_by_hour h ON h.hour=o.ist_hour;

CREATE TEMP TABLE night_pilot AS
SELECT * FROM detail WHERE band='Night' AND dt >= '2026-09-28' AND arm='control';

CREATE TEMP TABLE assigned AS
SELECT c.city, a.experiment_group AS arm, COUNT(*) AS users
FROM experiment_assignment a JOIN customers c USING(customer_id)
GROUP BY c.city, a.experiment_group;
"""


def paid_pilot(db):
    rows = db.execute("""
        WITH per_user AS (
            SELECT city, customer_id, SUM(variable) variable, SUM(refund) refund,
                   COUNT(*) orders, SUM(gmv) gmv
            FROM night_pilot GROUP BY city, customer_id
        ), counts AS (
            SELECT city, SUM(users) population,
                   SUM(CASE WHEN arm='control' THEN users ELSE 0 END) controls
            FROM assigned GROUP BY city
        ), fixed AS (
            SELECT city, SUM(store_cost)/2 cost FROM night_store_costs GROUP BY city
        )
        SELECT city, population, controls, cost, SUM(orders), SUM(gmv), SUM(variable), SUM(refund),
               SUM(variable*variable), SUM(variable*refund), SUM(refund*refund)
        FROM counts JOIN fixed USING(city) JOIN per_user USING(city) GROUP BY city
    """)
    result = {}
    for city, population, controls, cost, orders, gmv, vcm, refund, v2, vr, r2 in rows:
        factor = population / controls / 2
        result[city] = dict(orders=orders * factor, variable=vcm * factor, cost=cost,
                            floor=cost / (vcm * factor), refund_rate=refund / gmv, scenarios=[])
        for demand in (.9, 1.0):
            for leakage in (0, .22, 1):
                amount = vcm - leakage * refund
                squares = v2 - 2 * leakage * vr + leakage**2 * r2
                ci = 1.96 * math.sqrt((squares - amount**2 / controls) / (controls - 1) / controls)
                ci *= population / 2 * demand
                contribution = factor * demand * amount - cost
                result[city]["scenarios"].append(dict(demand=demand, leakage=leakage,
                    margin=contribution, half_width=ci, low=contribution-ci, high=contribution+ci))
    return result
