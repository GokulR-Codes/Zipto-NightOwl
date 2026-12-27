"""Validate the final Night Owl artifacts and assemble the submission archive."""
import json
import math
import re
import subprocess
import hashlib
import zipfile
from pathlib import Path

import pymupdf as fitz

HERE=Path(__file__).resolve().parent
HOME=HERE.parent
SOURCE=HOME/"analysis"
ROOT=HOME.parent
PDF=HOME
DASH=ROOT/"bonus"/"Ask the Data.html"
PROJECT=HOME/"Project"
PBIX=PROJECT/"Night Owl.pbix"
GUIDE=PDF/"Night Owl - Decision Guide.pdf"
MEMO=PDF/"Night Owl - CFO Memo.pdf"
DEST=HOME/"Night Owl - Submission.zip"
MODEL=PROJECT/"Night Owl.SemanticModel"/"model.bim"
REQUIRED_SLICERS={
    "DimStore.City","DimHour.HourBand","DimDate.Week","DimExperimentGroup.Assignment",
}
HIERARCHY=["DimStore.City","DimStore.StoreID","DimHour.Hour","DimDate.Date"]


NATIVE_FRAME=fitz.Rect(47,144,733,631)


def compact(text):
    return re.sub(r"\s+","",text)


def load_m7_text(source_dir=SOURCE):
    path=source_dir/"m7_judgment.md"
    if not path.exists():
        return None
    text=re.sub(r"<!--[\s\S]*?-->","",path.read_text(encoding="utf8")).strip()
    return text or None


def visible_text(page, clip=None):
    return page.get_text("text", clip=page.rect if clip is None else clip)


def normalize_minus(text):
    return text.replace("−","-")


def find_visible_row(page, tokens, clip=None, y_tolerance=4.0):
    box=page.rect if clip is None else clip
    words=page.get_text("words", clip=box)
    rows=[]
    for x0,y0,x1,y1,word,*_ in words:
        rect=fitz.Rect(x0,y0,x1,y1)
        if not fitz.Rect(box.x0-1,box.y0-1,box.x1+1,box.y1+1).contains(rect):
            continue
        yc=(y0+y1)/2
        for group in rows:
            if abs(group[0]-yc)<=y_tolerance:
                group[1].append(word)
                break
        else:
            rows.append((yc,[word]))
    needles=[normalize_minus(compact(tok)) for tok in tokens]
    for _,line_words in rows:
        line=normalize_minus(compact(" ".join(line_words)))
        if all(tok in line for tok in needles):
            return True
    return False


def assert_visible_row(guide_pages, tokens, label, clip=None):
    if not any(find_visible_row(page,tokens,clip=clip) for page in guide_pages):
        raise AssertionError(f"Could not find an unclipped visible row for {label}: {tokens}")


def validate_analysis_pages(guide, audit, source_dir=SOURCE, has_native=True):
    page_texts=[visible_text(page) for page in guide]
    all_text="\n".join(page_texts)
    memo_text=compact(page_texts[0])
    assert not re.search(r"\bDiscoun\b", all_text), "M2 Discount header wrapped mid-word"
    for expected in ("+₹37,715","−₹3,043","−₹1,13,251","−₹1,05,436","−₹4,772","−₹27,716","85.72%","1.65e-47","5.27e-12",
                     "86.93%","85.00%","0.000838","+10.53%","Shared riders and stores"):
        assert compact(expected) in memo_text, f"CFO memo missing {expected}"
    for expected in ("8,835","6,767","3,438","101,238","95,247","3.71%","2.72%","SBEN01","SMUM02",
                     "+₹1,748.71","4.93e-10","2.3e-14","+₹21,217","−₹18,450",
                     "37.1","38.9","46.9","61.7","66.8","94.3","87.2%","91.7%","−₹4,772"):
        assert expected in all_text, f"Decision guide missing {expected}"
    # Row-level visibility checks inside page bounds (cannot pass if clipped/hidden).
    m2_pages=[page for page,text in zip(guide,page_texts) if "M2 / UNIT ECONOMICS" in text]
    assert m2_pages, "M2 Unit Economics page missing"
    assert_visible_row(m2_pages,("Mumbai","Night","−₹9.41"),"M2 Mumbai Night CM/order")
    assert_visible_row(m2_pages,("Paid control","37.1","38.9","46.9"),"M2 Paid break-even densities")
    assert_visible_row(m2_pages,("Free delivery","61.7","66.8","94.3"),"M2 Free break-even densities")
    store_pages=[page for page,text in zip(guide,page_texts) if "M2 / STORE ECONOMICS" in text]
    assert store_pages, "M2 Store Economics page missing"
    assert_visible_row(store_pages,("SMUM02","+₹1,748.71"),"M2 Store Economics SMUM02")
    assert_visible_row(store_pages,("SBEN01","+₹636.62"),"M2 Store Economics SBEN01")
    for number,_,sql in audit["queries"]:
        assert compact(sql) in compact(all_text), f"SQL in PDF Q{number}"
    bonus_path=source_dir/"bonus_analysis.md"
    assert bonus_path.is_file() and bonus_path.read_text(encoding="utf8").strip(), "analysis/bonus_analysis.md missing or empty"
    m7_text=load_m7_text(source_dir)
    if m7_text:
        m7_pages=[page for page,text in zip(guide,page_texts) if "M7 / AI JUDGMENT" in text]
        assert m7_pages, "analysis/m7_judgment.md exists but M7 / AI JUDGMENT page is missing from guide"
        m7_visible=compact("\n".join(visible_text(page) for page in m7_pages))
        body_lines=[re.sub(r"^[#>\-*\s]+","",line).strip() for line in m7_text.splitlines()]
        sample=next((line for line in body_lines if len(line)>=20 and not line.startswith("|")),None)
        if sample:
            assert compact(sample[:40]) in m7_visible, "M7 page does not visibly contain author text"
        print("M7 / AI JUDGMENT page validated against author text.")
    else:
        assert "M7 / AI JUDGMENT" not in all_text, "Guide contains M7 / AI JUDGMENT without author text"
        print("M7 check skipped: analysis/m7_judgment.md not supplied yet.")
    if has_native:
        pages=[visible_text(guide[i],clip=NATIVE_FRAME) for i in range(1,6)]
        native_text=" ".join(pages)
        assert not any(error in native_text for error in
            ("export pending", "Error fetching data", "Fix this", "Something's wrong")), "Power BI walkthrough has a visual error"
        for value in ("29,343", "85.72%", "6,31,513.43"):
            assert value in pages[0], value
        assert_visible_row([guide[2]],("Mumbai","Night","80.73%"),"Native Page 2 Mumbai Night 80.73%",clip=NATIVE_FRAME)
        assert_visible_row([guide[3]],("Mumbai","Night","-₹9.41"),"Native Page 3 Mumbai Night -₹9.41",clip=NATIVE_FRAME)
        assert_visible_row([guide[5]],("SMUM02","₹1,748.71"),"Native SMUM02 projection",clip=NATIVE_FRAME)
        for value in ("-₹1.77","-₹9.41","-₹50.65","-₹52.14","₹96.98","₹97.63","₹97.14"):
            assert value in pages[2], value
        for value in ("+14.85%","-₹12.48","15,754","13,589"):
            assert value in pages[3], value
        for value in ("₹37,715","₹3,043","₹21,217","₹54,214","₹18,450","₹12,364"):
            assert value in pages[4], value
        for expected in ("Weekly delivered orders","Unit economics by city and hour band",
                         "Weekly lift and 95% confidence bounds","Paid scenario by city"):
            assert expected in native_text, expected
    return m7_text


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
                expected_hierarchy=[x for x in HIERARCHY if not (page["displayName"].startswith("04") and x=="DimStore.StoreID")]
                if [p["queryRef"] for p in query.get("Category",{}).get("projections",[])]==expected_hierarchy:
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
        assert visible_text(memo[0])==visible_text(guide[0])
        m7_text=validate_analysis_pages(guide,audit,SOURCE,has_native=True)
        print("Memo matches guide page 1. Audit, break-even, Mumbai Night, SMUM02, projections, experiment, twelve SQL queries and native walkthrough verified.")
    return m7_text


def measure_docs(measures):
    lines=["# Power BI measures", "",
           "The model uses shared Store, Date, Hour and Experiment Group dimensions. Store-night costs are computed independently of order volume. "
           "A selected hour receives a quarter of the nightly store charge. A selected assignment receives its city-level share. "
           "The paid-pilot scenario uses the control reference and the full selected store bill. Repeat is calculated from customer keys within the selected filters.", ""]
    for folder in dict.fromkeys(m["displayFolder"] for m in measures):
        lines.extend([f"## {folder}",""])
        for m in measures:
            if m["displayFolder"]==folder:
                lines.extend([f"### {m['name']}","","\x60\x60\x60dax",m["name"]+" = "+("\n".join(m["expression"]) if isinstance(m["expression"],list) else m["expression"]),"\x60\x60\x60",""])
    return "\n".join(lines)


def main():
    audit=json.loads((HERE/"checks.json").read_text(encoding="utf8"))
    assert len(audit["answers"])==12 and audit["answers"][0]==[[316981]]
    assert audit["answers"][2]==[[29343,173726,16.89]]
    for band,amount in (("Night",-631513.43),("Day",14030313.76)):
        assert math.isclose(sum(row["margin"] for row in audit["economics"] if row["band"]==band),amount,abs_tol=.005)
    measures=validate_pbix()
    m7_text=validate_pdfs(audit)
    (SOURCE/"measures.md").write_text(measure_docs(measures),encoding="utf8")
    with fitz.open(ROOT/"Answers.pdf") as doc:
        assert len(doc)==8 and [link["page"] for link in doc[0].get_links()]==[1,1,2,2,3,3,4,4,5,6,6,7]
        questions=re.findall(r"^\d+\. (.*)$",(SOURCE/"questions.md").read_text(encoding="utf8").replace("**",""),re.M)
        assert len(questions)==12
        for q, (n,_,query),link in zip(questions,audit["queries"],doc[0].get_links()):
            visible=compact(doc[link["page"]].get_text())
            assert compact(q) in visible and compact(query) in visible,n
    with fitz.open(ROOT/"bonus/Bonus Analysis.pdf") as d:
        assert len(d)==3 and "3.439" in d[0].get_text() and "14,152" in d[1].get_text()
    assert json.loads((HOME/"validation/reference.json").read_text(encoding="utf8"))["answers"]==audit["answers"]
    with fitz.open(ROOT/"Dashboard.pdf") as native, fitz.open(GUIDE) as guide:
        assert len(native)==5
        for i,page in enumerate(native):
            actual=compact(page.get_text())
            assert len(actual)>600 and all(x not in actual for x in ("Fixthis","Something'swrong","Errorfetchingdata","(Blank)"))
            assert actual in compact(guide[i+1].get_text())
            assert (HOME/f"screenshots/report-{i+1}.png").is_file()
    subprocess.run(["node",str(HERE/"verify_dashboard.cjs"),str(DASH)],check=True)
    # Include only evaluator material and reproducible sources. Keep local QA evidence separate.
    files={}
    def include(p):
        assert p.is_file(),p
        files[p.relative_to(ROOT).as_posix()]=p
    for p in [ROOT/"Answers.pdf",ROOT/"Dashboard.pdf",DASH,ROOT/"bonus/Forecast.csv",ROOT/"bonus/Bonus Analysis.pdf",
              GUIDE,MEMO,HOME/"README.md",HOME/"requirements.txt",HOME/"validation/reference.json"]:
        include(p)
    for folder,patterns in [(PROJECT,["*"]),(SOURCE,["*.md","*.py","*.sql"]),(HOME/"dashboard",["*.py","*.js","*.template.html"]),
                            (HERE,["*.py","*.cjs","checks.json","bonus.json"]),(HOME/"screenshots",["*.png"])]:
        for pattern in patterns:
            for p in folder.rglob(pattern):
                if p.is_file() and not any(s.startswith(".") or s=="__pycache__" for s in p.relative_to(HOME).parts):
                    include(p)
    assert PBIX in files.values()
    assert not any(p.stat().st_size>=100*1024**2 or p.name in ("orders.csv","customers.csv","snapshot.json","cache.abf") for p in files.values())
    staged=DEST.with_suffix(".zip.part")
    with zipfile.ZipFile(staged,"w",zipfile.ZIP_DEFLATED) as archive:
        for name,path in sorted(files.items()):
            archive.write(path,name)
    with zipfile.ZipFile(staged) as archive:
        assert archive.testzip() is None and set(archive.namelist())==set(files)
        for name,path in files.items():assert archive.read(name)==path.read_bytes()
    staged.replace(DEST)
    with (HOME/"validation/manifest.sha256").open("w",encoding="utf8") as manifest:
        for name,path in sorted(files.items()):print(hashlib.sha256(path.read_bytes()).hexdigest(),name,sep="  ",file=manifest)
    print(f"Archive verified with {len(files)} files: {DEST}")


if __name__=="__main__":
    main()
