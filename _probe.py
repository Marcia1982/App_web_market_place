import duckdb
con = duckdb.connect("olist.duckdb", read_only=True)
print(con.execute("select table_schema, table_name, table_type from information_schema.tables where table_schema in ('crudo','limpio','estrella') order by 1,2").fetchall())
print("---limpio cols")
for r in con.execute("select table_name, column_name, data_type from information_schema.columns where table_schema='limpio' order by table_name, ordinal_position").fetchall():
    print(r)
print("---crudo cols")
for r in con.execute("select table_name, column_name, data_type from information_schema.columns where table_schema='crudo' order by table_name, ordinal_position").fetchall():
    print(r)
con.close()
