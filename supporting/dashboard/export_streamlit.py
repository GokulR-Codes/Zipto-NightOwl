"""Export public dashboard aggregates from the verified local HTML report."""
import base64
import json
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "streamlit"
GROUPS = ["Free delivery", "Control", "Unassigned"]


def export():
    html = (ROOT / "bonus" / "Ask the Data.html").read_text(encoding="utf-8")
    source = json.loads(html.split('id="dashboard-data" type="application/json">', 1)[1].split("</script>", 1)[0])

    def decode(column, dtype="<u4"):
        return np.frombuffer(base64.b64decode(source[column]), dtype=dtype)

    packed = decode("details")
    store_codes = (packed >> 12) & 31
    stores = [store["name"] for store in source["stores"]]
    cities = [source["cities"][store["city"]] for store in source["stores"]]
    orders = pd.DataFrame({
        "week": (packed & 127) // 7 + 1,
        "store": np.take(stores, store_codes),
        "city": np.take(cities, store_codes),
        "band": np.where(((packed >> 7) & 31) < 4, "Night", "Day"),
        "group": np.take(GROUPS, (packed >> 17) & 3),
        "buyer": decode("customers"),
        "gross": decode("gmv") / 100,
        "refund": decode("refunds") / 100,
        "variable": decode("margins", "<f8"),
        "on_time": (packed >> 19) & 1,
    })
    nights = pd.DataFrame(source["occupiedNights"] + source["idleNights"])
    nights["week"] = nights["day"] // 7 + 1
    nights["city"] = np.take(cities, nights["store"])
    nights["store"] = np.take(stores, nights["store"])
    nights["band"] = "Night"
    group_costs = [nights.assign(group="All")]
    weights = dict(zip(source["cities"], source["groupWeightsByCity"]))
    for index, group in enumerate(GROUPS):
        share = nights["city"].map({city: values[index] for city, values in weights.items()})
        group_costs.append(nights.assign(group=group, cost=nights["cost"] * share))
    costs = pd.concat(group_costs, ignore_index=True)

    frames = []
    for period, place, split_band, split_group in product(
        ["Weekly", "Since launch", "All weeks"], ["All", "City", "Store"], [False, True], [False, True]
    ):
        keys = {"All": [], "City": ["city"], "Store": ["city", "store"]}[place].copy()
        keys += ["band"] if split_band else []
        keys += ["group"] if split_group else []
        keys += ["week"] if period == "Weekly" else []
        selection = orders[orders["week"] >= 9] if period == "Since launch" else orders
        selection = selection.assign(total="All")
        keys = keys or ["total"]
        totals = selection.groupby(keys).agg(
            orders=("buyer", "size"), gross=("gross", "sum"),
            refund=("refund", "sum"), variable=("variable", "sum"),
            on_time=("on_time", "sum"),
        )
        counts = selection.groupby([*keys, "buyer"]).size().rename("frequency").reset_index()
        repeat = counts.assign(repeated=counts["frequency"] >= 2).groupby(keys).agg(
            buyers=("buyer", "size"), repeated=("repeated", "sum")
        )
        cost_selection = costs[costs["group"] != "All" if split_group else costs["group"] == "All"]
        if period == "Since launch":
            cost_selection = cost_selection[cost_selection["week"] >= 9]
        fixed = cost_selection.assign(total="All").groupby(keys)["cost"].sum()
        summary = totals.join(repeat).join(fixed, how="outer").fillna(0).reset_index()
        summary["margin"] = summary.pop("variable") - summary.pop("cost")
        summary["period"] = period
        frames.append(summary.drop(columns="total", errors="ignore"))

    public = pd.concat(frames, ignore_index=True).fillna(
        {"city": "All", "store": "All", "band": "All", "group": "All", "week": 0}
    )
    public["week"] = public["week"].astype(int)
    assert not public.duplicated(["period", "week", "city", "store", "band", "group"]).any()
    OUTPUT.mkdir(exist_ok=True)
    public.to_csv(OUTPUT / "metrics.csv", index=False, float_format="%.8f")
    pilot = {city: data["scenarios"] for city, data in source["pilot"].items()}
    experiment = pd.read_csv(ROOT / "supporting" / "validation" / "experiment.csv")
    summary = {"pilot": pilot, "experiment": experiment.to_dict(orient="records")}
    (OUTPUT / "scenarios.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    export()
