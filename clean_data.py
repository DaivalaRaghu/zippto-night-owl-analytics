from pathlib import Path
import json
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parent
RAW = ROOT / 'data' / 'raw'
OUT = ROOT / 'data' / 'processed'
OUT.mkdir(parents=True, exist_ok=True)
x = pd.read_csv(RAW / 'orders.csv')
audit = {'raw_rows': len(x), 'exact_duplicates': int(x.duplicated().sum()), 'raw_utc_rows': int(x.created_at.str.endswith('Z').sum()), 'raw_test_rows': int(x.is_test.sum())}
city_map = {'bengaluru':'Bengaluru','bangalore':'Bengaluru','blr':'Bengaluru','mumbai':'Mumbai','bombay':'Mumbai','gurugram':'Gurugram','gurgaon':'Gurugram','hyderabad':'Hyderabad','hyd':'Hyderabad'}
city = x.city.str.strip().str.lower().map(city_map)
assert city.notna().all()
audit['city_rows_corrected'] = int((x.city != city).sum())
x['city'] = city
utc = x.created_at.str.endswith('Z')
assert (utc == x.source_system.eq('legacy_pos')).all()
x['order_time'] = pd.to_datetime(x.created_at.where(~utc), format='%Y-%m-%d %H:%M:%S')
x.loc[utc,'order_time'] = pd.to_datetime(x.loc[utc,'created_at'], utc=True).dt.tz_convert('Asia/Kolkata').dt.tz_localize(None)
assert x.order_time.notna().all()
# Check duplicate records agree on all normalized business fields.
cols = [c for c in x.columns if c not in ['created_at','source_system']]
assert not x[cols].drop_duplicates().duplicated('order_id').any(), 'Conflicting duplicate IDs'
audit['duplicates_removed'] = int(x.duplicated('order_id').sum())
x = x.drop_duplicates('order_id').copy()
audit['after_deduplication'] = len(x)
audit['test_rows_removed'] = int(x.is_test.sum())
x = x[~x.is_test].copy()
audit['after_test_removal'] = len(x)
r = x[x.status.eq('REFUNDED')].copy()
assert r.gmv.lt(0).all() and r.order_id.str.endswith('-R').all()
r['original_id'] = r.order_id.str.replace(r'-R$', '', regex=True)
refund = (-r.groupby('original_id').gmv.sum()).rename('refund_amount')
d = x[x.status.eq('DELIVERED')].copy()
audit['refund_rows_separated'] = len(r)
audit['cancelled_rows_removed'] = int(x.status.eq('CANCELLED').sum())
audit['unmatched_refund_rows'] = int((~r.original_id.isin(d.order_id)).sum())
d = d.merge(refund, left_on='order_id', right_index=True, how='left', validate='one_to_one')
d['refund_amount'] = d.refund_amount.fillna(0)
d['net_gmv'] = d.gmv - d.refund_amount
d['hour'] = d.order_time.dt.hour
d['hour_band'] = np.where(d.hour.lt(4), 'Night', 'Day')
d['date'] = d.order_time.dt.normalize()
d['since_launch'] = d.order_time.ge(pd.Timestamp('2026-09-28'))
d['week'] = ((d.date-pd.Timestamp('2026-08-03')).dt.days//7+1)
d['on_time'] = d.delivered_minutes.le(d.promised_minutes)
assert d.delivered_minutes.notna().all()
assert d.order_id.is_unique
assert d.refund_amount.le(d.gmv+0.01).all()
a = pd.read_csv(RAW/'experiment_assignment.csv')
d = d.merge(a[['customer_id','experiment_group']], on='customer_id', how='left', validate='many_to_one')
assert d.experiment_group.notna().all()
s = pd.read_csv(RAW/'stores.csv')
d = d.merge(s[['store_id','night_enabled']], on='store_id', how='left', validate='many_to_one')
assert d.night_enabled.notna().all()
c = json.loads((RAW/'cost_sheet.json').read_text())
d = d.merge(pd.read_csv(RAW/'cost_rider_by_hour.csv'), on='hour', how='left', validate='many_to_one')
assert d.rider_cost_per_order.notna().all()
d['net_revenue'] = c['gross_margin_on_goods']*(d.gmv-d.discount)+d.delivery_fee
d['packaging_cost'] = c['packaging_cost_per_order']
d['margin_before_store'] = d.net_revenue-d.rider_cost_per_order-d.packaging_cost
# Fixed-cost ledger: includes every eligible store-night, even zero demand.
calendar = pd.DataFrame({'date':pd.date_range('2026-09-28','2026-11-22')})
ledger = s[s.night_enabled].merge(calendar, how='cross')
ledger['store_cost'] = c['night_store_cost_per_store_per_night_inr']
night = d[d.since_launch & d.hour_band.eq('Night')]
counts = night.groupby(['store_id','date']).size().rename('orders').reset_index()
ledger = ledger.merge(counts,on=['store_id','date'],how='left',validate='one_to_one')
ledger['orders'] = ledger.orders.fillna(0).astype(int)
audit['clean_delivered_orders'] = len(d)
audit['zero_order_store_nights'] = int(ledger.orders.eq(0).sum())
audit['total_store_nights'] = len(ledger)
audit['fixed_cost_total'] = float(ledger.store_cost.sum())
d.to_csv(OUT/'clean_orders.csv',index=False)
ledger.to_csv(OUT/'store_nights.csv',index=False)
(OUT/'audit.json').write_text(json.dumps(audit,indent=2))
print(json.dumps(audit,indent=2))
print(d[d.since_launch].groupby('hour_band').agg(orders=('order_id','size'),gmv=('gmv','sum'),aov=('gmv','mean'),on_time=('on_time','mean'),margin_before_store=('margin_before_store','sum')))
