import pandas as pd

def select(d,l,cities,stores,weeks,bands,groups):
    x=d[d.city.isin(cities)&d.store_id.isin(stores)&d.week.isin(weeks)&d.hour_band.isin(bands)&d.experiment_group.isin(groups)].copy()
    f=l[l.city.isin(cities)&l.store_id.isin(stores)&l.week.isin(weeks)].copy()
    if 'Night' not in bands: f=f.iloc[:0]
    # Allocate shared store cost by actual order share, including zero-demand nights
    # using assigned population share for the latter, supplied separately by caller.
    n=x[x.hour_band.eq('Night')].groupby(['store_id','date']).size().rename('selected_orders')
    f=f.merge(n,left_on=['store_id','date'],right_index=True,how='left')
    f['selected_orders']=f.selected_orders.fillna(0)
    f['allocated_cost']=f.store_cost*f.selected_orders/f.orders.where(f.orders.ne(0),1)
    return x,f

def summary(x,f):
    n=len(x); night=x[x.hour_band.eq('Night')]; counts=night.groupby('customer_id').size()
    return dict(orders=n,gmv=x.gmv.sum(),net_gmv=x.net_gmv.sum(),aov=x.gmv.mean(),margin=(x.margin_before_store.sum()-f.allocated_cost.sum())/n if n else float('nan'),repeat=100*counts.ge(2).mean(),on_time=100*x.on_time.mean())

def grouped(x,f,key):
    g=x.groupby(key).agg(orders=('order_id','size'),gmv=('gmv','sum'),net_revenue=('net_revenue','sum'),rider=('rider_cost_per_order','sum'),packaging=('packaging_cost','sum'),variable=('margin_before_store','sum'),refund=('refund_amount','sum'),on_time=('on_time','mean')).reset_index()
    cost=f.groupby(key).allocated_cost.sum().rename('store_cost').reset_index()
    g=g.merge(cost,on=key,how='outer').fillna(0)
    g['margin_total']=g.variable-g.store_cost; g['margin_per_order']=g.margin_total/g.orders.where(g.orders.ne(0)); g['aov']=g.gmv/g.orders.where(g.orders.ne(0)); return g
