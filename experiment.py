from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
ROOT=Path(__file__).resolve().parent
RAW=ROOT/'data/raw'; P=ROOT/'data/processed'; OUT=ROOT/'reports'; OUT.mkdir(exist_ok=True)
a=pd.read_csv(RAW/'experiment_assignment.csv'); assert a.customer_id.is_unique
assert set(a.experiment_group)=={'free_delivery','control'}
d=pd.read_csv(P/'clean_orders.csv',low_memory=False); ledger=pd.read_csv(P/'store_nights.csv')
n=d[d.since_launch & d.hour_band.eq('Night')].copy()
assert ledger.orders.sum()==len(n)
# Full store fixed costs are common to both arms. For incremental effects use margin before fixed cost.
# Also report allocated accounting margin, not a causal incremental cost.
n=n.merge(ledger[['store_id','date','orders','store_cost']],on=['store_id','date'],validate='many_to_one')
n['allocated_margin']=n.margin_before_store-n.store_cost/n.orders
zero_cost=ledger.loc[ledger.orders.eq(0),'store_cost'].sum()
assert zero_cost==0, 'Zero-order store costs require separate allocation policy for accounting arm comparison'
def population(rows):
    x=rows.groupby('customer_id').agg(orders=('order_id','size'),gmv=('gmv','sum'),variable_margin=('margin_before_store','sum'),allocated_margin=('allocated_margin','sum'))
    u=a.merge(x,on='customer_id',how='left',validate='one_to_one'); cols=list(x.columns); u[cols]=u[cols].fillna(0); u['conversion']=u.orders.gt(0).astype(int); return u
u=population(n)
def diff(x,y):
    x=np.asarray(x,float); y=np.asarray(y,float); v=x.var(ddof=1)/len(x); w=y.var(ddof=1)/len(y); se=np.sqrt(v+w); delta=x.mean()-y.mean(); df=(v+w)**2/(v*v/(len(x)-1)+w*w/(len(y)-1)) if se else np.inf; q=stats.t.ppf(.975,df); return delta,delta-q*se,delta+q*se,2*stats.t.sf(abs(delta/se),df) if se else (1. if delta==0 else 0.)
def arms(u): return u[u.experiment_group.eq('free_delivery')],u[u.experiment_group.eq('control')]
t,c=arms(u)
rows=[]
for col,label,scale in [('conversion','Night conversion (%)',100),('orders','Night orders / assigned user',1),('variable_margin','Variable margin / assigned user (INR)',1),('allocated_margin','Allocated margin / assigned user (INR)',1)]:
    delta,lo,hi,p=diff(t[col],c[col]); rows.append([label,t[col].mean()*scale,c[col].mean()*scale,delta*scale,lo*scale,hi*scale,p])
# Ratio-of-sums AOV; delta-method influence values clustered by randomized customer.
def ratio(g):
    r=g.gmv.sum()/g.orders.sum(); influence=(g.gmv-r*g.orders)/g.orders.mean(); return r,influence+r
rt,it=ratio(t); rc,ic=ratio(c); delta,lo,hi,p=diff(it,ic); rows.append(['Night AOV (INR)',rt,rc,delta,lo,hi,p])
result=pd.DataFrame(rows,columns=['metric','free_delivery','control','difference','ci_low','ci_high','p_value']); result.to_csv(OUT/'experiment_results.csv',index=False)
# Relative frequency lift via delta method on log ratio.
rt=t.orders.mean(); rc=c.orders.mean(); se=np.sqrt(t.orders.var(ddof=1)/len(t)/rt**2+c.orders.var(ddof=1)/len(c)/rc**2); lift=100*(rt/rc-1); ci=100*(np.exp(np.log(rt/rc)+np.array([-1,1])*1.96*se)-1)
# Randomization: sample ratio mismatch against declared 50:50, pre-treatment orders, city, tenure.
pre=d[~d.since_launch].groupby('customer_id').agg(pre_orders=('order_id','size'),pre_gmv=('gmv','sum')).reset_index()
b=a.merge(pd.read_csv(RAW/'customers.csv'),on='customer_id',validate='one_to_one').merge(pre,on='customer_id',how='left'); b[['pre_orders','pre_gmv']]=b[['pre_orders','pre_gmv']].fillna(0); b['tenure_days']=(pd.to_datetime(b.assigned_at)-pd.to_datetime(b.signup_date)).dt.days
bt,bc=arms(b); bal=[]
for col in ['pre_orders','pre_gmv','tenure_days']:
    delta,lo,hi,p=diff(bt[col],bc[col]); pooled=np.sqrt((bt[col].var()+bc[col].var())/2); bal.append([col,bt[col].mean(),bc[col].mean(),delta/pooled,p])
pd.DataFrame(bal,columns=['metric','free_delivery','control','standardized_difference','p_value']).to_csv(OUT/'experiment_balance.csv',index=False)
city=pd.crosstab(b.city,b.experiment_group); city.to_csv(OUT/'experiment_city_balance.csv'); srm=stats.chisquare([len(t),len(c)]).pvalue; city_p=stats.chi2_contingency(city).pvalue
weekly=[]
for week in range(9,17):
    w=population(n[n.week.eq(week)]); wt,wc=arms(w); delta,lo,hi,p=diff(wt.orders,wc.orders); weekly.append([week,wt.orders.mean(),wc.orders.mean(),100*(wt.orders.mean()/wc.orders.mean()-1),delta,lo,hi,p])
pd.DataFrame(weekly,columns=['week','free_delivery','control','lift_pct','difference','ci_low','ci_high','p_value']).to_csv(OUT/'experiment_weekly.csv',index=False)
# Within-customer change in weekly frequency: late 4 weeks vs early 4 weeks.
e=population(n[n.week.le(12)]).set_index('customer_id'); l=population(n[n.week.ge(13)]).set_index('customer_id'); change=(l.orders-e.orders)/4; novelty=diff(change[e.experiment_group.eq('free_delivery')],change[e.experiment_group.eq('control')])
summary=f'Assigned: free={len(t)}, control={len(c)}\nSample ratio p={srm:.6g}; city balance p={city_p:.6g}\nRelative frequency lift={lift:.4f}% (95% CI {ci[0]:.4f}% to {ci[1]:.4f}%)\nLate-minus-early treatment effect change (orders/user/week): {novelty[0]:.6f}, 95% CI [{novelty[1]:.6f}, {novelty[2]:.6f}], p={novelty[3]:.6g}\nTests are unadjusted; secondary endpoints exploratory. AOV is conditional on orders and not a pure customer-level causal estimand. Fixed costs are shared; variable margin is the incremental metric.\n'
(OUT/'experiment_summary.txt').write_text(summary); print(summary); print(result.to_string(index=False)); print(pd.read_csv(OUT/'experiment_weekly.csv').to_string(index=False))
