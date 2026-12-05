import os
from pyspark.sql import SparkSession, functions as F

# Paths come from env vars so the same job can later run on a cloud bucket.
SRC = os.getenv("OFF_SRC", "data/food.parquet")
OUT = os.getenv("BRONZE_OUT", "data/bronze/off")

spark = (SparkSession.builder.master("local[*]").appName("bronze_off")
         .config("spark.driver.memory", os.getenv("SPARK_MEM", "4g"))
         .getOrCreate())

df = spark.read.parquet(SRC).withColumn("_ingest_ts", F.current_timestamp())
df.write.mode("overwrite").parquet(OUT)

n = spark.read.parquet(OUT).count()
print(f"bronze rows: {n:,}")
spark.stop()