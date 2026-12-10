# How Claude was controlled in this project

## Setup
Claude reads product documents from MongoDB Atlas through the MongoDB MCP server, started with `--readOnly` and a read-only Atlas database user (`Only read any database`). The connection string lives only in the local Claude config, never in this repo.

## Task given to Claude
For each product and claim, return one label: CONSISTENT, INCONSISTENT or UNCLEAR, plus a one-sentence reason.

## Rules
- Use only fields in the document (claims, ingredients_text, metric_value, threshold). Never guess.
- For "no added sugar", judge the ingredient list: juice concentrates and syrups used for sweetening are added sugar; polyol or intense sweeteners are not sugars.
- If a needed value is missing, the record looks mismatched, or the text is not readable, answer UNCLEAR.
- Output is a review flag, not a legal conclusion.

## Validation
- 24 products sampled with MongoDB `$sample` (16 "no added sugar", 8 other claim types).
- I labeled them blind in `docs/label_sample.csv`; Claude's labels are in `docs/ai_labels.csv`.
- `queries/agreement.py` compares them: Claude 75% (18 of 24) vs the numeric rule 62%; 17 of 19 when Claude committed. Output in `docs/agreement.txt`.
- Two outright disagreements were definitional (whether aspartame or maltitol syrup count as added sugar).