"""Validate the final Night Owl artifacts and assemble the submission archive."""
import json
import math
import re
import subprocess
import zipfile
from pathlib import Path

import pymupdf as fitz

HERE=Path(__file__).resolve().parent
HOME=HERE.parent
SOURCE=HOME/"analysis"
if not SOURCE.exists():
    SOURCE=HOME.parent/"zippto_night_owl_analysis"
PDF=HOME.parent/"output"/"pdf" if SOURCE.parent!=HOME else HOME
DASH=SOURCE/"dashboard" if SOURCE.parent!=HOME else HOME/"dashboard"
PROJECT=HOME/"Project"
PBIX=HOME/"Zippto Night Owl.pbix"
GUIDE=PDF/"Night Owl - Decision Guide.pdf"
MEMO=PDF/"Night Owl - CFO Memo.pdf"
DEST=HOME/"Zippto Night Owl - Hackathon.zip"
MODEL=PROJECT/"Night Owl.SemanticModel"/"model.bim"
REQUIRED_SLICERS={
    "DimStore.City","DimHour.HourBand","DimDate.Week","DimExperimentGroup.Assignment",
}
HIERARCHY=["DimStore.City","DimStore.StoreID","DimHour.Hour","DimDate.Date"]


def compact(text):
    return re.sub(r"\s+","",text)


def validate_pbix():
    model=json.loads(MODEL.read_text(encoding="utf8"))["model"]
    tables={entry["name"]:entry for entry in model["tables"]}
    assert {"FactOrders","FactStoreNights","FactCustomerFrequency","DimStore","DimDate","DimHour",
            "DimExperimentGroup","Demand","Curve","FactAssignments"} <= tables.keys()
    assert len(model["relationships"])==11
    for table in tables.values():
        names=[member["name"].casefold() for kind in ("columns","measures") for member in table.get(kind,[])]
        assert len(names)==len(set(names))
    fields={kind:{(table,member["name"]) for table,config in tables.items() for member in config.get(collection,[])}
            for kind,collection in (("Column","columns"),("Measure","measures"))}
    with zipfile.ZipFile(PBIX) as archive:
        assert archive.testzip() is None
        assert archive.getinfo("DataModel").file_size>1_000_000, "Save the refreshed model as PBIX in Power BI Desktop."
        names=archive.namelist()
        prefix="Report/definition/pages/"
        index=json.loads(archive.read(prefix+"pages.json"))
        assert len(index["pageOrder"])==5 and index["activePageName"]==index["pageOrder"][0]
        assert not any(re.search(r"(?:^|/)page[1-5]\.png$",name) for name in names)
        visual_count=0
        for page_id in index["pageOrder"]:
            page=json.loads(archive.read(f"{prefix}{page_id}/page.json"))
            assert page["name"]==page_id and page["$schema"].startswith("https://developer.microsoft.com/json-schemas/")
            slicers=set()
            native_drill=0
            notes=0
            for path in (path for path in names if path.startswith(f"{prefix}{page_id}/visuals/") and path.endswith("/visual.json")):
                entry=json.loads(archive.read(path))
                visual_count+=1
                pos=entry["position"]
                assert pos["width"]>0 and pos["height"]>0
                assert pos["width"]+pos["x"]<=page["width"]+.1 and pos["height"]+pos["y"]<=page["height"]+.1
                visual=entry["visual"]
                typ=visual["visualType"]
                query=visual["query"]["queryState"]
                for role in query.values():
                    for ref in role["projections"]:
                        kind,field=next(iter(ref["field"].items()))
                        entity=field["Expression"]["SourceRef"]["Entity"]
                        assert (entity,field["Property"]) in fields[kind], (page_id,path,ref)
                if typ=="slicer":
                    ref=query["Values"]["projections"][0]["queryRef"]
                    slicers.add(ref)
                    if ref=="Demand.Volume":
                        mode=visual["objects"]["selection"][0]["properties"]["singleSelect"]["expr"]["Literal"]["Value"]
                        assert mode.lower()=="true"
                    if ref=="DimDate.Week":
                        prop=visual["objects"]["general"][0]["properties"]["filter"]
                        text=json.dumps(prop)
                        assert all(f"'W{n:02d}'" in text for n in range(9,17))
                        assert all(f"'W{n:02d}'" not in text for n in range(1,9))
                if typ=="tableEx" and not any(p["queryRef"]=="DimStore.StoreID" for p in query["Values"]["projections"]):
                    assert pos["height"]>=195
                if [p["queryRef"] for p in query.get("Category",{}).get("projections",[])]==HIERARCHY:
                    assert visual["drillFilterOtherVisuals"]
                    native_drill+=1
                if typ=="card":
                    notes+=sum(p["queryRef"].endswith(" readout") for p in query["Values"]["projections"])
            assert REQUIRED_SLICERS<=slicers and native_drill>=1 and notes==1, (page_id,slicers,native_drill,notes)
            if page["displayName"].startswith("05"):
                assert "Demand.Volume" in slicers
        print(f"PBIX ZIP integrity, bounds, 5 sets of slicers, hierarchy drill and {visual_count} visual bindings passed.")
    return tables["FactOrders"]["measures"]


def validate_pdfs(audit):
    with fitz.open(MEMO) as memo, fitz.open(GUIDE) as guide:
        assert len(memo)==1 and len(guide)>15
        assert memo[0].get_text()==guide[0].get_text()
        memo_text=compact(memo[0].get_text())
        native_text=" ".join(guide[i].get_text() for i in range(1,6))
        all_text=" ".join(page.get_text() for page in guide)
        assert not any(error in native_text for error in
            ("export pending", "Error fetching data", "Fix this", "Something's wrong")), "Power BI walkthrough has a visual error"
        pages = [guide[i].get_text() for i in range(1,6)]
        for value in ("29,343", "85.72%", "6,31,513.43"):
            assert value in pages[0], value
        for value in ("-₹1.77","-₹9.41","-₹50.65","-₹52.14","₹96.98","₹97.63","₹97.14"):
            assert value in pages[2], value
        for value in ("+14.85%","-₹12.48","15,754","13,589"):
            assert value in pages[3], value
        for value in ("₹37,715","₹3,043","₹21,217","₹54,214","₹18,450","₹12,364"):
            assert value in pages[4], value
        for expected in ("+₹37,715","−₹3,043","−₹1,13,251","−₹1,05,436","−₹4,772","−₹27,716","85.72%","1.65e-47","5.27e-12"):
            assert expected in memo_text, expected
        for expected in ("8,835","6,767","3,438","101,238","95,247","3.71%","2.72%","SBEN01","SMUM02",
                         "+₹1,748.71","4.93e-10","2.3e-14","+₹21,217","−₹18,450"):
            assert expected in all_text, expected
        for number,_,sql in audit["queries"]:
            assert compact(sql) in compact(all_text), f"SQL in PDF Q{number}"
        for expected in ("Weekly delivered orders","Unit economics by city and hour band",
                         "Weekly lift and 95% confidence bounds","Paid scenario by city"):
            assert expected in native_text, expected
        print("Memo matches guide page 1. Audit, projections, experiment, twelve SQL queries and native walkthrough verified.")


def measure_docs(measures):
    lines=["# Power BI measures", "",
           "The model uses shared Store, Date, Hour and Experiment Group dimensions. Store-night costs are computed independently of order volume. "
           "A selected hour receives a quarter of the nightly store charge. A selected assignment receives its city-level share. "
           "The paid-pilot scenario uses the control reference and the full selected store bill. Repeat is calculated from customer keys within the selected filters.", ""]
    for folder in dict.fromkeys(m["displayFolder"] for m in measures):
        lines.extend([f"## {folder}",""])
        for m in measures:
            if m["displayFolder"]==folder:
                lines.extend([f"### {m['name']}","","\x60\x60\x60dax",f"{m['name']} = {m['expression']}","\x60\x60\x60",""])
    return "\n".join(lines)


def main():
    audit=json.loads((HERE/"checks.json").read_text(encoding="utf8"))
    assert len(audit["answers"])==12 and audit["answers"][0]==[[316981]]
    assert audit["answers"][2]==[[29343,173726,16.89]]
    for band,amount in (("Night",-631513.43),("Day",14030313.76)):
        assert math.isclose(sum(row["margin"] for row in audit["economics"] if row["band"]==band),amount,abs_tol=.005)
    measures=validate_pbix()
    validate_pdfs(audit)
    subprocess.run(["node",str(HERE/"verify_dashboard.cjs"),str(DASH/"dashboard.html")],check=True)

    (SOURCE/"measures.md").write_text(measure_docs(measures),encoding="utf8")
    files={path.name:path for path in [
        PBIX,GUIDE,MEMO,HOME/"README.md",HOME/"Answers.md",HOME/"requirements.txt",HOME/".gitignore",HOME/".nojekyll"
    ]}
    for name in ("analysis.sql","run_analysis.py","economics.py","answer_table.md","experiment_readout.py",
                 "experiment_readout.md","measures.md","bonus_analysis.py"):
        files[f"analysis/{name}"]=SOURCE/name
    for name in ("prepare.py","semantic.py","report.py","guide.py","package.py","checks.json","verify_dashboard.cjs"):
        files[f"build/{name}"]=HERE/name
    for name in ("build_dashboard.py","dashboard.template.html","dashboard.html","ask_data.js"):
        files[f"dashboard/{name}"]=DASH/name
    for path in PROJECT.rglob("*"):
        rel=path.relative_to(HOME)
        if path.is_file() and not any(part.startswith(".") for part in rel.parts):
            files[rel.as_posix()]=path

    staged=DEST.with_suffix(".zip.part")
    with zipfile.ZipFile(staged,"w",zipfile.ZIP_DEFLATED) as archive:
        for name,path in files.items():
            archive.write(path,name)
    with zipfile.ZipFile(staged) as archive:
        assert archive.testzip() is None and set(archive.namelist())==set(files)
        for path in (PBIX,GUIDE,MEMO):
            assert archive.read(path.name)==path.read_bytes()
    staged.replace(DEST)
    print(f"Archive verified with {len(files)} files: {DEST}")


if __name__=="__main__":
    main()
