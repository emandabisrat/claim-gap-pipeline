import os, duckdb
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()
con = duckdb.connect()
cur = con.execute("""
SELECT g.code,
       any_value(g.product_name) AS product_name,
       any_value(g.brand) AS brand,
       any_value(g.countries_tags) AS countries,
       any_value(g.nova_group) AS nova_group,
       any_value(g.nutriscore_grade) AS nutriscore_grade,
       left(any_value(d.ingredients_text), 3000) AS ingredients_text,
       any_value(d.last_modified_t) AS last_modified_t,
              list({'claim_type': g.claim_type, 'metric_value': g.metric_value, 'threshold': g.threshold::DOUBLE,
             'ratio': g.ratio, 'gap_flag': g.gap_flag, 'severity': g.severity}) AS claims
FROM read_parquet('data/gold/fact_claim_gap/*.parquet') g
JOIN read_parquet('data/silver/dim_product/*.parquet') d USING (code)
GROUP BY g.code
""")
cols = [c[0] for c in cur.description]

coll = MongoClient(os.environ["MONGODB_URI"])[os.getenv("MONGODB_DB", "claimgap")]["products"]
coll.drop()   # idempotent reload

batch, total = [], 0
for row in cur.fetchall():
    doc = dict(zip(cols, row))
    doc["_id"] = doc["code"]
    batch.append(doc)
    if len(batch) == 2000:
        coll.insert_many(batch); total += len(batch); batch = []
if batch:
    coll.insert_many(batch); total += len(batch)

stats = coll.database.command("collstats", "products")
print(f"loaded {total:,} product documents; storage ~{stats['storageSize']/1e6:.0f} MB")