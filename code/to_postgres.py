"""to_postgres.py REPO "postgresql://..."   copy one indexed repo from SQLite into Postgres (run schema_postgres.sql once first)"""
import sys,sqlite3,json,psycopg,conf
repo,url=sys.argv[1:3]; s=sqlite3.connect(conf.db(repo))
with psycopg.connect(url) as p, p.cursor() as c:
    for t in("edge","symbol","component","repo"): c.execute(f"delete from {t} where {'name' if t=='repo' else 'repo'}=%s",(repo,))
    for t in("repo","component","symbol","edge"):
        q=s.execute(f"select * from {t}"); cols=[d[0] for d in q.description]; n=0
        with c.copy(f"copy {t}({','.join(cols)}) from stdin") as w:
            for r in q:
                r=[x.replace("\0","") if isinstance(x,str) else x for x in r]
                if t=="repo": r[cols.index("stats")]=json.dumps(json.loads(r[cols.index("stats")] or "{}"))
                w.write_row(r); n+=1
        print(t,n)
