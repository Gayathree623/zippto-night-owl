import pandas as pd, plotly.express as px, streamlit as st
st.set_page_config(page_title='Zippto Night Owl', layout='wide')
BANDS = ['00-04 Night','06-12 Morning','12-17 Afternoon','17-22 Evening','22-24 Late']

@st.cache_data
def load():
    o = pd.read_parquet('data/orders_clean.parquet')
    o['week'] = (o.ts_ist - pd.Timestamp('2026-08-03')).dt.days // 7 + 1
    o['hour_band'] = pd.cut(o.hr, [-1,3,11,16,21,23], labels=BANDS).astype(str)
    o['date'] = o.ts_ist.dt.date
    return o
o = load()

st.title('Zippto Night Owl: are late-night orders making money?')
s = st.sidebar
s.header('Filters')
cities = s.multiselect('City', sorted(o.city.unique()), placeholder='All cities')
bands = s.multiselect('Hour band (IST)', BANDS, placeholder='All hours')
w1, w2 = s.slider('Week (night delivery launched in week 9)', 1, 16, (9, 16))
grp = s.selectbox('Experiment group', ['All','free_delivery','control'])
s.caption('Margin = 22% of (GMV - discount) + delivery fee - rider - Rs 7 packaging - night store cost. '
          'Store cost (Rs 2,300 per store-night) is split across that night’s orders. Refunds are not deducted from margin.')
f = o[o.week.between(w1, w2)]
if cities: f = f[f.city.isin(cities)]
if bands: f = f[f.hour_band.isin(bands)]
if grp != 'All': f = f[f.experiment_group == grp]
if f.empty:
    st.warning('No orders match these filters.'); st.stop()

def metrics(g):
    r = g.agg(orders=('order_id','size'), gmv=('gmv','sum'), aov=('gmv','mean'),
              margin_per_order=('cm','mean'), total_margin=('cm','sum'), on_time_pct=('on_time','mean'))
    r['on_time_pct'] *= 100
    cust = g.obj.groupby(g.obj_keys + ['customer_id'], observed=True).size()
    r['repeat_rate_pct'] = (cust >= 2).groupby(level=list(range(len(g.obj_keys)))).mean() * 100
    return r.reset_index()

def table(df, keys):
    g = df.groupby(keys, observed=True); g.obj_keys = keys
    return metrics(g).round(2)

cols = st.columns(6)
rep = (f.customer_id.value_counts() >= 2).mean()
for c, (k, v) in zip(cols, [('Delivered orders', f'{len(f):,}'), ('GMV', f'Rs {f.gmv.sum()/1e7:.2f} Cr'),
        ('AOV', f'Rs {f.gmv.mean():.0f}'), ('Margin / order', f'Rs {f.cm.mean():.2f}'),
        ('Repeat rate', f'{rep:.1%}'), ('On-time', f'{f.on_time.mean():.1%}')]):
    c.metric(k, v)

t1, t2, t3, t4 = st.tabs(['Trends', 'Drill-down', 'Experiment', 'Night forecast'])
with t1:
    f = f.assign(period=f.is_night.map({True:'Night', False:'Day'}))
    wk = table(f, ['week','period'])
    for label, col in [('Orders','orders'), ('GMV','gmv'), ('AOV (Rs)','aov'), ('Contribution margin per order (Rs)','margin_per_order'),
                       ('Repeat rate within the week (%)','repeat_rate_pct'), ('On-time (%)','on_time_pct')]:
        st.plotly_chart(px.line(wk, x='week', y=col, color='period', title=label, markers=True))
    bc = table(f, ['city','hour_band'])
    st.plotly_chart(px.bar(bc, x='hour_band', y='margin_per_order', color='city', barmode='group',
                           category_orders={'hour_band':BANDS}, title='Margin per order by hour band and city (Rs)'))
with t2:
    st.caption('Pick a city, then a store, then a date to reach individual orders.')
    st.dataframe(table(f, ['city']), hide_index=True)
    city = st.selectbox('City to open', sorted(f.city.unique()))
    d = f[f.city == city]
    st.dataframe(table(d, ['store_id']), hide_index=True)
    store = st.selectbox('Store to open', sorted(d.store_id.unique()))
    d = d[d.store_id == store]
    st.dataframe(table(d, ['date']), hide_index=True)
    day = st.selectbox('Date to open', sorted(d.date.unique(), reverse=True))
    st.dataframe(d[d.date == day][['order_id','customer_id','ts_ist','hour_band','experiment_group','gmv','discount',
                 'delivery_fee','net_revenue','rider_cost','packaging_cost','store_cost','cm','on_time','refund_amount']], hide_index=True)
with t3:
    st.info('Randomised from 28 Sep. These tables cover the whole 8-week experiment and ignore the sidebar filters. '
            'The free-delivery lift fades from +37% in week 1 to 0% in week 8.')
    r = pd.read_csv('outputs/exp_results.csv')
    r['p_value'] = r.p_value.map(lambda p: '<0.001' if p < 0.001 else f'{p:.3f}')
    st.dataframe(r, hide_index=True)
    w = pd.read_csv('outputs/exp_weekly.csv')
    w['err'] = (w.ci_high - w.ci_low)/2
    st.plotly_chart(px.bar(w, x='week', y='diff', error_y='err', title='Free minus control: night orders per user, by week since launch (95% CI)'))
    st.subheader('Randomisation check'); st.dataframe(pd.read_csv('outputs/exp_balance.csv'), hide_index=True)
with t4:
    fc = pd.read_csv('outputs/forecast_daily.csv', parse_dates=['date']).melt('date', var_name='city', value_name='night_orders')
    st.plotly_chart(px.line(fc, x='date', y='night_orders', color='city', title='Forecast night orders, next 4 weeks'))
    st.caption('Damped linear trend x weekday factor, fitted on 8 weeks. Backtest on the last 2 weeks:')
    st.dataframe(pd.read_csv('outputs/forecast_backtest.csv').round(1), hide_index=True)
