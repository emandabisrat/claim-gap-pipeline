import os, duckdb
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

# Way 1: SQL (DuckDB over the gold Parquet)
sql = duckdb.connect().execute("""
SELECT claim_type, count(*) FILTER (WHERE gap_flag IS NOT NULL), count(*) FILTER (WHERE gap_flag)
FROM read_parquet('data/gold/fact_claim_gap/*.parquet') GROUP BY claim_type""").fetchall()
sql = {r[0]: (r[1], r[2]) for r in sql}

# Way 2: MQL (aggregation over the Atlas documents)
coll = MongoClient(os.environ["MONGODB_URI"])[os.getenv("MONGODB_DB", "claimgap")]["products"]
mql = {d["_id"]: (d["with_data"], d["flagged"]) for d in coll.aggregate([
    {"$unwind": "$claims"},
    {"$group": {"_id": "$claims.claim_type",
                "with_data": {"$sum": {"$cond": [{"$ne": ["$claims.gap_flag", None]}, 1, 0]}},
                "flagged": {"$sum": {"$cond": [{"$eq": ["$claims.gap_flag", True]}, 1, 0]}}}}])}

print(f"{'claim_type':16}{'SQL with_data/flagged':>26}{'MQL with_data/flagged':>26}  result")
all_ok = True
for k in sorted(sql):
    ok = sql[k] == mql.get(k)
    all_ok &= ok
    print(f"{k:16}{str(sql[k]):>26}{str(mql.get(k)):>26}  {'MATCH' if ok else 'MISMATCH'}")
print("\nALL MATCH" if all_ok else "\nCHECK MISMATCHES")