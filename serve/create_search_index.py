import os, time
from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.operations import SearchIndexModel

load_dotenv()
coll = MongoClient(os.environ["MONGODB_URI"])[os.getenv("MONGODB_DB", "claimgap")]["products"]
NAME = "product_search"

if not list(coll.list_search_indexes(NAME)):
    coll.create_search_index(model=SearchIndexModel(
        name=NAME,
        definition={"mappings": {"dynamic": False, "fields": {
            "ingredients_text": {"type": "string"},
            "product_name": {"type": "string"},
            "brand": {"type": "string"}}}}))
    print("index requested, waiting...")

while True:
    idx = list(coll.list_search_indexes(NAME))
    if idx and idx[0].get("queryable"):
        print("search index ready"); break
    time.sleep(10)