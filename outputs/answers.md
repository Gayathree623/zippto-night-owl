# Answer table

## Q1

```
 delivered_orders
           316981
```

```sql
-- Q1
SELECT count(*) AS delivered_orders FROM orders;
```

## Q2

```
     city     net_gmv
Bengaluru 32123771.74
   Mumbai 29164027.49
 Gurugram 17017372.66
Hyderabad 16815852.52
```

```sql
-- Q2
SELECT city, round(sum(gmv-refund_amount),2) AS net_gmv FROM orders WHERE since_launch GROUP BY city ORDER BY net_gmv DESC;
```

## Q3

```
 night_share_pct
           16.89
```

```sql
-- Q3
SELECT round(100.0*count(*) FILTER (WHERE is_night)/count(*),2) AS night_share_pct FROM orders WHERE since_launch;
```

## Q4

```
period    aov
 night 475.08
   day 575.30
```

```sql
-- Q4
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(avg(gmv),2) AS aov FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q5

```
period  on_time_pct
 night        80.31
   day        66.58
```

```sql
-- Q5
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(100*avg(on_time::INT),2) AS on_time_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q6 (empty store-nights are added to the night cost)

```
period  cm_per_order
 night        -21.52
   day         97.17
```

```sql
-- Q6 (empty store-nights are added to the night cost)
WITH empty AS (
  SELECT coalesce(sum(s.store_cost),0) AS cost FROM store_nights s
  WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.is_night AND o.store_id=s.store_id AND CAST(o.ts_ist AS DATE)=s.night))
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
  round((sum(cm) - CASE WHEN is_night THEN (SELECT cost FROM empty) ELSE 0 END)/count(*),2) AS cm_per_order
FROM margin WHERE since_launch GROUP BY is_night ORDER BY is_night DESC;
```

## Q7

```
     city  night_cm_per_order
Hyderabad              -52.14
 Gurugram              -50.65
   Mumbai               -9.41
Bengaluru               -1.77
```

```sql
-- Q7
SELECT city, round(sum(cm)/count(*),2) AS night_cm_per_order FROM margin WHERE since_launch AND is_night GROUP BY city ORDER BY 2;
```

## Q8

```
 night_customers  repeaters  repeat_rate_pct
            8968       7687            85.72
```

```sql
-- Q8
WITH c AS (SELECT customer_id, count(*) n FROM orders WHERE since_launch AND is_night GROUP BY 1)
SELECT count(*) AS night_customers, count(*) FILTER (WHERE n>=2) AS repeaters, round(100.0*count(*) FILTER (WHERE n>=2)/count(*),2) AS repeat_rate_pct FROM c;
```

## Q9

```
period  refund_rate_pct
 night            2.719
   day            1.810
```

```sql
-- Q9
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(100*sum(refund_amount)/sum(gmv),3) AS refund_rate_pct FROM orders WHERE since_launch GROUP BY is_night ORDER BY is_night DESC;
```

## Q10

```
 duplicate_rows_removed
                   3702
```

```sql
-- Q10
SELECT (SELECT count(*) FROM typed) - (SELECT count(*) FROM dedup) AS duplicate_rows_removed;
```

## Q11

```
 raw_utc_rows
       102224
```

```sql
-- Q11
SELECT count(*) AS raw_utc_rows FROM raw WHERE created_at LIKE '%Z';
```

## Q12

```
experiment_group  night_orders  users  night_orders_per_user  lift_pct
         control         13589  20902                 0.6501      0.00
   free_delivery         15754  21098                 0.7467     14.85
```

```sql
-- Q12
WITH u AS (SELECT experiment_group, count(*) AS users FROM experiment GROUP BY 1),
n AS (SELECT experiment_group, count(*) AS night_orders FROM orders WHERE since_launch AND is_night GROUP BY 1),
x AS (SELECT experiment_group, night_orders, users, 1.0*night_orders/users AS per_user FROM u JOIN n USING (experiment_group))
SELECT experiment_group, night_orders, users, round(per_user,4) AS night_orders_per_user,
 round(100*(per_user/(SELECT per_user FROM x WHERE experiment_group='control')-1),2) AS lift_pct FROM x ORDER BY 1;
```
