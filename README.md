# Claim-Gap: front-of-pack claims vs. back-of-pack data

## Problem and user
Compliance and private-label teams at food retailers and brands can hand-review only a few products.
They use this to see which products make health claims their own nutrition and ingredients contradict,
check the riskiest first, and decide what to reformulate or relabel. Output is review flags, not legal conclusions.

## Data
| Source | Size | How obtained |
|---|---|---|
| Open Food Facts (food.parquet) | 4.92M products, __ GB | Bulk export, ODbL licence |
| USDA FoodData Central Branded Foods | __ rows, __ MB | CSV download |
Data is not in this repo; see "Run it".

## Architecture (medallion)
- Bronze: raw OFF Parquet, unchanged, with ingest timestamp (Spark)
- Silver: cleaned tables at stated grain: dim_product, fact_nutrition, bridge_claim, bridge_additive, usda_branded (Spark)
- Gold: fact_claim_gap + brand/category/country rollups (Spark -> Parquet), served from DuckDB and MongoDB Atlas
- AI step: Claude over MongoDB MCP classifies claims; agreement vs hand labels reported
- Refresh: incremental load on last_modified_t watermark
_(diagram: docs/architecture.png)_

## Run it
_(fill in as each step works)_

## Queries
At least 5 in /queries, each with results and a check.

## Results
_(fill in)_
