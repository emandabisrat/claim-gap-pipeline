import os
from pyspark.sql import SparkSession, functions as F

SRC = os.getenv("OFF_SRC", "data/food.parquet")      # bronze = raw OFF file, unchanged
OUT = os.getenv("SILVER_OUT", "data/silver")

spark = (SparkSession.builder.master(f"local[{os.getenv('SPARK_CORES','2')}]")
         .appName("silver_off").config("spark.driver.memory", os.getenv("SPARK_MEM", "4g"))
         .config("spark.sql.shuffle.partitions", "32").getOrCreate())

raw = spark.read.parquet(SRC).select(
    "code", "brands", "categories_tags", "countries_tags", "labels_tags", "additives_tags",
    "nova_group", "nutriscore_grade", "last_modified_t", "completeness",
    "product_name", "ingredients_text", "nutriments")

def first_text(col):  # prefer the 'main' language entry, else the first one; empty list -> NULL
    return F.expr(f"coalesce(get(filter({col}, x -> x.lang = 'main'), 0).text, get({col}, 0).text)")
# dim_product: 1 row per barcode
dim = raw.select(
    "code", "brands", "categories_tags", "countries_tags", "labels_tags", "additives_tags",
    "nova_group", "nutriscore_grade", "last_modified_t", "completeness",
    first_text("product_name").alias("product_name"),
    first_text("ingredients_text").alias("ingredients_text"))
dim.write.mode("overwrite").parquet(f"{OUT}/dim_product")

# fact_nutrition: 1 row per product x nutrient (key nutrients only)
NUTRIENTS = "'sugars','added-sugars','salt','sodium','fat','saturated-fat','proteins','fiber','carbohydrates','energy-kcal'"
nut = (raw.select("code", F.expr(f"filter(nutriments, x -> x.name in ({NUTRIENTS}))").alias("n"))
          .select("code", F.explode("n").alias("n"))
          .select("code", F.col("n.name").alias("nutrient"),
                  F.col("n.100g").alias("value_100g"), F.col("n.unit").alias("unit")))
nut.write.mode("overwrite").parquet(f"{OUT}/fact_nutrition")

# bridge_claim: 1 row per product x claim, from label tags
claims = (raw.select("code", F.explode("labels_tags").alias("tag"))
  .withColumn("claim_type", F
     .when(F.col("tag").rlike(r"^en:(no|without)-(added-)?sugars?$|^en:sugar-free$|^en:unsweetened$"), "no_added_sugar")
     .when(F.col("tag").rlike(r"^en:low(-in)?-sugars?$"), "low_sugar")
     .when(F.col("tag").rlike(r"^en:(low|no)-fat$|^en:fat-free$"), "low_fat")
     .when(F.col("tag").rlike(r"^en:(low|no)-(salt|sodium)$"), "low_salt")
     .when(F.col("tag").rlike(r"^en:high-protein$"), "high_protein"))
  .where("claim_type is not null").select("code", "claim_type", F.col("tag").alias("claim_tag")).distinct())
claims.write.mode("overwrite").parquet(f"{OUT}/bridge_claim")

for t in ["dim_product", "fact_nutrition", "bridge_claim"]:
    print(t, f"{spark.read.parquet(f'{OUT}/{t}').count():,}")
spark.stop()