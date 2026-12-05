import duckdb, re, sys
sql = open("queries/queries.sql").read()
con = duckdb.connect()
for block in re.split(r"-- name: ", sql)[1:]:
    name, _, body = block.partition("\n")
    print(f"\n=== {name} ===")
    print(con.execute(body.strip().rstrip(";")).fetchdf().to_string(index=False))