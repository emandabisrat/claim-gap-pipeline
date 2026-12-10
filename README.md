# Label Check: do health claims match the back of the pack?

**Who it's for:** compliance and private-label teams at food retailers and brands.
Misleading claims expose brands to regulator attention, class-action lawsuits and lost shopper trust, yet teams can hand-review only a handful of products. Label Check ranks which packs to review first.

**Headline finding:** a simple sugar limit flags 51.0% of "no added sugar" packs (22,500 of 44,139), but only 5.9% (1,447 of 24,570 with an ingredient list) actually list an added-sugar ingredient. Checking ingredients, not just a number, points reviewers at the real contradictions. Results are review flags, not legal conclusions.

## Data
| Source | Size | How obtained | Licence |
|---|---|---|---|
| Open Food Facts `food.parquet` | 4,918,257 products, 7.5 GB, 111 columns | Hugging Face bulk export (snapshot downloaded Nov 17, 2026) | ODbL |
| USDA FoodData Central, Branded Foods | 443,368 products, CSV release 2026-10-29 (0.9 GB products + 1.4 GB nutrients) | fdc.nal.usda.gov/download-datasets | Public domain |

Data is not in this repo (see "Run it"). Hard parts: only 27.6% of products have ingredient text, 61 duplicate barcodes, 6,703 impossible sugar values (over 100 g per 100 g), barcode leading zeros differ between sources, and a 7.5 GB file on an 8 GB laptop.

## Architecture (medallion)
![architecture](docs/architecture.png)

- **Bronze:** the raw Open Food Facts Parquet file, unchanged (a full copy ran out of memory on an 8 GB laptop, so the raw file is the bronze layer).
- **Silver (Spark):** picks needed columns, dedupes by barcode, takes main-language text, explodes nutrients and claim tags into `dim_product`, `fact_nutrition`, `bridge_claim`.
- **Gold (Spark):** tests each claim against a rule and scores the gap in `fact_claim_gap`, with a `brand_gap` rollup.
- **Serve:** 65,412 product documents in MongoDB Atlas with an Atlas Search index; DuckDB for queries and checks; Claude over the MongoDB MCP server (read-only) for claim classification; a Streamlit dashboard.

| Tool | Job |
|---|---|
| Spark (local, 2 cores) | cleans and scores the full 7.5 GB file; too big for pandas or laptop memory |
| DuckDB | fast SQL over the Parquet files for EDA, checks and the USDA join |
| MongoDB Atlas + Atlas Search | one document per product with claims nested; text search over ingredient lists |
| Claude + MongoDB MCP | classifies whether a claim fits the product; output checked against hand labels |

Spark and DuckDB run locally; Atlas and Claude over MCP are cloud services.

## Run it
Needs Python 3.13, Java 17, a free MongoDB Atlas M0 cluster, and about 15 GB of disk.

1. `pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and add your Atlas connection string (never commit `.env`). Add your IP in Atlas Network Access.
3. Download `food.parquet` from `https://huggingface.co/datasets/openfoodfacts/product-database/resolve/main/food.parquet` into `data/`.
4. Download the Branded Foods CSV from fdc.nal.usda.gov/download-datasets and unzip into `data/usda/`.
5. `SPARK_MEM=4g python3 pipeline/silver/build_silver.py`
6. `python3 pipeline/gold/build_gold.py`
7. `python3 serve/load_atlas.py` then `python3 serve/create_search_index.py`
8. Queries and checks: `python3 queries/run_queries.py`, `queries/two_way_check.py`, `queries/hidden_sugar_search.py`, `queries/reconcile.py`, `queries/usda_crosscheck.py`, `queries/make_charts.py`
9. Dashboard: `streamlit run app/dashboard.py`

## Queries (in `queries/`)
`queries.sql` (six queries: duplicates, real label tags, flag rate by claim, window-ranked brands, country rollup), `two_way_check.py` (SQL vs MongoDB aggregation), `hidden_sugar_search.py` (Atlas Search), `usda_crosscheck.py` (cross-source join), `reconcile.py` (coverage and regex checks).

## How the numbers were checked
- SQL and MQL flag counts match for all five claim types.
- Whole-word ingredient regex found 1,458 packs; Atlas Search found 1,447 (both 5.9%).
- Open Food Facts vs USDA: 88.6% of 339,906 matched products are within 1 g of sugar. USDA's added sugars flag 4.7% of 212 "no added sugar" packs; our ingredient check caught 7 of USDA's 10.
- Claude vs hand labels on 24 products: 75% agreement (the sugar-limit rule: 62%); 17 of 19 when Claude committed to an answer. Details in `docs/agreement.txt`. Agent instructions in `skills.md`.

## Limits and next steps
Ingredient text exists for only 27.6% of products; the AI and USDA checks are small samples (24 and 212 packs). Not built: an incremental refresh on `last_modified_t`, and Spark on GKE.