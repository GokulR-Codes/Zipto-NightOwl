"""Read-only checks for the generated Night Owl project. Run after report.py."""
import argparse
import base64
import csv
import json
import math
import re
import sqlite3
import statistics
import sys
import zlib
from collections import Counter, defaultdict
from contextlib import closing
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = HERE.parent
PROJECT = HOME / "Project"
sys.path.insert(0, str(HOME / "analysis"))
from economics import DETAIL, paid_pilot


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def raw_reference(source, checks):
    """Rebuild the analysis ledger in memory without executing either file-writing pipeline."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("PRAGMA temp_store=MEMORY")
        for name, table in [("orders", "raw_orders"), ("customers", "customers"), ("stores", "stores"),
                            ("experiment_assignment", "experiment_assignment"), ("cost_rider_by_hour", "rider_cost_by_hour")]:
            with (source / f"{name}.csv").open(encoding="utf-8-sig", newline="") as f:
                rows = csv.reader(f)
                fields = next(rows)
                assert all(re.fullmatch("[a-z_0-9]+", field) for field in fields)
                types = [" REAL" if table == "rider_cost_by_hour" else " TEXT" for _ in fields]
                db.execute(f"CREATE TABLE {table} ({','.join(k+t for k,t in zip(fields,types))})")
                db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' for _ in fields)})", rows)
        cost = load(source / "cost_sheet.json")
        db.execute("""CREATE TABLE cost_sheet AS SELECT :gross_margin_on_goods gross_margin_on_goods,
            :packaging_cost_per_order packaging_cost_per_order,
            :night_store_cost_per_store_per_night_inr night_store_cost_per_store_per_night_inr""", cost)
        db.executescript("""
            CREATE UNIQUE INDEX assignment_key ON experiment_assignment(customer_id);
            CREATE UNIQUE INDEX store_key ON stores(store_id);
            CREATE UNIQUE INDEX customer_key ON customers(customer_id);
        """)
        sql = (HOME / "analysis/analysis.sql").read_text(encoding="utf-8")
        setup, *queries = re.split(r"^-- Q\d+\. .+\n", sql, flags=re.M)
        db.executescript(setup)
        assert len(queries) == len(checks["answers"]) == 12
        for i, (query, answer) in enumerate(zip(queries, checks["answers"]), 1):
            assert [list(row) for row in db.execute(query)] == answer, f"Q{i}"
        db.executescript(DETAIL)
        reference = paid_pilot(db)
        print("Raw SQL Q1-Q12 matched checks.json. Rebuilt economics.paid_pilot() in memory.")
        return cost["night_store_cost_per_store_per_night_inr"], reference


def model_data():
    model = load(PROJECT / "Night Owl.SemanticModel/model.bim")["model"]
    columns, data, dax = {}, {}, {}
    for table in model["tables"]:
        name = table["name"]
        columns[name] = [f["name"] for f in table["columns"]]
        measures = table.get("measures", [])
        names = columns[name] + [m["name"] for m in measures]
        assert len(names) == len(set(n.casefold() for n in names))
        dax.update({m["name"]: m["expression"] for m in measures})
        source = table["partitions"][0]["source"]["expression"][1]
        blob = re.search(r'Binary.FromText\("([^"]+)"', source)[1]
        data[name] = json.loads(zlib.decompress(base64.b64decode(blob, validate=True), -15))
        assert all(len(row) == len(columns[name]) for row in data[name])
    for name, formula in dax.items():
        assert formula.count("(") == formula.count(")"), name
        for table, field in re.findall(r"(\w*)\[([^\]]+)\]", formula):
            if table:
                assert field in columns[table], (name, table, field)
            else:
                assert field in dax or f'"{field}"' in formula, (name, field)
    width = re.sub(r"\s+", "", dax["Pilot interval width"])
    # WEIGHT is reserved by the Desktop DAX parser.
    assert not re.search(r"\bVAR\s+Weight\b", dax["Pilot interval width"], re.I)
    assert ('CALCULATETABLE(ADDCOLUMNS(SUMMARIZE(FactCustomerFrequency,FactCustomerFrequency[BuyerKey]),'
            '"NetValue",CALCULATE(SUM(FactCustomerFrequency[VariableCM]))-Leak*CALCULATE(SUM(FactCustomerFrequency[RefundedGMV]))),'
            'REMOVEFILTERS(DimExperimentGroup),DimExperimentGroup[ExperimentGroup]="control",'
            'KEEPFILTERS(DimDate[IsLaunchPeriod]="Sincelaunch"),KEEPFILTERS(DimHour[HourBand]="Night"))') in width
    assert "[Selected night hours] / 4" in dax["Fixed cost per store-night"]
    assert "AVERAGE(FactStoreNights[StoreCost])" in dax["Fixed cost per store-night"]
    assert "IF([Store-nights] > 0" in dax["Actual density"]
    assert "SELECTEDVALUE(Refund[Leakage], 0) * [Refunded GMV]" in dax["Refund-adjusted variable contribution"]
    for arm in ("Paid", "Free"):
        assert "NOT ISFILTERED(DimStore[StoreID])" in dax[f"{arm} users"]
        for metric in ("/ user", "CM / user"):
            assert "N > 0 && [Store-nights] > 0" in dax[f"{arm} {metric}"]
        assert "[Refund-adjusted variable CM / order]" in dax[f"{arm} adjusted variable CM / order"]
        assert dax[f"{arm} break-even"] == f"DIVIDE([Fixed cost per store-night], [{arm} adjusted variable CM / order])"
    assert dax["Paid-scaled 8-week CM"] == "IF([Pilot reference days] > 0, 2 * ([Pilot variable after refunds] - [Pilot fixed cost]))"
    for page in ("Decision", "Service", "Economics"):
        assert dax[page+" readout"].startswith('IF(ISBLANK([Orders]) || [Orders] = 0, "No delivered orders match the selected filters.",')
    print(f"Decoded {len(data)} embedded tables and checked {len(dax)} measure names, references and targeted expressions.")
    return columns, dax, data


def close(actual, expected):
    assert math.isclose(actual, expected, abs_tol=1e-6, rel_tol=0), (actual, expected)


def reconcile(data, charge, reference, checks):
    dates = {d: w for d, _, _, w, period in data["DimDate"] if period == "Since launch"}
    city = {s: c for s, c, _ in data["DimStore"]}
    nights = {h for h, band in data["DimHour"] if band == "Night"}
    leaks = [value for _, value in data["Refund"]]
    assert len(dates) == 56 and nights == set(range(4)) and leaks == [0, .22, 1]
    population, controls, fixed, weekly = Counter(), Counter(), Counter(), Counter()
    for c, arm, n in data["FactAssignments"]:
        population[c] += n
        if arm == "control":
            controls[c] += n
    for date, s, cost, _ in data["FactStoreNights"]:
        assert date in dates and cost == charge
        fixed[s] += cost
    assert len(fixed) == 16 and "SBEN04" not in fixed
    buyers = defaultdict(lambda: defaultdict(list))
    for d, s, h, arm, user, _, cm, refund in data["FactCustomerFrequency"]:
        if d in dates and h in nights and arm == "control":
            buyers[city[s]][user].append((cm, refund))
    # Calculate sample SD directly, including assigned controls with no purchases.
    # economics.paid_pilot() instead combines three second moments.
    cases = 0
    for c, users in buyers.items():
        cost = sum(v for s, v in fixed.items() if city[s] == c) * 28 / len(dates)
        scenarios = [{(r["demand"], r["leakage"]): r for r in src[c]["scenarios"]}
                     for src in (reference, checks["pilot"])]
        for leak in leaks:
            net = [math.fsum(cm - leak * refund for cm, refund in rows) for rows in users.values()]
            net.extend([0] * (controls[c] - len(net)))
            assert len(net) == controls[c]
            for demand in (.9, 1.0):
                scale = population[c] * demand * 28 / len(dates)
                margin = scale * statistics.mean(net) - cost
                width = 1.96 * scale * statistics.stdev(net) / math.sqrt(len(net))
                results = dict(margin=margin, half_width=width, low=margin-width, high=margin+width)
                for src in scenarios:
                    for key, value in results.items():
                        close(value, src[demand, leak][key])
                if c == "Bengaluru" and demand == 1 and leak == 0:
                    print("Bengaluru at 100%, 0%:", {k: round(v, 4) for k,v in results.items()})
                    assert list(map(round, results.values())) == [37715, 16499, 21217, 54214]
                cases += 1
    assert cases == 24
    print("All 24 city/demand/refund cases matched both references to 0.000001 INR.")
    arms, paid = defaultdict(list), Counter()
    for d, s, h, arm, n, _, _, _, refund, _, _, revenue, rider, pack in data["FactOrders"]:
        if d not in dates:
            continue
        weekly[dates[d]] += n
        if h in nights:
            assert s in fixed
            cm = revenue - rider - pack
            arms[arm].append((n, cm, refund))
            if arm == "control":
                paid[s] += cm
    assert sum(weekly.values()) == checks["answers"][2][0][1]
    for arm, expected in [("control", [37.1, 38.9, 46.9]), ("free_delivery", [61.7, 66.8, 94.3])]:
        counts, variable, refunded = map(math.fsum, zip(*arms[arm]))
        thresholds = [round(charge * counts / (variable-leak*refunded), 1) for leak in leaks]
        assert thresholds == expected, thresholds
        print(arm, "break-even:", thresholds)
    scaled = {s: 2 * (paid[s] * population[city[s]] / controls[city[s]] - fixed[s]) * 28 / len(dates)
              for s in fixed}
    for row in checks["stores"]:
        close(scaled[row[1]], row[7])
    assert [round(scaled[s], 2) for s in ("SBEN01", "SMUM02")] == [23272.53, 1748.71]
    print("All 16 stores matched. Top five:", [(s, round(scaled[s], 2)) for s in sorted(scaled, key=scaled.get, reverse=True)[:5]])


def report_checks(columns, dax):
    docs = {p: load(p) for p in PROJECT.rglob("*") if p.suffix in {".json", ".pbip", ".pbir", ".pbism"} and ".pbi" not in p.parts}
    pages = PROJECT / "Night Owl.Report/definition/pages"
    order = docs[pages/"pages.json"]["pageOrder"]
    assert len(order) == 5
    count = 0
    def prop(obj, name):
        return obj["properties"][name]["expr"]["Literal"]["Value"]

    def field_ref(field):
        kind, spec = next(iter(field.items()))
        entity, field = spec["Expression"]["SourceRef"]["Entity"], spec["Property"]
        if kind == "Measure":
            assert entity == "FactOrders" and field in dax
        else:
            assert kind == "Column" and field in columns[entity]
        return f"{entity}.{field}"

    for i, page in enumerate(order, 1):
        root = pages / page
        meta = docs[root/"page.json"]
        assert (meta["width"], meta["height"]) == (1320, 900)
        boxes, titles = [], {}
        for path in (root/"visuals").glob("*/visual.json"):
            doc = docs[path]
            assert doc["name"] == path.parent.name
            visual, box = doc["visual"], doc["position"]
            x, y, w, h = (box[k] for k in ("x","y","width","height"))
            assert 0 <= x < x+w <= 1320 and 0 <= y < y+h <= 900
            boxes.append((x,y,x+w,y+h))
            props, query = visual["objects"], visual["query"]
            roles = {}
            for role, state in query["queryState"].items():
                roles[role] = [field_ref(p["field"]) for p in state["projections"]]
                assert roles[role] == [p["queryRef"] for p in state["projections"]]
            sort = [(field_ref(s["field"]), s["direction"]) for s in query.get("sortDefinition", {}).get("sort", [])]
            title = prop(visual["visualContainerObjects"]["title"][0], "text").strip("'")
            titles[title] = roles
            if title == "Weekly delivered orders":
                assert prop(props["valueAxis"][0], "start") == "0D"
            if title == "Refund deduction":
                assert roles["Values"] == ["Refund.Scenario"] and prop(props["selection"][0], "singleSelect") == "true"
            if visual["visualType"] == "tableEx":
                assert [p["selector"]["metadata"] for p in props["columnWidth"]] == roles["Values"]
                assert sum(int(prop(p,"value")[:-1]) for p in props["columnWidth"]) <= w
                if i in (2,3,5):
                    assert prop(props["columnHeaders"][0], "wordWrap") == "false"
                    rows = 9 if i != 5 else (16 if "DimStore.StoreID" in roles["Values"] else 5)
                    pad = int(prop(props["grid"][0], "rowPadding")[:-1])
                    assert h >= 85 + rows * (21 + 2*pad)
                    assert prop(props["total"][0], "totals") == ("false" if rows == 16 else "true")
                    if rows == 16:
                        assert sort == [("FactOrders.Paid-scaled 8-week CM", "Descending")]
            count += 1
        for a, b in combinations(boxes, 2):
            assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (i, a, b)
        if i == 1:
            assert "Weekly delivered orders" in titles
        if i in (3,5):
            assert "Refund deduction" in titles
        if i == 3:
            metric = "FactOrders.Refund-adjusted CM / order"
            assert titles["Margin / order"]["Values"] == [metric]
            assert metric in next(r["Values"] for t,r in titles.items() if t.startswith("Unit economics"))
            assert titles["Orders per store-night and break-even"]["Y"] == [
                "FactOrders.Actual density","FactOrders.Paid break-even","FactOrders.Free break-even"]
        if i == 4:
            assert titles["Variable contribution per assigned user"]["Category"] == ["DimStore.City","DimHour.Hour","DimDate.Date"]
        if i == 5:
            assert any(t.startswith("Night store economics") for t in titles)
    print(f"Parsed {len(docs)} project files plus model.bim. Checked {count} visual bindings, sorting and geometry.")


if __name__ == "__main__":
    default = HOME / "data"
    if not default.is_dir():
        default = HOME.parent.parent / "1797833337810-zippto_night_owl_v1.1"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=default)
    args = parser.parse_args()
    columns, dax, data = model_data()
    report_checks(columns, dax)
    checks = load(HERE / "checks.json")
    charge, reference = raw_reference(args.data_dir, checks)
    reconcile(data, charge, reference, checks)
