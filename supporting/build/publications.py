"""Vector charts for the question book and companion bonus brief."""
import csv, json, re, textwrap
from pathlib import Path
from datetime import date
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics as metrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
BONUS=ROOT/'bonus'
W,H=640,842
ink='#132C45'; teal='#006F68'; muted='#486178'; mint='#DCFAEB'; coral='#B7452F'
line='#D6E0E7'; pale='#F0F5F8'; white='#FFFFFF'; blue='#3862AA'
for name,font in [('r','segoeui'),('b','segoeuib'),('m','consola'),('s','georgiab')]:
    metrics.registerFont(TTFont(name, 'C:/Windows/Fonts/'+font+'.ttf'))

def txt(x,y,value,size=11,f='r',color=ink,align='left',limit=None):
    value=str(value)
    if limit: size=min(size,limit*size/max(1,metrics.stringWidth(value,f,size)))
    c.setFont(f,size);c.setFillColor(HexColor(color))
    {'left':c.drawString,'right':c.drawRightString,'center':c.drawCentredString}[align](x,H-y,value)
def rect(x,y,w,h,col):
    c.setFillColor(HexColor(col));c.rect(x,H-y-h,w,h,fill=1,stroke=0)
def stroke(x,y,X,Y,col=line,width=1):
    c.setStrokeColor(HexColor(col));c.setLineWidth(width);c.line(x,H-y,X,H-Y)
def dot(x,y,r,col=teal):
    c.setFillColor(HexColor(col));c.circle(x,H-y,r,fill=1,stroke=0)
def para(x,y,value,width=552,size=12,leading=17,f='r',col=ink):
    row=''
    for word in value.split():
        if metrics.stringWidth((row+' '+word).strip(),f,size)>width:
            txt(x,y,row,size,f,col);row='';y+=leading
        row=(row+' '+word).strip()
    if row:txt(x,y,row,size,f,col)
    return y
def page(label,title,subtitle):
    n=c.getPageNumber()
    c.bookmarkPage('p'+str(n)); c.addOutlineEntry(title,'p'+str(n))
    rect(0,0,W,6,teal)
    # Crescent and wordmark
    dot(54,38,11,ink);dot(58,34,9,white)
    txt(75,42,'ZIPPTO  /  NIGHT OWL',11,'b')
    txt(596,42,label.upper(),10,'b',teal,'right')
    stroke(44,59,596,59)
    txt(43,101,title,26,'s',ink,limit=553)
    para(44,128,subtitle,552,12,17,'r',muted)
    stroke(44,801,596,801)
    txt(44,820,'Zippto v1.1    /    3 Aug – 22 Nov 2026    /    IST',9,'r',muted)
    txt(596,820,f'{series}     /     {n:02}',9,'b',teal,'right')
def table(y,rows,widths,h=30,sz=10.8):
    for i,row in enumerate(rows):
        x=44
        rect(x,y,552,h,ink if i==0 else pale if i%2 else white)
        for j,(v,w) in enumerate(zip(row,widths)):
            txt(x+w-9 if j else x+9,y+h/2+3.7,v,sz,'b' if i*j==0 else 'r',white if i==0 else ink,'right' if j else 'left',w-15)
            x+=w
        y+=h
    stroke(44,y,596,y)
    return y
def note(y,head,body):
    rect(44,y,552,80,pale);rect(44,y,4,80,teal)
    txt(60,y+22,head,12,'b',teal)
    assert para(60,y+42,body,519,10.8,14)<=y+73
def book(path,title,name):
    global c,series
    series=name
    c=canvas.Canvas(str(path),pagesize=(W,H),pageCompression=1)
    c.setAuthor('Zippto Night Owl analysis');c.setTitle(title)
def datefmt(s):
    d=date.fromisoformat(s);return f'{d.day} {d:%b}'
def bonus(data):
    BONUS.mkdir(exist_ok=True)
    book(BONUS/'Bonus Analysis.pdf','Night Owl | Daytime ordering and four-week demand','BONUS')
    a=data['cohort']; b=data['forecast']
    page('01   /   Customer behaviour','Do night users order more by day?',
         'The two groups averaged almost exactly the same number of daytime orders after launch. The estimated difference is small enough to be consistent with chance.')
    rect(44,176,552,92,ink)
    for x,k,lab in [(61,'night','Night buyers'),(244,'noNight','No night orders'),(425,'afterGap','Difference per user')]:
        v=a[k]['afterPerUser'] if k!='afterGap' else a[k]['value']
        txt(x,201,lab,11,'b',mint);txt(x,246,format(v,'+.3f' if k=='afterGap' else '.3f'),31,'b',white)
    txt(44,306,'Daytime orders per customer across two eight-week periods',14,'b')
    table(323,[['Cohort','Customers','Before launch','After launch','Active by day']]+
          [[lab,f"{a[k]['users']:,}",f"{a[k]['beforePerUser']:.3f}",f"{a[k]['afterPerUser']:.3f}",f"{a[k]['afterActive']:.2%}"] for lab,k in [('Night buyers','night'),('No night orders','noNight')]], [132,98,108,107,107])
    para(44,435,'The roster includes zero-order customers. The groups reflect night purchases from 28 Sep to 22 Nov. Day runs from 04:00 to midnight. Active means at least one daytime order after launch.',552,10.8,15,'r',muted)
    txt(44,493,'Every 95% confidence interval includes zero',14,'b')
    txt(44,513,'Difference in daytime orders per user',10.8,'r',muted)
    X=lambda v: 348+1120*v
    for v in [-.1,-.05,0,.05,.1]:
        x=X(v);stroke(x,531,x,657,muted if v==0 else line)
        txt(x,673,'0' if not v else f'{v:+.2f}',9,'r',muted,'center')
    for i,(k,lab) in enumerate([('afterGap','Night buyers vs others'),('changeGap','Change in that gap'),('assignmentDayGap','Free offer vs control')]):
        d=a[k];y=550+i*43
        txt(44,y+4,lab,11,'b')
        stroke(X(d['low']),y,X(d['high']),y,teal,3);dot(X(d['value']),y,5)
        txt(596,y+4,f"{d['low']:+.3f} to {d['high']:+.3f}",10,'m',ink,'right')
    note(702,'What the comparison tells us','Customers chose whether to order at night. That choice can reflect existing habits. The separate comparison by assigned fee offer also finds no clear change in daytime orders (+0.033 per user).')
    c.showPage()
    page('02   /   Demand forecast','Four weeks of night demand',
         'Plan for 14,152 delivered night orders from 23 November to 20 December 2026 if hours, stores and the mix of paid and free delivery stay the same.')
    txt(44,188,'Delivered night orders per week',14,'b')
    txt(596,188,'Forecast from 22 Nov',10,'b',teal,'right')
    X=lambda i:90+44*i
    Y=lambda n:380-(n-3300)*.236
    rect(X(7.5),206,596-X(7.5),174,pale)
    rect(X(7.5),Y(3637),596-X(7.5),Y(3439)-Y(3637),'#BDE9DE')
    for n in [3400,3600,3800,4000]:
        stroke(79,Y(n),596,Y(n));txt(72,Y(n)+3,f'{n:,}',9,'r',muted,'right')
    history=[r['orders'] for r in b['history']];pred=[r['orders'] for r in b['weeks']]
    for i,n in enumerate(history+pred):
        col=teal if i>=8 else ink
        if i:stroke(X(i-1),Y(prev),X(i),Y(n),col,2)
        dot(X(i),Y(n),3.5,col)
        if i in [0,3,7,11]:txt(X(i),Y(n)+(19 if i==3 else -11),f'{n:,}',10,'b',col,'center')
        txt(X(i),397,datefmt((b['history']+b['weeks'])[i]['start']),8.7,'r',col,'center')
        prev=n
    txt(48,422,'●  Observed',10,'b');txt(157,422,'●  Forecast',10,'b',teal);rect(266,412,15,10,'#BDE9DE')
    txt(289,422,'Planning range of 3,439 to 3,637 orders per week',10,'r',muted)
    cities=['Bengaluru','Mumbai','Gurugram','Hyderabad']
    rows=[['Week starting',*cities,'Total']]
    for r in b['weeks']: rows.append([datefmt(r['start']),*[f"{r['cities'][s]:,}" for s in cities],f"{r['orders']:,}"])
    table(443,rows,[110,92,83,94,95,78],26)
    txt(44,608,'Why use the last observed week?',14,'b')
    para(44,632,'Across 10 overlapping predictions made with at least four weeks of history, the last week missed by 45.4 orders on average (1.27% weighted absolute error). The four-week average missed by 122.8 and the damped trend by 134.6. The city split uses the last four weeks of demand.',size=11.5)
    note(702,'Use the shaded range for planning','The band spans the largest backtest miss, 99 orders in either direction. Eight observed weeks cannot establish a reliable probability for that range. Refit the forecast if delivery fees or store coverage change.')
    c.showPage()
    page('03   /   Ask the data','Explore the orders offline','Open Ask the Data.html in a browser. Choose an example or type a question in the chat. Answers are calculated locally from the same cleaned orders as the report.')
    for i,(q,ans,detail) in enumerate([
        ('Do night users order more during the day?', '3.439 versus 3.437 daytime orders per customer.','This comparison includes all 42,000 customers.'),
        ('Forecast the next four weeks.', '14,152 night orders across four weeks.','Try “Forecast for Bengaluru” to see the city allocation.'),
        ('SBEN01 night margin','+₹0.25 per order and +₹636.62 in total.','The result covers 2,588 delivered orders. Totals use unrounded values.'),
        ('Paid pilot Bengaluru 90% demand 22% leakage','The four-week scenario loses ₹4,772.','With no refund deduction, the same demand assumption gives a gain of ₹8,184.')]):
        y=181+i*126
        rect(44,y,552,107,pale);rect(44,y,4,107,teal)
        txt(62,y+25,q,13,'b',teal);txt(62,y+58,ans,14,'b')
        txt(62,y+85,detail,10.7,'r',muted)
    note(702,'Which questions work?','The chat recognizes specific metrics and filters. Include a city, store ID, week, hour band or assignment in your question. Forecasts support city totals. Pilot scenarios use paid control behaviour and the full store bill.')
    c.showPage();c.save()
    with (BONUS/'Forecast.csv').open('w',encoding='utf8',newline='') as f:
        out=csv.writer(f);out.writerow(['Start IST','End IST',*cities,'Orders','Planning low','Planning high'])
        for r in b['weeks']:out.writerow([r['start'],r['end'],*[r['cities'][s] for s in cities],r['orders'],r['low'],r['high']])

if __name__=='__main__':
    bonus(json.loads((HERE/'bonus.json').read_text(encoding='utf8')))
