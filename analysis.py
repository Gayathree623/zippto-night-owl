"""Run after build.py: python analysis.py -> unit economics, experiment readout and bonus tables in outputs/."""
import numpy as np, pandas as pd
from scipy import stats

o = pd.read_parquet('data/orders_clean.parquet')
e = pd.read_csv('data/raw/experiment_assignment.csv')
c = pd.read_csv('data/raw/customers.csv', parse_dates=['signup_date'])
bands = {0:'00-04 Night',6:'06-12 Morning',12:'12-17 Afternoon',17:'17-22 Evening',22:'22-24 Late'}
o['band'] = pd.cut(o.hr, [-1,3,11,16,21,23], labels=list(bands.values())).astype(str)
post, pre = o[o.since_launch], o[~o.since_launch]

def show(name, df):
    df.to_csv(f'outputs/{name}.csv'); print('\n==', name); print(df.round(4).to_string())

# ---------- M2 unit economics ----------
def buildup(g):
    n = g.size()
    return pd.DataFrame({'orders':n,'gmv':g.gmv.mean(),'discount':g.discount.mean(),'delivery_fee':g.delivery_fee.mean(),
        'net_revenue':g.net_revenue.mean(),'rider':g.rider_cost.mean(),'packaging':g.packaging_cost.mean(),
        'night_store':g.store_cost.mean(),'margin_per_order':g.cm.mean(),'total_margin':g.cm.sum(),
        'margin_after_refunds':(g.cm.sum()-g.refund_amount.sum())/n})
show('margin_night_day', buildup(post.groupby('is_night')))
show('margin_by_band', buildup(post.groupby('band')))
show('margin_by_city_band', buildup(post.groupby(['city','band'])))
show('margin_night_by_group', buildup(post[post.is_night].groupby('experiment_group')))

night = post[post.is_night]
var = (night.net_revenue-night.rider_cost-night.packaging_cost).mean()
stores = night.store_id.nunique()
per = len(night)/(stores*56)
show('breakeven', pd.DataFrame({'variable_margin_per_order':[var],'night_stores':[stores],'orders_per_store_night':[per],
    'breakeven_orders_per_store_night':[2300/var],'total_night_margin':[night.cm.sum()]}))
w = post.assign(week=((post.ts_ist-pd.Timestamp('2026-09-28')).dt.days//7)+1)
show('night_weekly', w[w.is_night].groupby('week').agg(orders=('cm','size'),margin_per_order=('cm','mean'),aov=('gmv','mean')))

# ---------- M4 experiment ----------
u = e[['customer_id','experiment_group']].merge(c, on='customer_id')
def per_user(df, prefix):
    g = df.assign(var=df.net_revenue-df.rider_cost-df.packaging_cost).groupby('customer_id')
    return g.agg(orders=('cm','size'), gmv=('gmv','sum'), var=('var','sum'), cm=('cm','sum')).add_prefix(prefix)
for df,p in [(pre,'pre_'),(post,'all_'),(post[post.is_night],'n_'),(post[~post.is_night],'d_')]:
    u = u.join(per_user(df,p), on='customer_id')
u = u.fillna({k:0 for k in u.columns if k.startswith(('pre_','all_','n_','d_'))})
u['converted'] = (u.n_orders>0).astype(float)
u['tenure_days'] = (pd.Timestamp('2026-09-28')-u.signup_date).dt.days
F,C = u[u.experiment_group=='free_delivery'], u[u.experiment_group=='control']

srm = stats.chisquare([len(F),len(C)])
bal = []
for m in ['pre_orders','pre_gmv','tenure_days']:
    bal.append((m,F[m].mean(),C[m].mean(),(F[m].mean()-C[m].mean())/np.sqrt((F[m].var()+C[m].var())/2),stats.ttest_ind(F[m],C[m],equal_var=False).pvalue))
ct = pd.crosstab(u.experiment_group,u.city)
bal.append(('city mix (chi-square)',np.nan,np.nan,np.nan,stats.chi2_contingency(ct)[1]))
bal.append(('group size (SRM)',len(F),len(C),np.nan,srm.pvalue))
show('exp_balance', pd.DataFrame(bal,columns=['check','free','control','std_diff','p_value']).set_index('check'))

def row(name, mf, mc, se, p=None):
    d = mf-mc
    p = 2*stats.norm.sf(abs(d/se)) if p is None else p
    return dict(metric=name, control=mc, free=mf, diff=d, ci_low=d-1.96*se, ci_high=d+1.96*se, lift_pct=100*d/abs(mc), p_value=p)
def mean_row(name, col, a=F, b=C):
    return row(name, a[col].mean(), b[col].mean(), np.sqrt(a[col].var()/len(a)+b[col].var()/len(b)))
def ratio(g, num, den):  # ratio of sums with delta-method standard error (users are the randomised unit)
    x,y = g[num].to_numpy(float), g[den].to_numpy(float); r = x.sum()/y.sum()
    return r, np.std(x-r*y, ddof=1)/(y.mean()*np.sqrt(len(x)))
def ratio_row(name, num, den):
    rf,sf = ratio(F,num,den); rc,sc = ratio(C,num,den)
    return row(name, rf, rc, np.hypot(sf,sc))
res = [mean_row('Night conversion (share of users)','converted'),
       mean_row('Night orders per assigned user','n_orders'),
       ratio_row('Night orders per night customer','n_orders','converted'),
       ratio_row('Night AOV (Rs)','n_gmv','n_orders'),
       ratio_row('Night margin per order, fully loaded (Rs)','n_cm','n_orders'),
       mean_row('Night margin per user, before store cost (Rs)','n_var'),
       mean_row('Night margin per user, fully loaded (Rs)','n_cm'),
       mean_row('Day orders per assigned user','d_orders'),
       mean_row('All orders per assigned user','all_orders'),
       mean_row('All margin per user, before store cost (Rs)','all_var'),
       mean_row('All margin per user, fully loaded (Rs)','all_cm')]
show('exp_results', pd.DataFrame(res).set_index('metric'))

weekly = []
for wk,g in w[w.is_night].groupby('week'):
    n = g.groupby('customer_id').size()
    for df in (F,C): pass
    a,b = F.customer_id.map(n).fillna(0), C.customer_id.map(n).fillna(0)
    r = row(f'week {wk}', a.mean(), b.mean(), np.sqrt(a.var()/len(a)+b.var()/len(b))); r['week']=wk; weekly.append(r)
weekly = pd.DataFrame(weekly).set_index('week')
show('exp_weekly', weekly)
tr = stats.linregress(weekly.index, weekly.lift_pct)
show('exp_novelty', pd.DataFrame({'slope_pct_points_per_week':[tr.slope],'p_value':[tr.pvalue],
    'weeks_1_4_lift':[weekly.lift_pct.loc[1:4].mean()],'weeks_5_8_lift':[weekly.lift_pct.loc[5:8].mean()]}))

# ---------- Bonus 1: do night users also order more in the day? (difference-in-differences) ----------
adopt = set(post[post.is_night].customer_id)
base = u[u.pre_orders>0]  # customers already active before launch
a, n_ = base[base.customer_id.isin(adopt)], base[~base.customer_id.isin(adopt)]
did = lambda g: g.d_orders - g.pre_orders
x,y = did(a), did(n_)
r = row('Change in day orders per user (8 weeks), night users vs others', x.mean(), y.mean(), np.sqrt(x.var()/len(x)+y.var()/len(y)))
r['night_users_change'], r['others_change'] = r.pop('free'), r.pop('control')
show('bonus_day_behaviour', pd.DataFrame([{**r,'night_users':len(a),'others':len(n_),'night_pre':a.pre_orders.mean(),'night_post_day':a.d_orders.mean(),
    'other_pre':n_.pre_orders.mean(),'other_post_day':n_.d_orders.mean()}]).set_index('metric'))

# ---------- Bonus 2: 4-week night demand forecast (damped linear trend x weekday factor) ----------
daily = night.assign(date=night.ts_ist.dt.normalize()).groupby(['city','date']).size().unstack(0).asfreq('D').fillna(0)
def forecast(y, h, damp=0.9):
    t = np.arange(len(y)); dow = y.index.dayofweek
    fac = y.groupby(dow).mean()/y.mean(); des = y.values/fac.loc[dow].values
    k = 28; slope, icpt = np.polyfit(t[-k:], des[-k:], 1)
    level = icpt+slope*t[-1]
    idx = pd.date_range(y.index[-1]+pd.Timedelta(days=1), periods=h)
    steps = np.cumsum(damp**(np.arange(h)//7+1)*slope)
    return pd.Series((level+steps)*fac.loc[idx.dayofweek].values, idx)
bt, fc = [], {}
for city in daily:
    y = daily[city]; pred = forecast(y[:-14],14); act = y[-14:]
    naive = np.tile(y[-21:-14].values,2)
    bt.append(dict(city=city, model_mape_pct=100*np.mean(abs(pred-act)/act), naive_mape_pct=100*np.mean(abs(naive-act)/act)))
    fc[city] = forecast(y,28)
show('forecast_backtest', pd.DataFrame(bt).set_index('city'))
f = pd.DataFrame(fc).round(0); f.index.name='date'; f.to_csv('outputs/forecast_daily.csv')
show('forecast_weekly', f.resample('7D').sum())

# ---------- Robustness: regression adjustment for pre-period behaviour and tenure ----------
X = np.column_stack([np.ones(len(u)), (u.experiment_group=='free_delivery').astype(float),
    u.pre_orders-u.pre_orders.mean(), u.pre_gmv-u.pre_gmv.mean(), u.tenure_days-u.tenure_days.mean()])
adj = []
for col in ['converted','n_orders','all_orders','all_var','all_cm']:
    y = u[col].to_numpy(float); b = np.linalg.lstsq(X,y,rcond=None)[0]; res_ = y-X@b
    inv = np.linalg.inv(X.T@X); V = inv@((X*(res_**2)[:,None]).T@X)@inv; se = np.sqrt(V[1,1])
    adj.append(dict(metric=col, adjusted_diff=b[1], ci_low=b[1]-1.96*se, ci_high=b[1]+1.96*se))
show('exp_adjusted', pd.DataFrame(adj).set_index('metric'))

# ---------- Scenarios: restore the Rs 25 night fee (8-week totals, same 16 stores unless stated) ----------
nps = res[1]  # night orders per assigned user
keep = nps['control']/((nps['control']*len(C)+nps['free']*len(F))/len(u))  # volume kept without free delivery
sc = []
for city,g in night.groupby('city'):
    v = (g.net_revenue-g.delivery_fee+25-g.rider_cost-g.packaging_cost).mean()
    fixed = 2300*g.store_id.nunique()*56
    sc.append(dict(city=city, actual=g.cm.sum(), fee25_same_volume=v*len(g)-fixed,
        fee25_lower_volume=v*len(g)*keep-fixed, orders_per_store_night=len(g)/(g.store_id.nunique()*56),
        breakeven_at_fee25=2300/v,
        fee25_3_stores=v*len(g)*keep-fixed*0.75))
show('scenarios', pd.DataFrame(sc).set_index('city'))
show('volume_kept', pd.DataFrame({'volume_kept_without_free_delivery':[keep]}))
pp = o.assign(period=np.where(o.since_launch,'8 weeks after','8 weeks before'), t=np.where(o.is_night,'night','day'))
show('pre_post_orders', pp.pivot_table(index='period',columns='t',values='cm',aggfunc='size'))
