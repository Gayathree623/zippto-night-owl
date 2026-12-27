"""Run: python build.py  -> cleans data, answers the 12 questions, writes dashboard data."""
import duckdb, re, pathlib
db = duckdb.connect()
db.execute(pathlib.Path('sql/01_clean.sql').read_text())
out = ['# Answer table\n']
for block in re.split(r'(?m)^(?=-- Q\d)', pathlib.Path('sql/02_questions.sql').read_text()):
    if not block.strip(): continue
    title = block.splitlines()[0][3:]
    df = db.execute(block).df()
    out.append(f"## {title}\n\n```\n{df.to_string(index=False)}\n```\n\n```sql\n{block.strip()}\n```\n")
    print(title); print(df.to_string(index=False))
pathlib.Path('outputs/answers.md').write_text('\n'.join(out))
cols = ("order_id,customer_id,store_id,city,ts_ist,hr,is_night,since_launch,gmv,discount,delivery_fee,"
        "refund_amount,on_time,experiment_group,net_revenue,rider_cost,packaging_cost,store_cost,cm")
cols = ",".join(f"{c}::DOUBLE AS {c}" if c in ("net_revenue","rider_cost","packaging_cost","store_cost","cm","refund_amount","gmv","discount","delivery_fee") else c for c in cols.split(","))
db.execute(f"COPY (SELECT {cols} FROM margin ORDER BY ts_ist) TO 'data/orders_clean.parquet' (FORMAT parquet, COMPRESSION zstd)")
steps = db.execute("""SELECT 'raw' step,count(*) n FROM raw UNION ALL SELECT 'after dedup',count(*) FROM dedup
 UNION ALL SELECT 'after test removal',count(*) FROM no_test UNION ALL SELECT 'delivered orders',count(*) FROM orders""").df()
steps.to_csv('outputs/cleaning_counts.csv', index=False); print(steps)
for q in ["SELECT status,count(*) FROM no_test GROUP BY 1","SELECT count(*) FROM raw WHERE is_test",
 "SELECT count(*) FROM typed WHERE city<>trim(city) OR 1=0","SELECT count(*) FROM raw WHERE city NOT IN ('Bengaluru','Mumbai','Gurugram','Hyderabad')",
 "SELECT count(*) FROM raw WHERE status='REFUNDED'","SELECT count(*) FROM refunds",
 "SELECT count(*) FROM store_nights s WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE is_night AND o.store_id=s.store_id AND CAST(ts_ist AS DATE)=night)",
 "SELECT count(*) FROM (SELECT order_id,status FROM raw GROUP BY ALL HAVING count(*)>1 AND count(DISTINCT source_system)>1)",
 "SELECT count(*) FROM orders WHERE experiment_group='unassigned'"]:
    print(q[:90], db.execute(q).fetchall())
