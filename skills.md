# Agent instructions and skills (how Claude was controlled in this project)

## Role
Claude helps classify whether a front-of-pack claim is consistent with a product's nutrition and ingredients.
It reads product documents from MongoDB Atlas through the MongoDB MCP server (read-only database user).

## Rules given to Claude
- Output one label per (product, claim): CONSISTENT, INCONSISTENT, or UNCLEAR, plus a one-sentence reason.
- Use only fields present in the document. If a needed field is missing, answer UNCLEAR. Never guess.
- State the rule used (e.g. "low sugar" = <= 5 g sugars per 100 g).
- Outputs are review flags, not legal conclusions.

## Validation
- 50 products hand-labelled; agreement rate reported in docs/results.md.
- Key numbers computed two ways (DuckDB SQL and MongoDB MQL) and compared in queries/.

## Secrets
Connection strings live only in .env (gitignored). Nothing secret appears in the repo, slides or recording.
