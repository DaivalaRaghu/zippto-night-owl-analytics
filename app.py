from pathlib import Path
import json
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from dashboard_metrics import select,summary,grouped
ROOT=Path(__file__).resolve().parent
P=ROOT/'data/processed'; R=ROOT/'reports'
st.set_page_config(page_title='Zippto | Night Owl',page_icon='🌙',layout='wide')
from cloud_setup import prepare_data

prepare_data()
st.markdown('''<style>.stApp {background:#0b1220} [data-testid="stMetric"]{background:#152238;border:1px solid #26364d;padding:16px;border-radius:12px} h1,h2,h3{letter-spacing:-.03em}</style>''',unsafe_allow_html=True)
@st.cache_data
def load():
    d=pd.read_csv(P/'clean_orders.csv',low_memory=False); l=pd.read_csv(P/'store_nights.csv'); l['week']=((pd.to_datetime(l.date)-pd.Timestamp('2026-08-03')).dt.days//7+1); l['hour_band']='Night'; return d[d.since_launch].copy(),l
try: d,l=load()
except FileNotFoundError: st.error('Run python clean_data.py first.'); st.stop()
st.title('🌙 Zippto | Night Owl'); st.caption('Executive intelligence · 28 Sep – 22 Nov 2026 · IST · Delivered orders')
with st.sidebar:
    st.header('Explore the data')
    page=st.radio('Page',['Executive overview','Sales analysis','Profitability','Operations & customers','Experiment lab','Data quality','Business answers','Bonus analytics','Ask the data'])
    cities=st.multiselect('City',sorted(d.city.unique()),default=sorted(d.city.unique()))
    available=sorted(d[d.city.isin(cities)].store_id.unique()); all_stores=st.checkbox('All stores',value=True); stores=available if all_stores else st.multiselect('Store drill-down',available,default=available)
    weeks=st.slider('Week range',9,16,(9,16)); bands=st.multiselect('Hour band',['Day','Night'],default=['Day','Night']); groups=st.multiselect('Experiment group',['control','free_delivery'],default=['control','free_delivery'])
    st.caption('Filters apply to operational pages. Experiment and audit pages retain their full study populations.')
x,f=select(d,l,cities,stores,range(weeks[0],weeks[1]+1),bands,groups)
# Fixed cost for empty store-nights cannot be tied to an order. Split by assignment share only for group filters.
a=pd.read_csv(ROOT/'data/raw/experiment_assignment.csv')
share=a.experiment_group.isin(groups).mean(); f.loc[f.orders.eq(0),'allocated_cost']=f.loc[f.orders.eq(0),'store_cost']*share
m=summary(x,f)
def money(v): return '—' if pd.isna(v) else f'₹{v:,.2f}'
def compact(v):
    if pd.isna(v): return '—'
    sign='−' if v<0 else ''; v=abs(v)
    return sign+(f'₹{v/1e7:,.2f} Cr' if v>=1e7 else f'₹{v/1e5:,.2f} L' if v>=1e5 else f'₹{v:,.2f}')
def pct(v): return '—' if pd.isna(v) else f'{v:.2f}%'
def chart(fig):
    fig.update_layout(template='plotly_dark',paper_bgcolor='#0b1220',plot_bgcolor='#0b1220',margin=dict(l=10,r=10,t=48,b=10),legend_title_text=''); st.plotly_chart(fig,use_container_width=True)
def table(df): st.dataframe(df,use_container_width=True,hide_index=True)
if page in ['Executive overview','Sales analysis','Profitability','Operations & customers']:
    st.caption('All figures below reflect the selected filters. Sales are merchandise value, not company revenue. Shared night store costs are allocated by order share; empty nights by assignment share.')
    total_cm=x.margin_before_store.sum()-f.allocated_cost.sum()
    night=x[x.hour_band.eq('Night')]; night_cm=night.margin_before_store.sum()-f.allocated_cost.sum()
    if x.empty: st.warning('No orders match the selected filters; fixed costs may still apply.')
    cols=st.columns(3)
    for i,(k,v,helptext) in enumerate([
        ('Gross sales (GMV)',compact(m['gmv']),'Merchandise value before refunds'),
        ('Net sales',compact(m['net_gmv']),'Gross merchandise value minus refunds'),
        ('Total contribution',compact(total_cm),'Company net revenue minus rider, packaging and night store costs; not accounting profit'),
        ('Delivered orders',f'{m["orders"]:,}','Count of cleaned delivered orders'),
        ('Night gross sales',compact(night.gmv.sum()),'GMV from orders placed 00:00–04:00 IST'),
        ('Night contribution',compact(night_cm),'Night revenue minus specified costs')]): cols[i%3].metric(k,v,help=helptext)
    cols=st.columns(4)
    for c,(k,v) in zip(cols,[('Average order value',money(m['aov'])),('Contribution / order',money(m['margin'])),('Night repeat rate',pct(m['repeat'])),('On-time delivery',pct(m['on_time']))]): c.metric(k,v)
if page=='Executive overview':
    if 'Night' in bands:
        st.subheader('Are late-night orders making money?')
        msg=f'Night delivery generated {compact(night.gmv.sum())} in gross sales and {compact(night_cm)} in contribution under these filters.'
        (st.error if night_cm<0 else st.success if night_cm>0 else st.info)(msg)
    g=grouped(x,f,'hour_band'); g['net_sales']=g.gmv-g.refund
    c1,c2=st.columns(2)
    with c1: chart(px.bar(g,x='hour_band',y='net_sales',color='hour_band',title='Net sales: day vs night',labels={'net_sales':'Net sales (₹)','hour_band':'Order period'},color_discrete_map={'Day':'#2dd4bf','Night':'#a78bfa'}))
    with c2: chart(px.bar(g,x='hour_band',y='margin_total',color='margin_total',color_continuous_scale='RdYlGn',color_continuous_midpoint=0,title='Total contribution: day vs night',labels={'margin_total':'Contribution (₹)','hour_band':'Order period'}))
    g=x.groupby(['week','hour_band']).net_gmv.sum().reset_index(); chart(px.line(g,x='week',y='net_gmv',color='hour_band',markers=True,title='Weekly net sales (₹)',labels={'net_gmv':'Net sales (₹)'}))
    g=grouped(x,f,'city'); g['net_sales']=g.gmv-g.refund; chart(px.bar(g.sort_values('net_sales',ascending=False),x='city',y='net_sales',color='city',title='Net sales by city',labels={'net_sales':'Net sales (₹)'})); table(g[['city','orders','gmv','refund','net_sales','margin_total','margin_per_order']])
elif page=='Sales analysis':
    st.header('Sales performance')
    a1,a2,a3=st.columns(3); a1.metric('Gross sales',compact(x.gmv.sum())); a2.metric('Refunds',compact(x.refund_amount.sum())); a3.metric('Net sales',compact(x.net_gmv.sum()))
    period=st.radio('Sales trend granularity',['Daily','Weekly'],horizontal=True); key='date' if period=='Daily' else 'week'
    g=x.groupby([key,'hour_band']).agg(gross_sales=('gmv','sum'),net_sales=('net_gmv','sum'),orders=('order_id','size')).reset_index()
    chart(px.line(g,x=key,y='net_sales',color='hour_band',markers=True,title=f'{period} net sales',labels={'net_sales':'Net sales (₹)'}))
    g=x.groupby(['city','hour_band']).agg(gross_sales=('gmv','sum'),refunds=('refund_amount','sum'),net_sales=('net_gmv','sum'),orders=('order_id','size')).reset_index(); chart(px.bar(g,x='city',y='net_sales',color='hour_band',barmode='group',title='City sales: day vs night',labels={'net_sales':'Net sales (₹)'})); table(g)
    h=x.groupby(['hour','hour_band']).net_gmv.sum().reset_index(); chart(px.bar(h,x='hour',y='net_gmv',color='hour_band',title='Sales by hour (IST)',labels={'net_gmv':'Net sales (₹)'}))
    st.download_button('Download filtered city sales',g.to_csv(index=False),'city_sales.csv','text/csv')
elif page=='Profitability':
    g=grouped(x,f,'hour_band'); chart(px.bar(g,x='hour_band',y='margin_per_order',color='hour_band',title='Day vs night unit economics')); table(g)
    v=[x.net_revenue.sum(),-x.rider_cost_per_order.sum(),-x.packaging_cost.sum(),-f.allocated_cost.sum(),0]; chart(go.Figure(go.Waterfall(x=['Net revenue','Rider','Packaging','Store','Contribution'],y=v,measure=['relative']*4+['total'])).update_layout(title='Contribution margin waterfall (INR)'))
    g=grouped(x,f,'store_id'); chart(px.bar(g,x='store_id',y='margin_per_order',title='Store profitability drill-down')); table(g)
    g=grouped(x,f,'city'); table(g)
    # Observed order share for occupied nights; evenly split empty-night cost across 4 hours.
    h=x.merge(f[['store_id','date','orders','store_cost']],on=['store_id','date'],how='left'); h['hour_cost']=((h.store_cost/h.orders.where(h.orders.ne(0))).fillna(0)).where(h.hour_band.eq('Night'),0); h['hour_margin']=h.margin_before_store-h.hour_cost
    q=h.groupby(['city','hour']).agg(margin=('hour_margin','sum'),orders=('order_id','size')).reset_index()
    empty=f[f.orders.eq(0)].groupby('city').allocated_cost.sum()
    if len(empty):
        e=empty.rename('extra').reset_index().merge(pd.DataFrame({'hour':range(4)}),how='cross'); e['extra']/=4; q=q.merge(e,on=['city','hour'],how='outer').fillna(0); q['margin']-=q.extra
    q['hour_margin']=q.margin/q.orders.where(q.orders.ne(0)); chart(px.density_heatmap(q,x='hour',y='city',z='hour_margin',histfunc='avg',color_continuous_scale='RdYlGn',color_continuous_midpoint=0,title='Hourly contribution / order')); st.caption('Empty-night costs, if any, are split equally across midnight hours; zero-order cells have no per-order rate.')
elif page=='Operations & customers':
    g=x.groupby(['hour','hour_band']).agg(orders=('order_id','size'),on_time=('on_time','mean'),refund=('refund_amount','sum'),gmv=('gmv','sum')).reset_index(); g['on_time_pct']=100*g.on_time; g['refund_pct']=100*g.refund/g.gmv; chart(px.bar(g,x='hour',y='orders',color='hour_band',title='Demand by IST hour')); chart(px.line(g,x='hour',y=['on_time_pct','refund_pct'],markers=True,title='Service and refund rates (%)'))
    counts=x[x.hour_band.eq('Night')].groupby('customer_id').size(); repeat=counts.value_counts().sort_index().rename_axis('night_orders').reset_index(name='customers'); chart(px.bar(repeat,x='night_orders',y='customers',title='Night customer frequency')); table(repeat)
elif page=='Experiment lab':
    try:
        r=pd.read_csv(R/'experiment_results.csv'); w=pd.read_csv(R/'experiment_weekly.csv'); b=pd.read_csv(R/'experiment_balance.csv'); st.text((R/'experiment_summary.txt').read_text()); table(r); chart(px.line(w,x='week',y='lift_pct',markers=True,title='Weekly relative frequency lift (%)')); chart(px.line(w,x='week',y=['free_delivery','control'],markers=True,title='Orders per assigned customer')); st.subheader('Randomization balance'); table(b); table(pd.read_csv(R/'experiment_city_balance.csv'))
    except FileNotFoundError: st.warning('Run python experiment.py first.')
elif page=='Data quality':
    audit=json.loads((P/'audit.json').read_text()); table(pd.DataFrame(list(audit.items()),columns=['Check','Value'])); st.caption('Normalize city and timezone before deduplication; link refunds to original IDs; exclude test and cancelled orders.')
elif page=='Bonus analytics':
    st.caption('Full study population; sidebar filters do not apply to these analyses.')
    try:
        h=pd.read_csv(R/'customer_habits.csv'); v=pd.read_csv(R/'forecast_validation.csv'); fc=pd.read_csv(R/'night_forecast.csv'); hist=pd.read_csv(R/'night_history.csv')
        st.subheader('Daytime purchasing habits'); table(h); chart(px.bar(h,x='cohort',y=['pre_day_orders_per_user','post_day_orders_per_user'],barmode='group',title='Day orders per assigned user across equal 8-week windows')); st.caption('Post-launch cohorts are self-selected; this is descriptive, not causal.')
        st.subheader('Four-week night demand forecast'); st.metric('Forecast orders',f'{fc.forecast.sum():,.0f}'); fig=go.Figure(); fig.add_scatter(x=hist.date,y=hist.orders,name='Observed'); fig.add_scatter(x=fc.date,y=fc.upper,line=dict(width=0),showlegend=False); fig.add_scatter(x=fc.date,y=fc.lower,fill='tonexty',line=dict(width=0),name='Indicative error band'); fig.add_scatter(x=fc.date,y=fc.forecast,name='Forecast'); chart(fig); table(v); st.caption('Model selected using rolling one-day validation over the final 14 days. Band uses the 90th percentile absolute validation error; not a calibrated multi-week prediction interval.')
    except FileNotFoundError: st.warning('Run python bonus.py first.')
elif page=='Ask the data':
    st.caption('Verified answer lookup, not a generative AI model. Full study results; sidebar filters do not apply.')
    try:
        r=pd.read_csv(R/'answer_table.csv'); prompts=['How many cleaned orders?','Net GMV by city?','Night order share?','Average order value?','On-time delivery?','Contribution margin?','Worst night city?','Night repeat rate?','Refund rate?','Duplicates removed?','UTC rows?','Experiment lift?']; q=st.selectbox('Choose a business question',prompts); row=r.iloc[prompts.index(q)]; st.write('Verified result'); st.json(json.loads(row.iloc[1])); st.code(row.iloc[2],language='sql')
    except FileNotFoundError: st.warning('Run python analyze.py first.')
else:
    try:
        r=pd.read_csv(R/'answer_table.csv'); table(r); st.download_button('Download answers and SQL',r.to_csv(index=False),'answer_table.csv','text/csv')
    except FileNotFoundError: st.warning('Run python analyze.py first.')
