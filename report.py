"""Run after build.py and analysis.py: python report.py -> REPORT.pdf and CFO_memo.pdf"""
import re, pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, Spacer, Preformatted, PageBreak
S = getSampleStyleSheet()
def H(t, l=2): return Paragraph(t, S[f'Heading{l}'])
def P(t): return Paragraph(t, S['BodyText'])
def B(items): return [Paragraph(i, S['Bullet'], bulletText='•') for i in items]
def T(rows, widths=None):
    cell = S['BodyText'].clone('c', fontSize=8, leading=10)
    t = Table([[Paragraph(str(x), cell) for x in r] for r in rows], colWidths=widths, repeatRows=1)
    t.setStyle([('GRID',(0,0),(-1,-1),.4,colors.grey), ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#dbe6f5')), ('VALIGN',(0,0),(-1,-1),'TOP')])
    return t
def csv(name, cols, heads, dp=2):
    d = pd.read_csv(f'outputs/{name}.csv')
    fmt = lambda v: ('-' if pd.isna(v) else '&lt;0.001' if 0 <= v < 0.001 and dp == 3 else f'{v:,.{dp}f}') if isinstance(v, float) else v
    return T([heads] + [[fmt(v) for v in r] for r in d[cols].itertuples(index=False)])
def doc(path, story):
    SimpleDocTemplate(path, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=32, bottomMargin=32).build(story)

memo = [H('CFO memo: night delivery (00:00-04:00)', 1),
 H('Decision'),
 P('<b>Do not continue night delivery in its current form. Restore the Rs 25 night fee now, keep nights in Bengaluru and Mumbai, and pause them in Gurugram and Hyderabad.</b>'),
 H('Evidence (8 weeks since 28 September)')] + B([
 '<b>Nights lose money.</b> Each night order loses Rs 21.52 (day earns Rs 97.17), Rs 6.3 lakh in total. It earns Rs 48.71 before store cost, but stores average 32.7 orders a night against 47.2 needed to break even. Gurugram and Hyderabad are 84% of the loss.',
 '<b>Free delivery does not pay.</b> It raised night orders per user by 14.9% but cut total margin per user by Rs 14.16 (4.3%). The order lift fell from +37% in week 1 to 0% in week 8. It did not raise conversion or basket size.',
 '<b>The habit case is weak.</b> 85.7% of night customers ordered again at night, but their day orders did not rise compared with other users. Night orders also did not grow: about 3,900 in week 1 and 3,500 in week 8.']) + [
 H('Expected effect (8-week margin, Rs lakh)'),
 T([['City','Actual','Rs 25 fee restored (estimate)','Plan','Orders per store-night (now / needed with fee)'],
    ['Bengaluru','-0.18','+0.72','Keep','45.0 / 36.7'], ['Mumbai','-0.84','0.00','Keep, review in 4 weeks','40.1 / 37.3'],
    ['Gurugram','-2.65','-2.16','Pause','23.4 / 37.5'], ['Hyderabad','-2.64','-2.20','Pause','22.6 / 36.6']], [80,55,120,110,140]),
 P('The plan moves the 8-week night result from a Rs 6.3 lakh loss to about Rs 0.7 lakh profit. The estimate assumes 93% of night volume remains without free delivery.'),
 H('Risks')] + B([
 'Mumbai is only at break-even. Bengaluru also turns negative if refunded GMV is deducted in full from margin. Track both weekly and close stores that stay below break-even.',
 'Pausing two cities may lose some customers. The data shows no day-order gain from night use, but it cannot show what happens when a service is withdrawn.',
 'Eight weeks is short. Night economics could improve with more demand or fewer night stores per city. The 4-week forecast shows no meaningful growth.',
 'Night on-time delivery (80.3%) is better than day (66.6%), so service quality is not the problem.'])
doc('CFO_memo.pdf', list(memo))

story = memo + [PageBreak(), H('Zippto Night Owl: analysis report', 1), P('Night = 00:00-04:00 IST. Since launch = from 28 September 2026. Delivered orders after cleaning. Rs = Indian rupees.'),
 H('M1. Data quality'),
 T([['Issue','Rows affected','Fix'],
  ['legacy_pos timestamps in UTC (end in Z); app in IST','102,224 raw rows','Added 5h30m. Duplicate pairs then match to the second.'],
  ['City aliases, case and stray spaces (13 spellings, 4 cities)','102,359 raw rows not in standard form','Trim, lower-case, map to 4 names. All match the store’s city.'],
  ['Duplicate order_id + status (some logged by both systems, some repeated)','3,702 rows removed','Kept one per order_id + status.'],
  ['Test orders (C_TEST_QA, Rs 1)','917 raw; 900 left after dedup, all removed','Filtered on is_test.'],
  ['Refunds stored as negative rows, id ending -R, stamped 6h after the order','10,128 raw; 10,005 after cleaning','Linked to the original order; day/night and date come from that order.'],
  ['Cancelled orders','8,661 after cleaning','Excluded: not delivered.']], [200,115,200]),
 Spacer(1,8), csv('cleaning_counts', ['step','n'], ['Stage','Rows'], 0),
 P('The last step removes refund and cancelled rows. Refund amounts are kept as a column on the delivered order.'),
 H('M2. Unit economics (since launch)'),
 P('Margin per order = 22% x (GMV - discount) + delivery fee - rider cost by hour - Rs 7 packaging - night store cost. Night store cost is Rs 2,300 x 16 stores x 56 nights, spread over each store-night’s orders (no store-night was empty). Following the cost sheet, refunds are not deducted; the last column shows margin if refunded GMV is deducted in full.'),
 csv('margin_by_band', ['band','orders','gmv','discount','delivery_fee','net_revenue','rider','packaging','night_store','margin_per_order','margin_after_refunds'],
     ['Hour band','Orders','GMV','Disc.','Fee','Net rev.','Rider','Pack.','Store','Margin','After refunds']),
 P('No orders fall between 04:00 and 06:00. <b>Night orders are margin-negative:</b> Rs -21.52 per order.'),
 H('By city and hour band',3), csv('margin_by_city_band', ['city','band','orders','gmv','net_revenue','night_store','margin_per_order'], ['City','Hour band','Orders','GMV','Net revenue','Store cost','Margin / order']),
 H('M4. Experiment: free night delivery vs control'),
 P('Randomisation: group sizes are consistent with a 50:50 split, and city mix and pre-launch orders and GMV are balanced. Signup tenure differs by 3 days (p = 0.009); the gap is tiny (0.03 standard deviations) and adjusting for it does not change the conclusions. All night orders in the free group paid Rs 0 and all in control paid Rs 25.'),
 csv('exp_balance', ['check','free','control','std_diff','p_value'], ['Check','Free','Control','Std. diff','p-value'], 3),
 H('Effects (95% confidence intervals)',3), csv('exp_results', ['metric','control','free','diff','ci_low','ci_high','p_value'], ['Metric','Control','Free','Difference','CI low','CI high','p'], 3),
 P('Users are the unit of analysis. Ratio metrics use the delta method. Per-customer, AOV and per-order results condition on having ordered at night, so they are descriptive rather than purely causal. Store cost is fixed, so margin before store cost isolates the effect of the fee.'),
 H('Adjusted for pre-launch orders, GMV and tenure',3), csv('exp_adjusted', ['metric','adjusted_diff','ci_low','ci_high'], ['Metric','Difference','CI low','CI high'], 3),
 H('Novelty effect by week',3), csv('exp_weekly', ['week','control','free','lift_pct','p_value'], ['Week','Control','Free','Lift %','p'], 3),
 P('The lift falls by about 4.3 points per week (p = 0.002): 22.6% on average in weeks 1-4, 7.5% in weeks 5-8, and zero in week 8. The 8-week average overstates the lasting effect. A longer test is needed to confirm that it stays at zero.'),
 H('Bonus: do night users order more in the day?'),
 P('Among customers active before launch, day orders per user over 8 weeks changed by -0.20 for night users and -0.16 for others: difference -0.04 (95% CI -0.11 to +0.03). No evidence of a gain. This is observational, since users chose whether to order at night. Total day volume was also flat (143,255 before, 144,383 after).'),
 H('Bonus: 4-week night forecast'),
 P('Damped linear trend x weekday factor. It beats a repeat-last-week baseline in Gurugram and Hyderabad, but not in Bengaluru or Mumbai, so treat it as a rough guide.'),
 csv('forecast_weekly', ['date','Bengaluru','Gurugram','Hyderabad','Mumbai'], ['Week starting','Bengaluru','Gurugram','Hyderabad','Mumbai'], 0),
 Spacer(1,6), csv('forecast_backtest', ['city','model_mape_pct','naive_mape_pct'], ['City','Model error % (MAPE)','Baseline error %'], 1),
 H('M7. AI judgment')] + B([
 '<b>Where AI helped:</b> Claude (chat) profiled the data, wrote the cleaning SQL, the analysis and the dashboard code, and drafted this report and the memo.',
 '<b>Checks built into the work:</b> duplicate pairs have identical timestamps after the UTC conversion; every refund links to a delivered order; no store city disagrees with the cleaned city; the dashboard’s night filter reproduces the answer table (29,343 orders, AOV 475, margin -21.52, on-time 80.3%, repeat 85.7%).',
 '<b>Where AI was wrong:</b> the first day-behaviour table labelled the two comparison groups "free" and "control", although they were night users and other users. It was caught on reading the output and relabelled. The first analysis run also crashed because a cost column was stored as a decimal type.',
 '<b>Judgment call to question:</b> a refund row’s own timestamp is 6 hours after the order, so using it would move 43% of refunds into the wrong day/night group.']) + [
 PageBreak(), H('M3. The 12 questions: answers and queries'),
 P('Queries run on the tables built by sql/01_clean.sql.'),
 T([['#','Answer'],
  [1,'316,981 delivered orders'], [2,'Bengaluru 3,21,23,771.74; Mumbai 2,91,64,027.49; Gurugram 1,70,17,372.66; Hyderabad 1,68,15,852.52 (Rs)'],
  [3,'16.89%'], [4,'Night Rs 475.08; day Rs 575.30'], [5,'Night 80.31%; day 66.58%'], [6,'Night Rs -21.52; day Rs 97.17'],
  [7,'Hyderabad (Rs -52.14)'], [8,'85.72% (7,687 of 8,968)'], [9,'Night 2.72%; day 1.81%'], [10,'3,702'], [11,'102,224'],
  [12,'Free 0.7467; control 0.6501; lift +14.85%']], [30,485])]
for block in re.split(r'(?m)^(?=-- Q\d)', open('sql/02_questions.sql').read()):
    if block.strip():
        story += [Spacer(1,6), Preformatted(block.strip(), S['Code'].clone('q', fontSize=6.5, leading=8, leftIndent=0), maxLineLength=125)]
doc('REPORT.pdf', story)
