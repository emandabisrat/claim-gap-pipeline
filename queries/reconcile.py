import duckdb
con = duckdb.connect()
RAW = "read_parquet('data/food.parquet')"
NUT = "read_parquet('data/silver/fact_nutrition/*.parquet')"
DIM = "read_parquet('data/silver/dim_product/*.parquet')"
CL = "read_parquet('data/silver/bridge_claim/*.parquet')"

# A. Sugar coverage: raw file vs silver
raw = con.execute(f"""select
    count(*) filter (where len(list_filter(nutriments, lambda x: x.name = 'sugars' and x."100g" is not null)) > 0),
    count(*) filter (where len(list_filter(nutriments, lambda x: x.name = 'sugars')) > 0),
    count(*) from {RAW}""").fetchone()
silver = con.execute(f"select count(distinct code) from {NUT} where nutrient='sugars' and value_100g is not null").fetchone()[0]
print(f"A. products with sugars (100g not null): raw={raw[0]:,}  silver={silver:,}")
print(f"   products with a sugars entry at all (raw): {raw[1]:,} of {raw[2]:,}")

# B. Added-sugar ingredient check, whole-word match (same idea as Atlas Search), same ingredient text limit
PAT = r"\b(sugar|sucre|azucar|zucker|glucose syrup|glucose-fructose|fructose|dextrose|honey|miel|invert sugar|agave|molasses|sirop de glucose|sirop d''agave)\b"
res = con.execute(f"""select count(*), count(*) filter (where regexp_matches(lower(left(d.ingredients_text, 3000)), '{PAT}'))
    from {CL} c join {DIM} d using(code)
    where c.claim_type = 'no_added_sugar' and d.ingredients_text is not null and d.ingredients_text <> ''""").fetchone()
print(f"B. whole-word regex: {res[1]:,} of {res[0]:,} = {100*res[1]/res[0]:.1f}%   (Atlas Search earlier: 1,447 of 24,570 = 5.9%)")