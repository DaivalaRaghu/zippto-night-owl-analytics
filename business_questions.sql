-- Q1
SELECT COUNT(*) AS delivered_orders FROM orders;
-- Q2
SELECT city, ROUND(SUM(net_gmv),2) AS net_gmv, DENSE_RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank FROM launch GROUP BY city ORDER BY city_rank;
-- Q3
SELECT ROUND(100.0*SUM(CASE WHEN hour_band='Night' THEN 1 ELSE 0 END)/COUNT(*),4) AS night_share_pct FROM launch;
-- Q4
SELECT hour_band, ROUND(AVG(gmv),2) AS aov FROM launch GROUP BY hour_band;
-- Q5
SELECT hour_band, ROUND(100.0*AVG(on_time),4) AS on_time_pct FROM launch GROUP BY hour_band;
-- Q6
SELECT hour_band, ROUND((SUM(margin_before_store)-CASE WHEN hour_band='Night' THEN (SELECT SUM(store_cost) FROM store_nights) ELSE 0 END)/COUNT(*),4) AS margin_per_order FROM launch GROUP BY hour_band;
-- Q7
WITH m AS (SELECT city, SUM(margin_before_store) AS margin, COUNT(*) AS n FROM launch WHERE hour_band='Night' GROUP BY city), c AS (SELECT city,SUM(store_cost) AS cost FROM store_nights GROUP BY city) SELECT c.city, ROUND((COALESCE(m.margin,0)-c.cost)/NULLIF(m.n,0),4) AS margin_per_order FROM c LEFT JOIN m ON c.city=m.city WHERE m.n>0 ORDER BY margin_per_order LIMIT 1;
-- Q8
WITH n AS (SELECT customer_id, COUNT(*) AS orders FROM launch WHERE hour_band='Night' GROUP BY customer_id) SELECT ROUND(100.0*AVG(CASE WHEN orders>=2 THEN 1.0 ELSE 0 END),4) AS repeat_pct FROM n;
-- Q9
SELECT hour_band, ROUND(100.0*SUM(refund_amount)/SUM(gmv),4) AS refund_pct FROM launch GROUP BY hour_band;
-- Q10
SELECT value AS duplicates_removed FROM audit WHERE metric='duplicates_removed';
-- Q11
SELECT value AS raw_utc_rows FROM audit WHERE metric='raw_utc_rows';
-- Q12
WITH n AS (SELECT customer_id,COUNT(*) AS night_orders FROM launch WHERE hour_band='Night' GROUP BY customer_id), g AS (SELECT a.experiment_group, AVG(COALESCE(n.night_orders,0)*1.0) AS frequency FROM assignments a LEFT JOIN n ON a.customer_id=n.customer_id GROUP BY a.experiment_group) SELECT MAX(CASE WHEN experiment_group='free_delivery' THEN frequency END) AS free_delivery, MAX(CASE WHEN experiment_group='control' THEN frequency END) AS control, 100.0*(MAX(CASE WHEN experiment_group='free_delivery' THEN frequency END)/NULLIF(MAX(CASE WHEN experiment_group='control' THEN frequency END),0)-1) AS lift_pct FROM g;
