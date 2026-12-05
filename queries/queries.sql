-- name: Q1 duplicate product codes in silver (data quality check)
SELECT code, count(*) AS n
FROM read_parquet('data/silver/dim_product/*.parquet')
GROUP BY code HAVING count(*) > 1;

-- name: Q2 real protein-related label tags (to fix the claim pattern)
SELECT tag, count(*) AS n
FROM (SELECT unnest(labels_tags) AS tag FROM read_parquet('data/silver/dim_product/*.parquet'))
WHERE tag ILIKE '%protein%'
GROUP BY tag ORDER BY n DESC LIMIT 15;

-- name: Q3 real sugar-related label tags (to check the claim patterns)
SELECT tag, count(*) AS n
FROM (SELECT unnest(labels_tags) AS tag FROM read_parquet('data/silver/dim_product/*.parquet'))
WHERE tag ILIKE '%sugar%'
GROUP BY tag ORDER BY n DESC LIMIT 25;

-- name: Q4 flagged share by claim type (products with data only)
SELECT claim_type,
       count(*) AS products,
       count(*) FILTER (WHERE gap_flag IS NOT NULL) AS with_data,
       count(*) FILTER (WHERE gap_flag) AS flagged,
       round(100.0 * count(*) FILTER (WHERE gap_flag) / count(*) FILTER (WHERE gap_flag IS NOT NULL), 1) AS pct_flagged
FROM read_parquet('data/gold/fact_claim_gap/*.parquet')
GROUP BY claim_type ORDER BY pct_flagged DESC;

-- name: Q5 worst brands per claim type (window rank, brands with 30+ products)
SELECT * FROM read_parquet('data/gold/brand_gap/*.parquet')
WHERE n_products >= 30
QUALIFY row_number() OVER (PARTITION BY claim_type ORDER BY pct_flagged DESC, n_products DESC) <= 5
ORDER BY claim_type, pct_flagged DESC;

-- name: Q6 flagged share by country (200+ claim products)
SELECT country, count(*) AS n, round(100.0 * count(*) FILTER (WHERE gap_flag) / count(*), 1) AS pct_flagged
FROM (SELECT unnest(countries_tags) AS country, gap_flag
      FROM read_parquet('data/gold/fact_claim_gap/*.parquet') WHERE gap_flag IS NOT NULL)
GROUP BY country HAVING count(*) >= 200
ORDER BY pct_flagged DESC LIMIT 15;