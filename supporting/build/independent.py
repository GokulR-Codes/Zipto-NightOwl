"""Reconstruct all KPIs from original CSVs in pandas. No SQL or report formulas imported."""
import argparse, csv, json, math, re, subprocess
from pathlib import Path
import numpy as np
import pandas as pd
import pymupdf
from scipy import stats

base=Path(__file__).resolve().parent
out=base.parent/'validation'
out.mkdir(exist_ok=True)
root=base.parents[1]
default=base.parent/'data'
if not default.exists(): default=root.parent/'1797833337810-zippto_night_owl_v1.1'
parser=argparse.ArgumentParser()
parser.add_argument('--data-dir',type=Path,default=default)
raw=parser.parse_args().data_dir
def load(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def frame(name): return pd.read_csv(raw/(name+'.csv'),keep_default_na=False)
def same(a,b): np.testing.assert_allclose(a,b,atol=1e-6,rtol=0)
def money(v): return round(float(v),2)
def save_csv(name,rows):
    with (out/name).open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows(rows)
subprocess.run(['node',base/'verify_dashboard.cjs',root/'bonus/Ask the Data.html',out/'dashboard.json'],check=True)
html=load(out/'dashboard.json')
sql=load(base/'checks.json')
cost=load(raw/'cost_sheet.json')
bonus=load(base/'bonus.json')
orders=frame('orders')
stores=frame('stores').set_index('store_id',verify_integrity=True)
users=frame('customers').set_index('customer_id',verify_integrity=True)
arms=frame('experiment_assignment').set_index('customer_id',verify_integrity=True)
rates=frame('cost_rider_by_hour').set_index('hour',verify_integrity=True).rider_cost_per_order
assert set(users.index)==set(arms.index) and arms.assigned_at.eq('2026-09-28').all()
users=users.join(arms)
utc=orders.created_at.str.endswith('Z')
assert utc.equals(orders.source_system.eq('legacy_pos'))
city=orders.city.str.strip().str.lower().replace(dict(blr='bengaluru',bangalore='bengaluru',hyd='hyderabad',bombay='mumbai',gurgaon='gurugram'))
assert city.equals(orders.store_id.map(stores.city).str.lower())
assert orders.city.ne(orders.store_id.map(stores.city)).sum()==102359
assert orders.duplicated().sum()==1133
orders['naive']=pd.to_datetime(orders.created_at.str[:19],format='mixed')
orders['t']=orders.naive+pd.to_timedelta(utc.astype(int)*330,unit='min')
orders['city']=orders.store_id.map(stores.city)
canon=orders.drop(columns=['created_at','source_system','naive']).drop_duplicates()
assert canon.order_id.is_unique
clean=canon[~canon.is_test]
refund=clean[clean.status=='REFUNDED'].copy()
assert refund.order_id.str.endswith('-R').all() and (refund.gmv<0).all()
refund.index=refund.order_id.str[:-2]
full=clean[clean.status=='DELIVERED'].set_index('order_id').copy()
assert refund.index.isin(full.index).all()
orig=full.loc[refund.index]
assert (refund.t.to_numpy()-orig.t.to_numpy()==np.timedelta64(6,'h')).all()
assert ((refund.t.dt.hour<4)!=(orig.t.dt.hour<4)).sum()==4303
assert ((refund.t>='2026-09-28')!=(orig.t>='2026-09-28')).sum()==33
assert (orig.gmv==-refund.gmv).sum()==66 and (orig.gmv>=-refund.gmv).all()
assert full.city.equals(full.customer_id.map(users.city))
assert full.t.min().date().isoformat()=='2026-08-03' and full.t.max().date().isoformat()=='2026-11-22'
assert [len(orders),len(canon),int(canon.is_test.sum()),int(clean.status.eq('CANCELLED').sum()),len(refund)]==[340249,336547,900,8661,10005]
full['hr']=full.t.dt.hour
naive=orders.drop_duplicates('order_id').set_index('order_id').loc[full.index].naive
n0=naive.dt.hour<4
n1=full.hr<4
assert [(~n0&n1).sum(),(n0&~n1).sum(),(n0&(full.t<'2026-09-28')).sum(),((naive<'2026-09-28')&(full.t>='2026-09-28')).sum()]==[8835,6767,3438,171]
full['refund']=(-refund.gmv).reindex(full.index,fill_value=0)
full['arm']=full.customer_id.map(arms.experiment_group)
full['on']=full.delivered_minutes.astype(float)<=full.promised_minutes
full['varcm']=(full.gmv-full.discount)*cost['gross_margin_on_goods']+full.delivery_fee-full.hr.map(rates)-cost['packaging_cost_per_order']
assert full.varcm.notna().all()
post=full[full.t>='2026-09-28'].copy()
post['w']=((post.t-pd.Timestamp('2026-09-28')).dt.days//7)+9
night=post[post.hr<4]; day=post[post.hr>=4]
active=stores[stores.night_enabled]
fixed=cost['night_store_cost_per_store_per_night_inr']
schedule=pd.MultiIndex.from_product([active.index,pd.date_range('2026-09-28','2026-11-22')])
occupied=night.groupby(['store_id',night.t.dt.normalize()]).size().reindex(schedule,fill_value=0)
assert len(occupied)==896 and occupied.min()>0 and occupied.sum()==len(night)
bill=fixed*len(schedule)
def counts(df):return df.customer_id.value_counts().reindex(users.index,fill_value=0)
def total(df,col):return df.groupby('customer_id')[col].sum().reindex(users.index,fill_value=0)
cnt=counts(night); free=users.experiment_group=='free_delivery'
net=(post.gmv-post.refund).groupby(post.city).sum().sort_values(ascending=False)
cn=night.groupby('city')
cm=(cn.varcm.sum()-active.groupby('city').size()*56*fixed)/cn.size()
freq=[cnt[mask].mean() for mask in (free,~free)]
independent=[[[len(full)]],[[i,s,money(v)] for i,(s,v) in enumerate(net.items(),1)],
 [[len(night),len(post),money(100*len(night)/len(post))]],[],[],[],[[cm.idxmin(),money(cm.min())]],
 [[int((cnt>=2).sum()),int((cnt>0).sum()),money(100*(cnt>=2).sum()/(cnt>0).sum())]],[],
 [[len(orders)-len(canon)]],[[int(utc.sum())]],[]]
checks=[['Requirement','Measure','Raw CSV','Dashboard','Difference','Method','Status']]
def test(q,metric,x,y,digits=2):
    a=round(float(x),digits);b=round(float(y),digits)
    assert a==b,(q,metric,x,y)
    checks.append([q,metric,a,b,round(b-a,digits),'pandas vs embedded HTML runtime, rounded to '+str(digits)+' places','PASS'])
test('Q1','All deliveries',len(full),html['all']['orders'],0)
for rank,(city,value) in enumerate(net.items(),1):
    both=html['byCity'][html['cities'].index(city)]
    test('Q2',str(rank)+' '+city,value,sum(i['gmv']-i['refunded'] for i in both)/100)
    test('Q7',city+' night CM per order',cm[city],both[0]['margin']/both[0]['orders'])
test('Q3','Night share %',len(night)*100/len(post),100*html['band'][0]['orders']/html['post']['orders'])
for j,(band,d) in enumerate([('Night',night),('Day',day)]):
    h=html['band'][j];n=len(d);margin=d.varcm.sum()-(bill if not j else 0)
    independent[3].append([band,money(d.gmv.mean())])
    independent[4].append([band,int(d.on.sum()),n,money(100*d.on.mean())])
    independent[5].append([band,n,money(margin),money(margin/n)])
    independent[8].append([band,money(d.refund.sum()),money(d.gmv.sum()),money(100*d.refund.sum()/d.gmv.sum())])
    test('Q4',band+' gross AOV',d.gmv.mean(),h['gmv']/100/h['orders'])
    test('Q5',band+' on time %',100*d.on.mean(),100*h['onTime']/h['orders'])
    test('Q6',band+' CM per order',margin/n,h['margin']/h['orders'])
    test('Q6',band+' contribution',margin,h['margin'])
    test('Q9',band+' refund %',100*d.refund.sum()/d.gmv.sum(),100*h['refunded']/h['gmv'])
test('Q8','Night repeat %',independent[7][0][2],100*html['band'][0]['repeated']/html['band'][0]['buyerCount'])
test('Q10','Duplicate rows',len(orders)-len(canon),html['cleanup']['duplicates'],0)
test('Q11','UTC rows',utc.sum(),html['cleanup']['utc'],0)
lift=money(100*(freq[0]/freq[1]-1))
hrates=[]
for i,(lab,mask) in enumerate([('free_delivery',free),('control',~free)]):
    independent[11].append([lab,int(mask.sum()),int(cnt[mask].sum()),round(float(freq[i]),6),lift if not i else None])
    hrates.append(html['byArm'][i]['orders']/sum(r[i] for r in html['roster']))
    test('Q12',lab+' orders per assigned user',freq[i],hrates[i],6)
test('Q12','Lift %',lift,100*(hrates[0]/hrates[1]-1))
for i,ans in enumerate(independent): assert ans==sql['answers'][i],(i+1,ans,sql['answers'][i])
for row in sql['economics']:
    sub=(night if row['band']=='Night' else day)
    sub=sub[sub.city==row['city']]
    fixed_city=56*fixed*sum(active.city==row['city']) if row['band']=='Night' else 0
    same([row[k] for k in ['orders','gross','discount','fee','refund','margin','fixed','rider','pack','revenue']],
         [len(sub),sub.gmv.sum(),sub.discount.sum(),sub.delivery_fee.sum(),sub.refund.sum(),sub.varcm.sum()-fixed_city,
          fixed_city,sub.hr.map(rates).sum(),len(sub)*cost['packaging_cost_per_order'],((sub.gmv-sub.discount)*cost['gross_margin_on_goods']+sub.delivery_fee).sum()])
    h=html['byCity'][html['cities'].index(row['city'])][int(row['band']=='Day')]
    same([h['orders'],h['gmv'],h['refunded'],h['onTime'],h['margin'],h['buyerCount'],h['repeated']],
         [len(sub),sub.gmv.sum()*100,sub.refund.sum()*100,sub.on.sum(),row['margin'],sub.customer_id.nunique(),(sub.customer_id.value_counts()>1).sum()])
var=total(night,'varcm');rev=total(night,'refund')
for city,p in sql['pilot'].items():
    pop=users.city==city
    for case in p['scenarios']:
        a=(var-case['leakage']*rev)[pop&~free]*pop.sum()*case['demand']/2
        m=a.mean()-fixed*28*sum(active.city==city)
        half=1.96*a.sem()
        same([m,half,m-half,m+half],[case[k] for k in ['margin','half_width','low','high']])
for city,store,nights,fixed8,n,obs,paidn,paidcm,ref in sql['stores']:
    s=night[night.store_id==store]
    ctrl=s[s.arm=='control'];pop=users.city==city; weight=pop.sum()/(pop&~free).sum()
    same([56,56*fixed,len(s),s.varcm.sum()-56*fixed,len(ctrl)*weight,ctrl.varcm.sum()*weight-56*fixed,s.refund.sum()],
         [nights,fixed8,n,obs,paidn,paidcm,ref])
effects=[]; pvals=[]
for name,y,den in [('Conversion',(cnt>0).astype(float),None),('Frequency',cnt,None),('AOV',total(night,'gmv'),cnt),('Variable CM per user',var,None)]:
    values=[];variance=0
    for mask in (free,~free):
        subset=y[mask];n=len(subset)
        denominator=den[mask] if den is not None else np.ones(n)
        mean=subset.sum()/denominator.sum()
        variance+=np.sum((subset-mean*denominator)**2)*n/(n-1)/denominator.sum()**2
        values.append(mean)
    delta=values[0]-values[1];radius=stats.norm.ppf(.975)*variance**.5
    pvals.append(2*stats.norm.sf(abs(delta)/variance**.5))
    effects.append([name,*values,delta,delta-radius,delta+radius])
order=np.argsort(pvals)
holm=np.minimum(1,np.maximum.accumulate(np.array(pvals)[order]*np.arange(4,0,-1)))[np.argsort(order)]
for row,p,expected in zip(effects,holm,['0.755','4.93e-10','0.755','1.65e-47']):
    assert f'{p:.3g}'==expected,(row,p)
    row.append(p)
weekly=night.groupby(['customer_id','w']).size().unstack(fill_value=0).reindex(users.index,fill_value=0)
a=weekly[free];b=weekly[~free]
wlift=100*(a.mean()/b.mean()-1)
diff=np.diff(np.eye(8),axis=0)
v=diff@(a.mean()-b.mean()).values
V=diff@(a.cov().values/len(a)+b.cov().values/len(b))@diff.T
chi=v@np.linalg.solve(V,v)
assert round(chi,2)==67.26
assert round(stats.chisquare([len(a),len(b)]).pvalue,3)==.339
assert round(stats.chi2_contingency(pd.crosstab(free,users.city)).pvalue,3)==.492
before=counts(full[full.t<'2026-09-28']);after=counts(day)
for key,y,mask in [('afterGap',after,cnt>0),('changeGap',after-before,cnt>0),('assignmentDayGap',after,free)]:
    x,z=y[mask],y[~mask];gap=x.mean()-z.mean();err=stats.norm.ppf(.975)*math.hypot(x.sem(),z.sem())
    same([gap,gap-err,gap+err],[bonus['cohort'][key][k] for k in ('value','low','high')])
hist=weekly.sum().values;fc=bonus['forecast']
assert hist.tolist()==[w['orders'] for w in fc['history']]
errors=[abs(hist[t]-hist[i-1]) for i in range(4,8) for t in range(i,8)]
same([max(errors),np.mean(errors),hist[-1]*4],[fc['radius'],fc['validation'][0]['mae'],fc['total']])
assert all(sum(r['cities'].values())==r['orders']==hist[-1] for r in fc['weeks'])
with pymupdf.open(root/'Dashboard.pdf') as doc:
    assert len(doc)==5
    pages=[re.sub(r'[\s,₹]','',p.get_text()) for p in doc]
    for i,(city,amount) in enumerate(net.items()):
        assert city+f'{amount:.2f}' in pages[0]
        for band,d in [('Night',night),('Day',day)]:
            z=d[d.city==city]
            part=f"{city}{band}{len(z)}{z.gmv.mean():.2f}"
            assert part+f"{z.on.mean():.2%}{(z.delivered_minutes.astype(float)<=10).mean():.2%}{z.refund.sum()/z.gmv.sum():.2%}{z.refund.sum():.2f}" in pages[1]
            assert part in pages[2]
            if band=='Night':assert f'{cm[city]:.2f}' in pages[2]
    for row in sql['stores']:assert row[1] in pages[4] and f'{row[7]:.2f}' in pages[4]
    assert '210982090215754135890.74670.6501+14.85%-12.48' in pages[3]
    assert '2934316.89%85.72%-631513.43' in pages[0]
save_csv('comparison.csv',checks)
save_csv('experiment.csv',[['Metric','Free','Control','Difference','Lower 95%','Upper 95%','Holm p'],*effects])
(out/'reference.json').write_text(json.dumps(dict(answers=independent,weeklyLift=wlift.tolist(),wald=chi,
    weeklyNight=hist.tolist(),cityNight=cm.to_dict(),storeBill=int(bill),dayRepeat=100*(after>=2).sum()/(after>0).sum()),indent=2),encoding='utf8')
print('Independent CSV reconciliation passed. Q1-Q12, 8 city/band combinations, 24 cases, 16 stores, four experimental outcomes, novelty, cohort and forecast.')
