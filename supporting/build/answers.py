"""Typeset the v1.1 questions together with the SQL used to answer each."""
import json,re,textwrap
import publications as g
from publications import (HERE,ROOT,H,txt,page,para,rect,dot,table,note,stroke,teal,blue,ink,coral,muted,line,pale,mint,white)
src=HERE.parent/'analysis'
audit=json.loads((HERE/'checks.json').read_text(encoding='utf8'))
ref=json.loads((HERE.parent/'validation/reference.json').read_text(encoding='utf8'))
a=ref['answers']
assert audit['answers']==a
questions=re.findall(r'^\d+\. (.*)$',(src/'questions.md').read_text(encoding='utf8').replace('**',''),re.M)
assert len(questions)==12
md=(src/'answer_table.md').read_text(encoding='utf8')
for num,title,q in audit['queries']:
    assert ' '.join(q.split()) in ' '.join(md.split())
g.book(ROOT/'Answers.pdf','Zippto Night Owl | Twelve business questions and SQL','ANSWERS')
c=g.c
def finish():
    if c.getPageNumber()>1:c.linkRect('Answer index','p1',(42,H-58,225,H-15),relative=0,thickness=0)
    c.showPage()
def start(section,title,desc):
    page(section,title,desc)
def question(i,y):
    rect(44,y-15,38,21,teal);txt(63,y,f'Q{i:02}',10,'b',white,'center')
    return para(93,y,questions[i-1],503,12.4,16,'b')
def sql(i,y,size=10):
    arr=[]
    for row in audit['queries'][i-1][2].strip().splitlines():
        arr+=textwrap.wrap(row,width=int(522/(size*.551)),subsequent_indent='       ',break_long_words=False,break_on_hyphens=False)
    h=21+len(arr)*(size+2)
    assert y+h<796,(i,y+h)
    rect(44,y,552,h,pale);rect(44,y,3,h,'#A2B9CC')
    for n,row in enumerate(arr):
        txt(57,y+17+n*(size+2),row,size,'m',ink,limit=525)
    return y+h
def bar(y,items,scale,w=316,pitch=26,neg=False):
    for j,(key,value,label,color) in enumerate(items):
        top=y+j*pitch;length=abs(value)*w/scale
        txt(44,top+11,key,11,'b')
        rect(157,top,w,13,pale);rect(157+w-length if neg else 157,top,length,13,color)
        txt(596,top+11,label,11.8,'b',color,'right')
    if neg:stroke(157+w,y-5,157+w,top+17,ink,1)
def share(y,num,den,left,right):
    split=552*num/den
    rect(44,y,552,22,'#CFDFEB');rect(44,y,split,22,teal)
    txt(44,y+44,left,11,'b',teal);txt(596,y+44,right,11,'b',ink,'right')
def flow(y,items):
    w=(552-18*(len(items)-1))/len(items)
    for j,(label,value) in enumerate(items):
        x=44+j*(w+18);rect(x,y,w,58,mint if j==len(items)-1 else pale)
        txt(x+w/2,y+19,label,9.6,'b',muted,'center',w-10)
        txt(x+w/2,y+43,value,16,'b',teal if j==len(items)-1 else ink,'center',w-12)
        if j:
            stroke(x-15,y+29,x-4,y+29,muted);stroke(x-8,y+25,x-4,y+29,muted);stroke(x-8,y+33,x-4,y+29,muted)
start('Business questions   /   Index','Night orders lose ₹21.52 each',
      'Night buyers returned often, but their orders did not cover the overnight store bill. Free delivery raised order frequency and reduced contribution per assigned user.')
rect(44,176,552,88,ink)
for x,k,v in [(60,'Night deliveries','29,343'),(237,'Night repeat rate','85.72%'),(412,'Night contribution','−₹631,513')]:
    txt(x,201,k,10.5,'b',mint);txt(x,242,v,25,'b',white)
txt(44,301,'All 12 answers',16,'b')
txt(596,301,'Select a row to see the chart and SQL.',10.4,'r',muted,'right')
index=[
('Delivered orders after cleaning','316,981 across 16 weeks',2),
('Net GMV by city, ranked','Bengaluru leads at ₹32,123,771.74',2),
('Night share of orders','16.89% of 173,726 deliveries',3),
('Average order value','Night ₹475.08   /   Day ₹575.30',3),
('On time against the promise','Night 80.31%   /   Day 66.58%',4),
('Contribution per order','Night −₹21.52   /   Day ₹97.17',4),
('Lowest night contribution per order','Hyderabad at −₹52.14',5),
('Night repeat rate','85.72% of 8,968 night buyers',5),
('Refunded share of gross GMV','Night 2.72%   /   Day 1.81%',6),
('Duplicates removed','3,702 rows',7),
('Raw UTC timestamps','102,224 rows',7),
('Night orders per assigned user','Free 0.746706   /   Paid 0.650129   /   +14.85%',8)]
for i,(q,v,p) in enumerate(index,1):
    y=316+31*(i-1)
    if i%2:rect(44,y,552,31,pale)
    txt(53,y+20,f'{i:02}',10,'b',teal);txt(86,y+20,q,10.7,'b',ink,limit=201)
    txt(296,y+20,v,10.8,'r',ink,limit=263);txt(586,y+20,f'{p:02}',10,'b',teal,'right')
    c.linkRect(q,'p'+str(p),(44,H-y-31,596,H-y),relative=0,thickness=0)
note(705,'Scope and query setup','Launch covers 28 Sep to 22 Nov 2026. Night starts at midnight and ends just before 04:00 IST. Prices are in rupees. Run the setup in supporting/analysis/analysis.sql before using these SQLite queries. Select the wordmark on any page to return here.')
finish()
start('01 + 02   /   Orders and sales','Bengaluru leads on net GMV','The 16-week count includes eight weeks before night delivery. The city ranking covers only the eight weeks after launch, with refunds attributed to each purchase.')
question(1,188)
flow(211,[('Raw rows','340,249'),('Unique IDs','336,547'),('Non-test rows','335,647'),('Delivered','316,981')])
para(44,295,'Remove 3,702 duplicates and 900 test rows. Exclude 8,661 cancellations and link 10,005 refunds to the purchases they adjust. The result includes 143,255 pre-launch and 173,726 launch-period deliveries.',size=11.5,leading=16)
sql(1,351,10.5)
stroke(44,418,596,418)
question(2,451)
bar(489,[(f'{rank}   {city}',v,f'₹{v:,.2f}',teal if rank==1 else blue) for rank,city,v in a[1]],34000000,w=296,pitch=25)
para(44,608,f'Net GMV totals ₹95,121,024.41. Bengaluru and Mumbai together account for {sum(t[2] for t in a[1][:2])/sum(t[2] for t in a[1]):.2%} of the total.',size=11)
sql(2,636,10.2)
finish()
start('03 + 04   /   Order mix','One in six deliveries came at night','Night orders accounted for 16.89% of deliveries. Their average basket was ₹100.22 smaller than the daytime average.')
question(3,185)
txt(44,237,'16.89%',32,'b',teal);txt(188,235,'29,343 night orders out of 173,726 deliveries',13,'b')
share(258,29343,173726,'Night    29,343','Day    144,383    /    83.11%')
sql(3,331)
stroke(44,430,596,430)
question(4,464)
bar(508,[(s,v,f'₹{v:,.2f}',teal if i==0 else blue) for i,(s,v) in enumerate(a[3])],600,w=334,pitch=36)
table(585,[['Hour band','Gross GMV','Orders','Gross AOV']]+[[s,f'₹{a[8][i][2]:,.2f}',f'{a[4][i][2]:,}',f'₹{v:,.2f}'] for i,(s,v) in enumerate(a[3])],[120,168,131,133],26)
para(44,686,'AOV divides gross GMV by delivered orders. Refunds reduce net GMV separately.',size=11)
sql(4,708)
finish()
start('05 + 06   /   Service and earnings','Night has a longer delivery promise','At night, 80.31% of orders met a 15-minute promise. With a common 10-minute cutoff, only 28.35% qualified at night, compared with 66.58% by day.')
question(5,177)
table(211,[['Period','Promise','Met promise','On time','Within 10 min'],['Night','15 min','23,566 / 29,343','80.31%','28.35%'],['Day','10 min','96,136 / 144,383','66.58%','66.58%']],[82,81,152,103,134],26)
sql(5,301,9.7)
stroke(44,426,596,426)
last=question(6,454)
flow(last+17,[('Night revenue','₹113.71'),('After rider cost','₹55.71'),('After packaging','₹48.71'),('After store cost','−₹21.52')])
para(44,last+98,'Day earns ₹97.17 per order. Revenue is 22% of GMV after discounts plus the delivery fee. The night bill covers 16 stores × 56 nights × ₹2,300, including any idle nights. All 896 store-nights had deliveries. The ₹70.23 store cost per order applies only at night. Deducting 22% of refunded GMV would change the margins to −₹24.36 at night and ₹94.88 by day.',size=11.1,leading=15)
sql(6,681,10)
finish()
start('07 + 08   /   Geography and retention','All four cities lost money at night','Hyderabad lost the most per order. Gurugram lost slightly more in total because it handled more orders. The two measures answer different questions.')
question(7,177)
bar(202,[(s,abs(v),f'−₹{abs(v):.2f}',coral if s=='Hyderabad' else muted) for s,v in sorted(ref['cityNight'].items(),key=lambda x:x[1])],55,w=345,pitch=23,neg=True)
txt(502,299,'₹0',9,'r',muted,'center')
sql(7,310,9.7)
stroke(44,480,596,480)
question(8,508)
share(545,7687,8968,'2+ night orders    7,687 buyers    /    85.72%','One order    1,281 buyers')
para(44,613,'Of 8,968 night buyers, 7,687 ordered at least twice. Daytime repeat was 80.20% over the same eight weeks. Customers can appear in both groups.',size=11,leading=15)
sql(8,645,9.5)
finish()
start('09   /   Refunds','Refunds take a larger share at night','Refunded GMV accounted for 2.72% of night sales and 1.81% of day sales. The difference was 0.91 percentage points.')
question(9,181)
bar(225,[(r[0],r[3],f'{r[3]:.2f}%',teal if i==0 else blue) for i,r in enumerate(a[8])],3,w=356,pitch=34)
table(306,[['Band','Refunded GMV','Gross GMV','Refund rate']]+[[s,f'₹{r:,.2f}',f'₹{gross:,.2f}',f'{pct:.2f}%'] for s,r,gross,pct in a[8]],[98,164,164,126],30)
txt(44,439,'Why the purchase clock matters',15,'b')
flow(459,[('Refund row','ID ends in -R'),('Link to purchase','Remove -R'),('Use original','City + IST band')])
para(44,546,'All 10,005 refunds arrived six hours after purchase. That delay moved 4,303 across the day/night boundary and 33 across launch. Using refund timestamps would have produced a 3.71% night rate. Matching purchase IDs gives 2.72%.',size=11.6)
para(44,618,'There were 66 full refunds and 9,939 partial refunds. Every refund matched a delivered order. The rate measures refunded value as a share of gross sales.',size=11.6)
sql(9,678,10.4)
finish()
start('10 + 11   /   Data quality','Count raw rows before exclusions','The duplicate and timestamp audits start with all 340,249 rows. After converting UTC timestamps and standardizing city names, repeat copies of an ID agree.')
question(10,184)
flow(207,[('Exact copies','1,133'),('Other copies','2,569'),('Duplicates removed','3,702')])
para(44,296,'The removed rows include 3,461 deliveries, 123 refunds, 101 cancellations and 17 test rows. Deduplication left 336,547 unique IDs. The status counts exclude tests to prevent double counting.',size=11.5)
sql(10,349,10.4)
stroke(44,420,596,420)
question(11,453)
txt(44,509,'102,224',30,'b',teal);txt(192,506,'legacy_pos rows ended in Z and needed a 5 h 30 min shift.',12,'b')
table(538,[['Clock used','Launch deliveries','Night orders','Night share'],['As stamped','173,555','23,837','13.73%'],['IST','173,726','29,343','16.89%']],[140,153,129,130],27)
para(44,645,'Using the first copy of each delivered ID, the correction moved 8,835 deliveries into Night and 6,767 out of it over 16 weeks. It also moved 171 across launch. App times were already local.',size=11.5,leading=16)
sql(11,710,10.4)
finish()
start('12   /   Fee experiment','Free delivery lifted frequency by 14.85%','The lift weakened over eight weeks. Variable contribution fell by ₹12.48 per assigned user, with a 95% confidence interval from −₹14.16 to −₹10.80.')
question(12,174)
table(213,[['Assignment','Assigned users','Night orders','Orders per user'],['Free delivery','21,098','15,754','0.746706'],['Paid control','20,902','13,589','0.650129']],[138,134,123,157],24)
txt(44,317,'Weekly lift against control',13,'b')
txt(596,317,'All assigned users, including non-buyers',10,'r',muted,'right')
X=lambda i:93+i*68
Y=lambda v:427-2.14*v
for v in [0,20,40]:
    stroke(78,Y(v),592,Y(v),line if v else muted);txt(67,Y(v)+4,str(v)+'%',9,'r',muted,'right')
for i,v in enumerate(ref['weeklyLift']):
    if i:stroke(X(i-1),Y(ref['weeklyLift'][i-1]),X(i),Y(v),teal,2)
    dot(X(i),Y(v),3.6)
    txt(X(i),Y(v)-10,f'{v:+.2f}%',9.3,'b',teal,'center')
    txt(X(i),446,f'W{i+9:02}',9.5,'r',muted,'center')
para(44,475,'Lift divides the free group’s unrounded rate by control’s rate and subtracts one. The pooled 95% interval is +10.09% to +19.83%. The final week alone showed almost no difference.',size=11.4,leading=16)
sql(12,516,10.3)
finish();c.save()
print('Wrote eight linked pages and all twelve SQL queries.')
