from pathlib import Path
import pandas as pd
import numpy as np
ROOT=Path(__file__).resolve().parent

def compute(root=ROOT):
    d=pd.read_csv(root/'data/processed/clean_orders.csv',usecols=['customer_id','date','hour_band','since_launch']); a=pd.read_csv(root/'data/raw/experiment_assignment.csv')
    users=pd.Index(a.customer_id.unique(),name='customer_id')
    night=d[d.since_launch & d.hour_band.eq('Night')]
    day=d[d.hour_band.eq('Day')]
    pre=day[~day.since_launch].groupby('customer_id').size().reindex(users,fill_value=0)
    post=day[day.since_launch].groupby('customer_id').size().reindex(users,fill_value=0)
    u=pd.DataFrame({'pre':pre,'post':post}); u['cohort']=np.where(u.index.isin(night.customer_id),'Night users','No night orders'); u['change']=u.post-u.pre
    h=u.groupby('cohort').agg(users=('pre','size'),pre_day_orders_per_user=('pre','mean'),post_day_orders_per_user=('post','mean'),change=('change','mean')).reset_index()
    dates=pd.date_range('2026-09-28','2026-11-22'); y=night.groupby('date').size().reindex(dates.strftime('%Y-%m-%d'),fill_value=0).to_numpy(); n=len(y)
    # Rolling one-day forecasts over last 14 days, using only prior observations.
    methods={'Last week':lambda hist:hist[-7], 'Four-week weekday mean':lambda hist:np.mean(hist[-28::7])}
    scores=[]; errors={}
    for name,fn in methods.items():
        err=np.array([y[i]-fn(y[:i]) for i in range(n-14,n)]); errors[name]=err; scores.append({'model':name,'MAE':np.abs(err).mean(),'RMSE':np.sqrt(np.mean(err**2))})
    s=pd.DataFrame(scores).sort_values('MAE'); best=s.iloc[0].model
    # Repeat the last observed weekday profile or four-week weekday average for 4 weeks.
    profile=np.array([y[-7+i] if best=='Last week' else np.mean(y[-28+i::7]) for i in range(7)])
    pred=np.tile(profile,4); q=np.quantile(np.abs(errors[best]),.9)
    f=pd.DataFrame({'date':pd.date_range(dates[-1]+pd.Timedelta(days=1),periods=28),'forecast':pred,'lower':np.maximum(0,pred-q),'upper':pred+q,'model':best})
    hist=pd.DataFrame({'date':dates,'orders':y}); return h,s,f,hist

if __name__=='__main__':
    h,s,f,hist=compute(); r=ROOT/'reports';r.mkdir(exist_ok=True)
    for name,t in [('customer_habits',h),('forecast_validation',s),('night_forecast',f),('night_history',hist)]: t.to_csv(r/(name+'.csv'),index=False)
    print(h.to_string(index=False));print(s.to_string(index=False));print('Four-week forecast:',round(f.forecast.sum()))
