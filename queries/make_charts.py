import os, duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

os.makedirs("docs/charts", exist_ok=True)
G, G2, RED = "#1F3D2B", "#2F6B4A", "#D8452B"
con = duckdb.connect()
DIM = "read_parquet('data/silver/dim_product/*.parquet')"
NUT = "read_parquet('data/silver/fact_nutrition/*.parquet')"
GAP = "read_parquet('data/gold/fact_claim_gap/*.parquet')"
CL = "read_parquet('data/silver/bridge_claim/*.parquet')"

# 1. Completeness of key fields
tot = con.execute(f"select count(*) from {DIM}").fetchone()[0]
m = con.execute(f"""select
  100*avg((product_name is not null and product_name <> '')::int),
  100*avg((brands is not null and brands <> '')::int),
  100*avg((ingredients_text is not null and ingredients_text <> '')::int),
  100*avg((nutriscore_grade is not null and nutriscore_grade not in ('unknown','not-applicable'))::int),
  100*avg((nova_group is not null)::int),
  100*avg((len(countries_tags) > 0)::int) from {DIM}""").fetchone()
sug = con.execute(f"select 100.0*count(distinct code)/{tot} from {NUT} where nutrient='sugars' and value_100g is not null").fetchone()[0]
labels = ["Product name", "Brand", "Ingredients text", "Nutri-Score", "NOVA group", "Country", "Sugars value"]
vals = list(m) + [sug]
print("COMPLETENESS %:", dict(zip(labels, [round(v, 1) for v in vals])))
fig, ax = plt.subplots(figsize=(7, 4))
ax.barh(labels[::-1], vals[::-1], color=G2)
for i, v in enumerate(vals[::-1]): ax.text(v + 1, i, f"{v:.1f}%", va="center")
ax.set_xlim(0, 110); ax.set_xlabel("% of 4.92M products with a value"); ax.set_title("Field completeness in Open Food Facts")
plt.tight_layout(); plt.savefig("docs/charts/1_completeness.png", dpi=200); plt.close()

# 2. Claims by type
c = con.execute(f"select claim_type, count(*) n from {CL} group by 1 order by 2 desc").fetchall()
print("CLAIMS:", c)
fig, ax = plt.subplots(figsize=(7, 3.5))
ax.barh([r[0] for r in c][::-1], [r[1] for r in c][::-1], color=G2)
for i, r in enumerate(c[::-1]): ax.text(r[1] + 500, i, f"{r[1]:,}", va="center")
ax.set_title("Products carrying each health claim"); ax.set_xlim(0, max(r[1] for r in c) * 1.15)
plt.tight_layout(); plt.savefig("docs/charts/2_claims.png", dpi=200); plt.close()

# 3. Sugar distribution (all products vs 'no added sugar' claim) + outliers
bad = con.execute(f"select count(*) filter (where value_100g > 100), count(*) filter (where value_100g < 0), count(*) from {NUT} where nutrient='sugars' and value_100g is not null").fetchone()
print("SUGAR OUTLIERS: >100 g:", bad[0], " negative:", bad[1], " of", bad[2])
allh = con.execute(f"""select least(floor(value_100g/2.5)*2.5, 100) b, count(*) from {NUT}
    where nutrient='sugars' and value_100g >= 0 group by 1 order by 1""").fetchall()
claimh = con.execute(f"""select least(floor(value_100g/2.5)*2.5, 100) b, count(*) from {NUT} n
    join {CL} c on n.code = c.code and c.claim_type = 'no_added_sugar'
    where nutrient='sugars' and value_100g >= 0 group by 1 order by 1""").fetchall()
ta, tc = sum(r[1] for r in allh), sum(r[1] for r in claimh)
fig, ax = plt.subplots(figsize=(7.5, 4))
ax.bar([r[0] for r in allh], [100*r[1]/ta for r in allh], width=2.2, color="#B7C4BC", label="All products")
ax.bar([r[0] for r in claimh], [100*r[1]/tc for r in claimh], width=1.2, color=RED, alpha=.85, label="'No added sugar' claim")
ax.axvline(5, color=G, ls="--"); ax.text(5.5, ax.get_ylim()[1]*0.9, "5 g rule", color=G)
ax.set_xlabel("Sugars per 100 g (capped at 100)"); ax.set_ylabel("% of products"); ax.legend(); ax.set_title("Sugar content distribution")
plt.tight_layout(); plt.savefig("docs/charts/3_sugar_distribution.png", dpi=200); plt.close()

# 4. Main finding: threshold rule vs ingredient check for 'no added sugar'
PAT = r"\b(sugar|sucre|azucar|zucker|glucose syrup|glucose-fructose|fructose|dextrose|honey|miel|invert sugar|agave|molasses|sirop de glucose|sirop d''agave)\b"
thr = con.execute(f"select 100.0*count(*) filter (where gap_flag)/count(*) filter (where gap_flag is not null) from {GAP} where claim_type='no_added_sugar'").fetchone()[0]
ing = con.execute(f"""select 100.0*count(*) filter (where regexp_matches(lower(left(d.ingredients_text, 3000)), '{PAT}'))/count(*), count(*)
    from {CL} c join {DIM} d using(code)
    where c.claim_type='no_added_sugar' and d.ingredients_text is not null and d.ingredients_text <> ''""").fetchone()
print(f"FINDING: threshold rule flags {thr:.1f}%; ingredient check flags {ing[0]:.1f}% of {ing[1]:,} products with ingredient text")
fig, ax = plt.subplots(figsize=(6, 4))
bars = ax.bar(["Sugar threshold\n(> 5 g/100 g)", "Added-sugar ingredient\nin ingredient list"], [thr, ing[0]], color=[RED, G2])
for b in bars: ax.text(b.get_x()+b.get_width()/2, b.get_height()+1, f"{b.get_height():.1f}%", ha="center")
ax.set_ylabel("% of 'no added sugar' products flagged"); ax.set_title("Two ways to test 'no added sugar'")
plt.tight_layout(); plt.savefig("docs/charts/4_threshold_vs_ingredients.png", dpi=200); plt.close()