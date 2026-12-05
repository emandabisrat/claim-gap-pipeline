import os
from pyspark.sql import SparkSession, functions as F

SILVER = os.getenv("SILVER_OUT", "data/silver")
OUT = os.getenv("GOLD_OUT", "data/gold")

spark = (SparkSession.builder.master(f"local[{os.getenv('SPARK_CORES','2')}]")
         .appName("gold_claim_gap").config("spark.driver.memory", os.getenv("SPARK_MEM", "4g"))
         .config("spark.sql.shuffle.partitions", "32").getOrCreate())

claims = spark.read.parquet(f"{SILVER}/bridge_claim")
dim = spark.read.parquet(f"{SILVER}/dim_product")
NUTS = ["sugars", "fat", "salt", "proteins", "energy-kcal"]

# Only nutrients for products that make a claim (small), pivoted to one row per product
nut = (spark.read.parquet(f"{SILVER}/fact_nutrition").where(F.col("nutrient").isin(NUTS))
       .join(F.broadcast(claims.select("code").distinct()), "code"))
wide = (nut.groupBy("code").pivot("nutrient", NUTS).agg(F.first("value_100g"))
        .withColumnRenamed("energy-kcal", "kcal"))

df = claims.join(wide, "code", "left")
df = df.withColumn("metric_value", F.expr("""CASE claim_type
    WHEN 'no_added_sugar' THEN sugars WHEN 'low_sugar' THEN sugars
    WHEN 'low_fat' THEN fat WHEN 'low_salt' THEN salt
    WHEN 'high_protein' THEN try_divide(proteins * 400, kcal) END"""))   # protein = % of energy
df = df.withColumn("threshold", F.expr("""CASE claim_type
    WHEN 'no_added_sugar' THEN 5.0 WHEN 'low_sugar' THEN 5.0
    WHEN 'low_fat' THEN 3.0 WHEN 'low_salt' THEN 0.3 WHEN 'high_protein' THEN 20.0 END"""))
df = df.withColumn("ratio", F.expr("""CASE
    WHEN metric_value IS NULL THEN NULL
    WHEN claim_type = 'high_protein' AND metric_value = 0 THEN 10.0
    WHEN claim_type = 'high_protein' THEN try_divide(threshold, metric_value)
    ELSE try_divide(metric_value, threshold) END"""))
df = (df.withColumn("rule_id", F.concat(F.col("claim_type"), F.lit("_v1")))
        .withColumn("gap_flag", F.col("ratio") > 1)
        .withColumn("gap_score", F.least(F.col("ratio"), F.lit(10.0)))
        .withColumn("severity", F.when(F.col("ratio").isNull(), "no_data")
                                 .when(F.col("ratio") > 2, "high")
                                 .when(F.col("ratio") > 1, "medium").otherwise("ok")))

d = dim.select("code", "product_name", "countries_tags", "categories_tags", "nova_group", "nutriscore_grade",
                              F.expr("nullif(lower(trim(get(split(brands, ','), 0))), '')").alias("brand"))
gap = df.select("code", "claim_type", "rule_id", "metric_value", "threshold", "ratio",
                "gap_flag", "gap_score", "severity").join(d, "code", "left")
gap.write.mode("overwrite").parquet(f"{OUT}/fact_claim_gap")

# Rollup: brand x claim type, flagged share (needs enough products to mean anything)
brand = (spark.read.parquet(f"{OUT}/fact_claim_gap").where("brand is not null and gap_flag is not null")
         .groupBy("brand", "claim_type")
         .agg(F.count("*").alias("n_products"), F.sum(F.col("gap_flag").cast("int")).alias("n_flagged"),
              F.round(F.avg("gap_score"), 2).alias("avg_gap_score"))
         .withColumn("pct_flagged", F.round(100 * F.col("n_flagged") / F.col("n_products"), 1)))
brand.write.mode("overwrite").parquet(f"{OUT}/brand_gap")

g = spark.read.parquet(f"{OUT}/fact_claim_gap")
print(f"fact_claim_gap rows: {g.count():,}")
g.groupBy("claim_type", "severity").count().orderBy("claim_type", "severity").show(30)
spark.stop()