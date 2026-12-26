# Power BI measures

The model uses shared Store, Date, Hour and Experiment Group dimensions. Store-night costs are computed independently of order volume. A selected hour receives a quarter of the nightly store charge. A selected assignment receives its city-level share. The paid-pilot scenario uses the control reference and the full selected store bill. Repeat is calculated from customer keys within the selected filters.

## Performance

### Orders

```dax
Orders = SUM(FactOrders[OrderCount])
```

### Gross GMV

```dax
Gross GMV = SUM(FactOrders[GMV])
```

### Refunded GMV

```dax
Refunded GMV = SUM(FactOrders[RefundedGMV])
```

### Total discount

```dax
Total discount = SUM(FactOrders[Discount])
```

### Delivery fee

```dax
Delivery fee = SUM(FactOrders[DeliveryFee])
```

### Net revenue

```dax
Net revenue = SUM(FactOrders[NetRevenue])
```

### Rider cost

```dax
Rider cost = SUM(FactOrders[RiderCost])
```

### Packaging cost

```dax
Packaging cost = SUM(FactOrders[PackagingCost])
```

### Net GMV

```dax
Net GMV = [Gross GMV] - [Refunded GMV]
```

### All-hours net GMV

```dax
All-hours net GMV = CALCULATE([Net GMV], REMOVEFILTERS(DimHour))
```

### AOV

```dax
AOV = DIVIDE([Gross GMV], [Orders])
```

### On-time %

```dax
On-time % = DIVIDE(SUM(FactOrders[OnTimeCount]), [Orders])
```

### Within 10 min

```dax
Within 10 min = DIVIDE(SUM(FactOrders[Within10Count]), [Orders])
```

### Refund rate

```dax
Refund rate = DIVIDE([Refunded GMV], [Gross GMV])
```

### Repeat rate

```dax
Repeat rate = VAR Buyers = SUMMARIZE(FactCustomerFrequency, FactCustomerFrequency[BuyerKey])
VAR Repeaters = FILTER(Buyers, CALCULATE(SUM(FactCustomerFrequency[Orders])) >= 2)
RETURN DIVIDE(COUNTROWS(Repeaters) + 0, COUNTROWS(Buyers))
```

### Weekly repeat rate (7-day)

```dax
Weekly repeat rate (7-day) = IF(HASONEVALUE(DimDate[Week]), [Repeat rate])
```

### Variable contribution

```dax
Variable contribution = [Net revenue] - [Rider cost] - [Packaging cost]
```

### Assigned users

```dax
Assigned users = CALCULATE(SUM(FactAssignments[AssignedUsers]), TREATAS(VALUES(DimStore[City]), FactAssignments[City]))
```

### Store-nights

```dax
Store-nights = IF(COUNTROWS(FILTER(VALUES(DimHour[Hour]), DimHour[Hour]<4))>0, COUNTROWS(FactStoreNights))
```

### Store cost

```dax
Store cost = VAR NightHours = COUNTROWS(FILTER(VALUES(DimHour[Hour]), DimHour[Hour] < 4))
RETURN IF(NightHours = 0, 0, NightHours / 4 *
    SUMX(VALUES(DimStore[City]),
        VAR SelectedUsers = CALCULATE([Assigned users])
        VAR AllUsers = CALCULATE([Assigned users], REMOVEFILTERS(DimExperimentGroup))
        RETURN CALCULATE(SUM(FactStoreNights[StoreCost])) * DIVIDE(SelectedUsers, AllUsers, 0)))
```

### Contribution

```dax
Contribution = [Variable contribution] - [Store cost]
```

### Margin / order

```dax
Margin / order = DIVIDE([Contribution], [Orders])
```

### Refund-adjusted contribution

```dax
Refund-adjusted contribution = [Contribution] - SELECTEDVALUE(Refund[Leakage], 0) * [Refunded GMV]
```

### Refund-adjusted CM / order

```dax
Refund-adjusted CM / order = DIVIDE([Refund-adjusted contribution], [Orders])
```

### Night orders

```dax
Night orders = CALCULATE([Orders], KEEPFILTERS(DimHour[HourBand]="Night"))
```

### Night net GMV

```dax
Night net GMV = CALCULATE([Net GMV], KEEPFILTERS(DimHour[HourBand]="Night"))
```

### Night repeat rate

```dax
Night repeat rate = CALCULATE([Repeat rate], KEEPFILTERS(DimHour[HourBand]="Night"))
```

### Night contribution

```dax
Night contribution = CALCULATE([Contribution], KEEPFILTERS(DimHour[HourBand]="Night"))
```

### Night variable CM / order

```dax
Night variable CM / order = CALCULATE([Variable CM / order], KEEPFILTERS(DimHour[HourBand]="Night"))
```

### Night store / order

```dax
Night store / order = CALCULATE([Store cost / order], KEEPFILTERS(DimHour[HourBand]="Night"))
```

### Night adjusted CM / order

```dax
Night adjusted CM / order = CALCULATE([Refund-adjusted CM / order], KEEPFILTERS(DimHour[HourBand]="Night"))
```

### Night share

```dax
Night share = DIVIDE([Night orders], CALCULATE([Orders], REMOVEFILTERS(DimHour)))
```

## Economics

### Discount / order

```dax
Discount / order = DIVIDE([Total discount], [Orders])
```

### Fee / order

```dax
Fee / order = DIVIDE([Delivery fee], [Orders])
```

### Revenue / order

```dax
Revenue / order = DIVIDE([Net revenue], [Orders])
```

### Rider / order

```dax
Rider / order = DIVIDE([Rider cost], [Orders])
```

### Packaging / order

```dax
Packaging / order = DIVIDE([Packaging cost], [Orders])
```

### Store cost / order

```dax
Store cost / order = DIVIDE([Store cost], [Orders])
```

### Refunded GMV / order

```dax
Refunded GMV / order = DIVIDE([Refunded GMV], [Orders])
```

### Variable CM / order

```dax
Variable CM / order = DIVIDE([Variable contribution], [Orders])
```

### Actual density

```dax
Actual density = DIVIDE([Night orders], [Store-nights])
```

### Paid break-even

```dax
Paid break-even = DIVIDE(2300, [Paid variable CM / order])
```

### Free break-even

```dax
Free break-even = DIVIDE(2300, [Free variable CM / order])
```

## Experiment

### Paid users

```dax
Paid users = CALCULATE([Assigned users], KEEPFILTERS(DimExperimentGroup[ExperimentGroup]="control"))
```

### Paid orders

```dax
Paid orders = CALCULATE([Orders], KEEPFILTERS(DimExperimentGroup[ExperimentGroup]="control"), KEEPFILTERS(DimHour[HourBand]="Night"))
```

### Paid variable CM

```dax
Paid variable CM = CALCULATE([Variable contribution], KEEPFILTERS(DimExperimentGroup[ExperimentGroup]="control"), KEEPFILTERS(DimHour[HourBand]="Night"))
```

### Paid variable CM / order

```dax
Paid variable CM / order = CALCULATE([Variable CM / order], KEEPFILTERS(DimExperimentGroup[ExperimentGroup]="control"), KEEPFILTERS(DimHour[HourBand]="Night"))
```

### Paid / user

```dax
Paid / user = DIVIDE([Paid orders] + 0, [Paid users])
```

### Paid CM / user

```dax
Paid CM / user = DIVIDE([Paid variable CM] + 0, [Paid users])
```

### Paid rate variance

```dax
Paid rate variance = VAR N = [Paid users]
VAR Rate = [Paid / user]
VAR BuyerCounts = CALCULATETABLE(
    SUMMARIZE(FactCustomerFrequency, FactCustomerFrequency[BuyerKey], "BuyerOrders", SUM(FactCustomerFrequency[Orders])),
    KEEPFILTERS(DimExperimentGroup[ExperimentGroup]="control"), KEEPFILTERS(DimHour[HourBand]="Night"))
VAR SumSquares = SUMX(BuyerCounts, [BuyerOrders] ^ 2)
RETURN IF(N > 1, DIVIDE(MAX(0, DIVIDE(SumSquares, N) - Rate ^ 2), N - 1))
```

### Free users

```dax
Free users = CALCULATE([Assigned users], KEEPFILTERS(DimExperimentGroup[ExperimentGroup]="free_delivery"))
```

### Free orders

```dax
Free orders = CALCULATE([Orders], KEEPFILTERS(DimExperimentGroup[ExperimentGroup]="free_delivery"), KEEPFILTERS(DimHour[HourBand]="Night"))
```

### Free variable CM

```dax
Free variable CM = CALCULATE([Variable contribution], KEEPFILTERS(DimExperimentGroup[ExperimentGroup]="free_delivery"), KEEPFILTERS(DimHour[HourBand]="Night"))
```

### Free variable CM / order

```dax
Free variable CM / order = CALCULATE([Variable CM / order], KEEPFILTERS(DimExperimentGroup[ExperimentGroup]="free_delivery"), KEEPFILTERS(DimHour[HourBand]="Night"))
```

### Free / user

```dax
Free / user = DIVIDE([Free orders] + 0, [Free users])
```

### Free CM / user

```dax
Free CM / user = DIVIDE([Free variable CM] + 0, [Free users])
```

### Free rate variance

```dax
Free rate variance = VAR N = [Free users]
VAR Rate = [Free / user]
VAR BuyerCounts = CALCULATETABLE(
    SUMMARIZE(FactCustomerFrequency, FactCustomerFrequency[BuyerKey], "BuyerOrders", SUM(FactCustomerFrequency[Orders])),
    KEEPFILTERS(DimExperimentGroup[ExperimentGroup]="free_delivery"), KEEPFILTERS(DimHour[HourBand]="Night"))
VAR SumSquares = SUMX(BuyerCounts, [BuyerOrders] ^ 2)
RETURN IF(N > 1, DIVIDE(MAX(0, DIVIDE(SumSquares, N) - Rate ^ 2), N - 1))
```

### Order lift

```dax
Order lift = IF([Free / user] > 0 && [Paid / user] > 0, DIVIDE([Free / user], [Paid / user]) - 1)
```

### CM / user change

```dax
CM / user change = IF(NOT ISBLANK([Order lift]), [Free CM / user] - [Paid CM / user])
```

### 95% lower

```dax
95% lower = VAR Spread = 1.96 * SQRT(DIVIDE([Free rate variance], [Free / user] ^ 2)
                        + DIVIDE([Paid rate variance], [Paid / user] ^ 2))
RETURN IF(NOT ISBLANK([Order lift]), (1 + [Order lift]) * EXP(-Spread) - 1)
```

### 95% upper

```dax
95% upper = VAR Spread = 1.96 * SQRT(DIVIDE([Free rate variance], [Free / user] ^ 2)
                        + DIVIDE([Paid rate variance], [Paid / user] ^ 2))
RETURN IF(NOT ISBLANK([Order lift]), (1 + [Order lift]) * EXP(+Spread) - 1)
```

## Paid pilot

### Paid demand

```dax
Paid demand = SELECTEDVALUE(Demand[Factor])
```

### Pilot reference days

```dax
Pilot reference days = CALCULATE(DISTINCTCOUNT(DimDate[Date]), KEEPFILTERS(DimDate[IsLaunchPeriod]="Since launch"), KEEPFILTERS(DimHour[HourBand]="Night"))
```

### Pilot fixed cost

```dax
Pilot fixed cost = VAR RefDays = [Pilot reference days]
VAR HourShare = COUNTROWS(FILTER(VALUES(DimHour[Hour]), DimHour[Hour] < 4)) / 4
RETURN IF(RefDays > 0 && HourShare > 0,
    CALCULATE(SUM(FactStoreNights[StoreCost]), KEEPFILTERS(DimDate[IsLaunchPeriod]="Since launch"), KEEPFILTERS(DimHour[HourBand]="Night")) * DIVIDE(28, RefDays) * HourShare)
```

### Pilot control weight

```dax
Pilot control weight = VAR TotalUsers = CALCULATE([Assigned users], REMOVEFILTERS(DimExperimentGroup))
VAR PaidUsers = CALCULATE([Assigned users], REMOVEFILTERS(DimExperimentGroup), DimExperimentGroup[ExperimentGroup]="control")
RETURN DIVIDE(TotalUsers, PaidUsers)
```

### Pilot base variable

```dax
Pilot base variable = VAR RefDays = [Pilot reference days]
RETURN IF(RefDays > 0, DIVIDE(28, RefDays) *
    SUMX(VALUES(DimStore[City]), CALCULATE([Pilot control weight]) * CALCULATE([Variable contribution], REMOVEFILTERS(DimExperimentGroup), DimExperimentGroup[ExperimentGroup]="control", KEEPFILTERS(DimDate[IsLaunchPeriod]="Since launch"), KEEPFILTERS(DimHour[HourBand]="Night"))))
```

### Pilot base refunds

```dax
Pilot base refunds = VAR RefDays = [Pilot reference days]
RETURN IF(RefDays > 0, DIVIDE(28, RefDays) *
    SUMX(VALUES(DimStore[City]), CALCULATE([Pilot control weight]) * CALCULATE([Refunded GMV], REMOVEFILTERS(DimExperimentGroup), DimExperimentGroup[ExperimentGroup]="control", KEEPFILTERS(DimDate[IsLaunchPeriod]="Since launch"), KEEPFILTERS(DimHour[HourBand]="Night"))))
```

### Pilot base orders

```dax
Pilot base orders = VAR RefDays = [Pilot reference days]
RETURN IF(RefDays > 0, DIVIDE(28, RefDays) *
    SUMX(VALUES(DimStore[City]), CALCULATE([Pilot control weight]) * CALCULATE([Orders], REMOVEFILTERS(DimExperimentGroup), DimExperimentGroup[ExperimentGroup]="control", KEEPFILTERS(DimDate[IsLaunchPeriod]="Since launch"), KEEPFILTERS(DimHour[HourBand]="Night"))))
```

### Pilot variable after refunds

```dax
Pilot variable after refunds = [Pilot base variable] - SELECTEDVALUE(Refund[Leakage], 0) * [Pilot base refunds]
```

### Pilot projected orders

```dax
Pilot projected orders = [Pilot base orders] * [Paid demand]
```

### Demand floor

```dax
Demand floor = IF([Pilot variable after refunds] > 0, DIVIDE([Pilot fixed cost], [Pilot variable after refunds]))
```

### Pilot CM

```dax
Pilot CM = IF(NOT ISBLANK([Paid demand]) && NOT ISBLANK([Pilot fixed cost]), [Pilot variable after refunds] * [Paid demand] - [Pilot fixed cost])
```

### CM at scale

```dax
CM at scale = IF(NOT ISBLANK([Pilot fixed cost]), [Pilot variable after refunds] * SELECTEDVALUE(Curve[Multiplier]) - [Pilot fixed cost])
```

### Pilot interval width

```dax
Pilot interval width = VAR Leak = SELECTEDVALUE(Refund[Leakage], 0)
VAR RefDays = [Pilot reference days]
VAR WeightedCityVariance = SUMX(VALUES(DimStore[City]),
    VAR N = CALCULATE([Assigned users], REMOVEFILTERS(DimExperimentGroup), DimExperimentGroup[ExperimentGroup]="control")
    VAR Weight = CALCULATE([Pilot control weight])
    VAR Buyers = CALCULATETABLE(
        SUMMARIZE(FactCustomerFrequency, FactCustomerFrequency[BuyerKey],
            "NetValue", SUM(FactCustomerFrequency[VariableCM]) - Leak * SUM(FactCustomerFrequency[RefundedGMV])),
        REMOVEFILTERS(DimExperimentGroup), DimExperimentGroup[ExperimentGroup]="control", KEEPFILTERS(DimDate[IsLaunchPeriod]="Since launch"), KEEPFILTERS(DimHour[HourBand]="Night"))
    VAR S = SUMX(Buyers, [NetValue])
    VAR S2 = SUMX(Buyers, [NetValue] ^ 2)
    RETURN DIVIDE(MAX(0, S2 - DIVIDE(S ^ 2, N)), N - 1) * N * Weight ^ 2)
RETURN IF(NOT ISBLANK([Pilot CM]), 1.96 * [Paid demand] * DIVIDE(28, RefDays) * SQRT(WeightedCityVariance))
```

### Pilot 95% low

```dax
Pilot 95% low = IF(NOT ISBLANK([Pilot CM]), [Pilot CM] - [Pilot interval width])
```

### Pilot 95% high

```dax
Pilot 95% high = IF(NOT ISBLANK([Pilot CM]), [Pilot CM] + [Pilot interval width])
```

### Paid-scaled 8-week CM

```dax
Paid-scaled 8-week CM = IF([Pilot reference days]=56, 2 * ([Pilot base variable] - [Pilot fixed cost]))
```

## Readouts

### Decision readout

```dax
Decision readout = "Current selection: " & FORMAT([Orders], "#,0") & " delivered • " & FORMAT([Repeat rate], "0.00%") & " repeat • " & FORMAT([Margin / order], "₹#,0.00") & " contribution per order"
```

### Service readout

```dax
Service readout = "On time against the order promise: " & FORMAT([On-time %], "0.00%") & " • Within 10 minutes: " & FORMAT([Within 10 min], "0.00%") & " • Refunded: " & FORMAT([Refund rate], "0.00%")
```

### Economics readout

```dax
Economics readout = "Store cost " & FORMAT([Store cost], "₹#,0") & " • Refund-adjusted contribution " & FORMAT([Refund-adjusted contribution], "₹#,0")
```

### Experiment readout

```dax
Experiment readout = IF(ISBLANK([Order lift]), "Select both groups and a launch week with night orders.", "Free vs paid: " & FORMAT([Order lift], "+0.00%;-0.00%") & " frequency lift • " & FORMAT([CM / user change], "₹#,0.00") & " change in variable CM per user")
```

### Pilot readout

```dax
Pilot readout = IF(ISBLANK([Pilot CM]), "Select one paid demand level and a launch night.", "Four weeks at " & FORMAT([Paid demand], "0%") & " demand • " & FORMAT([Pilot CM], "₹#,0") & " contribution • 95% interval " & FORMAT([Pilot 95% low], "₹#,0") & " to " & FORMAT([Pilot 95% high], "₹#,0"))
```
