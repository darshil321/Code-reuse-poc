#!/usr/bin/env python3
"""To-do runner. State lives in a SQLite file, not in the chat. One to-do at a time; only the runner can mark one done.
  todo.py add ID --repo R --file path/in/repo --title "what to build" [--test "command"]
  todo.py next                          next open to-do, with what has to be built and the file to edit
  todo.py find ID --names a,b --phrases "x|y"   search what already exists (required before a lock)
  todo.py show ID path#name             read a candidate's code
  todo.py lock ID path#name             commit to reusing it
  todo.py none ID --why "..."           say that no candidate fits, with a reason for each of the top 5
  todo.py submit ID                     run the checks; done only if they pass
  todo.py status"""
import sqlite3,sys,json,os,argparse,shlex,subprocess,time,client,check,conf
DB=os.environ.get("TODO_DB",os.path.dirname(os.path.abspath(__file__))+"/todo.db"); c=sqlite3.connect(DB); c.row_factory=sqlite3.Row
c.execute("""create table if not exists todo(id text primary key,ord int,repo text,repo_path text,work_file text,orig_file text,title text,status text default 'open',must_call text,no_match_reason text,test_command text,hide text,tries int default 0,sessions text default '[]',found text,updated text)""")
c.execute("create table if not exists log(at text,session text,id text,event text,detail text)")
SES=os.environ.get("TODO_SESSION","s?")
def log(i,e,d=""): c.execute("insert into log values(?,?,?,?,?)",(time.strftime("%F %T"),SES,i,e,str(d)[:2000]))
def upd(i,**k):
    c.execute(f"update todo set {','.join(x+'=?' for x in k)},updated=? where id=?",(*k.values(),time.strftime("%F %T"),i)); c.commit()
def get(i):
    r=c.execute("select * from todo where id=?",(i,)).fetchone()
    if not r: sys.exit("no such to-do"); 
    return r
def started(i):
    r=get(i)
    if SES not in json.loads(r["sessions"]) or r["status"]=="open": sys.exit(f"{i} was not handed to this session: run todo.py next first")
    return r
def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("cmd"); p.add_argument("id",nargs="?"); p.add_argument("sym",nargs="?"); p.add_argument("--names",default=""); p.add_argument("--phrases",default=""); p.add_argument("--why",default=""); p.add_argument("--repo"); p.add_argument("--file"); p.add_argument("--title"); p.add_argument("--test",default=""); a=p.parse_args()
    if a.cmd=="add":
        import fleet
        root=fleet.checkout(a.repo,os.getcwd())
        if not root: sys.exit(f"only a copy of {a.repo} without files is indexed: run this inside your own clone of it")
        wf=os.path.join(root,a.file); of=os.path.abspath(DB)+f".orig/{a.id}/{os.path.basename(a.file)}"; os.makedirs(os.path.dirname(of),exist_ok=True)
        open(of,"w").write(open(wf).read() if os.path.exists(wf) else "")
        c.execute("insert into todo(id,ord,repo,repo_path,work_file,orig_file,title,test_command,hide) values(?,(select coalesce(max(ord),0)+1 from todo),?,?,?,?,?,?,'[]')",(a.id,a.repo,a.file,wf,of,a.title,f"cd {shlex.quote(root)} && ({a.test})" if a.test else "")); c.commit(); print("added",a.id); return
    if a.cmd=="next":
        r=c.execute("select * from todo where status!='done' order by status='open',ord limit 1").fetchone()
        if not r: print("ALL DONE"); return
        s=json.loads(r["sessions"]); s=s+[SES] if SES not in s else s; upd(r["id"],sessions=json.dumps(s),status=r["status"] if r["status"]!="open" else "started"); log(r["id"],"next")
        print(f"TO-DO {r['id']}  status {r['status']}\n{r['title']}\nFile to edit: {r['work_file']} ({r['repo_path']} in {r['repo']}).")
        if r["must_call"]: print("Already locked to:",r["must_call"])
        if r["no_match_reason"]: print("Already recorded that nothing fits:",r["no_match_reason"])
        print("Next step:", "write the code, then: todo.py submit "+r["id"] if (r["must_call"] or r["no_match_reason"]) else f"todo.py find {r['id']} --names ... --phrases ...")
    elif a.cmd=="find":
        r=started(a.id)
        if not a.names or not a.phrases: sys.exit("give 4 to 6 generic --names and 2 or 3 --phrases for the general job, not this feature's own words")
        res=client.call("find",repo=r["repo"],todo=r["title"],file=r["repo_path"],names=a.names.split(","),phrases=a.phrases.split("|"),hide=json.loads(r["hide"]),k=10)
        upd(a.id,found=json.dumps([x["symbol"] for x in res])); log(a.id,"find",a.names+" || "+a.phrases); c.commit(); print(client.show(res)); print("\n"+client.find_elsewhere(r["repo"],todo=r["title"],file=r["repo_path"],names=a.names.split(","),phrases=a.phrases.split("|")))
    elif a.cmd=="show":
        r=get(a.id)
        for x in client.call("show",repo=r["repo"],symbol=a.sym): print(f"{x['path']}:{x['line']}\n{x['code']}")
    elif a.cmd=="lock":
        r=started(a.id)
        if not r["found"]: sys.exit("run find first")
        x=client.call("show",repo=r["repo"],symbol=a.sym)
        if not x or "error" in x: sys.exit("that symbol is not in the index: use the exact path#name")
        if [a.sym.split("#")[0],a.sym.split("#")[1]] in json.loads(r["hide"]): sys.exit("that is the function you are asked to write")
        upd(a.id,must_call=a.sym,no_match_reason=None,status="locked"); log(a.id,"lock",a.sym); c.commit(); print("locked. Write the code, then: todo.py submit",a.id)
    elif a.cmd=="none":
        r=get(a.id)
        if not r["found"]: sys.exit("run find first")
        if len(a.why)<60: sys.exit("say for each of the top 5 candidates why it cannot do the job, even wrapped")
        upd(a.id,must_call=None,no_match_reason=a.why,status="locked"); log(a.id,"none",a.why); c.commit(); print("recorded. Write the code, then: todo.py submit",a.id)
    elif a.cmd=="submit":
        r=started(a.id)
        if r["status"]!="locked": sys.exit("lock a function or record none first")
        old=open(r["orig_file"]).read(); new=open(r["work_file"]).read()
        ok,m=check.check(r["repo"],r["repo_path"],old,new,r["must_call"],hide=json.loads(r["hide"]),todo_id=r["id"],why=a.why)
        if ok and r["test_command"]:
            t=subprocess.run(r["test_command"],shell=True,capture_output=True,text=True,timeout=300); ok=t.returncode==0; m.append("test passed" if ok else "test failed:\n"+(t.stdout+t.stderr)[-1200:])
        upd(a.id,tries=r["tries"]+1,status="done" if ok else "locked"); log(a.id,"pass" if ok else "fail"," | ".join(m)); c.commit(); print(("DONE " if ok else "NOT DONE ")+a.id+"\n- "+"\n- ".join(m))
    elif a.cmd=="status":
        for r in c.execute("select * from todo order by ord"): print(r["id"],r["status"],"tries",r["tries"],"sessions",r["sessions"],"->",r["must_call"] or ("own code: "+r["no_match_reason"][:60] if r["no_match_reason"] else "-"))
    c.commit()
try: main()
except (client.ServerError,conf.UnknownRepo) as problem: sys.exit(str(problem))
