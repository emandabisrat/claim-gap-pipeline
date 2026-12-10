import os, duckdb

D = "data/usda/FoodData_Central_branded_food_csv_2026-10-29"
OUT = "data/usda/usda_branded.parquet"
PAT = r"\b(sugar|sucre|azucar|zucker|glucose syrup|glucose-fructose|fructose|dextrose|honey|miel|invert sugar|agave|molasses|sirop de glucose|sirop d''agave)\b"
con = duckdb.connect()

# 1. USDA -> one row per product with total and added sugars (cached as Parquet)
if not os.path.exists(OUT):
    print("Building USDA Parquet (first run only, a few minutes)...")
    con.execute(f"""copy (
      with n as (
        select fdc_id,
               max(case when nutrient_id = '2000' then try_cast(amount as double) end) s2000,
               max(case when nutrient_id = '1063' then try_cast(amount as double) end) s1063,
               max(case when nutrient_id = '1235' then try_cast(amount as double) end) added
        from read_csv('{D}/food_nutrient.csv', header=true, all_varchar=true, ignore_errors=true)
        where nutrient_id in ('2000', '1063', '1235') group by fdc_id)
      select b.fdc_id, ltrim(b.gtin_upc, '0') as gtin, b.brand_owner, b.ingredients,
             coalesce(n.s2000, n.s1063) as sugars_100g, n.added as added_sugars_100g
      from read_csv('{D}/branded_food.csv', header=true, all_varchar=true, ignore_errors=true) b
      left join n using (fdc_id)) to '{OUT}' (format parquet)""")

con.execute(f"""create view usda as select * from read_parquet('{OUT}') where gtin <> ''
                qualify row_number() over (partition by gtin order by fdc_id desc) = 1""")
con.execute("""create view off as
  select d.code, ltrim(d.code, '0') as gtin, s.value_100g as off_sugars, d.ingredients_text
  from read_parquet('data/silver/dim_product/*.parquet') d
  left join (select code, value_100g from read_parquet('data/silver/fact_nutrition/*.parquet') where nutrient = 'sugars') s using (code)""")

a = con.execute("select count(*), count(sugars_100g), count(added_sugars_100g) from usda").fetchone()
print(f"A. USDA branded products: {a[0]:,}; with total sugars: {a[1]:,}; with added sugars: {a[2]:,}")

b = con.execute("""select count(*), count(*) filter (where off_sugars is not null and sugars_100g is not null),
    count(*) filter (where abs(off_sugars - sugars_100g) <= 1), median(abs(off_sugars - sugars_100g)), corr(off_sugars, sugars_100g)
    from off join usda using (gtin)""").fetchone()
print(f"B. Open Food Facts products matched to USDA by barcode: {b[0]:,}")
print(f"   with sugar in both: {b[1]:,}; within 1 g/100 g of each other: {b[2]:,} ({100*b[2]/b[1]:.1f}%); "
      f"median difference {b[3]:.2f} g; correlation {b[4]:.3f}")

c = con.execute(f"""with m as (
    select o.ingredients_text, u.added_sugars_100g
    from off o join usda u using (gtin)
    join read_parquet('data/silver/bridge_claim/*.parquet') c on c.code = o.code and c.claim_type = 'no_added_sugar'
    where u.added_sugars_100g is not null and o.ingredients_text is not null and o.ingredients_text <> ''),
  f as (select added_sugars_100g > 0 as usda_added,
               regexp_matches(lower(left(ingredients_text, 3000)), '{PAT}') as regex_added from m)
  select count(*), count(*) filter (where usda_added), count(*) filter (where regex_added),
         count(*) filter (where usda_added = regex_added) from f""").fetchone()
print(f"C. 'No added sugar' packs also in USDA with added-sugar data and an ingredient list: {c[0]:,}")
if c[0]:
    print(f"   USDA reports added sugars > 0: {c[1]:,} ({100*c[1]/c[0]:.1f}%)")
    print(f"   Our ingredient check flags: {c[2]:,} ({100*c[2]/c[0]:.1f}%)")
    print(f"   The two agree on {c[3]:,} of {c[0]:,} packs ({100*c[3]/c[0]:.1f}%)")
    
t = con.execute(f"""with m as (
    select o.ingredients_text, u.added_sugars_100g
    from off o join usda u using (gtin)
    join read_parquet('data/silver/bridge_claim/*.parquet') c on c.code = o.code and c.claim_type = 'no_added_sugar'
    where u.added_sugars_100g is not null and o.ingredients_text is not null and o.ingredients_text <> '')
  select added_sugars_100g > 0 as usda_added,
         regexp_matches(lower(left(ingredients_text, 3000)), '{PAT}') as ingredient_check_flags, count(*) as packs
  from m group by 1, 2 order by 1, 2""").fetchall()
print("D. USDA added sugars vs ingredient check (usda_added, check_flags, packs):", t)