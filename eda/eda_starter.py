"""
Week 8 EDA starter: DuckDB over the Open Food Facts Parquet export.
Run:  pip install duckdb && python eda_starter.py
NOT TESTED against the live file (no network in my sandbox). Column names follow the
OFF Hugging Face parquet schema as I understand it; step 0 prints the real schema so
you can fix any name that differs.
"""
import duckdb

SRC = "hf://datasets/openfoodfacts/product-database/food.parquet"
# If you downloaded it locally, use: SRC = "food.parquet"

con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs;")
con.execute(f"CREATE VIEW off AS SELECT * FROM read_parquet('{SRC}')")

print("== 0. Schema ==")
print(con.execute("DESCRIBE off").fetchdf().to_string())

print("\n== 1. Size and completeness (paste into slide 5 stat cards) ==")
print(con.execute("""
SELECT count(*) AS products,
       round(100*avg((len(list_filter(nutriments, lambda x: x.name = 'sugars' AND x."100g" IS NOT NULL)) > 0)::int),1) AS pct_with_sugars,
       round(100*avg((len(ingredients_text) > 0)::int),1)         AS pct_with_ingredients,
       round(100*avg((nutriscore_grade IS NOT NULL
                      AND nutriscore_grade NOT IN ('unknown','not-applicable'))::int),1) AS pct_nutriscore
FROM off
""").fetchdf().to_string())

print("\n== 2. Top countries ==")
print(con.execute("""
SELECT c AS country, count(*) AS n
FROM off, UNNEST(countries_tags) AS t(c)
GROUP BY 1 ORDER BY 2 DESC LIMIT 10
""").fetchdf().to_string())

print("\n== 3. First result: sugar-related claims vs. sugars per 100 g ==")
# Claim tags live in labels_tags (e.g. en:no-added-sugar, en:no-sugar).
# sugars_100g is pulled out of the nutriments list of structs.
print(con.execute("""
WITH p AS (
  SELECT code,
         list_contains(labels_tags, 'en:no-added-sugar') OR list_contains(labels_tags, 'en:no-sugar')
           OR list_contains(labels_tags, 'en:low-sugar') AS sugar_claim,
         list_filter(nutriments, lambda x: x.name = 'sugars')[1]."100g" AS sugars_100g
  FROM off
)
SELECT count(*) FILTER (WHERE sugar_claim)                                 AS products_with_sugar_claim,
       count(*) FILTER (WHERE sugar_claim AND sugars_100g IS NOT NULL)     AS with_sugar_value,
       count(*) FILTER (WHERE sugar_claim AND sugars_100g > 5)             AS claim_but_over_5g,
       count(*) FILTER (WHERE sugar_claim AND sugars_100g > 12.5)          AS claim_but_over_12_5g
FROM p
""").fetchdf().to_string())
print("\nNote: 5 g/100 g is a placeholder threshold; state the rule you use on the slide "
      "and report results at 2 thresholds (sensitivity).")
