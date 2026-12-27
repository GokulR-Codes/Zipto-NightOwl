"""Star schema and DAX for the offline Night Owl model."""
import base64
import json
import uuid
import zlib

MONEY = '"₹"#,0.00;-"₹"#,0.00;"₹"0.00'
WHOLE = '"₹"#,0;-"₹"#,0;"₹"0'
PCT = "0.00%;-0.00%;0.00%"
DELTA = "+0.00%;-0.00%;0.00%"


def tag(label):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "zippto/" + label))


def table(name, columns, rows):
    mtypes = {"int64":"Int64.Type","double":"type number","string":"type text","dateTime":"type date"}
    fields = []
    specs = []
    for i, column in enumerate(columns):
        if column in ("Date","WeekStarting"):
            kind = "dateTime"
        elif isinstance(rows[0][i],str):
            kind = "string"
        else:
            kind = "int64" if all(isinstance(row[i],int) for row in rows) else "double"
        field = dict(name=column, dataType=kind, sourceColumn=column, summarizeBy="none", lineageTag=tag(name+"."+column))
        if kind=="dateTime":
            field["formatString"]="yyyy-MM-dd"
        order = {"Week":"WeekNum","Volume":"Factor","Level":"Multiplier","Scenario":"Leakage"}
        if column in order:
            field["sortByColumn"]=order[column]
        fields.append(field)
        specs.append(f'{{"{column}", {mtypes[kind]}}}')
    compressor=zlib.compressobj(level=6,wbits=-15)
    raw=json.dumps(rows,separators=(",",":"),ensure_ascii=False).encode()
    encoded=base64.b64encode(compressor.compress(raw)+compressor.flush()).decode()
    expressions=["let",
                 f'    Rows = Json.Document(Binary.Decompress(Binary.FromText("{encoded}", BinaryEncoding.Base64), Compression.Deflate)),',
                 "    Source = Table.FromRows(Rows, {"+", ".join(f'"{col}"' for col in columns)+"}),",
                 '    Typed = Table.TransformColumnTypes(Source, {'+", ".join(specs)+'}, "en-US")',"in","    Typed"]
    return dict(name=name,lineageTag=tag(name),isHidden=name.startswith("Fact") and name!="FactOrders",columns=fields,
                partitions=[dict(name=name,mode="import",source=dict(type="m",expression=expressions))])


def measures():
    output=[]
    def add(name,formula,fmt="#,0",folder="Performance"):
        measure=dict(name=name,expression=formula.strip(),lineageTag=tag("Measure."+name),displayFolder=folder)
        if fmt:
            measure["formatString"]=fmt
        output.append(measure)

    for name,column in {
        "Orders":"OrderCount","Gross GMV":"GMV","Refunded GMV":"RefundedGMV","Total discount":"Discount",
        "Delivery fee":"DeliveryFee","Net revenue":"NetRevenue","Rider cost":"RiderCost","Packaging cost":"PackagingCost",
    }.items():
        add(name,f"SUM(FactOrders[{column}])", "#,0" if name=="Orders" else MONEY)
    add("Net GMV","[Gross GMV] - [Refunded GMV]",MONEY)
    add("All-hours net GMV","CALCULATE([Net GMV], REMOVEFILTERS(DimHour))",MONEY)
    add("AOV","DIVIDE([Gross GMV], [Orders])",MONEY)
    add("On-time %","DIVIDE(SUM(FactOrders[OnTimeCount]), [Orders])",PCT)
    add("Within 10 min","DIVIDE(SUM(FactOrders[Within10Count]), [Orders])",PCT)
    add("Refund rate","DIVIDE([Refunded GMV], [Gross GMV])",PCT)
    add("Repeat rate","""
VAR Buyers = SUMMARIZE(FactCustomerFrequency, FactCustomerFrequency[BuyerKey])
VAR Repeaters = FILTER(Buyers, CALCULATE(SUM(FactCustomerFrequency[Orders])) >= 2)
RETURN DIVIDE(COUNTROWS(Repeaters) + 0, COUNTROWS(Buyers))
""",PCT)
    add("Weekly repeat rate (7-day)","IF(HASONEVALUE(DimDate[Week]), [Repeat rate])",PCT)
    add("Variable contribution","[Net revenue] - [Rider cost] - [Packaging cost]",MONEY)
    add("Assigned users","CALCULATE(SUM(FactAssignments[AssignedUsers]), TREATAS(VALUES(DimStore[City]), FactAssignments[City]))")
    add("Selected night hours","COUNTROWS(FILTER(VALUES(DimHour[Hour]), DimHour[Hour] < 4))",folder="Economics")
    add("Store-nights","IF([Selected night hours] > 0, COUNTROWS(FactStoreNights))")
    add("Store cost","""
VAR NightHours = [Selected night hours]
RETURN IF(NightHours = 0, 0, NightHours / 4 *
    SUMX(VALUES(DimStore[City]),
        VAR SelectedUsers = CALCULATE([Assigned users])
        VAR AllUsers = CALCULATE([Assigned users], REMOVEFILTERS(DimExperimentGroup))
        RETURN CALCULATE(SUM(FactStoreNights[StoreCost])) * DIVIDE(SelectedUsers, AllUsers, 0)))
""",MONEY)
    add("Contribution","[Variable contribution] - [Store cost]",MONEY)
    add("Margin / order","DIVIDE([Contribution], [Orders])",MONEY)
    add("Refund-adjusted variable contribution","[Variable contribution] - SELECTEDVALUE(Refund[Leakage], 0) * [Refunded GMV]",MONEY,"Economics")
    add("Refund-adjusted variable CM / order","DIVIDE([Refund-adjusted variable contribution], [Orders])",MONEY,"Economics")
    add("Refund-adjusted contribution","[Refund-adjusted variable contribution] - [Store cost]",MONEY)
    add("Refund-adjusted CM / order","DIVIDE([Refund-adjusted contribution], [Orders])",MONEY)
    for label,metric,fmt in [("Night orders","Orders","#,0"),("Night net GMV","Net GMV",MONEY),
        ("Night repeat rate","Repeat rate",PCT),("Night contribution","Contribution",MONEY),
        ("Night variable CM / order","Refund-adjusted variable CM / order",MONEY),("Night store / order","Store cost / order",MONEY),
        ("Night adjusted CM / order","Refund-adjusted CM / order",MONEY)]:
        add(label,f'CALCULATE([{metric}], KEEPFILTERS(DimHour[HourBand]="Night"))',fmt)
    add("Night share","DIVIDE([Night orders], CALCULATE([Orders], REMOVEFILTERS(DimHour)))",PCT)
    for name,metric in [("Discount / order","Total discount"),("Fee / order","Delivery fee"),("Revenue / order","Net revenue"),
        ("Rider / order","Rider cost"),("Packaging / order","Packaging cost"),("Store cost / order","Store cost"),
        ("Refunded GMV / order","Refunded GMV"),("Variable CM / order","Variable contribution")]:
        add(name,f"DIVIDE([{metric}], [Orders])",MONEY,"Economics")
    add("Actual density","IF([Store-nights] > 0, DIVIDE([Night orders] + 0, [Store-nights]))","0.0","Economics")
    # Use the full charge for a pricing policy, independent of the observed arm allocation.
    add("Fixed cost per store-night","IF([Store-nights] > 0, AVERAGE(FactStoreNights[StoreCost]) * [Selected night hours] / 4)",MONEY,"Economics")
    for name,arm in (("Paid","control"),("Free","free_delivery")):
        arm_filter=f'KEEPFILTERS(DimExperimentGroup[ExperimentGroup]="{arm}")'
        night_filter='KEEPFILTERS(DimHour[HourBand]="Night")'
        # The experiment roster is available by city and arm only. Keep the city
        # weights in [Assigned users] available for cost allocation and projections.
        add(f"{name} users",f"IF(NOT ISFILTERED(DimStore[StoreID]), CALCULATE([Assigned users], {arm_filter}))",folder="Experiment")
        for metric,display,fmt in [
            ("Orders","orders","#,0"),("Variable contribution","variable CM",MONEY),("Variable CM / order","variable CM / order",MONEY)]:
            add(f"{name} {display}",f"CALCULATE([{metric}], {arm_filter}, {night_filter})",fmt,"Experiment")
        for label,metric,fmt in (("/ user","orders","0.0000"),("CM / user","variable CM",MONEY)):
            add(f"{name} {label}",f"""
VAR N = [{name} users]
RETURN IF(N > 0 && [Store-nights] > 0, DIVIDE([{name} {metric}] + 0, N))
""",fmt,"Experiment")
        add(f"{name} adjusted variable CM / order",f"CALCULATE([Refund-adjusted variable CM / order], {arm_filter}, {night_filter})",MONEY,"Economics")
        add(f"{name} break-even",f"DIVIDE([Fixed cost per store-night], [{name} adjusted variable CM / order])","0.0","Economics")
        add(f"{name} rate variance",f"""
VAR N = [{name} users]
VAR Rate = [{name} / user]
VAR BuyerCounts = CALCULATETABLE(
    SUMMARIZE(FactCustomerFrequency, FactCustomerFrequency[BuyerKey], "BuyerOrders", SUM(FactCustomerFrequency[Orders])),
    {arm_filter}, {night_filter})
VAR SumSquares = SUMX(BuyerCounts, [BuyerOrders] ^ 2)
RETURN IF(N > 1 && NOT ISBLANK(Rate), DIVIDE(MAX(0, DIVIDE(SumSquares, N) - Rate ^ 2), N - 1))
""","0.00000000","Experiment")
    add("Order lift","IF([Free / user] > 0 && [Paid / user] > 0, DIVIDE([Free / user], [Paid / user]) - 1)",DELTA,"Experiment")
    add("CM / user change","IF(NOT ISBLANK([Order lift]), [Free CM / user] - [Paid CM / user])",MONEY,"Experiment")
    for label,sign in (("95% lower","-"),("95% upper","+")):
        add(label,f"""
VAR Spread = 1.96 * SQRT(DIVIDE([Free rate variance], [Free / user] ^ 2)
                        + DIVIDE([Paid rate variance], [Paid / user] ^ 2))
RETURN IF(NOT ISBLANK([Order lift]), (1 + [Order lift]) * EXP({sign}Spread) - 1)
""",DELTA,"Experiment")

    reference='KEEPFILTERS(DimDate[IsLaunchPeriod]="Since launch"), KEEPFILTERS(DimHour[HourBand]="Night")'
    paid='REMOVEFILTERS(DimExperimentGroup), DimExperimentGroup[ExperimentGroup]="control"'
    pilot=f"{paid}, {reference}"
    add("Paid demand","SELECTEDVALUE(Demand[Factor])",PCT,"Paid pilot")
    add("Pilot reference days",f"CALCULATE(DISTINCTCOUNT(DimDate[Date]), {reference})",folder="Paid pilot")
    add("Pilot fixed cost",f"""
VAR RefDays = [Pilot reference days]
VAR HourShare = [Selected night hours] / 4
RETURN IF(RefDays > 0 && HourShare > 0,
    CALCULATE(SUM(FactStoreNights[StoreCost]), {reference}) * DIVIDE(28, RefDays) * HourShare)
""",WHOLE,"Paid pilot")
    add("Pilot control weight",f"""
VAR TotalUsers = CALCULATE([Assigned users], REMOVEFILTERS(DimExperimentGroup))
VAR PaidUsers = CALCULATE([Assigned users], {paid})
RETURN DIVIDE(TotalUsers, PaidUsers)
""","0.000","Paid pilot")
    for label,metric in [("Pilot base variable","Variable contribution"),("Pilot base refunds","Refunded GMV"),("Pilot base orders","Orders")]:
        add(label,f"""
VAR RefDays = [Pilot reference days]
RETURN IF(RefDays > 0, DIVIDE(28, RefDays) *
    SUMX(VALUES(DimStore[City]), CALCULATE([Pilot control weight]) * CALCULATE([{metric}], {pilot})))
""",WHOLE,"Paid pilot")
    add("Pilot variable after refunds","[Pilot base variable] - SELECTEDVALUE(Refund[Leakage], 0) * [Pilot base refunds]",WHOLE,"Paid pilot")
    add("Pilot projected orders","[Pilot base orders] * [Paid demand]",folder="Paid pilot")
    add("Demand floor","IF([Pilot variable after refunds] > 0, DIVIDE([Pilot fixed cost], [Pilot variable after refunds]))",PCT,"Paid pilot")
    add("Pilot CM","IF(NOT ISBLANK([Paid demand]) && NOT ISBLANK([Pilot fixed cost]), [Pilot variable after refunds] * [Paid demand] - [Pilot fixed cost])",WHOLE,"Paid pilot")
    add("CM at scale","IF(NOT ISBLANK([Pilot fixed cost]), [Pilot variable after refunds] * SELECTEDVALUE(Curve[Multiplier]) - [Pilot fixed cost])",WHOLE,"Paid pilot")
    add("Pilot interval width",f"""
VAR Leak = SELECTEDVALUE(Refund[Leakage], 0)
VAR RefDays = [Pilot reference days]
VAR WeightedCityVariance = SUMX(VALUES(DimStore[City]),
    VAR N = CALCULATE([Assigned users], {paid})
    VAR ControlWeight = CALCULATE([Pilot control weight])
    VAR Buyers = CALCULATETABLE(
        ADDCOLUMNS(
            SUMMARIZE(FactCustomerFrequency, FactCustomerFrequency[BuyerKey]),
            "NetValue", CALCULATE(SUM(FactCustomerFrequency[VariableCM]))
                - Leak * CALCULATE(SUM(FactCustomerFrequency[RefundedGMV]))),
        {pilot})
    VAR SumNet = SUMX(Buyers, [NetValue])
    VAR SumSquaredNet = SUMX(Buyers, [NetValue] ^ 2)
    RETURN DIVIDE(MAX(0, SumSquaredNet - DIVIDE(SumNet ^ 2, N)), N - 1) * N * ControlWeight ^ 2)
RETURN IF(NOT ISBLANK([Pilot CM]), 1.96 * [Paid demand] * DIVIDE(28, RefDays) * SQRT(WeightedCityVariance))
""",WHOLE,"Paid pilot")
    add("Pilot 95% low","IF(NOT ISBLANK([Pilot CM]), [Pilot CM] - [Pilot interval width])",WHOLE,"Paid pilot")
    add("Pilot 95% high","IF(NOT ISBLANK([Pilot CM]), [Pilot CM] + [Pilot interval width])",WHOLE,"Paid pilot")
    add("Paid-scaled 8-week CM","IF([Pilot reference days] > 0, 2 * ([Pilot variable after refunds] - [Pilot fixed cost]))",MONEY,"Paid pilot")
    def readout(page,summary):
        add(f"{page} readout",f'IF(ISBLANK([Orders]) || [Orders] = 0, "No delivered orders match the selected filters.", {summary})',None,"Readouts")

    readout("Decision",'"Current selection: " & FORMAT([Orders], "#,0") & " delivered • " & FORMAT([Repeat rate], "0.00%") & " repeat • " & FORMAT([Margin / order], "₹#,0.00") & " contribution per order"')
    readout("Service",'"On time against the order promise: " & FORMAT([On-time %], "0.00%") & " • Within 10 minutes: " & FORMAT([Within 10 min], "0.00%") & " • Refunded: " & FORMAT([Refund rate], "0.00%")')
    readout("Economics",'"Store cost " & FORMAT([Store cost], "₹#,0") & " • Refund-adjusted contribution " & FORMAT([Refund-adjusted contribution], "₹#,0")')
    add("Experiment readout",'IF(ISBLANK([Order lift]), "Select both groups and a launch week with night orders.", "Free vs paid: " & FORMAT([Order lift], "+0.00%;-0.00%") & " frequency lift • " & FORMAT([CM / user change], "₹#,0.00") & " change in variable CM per user")',None,"Readouts")
    add("Pilot readout",'IF(ISBLANK([Pilot CM]), "Select one paid demand level and a launch night.", "Four weeks at " & FORMAT([Paid demand], "0%") & " demand • " & FORMAT([Pilot CM], "₹#,0") & " contribution • 95% interval " & FORMAT([Pilot 95% low], "₹#,0") & " to " & FORMAT([Pilot 95% high], "₹#,0"))',None,"Readouts")
    return output


def build(data, model_dir, dump):
    tables=[table(name,*values) for name,values in data.items()]
    dax=measures()
    next(t for t in tables if t["name"]=="FactOrders")["measures"]=dax
    dims=dict(Date="DimDate",StoreID="DimStore",Hour="DimHour",ExperimentGroup="DimExperimentGroup")
    groups={
        "FactOrders":tuple(dims), "FactCustomerFrequency":tuple(dims),
        "FactStoreNights":("Date","StoreID"),"FactAssignments":("ExperimentGroup",),
    }
    relationships=[dict(name=tag(f"{fact}/{column}"),fromTable=fact,fromColumn=column,
                        toTable=dims[column],toColumn=column) for fact,keys in groups.items() for column in keys]
    dump(model_dir/"model.bim",dict(compatibilityLevel=1567,model=dict(
        culture="en-US",sourceQueryCulture="en-US",defaultPowerBIDataSourceVersion="powerBI_V3",
        dataAccessOptions=dict(legacyRedirects=True,returnErrorValuesAsNull=False),tables=tables,relationships=relationships,
        annotations=[dict(name="PBI_QueryOrder",value=json.dumps(list(data))),
                     dict(name="__PBI_TimeIntelligenceEnabled",value="0")])))
    dump(model_dir/"definition.pbism",dict(version="1.0",settings={}))
    return {m["name"] for m in dax}
