"""Generate the editable Power BI Project, using native slicers and charts."""
import hashlib
import json
from pathlib import Path

import semantic

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent/"Project"
REPORT=PROJECT/"Night Owl.Report"
MODEL=PROJECT/"Night Owl.SemanticModel"
DEFINITION=REPORT/"definition"
DATA=json.loads((HERE/"snapshot.json").read_text(encoding="utf8"))
INK, PAPER, WHITE="#152542","#EFF3F9","#FFFFFF"
BLUE, TEAL, RED, PURPLE, MUTED="#345BC9","#008579","#BA4256","#7057BB","#506582"
WIDTH, HEIGHT=1320,900
CREATED=set()


def dump(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False),encoding="utf8")


def key(value):
    return hashlib.sha256(value.encode()).hexdigest()[:20]


def schema(name):
    version={"report":"2.1.0","visualContainer":"2.1.0","page":"2.0.0"}.get(name,"1.0.0")
    return {"$schema":f"https://developer.microsoft.com/json-schemas/fabric/item/report/definition/{name}/{version}/schema.json"}


def lit(value):
    if isinstance(value,str):
        code="'"+value.replace("'","''")+"'"
    elif isinstance(value,bool):
        code=str(value).lower()
    else:
        code=f"{value}D"
    return dict(expr=dict(Literal=dict(Value=code)))


def obj(**properties):
    def encode(value):
        if isinstance(value,dict):
            return value
        if isinstance(value,str) and value.startswith("#") and len(value)==7:
            return dict(solid=dict(color=lit(value)))
        return lit(value)
    return [dict(properties={name:encode(value) for name,value in properties.items()})]


def project(field,alias=None):
    if "." in field:
        entity,name=field.split(".",1)
        assert name in DATA[entity][0], field
        kind="Column"
    else:
        entity,name,kind="FactOrders",field,"Measure"
        assert name in DAX, field
    ref=dict(field={kind:dict(Expression=dict(SourceRef=dict(Entity=entity)),Property=name)},
             queryRef=f"{entity}.{name}",nativeQueryRef=name)
    if alias:
        ref["displayName"]=alias
    return ref


def override(field,**properties):
    return dict(**obj(**properties)[0],selector=dict(metadata=project(field)["queryRef"]))


def selection(field,values):
    table,name=field.split(".",1)
    column=dict(Column=dict(Expression=dict(SourceRef=dict(Source="s")),Property=name))
    literals=[lit(value)["expr"] for value in values]
    predicate=dict(In=dict(Expressions=[column],Values=[[value] for value in literals]))
    metadata=dict(expressions=[column],
        decomposedIdentities=dict(values=[[{"0":[value]} for value in literals]],columns=[dict(value=column)]),
        valueMap=[{"0":field}])
    return dict(filter=dict(Version=2,From=[dict(Name="s",Entity=table,Type=0)],
                            Where=[dict(Condition=predicate,Annotations=dict(filterExpressionMetadata=metadata))]))


class Page:
    def __init__(self,name):
        self.id=key(name)
        self.path=DEFINITION/"pages"/self.id
        self.counter=0
        dump(self.path/"page.json",dict(**schema("page"),name=self.id,displayName=name,
            displayOption="FitToPage",height=HEIGHT,width=WIDTH,objects=dict(background=obj(color=PAPER,transparency=0))))

    def visual(self,kind,box,roles,title,objects=None,sort=None,drill=False,footer=False,aliases=None):
        self.counter+=1
        name=key(f"{self.id}/{self.counter}")
        x,y,w,h=box
        assert x+w<=WIDTH and y+h<=HEIGHT
        aliases=aliases or {}
        states={}
        for role,fields in roles.items():
            projections=[]
            for i,field in enumerate(fields):
                ref=project(field,aliases.get(field))
                if drill and role=="Category":
                    ref["active"]=i==0
                projections.append(ref)
            states[role]=dict(projections=projections)
        query=dict(queryState=states)
        if sort:
            query["sortDefinition"]=dict(sort=[dict(field=project(sort[0])["field"],direction=sort[1])])
        containers=dict(
            title=obj(show=bool(title),text=title,fontColor=INK,fontFamily="Segoe UI Semibold",
                      fontSize=12 if kind in ("slicer","card") else 15),
            background=obj(show=True,color="#E0EAF9" if footer else WHITE,transparency=0),
            visualHeader=obj(show=drill or kind=="slicer"),
            border=obj(show=True,color="#D9E3F1",radius=6),general=obj(altText=title))
        position=dict(x=x,y=y,width=w,height=h,z=self.counter*1000,tabOrder=self.counter*1000)
        visual=dict(visualType=kind,query=query,objects=objects or {},visualContainerObjects=containers)
        if drill:
            visual["drillFilterOtherVisuals"]=True
        path=self.path/"visuals"/name/"visual.json"
        dump(path,dict(**schema("visualContainer"),name=name,position=position,visual=visual))
        CREATED.add(path)

    def filters(self,extras=()):
        entries=[
            ("DimStore.City","City",(),False),("DimHour.HourBand","Hour band",(),False),
            ("DimDate.Week","Week",tuple(f"W{n:02d}" for n in range(9,17)),False),
            ("DimExperimentGroup.Assignment","Experiment group",(),False),
        ]
        for i,(field,title,defaults,single) in enumerate(entries+list(extras)):
            props=dict(data=obj(mode="Dropdown"),header=obj(show=False),
                       selection=obj(singleSelect=single,strictSingleSelect=single,selectAllCheckboxEnabled=not single),
                       items=obj(fontColor=INK,textSize=11,background=WHITE))
            if defaults:
                props["general"]=obj(filter=selection(field,defaults))
            self.visual("slicer",(18+i*216,14,203,66),{"Values":[field]},title,props)

    def card(self,box,metric,title,footer=False):
        props=dict(labels=obj(color=INK if footer else BLUE,labelDisplayUnits=0 if footer else 1,
                              fontSize=14 if footer else 16,fontFamily="Segoe UI Semibold"),
                   categoryLabels=obj(show=False),wordWrap=obj(show=footer))
        self.visual("card",box,{"Values":[metric]},title,props,footer=footer)

    def kpis(self,metrics=None,*,margin="Margin / order",compact=False):
        metrics=metrics or [("Orders","Delivered orders"),("Gross GMV","Gross GMV"),("Net GMV","Net GMV"),
              ("AOV","Gross AOV"),(margin,"Margin / order"),("Repeat rate","Repeat rate"),("On-time %","On-time %")]
        step=184 if len(metrics)==7 else 216
        y,height=(90,74) if compact else (92,79)
        for i,(metric,title) in enumerate(metrics):
            self.card((18+i*step,y,step-10,height),metric,title)

    def chart(self,box,title,kind,categories,metrics,palette,bounds=None,tip=(),drill=False):
        props=dict(legend=obj(show=len(metrics)>1,position="Top",showTitle=False,labelColor=INK),
                   categoryAxis=obj(show=True,showAxisTitle=False,labelColor=MUTED,fontSize=10,axisType="Categorical"),
                   valueAxis=obj(show=True,showAxisTitle=False,labelColor=MUTED,fontSize=10,gridlineShow=True,
                                 gridlineColor="#E3E9F2",labelDisplayUnits=0),
                   dataPoint=[override(metric,fill=color) for metric,color in zip(metrics,palette)])
        if len(metrics)==1:
            props["dataPoint"]=obj(defaultColor=palette[0])
        if bounds:
            for prop,value in zip(("start","end"),bounds):
                if value is not None:
                    props["valueAxis"][0]["properties"][prop]=lit(value)
        if kind=="lineChart":
            props["lineStyles"]=[override(metric,strokeWidth=3 if i==0 else 2,showMarker=i==0)
                                 for i,metric in enumerate(metrics)]
        roles=dict(Category=categories,Y=metrics)
        if tip:
            roles["Tooltips"]=tip
        self.visual(kind,box,roles,title,props,(categories[0],"Ascending"),drill)

    def table(self,box,title,fields,widths,aliases=None,totals=True,sort=None,*,padding=3,wrap=True,font_size=11):
        assert sum(widths)<=box[2] and len(fields)==len(widths)
        props=dict(grid=obj(gridVertical=False,gridHorizontal=True,gridHorizontalColor="#E8EDF6",rowPadding=padding,textSize=font_size),
                   columnHeaders=obj(fontColor=INK,backColor="#E8EEF8",fontSize=10,autoSizeColumnWidth=False,wordWrap=wrap),
                   values=obj(fontColorPrimary=INK,fontColorSecondary=INK,backColorPrimary=WHITE,
                              backColorSecondary="#F7FAFF",fontSize=font_size,wordWrap=False),
                   total=obj(totals=totals),columnWidth=[override(f,value=w) for f,w in zip(fields,widths)])
        self.visual("tableEx",box,dict(Values=fields),title,props,sort or (fields[0],"Ascending"),aliases=aliases)

    def note(self,metric):
        self.card((18,848,1284,38),metric,"",True)


def visuals():
    city="DimStore.City"
    band="DimHour.HourBand"
    store="DimStore.StoreID"
    week=["DimDate.Week"]
    hierarchy=[city,store,"DimHour.Hour","DimDate.Date"]
    left,right=(18,185,634,296),(668,185,634,296)
    lower=(18,495,1284,339)
    # Leave room for eight city/band rows, a sort indicator and the pinned total.
    band_left,band_right=(18,176,634,272),(668,176,634,272)
    band_table=(18,460,1284,374)
    refund=("Refund.Scenario","Refund deduction",("0% · Cost sheet",),True)
    pages=[Page(name) for name in ("01  Decision","02  Service","03  Economics","04  Experiment","05  Paid pilot")]
    page=pages[0]
    page.filters()
    page.kpis()
    page.chart(left,"Weekly delivered orders","lineChart",week,["Orders"],[BLUE],bounds=(0,None),
               tip=["Weekly repeat rate (7-day)","Net GMV"])
    page.chart(right,"Contribution per order by city","clusteredColumnChart",hierarchy,["Margin / order"],[BLUE],drill=True,
               tip=["Orders","Store cost","Refund rate"])
    page.table(lower,"City ranking and overnight contribution",
               [city,"Net GMV","All-hours net GMV","Night net GMV","Night orders","Night share","Night repeat rate","Night contribution"],
               [140,158,167,158,129,124,162,195],sort=("All-hours net GMV","Descending"))
    page.note("Decision readout")

    page=pages[1]
    page.filters()
    page.kpis(compact=True)
    page.chart(band_left,"On-time and 10-minute delivery","clusteredColumnChart",hierarchy,["On-time %","Within 10 min"],[BLUE,TEAL],(0,1.06),drill=True)
    page.chart(band_right,"Refunded share of gross GMV","clusteredColumnChart",hierarchy,["Refund rate"],[PURPLE],drill=True,
               tip=["Refunded GMV","Gross GMV"])
    page.table(band_table,"City and hour band service",[city,band,"Orders","AOV","On-time %","Within 10 min","Refund rate","Refunded GMV"],
               [158,140,139,151,141,165,153,195],{band:"Hour band","AOV":"Gross AOV"},padding=2,wrap=False)
    page.note("Service readout")

    page=pages[2]
    page.filters([refund])
    adjusted="Refund-adjusted CM / order"
    page.kpis(margin=adjusted,compact=True)
    page.chart(band_left,"Orders per store-night and break-even","clusteredColumnChart",hierarchy,
               ["Actual density","Paid break-even","Free break-even"],[BLUE,TEAL,PURPLE],drill=True,
               tip=["Paid adjusted variable CM / order","Free adjusted variable CM / order"])
    page.chart(band_right,"Night contribution and cost per order","clusteredColumnChart",hierarchy,
               ["Night variable CM / order","Night store / order","Night adjusted CM / order"],[TEAL,RED,BLUE],drill=True)
    page.table(band_table,"Unit economics by city and hour band · amounts per order",
               [city,band,"Orders","AOV","Discount / order","Fee / order","Revenue / order","Rider / order",
                "Packaging / order","Store cost / order",adjusted,"Refunded GMV / order"],
               [120,80,88,101,100,100,106,95,105,103,125,125],
               {band:"Band","AOV":"Gross AOV","Discount / order":"Discount","Fee / order":"Delivery fee",
                "Revenue / order":"Net revenue","Rider / order":"Rider cost","Packaging / order":"Packaging",
                "Store cost / order":"Store cost",adjusted:"Margin / order","Refunded GMV / order":"Refunded GMV"},
               padding=2,wrap=False)
    page.note("Economics readout")

    page=pages[3]
    page.filters()
    page.kpis([("Free / user","Free orders / user"),("Paid / user","Paid orders / user"),("Order lift","Relative lift"),
               ("Free CM / user","Free variable CM / user"),("Paid CM / user","Paid variable CM / user"),
               ("CM / user change","Change in CM / user")])
    page.chart(left,"Weekly lift and 95% confidence bounds","lineChart",week,
               ["Order lift","95% lower","95% upper"],[BLUE,PURPLE,TEAL],tip=["Free / user","Paid / user"])
    page.chart(right,"Variable contribution per assigned user","clusteredColumnChart",[city,"DimHour.Hour","DimDate.Date"],
               ["Free CM / user","Paid CM / user"],[BLUE,TEAL],drill=True)
    page.table(lower,"Randomized assignment and response",
               [city,"Free users","Paid users","Free orders","Paid orders","Free / user","Paid / user","Order lift","CM / user change"],
               [146,129,127,126,129,122,122,146,169])
    page.note("Experiment readout")

    page=pages[4]
    page.filters([("Demand.Volume","Paid demand",("100%",),True),refund])
    page.kpis([("Paid demand","Paid demand"),("Pilot projected orders","Projected orders"),("Demand floor","Break-even demand"),
               ("Pilot CM","Four-week contribution"),("Pilot 95% low","95% lower"),("Pilot 95% high","95% upper")])
    # The full-height store ranking stays alongside the four-week scenario views.
    page.chart((18,185,665,200),"Four-week contribution by city","clusteredColumnChart",hierarchy,
               ["Pilot CM"],[BLUE],tip=["Pilot 95% low","Pilot 95% high","Demand floor"],drill=True)
    page.chart((18,397,665,200),"Four-week sensitivity to paid volume","lineChart",["Curve.Level"],
               ["CM at scale"],[TEAL])
    page.table((18,609,665,225),"Paid scenario by city · four weeks",
               [city,"Pilot projected orders","Demand floor","Pilot fixed cost","Pilot CM","Pilot 95% low","Pilot 95% high"],
               [98,69,103,95,90,90,90],
               {"Pilot projected orders":"Orders","Pilot fixed cost":"Fixed cost","Pilot CM":"Paid CM",
                "Pilot 95% low":"95% low","Pilot 95% high":"95% high"},padding=1,wrap=False,font_size=10)
    page.table((697,185,605,649),"Night store economics · paid projection at 100% demand",
               [city,store,"Store-nights","Night orders","Night contribution","Paid-scaled 8-week CM"],
               [102,88,62,67,118,137],
               {store:"Store","Store-nights":"Nights","Night orders":"Orders","Night contribution":"Observed CM",
                "Paid-scaled 8-week CM":"Paid 8-week CM"},totals=False,sort=("Paid-scaled 8-week CM","Descending"),
               padding=4,wrap=False)
    page.note("Pilot readout")
    return pages


def build_report():
    pages=visuals()
    root=DEFINITION/"pages"
    active={page.path for page in pages}
    for path in root.glob("*/visuals/*/visual.json"):
        if path not in CREATED:
            assert path.resolve().is_relative_to(root.resolve())
            path.unlink()
            path.parent.rmdir()
    for path in root.glob("*/page.json"):
        if path.parent not in active:
            path.unlink()
            folder=path.parent/"visuals"
            if folder.exists():
                folder.rmdir()
            path.parent.rmdir()
    resources=REPORT/"StaticResources"/"RegisteredResources"
    for i in range(1,6):
        (resources/f"page{i}.png").unlink(missing_ok=True)
    theme="NightOwl.json"
    dump(resources/theme, dict(name="Night Owl",dataColors=[BLUE,TEAL,PURPLE,RED,MUTED],background=WHITE,foreground=INK,tableAccent=BLUE))
    dump(DEFINITION/"report.json",dict(**schema("report"),
         themeCollection=dict(customTheme=dict(name=theme,reportVersionAtImport="5.55",type="RegisteredResources")),
         resourcePackages=[dict(name="RegisteredResources",type="RegisteredResources",
                                items=[dict(name=theme,path=theme,type="CustomTheme")])],
         settings=dict(useStylableVisualContainerHeader=True,defaultFilterActionIsDataFilter=True)))
    dump(DEFINITION/"version.json",dict(**schema("versionMetadata"),version="2.0.0"))
    dump(root/"pages.json",dict(**schema("pagesMetadata"),pageOrder=[page.id for page in pages],activePageName=pages[0].id))
    dump(REPORT/"definition.pbir",dict(version="4.0",datasetReference=dict(byPath=dict(path="../"+MODEL.name))))
    dump(PROJECT/"Night Owl.pbip",dict(version="1.0",artifacts=[dict(report=dict(path=REPORT.name))],
                                    settings=dict(enableAutoRecovery=True)))


if __name__=="__main__":
    DAX=semantic.build(DATA,MODEL,dump)
    build_report()
    print(f"{len(DAX)} DAX measures, {len(CREATED)} native visuals, {len(DATA)} tables")
