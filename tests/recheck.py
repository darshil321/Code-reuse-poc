import sys,json,glob,sqlite3; sys.path.insert(0,'/home/user/tools'); import check
c=sqlite3.connect('/home/user/arms/C/todo.db'); c.row_factory=sqlite3.Row
for r in c.execute("select * from todo order by ord").fetchall():
    old=open(r['orig_file']).read(); f=r['work_file'].split('/')[-1]
    for a in 'ABC':
        ok,m=check.check(r['repo'],r['repo_path'],old,open(f"/home/user/arms/{a}/{r['id']}/{f}").read(),r['must_call'] if a=='C' else None,hide=json.loads(r['hide']),todo_id=r['id'])
        print(r['id'],a,'OK' if ok else 'NOT DONE',m)
