import os
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()
coll = MongoClient(os.environ["MONGODB_URI"])[os.getenv("MONGODB_DB", "claimgap")]["products"]

TERMS = ["sugar", "sucre", "azucar", "zucker", "glucose syrup", "glucose-fructose", "fructose", "dextrose",
         "honey", "miel", "cane sugar", "invert sugar", "agave", "molasses", "sirop de glucose", "sirop d'agave"]
search = {"$search": {"index": "product_search", "compound": {
    "should": [{"phrase": {"query": t, "path": "ingredients_text"}} for t in TERMS], "minimumShouldMatch": 1}}}
claim = {"$match": {"claims.claim_type": "no_added_sugar"}}

denominator = coll.count_documents({"claims.claim_type": "no_added_sugar", "ingredients_text": {"$nin": [None, ""]}})
hit = next(coll.aggregate([search, claim, {"$count": "n"}]))["n"]
print(f"'no added sugar' products with ingredient text: {denominator:,}")
print(f"...whose ingredients list an added-sugar term: {hit:,} ({100*hit/denominator:.1f}%)\n")
print("Sample:")
for d in coll.aggregate([search, claim, {"$limit": 8},
                         {"$project": {"_id": 0, "product_name": 1, "brand": 1, "ingredients_text": {"$substrCP": ["$ingredients_text", 0, 90]}}}]):
    print(" ", d)